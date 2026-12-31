import { fixtures } from '../fixtures/models/glb';
import { expect, test } from './fixtures';
import {
  arrive,
  bundleUrl,
  clickHotspot,
  clickScene,
  content,
  conversation,
  game,
  hotspot,
  lighthouse,
  playerModel,
  playerPosition,
  pointAtHotspot,
  scenePoint,
  serveBundle,
  startOutsidePub,
  startSceneModel,
  stubDialogue,
} from './play';

// Acceptance tests for openspec/specs/models/spec.md that the player can see, with the 3D
// renderer. The registry and the asset contract are unit tests (tests/unit/content/models.acceptance.test.ts).

test.use({ actionTimeout: 5_000 });

test('Opening scene in 3D', async ({ page }) => {
  // Requirement: 3D rooms. Rooms are drawn in 3D from their scene model, with the player
  // character's model standing on the floor.
  const loaded: string[] = [];
  page.on('response', (response) => {
    if (response.ok()) loaded.push(new URL(response.url()).pathname);
  });
  await arrive(page);
  await expect.poll(() => loaded).toEqual(expect.arrayContaining([startSceneModel, playerModel]));
  const webgl = await page
    .locator('#game canvas')
    .evaluate((canvas: HTMLCanvasElement) => !!(canvas.getContext('webgl2') ?? canvas.getContext('webgl')));
  expect(webgl).toBe(true);
  await expect.poll(() => playerPosition(page)).not.toBeNull();
});

test('Replacing a placeholder', async ({ page }) => {
  test.slow(); // walking up the road to the pub takes the cop's lines first
  // Requirement: Placeholder models. A placeholder replaced by a model that follows the contract
  // shows the new model, with no code or content change, and hotspots and exits still work.
  let replaced = false;
  await page.route(`**${playerModel}`, (route) => {
    replaced = true;
    return route.fulfill({ status: 200, contentType: 'model/gltf-binary', body: Buffer.from(fixtures.character()) });
  });
  await startOutsidePub(page);
  await expect.poll(() => replaced).toBe(true);
  await clickHotspot(page, content.pubDoor);
  await expect(game(page)).toHaveAttribute('data-scene', content.pubInterior, { timeout: 20_000 });
  await clickHotspot(page, content.bartender);
  await expect(conversation(page)).toHaveAccessibleName(content.bartender, { timeout: 20_000 });
  await expect(conversation(page).locator('.dialogue-options button').first()).toBeVisible({ timeout: 15_000 });
});

test('Hovering a model', async ({ page }) => {
  test.slow(); // walking up the road to the pub takes the cop's lines first
  // Requirement: Picking in 3D. The pointer over an entity's model or hit area hovers its hotspot.
  await startOutsidePub(page);
  await pointAtHotspot(page, content.pubDoor);
  await expect(game(page)).toHaveAttribute('data-hover', content.pubDoor);
});

test('Clicking a model', async ({ page }) => {
  // Requirement: Picking in 3D. A click on a hotspot's model walks the character to it and
  // activates the hotspot.
  await arrive(page);
  const start = await playerPosition(page);
  await clickHotspot(page, content.board);
  await expect(game(page)).toHaveAttribute('data-say', /\S/);
  expect(await playerPosition(page)).not.toEqual(start);
});

test('Walking on a 3D floor', async ({ page }) => {
  // Requirement: Picking in 3D. A click on the floor walks the player there.
  await arrive(page);
  await clickScene(page, content.pavement);
  await expect
    .poll(async () => {
      const at = await playerPosition(page);
      return at && Math.hypot(at.x - content.pavement.x, at.y - content.pavement.y);
    })
    .toBeLessThan(24);
});

test('Keyboard use in 3D', async ({ page }) => {
  // Requirement: Picking in 3D. The hotspot buttons leave the pointer to the canvas but stay for
  // the keyboard: Tab to a hotspot shows its name, Enter activates it.
  await arrive(page);
  const start = await playerPosition(page);
  const board = hotspot(page, content.board);
  for (let tabs = 0; tabs < 20 && !(await board.evaluate((b) => b === document.activeElement)); tabs++) {
    await page.keyboard.press('Tab');
  }
  await expect(board).toBeFocused();
  await expect(game(page)).toHaveAttribute('data-hover', content.board);
  await page.keyboard.press('Enter');
  await expect(game(page)).toHaveAttribute('data-say', /\S/);
  expect(await playerPosition(page)).not.toEqual(start);
});

test('Walking animation', async ({ page }) => {
  // Requirement: Character animation. The player character plays its walk animation while it
  // walks and idle once it stops, mirrored on #game as data-player-animation.
  await arrive(page);
  await clickScene(page, content.pavement);
  await expect(game(page)).toHaveAttribute('data-player-animation', 'walk');
  await expect(game(page)).toHaveAttribute('data-player-animation', 'idle');
});

test('Holding a tray in both hands, standing and walking', async ({ page }) => {
  // Requirement: Two-handed props (#542). `object/glass-tray` declares `anchor_grip_front` so it
  // rides across the holder's front in both hands, with `carry` playing while standing and walking.
  const bundle = lighthouse((json) => {
    json['content/objects.json'].objects.push({ id: 'glass-tray', name: 'Tray of glasses', model: 'object/glass-tray' });
    json['assets/models.json'].models.push({
      id: 'object/glass-tray',
      kind: 'object',
      model3d: { file: 'models/objects/glass-tray.glb', placeholder: false },
    });
    json['content/rooms/jetty.json'].start = { x: -1.0, z: -0.4 };
    json['content/rooms/jetty.json'].onStart = [{ effects: [{ hold: 'glass-tray' }] }];
  });
  bundle.models['models/objects/glass-tray.glb'] = 'models/objects/glass-tray.glb';

  const trayLoaded = page.waitForResponse((r) => r.url().endsWith('/models/objects/glass-tray.glb') && r.ok());
  await serveBundle(page, 'lighthouse', bundle);
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  await trayLoaded;
  await expect(game(page)).toHaveAttribute('data-player-animation', 'idle');
  // Let the carry upper-body cross-fade settle while standing.
  await page.waitForTimeout(500);
  await page.screenshot({ path: test.info().outputPath('tray-standing.png') });

  // Walk across the foreground holding the tray in both hands.
  await clickScene(page, scenePoint('coach-station', { x: 1.6, z: -0.4 }));
  await expect(game(page)).toHaveAttribute('data-player-animation', 'walk');
  await page.waitForTimeout(600);
  await page.screenshot({ path: test.info().outputPath('tray-walking.png') });

  await expect(game(page)).toHaveAttribute('data-player-animation', 'idle', { timeout: 10_000 });
});
