import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';
import {
  clickHotspot,
  content,
  continueGame,
  conversation,
  game,
  goal,
  goalNamed,
  seedSave,
  stubDialogue,
  useItemOn,
} from './play';

// Acceptance tests for openspec/specs/dialogue/spec.md, "Objectives and triggers" and "Triggers
// without the AI": Sheryl Caw turns the broken guitar down, with the AI and without it.

test.use({ actionTimeout: 5_000 });

/** In the pub, the crows met and explained, carrying the broken guitar. */
async function inThePub(page: Page): Promise<void> {
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: ['arrival', 'go-crows', 'meet-crows'],
    addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell'],
    stats: content.newStats,
    flags: { 'crows-explained': true, 'talked-sheryl-caw': true },
    inventory: { items: ['broken-guitar', 'map'], pickedUp: ['map'] },
  });
  await continueGame(page);
}

async function say(page: Page, text: string): Promise<void> {
  await conversation(page).getByRole('textbox').fill(text);
  await conversation(page).getByRole('textbox').press('Enter');
}

test('Sheryl turns the broken guitar down', async ({ page }) => {
  // Requirement: Objectives and triggers. Asked to play, Sheryl asks for the instrument, then to
  // see it; shown the broken guitar she turns it down, setting off her trigger, and "Fix the
  // guitar" appears. The model is a stand-in that answers as Haiku does.
  test.setTimeout(90_000);
  const asked: { reply: string | null; state?: { fired?: string[]; story?: { carrying: string[] } } }[] = [];
  await stubDialogue(page, (body) => {
    asked.push(body as (typeof asked)[number]);
    const reply = body.reply ?? '';
    const options = ['Okay.', 'Hm.', 'Bye.'].map((text) => ({ text, reaches_goal: false }));
    if (body.reply === null) return { line: '', options, goal_reached: false, ended: false };
    if (/play/i.test(reply)) return { line: 'Do you have the instruments, honey?', options, goal_reached: false, ended: false };
    if (/have a guitar/i.test(reply)) return { line: 'Show it to me.', options, goal_reached: false, ended: false };
    return {
      line: 'This guitar is broken! Come back when you have a properly fixed one.',
      options,
      goal_reached: false,
      ended: false,
      fired: 'saw-broken-guitar',
    };
  });
  await inThePub(page);
  await clickHotspot(page, content.sherylCaw);
  await expect(conversation(page)).toHaveAccessibleName(content.sherylCaw);
  await say(page, 'Can I play on your stage?');
  await expect(conversation(page)).toContainText('Do you have the instruments');
  await say(page, 'I have a guitar.');
  await expect(conversation(page)).toContainText('Show it to me.');
  // Not before she has seen it.
  await expect(goal(page, goalNamed('fix-guitar'))).toHaveCount(0);
  await say(page, 'Here it is.');
  await expect(conversation(page)).toContainText('This guitar is broken!');
  await expect(goal(page, goalNamed('fix-guitar'))).not.toBeChecked();
  // Each turn told the backend the game in words, and the last one nothing fired yet.
  expect(asked.at(-1)?.state?.story?.carrying).toContain('Broken guitar');
  expect(asked.at(-1)?.state?.fired).toEqual([]);

  // Once fired, it is told as fired, and her conversation goes on.
  await say(page, 'Can I play now?');
  await expect.poll(() => asked.at(-1)?.state?.fired).toEqual(['sheryl-caw/saw-broken-guitar']);
});

test('Without the AI, the broken guitar shown to Sheryl', async ({ page }) => {
  // Requirement: Triggers without the AI. Using the broken guitar on Sheryl Caw sets off her
  // trigger: she says it is broken, and "Fix the guitar" appears.
  test.setTimeout(90_000);
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 503, body: '' }));
  await inThePub(page);
  await useItemOn(page, content.brokenGuitar, content.sherylCaw);
  await expect(game(page)).toHaveAttribute('data-say', /broken/i, { timeout: 15_000 });
  await expect(goal(page, goalNamed('fix-guitar'))).not.toBeChecked();
});
