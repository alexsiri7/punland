import { deflateRawSync } from 'node:zlib';
import type { Locator, Page } from '@playwright/test';
import { expect, test } from './fixtures';
import {
  arrive,
  content,
  continueGame,
  conversation,
  game,
  having,
  holdItem,
  hotspot,
  hotspotIn,
  inventoryItem,
  itemIn,
  itemText,
  linesOf,
  nodeLine,
  skipLines,
  pointUntilHovered,
  playerPosition,
  seedSave,
  stubDialogue,
  tapItem,
  inventory,
  bag,
  tuneStoryBundle,
  worlds,
  finishMarking,
} from './play';

// Acceptance tests for "Playing on a phone" in openspec/specs/scenes/spec.md (#231), and the touch
// scenarios of "Running", "Skipping a line" and "Hovering a hotspot". They run only in the phone
// projects of playwright.config.ts (an iPhone 13 and a Galaxy S8, in Chromium, with touch), each
// turned sideways or upright here.

/** Turns the phone: the viewport's long side across (sideways) or down (upright). */
async function turn(page: Page, way: 'sideways' | 'upright'): Promise<void> {
  const size = page.viewportSize();
  if (!size) throw new Error('no viewport');
  const long = Math.max(size.width, size.height);
  const short = Math.min(size.width, size.height);
  // The first tap puts the game full screen (Going full screen on a phone), and the test browser
  // can't resize a full-screen window.
  await page.evaluate(() => (document.fullscreenElement ? document.exitFullscreen() : undefined));
  await page.setViewportSize(way === 'sideways' ? { width: long, height: short } : { width: short, height: long });
}

/** Where scene pixels are on the page, whatever size the canvas is drawn at. */
async function onPage(page: Page, at: { x: number; y: number }): Promise<{ x: number; y: number }> {
  const box = await page.locator('#game canvas').boundingBox();
  if (!box) throw new Error('no game canvas');
  const scale = box.width / 1280;
  return { x: box.x + at.x * scale, y: box.y + at.y * scale };
}

/** Taps the room at scene pixels. */
async function tapScene(page: Page, at: { x: number; y: number }): Promise<void> {
  const point = await onPage(page, at);
  await page.touchscreen.tap(point.x, point.y);
}

/** Taps the room where a hotspot is drawn: its button lets the finger through to the canvas. */
async function tapHotspot(page: Page, name: RegExp): Promise<void> {
  await expect.poll(() => hotspot(page, name).boundingBox(), `hotspot ${name} is placed`).not.toBeNull();
  // A character on its rounds stops while pointed at; a finger can't point, so the test's mouse
  // does, then the finger taps where it stopped (scenes spec, "Characters walk their rounds").
  await pointUntilHovered(page, name);
  const box = await hotspot(page, name).boundingBox();
  if (!box) throw new Error(`no hotspot ${name}`);
  await page.touchscreen.tap(box.x + box.width / 2, box.y + box.height / 2);
}

/** The page Annie opens to play a conversation: the game's own content, starting in it. */
function conversationUrl(room: string, talk: string): string {
  const bundle = tuneStoryBundle();
  const files: Record<string, unknown> = { 'manifest.json': bundle.manifest };
  for (const [path, json] of Object.entries(bundle.json)) if (!path.startsWith('characters/')) files[path] = json;
  const packed = deflateRawSync(Buffer.from(JSON.stringify({ files, start: { room, talk } }))).toString('base64url');
  return `/#draft=${packed}`;
}

/** Opens the bartender's conversation in the pub, sideways, with replies to pick. */
async function talkToBartender(page: Page): Promise<void> {
  await stubDialogue(page, () => ({
    line: 'What can I get you?',
    options: ['A lemonade, please.', 'Who plays here tonight?', 'Nothing, thanks.'].map((text) => ({ text })),
    ended: false,
  }));
  await turn(page, 'sideways');
  await page.goto(conversationUrl('pub', 'bartender'));
  // The 27 m pub, its crowd and props, takes seconds to load on CI's software rendering.
  await expect(conversation(page)).toContainText('What can I get you?', { timeout: 20_000 });
}

/** The font size of every visible text in `scope`, in CSS px, with the text it is for. */
async function textSizes(scope: Locator): Promise<{ text: string; px: number }[]> {
  return scope.evaluateAll((elements) =>
    elements.flatMap((root) =>
      [root, ...root.querySelectorAll('*')].flatMap((element) => {
        const own = [...element.childNodes].some((n) => n.nodeType === Node.TEXT_NODE && n.textContent?.trim());
        const box = element.getBoundingClientRect();
        if (!own || box.width === 0 || box.height === 0) return [];
        return [{ text: element.textContent?.trim() ?? '', px: parseFloat(getComputedStyle(element).fontSize) }];
      }),
    ),
  );
}

/** Every box of `controls` that is visible. */
async function boxes(controls: Locator): Promise<{ name: string; width: number; height: number }[]> {
  return controls.evaluateAll((elements) =>
    elements.flatMap((element) => {
      const box = element.getBoundingClientRect();
      if (box.width === 0 || box.height === 0) return [];
      return [{ name: element.getAttribute('aria-label') ?? element.textContent ?? '', width: box.width, height: box.height }];
    }),
  );
}

for (const way of ['sideways', 'upright'] as const) {
  test(`Held ${way}: the page holds still`, async ({ page }) => {
    // Requirement: Playing on a phone. The page doesn't scroll under the finger.
    await turn(page, way);
    await arrive(page);
    await expect.poll(() => hotspot(page, content.wayOut).boundingBox()).not.toBeNull();
    const size = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      scrollHeight: document.documentElement.scrollHeight,
      width: innerWidth,
      height: innerHeight,
    }));
    expect(size.scrollWidth).toBeLessThanOrEqual(size.width);
    expect(size.scrollHeight).toBeLessThanOrEqual(size.height);
  });
}

test('Held sideways', async ({ page }) => {
  // Requirement: Playing on a phone. Sideways, the room covers at least 90% of the screen each way.
  await turn(page, 'sideways');
  await arrive(page);
  const box = await page.locator('#game canvas').boundingBox();
  const size = page.viewportSize();
  if (!box || !size) throw new Error('no canvas or viewport');
  const across = Math.min(box.x + box.width, size.width) - Math.max(box.x, 0);
  const down = Math.min(box.y + box.height, size.height) - Math.max(box.y, 0);
  expect(across / size.width).toBeGreaterThanOrEqual(0.9);
  expect(down / size.height).toBeGreaterThanOrEqual(0.9);
  await page.screenshot({ path: test.info().outputPath('sideways-room.png') });
});

test('Held upright', async ({ page }) => {
  // Requirement: Playing on a phone. Upright, the game asks for the phone to be turned, and waits.
  await turn(page, 'upright');
  await arrive(page);
  const prompt = page.getByRole('status').filter({ hasText: /turn|rotate/i });
  await expect(prompt).toBeVisible();
  await page.screenshot({ path: test.info().outputPath('upright-prompt.png') });
  await turn(page, 'sideways');
  await expect(prompt).toBeHidden();
});

test('Held sideways: text and controls a finger can use', async ({ page }) => {
  // Requirement: Playing on a phone. Text at least 12 px, controls at least 44 x 44 px.
  await turn(page, 'sideways');
  await arrive(page);
  await tapHotspot(page, content.mapStand);
  await expect(inventoryItem(page, content.mapItem)).toBeAttached();
  // The bag, the goals' header and the worlds; then, with the broken guitar held, the cross that
  // puts it away; then the bag opened, its items, the map's "Use on…" and its close button.
  const sized = async () => {
    for (const { text, px } of await textSizes(page.locator('.ui-bar, .goals, .stats, .worlds, .inventory')))
      expect(px, `"${text}"`).toBeGreaterThanOrEqual(12);
    const controls = await boxes(page.locator('.inventory button, .worlds button, .goals-toggle'));
    expect(controls.length).toBeGreaterThan(2);
    for (const { name, width, height } of controls) {
      expect(width, name).toBeGreaterThanOrEqual(44);
      expect(height, name).toBeGreaterThanOrEqual(44);
    }
    return controls.map(({ name }) => name);
  };
  // The Map button beside the bag too (inventory spec, "The map within reach").
  const mapName = itemText('map');
  expect(await sized()).toEqual(
    expect.arrayContaining([expect.stringMatching(/^Inventory/), expect.stringMatching(/^Goals/), mapName]),
  );
  await tapItem(page, content.brokenGuitar);
  await expect(inventory(page)).toBeHidden();
  expect(await sized()).toEqual(expect.arrayContaining([expect.stringMatching(/^Put away/)]));
  await bag(page).tap();
  await expect(inventory(page)).toBeVisible();
  expect(await sized()).toEqual(
    expect.arrayContaining([expect.stringMatching(content.brokenGuitar), `Use ${mapName} on…`, 'Close inventory']),
  );
  await page.screenshot({ path: test.info().outputPath('sideways-inventory.png') });
  await page.getByRole('button', { name: 'Close inventory' }).tap();
  await page.screenshot({ path: test.info().outputPath('sideways-map-button.png') });
  await expect(worlds(page)).toBeVisible();
});

test('Held sideways: a conversation a finger can use', async ({ page }) => {
  // Requirement: Playing on a phone. The line at least 14 px, the reply box's text 16 px (no
  // zoom on focus), every reply, Leave and Say at least 44 px tall.
  await talkToBartender(page);
  const panel = conversation(page);
  for (const { text, px } of await textSizes(panel)) expect(px, `"${text}"`).toBeGreaterThanOrEqual(12);
  expect(await textSizes(panel.locator('.dialogue-line'))).toEqual([{ text: 'What can I get you?', px: expect.any(Number) }]);
  for (const { px } of await textSizes(panel.locator('.dialogue-line'))) expect(px).toBeGreaterThanOrEqual(14);
  const box = panel.getByRole('textbox');
  expect(parseFloat(await box.evaluate((e) => getComputedStyle(e).fontSize))).toBeGreaterThanOrEqual(16);
  const controls = await boxes(panel.locator('button, textarea'));
  expect(controls.length).toBeGreaterThanOrEqual(5);
  for (const { name, width, height } of controls) {
    expect(height, name).toBeGreaterThanOrEqual(44);
    expect(width, name).toBeGreaterThanOrEqual(44);
  }
  await expect(game(page)).toHaveAttribute('data-close-up', /\S/);
  await page.waitForTimeout(2_000);
  await page.screenshot({ path: test.info().outputPath('sideways-conversation.png') });
});

test('Held sideways: the goals scroll beside a conversation', async ({ page }) => {
  // Requirement: Playing on a phone. The goals, opened during a conversation, stay clear of its
  // drawer down the right, and a list longer than the screen scrolls.
  await talkToBartender(page);
  const goals = page.locator('.goals');
  const toggle = page.locator('.goals-toggle');
  if ((await toggle.getAttribute('aria-expanded')) !== 'true') await toggle.click();
  const body = page.locator('.goals-body');
  await expect(body).toBeVisible();
  // A long act: more goals than fit (the list's own rows, repeated).
  await page.locator('.goals-list').first().evaluate((list) => {
    const row = list.querySelector('li');
    for (let i = 0; row && i < 30; i++) list.append(row.cloneNode(true));
  });
  expect(await body.evaluate((e) => e.scrollHeight > e.clientHeight)).toBe(true);
  const drawer = (await conversation(page).boundingBox())!;
  const box = (await goals.boundingBox())!;
  expect(box.x + box.width).toBeLessThanOrEqual(drawer.x + 1);
  expect(box.y + box.height).toBeLessThanOrEqual(page.viewportSize()!.height + 1);
  await page.screenshot({ path: test.info().outputPath('sideways-goals-in-talk.png') });
});

test('Typing a reply', async ({ page }) => {
  // Requirement: Playing on a phone. With the reply box focused and the screen 45% shorter (the
  // keyboard), the panel keeps its sizes and the box stays on screen. (On iOS, where the keyboard
  // lies over the page, this is checked by hand on a device.)
  await talkToBartender(page);
  const panel = conversation(page);
  const field = panel.getByRole('textbox');
  await field.focus();
  const size = page.viewportSize();
  if (!size) throw new Error('no viewport');
  await page.setViewportSize({ width: size.width, height: Math.round(size.height * 0.55) });
  await expect.poll(() => page.evaluate(() => innerHeight)).toBe(Math.round(size.height * 0.55));
  for (const { px } of await textSizes(panel.locator('.dialogue-line'))) expect(px).toBeGreaterThanOrEqual(14);
  expect(parseFloat(await field.evaluate((e) => getComputedStyle(e).fontSize))).toBeGreaterThanOrEqual(16);
  for (const { name, height } of await boxes(panel.locator('.dialogue-options button, textarea')))
    expect(height, name).toBeGreaterThanOrEqual(44);
  await expect
    .poll(async () => {
      const box = await field.boundingBox();
      const height = await page.evaluate(() => innerHeight);
      return box !== null && box.y >= 0 && box.y + box.height <= height;
    }, 'the reply box is on screen')
    .toBe(true);
  await page.screenshot({ path: test.info().outputPath('keyboard-up.png') });
});

test('Opening the map with a tap', async ({ page }) => {
  // Requirements: Items with a use of their own (inventory spec), The map (scenes spec). On a
  // phone held sideways: a tap on the map in the bag says why it stays shut until the cop has
  // marked it; its "Use on…" hands it to him; then a tap on it opens the Map, whatever is held,
  // and a tap on a marked place goes there.
  test.slow();
  await turn(page, 'sideways');
  await arrive(page);
  await tapHotspot(page, content.mapStand);
  await expect(inventoryItem(page, content.mapItem)).toBeAttached();
  await skipLines(page);
  const unmarkedMapLine = linesOf(
    (itemIn('map').onUse as { when?: unknown[] }[]).find(
      (u) => JSON.stringify(u.when) === JSON.stringify([{ world: 'street' }, { not: { flag: 'crows-marked' } }]),
    ),
  )[0]!;
  await tapItem(page, content.mapItem);
  await expect(game(page)).toHaveAttribute('data-say', unmarkedMapLine);
  await expect(game(page)).toHaveAttribute('data-scene', content.coachStation);
  await skipLines(page);
  // The cop marks it, handed over by touch.
  await holdItem(page, content.mapItem, 'tap');
  await expect(page.locator('.inventory-held')).toBeVisible();
  await tapHotspot(page, content.cop);
  await expect(game(page)).toHaveAttribute('data-say', nodeLine('cop-act1', 'map-hold-it-flat'), { timeout: 15_000 });
  await finishMarking(page);
  await skipLines(page);
  await expect(game(page)).not.toHaveAttribute('data-cue', 'on', { timeout: 30_000 });
  // Something else held: a tap on the map still opens it.
  await tapItem(page, content.brokenGuitar);
  await expect(page.locator('.inventory-held')).toBeVisible();
  await tapItem(page, content.mapItem);
  await expect(game(page)).toHaveAttribute('data-scene', content.map, { timeout: 15_000 });
  await expect(page.locator('.inventory-held')).toBeHidden();
  // The Map button beside the bag opens it too (inventory spec, "The map within reach"): back to
  // the coach station, then a tap on it.
  await tapHotspot(page, content.places.coachStation);
  await expect(game(page)).toHaveAttribute('data-scene', content.coachStation, { timeout: 15_000 });
  await expect(game(page)).not.toHaveAttribute('data-cue', 'on', { timeout: 15_000 });
  await page.getByRole('button', { name: content.mapItem, exact: true }).tap();
  await expect(game(page)).toHaveAttribute('data-scene', content.map, { timeout: 15_000 });
  await page.screenshot({ path: test.info().outputPath('map-opened-by-tap.png') });
  await tapHotspot(page, content.places.pub);
  await expect(game(page)).toHaveAttribute('data-scene', content.opening, { timeout: 15_000 });
});

test('Walking with a tap', async ({ page }) => {
  // Requirement: Click to walk. A tap on the floor walks the character there.
  await turn(page, 'sideways');
  await arrive(page);
  const spot = { x: 600, y: 585 };
  await tapScene(page, spot);
  await expect
    .poll(async () => {
      const at = await playerPosition(page);
      return at && Math.hypot(at.x - spot.x, at.y - spot.y);
    })
    .toBeLessThan(24);
});

test('Running on a touch screen', async ({ page }) => {
  // Requirement: Click to walk, "Running". Two taps on the same spot within 300 ms run there.
  const clips: string[] = [];
  await page.exposeFunction('played', (clip: string) => clips.push(clip));
  await page.addInitScript(() => {
    new MutationObserver(() => {
      const clip = document.querySelector('#game')?.getAttribute('data-player-animation');
      if (clip) (window as unknown as { played: (c: string) => void }).played(clip);
    }).observe(document, { attributes: true, subtree: true, attributeFilter: ['data-player-animation'] });
  });
  await turn(page, 'sideways');
  await arrive(page);
  const spot = await onPage(page, { x: 200, y: 580 });
  // Both taps in one go, in the page: under CI's software WebGL each tap sent from the test
  // waits for a drawn frame, hundreds of ms, and a real double tap is quicker than that.
  await page.locator('#game canvas').evaluate((canvas, at) => {
    for (const type of ['pointerdown', 'pointerup', 'pointerdown', 'pointerup'])
      canvas.dispatchEvent(
        new PointerEvent(type, { pointerType: 'touch', isPrimary: true, bubbles: true, clientX: at.x, clientY: at.y }),
      );
  }, spot);
  await expect.poll(() => clips).toContain('run');
});

test('Skipping with a tap', async ({ page }) => {
  // Requirement: Skipping a line. A tap on the room while a line is up skips it, also in a
  // click's exchange (a cutscene), and doesn't walk.
  await turn(page, 'sideways');
  await arrive(page);
  // The map stand's one line, tapped away.
  await tapHotspot(page, content.mapStand);
  await expect(inventoryItem(page, content.mapItem)).toBeAttached();
  await expect(game(page)).not.toHaveAttribute('data-say', '', { timeout: 10_000 });
  await tapScene(page, { x: 300, y: 590 });
  await expect(game(page)).toHaveAttribute('data-say', '', { timeout: 1_500 });
  // The map handed to the cop: his lines are an exchange, a cutscene.
  await holdItem(page, content.mapItem, 'tap');
  await tapHotspot(page, content.cop);
  await expect(game(page)).toHaveAttribute('data-cue', 'on', { timeout: 10_000 });
  await expect(game(page)).not.toHaveAttribute('data-say', '', { timeout: 10_000 });
  const line = await game(page).getAttribute('data-say');
  const at = await playerPosition(page);
  // A line is up for 3 s at least: one gone well before that was skipped.
  await tapScene(page, { x: 300, y: 590 });
  await expect(game(page)).not.toHaveAttribute('data-say', line ?? '', { timeout: 1_500 });
  await page.waitForTimeout(500);
  expect(await playerPosition(page)).toEqual(at);
});

test('Naming a hotspot on a touch screen', async ({ page }) => {
  // Requirement: Hotspots, "Hovering a hotspot". On a touch screen, a tapped hotspot is named
  // while the character walks to it.
  await turn(page, 'sideways');
  await arrive(page);
  await tapHotspot(page, content.departures);
  await expect(game(page)).toHaveAttribute('data-hover', content.departures, { timeout: 1_000 });
  await expect(page.locator('.ui-bar-name')).toHaveText(content.departures);
});

test('A finger-sized target', async ({ page }) => {
  // Requirement: Hotspots. A small hotspot, such as a pin on the map, is a target a finger can hit:
  // a tap just beside it, within 22 CSS pixels, picks it.
  await turn(page, 'sideways');
  await seedSave(page, {
    room: content.map,
    act: '1',
    goals: [],
    stats: content.newStats,
    flags: { arrived: true, 'crows-marked': true },
    inventory: { items: ['broken-guitar', 'map'], pickedUp: ['map'] },
    journey: { gathered: [], left: { street: { room: content.coachStation } } },
  });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', content.map);
  const pin = hotspot(page, content.places.pub);
  await expect.poll(() => pin.boundingBox(), { message: 'the pin is placed', timeout: 20_000 }).not.toBeNull();
  const box = (await pin.boundingBox())!;
  // Its badge is about a finger wide, but not the pin under it: beside the pin's post, off what
  // is drawn there, below the badge.
  const beside = { x: box.x + box.width / 2 + 16, y: box.y + box.height * 0.6 };
  // Once the room takes input there (pointed at, it names the pin), the finger taps it.
  await expect(async () => {
    await page.mouse.move(beside.x, beside.y + 1);
    await page.mouse.move(beside.x, beside.y);
    await expect(game(page)).toHaveAttribute('data-hover', content.places.pub, { timeout: 500 });
  }).toPass({ timeout: 15_000 });
  await page.touchscreen.tap(beside.x, beside.y);
  await expect(game(page)).toHaveAttribute('data-scene', content.opening, { timeout: 15_000 });
});

test('Held sideways: drawn at no more than twice the screen size', async ({ page }) => {
  // Requirement: Playing on a phone. The canvas draws at most 2 pixels per CSS pixel each way.
  await turn(page, 'sideways');
  await arrive(page);
  const drawn = await page.locator('#game canvas').evaluate((c: HTMLCanvasElement) => ({
    dpr: devicePixelRatio,
    width: c.width,
    height: c.height,
    cssWidth: c.clientWidth,
    cssHeight: c.clientHeight,
  }));
  expect(drawn.dpr).toBe(3);
  expect(drawn.width).toBeLessThanOrEqual(2 * drawn.cssWidth);
  expect(drawn.height).toBeLessThanOrEqual(2 * drawn.cssHeight);
});

test('The title screen held sideways', async ({ page }) => {
  // Requirement: Playing on a phone. New game and Continue both show without scrolling.
  await seedSave(page, { room: content.coachStation, act: '1', goals: [], stats: content.newStats });
  await turn(page, 'sideways');
  await page.goto('/');
  const size = page.viewportSize();
  if (!size) throw new Error('no viewport');
  for (const name of ['Continue', 'New game']) {
    const button = page.getByRole('button', { name });
    await expect(button).toBeVisible();
    const box = await button.boundingBox();
    if (!box) throw new Error(`no ${name}`);
    expect(box.y).toBeGreaterThanOrEqual(0);
    expect(box.y + box.height, name).toBeLessThanOrEqual(size.height);
    expect(box.x + box.width, name).toBeLessThanOrEqual(size.width);
  }
  await page.screenshot({ path: test.info().outputPath('title-sideways.png') });
});

/** Records each request for full screen and each orientation lock, then lets them through. */
async function watchFullscreen(page: Page): Promise<void> {
  await page.addInitScript(() => {
    const seen = { requests: [] as (string | null)[], locks: [] as string[] };
    (window as unknown as { fullscreenSeen: typeof seen }).fullscreenSeen = seen;
    const request = Element.prototype.requestFullscreen;
    Element.prototype.requestFullscreen = function (this: Element, options?: FullscreenOptions) {
      seen.requests.push(options?.navigationUI ?? null);
      return request.call(this, options);
    };
    const orientation = screen.orientation as ScreenOrientation & { lock?: (to: string) => Promise<void> };
    const lock = orientation.lock?.bind(orientation);
    orientation.lock = (to: string) => {
      seen.locks.push(to);
      return lock ? lock(to) : Promise.resolve();
    };
  });
}

function fullscreenSeen(page: Page): Promise<{ requests: (string | null)[]; locks: string[] }> {
  return page.evaluate(() => (window as unknown as { fullscreenSeen: { requests: (string | null)[]; locks: string[] } }).fullscreenSeen);
}

test('Going full screen on a phone', async ({ page }) => {
  // Requirement: Full screen. Where the browser can put the page full screen, the first tap
  // (here Continue) does, with its bars hidden, and locks it sideways; the room then fills the
  // whole screen.
  await watchFullscreen(page);
  await seedSave(page, { room: content.coachStation, act: '1', stats: content.newStats, goals: [] });
  await turn(page, 'sideways');
  await page.goto('/');
  await page.getByRole('button', { name: 'Continue' }).tap();
  await expect(game(page)).toHaveAttribute('data-scene', content.coachStation);
  await expect.poll(async () => (await fullscreenSeen(page)).requests).toEqual(['hide']);
  await expect.poll(() => page.evaluate(() => document.fullscreenElement === document.documentElement)).toBe(true);
  await expect.poll(async () => (await fullscreenSeen(page)).locks).toEqual(['landscape']);

  const size = page.viewportSize();
  const gameBox = await game(page).boundingBox();
  const canvas = await page.locator('#game canvas').boundingBox();
  if (!size || !gameBox || !canvas) throw new Error('no viewport, game or canvas');
  // The game takes the whole screen, and the room all of it one way and at least 90% the other.
  expect(gameBox).toEqual({ x: 0, y: 0, width: size.width, height: size.height });
  expect(Math.max(canvas.width / size.width, canvas.height / size.height)).toBeGreaterThanOrEqual(0.99);
  expect(Math.min(canvas.width / size.width, canvas.height / size.height)).toBeGreaterThanOrEqual(0.9);
  await page.screenshot({ path: test.info().outputPath('fullscreen-room.png') });

  // The button leaves full screen, and brings it back.
  const leave = page.getByRole('button', { name: 'Leave full screen' });
  await expect(leave).toBeVisible();
  const box = await leave.boundingBox();
  expect(box?.width).toBeGreaterThanOrEqual(44);
  expect(box?.height).toBeGreaterThanOrEqual(44);
  await leave.tap();
  await expect.poll(() => page.evaluate(() => document.fullscreenElement)).toBeNull();
  await page.getByRole('button', { name: 'Full screen', exact: true }).tap();
  await expect.poll(() => page.evaluate(() => document.fullscreenElement !== null)).toBe(true);
});

test('Full screen from the home screen', async ({ page, request }) => {
  // Requirement: Full screen. Where there is no Fullscreen API for a page (iOS Safari),
  // the game added to the home screen opens full screen and sideways.
  await page.goto('/');
  await expect(page.locator('meta[name="viewport"]')).toHaveAttribute('content', /viewport-fit=cover/);
  await expect(page.locator('meta[name="apple-mobile-web-app-capable"]')).toHaveAttribute('content', 'yes');
  await expect(page.locator('meta[name="apple-mobile-web-app-status-bar-style"]')).toHaveAttribute('content', 'black-translucent');
  const href = await page.locator('link[rel="manifest"]').getAttribute('href');
  if (!href) throw new Error('no manifest link');
  const response = await request.get(href);
  expect(response.ok()).toBe(true);
  const manifest = (await response.json()) as { display: string; orientation: string; icons: { src: string }[] };
  expect(manifest.display).toBe('fullscreen');
  expect(manifest.orientation).toBe('landscape');
  for (const icon of manifest.icons) expect((await request.get(icon.src)).ok(), icon.src).toBe(true);
  const touchIcon = await page.locator('link[rel="apple-touch-icon"]').getAttribute('href');
  expect(touchIcon && (await request.get(touchIcon)).ok()).toBe(true);
});

test('Full screen on iPhone Safari: the button says how to play from the home screen', async ({ page }) => {
  // Requirement: Full screen. Where the browser has no Fullscreen API for a page (Safari on
  // iPhone), the full-screen button is still there, and says how to add the game to the home
  // screen, which plays it with no browser bars.
  await page.addInitScript(() => {
    Object.defineProperty(Document.prototype, 'fullscreenEnabled', { get: () => false });
    Object.defineProperty(Navigator.prototype, 'userAgent', {
      get: () =>
        'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1',
    });
  });
  await seedSave(page, { room: content.coachStation, act: '1', stats: content.newStats, goals: [] });
  await turn(page, 'sideways');
  await page.goto('/');
  await page.getByRole('button', { name: 'Continue' }).tap();
  await expect(game(page)).toHaveAttribute('data-scene', content.coachStation);
  const button = page.getByRole('button', { name: 'Full screen', exact: true });
  await expect(button).toBeVisible();
  await button.tap();
  const how = page.getByRole('region', { name: 'Play full screen' });
  await expect(how).toBeVisible();
  await expect(how).toContainText('Add to Home Screen');
  await expect(how).toContainText('Share');
  await expect(button).toHaveAttribute('aria-expanded', 'true');
  const box = await how.boundingBox();
  const size = page.viewportSize();
  if (!box || !size) throw new Error('no note or viewport');
  expect(box.x).toBeGreaterThanOrEqual(0);
  expect(box.y).toBeGreaterThanOrEqual(0);
  expect(box.x + box.width).toBeLessThanOrEqual(size.width);
  expect(box.y + box.height).toBeLessThanOrEqual(size.height);
  await page.screenshot({ path: test.info().outputPath('fullscreen-how.png') });
  await how.getByRole('button', { name: 'Got it' }).tap();
  await expect(how).toBeHidden();
});

test('Opened from the home screen, there is no full-screen button', async ({ page }) => {
  // Requirement: Full screen. Added to the home screen on iPhone, the game is full screen already.
  await page.addInitScript(() => {
    Object.defineProperty(Document.prototype, 'fullscreenEnabled', { get: () => false });
    Object.defineProperty(Navigator.prototype, 'standalone', { get: () => true });
  });
  await seedSave(page, { room: content.coachStation, act: '1', stats: content.newStats, goals: [] });
  await turn(page, 'sideways');
  await page.goto('/');
  await page.getByRole('button', { name: 'Continue' }).tap();
  await expect(game(page)).toHaveAttribute('data-scene', content.coachStation);
  await expect(page.getByRole('button', { name: 'Mute' }).or(page.getByRole('button', { name: 'Unmute' }))).toBeVisible();
  await expect(page.getByRole('button', { name: 'Full screen', exact: true })).toHaveCount(0);
});

test('Held sideways: the Wall of Fame zooms in, and a tap goes back', async ({ page }) => {
  // The picture view (presentation/ui/picture.ts) on a touch screen: the pictures cover the scene,
  // their caption and Leave can be read and reached, and a tap closes them without walking.
  await turn(page, 'sideways');
  await seedSave(page, { room: 'pub', act: '1', goals: [], stats: { followers: 0, musicians: 0, practice: 0, instruments: 1 } });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'pub');
  await tapHotspot(page, content.wallOfFame);
  const view = page.locator('.picture-view');
  await expect(view).toBeVisible({ timeout: 15_000 });
  await expect(view.locator('.picture-caption')).toHaveText(linesOf(hotspotIn('pub', 'fame'))[0]!);
  const leave = await view.getByRole('button', { name: 'Leave' }).boundingBox();
  expect(leave?.height).toBeGreaterThanOrEqual(44);
  const scene = await page.locator('#game canvas').boundingBox();
  const shown = await view.boundingBox();
  expect(shown?.height).toBeCloseTo(scene!.height, 0);
  await page.waitForTimeout(2_000);
  await page.screenshot({ path: test.info().outputPath('wall-of-fame-phone.png') });
  const at = await playerPosition(page);
  await page.touchscreen.tap(scene!.x + scene!.width / 2, scene!.y + scene!.height / 2);
  await expect(view).toBeHidden();
  await page.waitForTimeout(500);
  expect(await playerPosition(page)).toEqual(at);
});
