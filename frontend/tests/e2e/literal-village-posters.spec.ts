import { expect, test } from './fixtures';
import { clickHotspot, continueGame, game, hotspot, hotspotIn, hotspotNamed, linesOf, seedSave } from './play';

// Alex 2026-12-21: the posters of famous cats over the bed in his old Literal Village room are
// hotspots, each with its own look (scenes spec: every part of a room the player can point at
// is a hotspot on the scene's `hit_<node>`).

test('The cat star posters in the Literal Village room can be looked at', async ({ page }) => {
  test.slow();
  await seedSave(page, {
    room: 'literal-village',
    act: '3',
    goals: [],
    flags: { 'home-arrived': true, 'lv-days': true },
    inventory: { items: [], pickedUp: [] },
  } as never);
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'literal-village');
  const posters = ['poster-purrince', 'poster-meowdonna', 'poster-caty-purry'] as const;
  for (const id of posters) {
    await expect(hotspot(page, hotspotNamed('literal-village', id))).toBeAttached({ timeout: 30_000 });
  }
  await page.screenshot({ path: '/tmp/punland-posters-room.png' });
  await clickHotspot(page, hotspotNamed('literal-village', 'poster-meowdonna'));
  await expect(game(page)).toHaveAttribute('data-say', linesOf(hotspotIn('literal-village', 'poster-meowdonna'))[0]!, { timeout: 30_000 });
  await page.screenshot({ path: '/tmp/punland-posters-meowdonna.png' });
  await clickHotspot(page, hotspotNamed('literal-village', 'poster-caty-purry'));
  await expect(game(page)).toHaveAttribute('data-say', linesOf(hotspotIn('literal-village', 'poster-caty-purry'))[0]!, { timeout: 30_000 });
  await clickHotspot(page, hotspotNamed('literal-village', 'poster-purrince'));
  await expect(game(page)).toHaveAttribute('data-say', linesOf(hotspotIn('literal-village', 'poster-purrince'))[0]!, { timeout: 30_000 });
});
