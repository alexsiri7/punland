import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';
import {
  bundleUrl,
  content,
  conversation,
  game,
  seedSave,
  serveBundle,
  skipLines,
  stubDialogue,
  talkTo,
  tuneStoryBundle,
  type Bundle,
} from './play';

// Acceptance test for dialogue spec, "Hints" (#553, schema 1.55):
// - Offline, a hint-giver offers "Any idea how to <goal>?" once a hint step is unlocked,
//   saying the highest unlocked step as a canned line and advancing asks to unlock step 2.
// - Non-hint-givers never offer hints.

test.use({ actionTimeout: 15_000 });

type Json = Record<string, any>;

function findGoal(goals: Json[], id: string): Json | undefined {
  for (const g of goals) {
    if (g.id === id) return g;
    if (Array.isArray(g.goals)) {
      const child = findGoal(g.goals, id);
      if (child) return child;
    }
  }
  return undefined;
}

function hintsTuneStoryBundle(): Bundle {
  const bundle = tuneStoryBundle();
  const json = bundle.json as Record<string, Json>;

  const act1 = (json['content/acts.json'].acts as Json[]).find((a) => a.id === '1');
  const fixGuitar = findGoal(act1!.goals, 'fix-guitar');
  fixGuitar!.name = 'Fix the guitar';
  fixGuitar!.hints = [
    { after: { steps: 5 }, text: 'Folk on the High Street mend broken instruments.' },
    { after: { asks: 2 }, text: 'Take it to Mr P. Ano at the music shop with a new string.' },
  ];

  const bartender = (json['content/characters.json'].characters as Json[]).find((c) => c.id === 'bartender');
  bartender!.givesHints = true;

  bundle.manifest = {
    ...bundle.manifest,
    game: 'hints-test',
    name: 'Hints Test',
    files: Object.keys(json).sort(),
  };
  return bundle;
}

async function openPubHints(page: Page, steps: number): Promise<void> {
  const bundle = hintsTuneStoryBundle();
  await serveBundle(page, 'hints-test', bundle);
  await seedSave(page, {
    gameId: 'hints-test',
    room: 'pub',
    act: '1',
    steps,
    goals: ['arrival', 'go-crows', 'meet-crows'],
    addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'fix-guitar'],
    stamps: { shown: { 'fix-guitar': { step: 0 } } },
    flags: { 'crows-explained': true, 'talked-sheryl-caw': true },
    inventory: { items: ['guitar', 'map'], pickedUp: ['map'] },
    // Everyone's name already heard: the crows are found by name.
    named: ['sheryl-caw', 'second-crow', 'third-crow', 'bartender'],
  });
  await page.goto(bundleUrl('hints-test'));
  await page.getByRole('button', { name: 'Continue' }).click({ timeout: 30_000 });
  await expect(game(page)).toHaveAttribute('data-scene', 'pub', { timeout: 30_000 });
}

test('Hint without the AI: bartender offers unlocked hint steps and advances on asks; non-hint-givers never do', async ({
  page,
}) => {
  // Requirement: Hints (#553) — "Any idea how to <goal>?" offline for hint-givers only.
  test.setTimeout(120_000);
  // The pub is busy (patrons order, the waitress serves the tables in front of the bar), so the
  // characters are talked to through their buttons, as play.ts's talkTo does, not a canvas click,
  // and the walk to the bar can wait on patrons and the waitress giving way.
  await stubDialogue(page, () => ({
    line: 'Busy night, kid.',
    options: [],
    ended: true,
    reason: 'unavailable',
  }));

  // Before 5 story steps: no hint is unlocked yet, so bartender does not offer a hint.
  await openPubHints(page, 2);
  await talkTo(page, content.bartender);
  await expect(conversation(page)).toHaveAccessibleName(content.bartender, { timeout: 30_000 });
  await expect(
    conversation(page).getByRole('button', { name: /Any idea how to fix the guitar\?/i }),
  ).toHaveCount(0);
  await conversation(page).getByRole('button', { name: 'Leave', exact: true }).click();

  // After 5 story steps: step 1 is unlocked -> bartender offers "Any idea how to fix the guitar?".
  await openPubHints(page, 5);
  await talkTo(page, content.bartender);
  await expect(conversation(page)).toHaveAccessibleName(content.bartender, { timeout: 30_000 });
  const hintButton = conversation(page).getByRole('button', {
    name: /Any idea how to fix the guitar\?/i,
  });
  await expect(hintButton).toBeVisible();

  // 1st ask: bartender gives step 1 as a canned line.
  await hintButton.click();
  await expect(game(page)).toHaveAttribute('data-say', /Folk on the High Street mend broken instruments\./i, {
    timeout: 15_000,
  });

  // 2nd ask, in the same conversation: asks reaches 2 -> bartender gives step 2 as a canned line.
  await conversation(page)
    .getByRole('button', { name: /Any idea how to fix the guitar\?/i })
    .click();
  await expect(game(page)).toHaveAttribute(
    'data-say',
    /Take it to Mr P\. Ano at the music shop with a new string\./i,
    { timeout: 15_000 },
  );
  await conversation(page).getByRole('button', { name: 'Leave', exact: true }).click();
  await skipLines(page);

  // Non-hint-giver (Sheryl Caw) never offers the hint button.
  await talkTo(page, content.sherylCaw);
  await expect(conversation(page)).toHaveAccessibleName(content.sherylCaw, { timeout: 30_000 });
  await expect(
    conversation(page).getByRole('button', { name: /Any idea how to fix the guitar\?/i }),
  ).toHaveCount(0);
});
