import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';
import {
  characterPattern,
  choiceText,
  clickHotspot,
  content,
  continueGame,
  conversation,
  game,
  lookFor,
  pickNext,
  playerPosition,
  seedSave,
  stubDialogue,
  talkTo,
  type DialogueTurn,
} from './play';

// Browser/WebGL smoke tests for openspec/specs/dialogue/spec.md.
// Panel options, Show/Leave/typing, written chats, turn state payloads, and
// AI-unavailable/limit flows are covered in tests/unit/content/dialogue-flow.test.ts.

test.use({ actionTimeout: 5_000 });

const OPTIONS = ['Got any work going?', 'Nice pub.', 'Who plays here?'];

function reply(line: string, extra: Partial<DialogueTurn> = {}): DialogueTurn {
  return {
    line,
    options: OPTIONS.map((text) => ({ text })),
    ended: false,
    ...extra,
  };
}

async function seedInPub(page: Page): Promise<void> {
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: ['arrival', 'go-crows'],
    addedGoals: ['become-star', 'go-crows', 'play-crows'],
    stats: content.newStats,
    flags: { arrived: true, 'crows-marked': true },
    inventory: { items: ['broken-guitar', 'map'], pickedUp: ['map'] },
    visited: ['coach-station', 'opening', 'pub'],
  });
  await continueGame(page);
}

test('Listening while the player chooses, picking an option, and typing a reply', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  // Requirements: Improvised conversations, Three options or your own, Listening and varied talk (#499).
  const replies: (string | null)[] = [];
  await stubDialogue(page, (body) => {
    replies.push(body.reply);
    if (body.reply === OPTIONS[0]) return reply('Work? Maybe.');
    if (body.reply) return reply('A kazoo. Bold.');
    return reply('Another musician. Wipe your paws.');
  });
  await seedInPub(page);
  await clickHotspot(page, content.bartender);
  await expect(conversation(page)).toBeVisible({ timeout: 20_000 });
  await expect(conversation(page)).toHaveAccessibleName(content.bartender);
  await expect(conversation(page)).toContainText('Another musician. Wipe your paws.');

  const listening = /(^| )bartender:(listen|idle)(\+[^ ]*)?( |$)/;
  await expect(conversation(page).getByRole('button', { name: OPTIONS[0] })).toBeVisible();
  await expect(game(page)).toHaveAttribute('data-clips', listening, { timeout: 15_000 });

  await conversation(page).getByRole('button', { name: OPTIONS[0] }).click();
  await expect(conversation(page)).toContainText('Work? Maybe.');
  await expect(game(page)).toHaveAttribute('data-clips', listening, { timeout: 15_000 });

  await conversation(page).getByRole('textbox').fill('I play the kazoo.');
  await conversation(page).getByRole('textbox').press('Enter');
  await expect(conversation(page)).toContainText('A kazoo. Bold.');
  expect(replies).toEqual([null, OPTIONS[0], 'I play the kazoo.']);
});

test('Only the conversation is played while it is open', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  test.setTimeout(180_000);
  // Requirement: Leaving and failure. While a conversation is open, a click on another
  // character, or anywhere else in the room, does nothing: only the conversation is
  // played, until the player leaves.
  const asked: string[] = [];
  await stubDialogue(page, (body) => {
    asked.push(body.character);
    return reply('Caw?');
  });
  await seedInPub(page);
  // Vivienne Vulpes shares Sheryl's table by the fire: her button, in the room's view, before
  // Sheryl's close-up moves the camera.
  await lookFor(page, content.sherylCaw);
  const vivienne = page.locator('[data-hotspot="patron-grey-fox"]');
  await expect.poll(() => vivienne.boundingBox()).not.toBeNull();
  const box = (await vivienne.boundingBox())!;
  await talkTo(page, content.sherylCaw);
  await expect(conversation(page)).toHaveAccessibleName(content.sherylCaw, { timeout: 45_000 });
  await expect(conversation(page).getByRole('button', { name: choiceText('sheryl-caw-act1', null, 'start') })).toBeVisible({ timeout: 15_000 });
  const closeUp = await game(page).getAttribute('data-close-up');
  expect(closeUp).toBe('sheryl-caw');
  const at = await playerPosition(page);

  // Clicks on Vivienne, where she was in the room's view and where her button is now, do nothing.
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  const now = await vivienne.boundingBox();
  if (now) await page.mouse.click(now.x + now.width / 2, now.y + now.height / 2);
  // Nor does a click elsewhere: the room's buttons can't be reached while the conversation is open.
  await expect(page.locator('.hotspots')).toHaveAttribute('inert', '');
  await page.waitForTimeout(1_500);
  await expect(conversation(page)).toBeVisible({ timeout: 20_000 });
  await expect(conversation(page)).toHaveAccessibleName(content.sherylCaw);
  await expect(game(page)).toHaveAttribute('data-close-up', closeUp!);
  expect(await playerPosition(page)).toEqual(at);
  expect(asked).toEqual([]);

  // Leaving gives the room back: Vivienne can be talked to now.
  await pickNext(page, 'sheryl-caw-act1', null, 'start');
  await expect(conversation(page)).toBeHidden();
  await expect(game(page)).toHaveAttribute('data-close-up', '', { timeout: 15_000 });
  await expect(page.locator('.hotspots')).not.toHaveAttribute('inert');
  await expect(vivienne).toBeVisible({ timeout: 15_000 });
  await vivienne.focus();
  await page.keyboard.press('Enter');
  await expect(conversation(page)).toHaveAccessibleName(characterPattern('pub-patron-grey-fox'));
  await expect(conversation(page)).toContainText('Caw?', { timeout: 15_000 });
  expect(asked).toEqual(['pub-patron-grey-fox']);
});
