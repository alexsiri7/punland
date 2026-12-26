import { expect, test } from './fixtures';
import {
  continueGame,
  conversation,
  game,
  hotspot,
  seedSave,
  skipLines,
  stubDialogue,
  useItemOn,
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
  await useItemOn(page, /scarf/i, /lost and found/i);
  // The last of it done, the cat carries the glasses to the bar in the room, no drawer over it.
  await expect(game(page)).toHaveAttribute('data-say', /That's the lot/, { timeout: 30_000 });
  await expect(conversation(page)).toBeHidden();
  await expect(game(page)).toHaveAttribute('data-say', /Put them there/, { timeout: 30_000 });
  await expect(conversation(page)).toBeHidden();
  await expect(hotspot(page, /empty glasses/i)).toBeAttached({ timeout: 30_000 });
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
  await expect(worlds(page).getByRole('button', { name: /online/i })).toBeDisabled();
  // Not out by the map, nor off into a dream (the stairs and kitchen: tests/unit/content/act2-opening-night.test.ts).
  await page.getByRole('button', { name: /^map$/i }).click();
  await expect(game(page)).toHaveAttribute('data-say', /told Nina I'd help clear up/, { timeout: 20_000 });
  await skipLines(page);
  await worlds(page).getByRole('button', { name: /dream/i }).click();
  await expect(game(page)).toHaveAttribute('data-say', /told Nina I'd clear these tables first/, { timeout: 20_000 });
  await expect(game(page)).toHaveAttribute('data-scene', 'pub');
});

test('The party carries on upstairs after the first show, and then the pub is closed', async ({ page }) => {
  // Requirement: Dancing, "Everyone dancing"; a room lit for a party (Alex 2026-12-21).
  test.slow();
  const flags = { 'pub-closed': false, 'closing-started': false, 'took-scarf': false, 'lost-box-out': false };
  await seedSave(page, { ...closingUp({ flags }), room: 'pub-party' } as never);
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'pub-party');
  await expect(game(page)).toHaveAttribute('data-say', /Murder on the Dance Floor/, { timeout: 60_000 });
  await expect(game(page)).toHaveAttribute('data-player-animation', /dance/, { timeout: 90_000 });
  await page.screenshot({ path: '/tmp/punland-party.png' });
  await expect(game(page)).toHaveAttribute('data-scene', 'pub', { timeout: 60_000 });
});
