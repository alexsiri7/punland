import { expect, test } from './fixtures';
import { clickHotspot, continueGame, game, having, hotspot, hotspotIn, hotspotNamed, linesOf, seedSave } from './play';

// Acceptance test for Lionel's museum on the ground floor (Alex's report of 2026-12-26: "Let's have
// Lionel receive us in the bottom floor - it's all a museum now for the crime").

const onTheMap = {
  room: 'map',
  act: '3',
  goals: ['find-out', 'meet-detectives', 'leave-home', 'meet-at-station'],
  addedGoals: ['clear-name', 'find-suspect'],
  worn: ['incognito-glasses'],
  flags: { 'room-rented': true, 'back-in-punland': true, 'met-detectives': true, 'cctv-installed': true, 'rehearsal-video-recorded': true },
  inventory: { items: ['map', 'incognito-glasses'], pickedUp: [] },
};

test('In Act 3 Lionel receives Paws in the lobby, with the stairs roped off', async ({ page }) => {
  // Requirement: "Doors" (scenes spec): each way through leads to the room beyond, once it is open.
  test.slow();
  await seedSave(page, onTheMap as never);
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'map');
  await clickHotspot(page, hotspotNamed('map', 'paws-room'));
  await expect(game(page)).toHaveAttribute('data-scene', 'gutter-lobby', { timeout: 30_000 });
  for (const id of ['landlord', 'museum-rope', 'museum-banner', 'museum-case', 'gift-shop']) {
    await expect(hotspot(page, hotspotNamed('gutter-lobby', id))).toBeAttached();
  }
  await page.screenshot({ path: '/tmp/punland-museum.png' });
  await clickHotspot(page, hotspotNamed('gutter-lobby', 'paws-door'));
  const blocked = linesOf(having(hotspotIn('gutter-lobby', 'paws-door').interactions, { act: '3' }))[0]!;
  await expect(page.getByText(blocked).first()).toBeVisible({ timeout: 30_000 });
  await expect(game(page)).toHaveAttribute('data-scene', 'gutter-lobby');
  await page.screenshot({ path: '/tmp/punland-museum-stairs.png' });
});

test('Once Lionel has let him in, the rope is down and the stairs lead up to the room', async ({ page }) => {
  // Requirement: "Doors" (scenes spec): each way through leads to the room beyond, and back.
  test.slow();
  await seedSave(page, { ...onTheMap, room: 'gutter-lobby', flags: { ...onTheMap.flags, 'rentchie-tour-seen': true, 'rentchie-let-in': true } } as never);
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'gutter-lobby');
  await page.screenshot({ path: '/tmp/punland-museum-open.png' });
  await clickHotspot(page, hotspotNamed('gutter-lobby', 'paws-door'));
  await expect(game(page)).toHaveAttribute('data-scene', 'paws-room', { timeout: 30_000 });
  await expect(hotspot(page, hotspotNamed('gutter-lobby', 'landlord'))).not.toBeAttached();
  await page.screenshot({ path: '/tmp/punland-museum-room.png' });
});
