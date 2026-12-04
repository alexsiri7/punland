import { expect, test } from './fixtures';
import {
  arrive,
  clickHotspot,
  clickScene,
  content,
  continueGame,
  game,
  expectReached,
  goal,
  goalNamed,
  hotspot,
  inventoryItem,
  newGame,
  playerPosition,
  scenePixel,
  seedSave,
  skipLines,
  startOutsidePub,
  toMusicShop,
  useItemOn,
  useItemOnItem,
} from './play';

// Acceptance tests for openspec/specs/inventory/spec.md.

test.use({ actionTimeout: 5_000 });

test('Picking up', async ({ page }) => {
  // Requirement: Picking up items. Items can be picked up from rooms into the inventory.
  test.slow();
  await startOutsidePub(page);
  await toMusicShop(page);
  // The dog's cutscene on walking in, first.
  await expect(game(page)).toHaveAttribute('data-cue', 'off', { timeout: 40_000 });
  await expect.poll(() => playerPosition(page)).not.toBeNull();
  const flyer = await scenePixel(page, content.lessonFlyerSprite);
  await clickHotspot(page, content.lessonFlyer);
  await expect(hotspot(page, content.lessonFlyer)).toHaveCount(0);
  await expect(inventoryItem(page, content.lessonFlyer)).toBeVisible();
  // The flyer leaves the room's art too, not just its hotspot.
  const pavement = content.musicShopFloor;
  await clickScene(page, pavement);
  await expect
    .poll(async () => {
      const at = await playerPosition(page);
      return at && Math.hypot(at.x - pavement.x, at.y - pavement.y);
    })
    .toBeLessThan(24);
  expect(await scenePixel(page, content.lessonFlyerSprite)).not.toEqual(flyer);
});

test('A use that works', async ({ page }) => {
  // Requirement: Using items. Using an item on a hotspot that accepts it runs the puzzle step:
  // shown the working guitar, Sheryl Caw agrees.
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: [],
    stats: content.newStats,
    inventory: { items: ['broken-guitar', 'guitar'], pickedUp: [] },
  });
  await continueGame(page);
  // Sheryl Caw's goal, hidden until she explains it or it is reached.
  await expect(goal(page, goalNamed('working-guitar'))).toHaveCount(0);
  await useItemOn(page, content.guitar, content.sherylCaw);
  await expectReached(page, 'working-guitar');
});

test('Using an item on another item', async ({ page }) => {
  // Requirement: Using items. Using an item on an inventory item that accepts it runs that use:
  // the Mayor's mane string on the broken guitar, which only the music shop can mend with it.
  await seedSave(page, {
    room: 'mayors-office',
    act: '1',
    goals: [],
    stats: content.newStats,
    flags: { 'string-sold-out': true, 'mane-given': true },
    inventory: { items: ['broken-guitar', 'mane-string'], pickedUp: [] },
  });
  await continueGame(page);
  await useItemOnItem(page, content.maneString, content.brokenGuitar);
  await expect(game(page)).toHaveAttribute('data-say', /music shop could mend/i);
  await expect(inventoryItem(page, content.brokenGuitar)).toBeVisible();
  await expect(inventoryItem(page, content.maneString)).toBeVisible();
  await expect(inventoryItem(page, content.guitar)).toHaveCount(0);
});

test('A use that does not work', async ({ page }) => {
  // Requirement: Using items. The game responds even when the use does nothing.
  test.slow();
  await startOutsidePub(page);
  await useItemOn(page, content.brokenGuitar, content.pubDoor);
  await expect(game(page)).toHaveAttribute('data-say', /\S/);
  await expect(game(page)).toHaveAttribute('data-scene', content.opening);
  await expect(inventoryItem(page, content.brokenGuitar)).toBeVisible();
});

test('Using the map', async ({ page }) => {
  // Requirement: Using items. The map, picked up at the coach station, is used on its own: the
  // Map opens.
  // The Map opens once the cop has marked The Three Crows on it.
  await arrive(page);
  await clickHotspot(page, content.mapStand);
  await useItemOn(page, content.mapItem, content.cop);
  await expect(game(page)).not.toHaveAttribute('data-say', '', { timeout: 10_000 });
  // His lines are a cutscene, which holds the input until they are over.
  await skipLines(page);
  await expect(game(page)).not.toHaveAttribute('data-cue', 'on', { timeout: 30_000 });
  await inventoryItem(page, content.mapItem).click();
  await expect(game(page)).toHaveAttribute('data-scene', content.map);
});

test('Two items that do not go together', async ({ page }) => {
  // Requirement: Using items. An item used on an inventory item that does not accept it
  // selects that item instead: the flyer does nothing for the broken guitar.
  test.slow();
  await startOutsidePub(page);
  await toMusicShop(page);
  await clickHotspot(page, content.lessonFlyer);
  await useItemOnItem(page, content.lessonFlyer, content.brokenGuitar);
  await expect(inventoryItem(page, content.brokenGuitar)).toHaveAttribute('aria-pressed', 'true');
  await expect(inventoryItem(page, content.lessonFlyer)).toHaveAttribute('aria-pressed', 'false');
});

test('New game', async ({ page }) => {
  // Requirement: Starting inventory. A new game starts with the broken guitar in the inventory.
  test.slow();
  await newGame(page);
  await expect(inventoryItem(page, content.brokenGuitar)).toBeVisible();
});
