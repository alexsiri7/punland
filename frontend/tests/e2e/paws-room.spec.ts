import { expect, test } from './fixtures';
import { clickHotspot, continueGame, found, game, hotspot, hotspotIn, hotspotNamed, lineAt, seedSave } from './play';

// Acceptance test for the posters in Paws's room (Alex 2026-12-20, "make the posters in Paws's
// bedroom clickable"): each flyer on the wall is a hotspot the cat looks at.

const inPawsRoom = {
  room: 'paws-room',
  act: '2',
  goals: [],
  flags: {},
  inventory: { items: ['guitar', 'map'], pickedUp: [] },
};

test("The posters in the cat's room can be looked at", async ({ page }) => {
  // Requirement: a scene node with a hotspot is picked by its visible parts (scenes spec).
  test.slow();
  await seedSave(page, inPawsRoom as never);
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'paws-room');
  for (const id of ['poster-red', 'poster-teal', 'poster-violet', 'gig-poster']) {
    const name = hotspotNamed('paws-room', id);
    const line = lineAt(
      found(
        (hotspotIn('paws-room', id).interactions as { when?: unknown }[]).find((i) => !i.when),
        `default look on paws-room/${id}`,
      ),
      0,
    );
    await expect(hotspot(page, name)).toBeAttached();
    await clickHotspot(page, name);
    await expect(game(page)).toHaveAttribute('data-say', line, { timeout: 30_000 });
  }
  await page.screenshot({ path: '/tmp/punland-posters.png' });
});
