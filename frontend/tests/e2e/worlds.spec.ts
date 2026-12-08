import type { Locator, Page } from '@playwright/test';
import { expect, test } from './fixtures';
import {
  arrive,
  clickHotspot,
  clickScene,
  content,
  continueGame,
  game,
  hotspot,
  inventoryItem,
  playerPosition,
  seedSave,
  worlds,
} from './play';

// Acceptance tests for openspec/specs/worlds/spec.md.

test.use({ actionTimeout: 5_000 });

/** A game outside the pub with the dream open: the cat has steadied himself in the bathroom. */
async function dreamOpen(page: Page): Promise<void> {
  const flags = { 'dream-open': true };
  await seedSave(page, { room: content.opening, act: '1', goals: [], stats: content.newStats, flags });
  await continueGame(page);
}

/** The Online and Dream buttons the player can choose right now. */
async function unlockedOtherWorlds(page: Page): Promise<Locator[]> {
  const unlocked: Locator[] = [];
  for (const name of ['Online', 'Dream']) {
    const button = worlds(page).getByRole('button', { name });
    if (await button.isEnabled()) unlocked.push(button);
  }
  return unlocked;
}

/** Waits for the player to stop walking near `near`, and returns where they stopped. */
async function stopsAt(page: Page, near: { x: number; y: number }): Promise<{ x: number; y: number }> {
  let last: { x: number; y: number } | null = null;
  let stopped: { x: number; y: number } | null = null;
  await expect
    .poll(async () => {
      const at = await playerPosition(page);
      const still = at && last && at.x === last.x && at.y === last.y;
      if (still && Math.hypot(at.x - near.x, at.y - near.y) < 24) stopped = at;
      last = at;
      return stopped;
    })
    .not.toBeNull();
  if (!stopped) throw new Error('the player never stopped');
  return stopped;
}

test('Switching', async ({ page }) => {
  // Requirement: Switching worlds. The player can switch to any unlocked world.
  await dreamOpen(page);
  await expect(worlds(page).getByRole('button', { name: 'Street' })).toBeVisible();
  await expect(game(page)).toHaveAttribute('data-world', 'street');
  await clickScene(page, content.pavement);
  const left = await stopsAt(page, content.pavement);
  const [other] = await unlockedOtherWorlds(page);
  expect(other, 'an unlocked world besides the street').toBeDefined();
  const name = (await other.textContent())?.trim().toLowerCase();
  await other.click();
  await expect(game(page)).toHaveAttribute('data-world', name ?? '');
  await expect(game(page)).not.toHaveAttribute('data-scene', content.opening);
  await worlds(page).getByRole('button', { name: 'Street' }).click();
  await expect(game(page)).toHaveAttribute('data-world', 'street');
  // Back in the street where the player left it, not at the room's start.
  await expect(game(page)).toHaveAttribute('data-scene', content.opening);
  await expect.poll(() => playerPosition(page)).toEqual(left);
});

test('Locked world', async ({ page }) => {
  // Requirement: Switching worlds. A locked world is shown as locked and cannot be entered.
  await arrive(page);
  const locked = worlds(page).getByRole('button', { disabled: true });
  await expect(locked.first()).toBeVisible();
  await expect(locked.first()).toHaveAccessibleDescription(/locked/i);
  await locked.first().click({ force: true });
  await expect(game(page)).toHaveAttribute('data-world', 'street');
  await expect(game(page)).toHaveAttribute('data-scene', content.coachStation);
});

test('Something done in the street turns up in the dream', async ({ page }) => {
  // Requirement: Things cross worlds. In Act 1, hearing the dog sing the Song Master's song in
  // the Holding Pen is dream material: the cat writes a song of his own, the dog in it.
  test.slow();
  await seedSave(page, {
    room: 'holding-pen',
    act: '1',
    // All three crows have agreed: the dog sings first as the cat comes down.
    goals: ['play-crows'],
    stats: content.newStats,
    flags: { 'dream-open': true, 'crows-agreed': true },
  });
  await continueGame(page);
  // The dog's cutscene gathers the dream material live, as the cat looks on.
  await expect(game(page)).toHaveAttribute('data-cue', 'on', { timeout: 10_000 });
  // The dog takes the stage and sings, the crowd cheering.
  await expect(game(page)).toHaveAttribute('data-cue', 'off', { timeout: 60_000 });
  // Without the AI, the game composes the song itself (worlds spec, "A song from the dream").
  await page.route('**/song/compose', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"lines":null}' }),
  );
  await worlds(page).getByRole('button', { name: 'Dream' }).click();
  await expect(game(page)).toHaveAttribute('data-world', 'dream');
  // The dog the cat just heard is there, among the four he picks for his own song: the others
  // are any three of what else the dream holds for him.
  await expect(game(page)).toHaveAttribute('data-song', 'picking', { timeout: 30_000 });
  await clickHotspot(page, /^bark anthony$/i);
  const others = await page
    .locator('[data-hotspot^="memory:"]')
    .evaluateAll((buttons) =>
      buttons
        .filter((b) => {
          // Only those standing in the view: a button is placed over its model once drawn.
          const r = b.getBoundingClientRect();
          return r.width > 0 && r.height > 0 && r.right > 0 && r.left < innerWidth;
        })
        .map((b) => b.getAttribute('aria-label') ?? ''),
    );
  const rest = others.filter((name) => name !== '' && !/^bark anthony$/i.test(name)).slice(0, 3);
  expect(rest).toHaveLength(3);
  for (const name of rest) await clickHotspot(page, name);
  await expect(game(page)).toHaveAttribute('data-song', 'sung', { timeout: 30_000 });
  await expect(game(page)).toHaveAttribute('data-say', /\S/);
  await expect(inventoryItem(page, content.ownSong)).toBeAttached({ timeout: 30_000 });
  await expect(hotspot(page, content.dreamSong)).toHaveCount(1);
});

test('The dream opens', async ({ page }) => {
  // Requirement: Switching worlds. The dream is locked in a new game, and unlocks once the cat
  // has heard the dog sing the Song Master's song in the Holding Pen and steadied himself in
  // its bathroom.
  test.slow();
  await arrive(page);
  const dream = worlds(page).getByRole('button', { name: 'Dream' });
  await expect(dream).toBeDisabled();
  await expect(dream).toHaveAccessibleDescription(/locked/i);

  // Its own cutscene, playing as a session begins in the bathroom, is what opens the dream (a
  // room's cutscene plays only when a session begins there, not on walking in during play).
  await seedSave(page, { room: 'bathroom', act: '1', goals: [], stats: content.newStats, flags: { 'dog-sang-first': true } });
  await continueGame(page);
  await expect(dream).toBeDisabled();
  await expect(game(page)).toHaveAttribute('data-cue', 'on', { timeout: 10_000 });
  // He walks up to the mirror and talks himself round (scenes spec, "In the mirror").
  await expect(game(page)).toHaveAttribute('data-say', /mirror/, { timeout: 20_000 });
  await expect(game(page)).toHaveAttribute('data-cue', 'off', { timeout: 60_000 });
  await expect(dream).toBeEnabled();
  // Called out on its button (progress spec, "Calling out something new").
  await expect(page.locator('.callout')).toHaveText('Now you can dream!');
  await expect(dream).toHaveClass(/callout-flash/);
  await page.screenshot({ path: test.info().outputPath('dream-callout.png') });
  await dream.click();
  await expect(game(page)).toHaveAttribute('data-world', 'dream');
});

test('Visiting a placeholder world', async ({ page }) => {
  // Requirement: Placeholder worlds. The online and dream worlds each have a placeholder room.
  await dreamOpen(page);
  const unlocked = await unlockedOtherWorlds(page);
  expect(unlocked.length, 'an unlocked online or dream world').toBeGreaterThan(0);
  for (const world of unlocked) {
    await world.click();
    await expect(game(page)).not.toHaveAttribute('data-world', 'street');
    await expect(game(page)).not.toHaveAttribute('data-scene', content.opening);
    await expect(page.locator('#game canvas')).toBeVisible();
  }
});
