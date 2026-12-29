import { expect, test } from './fixtures';
import {
  clickHotspot,
  content,
  continueGame,
  conversation,
  game,
  having,
  hotspot,
  hotspotIn,
  hotspotNamed,
  itemIn,
  itemNamed,
  lineAt,
  seedSave,
  skipLines,
  stubDialogue,
  useItemOn,
  worldIn,
  worldNamed,
  worlds,
} from './play';

// Acceptance tests for the Act 2 opening night in the pub (Alex 2026-12-20): the cat carries the
// glasses back to the bar before the bartender's chat opens (dialogue spec, "An interaction that
// closes the chat before its talk"); Online opens only the next morning, and he
// can't leave the pub that night.

/** Closing up after the first show: every glass cleared, the scarf in the cat's bag. */
const closingUp = (more: { flags?: Record<string, boolean>; items?: string[] } = {}) => ({
  room: 'pub',
  act: '2',
  goals: [],
  addedGoals: ['help-close'],
  flags: {
    'milk-served': true,
    'bartender-upstairs': true,
    'pub-closed': true,
    'closing-started': true,
    'cleared-closing-chips': true,
    'cleared-closing-pint-round': true,
    'cleared-closing-wine': true,
    'cleared-closing-pint-high': true,
    'cleared-closing-milk': true,
    'cleared-closing-pint-booth': true,
    'cleared-closing-pint-long': true,
    'took-scarf': true,
    'lost-box-out': true,
    ...more.flags,
  },
  inventory: { items: ['guitar', 'map', ...(more.items ?? [])], pickedUp: [] },
  stats: { 'music-quality': 60, lyrics: 60, money: 20, followers: 0 },
});

test('The glasses go back on the bar before the bartender chat opens', async ({ page }) => {
  // Requirement: A cutscene may close the chat (an interaction that closes it before its talk).
  test.slow();
  await stubDialogue(page, () => ({ reply: 'So, kid.', reason: null }) as never);
  await seedSave(page, closingUp({ items: ['woolly-scarf'] }) as never);
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'pub');
  const closing = having(hotspotIn('pub', 'lost-and-found').interactions, { flag: 'cleared-closing-pint-long' });
  await useItemOn(page, itemNamed('woolly-scarf'), hotspotNamed('pub', 'lost-and-found'));
  // The last of it done, the cat carries the glasses to the bar in the room, no drawer over it.
  await expect(game(page)).toHaveAttribute('data-say', lineAt(closing, 3), { timeout: 30_000 });
  await expect(conversation(page)).toBeHidden();
  await expect(game(page)).toHaveAttribute('data-say', lineAt(closing, 4), { timeout: 30_000 });
  await expect(conversation(page)).toBeHidden();
  await expect(hotspot(page, hotspotNamed('pub', 'glasses-on-bar'))).toBeAttached({ timeout: 30_000 });
  await page.screenshot({ path: '/tmp/punland-glasses-on-bar.png' });
  // Then the chat opens.
  await expect(conversation(page)).toBeVisible({ timeout: 60_000 });
});

test("Online opens the morning after the phone, and the cat can't leave the pub that night", async ({ page }) => {
  // Requirement: worlds open when their conditions hold (Alex 2026-12-21: not until the morning after
  // he finds the phone); nothing takes him out of the pub before the glasses are in.
  test.slow();
  await seedSave(page, closingUp({ flags: { 'cleared-closing-pint-long': false, 'scarf-boxed': true, 'online-open': true, 'dream-open': true }, items: ['found-phone'] }) as never);
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'pub');
  await expect(worlds(page).getByRole('button', { name: worldNamed('online') })).toBeDisabled();
  // Not out by the map, nor off into a dream (the stairs and kitchen: tests/unit/content/act2-opening-night.test.ts).
  await page.getByRole('button', { name: content.mapItem, exact: true }).click();
  await expect(game(page)).toHaveAttribute(
    'data-say',
    lineAt(having(itemIn('map').onUse, { act: '2' }, { not: { goal: 'help-close' } }), 0),
    { timeout: 20_000 },
  );
  await skipLines(page);
  await worlds(page).getByRole('button', { name: worldNamed('dream') }).click();
  await expect(game(page)).toHaveAttribute(
    'data-say',
    lineAt(having(worldIn('dream').press, { act: '2' }, { not: { goal: 'help-close' } }), 0),
    { timeout: 20_000 },
  );
  await expect(game(page)).toHaveAttribute('data-scene', 'pub');
});

test('The victory party plays in Act 4 and ringing the last-call bell transitions to pub-closed', async ({ page }) => {
  // Requirement: Victory party moved to end of Act 3 / start of Act 4; last-call bell clears the pub.
  test.slow();
  await seedSave(page, {
    ...closingUp({ flags: { 'party-intro-played': true, 'party-over': false } }),
    act: '4',
    room: 'pub-party',
  } as never);
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'pub-party');
  await page.screenshot({ path: '/tmp/punland-party.png' });
  await clickHotspot(page, hotspotNamed('pub-party', 'bell'));
  await expect(game(page)).toHaveAttribute(
    'data-say',
    lineAt(having(hotspotIn('pub-party', 'bell').interactions, { not: { flag: 'party-over' } }), 1),
    { timeout: 30_000 },
  );
  await expect(game(page)).toHaveAttribute('data-scene', 'pub-closed', { timeout: 120_000 });
});
