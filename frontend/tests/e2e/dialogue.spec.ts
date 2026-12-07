import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';
import {
  arrive,
  bundleUrl,
  clickHotspot,
  content,
  conversation,
  enterPub,
  game,
  inventoryItem,
  lighthouse,
  playerPosition,
  serveBundle,
  skipCrowsExplaining,
  startOutsidePub,
  stubDialogue,
  type DialogueTurn,
} from './play';

// Acceptance tests for openspec/specs/dialogue/spec.md, from the player's side. The backend
// is stubbed, so these cover the conversation panel (#8); the backend's own part of
// "Escalating options", "Coming back", "AI unavailable" and "Limit reached" is in
// backend/tests/test_dialogue.py.

test.use({ actionTimeout: 5_000 });

const OPTIONS = ['Got any work going?', 'Nice pub.', 'Who plays here?'];

function reply(line: string, extra: Partial<DialogueTurn> = {}): DialogueTurn {
  return {
    line,
    options: OPTIONS.map((text) => ({ text, reaches_goal: false })),
    goal_reached: false,
    ended: false,
    ...extra,
  };
}

async function talkToBartender(page: Page): Promise<void> {
  await startOutsidePub(page);
  await enterPub(page);
  await clickHotspot(page, content.bartender);
  await expect(conversation(page)).toBeVisible();
}

test('Starting a conversation', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  // Requirement: Improvised conversations. Talking to a character shows an AI-written line.
  const requests: unknown[] = [];
  await stubDialogue(page, (body) => {
    requests.push(body);
    return reply('Another musician. Wipe your paws.');
  });
  await talkToBartender(page);
  await expect(conversation(page)).toHaveAccessibleName(content.bartender);
  await expect(conversation(page)).toContainText('Another musician. Wipe your paws.');
  expect(requests).toEqual([
    expect.objectContaining({ character: expect.stringMatching(content.bartender), reply: null }),
  ]);
});

test('Picking an option', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  // Requirement: Three options or your own. Each turn offers three suggested replies.
  const replies: (string | null)[] = [];
  await stubDialogue(page, (body) => {
    replies.push(body.reply);
    return reply(body.reply ? 'Work? Maybe.' : '');
  });
  await talkToBartender(page);
  const options = conversation(page).getByRole('button', { name: new RegExp(OPTIONS.join('|')) });
  await expect(options).toHaveCount(3);
  await conversation(page).getByRole('button', { name: OPTIONS[0] }).click();
  await expect(conversation(page)).toContainText(OPTIONS[0]);
  await expect(conversation(page)).toContainText('Work? Maybe.');
  expect(replies).toEqual([null, OPTIONS[0]]);
});

test('Listening while the player chooses', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  // Requirement: Listening and varied talk (#499). While the player's options are shown, the
  // bartender listens (or stands idle, as drawn: the #game mirror's data-clips), not talking;
  // she talks for her answer's line, then listens again.
  await stubDialogue(page, (body) => reply(body.reply ? 'Work? Maybe.' : ''));
  await talkToBartender(page);
  const listening = /(^| )bartender:(listen|idle)(\+[^ ]*)?( |$)/;
  await expect(conversation(page).getByRole('button', { name: OPTIONS[0] })).toBeVisible();
  await expect(game(page)).toHaveAttribute('data-clips', listening, { timeout: 15_000 });
  await conversation(page).getByRole('button', { name: OPTIONS[0] }).click();
  await expect(conversation(page)).toContainText('Work? Maybe.');
  await expect(game(page)).toHaveAttribute('data-clips', listening, { timeout: 15_000 });
});

test('Typing a reply', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  // Requirement: Three options or your own. Each turn offers a field to type your own reply.
  const replies: (string | null)[] = [];
  await stubDialogue(page, (body) => {
    replies.push(body.reply);
    return reply(body.reply ? 'A kazoo. Bold.' : '');
  });
  await talkToBartender(page);
  await conversation(page).getByRole('textbox').fill('I play the kazoo.');
  await conversation(page).getByRole('textbox').press('Enter');
  await expect(conversation(page)).toContainText('I play the kazoo.');
  await expect(conversation(page)).toContainText('A kazoo. Bold.');
  expect(replies).toEqual([null, 'I play the kazoo.']);
});

test('Reaching the goal', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  // Requirement: Conversation goals. A reply that reaches the goal runs the related puzzle step.
  // Tune Story's characters decide through triggers now, so a fixture game's keeper has the goal.
  await serveBundle(
    page,
    'lighthouse',
    lighthouse((json) => {
      json['content/characters.json'].characters[0].onGoal = [{ effects: [{ say: 'Go on, light it.', by: 'keeper' }, { reachGoal: 'light' }] }];
    }),
  );
  await stubDialogue(page, (body) =>
    body.reply ? reply('Fine. Start Friday.', { options: [], goal_reached: true, ended: true }) : reply(''),
  );
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  await expect.poll(() => playerPosition(page)).not.toBeNull();
  await clickHotspot(page, /keeper/i);
  await conversation(page).getByRole('button', { name: OPTIONS[0] }).click();
  await expect(conversation(page)).toContainText('Fine. Start Friday.');
  await expect(game(page)).toHaveAttribute('data-say', 'Go on, light it.');
});

test('Talking to the beetroot cop', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  // Requirement: Act 1 conversations. The beetroot cop in the coach station is a character to
  // talk to, whose brief depends on whether the cat has a map: the game tells the backend what
  // the cat carries (backend/tests/test_dialogue.py has the brief).
  // The Arrival cutscene plus two waits on the coach station's sculpted model: a tight fit for
  // the default timeout on the CI runner's slower, shared CPU.
  test.setTimeout(120_000);
  const asked: unknown[] = [];
  await stubDialogue(page, (body) => {
    asked.push(body);
    return reply('The music lot go to The Three Crows, the pub up the road.');
  });
  await arrive(page);
  await clickHotspot(page, content.cop);
  await expect(conversation(page)).toHaveAccessibleName(content.cop);
  await expect(conversation(page)).toContainText('The Three Crows');
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await clickHotspot(page, content.mapStand);
  await expect(inventoryItem(page, content.mapItem)).toBeAttached();
  // With an unmarked map, talking to him opens his conversation too: he marks it only once it is
  // handed over, by his trigger (tests/e2e/triggers.spec.ts).
  await clickHotspot(page, content.cop);
  await expect(conversation(page)).toBeVisible();
  await expect.poll(() => asked).toHaveLength(2);
  // Also the goals shown, the triggers fired and the story in words (dialogue spec, "The game in words").
  expect(asked).toMatchObject([
    {
      game: null,
      character: 'cop',
      reply: null,
      carrying: ['broken-guitar'],
      state: {
        act: '1',
        carrying: ['broken-guitar'],
        flags: { arrived: true, coach: 'gone' },
        gathered: [],
        // The goals of the acts before Act 1 on its path count as reached (#479).
        goals: ['arrive-punland', 'ask-around', 'reach-crows', 'arrival'],
        picked_up: [],
        stats: { followers: 0, instruments: 1, musicians: 0, practice: 0 },
        visited: ['coach-station'],
        world: 'street',
      },
    },
    {
      game: null,
      character: 'cop',
      reply: null,
      carrying: ['broken-guitar', 'map'],
      state: {
        act: '1',
        carrying: ['broken-guitar', 'map'],
        flags: { arrived: true, coach: 'gone' },
        gathered: [],
        // The goals of the acts before Act 1 on its path count as reached (#479).
        goals: ['arrive-punland', 'ask-around', 'reach-crows', 'arrival'],
        picked_up: ['map'],
        stats: { followers: 0, instruments: 1, musicians: 0, practice: 0 },
        visited: ['coach-station'],
        world: 'street',
        fired: [],
        story: { carrying: ['Broken guitar', 'Map'] },
      },
    },
  ]);
  expect((asked[1] as { state: { flags: Record<string, unknown> } }).state.flags).not.toHaveProperty('crows-marked');
});

test('Talking to a crow', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  // Requirement: Act 1 conversations. Each of the three crows behind the bar is a character to
  // talk to, and one of them is Sheryl Caw. The first talk with any of them is a cutscene, the
  // crow explaining that all three must agree, before the conversation opens; each crow asks for
  // its own condition in the conversation (tests/e2e/triggers.spec.ts).
  // Three full conversations and the crows' cutscene in one test, the most of any test here: a
  // tight fit for the default timeout on the CI runner's slower, shared CPU.
  test.setTimeout(180_000);
  const asked: string[] = [];
  await stubDialogue(page, (body) => {
    asked.push(body.character);
    return reply('Caw?');
  });
  await startOutsidePub(page);
  await enterPub(page);
  for (const crow of [content.sherylCaw, content.secondCrow, content.thirdCrow]) {
    await clickHotspot(page, crow);
    // The cat walks over to the crow first, and the camera comes in for the close-up.
    await expect(conversation(page)).toHaveAccessibleName(crow, { timeout: 15_000 });
    // Only the first crow's talk is a cutscene, explaining that all three must agree.
    if (crow === content.sherylCaw) await skipCrowsExplaining(page);
    await expect(conversation(page)).toContainText('Caw?', { timeout: 15_000 });
    await conversation(page).getByRole('button', { name: 'Leave' }).click();
    await expect(conversation(page)).toBeHidden();
  }
  expect(asked).toEqual(['sheryl-caw', 'second-crow', 'third-crow']);
});

test('Only the conversation is played while it is open', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  test.setTimeout(180_000);
  // Requirement: Leaving and failure. While a conversation is open, a click on another
  // character, or anywhere else in the room, does nothing: only the conversation and Leave are
  // played, until the player leaves.
  const asked: string[] = [];
  await stubDialogue(page, (body) => {
    asked.push(body.character);
    return reply('Caw?');
  });
  await startOutsidePub(page);
  await enterPub(page);
  // Edgar Allan Caw's button, in the room's view, before Sheryl's close-up moves the camera.
  const edgar = page.locator('[data-hotspot="second-crow"]');
  await expect.poll(() => edgar.boundingBox()).not.toBeNull();
  const box = (await edgar.boundingBox())!;
  await clickHotspot(page, content.sherylCaw);
  await skipCrowsExplaining(page);
  await expect(conversation(page)).toHaveAccessibleName(content.sherylCaw);
  await expect(conversation(page)).toContainText('Caw?', { timeout: 15_000 });
  const closeUp = await game(page).getAttribute('data-close-up');
  expect(closeUp).toBe('sheryl-caw');
  const at = await playerPosition(page);

  // Clicks on Edgar, where he was in the room's view and where his button is now, do nothing.
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  const now = await edgar.boundingBox();
  if (now) await page.mouse.click(now.x + now.width / 2, now.y + now.height / 2);
  // Nor does a click elsewhere: the room's buttons can't be reached while the conversation is open.
  await expect(page.locator('.hotspots')).toHaveAttribute('inert', '');
  await page.waitForTimeout(1_500);
  await expect(conversation(page)).toBeVisible();
  await expect(conversation(page)).toHaveAccessibleName(content.sherylCaw);
  await expect(game(page)).toHaveAttribute('data-close-up', closeUp!);
  expect(await playerPosition(page)).toEqual(at);
  expect(asked).toEqual(['sheryl-caw']);

  // Leave gives the room back: Edgar can be talked to now.
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await expect(conversation(page)).toBeHidden();
  await expect(game(page)).toHaveAttribute('data-close-up', '', { timeout: 15_000 });
  await expect(page.locator('.hotspots')).not.toHaveAttribute('inert');
  await clickHotspot(page, content.secondCrow);
  await expect(conversation(page)).toHaveAccessibleName(content.secondCrow);
  await expect(conversation(page)).toContainText('Caw?', { timeout: 15_000 });
  expect(asked).toEqual(['sheryl-caw', 'second-crow']);
});

test('The bartender with the AI unavailable', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  // Requirement: Leaving and failure, scenario "The bartender with the AI unavailable". She is too
  // busy, and hints at showing her something instead (her triggers' items).
  const canned = "The bartender flicks her tail: busy night, kid. Show me what you've got, or come back later.";
  await stubDialogue(page, () => reply(canned, { options: [], ended: true }));
  await talkToBartender(page);
  await expect(conversation(page)).toContainText(canned);
});

test('AI unavailable', async ({ page }) => {
  // Requirement: Leaving and failure. If the AI is unavailable the character says so in
  // character and the player keeps playing.
  // The backend answers with its canned line when it cannot reach the model (#6). A failed
  // request to the backend itself would also log a console error, which the fixture fails on.
  test.slow();
  await stubDialogue(page, () => reply('Sorry, kid, my head is somewhere else tonight.', { options: [], ended: true }));
  await talkToBartender(page);
  await expect(conversation(page)).toContainText('Sorry, kid, my head is somewhere else tonight.');
  await expect(conversation(page).getByRole('textbox')).toHaveCount(0);
  // The three crows still bar the door until all have been talked to; a hotspot shows the
  // player is not stuck instead.
  await clickHotspot(page, content.wallOfFame);
  await expect(game(page)).toHaveAttribute('data-say', /wall of fame/i);
});

test('Limit reached', async ({ page }) => {
  // Requirement: Spending limits. At the turn limit the character ends the conversation in character.
  test.slow();
  await stubDialogue(page, () => reply("That's enough chat for tonight, kid.", { options: [], ended: true }));
  await talkToBartender(page);
  await expect(conversation(page)).toContainText("That's enough chat for tonight, kid.");
  await expect(conversation(page).getByRole('textbox')).toHaveCount(0);
  // The three crows still bar the door until all have been talked to; a hotspot shows the
  // player is not stuck instead.
  await clickHotspot(page, content.wallOfFame);
  await expect(game(page)).toHaveAttribute('data-say', /wall of fame/i);
});
