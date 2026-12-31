import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';
import {
  arrive,
  characterPattern,
  clickHotspot,
  clickItem,
  content,
  continueGame,
  conversation,
  expectReached,
  game,
  goal,
  goalNamed,
  having,
  holdItem,
  hotspot,
  hotspotIn,
  hotspotNamed,
  inventoryItem,
  itemIn,
  itemNamed,
  itemNoUse,
  itemText,
  knowledgeLine,
  lineAt,
  nodeIn,
  nodeLine,
  openMap,
  pickNext,
  seedSave,
  talkTo,
  skipLines,
  stubDialogue,
  triggerAsk,
  triggerLine,
  useItemOn,
  finishMarking,
  pickEach,
} from './play';

// Acceptance tests for openspec/specs/dialogue/spec.md, "Objectives and triggers", "Act 1
// conversations" (written ones, whose replies the player picks) and "Triggers without the AI": Sheryl Caw turns the broken guitar down, Edgar Allan Caw asks for a song of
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
  // Requirement: Act 1 conversations. Asked what it takes to get her yes, Sheryl turns the
  // broken guitar down, and "Fix the guitar" appears. It is a written chat: no turn is the AI's.
  test.setTimeout(90_000);
  let turns = 0;
  await stubDialogue(page, () => {
    turns += 1;
    return { line: 'Caw.', options: OPTIONS, ended: false };
  });
  await inThePub(page);
  await expect(goal(page, goalNamed('fix-guitar'))).toHaveCount(0);
  await talkTo(page, content.sherylCaw);
  await expect(conversation(page)).toHaveAccessibleName(content.sherylCaw, { timeout: 30_000 });
  await pickNext(page, 'sheryl-caw-act1', 'ask-sheryl-branch', 'start');
  await pickEach(page, 'sheryl-caw-act1', ['ask-sheryl-2', 'ask-sheryl-3']);
  await expect(conversation(page)).toContainText(nodeLine('sheryl-caw-act1', 'ask-sheryl-3'));
  await expect(goal(page, goalNamed('fix-guitar'))).not.toBeChecked({ timeout: 20_000 });
  // The chat goes on until the cat leaves her to it.
  await pickNext(page, 'sheryl-caw-act1', 'start', 'ask-sheryl-c3');
  await pickNext(page, 'sheryl-caw-act1', null, 'start');
  await expect(conversation(page)).toBeHidden({ timeout: 15_000 });
  expect(turns).toBe(0);
});

test('Without the AI, the broken guitar shown to Sheryl', async ({ page }) => {
  // Requirement: Triggers without the AI. Using the broken guitar on Sheryl Caw sets off her
  // trigger: she says it is broken, and "Fix the guitar" appears.
  test.setTimeout(90_000);
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 503, body: '' }));
  await inThePub(page);
  await useItemOn(page, content.brokenGuitar, content.sherylCaw);
  await expect(game(page)).toHaveAttribute('data-say', triggerLine('sheryl-caw', 'saw-broken-guitar'), { timeout: 15_000 });
  await expect(goal(page, goalNamed('fix-guitar'))).not.toBeChecked({ timeout: 20_000 });
});

const OPTIONS = ['Okay.', 'Hm.', 'Bye.'].map((text) => ({ text }));
test('Edgar asks for a song of his own once the cat asks for his yes', async ({ page }) => {
  // Requirement: Act 1 conversations. Edgar Allan Caw tells his condition only when asked for his
  // yes, and "Bring Edgar Allan Caw a song of my own" appears.
  test.setTimeout(90_000);
  await inThePub(page);
  await talkTo(page, content.secondCrow);
  await expect(conversation(page)).toHaveAccessibleName(content.secondCrow, { timeout: 30_000 });
  await expect(goal(page, goalNamed('own-song'))).toHaveCount(0);
  await pickNext(page, 'second-crow-act1', 'ask-edgar-branch', 'start');
  await pickEach(page, 'second-crow-act1', ['ask-edgar-2', 'ask-edgar-3']);
  await expect(conversation(page)).toContainText(nodeLine('second-crow-act1', 'ask-edgar-3'));
  await expect(goal(page, goalNamed('own-song'))).not.toBeChecked({ timeout: 20_000 });
});

test('Edgar hears a song the cat swears is his own, and agrees', async ({ page }) => {
  // Requirement: Act 1 conversations. Carrying the Song Master's song, the cat sings it to Edgar
  // as his own: the song of his own is reached and with it Edgar's goal.
  test.setTimeout(90_000);
  // The Song Master's lesson, which the cheese got him into, is behind him.
  await inThePub(page, ['guitar', 'master-song'], {}, ['bring-cheese']);
  await talkTo(page, content.secondCrow);
  await expect(conversation(page)).toHaveAccessibleName(content.secondCrow, { timeout: 30_000 });
  await expect(game(page)).not.toHaveAttribute('data-goals', /(^| )own-song( |$)/);
  await pickNext(page, 'second-crow-act1', 'ret-song-1', 'start');
  await pickEach(page, 'second-crow-act1', ['ret-song-2', 'ret-song-3']);
  await expect(conversation(page)).toContainText(nodeLine('second-crow-act1', 'ret-song-3'), { timeout: 30_000 });
  await expectReached(page, 'convince-edgar');
});

/** Everything Russell's goal holds but the proof itself: the approval, the job and the address. */
const russellsOtherGoals = ['get-approval', 'do-chores', 'hired', 'get-job', 'get-address'];

test('Russell sees the Mayor\'s approval, and vouches for the cat', async ({ page }) => {
  // Requirement: Act 1 conversations. Shown the Mayor's approval once the cat has a job and a
  // room in town, Russell Caw has his proof that the cat lives here, and with it his goal is reached.
  test.setTimeout(90_000);
  await inThePub(page, ['guitar', 'mayors-approval', 'gutter-lane-key'], { 'room-rented': true }, russellsOtherGoals);
  await talkTo(page, content.thirdCrow);
  await expect(conversation(page)).toHaveAccessibleName(content.thirdCrow, { timeout: 30_000 });
  await expect(game(page)).not.toHaveAttribute('data-goals', /(^| )lives-here( |$)/);
  await pickNext(page, 'third-crow-act1', 'ret-seal-1', 'start');
  await pickEach(page, 'third-crow-act1', ['ret-seal-2', 'ret-seal-3']);
  await expect(conversation(page)).toContainText(nodeLine('third-crow-act1', 'ret-seal-3'), { timeout: 30_000 });
  await expectReached(page, 'convince-russell');
});

test('Without the AI, the crows ask for their conditions and agree to the items shown', async ({ page }) => {
  // Requirement: Triggers without the AI. The broken guitar used on Edgar and on Russell sets off
  // each one's asking trigger.
  test.setTimeout(120_000);
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 503, body: '' }));
  await inThePub(page);
  await useItemOn(page, content.brokenGuitar, content.secondCrow);
  await expect(game(page)).toHaveAttribute('data-say', triggerLine('second-crow', 'asked-for-song'), { timeout: 15_000 });
  await expect(goal(page, goalNamed('own-song'))).not.toBeChecked({ timeout: 20_000 });
  await useItemOn(page, content.brokenGuitar, content.thirdCrow);
  await expect(game(page)).toHaveAttribute('data-say', triggerLine('third-crow', 'asked-for-proof'), { timeout: 15_000 });
  await expect(goal(page, goalNamed('lives-here'))).not.toBeChecked({ timeout: 20_000 });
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

const BOB = characterPattern('bob-marrow');
/** The cat's replies from Bob's asking for a permit to City Hall marked on the map. */
const BUSK_PERMIT = ['busk-permit-2', 'busk-permit-5', 'busk-permit-6'] as const;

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
  // Requirement: Act 1 conversations. Small talk with Bob Marrow gives nothing away; once the
  // cat asks to busk, he says it takes a permit from City Hall, and marks it on the map.
  test.setTimeout(120_000);
  await atTheBar(page, {}, content.highStreet);
  await talkTo(page, BOB);
  await expect(conversation(page)).toHaveAccessibleName(BOB, { timeout: 30_000 });
  await pickNext(page, 'bob-marrow-act1', 'herbs-1', 'start');
  await expect(conversation(page)).toContainText(nodeLine('bob-marrow-act1', 'herbs-1'));
  await expect(conversation(page)).not.toContainText(nodeLine('bob-marrow-act1', 'busk-permit-1'));
  await pickNext(page, 'bob-marrow-act1', 'start', 'herbs-c1');
  await pickNext(page, 'bob-marrow-act1', 'busk-ask', 'start');
  await expect(conversation(page)).toContainText(nodeLine('bob-marrow-act1', 'busk-permit-1'));
  await pickEach(page, 'bob-marrow-act1', BUSK_PERMIT);
  await pickNext(page, 'bob-marrow-act1', 'start', 'busk-no-guitar-c1');
  await pickNext(page, 'bob-marrow-act1', null, 'start');
  await skipLines(page);
  await openMap(page);
  await expect(hotspot(page, content.places.cityHall)).toBeAttached();
});

test('The bartender and Bob Marrow without the AI', async ({ page }) => {
  // Requirement: Triggers without the AI. The broken guitar used on the bartender sets off her
  // hint, the music shop. Bob Marrow, asked in his written chat to busk, marks City Hall on the map.
  test.setTimeout(180_000);
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 503, body: '' }));
  await atTheBar(page);
  await useItemOn(page, content.brokenGuitar, content.bartender);
  await expect(game(page)).toHaveAttribute('data-say', knowledgeLine('shop-strings'), { timeout: 15_000 });
  await atTheBar(page, {}, content.highStreet);
  await talkTo(page, BOB);
  await pickNext(page, 'bob-marrow-act1', 'busk-ask', 'start');
  await pickEach(page, 'bob-marrow-act1', BUSK_PERMIT);
  await pickNext(page, 'bob-marrow-act1', 'start', 'busk-no-guitar-c1');
  await pickNext(page, 'bob-marrow-act1', null, 'start');
  await skipLines(page);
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
  // Requirement: Act 1 conversations. Asked the way without a map, the cop owns up to being
  // hopeless with left and right and points to the free maps; asked again with one, he marks The Three Crows on
  // it, and the way out opens the map.
  test.setTimeout(150_000);
  await arrive(page);
  await talkTo(page, content.cop);
  await expect(conversation(page)).toHaveAccessibleName(content.cop, { timeout: 30_000 });
  await pickNext(page, 'cop-act1', 'mark-map-branch', 'start');
  await pickEach(page, 'cop-act1', ['no-map-2', 'no-map-3']);
  await expect(conversation(page)).toContainText(nodeLine('cop-act1', 'no-map-3'));
  await pickNext(page, 'cop-act1', null, 'start');
  await expect(conversation(page)).toBeHidden({ timeout: 15_000 });
  await clickHotspot(page, content.mapStand);
  await expect(inventoryItem(page, content.mapItem)).toBeAttached();
  await talkTo(page, content.cop);
  await pickNext(page, 'cop-act1', 'mark-map-branch', 'start');
  await expect(conversation(page)).toContainText(nodeLine('cop-act1', 'has-map-mark'));
  await finishMarking(page);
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
  await expect(game(page)).toHaveAttribute('data-say', nodeLine('cop-act1', 'has-map-mark'), { timeout: 15_000 });
  await finishMarking(page);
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
  // Requirement: Act 1 conversations. The Mayor only grants her approval once the cat has the
  // keys to a flat in Punland; meanwhile her hairbrush by the makeup station yields a mane string.
  test.setTimeout(120_000);
  await atTheMayors(page, ['broken-guitar', 'map', 'gutter-lane-key']);
  // Plucking a golden mane hair from her hairbrush gives mane-string directly.
  await clickHotspot(page, hotspotNamed('mayors-office', 'hairbrush'));
  await skipLines(page);
  await expect(inventoryItem(page, content.maneString)).toBeAttached({ timeout: 15_000 });
  // Talking to the Mayor with the flat key grants mayors-approval.
  // Through her button: she stands behind her desk, which covers the middle of her.
  await talkTo(page, content.mayor);
  await expect(conversation(page)).toHaveAccessibleName(content.mayor, { timeout: 30_000 });
  await pickEach(page, 'mayor-act1', ['m-key-1', 'm-key-2', 'm-key-3']);
  await expect(game(page)).toHaveAttribute('data-say', nodeLine('mayor-act1', 'm-key-3'), { timeout: 15_000 });
  await pickNext(page, 'mayor-act1', 'm-key-4');
  await skipLines(page);
  await expect(inventoryItem(page, content.mayorsApproval)).toBeAttached({ timeout: 15_000 });
});

test('Without the AI, the Mayor grants her approval when shown the flat key', async ({ page }) => {
  // Requirement: Triggers without the AI. The flat key used on the Mayor sets off her
  // trigger: she gives the cat her official seal of approval.
  test.setTimeout(90_000);
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 503, body: '' }));
  await atTheMayors(page, ['broken-guitar', 'map', 'gutter-lane-key']);
  // Through her button: she stands behind her desk, which covers the middle of her.
  await holdItem(page, itemNamed('gutter-lane-key'));
  await talkTo(page, content.mayor);
  await expect(game(page)).toHaveAttribute('data-say', triggerLine('mayor', 'gave-mane'), { timeout: 15_000 });
  await expect(inventoryItem(page, content.mayorsApproval)).toBeAttached({ timeout: 15_000 });
});

test('Mr P. Ano takes the guitar in, and strings it once handed the Mayor\'s hair', async ({ page }) => {
  // Requirement: Act 1 conversations. Asked to fix the broken guitar, Mr P. Ano takes it in for a
  // repair ticket and says it needs a string; brought the Mayor's hair, he strings it.
  test.setTimeout(150_000);
  await inTheMusicShop(page, ['broken-guitar', 'map']);
  await clickHotspot(page, content.shopOwner);
  await expect(conversation(page)).toHaveAccessibleName(content.shopOwner, { timeout: 30_000 });
  await pickEach(page, 'shop-owner-act1', ['p-take-1', 'p-take-2', 'p-take-3', 'p-take-4']);
  await expect(game(page)).toHaveAttribute('data-say', nodeLine('shop-owner-act1', 'p-take-4'), { timeout: 30_000 });
  await skipLines(page);
  await expect(inventoryItem(page, content.repairTicket)).toBeAttached({ timeout: 15_000 });
  await expect(inventoryItem(page, content.brokenGuitar)).toHaveCount(0);

  await inTheMusicShop(page, ['map', 'repair-ticket', 'mane-string'], { 'guitar-at-shop': true, 'mane-given': true });
  await clickHotspot(page, content.shopOwner);
  await pickEach(page, 'shop-owner-act1', ['p-string-1', 'p-string-2', 'p-string-3', 'p-string-4']);
  await expect(conversation(page)).toContainText(nodeLine('shop-owner-act1', 'p-string-4'), { timeout: 30_000 });
  await pickNext(page, 'shop-owner-act1', null, 'start');
  await expect(inventoryItem(page, content.maneString)).toHaveCount(0);
  await expectReached(page, 'new-string');
});

test('Mr P. Ano hands back the strung guitar for twenty', async ({ page }) => {
  // Requirement: Act 1 conversations. The guitar on his bench strung with the Mayor's hair:
  // paid his twenty, he hands it back, mended, and the music shop's mend is reached.
  test.setTimeout(120_000);
  await inTheMusicShop(page, ['map', 'repair-ticket'], { 'guitar-at-shop': true, 'mane-given': true, 'guitar-strung': true });
  await clickHotspot(page, content.shopOwner);
  await expect(conversation(page)).toHaveAccessibleName(content.shopOwner, { timeout: 30_000 });
  await pickNext(page, 'shop-owner-act1', 'p-pay-branch', 'start');
  await pickNext(page, 'shop-owner-act1', 'p-pay-own-2');
  await expect(game(page)).toHaveAttribute('data-say', lineAt(nodeIn('shop-owner-act1', 'a-pay-own'), 0), { timeout: 30_000 });
  await skipLines(page);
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
  await expect(game(page)).toHaveAttribute(
    'data-say',
    lineAt(having(hotspotIn('music-shop', 'shop-owner').interactions, { has: 'mane-string' }), 0),
    { timeout: 15_000 },
  );
  await skipLines(page);
  await useItemOn(page, content.maneString, content.shopOwner);
  await expect(game(page)).toHaveAttribute('data-say', triggerLine('shop-owner', 'strung-guitar'), { timeout: 15_000 });
  await skipLines(page);
  await expect(inventoryItem(page, content.brokenGuitar)).toHaveCount(0);
  await useItemOn(page, itemNamed('ingredient-money'), content.shopOwner);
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

test('The bartender when the AI is out for the day', async ({ page }) => {
  // Requirement: Never silent while a character holds what you need. The day's budget is spent:
  // she gives her canned line, the panel says why and offers what she still holds, and picked, it plays.
  test.setTimeout(120_000);
  await stubDialogue(page, withoutTheModel('The bartender flicks her tail: busy night, kid.', 'budget'));
  await inThePub(page, []);
  await talkToBartender(page);
  await expect(conversation(page)).toContainText('busy night, kid.');
  await expect(conversation(page)).toContainText(/resting for today/i);
  await expect(conversation(page)).toContainText('You can still show or ask for what you need.');
  await expect(conversation(page).getByRole('textbox')).toBeHidden();
  const serveMilkAsk = triggerAsk('bartender', 'serve-milk');
  const serveMilkLine = triggerLine('bartender', 'serve-milk');
  await conversation(page).getByRole('button', { name: serveMilkAsk }).click();
  // What it sets off is said in the chat drawer (dialogue spec, "One place for a chat").
  await expect(game(page)).toHaveAttribute('data-say', serveMilkLine, { timeout: 15_000 });
  await expect(conversation(page)).toContainText(serveMilkLine);
});

test('The backend out of reach', async ({ page }) => {
  // Requirement: Never silent while a character holds what you need, and The end of a
  // conversation is clear. No turn at all, and she has already poured the milk and offered the
  // job (so she holds no remaining offline offers): the bartender is lost in thought, the panel
  // says why and that the conversation is over.
  test.setTimeout(90_000);
  // This test specifically verifies AI-mode fallback when the dialogue backend is unreachable.
  await page.addInitScript(() => localStorage.setItem('punland.characterAi', 'server'));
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
  // Each turn tells the backend the game in words and which triggers have fired.
  const asked: { state?: { fired?: string[]; story?: { carrying: string[] } } }[] = [];
  await stubDialogue(page, (body) => {
    asked.push(body as (typeof asked)[number]);
    if (body.reply === null || !/milk/i.test(body.reply)) return { line: 'Evening, kid.', options: OPTIONS, ended: false };
    return { line: 'One milk, no ice. Purr-fectly chilled.', options: OPTIONS, ended: false, fired: 'serve-milk' };
  });
  await inThePub(page, ['broken-guitar']);
  await talkToBartender(page);
  await say(page, 'Could I get a glass of milk?');
  await expect(conversation(page)).toContainText('Purr-fectly chilled');
  expect(asked.at(-1)?.state?.story?.carrying).toContain(itemText('broken-guitar'));
  expect(asked.at(-1)?.state?.fired).toEqual([]);
  // Once fired, it is told as fired, and her conversation goes on.
  await say(page, 'Lovely, thanks.');
  await expect.poll(() => asked.at(-1)?.state?.fired).toEqual(['bartender/serve-milk']);
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  // The inventory is inert during a conversation, out of the accessibility tree until it ends.
  const milktini = itemNamed('glass-of-milk');
  await expect(inventoryItem(page, milktini)).toBeAttached();
  await clickItem(page, milktini);
  await expect(game(page)).toHaveAttribute(
    'data-say',
    lineAt(having(itemIn('glass-of-milk').onUse, { set: 'drank-milk' }), 0),
    { timeout: 15_000 },
  );
  await expect(inventoryItem(page, milktini)).toHaveCount(0);
});

test('Milk without the AI', async ({ page }) => {
  // Requirement: Milk at the bar, and Never silent while a character holds what you need. The
  // player's AI turns for the day are used up: her Milktini can still be ordered, said as written.
  test.setTimeout(90_000);
  const serveMilkAsk = triggerAsk('bartender', 'serve-milk');
  const serveMilkLine = triggerLine('bartender', 'serve-milk');
  const milktini = itemNamed('glass-of-milk');
  await stubDialogue(page, withoutTheModel('The bartender flicks her tail: busy night, kid.', 'turns'));
  await inThePub(page, []);
  await talkToBartender(page);
  await expect(conversation(page)).toContainText(/all your improvised chat for today/i);
  await conversation(page).getByRole('button', { name: serveMilkAsk }).click();
  await expect(game(page)).toHaveAttribute('data-say', serveMilkLine, { timeout: 15_000 });
  await expect(inventoryItem(page, milktini)).toBeAttached();
  // A repeat order: no second glass. (She may still have the job to offer, so the talk can go on.)
  await skipLines(page);
  await talkToBartender(page);
  await expect(conversation(page)).toContainText(/busy night, kid/i);
  await expect(conversation(page).getByRole('button', { name: serveMilkAsk })).toHaveCount(0);
  await expect(inventoryItem(page, milktini)).toHaveCount(1);
});

const BILLY = characterPattern('pub-regular-goat');
/** The kitchen's dirty plate, which Billy Gruff licks clean, by its name. */
const PLATE = itemText('dirty-plate');
const MAP = itemText('map');
const LICKED_PLATE = triggerLine('pub-regular-goat', 'licked-plate');

test('Show mid-chat fires a trigger without the AI judging it', async ({ page }) => {
  // Requirement: Showing a character an item. In the middle of a chat with Billy Gruff, whom the AI
  // improvises in Act 1, Show -> Map gets an in-character reaction and no fire; Show -> Plate
  // fires licked-plate even with the model stubbed never to fire, and he voices his reaction.
  test.setTimeout(120_000);
  const asked: { reply: string | null; showing?: string; fired?: string }[] = [];
  await stubDialogue(page, (body) => {
    asked.push({
      reply: body.reply,
      ...(body.showing !== undefined && { showing: body.showing }),
      ...(body.fired !== undefined && { fired: body.fired }),
    });
    if (body.reply === null && !body.showing) return { line: '', options: OPTIONS, ended: false };
    if (body.showing === MAP) return { line: "A map? I'd only eat it. I'm not a travel agent.", options: OPTIONS, ended: false };
    if (body.showing === PLATE) return { line: 'Now that is a plate worth meeting.', options: OPTIONS, ended: false };
    return { line: 'Got anything on you to eat?', options: OPTIONS, ended: false };
  });
  await inThePub(page, ['dirty-plate', 'map']);
  await talkTo(page, BILLY);
  await expect(conversation(page)).toHaveAccessibleName(BILLY, { timeout: 30_000 });
  await say(page, 'Hungry?');
  await expect(conversation(page)).toContainText('Got anything on you to eat?');

  // Show an unrelated item: in-character reaction, no fire.
  await conversation(page).getByRole('button', { name: 'Show', exact: true }).click();
  await page.screenshot({ path: test.info().outputPath('show-tray.png') });
  await conversation(page).getByRole('list', { name: 'Items to show' }).getByRole('button', { name: MAP }).click();
  await expect(conversation(page)).toContainText('not a travel agent');
  await expect(inventoryItem(page, PLATE)).toBeAttached();
  expect(asked.at(-1)).toEqual({ reply: null, showing: MAP });

  // Show the plate: fires licked-plate deterministically even though the stub never returns `fired`.
  await conversation(page).getByRole('button', { name: 'Show', exact: true }).click();
  await conversation(page).getByRole('list', { name: 'Items to show' }).getByRole('button', { name: PLATE }).click();
  await expect(conversation(page)).toContainText('a plate worth meeting');
  await expect(inventoryItem(page, PLATE)).toHaveCount(0, { timeout: 15_000 });
  expect(asked.at(-1)).toEqual({ reply: null, showing: PLATE, fired: 'licked-plate' });
});

test('Show mid-chat works with the AI off', async ({ page }) => {
  // Requirement: Showing a character an item. With the AI unavailable, Show -> Plate still fires
  // licked-plate and plays Billy Gruff's trigger line in the panel.
  test.setTimeout(120_000);
  await stubDialogue(page, withoutTheModel('Billy Gruff chews on nothing: show me what you have got.', 'turns'));
  await inThePub(page, ['dirty-plate', 'map']);
  await talkTo(page, BILLY);
  await expect(conversation(page)).toHaveAccessibleName(BILLY, { timeout: 30_000 });
  await expect(conversation(page)).toContainText('show me what you have got');
  await conversation(page).getByRole('button', { name: 'Show', exact: true }).click();
  await conversation(page).getByRole('list', { name: 'Items to show' }).getByRole('button', { name: PLATE }).click();
  await expect(conversation(page)).toContainText(LICKED_PLATE);
  await expect(inventoryItem(page, PLATE)).toHaveCount(0, { timeout: 15_000 });
});

test('Show unrelated item mid-chat with the AI off says its noUse line and keeps chatting', async ({ page }) => {
  // Requirement: Showing a character an item (without the AI). Showing an unrelated item mid-chat
  // plays its noUse line in the panel and keeps the conversation open.
  test.setTimeout(120_000);
  await stubDialogue(page, withoutTheModel('Billy Gruff chews on nothing: show me what you have got.', 'turns'));
  await inThePub(page, ['dirty-plate', 'map']);
  await talkTo(page, BILLY);
  await expect(conversation(page)).toHaveAccessibleName(BILLY, { timeout: 30_000 });
  await expect(conversation(page)).toContainText('show me what you have got');

  // Show an unrelated item: Map's noUse line appears, nothing fires, and the chat stays open.
  await conversation(page).getByRole('button', { name: 'Show', exact: true }).click();
  await conversation(page).getByRole('list', { name: 'Items to show' }).getByRole('button', { name: MAP }).click();
  await expect(conversation(page)).toContainText(itemNoUse('map'));
  await expect(inventoryItem(page, PLATE)).toBeAttached();
  await expect(conversation(page)).not.toContainText('The conversation is over.');
  await expect(conversation(page).getByRole('button', { name: 'Show', exact: true })).toBeVisible();

  // The chat continues: showing the plate next still fires licked-plate.
  await conversation(page).getByRole('button', { name: 'Show', exact: true }).click();
  await conversation(page).getByRole('list', { name: 'Items to show' }).getByRole('button', { name: PLATE }).click();
  await expect(conversation(page)).toContainText(LICKED_PLATE);
  await expect(inventoryItem(page, PLATE)).toHaveCount(0, { timeout: 15_000 });
});
