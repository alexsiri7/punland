import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';
import {
  arrive,
  clickHotspot,
  clickItem,
  content,
  continueGame,
  conversation,
  expectReached,
  game,
  goal,
  goalNamed,
  holdItem,
  hotspot,
  inventoryItem,
  openMap,
  seedSave,
  talkTo,
  skipLines,
  stubDialogue,
  useItemOn,
} from './play';

// Acceptance tests for openspec/specs/dialogue/spec.md, "Objectives and triggers" and "Triggers
// without the AI": Sheryl Caw turns the broken guitar down, Edgar Allan Caw asks for a song of
// the cat's own and hears one, and Russell Caw asks for proof the cat lives here and sees it,
// with the AI and without it; the beetroot cop marks The Three Crows on the map once it is handed
// to him; the Mayor gives her approval to a cat with a key to a flat of his own, and Mr P. Ano
// mends the guitar with a hair of her mane, the guitar left with him first or brought with the hair.

test.use({ actionTimeout: 5_000 });

/** In the pub, the crows met and explained, carrying the broken guitar (or `items`). */
async function inThePub(
  page: Page,
  items: string[] = ['broken-guitar', 'map'],
  flags: Record<string, boolean> = {},
  goals: string[] = [],
): Promise<void> {
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: ['arrival', 'go-crows', 'meet-crows', ...goals],
    addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell'],
    stats: content.newStats,
    flags: { 'crows-explained': true, 'talked-sheryl-caw': true, ...flags },
    inventory: { items, pickedUp: ['map'] },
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
    const options = ['Okay.', 'Hm.', 'Bye.'].map((text) => ({ text }));
    if (body.reply === null) return { line: '', options, ended: false };
    if (/play/i.test(reply)) return { line: 'Do you have the instruments, honey?', options, ended: false };
    if (/have a guitar/i.test(reply)) return { line: 'Show it to me.', options, ended: false };
    return {
      line: 'This guitar is broken! Come back when you have a properly fixed one.',
      options,
      ended: false,
      fired: 'saw-broken-guitar',
    };
  });
  await inThePub(page);
  await talkTo(page, content.sherylCaw);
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
  await expect(game(page)).toHaveAttribute('data-say', /in pieces/i, { timeout: 15_000 });
  await expect(goal(page, goalNamed('fix-guitar'))).not.toBeChecked();
});

type Turn = { reply: string | null; character: string };
const OPTIONS = ['Okay.', 'Hm.', 'Bye.'].map((text) => ({ text }));
/** A stand-in model: the first rule whose pattern the reply matches answers, setting off its trigger if it names one. */
function crowSays(rules: [RegExp, string, string?][]) {
  return (body: Turn) => {
    const reply = body.reply ?? '';
    const rule = body.reply === null ? undefined : rules.find(([pattern]) => pattern.test(reply));
    if (!rule) return { line: 'Caw.', options: OPTIONS, ended: false };
    const [, line, fired] = rule;
    return { line, options: OPTIONS, ended: false, ...(fired && { fired }) };
  };
}

test('Edgar asks for a song of his own once the cat asks to play', async ({ page }) => {
  // Requirement: Objectives and triggers. Edgar Allan Caw tells his condition only when asked to
  // play, setting off his trigger, and "Bring Edgar Allan Caw a song of my own" appears.
  test.setTimeout(90_000);
  await stubDialogue(page, crowSays([[/play/i, 'As for me: bring me a song of your own. Not a cover. Yours.', 'asked-for-song']]));
  await inThePub(page);
  await talkTo(page, content.secondCrow);
  await expect(conversation(page)).toHaveAccessibleName(content.secondCrow);
  await say(page, 'Nice evening.');
  await expect(conversation(page)).toContainText('Caw.');
  await expect(goal(page, goalNamed('own-song'))).toHaveCount(0);
  await say(page, 'Can I play on your stage?');
  await expect(conversation(page)).toContainText('a song of your own');
  await expect(goal(page, goalNamed('own-song'))).not.toBeChecked();
});

test('Edgar hears a song the cat swears is his own, and agrees', async ({ page }) => {
  // Requirement: Objectives and triggers. Carrying the Song Master's song, the cat sings it to
  // Edgar as his own: his trigger reaches the song of his own and with it Edgar's goal. Saying
  // he has written one is not enough.
  test.setTimeout(90_000);
  await stubDialogue(
    page,
    crowSays([
      [/wrote/i, 'Words about a song are not a song. Sing it.'],
      [/sing/i, "Now that's a song of your own. I agree.", 'heard-own-song'],
    ]),
  );
  // The Song Master's lesson, which the cheese got him into, is behind him.
  await inThePub(page, ['guitar', 'master-song'], {}, ['bring-cheese']);
  await talkTo(page, content.secondCrow);
  await say(page, 'I wrote a song of my own.');
  await expect(conversation(page)).toContainText('Sing it.');
  await expect(game(page)).not.toHaveAttribute('data-goals', /(^| )own-song( |$)/);
  await say(page, 'Here, let me sing it to you.');
  await expect(conversation(page)).toContainText('I agree.');
  await expectReached(page, 'convince-edgar');
});

/** Everything Russell's goal holds but the proof itself: the approval, the job and the address. */
const russellsOtherGoals = ['get-approval', 'do-chores', 'hired', 'get-job', 'get-address'];

test('Russell sees the Mayor\'s approval, and vouches for the cat', async ({ page }) => {
  // Requirement: Objectives and triggers. Shown the Mayor's approval once the cat has a job and a
  // room in town, Russell Caw's trigger reaches proof that the cat lives here, and with it his goal.
  test.setTimeout(90_000);
  await stubDialogue(
    page,
    crowSays([
      [/live here/i, "Everybody says that. I don't vouch for tourists."],
      [/look/i, "The Mayor's seal, a job and a key? Fine: I'll vouch for you.", 'saw-approval'],
    ]),
  );
  await inThePub(page, ['guitar', 'mayors-approval', 'gutter-lane-key'], { 'room-rented': true }, russellsOtherGoals);
  await talkTo(page, content.thirdCrow);
  await say(page, 'I live here now, honest.');
  await expect(conversation(page)).toContainText("I don't vouch for tourists.");
  await expect(game(page)).not.toHaveAttribute('data-goals', /(^| )lives-here( |$)/);
  await say(page, "Take a look at the Mayor's approval.");
  await expect(conversation(page)).toContainText("I'll vouch for you.");
  await expectReached(page, 'convince-russell');
});

test('Without the AI, the crows ask for their conditions and agree to the items shown', async ({ page }) => {
  // Requirement: Triggers without the AI. The broken guitar used on Edgar and on Russell sets off
  // each one's asking trigger.
  test.setTimeout(120_000);
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 503, body: '' }));
  await inThePub(page);
  await useItemOn(page, content.brokenGuitar, content.secondCrow);
  await expect(game(page)).toHaveAttribute('data-say', /an original song/i, { timeout: 15_000 });
  await expect(goal(page, goalNamed('own-song'))).not.toBeChecked();
  await useItemOn(page, content.brokenGuitar, content.thirdCrow);
  await expect(game(page)).toHaveAttribute('data-say', /vouch for tourists/i, { timeout: 15_000 });
  await expect(goal(page, goalNamed('lives-here'))).not.toBeChecked();
});

test('Without the AI, the Mayor\'s approval shown to Russell', async ({ page }) => {
  // Requirement: Triggers without the AI. The Mayor's approval used on Russell Caw, once the cat
  // has a job and a room in town, sets off his trigger: he vouches for the cat.
  test.setTimeout(90_000);
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 503, body: '' }));
  await inThePub(page, ['guitar', 'mayors-approval', 'gutter-lane-key'], { 'room-rented': true }, russellsOtherGoals);
  await useItemOn(page, content.mayorsApproval, content.thirdCrow);
  await expectReached(page, 'convince-russell');
});

const BOB = /^bob marrow$/i;

/** In the pub (or `room`), all three crows talked to, the pub marked on the map: what the bartender's and Bob Marrow's hints need. */
async function atTheBar(page: Page, flags: Record<string, boolean> = {}, room = 'pub'): Promise<void> {
  await seedSave(page, {
    room,
    act: '1',
    goals: ['arrival', 'go-crows', 'meet-crows'],
    addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell', 'fix-guitar', 'lives-here'],
    stats: content.newStats,
    flags: {
      'crows-explained': true,
      'crows-marked': true,
      'talked-sheryl-caw': true,
      'talked-second-crow': true,
      'talked-third-crow': true,
      ...flags,
    },
    inventory: { items: ['broken-guitar', 'map'], pickedUp: ['map'] },
  });
  await continueGame(page);
}

test('Bob Marrow marks City Hall as the cat chats', async ({ page }) => {
  // Requirement: Objectives and triggers. Small talk with Bob Marrow gives nothing away; once the
  // cat asks to busk, he says it takes a permit from City Hall, and marks it on the map.
  test.setTimeout(120_000);
  const lead = "Easy, brother. You'll need a busking permit from City Hall first. Let me mark it on your map.";
  await stubDialogue(page, (body) => {
    const reply = body.reply ?? '';
    const options = ['Go on.', 'Really?', 'Thanks.'].map((text) => ({ text }));
    if (body.reply === null) return { line: '', options, ended: false };
    if (/busk/i.test(reply)) return { line: lead, options, ended: false, fired: 'mark-city-hall' };
    return { line: 'Sun is out, strings are warm.', options, ended: false };
  });
  await atTheBar(page, {}, content.highStreet);
  await talkTo(page, BOB);
  await expect(conversation(page)).toHaveAccessibleName(BOB);
  await say(page, 'Nice day?');
  await expect(conversation(page)).toContainText('strings are warm');
  await say(page, 'Can I busk here with you?');
  await expect(conversation(page)).toContainText('busking permit from City Hall');
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await skipLines(page);
  await openMap(page);
  await expect(hotspot(page, content.places.cityHall)).toBeAttached();
});

test('The bartender and Bob Marrow without the AI', async ({ page }) => {
  // Requirement: Triggers without the AI. The broken guitar used on the bartender sets off her
  // hint, the music shop. Bob Marrow's panel offers asking to busk, and the map then marks City Hall.
  test.setTimeout(180_000);
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 503, body: '' }));
  await atTheBar(page);
  await useItemOn(page, content.brokenGuitar, content.bartender);
  await expect(game(page)).toHaveAttribute('data-say', /music shop on the High Street/i, { timeout: 15_000 });
  await stubDialogue(page, withoutTheModel('Bob Marrow seems lost in thought for a moment.', 'unavailable'));
  await atTheBar(page, {}, content.highStreet);
  await talkTo(page, BOB);
  await conversation(page).getByRole('button', { name: /Can I busk here with you\?/ }).click();
  await expect(game(page)).toHaveAttribute('data-say', /busking permit from City Hall/i, { timeout: 15_000 });
  await skipLines(page);
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await openMap(page);
  await expect(hotspot(page, content.places.cityHall)).toBeAttached();
});

/** In the coach station after the Arrival, a free map taken from the stand, not marked yet. */
async function withAnUnmarkedMap(page: Page): Promise<void> {
  await arrive(page);
  await clickHotspot(page, content.mapStand);
  await expect(inventoryItem(page, content.mapItem)).toBeAttached();
  await skipLines(page);
}

test('The cop marks the map once it is handed to him', async ({ page }) => {
  // Requirement: Objectives and triggers. Asked the way, the cop won't give it in words: he asks
  // for the map; handed it, he marks The Three Crows on it, setting off his trigger, and the way
  // out opens the map. Saying he has a map is not enough.
  test.setTimeout(120_000);
  await stubDialogue(
    page,
    crowSays([
      [/where/i, "Directions out loud? Not on my beat, son. Hand me that map and I'll mark it. Properly."],
      [/here you go/i, "There: The Three Crows. I've drawn three crows on it. Accuracy is the law, son.", 'answer-crows-pub'],
    ]),
  );
  await withAnUnmarkedMap(page);
  await clickHotspot(page, content.cop);
  await expect(conversation(page)).toHaveAccessibleName(content.cop);
  await say(page, 'Where are The Three Crows?');
  await expect(conversation(page)).toContainText('Hand me that map');
  await say(page, 'Here you go, my map.');
  await expect(conversation(page)).toContainText("I've drawn three crows on it.");
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await skipLines(page);
  await clickHotspot(page, content.wayOut);
  await expect(game(page)).toHaveAttribute('data-scene', content.map, { timeout: 10_000 });
  await expect(hotspot(page, content.places.pub)).toBeAttached();
});

test('Without the AI, the map handed to the cop', async ({ page }) => {
  // Requirement: Triggers without the AI. The map used on the cop sets off his trigger: he marks
  // The Three Crows on it, and the way out opens the map.
  test.setTimeout(120_000);
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 503, body: '' }));
  await withAnUnmarkedMap(page);
  await useItemOn(page, content.mapItem, content.cop);
  await expect(game(page)).toHaveAttribute('data-say', /three little crows on it/i, { timeout: 15_000 });
  await skipLines(page);
  await clickHotspot(page, content.wayOut);
  await expect(game(page)).toHaveAttribute('data-scene', content.map, { timeout: 10_000 });
});

/** In the Mayor's office, met her already, her office on the map: carrying `items`. */
async function atTheMayors(page: Page, items: string[]): Promise<void> {
  await seedSave(page, {
    room: 'mayors-office',
    act: '1',
    goals: ['arrival', 'go-crows', 'meet-crows'],
    addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell', 'fix-guitar'],
    stats: content.newStats,
    flags: { 'crows-explained': true, 'crows-marked': true, 'mayor-lead': true, 'talked-mayor': true },
    inventory: { items, pickedUp: ['map'] },
  });
  await continueGame(page);
}

/** In the music shop, the dog gone with the last string: carrying `items`, with `flags`. */
async function inTheMusicShop(page: Page, items: string[], flags: Record<string, boolean> = {}): Promise<void> {
  await seedSave(page, {
    room: 'music-shop',
    act: '1',
    goals: ['arrival', 'go-crows', 'meet-crows'],
    addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell', 'fix-guitar'],
    // The 20 from the chef, which pays for the repair.
    stats: { ...content.newStats, money: 20 },
    flags: {
      'crows-explained': true,
      'crows-marked': true,
      'dog-left': true,
      'last-string-bought': true,
      'string-sold-out': true,
      ...flags,
    },
    inventory: { items, pickedUp: ['map'] },
  });
  await continueGame(page);
}

test('The Mayor grants her approval when shown the flat key, and the hairbrush gives the mane string', async ({ page }) => {
  // Requirement: Objectives and triggers. The Mayor only grants her approval once the cat has the
  // keys to a flat in Punland; meanwhile her hairbrush by the makeup station yields a mane string.
  test.setTimeout(120_000);
  await stubDialogue(
    page,
    crowSays([
      [/gig/i, "One gig and the next coach home? Then no approval for you, darling."],
      [/approval|key|flat/i, "A key to your own flat on Gutter Lane! Here is my official approval.", 'gave-mane'],
    ]),
  );
  await atTheMayors(page, ['broken-guitar', 'map', 'gutter-lane-key']);
  // Plucking a golden mane hair from her hairbrush gives mane-string directly.
  await clickHotspot(page, /hairbrush/i);
  await skipLines(page);
  await expect(inventoryItem(page, content.maneString)).toBeAttached({ timeout: 15_000 });
  // Talking to the Mayor with the flat key grants mayors-approval.
  // Through her button: she stands behind her desk, which covers the middle of her.
  await talkTo(page, content.mayor);
  await expect(conversation(page)).toHaveAccessibleName(content.mayor);
  await say(page, "I'm only here for a gig tonight.");
  await expect(conversation(page)).toContainText('no approval for you');
  await say(page, "Here's the key to my flat on Gutter Lane — may I have your approval?");
  await expect(conversation(page)).toContainText('official approval');
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await expect(inventoryItem(page, /mayor's approval/i)).toBeAttached({ timeout: 15_000 });
});

test('Without the AI, the Mayor grants her approval when shown the flat key', async ({ page }) => {
  // Requirement: Triggers without the AI. The flat key used on the Mayor sets off her
  // trigger: she gives the cat her official seal of approval.
  test.setTimeout(90_000);
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 503, body: '' }));
  await atTheMayors(page, ['broken-guitar', 'map', 'gutter-lane-key']);
  // Through her button: she stands behind her desk, which covers the middle of her.
  await holdItem(page, /key to gutter lane/i);
  await talkTo(page, content.mayor);
  await expect(game(page)).toHaveAttribute('data-say', /official seal/i, { timeout: 15_000 });
  await expect(inventoryItem(page, /mayor's approval/i)).toBeAttached({ timeout: 15_000 });
});

test('Mr P. Ano takes the guitar in, and strings it once handed the Mayor\'s hair', async ({ page }) => {
  // Requirement: Objectives and triggers. Handed the broken guitar, Mr P. Ano takes it in for a
  // repair ticket and says it needs a string; handed the Mayor's hair later, he strings it, and
  // "Fix the guitar" is reached.
  test.setTimeout(120_000);
  await stubDialogue(
    page,
    crowSays([
      [/fix|mend/i, 'Hand her over, love, and let me have a look.'],
      [/here it is/i, "Leave her with me, here's your ticket. But she needs a string. A very long mane, say.", 'took-guitar'],
    ]),
  );
  await inTheMusicShop(page, ['broken-guitar', 'map']);
  await clickHotspot(page, content.shopOwner);
  await expect(conversation(page)).toHaveAccessibleName(content.shopOwner);
  await say(page, 'Can you fix my guitar?');
  await expect(conversation(page)).toContainText('Hand her over');
  await expect(inventoryItem(page, content.brokenGuitar)).toBeAttached();
  await say(page, 'Here it is.');
  await expect(conversation(page)).toContainText("here's your ticket");
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await expect(inventoryItem(page, content.repairTicket)).toBeAttached({ timeout: 15_000 });
  await expect(inventoryItem(page, content.brokenGuitar)).toHaveCount(0);
});

test('Mr P. Ano hands back the strung guitar for twenty', async ({ page }) => {
  // Requirement: Objectives and triggers. The guitar on his bench strung with the Mayor's hair:
  // paid his twenty, he hands it back, mended, and the music shop's mend is reached.
  test.setTimeout(120_000);
  await stubDialogue(
    page,
    crowSays([[/twenty/i, 'Twenty, lovely. There she is: mended, strung and in tune.', 'mended-guitar']]),
  );
  await inTheMusicShop(page, ['map', 'repair-ticket'], { 'guitar-at-shop': true, 'mane-given': true, 'guitar-strung': true });
  await clickHotspot(page, content.shopOwner);
  await expect(conversation(page)).toHaveAccessibleName(content.shopOwner);
  await say(page, "Here's your twenty for the guitar.");
  await expect(conversation(page)).toContainText('mended, strung and in tune');
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await expect(inventoryItem(page, content.guitar)).toBeAttached({ timeout: 15_000 });
  await expect(inventoryItem(page, content.repairTicket)).toHaveCount(0);
  await expectReached(page, 'shop-mend');
});

test('Without the AI, the guitar and the hair brought to Mr P. Ano together', async ({ page }) => {
  // Requirement: Triggers without the AI. The Mayor's hair used on Mr P. Ano sets off his
  // trigger: the guitar the cat brought with it is strung, and the chef's twenty pays for it.
  // The guitar alone, he asks what to string it with.
  test.setTimeout(90_000);
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 503, body: '' }));
  await inTheMusicShop(page, ['broken-guitar', 'map', 'mane-string', 'ingredient-money'], { 'mane-given': true });
  await useItemOn(page, content.brokenGuitar, content.shopOwner);
  await expect(game(page)).toHaveAttribute('data-say', /what am I meant to string it with/i, { timeout: 15_000 });
  await skipLines(page);
  await useItemOn(page, content.maneString, content.shopOwner);
  await expect(game(page)).toHaveAttribute('data-say', /strung and in tune/i, { timeout: 15_000 });
  await skipLines(page);
  await expect(inventoryItem(page, content.brokenGuitar)).toHaveCount(0);
  await useItemOn(page, /^twenty punds$/i, content.shopOwner);
  await expect(inventoryItem(page, content.guitar)).toBeAttached({ timeout: 15_000 });
  await expectReached(page, 'fix-guitar');
});

// Dialogue spec, "Never silent while a character holds what you need", "The end of a conversation
// is clear" and "Milk at the bar". The backend is stubbed: a turn it answers without the model
// carries the reason, and the panel offers what the character still holds.

/** The backend answering without the model, for `reason`: the character's canned line, ended. */
const withoutTheModel = (line: string, reason: string) => () => ({ line, options: [], ended: true, reason });

/**
 * Talks to the bartender through her hotspot's button: the crows walk their rounds along the bar,
 * and a click on the room could land on one walking past in front of her.
 */
async function talkToBartender(page: Page): Promise<void> {
  await expect(hotspot(page, content.bartender)).toBeAttached({ timeout: 30_000 });
  await hotspot(page, content.bartender).dispatchEvent('click');
  await expect(conversation(page)).toHaveAccessibleName(content.bartender, { timeout: 30_000 });
}

test('The cop when the AI is out for the day', async ({ page }) => {
  // Requirement: Never silent while a character holds what you need. The day's budget is spent:
  // the cop gives his canned line, the panel says why and offers the map, and picked, it is marked.
  test.setTimeout(120_000);
  await stubDialogue(page, withoutTheModel('The beetroot cop taps his badge: Move along.', 'budget'));
  await withAnUnmarkedMap(page);
  await clickHotspot(page, content.cop);
  await expect(conversation(page)).toContainText('Move along.');
  await expect(conversation(page)).toContainText(/resting for today/i);
  await expect(conversation(page)).toContainText('You can still show or ask for what you need.');
  await expect(conversation(page).getByRole('textbox')).toBeHidden();
  await conversation(page).getByRole('button', { name: 'Show: Map' }).click();
  // What showing it sets off is said in the chat drawer (dialogue spec, "One place for a chat").
  await expect(game(page)).toHaveAttribute('data-say', /three little crows on it/i, { timeout: 15_000 });
  await expect(conversation(page)).toContainText(/three little crows on it/i);
  await skipLines(page);
  await clickHotspot(page, content.wayOut);
  await expect(game(page)).toHaveAttribute('data-scene', content.map, { timeout: 10_000 });
});

test('The backend out of reach', async ({ page }) => {
  // Requirement: Never silent while a character holds what you need, and The end of a
  // conversation is clear. No turn at all, and she has already poured the milk and offered the
  // job (so she holds no remaining offline offers): the bartender is lost in thought, the panel
  // says why and that the conversation is over.
  test.setTimeout(90_000);
  // Not an error status: the browser would log it, and the fixture fails on console errors.
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 200, contentType: 'application/json', body: '"down"' }));
  await inThePub(page, [], { 'milk-served': true, 'job-offered': true });
  await talkToBartender(page);
  await expect(conversation(page)).toContainText(/lost in thought/i);
  await expect(conversation(page)).toContainText(/can't reach the improvised chat/i);
  await expect(conversation(page)).toContainText('The conversation is over.');
  await expect(conversation(page).getByRole('textbox')).toBeHidden();
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await expect(conversation(page)).toBeHidden();
});

test('The character ends it', async ({ page }) => {
  // Requirement: The end of a conversation is clear.
  test.setTimeout(90_000);
  await stubDialogue(page, (body) =>
    body.reply === null
      ? { line: '', options: OPTIONS, ended: false }
      : { line: "That's me done, kid.", options: [], ended: true },
  );
  await inThePub(page);
  await talkToBartender(page);
  await say(page, 'Bye then.');
  await expect(conversation(page)).toContainText("That's me done, kid.");
  await expect(conversation(page)).toContainText('The conversation is over.');
  await expect(conversation(page).getByRole('textbox')).toBeHidden();
  await expect(conversation(page).getByRole('button', { name: 'Leave' })).toBeVisible();
});

test('Ordering milk', async ({ page }) => {
  // Requirement: Milk at the bar. Asked for one, the bartender pours a Milktini (her trigger); the
  // cat drinks it by using it, and it is gone.
  test.setTimeout(90_000);
  await stubDialogue(page, (body) => {
    if (body.reply === null || !/milk/i.test(body.reply)) return { line: 'Evening, kid.', options: OPTIONS, ended: false };
    return { line: 'One milk, no ice. Purr-fectly chilled.', options: OPTIONS, ended: false, fired: 'serve-milk' };
  });
  await inThePub(page, []);
  await talkToBartender(page);
  await say(page, 'Could I get a glass of milk?');
  await expect(conversation(page)).toContainText('Purr-fectly chilled');
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  // The inventory is inert during a conversation, out of the accessibility tree until it ends.
  await expect(inventoryItem(page, /milktini/i)).toBeAttached();
  await clickItem(page, /milktini/i);
  await expect(game(page)).toHaveAttribute('data-say', /signature drink/i, { timeout: 15_000 });
  await expect(inventoryItem(page, /milktini/i)).toHaveCount(0);
});

test('Milk without the AI', async ({ page }) => {
  // Requirement: Milk at the bar, and Never silent while a character holds what you need. The
  // player's AI turns for the day are used up: her Milktini can still be ordered, said as written.
  test.setTimeout(90_000);
  await stubDialogue(page, withoutTheModel('The bartender flicks her tail: busy night, kid.', 'turns'));
  await inThePub(page, []);
  await talkToBartender(page);
  await expect(conversation(page)).toContainText(/all your improvised chat for today/i);
  await conversation(page).getByRole('button', { name: 'Could I get a Milktini?' }).click();
  await expect(game(page)).toHaveAttribute('data-say', /one house milktini/i, { timeout: 15_000 });
  await expect(inventoryItem(page, /milktini/i)).toBeAttached();
  // A repeat order: no second glass. (She may still have the job to offer, so the talk can go on.)
  await skipLines(page);
  await talkToBartender(page);
  await expect(conversation(page)).toContainText(/busy night, kid/i);
  await expect(conversation(page).getByRole('button', { name: /Milktini/ })).toHaveCount(0);
  await expect(inventoryItem(page, /milktini/i)).toHaveCount(1);
});

test('Show mid-chat fires Sheryl saw-working-guitar without the AI judging it', async ({ page }) => {
  // Requirement: Showing a character an item. In the middle of a chat with Sheryl, Show -> Map
  // gets an in-character reaction and no fire; Show -> Guitar fires saw-working-guitar even with
  // the model stubbed never to fire, and Sheryl voices her reaction.
  test.setTimeout(120_000);
  const asked: { reply: string | null; showing?: string; fired?: string }[] = [];
  await stubDialogue(page, (body) => {
    asked.push({
      reply: body.reply,
      ...(body.showing !== undefined && { showing: body.showing }),
      ...(body.fired !== undefined && { fired: body.fired }),
    });
    if (body.reply === null && !body.showing) return { line: '', options: OPTIONS, ended: false };
    if (body.showing === 'Map') return { line: "A lovely map, darling, but I'm not a travel agent.", options: OPTIONS, ended: false };
    if (body.showing === 'Guitar') return { line: 'Oh, now that gleams! You have my yes, darling.', options: OPTIONS, ended: false };
    return { line: 'Show me the guitar, honey.', options: OPTIONS, ended: false };
  });
  await inThePub(page, ['guitar', 'map']);
  await talkTo(page, content.sherylCaw);
  await expect(conversation(page)).toHaveAccessibleName(content.sherylCaw);
  await say(page, 'I fixed my guitar!');
  await expect(conversation(page)).toContainText('Show me the guitar, honey.');

  // Show an unrelated item: in-character reaction, no fire.
  await conversation(page).getByRole('button', { name: 'Show', exact: true }).click();
  await page.screenshot({ path: test.info().outputPath('show-tray.png') });
  await conversation(page).getByRole('list', { name: 'Items to show' }).getByRole('button', { name: 'Map' }).click();
  await expect(conversation(page)).toContainText('not a travel agent');
  await expect(game(page)).not.toHaveAttribute('data-goals', /(^| )working-guitar( |$)/);
  expect(asked.at(-1)).toEqual({ reply: null, showing: 'Map' });

  // Show the working guitar: fires saw-working-guitar deterministically even though the stub never returns `fired`.
  await conversation(page).getByRole('button', { name: 'Show', exact: true }).click();
  await conversation(page).getByRole('list', { name: 'Items to show' }).getByRole('button', { name: 'Guitar' }).click();
  await expect(conversation(page)).toContainText('You have my yes, darling.');
  await expectReached(page, 'working-guitar');
  expect(asked.at(-1)).toEqual({ reply: null, showing: 'Guitar', fired: 'saw-working-guitar' });
});

test('Show mid-chat works with the AI off', async ({ page }) => {
  // Requirement: Showing a character an item. With the AI unavailable, Show -> Guitar still fires
  // saw-working-guitar and plays Sheryl's trigger line in the panel.
  test.setTimeout(120_000);
  await stubDialogue(page, withoutTheModel('Sheryl Caw flicks a feather: show me what you have got.', 'turns'));
  await inThePub(page, ['guitar', 'map']);
  await talkTo(page, content.sherylCaw);
  await expect(conversation(page)).toHaveAccessibleName(content.sherylCaw);
  await expect(conversation(page)).toContainText('show me what you have got');
  await conversation(page).getByRole('button', { name: 'Show', exact: true }).click();
  await conversation(page).getByRole('list', { name: 'Items to show' }).getByRole('button', { name: 'Guitar' }).click();
  await expect(conversation(page)).toContainText("Now that's a proper guitar. You've got Sheryl Caw's yes.");
  await expectReached(page, 'working-guitar');
});

test('Show unrelated item mid-chat with the AI off says its noUse line and keeps chatting', async ({ page }) => {
  // Requirement: Showing a character an item (without the AI). Showing an unrelated item mid-chat
  // plays its noUse line in the panel and keeps the conversation open.
  test.setTimeout(120_000);
  await stubDialogue(page, withoutTheModel('Sheryl Caw flicks a feather: show me what you have got.', 'turns'));
  await inThePub(page, ['guitar', 'map']);
  await talkTo(page, content.sherylCaw);
  await expect(conversation(page)).toHaveAccessibleName(content.sherylCaw);
  await expect(conversation(page)).toContainText('show me what you have got');

  // Show an unrelated item: Map's noUse line appears, nothing fires, and the chat stays open.
  await conversation(page).getByRole('button', { name: 'Show', exact: true }).click();
  await conversation(page).getByRole('list', { name: 'Items to show' }).getByRole('button', { name: 'Map' }).click();
  await expect(conversation(page)).toContainText("I don't think it's lost.");
  await expect(game(page)).not.toHaveAttribute('data-goals', /(^| )working-guitar( |$)/);
  await expect(conversation(page)).not.toContainText('The conversation is over.');
  await expect(conversation(page).getByRole('button', { name: 'Show', exact: true })).toBeVisible();

  // The chat continues: showing the working guitar next still fires saw-working-guitar.
  await conversation(page).getByRole('button', { name: 'Show', exact: true }).click();
  await conversation(page).getByRole('list', { name: 'Items to show' }).getByRole('button', { name: 'Guitar' }).click();
  await expect(conversation(page)).toContainText("Now that's a proper guitar. You've got Sheryl Caw's yes.");
  await expectReached(page, 'working-guitar');
});
