import { expect, test } from './fixtures';
import { continueGame, conversation, game, hotspot, seedSave, stubDialogue, useItemOn, worlds } from './play';

// Acceptance tests for the Act 2 opening night in the pub (Alex 2026-12-20): the cat carries the
// glasses back to the bar before the bartender's chat opens (dialogue spec, "An interaction that
// closes the chat before its talk"), and he won't go online in front of her.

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

test("The cat won't go online in front of the bartender", async ({ page }) => {
  // Requirement: a world's button may run a reaction instead of going in (worlds spec, schema 1.63).
  await seedSave(page, closingUp({ flags: { 'scarf-boxed': true, 'online-open': true }, items: ['found-phone'] }) as never);
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'pub');
  await worlds(page).getByRole('button', { name: /online/i }).click();
  await expect(game(page)).toHaveAttribute('data-say', "I'll try this when she's not looking.");
  await expect(game(page)).toHaveAttribute('data-scene', 'pub');
});
