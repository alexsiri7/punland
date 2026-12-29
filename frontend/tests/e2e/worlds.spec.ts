import type { Locator, Page } from '@playwright/test';
import { expect, test } from './fixtures';
import {
  announceOf,
  arrive,
  clickHotspot,
  clickScene,
  content,
  continueGame,
  game,
  having,
  hotspot,
  hotspotNamed,
  inventoryItem,
  lineAt,
  memoryNamed,
  playerPosition,
  roomData,
  seedSave,
  worldNamed,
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
async function unlockedOtherWorlds(page: Page): Promise<{ id: string; button: Locator }[]> {
  const unlocked: { id: string; button: Locator }[] = [];
  for (const id of ['online', 'dream']) {
    const button = worlds(page).getByRole('button', { name: worldNamed(id) });
    if (await button.isEnabled()) unlocked.push({ id, button });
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
  await expect(worlds(page).getByRole('button', { name: worldNamed('street') })).toBeVisible();
  await expect(game(page)).toHaveAttribute('data-world', 'street');
  await clickScene(page, content.pavement);
  const left = await stopsAt(page, content.pavement);
  const [other] = await unlockedOtherWorlds(page);
  expect(other, 'an unlocked world besides the street').toBeDefined();
  await other!.button.click();
  await expect(game(page)).toHaveAttribute('data-world', other!.id);
  await expect(game(page)).not.toHaveAttribute('data-scene', content.opening);
  await worlds(page).getByRole('button', { name: worldNamed('street') }).click();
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
  // the Holding Pen is a memory: in the dream it stands with the others, and the cat writes a
  // song of his own from three of them, as in every act.
  test.slow();
  await seedSave(page, {
    room: 'holding-pen',
    act: '1',
    // All three crows have agreed: the dog sings first as the cat comes down.
    goals: ['play-crows'],
    stats: content.newStats,
    flags: { 'dream-open': true, 'crows-agreed': true },
    known: ['mem-coach', 'mem-last-string'],
  });
  await continueGame(page);
  // The dog's cutscene plays as the cat looks on.
  await expect(game(page)).toHaveAttribute('data-cue', 'on', { timeout: 10_000 });
  // The dog takes the stage and sings, the crowd cheering.
  await expect(game(page)).toHaveAttribute('data-cue', 'off', { timeout: 60_000 });
  // Without the AI, the game composes the song itself (worlds spec, "A song from the dream").
  await page.route('**/song/compose', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"lines":null}' }),
  );
  await worlds(page).getByRole('button', { name: worldNamed('dream') }).click();
  await expect(game(page)).toHaveAttribute('data-world', 'dream');
  await expect(game(page)).toHaveAttribute('data-cue', 'off', { timeout: 30_000 });
  // The songbook is at the dream's right-hand end: walk there, the camera following.
  await page.keyboard.down('ArrowRight');
  await page.waitForTimeout(4_000);
  await page.keyboard.up('ArrowRight');
  await clickHotspot(page, hotspotNamed('dream', 'songbook'));
  await expect(game(page)).toHaveAttribute('data-song', 'picking', { timeout: 30_000 });
  // The dog the cat just heard is there, a memory among the three he adds to his own song, in
  // view of the songbook.
  const song = page.getByRole('region', { name: 'Your song' });
  for (const name of [memoryNamed('mem-stolen-song'), memoryNamed('mem-coach'), memoryNamed('mem-last-string')]) {
    await clickHotspot(page, name);
    await song.getByRole('button', { name: 'Add to the song' }).click();
  }
  await expect(game(page)).toHaveAttribute('data-song', 'sung', { timeout: 30_000 });
  await expect(inventoryItem(page, content.ownSong)).toBeAttached({ timeout: 30_000 });
});

test('The dream opens', async ({ page }) => {
  // Requirement: Switching worlds. The dream is locked in a new game, and unlocks once the cat
  // has heard the dog sing the Song Master's song in the Holding Pen and steadied himself in
  // its bathroom.
  test.slow();
  await arrive(page);
  const dream = worlds(page).getByRole('button', { name: worldNamed('dream') });
  await expect(dream).toBeDisabled();
  await expect(dream).toHaveAccessibleDescription(/locked/i);

  // Its own cutscene, playing as a session begins in the bathroom, is what opens the dream (a
  // room's cutscene plays only when a session begins there, not on walking in during play).
  await seedSave(page, { room: 'bathroom', act: '1', goals: [], stats: content.newStats, flags: { 'dog-sang-first': true } });
  await continueGame(page);
  await expect(dream).toBeDisabled();
  await expect(game(page)).toHaveAttribute('data-cue', 'on', { timeout: 10_000 });
  // He walks up to the mirror and talks himself round (scenes spec, "In the mirror").
  const mirrorCutscene = having(roomData('bathroom').onStart, { flag: 'dog-sang-first' });
  const mirrorLine = lineAt(mirrorCutscene, 1);
  await expect(game(page)).toHaveAttribute('data-say', mirrorLine, { timeout: 20_000 });
  await expect(game(page)).toHaveAttribute('data-cue', 'off', { timeout: 60_000 });
  await expect(dream).toBeEnabled();
  // Called out on its button (progress spec, "Calling out something new").
  await expect(page.locator('.callout')).toHaveText(announceOf(mirrorCutscene));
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
  for (const { button } of unlocked) {
    await button.click();
    await expect(game(page)).not.toHaveAttribute('data-world', 'street');
    await expect(game(page)).not.toHaveAttribute('data-scene', content.opening);
    await expect(page.locator('#game canvas')).toBeVisible();
  }
});

test('The map opens in reality', async ({ page }) => {
  // Requirement: The map from any world. Its button in the dream (the map from the bag) takes the cat
  // back to reality with the map open; its button again closes it and leaves him where he was in reality.
  await seedSave(page, {
    room: 'dream',
    act: '1',
    goals: [],
    stats: content.newStats,
    flags: { 'dream-open': true, 'crows-marked': true },
    inventory: { items: ['map'], pickedUp: ['map'] },
    journey: { gathered: [], left: { street: { room: content.opening } } },
  });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-world', 'dream');
  await expect(game(page)).not.toHaveAttribute('data-cue', 'on', { timeout: 30_000 });
  await page.getByRole('button', { name: content.mapItem, exact: true }).click();
  await expect(game(page)).toHaveAttribute('data-world', 'street');
  await expect(game(page)).toHaveAttribute('data-scene', content.map);
  await expect(worlds(page).getByRole('button', { name: worldNamed('street') })).toHaveAttribute('aria-current', 'true');
  await page.screenshot({ path: '/tmp/punland-map.png' });
  await page.getByRole('button', { name: content.mapItem, exact: true }).click();
  await expect(game(page)).toHaveAttribute('data-scene', content.opening);
});
