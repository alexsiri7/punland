import { expect, test } from './fixtures';
import { clickHotspot, continueGame, game, hotspot, hotspotNamed, seedSave } from './play';

// Acceptance test for the side passage of Rent-chie's building (Alex's report of 2026-12-26: "The
// side passage there should just be that, and if you go there, there's another scene with a door").

const inTheLobby = {
  room: 'gutter-lobby',
  act: '2',
  goals: [],
  flags: { 'security-room-entered': true },
  inventory: { items: ['guitar', 'map'], pickedUp: [] },
};

test('The side passage off the lobby is a scene of its own, with the back door in it', async ({ page }) => {
  // Requirement: "Doors" (scenes spec): each way through leads to the room beyond, and back.
  test.slow();
  await seedSave(page, inTheLobby as never);
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'gutter-lobby');
  const sidePassage = hotspotNamed('gutter-lobby', 'security-back');
  const backDoor = hotspotNamed('gutter-passage', 'security-back');
  const securityDoor = hotspotNamed('security-room', 'door');
  const hallway = hotspotNamed('gutter-passage', 'lobby');
  await expect(hotspot(page, backDoor)).not.toBeAttached();
  await page.screenshot({ path: '/tmp/punland-lobby.png' });
  for (const [name, room] of [
    [sidePassage, 'gutter-passage'],
    [backDoor, 'security-room'],
    [securityDoor, 'gutter-passage'],
    [hallway, 'gutter-lobby'],
  ] as const) {
    await clickHotspot(page, name);
    await expect(game(page)).toHaveAttribute('data-scene', room, { timeout: 30_000 });
    await expect(
      hotspot(page, room === 'gutter-lobby' ? sidePassage : room === 'security-room' ? securityDoor : backDoor),
    ).toBeAttached();
    await page.screenshot({ path: `/tmp/punland-to-${room}.png` });
  }
});
