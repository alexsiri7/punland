import { expect, test } from './fixtures';
import {
  asPattern,
  arrive,
  bag,
  clickHotspot,
  clickItem,
  content,
  continueGame,
  game,
  expectReached,
  goal,
  goalNamed,
  hotspot,
  hotspotText,
  inventory,
  inventoryItem,
  itemIn,
  itemText,
  linesOf,
  newGame,
  pagePixel,
  playerPosition,
  seedSave,
  skipLines,
  startOutsidePub,
  toNoticeboard,
  useItemOn,
  useItemOnItem,
} from './play';

// Acceptance tests for openspec/specs/inventory/spec.md.

test.use({ actionTimeout: 5_000 });

test('Picking up', async ({ page }) => {
  // Requirement: Picking up items. Items can be picked up from rooms into the inventory.
  test.slow();
  await startOutsidePub(page);
  await toNoticeboard(page);
  // A point on the flyer, where it is drawn on the board while the view rests at the board.
  const box = await hotspot(page, content.lessonFlyer).boundingBox();
  if (!box) throw new Error('the flyer is not placed');
  const onFlyer = { x: box.x + box.width / 2, y: box.y + box.height / 2 };
  const flyer = await pagePixel(page, onFlyer);
  await clickHotspot(page, content.lessonFlyer);
  await expect(hotspot(page, content.lessonFlyer)).toHaveCount(0);
  await expect(inventoryItem(page, content.lessonFlyer)).toBeAttached();
  // The flyer leaves the room's art too, not just its hotspot.
  await expect.poll(() => pagePixel(page, onFlyer)).not.toEqual(flyer);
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
  await expect(game(page)).toHaveAttribute(
    'data-say',
    linesOf((itemIn('broken-guitar').uses as { item: string }[]).find((u) => u.item === 'mane-string'))[0]!,
  );
  await expect(inventoryItem(page, content.brokenGuitar)).toBeAttached();
  await expect(inventoryItem(page, content.maneString)).toBeAttached();
  await expect(inventoryItem(page, content.guitar)).toHaveCount(0);
});

test('A use that does not work', async ({ page }) => {
  // Requirement: Using items. The game responds even when the use does nothing.
  test.slow();
  await startOutsidePub(page);
  await useItemOn(page, content.brokenGuitar, content.pubDoor);
  await expect(game(page)).toHaveAttribute('data-say', /\S/);
  await expect(game(page)).toHaveAttribute('data-scene', content.opening);
  await expect(inventoryItem(page, content.brokenGuitar)).toBeAttached();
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
  await clickItem(page, content.mapItem);
  await expect(game(page)).toHaveAttribute('data-scene', content.map);
});

/** A save outside The Three Crows with the map marked, as if the cat had come by it. */
const markedMapSave = {
  room: 'opening',
  act: '1',
  goals: ['arrival'],
  stats: content.newStats,
  flags: {
    arrived: true,
    'crows-marked': true,
    'talked-sheryl-caw': true,
    'talked-second-crow': true,
    'talked-third-crow': true,
  },
  visited: ['coach-station', 'opening', 'pub'],
  inventory: { items: ['broken-guitar', 'map'], pickedUp: ['map'] },
};

test('Opening the map from the bar', async ({ page }) => {
  // Requirement: The map within reach. While the cat carries the map, a Map button beside the
  // bag opens it, and so does M; the map stays in the bag too.
  await seedSave(page, markedMapSave);
  await continueGame(page);
  const mapButton = page.getByRole('button', { name: content.mapItem, exact: true });
  await expect(mapButton).toBeVisible();
  await page.screenshot({ path: test.info().outputPath('map-button.png') });
  await bag(page).click();
  await expect(inventoryItem(page, content.mapItem)).toBeVisible();
  await bag(page).click();
  await mapButton.click();
  await expect(game(page)).toHaveAttribute('data-scene', content.map, { timeout: 15_000 });
  await clickHotspot(page, content.places.pub);
  await expect(game(page)).toHaveAttribute('data-scene', content.opening, { timeout: 15_000 });
  await expect(game(page)).not.toHaveAttribute('data-cue', 'on', { timeout: 15_000 });
  await page.keyboard.press('m');
  await expect(game(page)).toHaveAttribute('data-scene', content.map, { timeout: 15_000 });
});

test('No map yet', async ({ page }) => {
  // Requirement: The map within reach. With no map carried, there is no Map button.
  await seedSave(page, { ...markedMapSave, inventory: { items: ['broken-guitar'], pickedUp: [] } });
  await continueGame(page);
  await expect(bag(page)).toBeVisible();
  await expect(page.getByRole('button', { name: content.mapItem, exact: true })).toBeHidden();
  await page.keyboard.press('m');
  await page.waitForTimeout(500);
  await expect(game(page)).toHaveAttribute('data-scene', content.opening);
});

test('Two items that do not go together', async ({ page }) => {
  // Requirement: Using items. An item used on an inventory item that does not accept it
  // selects that item instead: the flyer does nothing for the broken guitar.
  test.slow();
  await startOutsidePub(page);
  await toNoticeboard(page);
  await clickHotspot(page, content.lessonFlyer);
  await useItemOnItem(page, content.lessonFlyer, content.brokenGuitar);
  await expect(inventoryItem(page, content.brokenGuitar)).toHaveAttribute('aria-pressed', 'true');
  await expect(inventoryItem(page, content.lessonFlyer)).toHaveAttribute('aria-pressed', 'false');
});

test('New game', async ({ page }) => {
  // Requirement: Starting inventory. A new game starts with the broken guitar in the inventory.
  test.slow();
  await newGame(page);
  await expect(inventoryItem(page, content.brokenGuitar)).toBeAttached();
});

test('The bag', async ({ page }) => {
  // Requirement: The bag. The items are in a panel the bag opens and closes; a click outside it,
  // its close button and Escape close it too, and the click outside goes no further.
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: [],
    stats: content.newStats,
    inventory: { items: ['broken-guitar', 'guitar'], pickedUp: [] },
  });
  await continueGame(page);
  await expect(inventory(page)).toBeHidden();
  await expect(bag(page)).toHaveAccessibleName('Inventory, 2 items');
  await bag(page).click();
  await expect(inventory(page)).toBeVisible();
  await expect(inventoryItem(page, content.brokenGuitar)).toBeFocused();
  await page.screenshot({ path: test.info().outputPath('inventory-open.png') });
  await bag(page).click();
  await expect(inventory(page)).toBeHidden();
  await bag(page).click();
  await page.keyboard.press('Escape');
  await expect(inventory(page)).toBeHidden();
  await bag(page).click();
  await page.getByRole('button', { name: 'Close inventory' }).click();
  await expect(inventory(page)).toBeHidden();
  await expect.poll(() => playerPosition(page)).not.toBeNull();
  const at = await playerPosition(page);
  await bag(page).click();
  const box = (await game(page).boundingBox())!;
  await page.mouse.click(box.x + box.width * 0.3, box.y + box.height * 0.6);
  await expect(inventory(page)).toBeHidden();
  await page.waitForTimeout(800);
  expect(await playerPosition(page)).toEqual(at);
});

test('Holding an item', async ({ page }) => {
  // Requirement: Holding an item. An item picked in the panel that waits to be used is held: the panel
  // closes and the item shows by the bag, which puts it away.
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: [],
    stats: content.newStats,
    inventory: { items: ['broken-guitar', 'guitar'], pickedUp: [] },
  });
  await continueGame(page);
  await clickItem(page, content.guitar);
  await expect(inventory(page)).toBeHidden();
  await expect(inventoryItem(page, content.guitar)).toHaveAttribute('aria-pressed', 'true');
  const putAway = page.getByRole('button', { name: /^Put away/ });
  await expect(putAway).toHaveAccessibleName(asPattern(itemText('guitar')));
  await expect(page.getByText(new RegExp(`^Use ${itemText('guitar').replace(/[.*+?^${}()|[\]\\]/g, '\\$&')} on…$`, 'i'))).toBeVisible();
  await page.screenshot({ path: test.info().outputPath('inventory-held.png') });
  await putAway.click();
  await expect(putAway).toBeHidden();
  await expect(inventoryItem(page, content.guitar)).toHaveAttribute('aria-pressed', 'false');
});

test('News of what the cat got', async ({ page }) => {
  test.slow();
  // Requirement: News in the goals panel. An item got, and a place that comes onto the map, are
  // ticked lines under the goals for a moment; the bag glows, and the map is marked new in it.
  await arrive(page);
  const news = page.getByRole('list', { name: 'Just now' });
  await clickHotspot(page, content.mapStand);
  await expect(news).toContainText(`Got: ${itemText('map')}`);
  await expect(bag(page)).toHaveClass(/inventory-new/);
  await useItemOn(page, content.mapItem, content.cop);
  await expect(news).toContainText(`New on the map: ${hotspotText('map', 'pub')}`, { timeout: 60_000 });
  await page.screenshot({ path: test.info().outputPath('news-map.png') });
  await expect(inventoryItem(page, content.mapItem)).toHaveClass(/inventory-fresh/);
});
