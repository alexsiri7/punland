import type { Page } from '@playwright/test';
import tinaSheet from '../../src/content/characters/tina-turnip.json' with { type: 'json' };
import { partId } from '../../src/domain';
import { expect, test } from './fixtures';
import {
  arrive,
  characterPattern,
  choiceText,
  clickHotspot,
  content,
  continueGame,
  conversation,
  enterPub,
  game,
  hotspotIn,
  inventoryItem,
  itemText,
  linesOf,
  lookFor,
  nodeLine,
  pickNext,
  playerPosition,
  seedSave,
  startOutsidePub,
  talkTo,
  stubDialogue,
  type DialogueTurn,
  pickEach,
} from './play';

// Acceptance tests for openspec/specs/dialogue/spec.md, from the player's side. The backend
// is stubbed, so these cover the conversation panel (#8); the backend's own part of
// "Coming back", "AI unavailable" and "Limit reached" is in backend/tests/test_dialogue.py.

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

async function talkToBartender(page: Page): Promise<void> {
  await startOutsidePub(page);
  await enterPub(page);
  await clickHotspot(page, content.bartender);
  await expect(conversation(page)).toBeVisible({ timeout: 20_000 });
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

test('Picking an option that shows an item', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  // Requirement: Options that leave or show. An option may hold up an item the cat carries as he
  // says it, so the character never has to ask to see it.
  const turns: { reply: string | null; showing?: string }[] = [];
  const brokenGuitar = itemText('broken-guitar');
  await stubDialogue(page, (body) => {
    turns.push({ reply: body.reply, ...(body.showing !== undefined && { showing: body.showing }) });
    if (body.showing) return reply('Strings gone. Shame.');
    return reply('', { options: [{ text: "Here's my broken guitar", show: brokenGuitar }, { text: 'Nice pub.' }] });
  });
  await talkToBartender(page);
  const show = conversation(page).getByRole('button', { name: /Here's my broken guitar/ });
  await expect(show).toContainText(`(Show: ${brokenGuitar})`);
  await show.click();
  await expect(conversation(page)).toContainText('Strings gone. Shame.');
  expect(turns).toEqual([{ reply: null }, { reply: "Here's my broken guitar", showing: brokenGuitar }]);
});

test('Picking an option that leaves', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  // Requirement: Options that leave or show. An option may say goodbye: the cat says it as he
  // goes, and the conversation ends without another turn.
  const replies: (string | null)[] = [];
  await stubDialogue(page, (body) => {
    replies.push(body.reply);
    return reply('', { options: [{ text: "OK, I'm going to go write my own song", leave: true }, { text: 'Nice pub.' }] });
  });
  await talkToBartender(page);
  const goodbye = conversation(page).getByRole('button', { name: /write my own song/ });
  await expect(goodbye).toContainText('(Leave)');
  await goodbye.click();
  await expect(conversation(page)).toBeHidden();
  await expect(game(page)).toHaveAttribute('data-say', "OK, I'm going to go write my own song");
  expect(replies).toEqual([null]);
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

test('Talking to the beetroot cop', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  // Requirement: Act 1 conversations. Asked where the musicians go, the beetroot cop in the coach
  // station names The Three Crows, and only ever shows the way on a map: with none, he sends the
  // cat to the stand (tests/e2e/triggers.spec.ts has him mark one). A written chat, no AI turn in it.
  test.setTimeout(120_000);
  let turns = 0;
  await stubDialogue(page, () => {
    turns += 1;
    return reply('Move along.');
  });
  await seedSave(page, { room: content.coachStation, act: '1', goals: ['arrival'], addedGoals: ['become-star'], stats: content.newStats, flags: { arrived: true } });
  await continueGame(page);
  await talkTo(page, content.cop);
  await expect(conversation(page)).toHaveAccessibleName(content.cop, { timeout: 30_000 });
  await pickNext(page, 'cop-act1', 'crows-where', 'start');
  await expect(conversation(page)).toContainText(nodeLine('cop-act1', 'crows-where'));
  await pickNext(page, 'cop-act1', 'mark-map-branch', 'crows-c1');
  await pickEach(page, 'cop-act1', ['no-map-2', 'no-map-3']);
  await expect(conversation(page)).toContainText(nodeLine('cop-act1', 'no-map-3'));
  await pickNext(page, 'cop-act1', null, 'start');
  await expect(conversation(page)).toBeHidden({ timeout: 15_000 });
  expect(turns).toBe(0);
});

test('What a turn tells of the game', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  // Requirement: The game in words. The game tells the backend what the cat carries, the goals
  // reached, the triggers fired and the story in words: Tina Turnip, waiting in the coach station.
  test.setTimeout(120_000);
  const asked: unknown[] = [];
  await stubDialogue(page, (body) => {
    asked.push(body);
    return reply('Simply the best coach stop in town.');
  });
  await arrive(page);
  const tina = characterPattern('tina-turnip');
  await talkTo(page, tina);
  await expect(conversation(page)).toContainText('Simply the best', { timeout: 30_000 });
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await clickHotspot(page, content.mapStand);
  await expect(inventoryItem(page, content.mapItem)).toBeAttached();
  await talkTo(page, tina);
  await expect(conversation(page)).toBeVisible({ timeout: 30_000 });
  await expect.poll(() => asked).toHaveLength(2);
  const state = {
    act: '1',
    flags: { arrived: true, coach: 'gone' },
    gathered: [],
    // The goals of the acts before Act 1 on its path count as reached (#479).
    goals: ['arrive-punland', 'ask-around', 'reach-crows', 'arrival'],
    stats: { followers: 0, instruments: 1, musicians: 0, practice: 0 },
    visited: ['coach-station'],
    world: 'street',
  };
  const turn = { game: null, character: 'tina-turnip', reply: null };
  // What of her sheet applies: what she saw (its first situation), and none of Act 3's briefs.
  const plan = { situation: [partId(tinaSheet.situation[0]!.when)], briefs: [] };
  expect(asked).toMatchObject([
    { ...turn, carrying: ['broken-guitar'], state: { ...state, carrying: ['broken-guitar'], picked_up: [], plan } },
    {
      ...turn,
      carrying: ['broken-guitar', 'map'],
      state: {
        ...state,
        carrying: ['broken-guitar', 'map'],
        picked_up: ['map'],
        fired: [],
        plan,
        story: { carrying: [itemText('broken-guitar'), itemText('map')] },
      },
    },
  ]);
  expect((asked[1] as { state: { flags: Record<string, unknown> } }).state.flags).not.toHaveProperty('crows-marked');
});

test('Talking to a crow', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  // Requirement: Act 1 conversations. Each of the three crows is a character to talk to, and one
  // of them is Sheryl Caw. The first one asked how playing here works explains that all three must
  // agree; the others are then asked for their yes.
  // Three full conversations in one test, the most of any test here: a
  // tight fit for the default timeout on the CI runner's slower, shared CPU, with the pub walked from one end to the other between them.
  test.setTimeout(300_000);
  await startOutsidePub(page);
  await enterPub(page);
  for (const [crow, conv, nexts, answerNode] of [
    [content.sherylCaw, 'sheryl-caw-act1', ['fm-1', 'fm-2', 'fm-4', 'fm-10', 'fm-11'], 'fm-3'],
    [content.secondCrow, 'second-crow-act1', ['ask-edgar-branch', 'ask-edgar-2', 'ask-edgar-3', 'ask-edgar-4'], 'ask-edgar-3'],
    [content.thirdCrow, 'third-crow-act1', ['ask-russell-branch', 'ask-russell-2', 'ask-russell-3', 'ask-russell-6'], 'ask-russell-6'],
  ] as const) {
    await talkTo(page, crow);
    // The cat walks over to the crow first, up to half the view, and the camera comes in for the close-up.
    await expect(conversation(page)).toHaveAccessibleName(new RegExp(crow.source.replace(/^\^|\$$/g, ''), 'i'), { timeout: 45_000 });
    // Each answer ends back at the first replies.
    await pickEach(page, conv, nexts);
    await expect(conversation(page)).toContainText(nodeLine(conv, answerNode), { timeout: 15_000 });
    await pickNext(page, conv, null, 'start');
    await expect(conversation(page)).toBeHidden({ timeout: 15_000 });
  }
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
  await startOutsidePub(page);
  await enterPub(page);
  // Billy Gruff sits at the bar right next to the Three Crows' banquette table: his button, in the
  // room's view, before Sheryl's close-up moves the camera.
  await lookFor(page, content.sherylCaw);
  const neighbour = page.locator('[data-hotspot="regular-goat"]');
  await expect.poll(() => neighbour.boundingBox()).not.toBeNull();
  const box = (await neighbour.boundingBox())!;
  await talkTo(page, content.sherylCaw);
  await expect(conversation(page)).toHaveAccessibleName(/Sheryl Caw/i, { timeout: 45_000 });
  await expect(conversation(page).getByRole('button', { name: choiceText('sheryl-caw-act1', null, 'start') })).toBeVisible({ timeout: 15_000 });
  // Group chat with the Three Crows keeps the room's wider view instead of a 1-on-1 close-up.
  const closeUp = await game(page).getAttribute('data-close-up');
  expect(closeUp).toBe('');
  const at = await playerPosition(page);

  // Clicks on the neighbour, where he was in the room's view and where his button is now, do nothing.
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  const now = await neighbour.boundingBox();
  if (now) await page.mouse.click(now.x + now.width / 2, now.y + now.height / 2);
  // Nor does a click elsewhere: the room's buttons can't be reached while the conversation is open.
  await expect(page.locator('.hotspots')).toHaveAttribute('inert', '');
  await page.waitForTimeout(1_500);
  await expect(conversation(page)).toBeVisible({ timeout: 20_000 });
  await expect(conversation(page)).toHaveAccessibleName(/Sheryl Caw/i);
  await expect(game(page)).toHaveAttribute('data-close-up', closeUp!);
  expect(await playerPosition(page)).toEqual(at);
  expect(asked).toEqual([]);

  // Leaving gives the room back: the neighbour can be talked to now.
  await pickNext(page, 'sheryl-caw-act1', null, 'start');
  await expect(conversation(page)).toBeHidden();
  await expect(game(page)).toHaveAttribute('data-close-up', '', { timeout: 15_000 });
  await expect(page.locator('.hotspots')).not.toHaveAttribute('inert');
  // By his own button, from the keyboard. Out of the close-up's frame it was hidden: it shows
  // again once the view is back on the room.
  await expect(neighbour).toBeVisible({ timeout: 15_000 });
  await neighbour.focus();
  await page.keyboard.press('Enter');
  await expect(conversation(page)).toHaveAccessibleName(characterPattern('pub-regular-goat'));
  await expect(conversation(page)).toContainText('Caw?', { timeout: 15_000 });
  expect(asked).toEqual(['pub-regular-goat']);
});

test('The bartender with the AI unavailable', async ({ page }) => {
  // The close-up is drawn in software WebGL in CI: slower frames.
  test.slow();
  // Requirement: Leaving and failure, scenario "The bartender with the AI unavailable". She is too
  // busy, and hints at showing her something instead (her triggers' items).
  const canned = "Busy night, kid. Show me what you've got, or come back later.";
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
  // player is not stuck instead, once Leave has put the drawer and its close-up away.
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await expect(conversation(page)).toBeHidden();
  await clickHotspot(page, content.wallOfFame);
  await expect(game(page)).toHaveAttribute('data-say', linesOf(hotspotIn('pub', 'fame'))[0]!);
});

test('Limit reached', async ({ page }) => {
  // Requirement: Spending limits. At the turn limit the character ends the conversation in character.
  test.slow();
  await stubDialogue(page, () => reply("That's enough chat for tonight, kid.", { options: [], ended: true }));
  await talkToBartender(page);
  await expect(conversation(page)).toContainText("That's enough chat for tonight, kid.");
  await expect(conversation(page).getByRole('textbox')).toHaveCount(0);
  // The three crows still bar the door until all have been talked to; a hotspot shows the
  // player is not stuck instead, once Leave has put the drawer and its close-up away.
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await expect(conversation(page)).toBeHidden();
  await clickHotspot(page, content.wallOfFame);
  await expect(game(page)).toHaveAttribute('data-say', linesOf(hotspotIn('pub', 'fame'))[0]!);
});
