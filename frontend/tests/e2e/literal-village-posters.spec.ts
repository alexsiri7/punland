import { expect, test } from './fixtures';
import { clickHotspot, continueGame, game, hotspot, seedSave } from './play';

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
  for (const name of [/Purrince/, /Meowdonna/, /Katty Purry/]) {
    await expect(hotspot(page, name)).toBeAttached({ timeout: 30_000 });
  }
  await page.screenshot({ path: '/tmp/punland-posters-room.png' });
  await clickHotspot(page, /Meowdonna/);
  await expect(game(page)).toHaveAttribute('data-say', /Meowdonna/, { timeout: 30_000 });
  await page.screenshot({ path: '/tmp/punland-posters-meowdonna.png' });
  await clickHotspot(page, /Katty Purry/);
  await expect(game(page)).toHaveAttribute('data-say', /Katty Purry/, { timeout: 30_000 });
  await clickHotspot(page, /Purrince/);
  await expect(game(page)).toHaveAttribute('data-say', /Purrince/, { timeout: 30_000 });
});
