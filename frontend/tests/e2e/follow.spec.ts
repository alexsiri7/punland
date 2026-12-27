import { readFileSync } from 'node:fs';
import { deflateRawSync } from 'node:zlib';
import type { Page } from '@playwright/test';
import { readGlb } from '../../src/assets/glb';
import { roomsToMetres } from '../../src/assets/metres';
import { expect, test } from './fixtures';
import { clickHotspot, clickScene, content, game, hotspot, playerPosition, tuneStoryBundle } from './play';

// Acceptance tests for "A room bigger than the view" in openspec/specs/scenes/spec.md and "Floor
// points in metres" in openspec/specs/architecture/spec.md (#233): Tune Story with every room
// converted to metres, and its High Street a long street (its own floor, 14.6 m either side of the
// middle), whose camera follows the cat within 6 m either side of the middle.

type Json = Record<string, any>;

/** The page that plays Tune Story's rooms in metres from the High Street, its own long pavement (to 14.6 m either side), followed within 6 m of the middle. */
function longStreetUrl(): string {
  const bundle = tuneStoryBundle();
  const rooms: Record<string, Json> = {};
  for (const [path, json] of Object.entries(bundle.json)) {
    const id = /^content\/rooms\/(.*)\.json$/.exec(path)?.[1];
    if (id) rooms[id] = json as Json;
  }
  const registry = bundle.json['assets/models.json'] as { models: { id: string; model3d: { file: string } }[] };
  const fileOf = Object.fromEntries(registry.models.map((m) => [m.id, m.model3d.file]));
  const glbOf = (room: string) => {
    const file = fileOf[rooms[room]?.model];
    return file ? readGlb(new Uint8Array(readFileSync(new URL(`../../public/${file}`, import.meta.url)))) : null;
  };
  const converted = roomsToMetres(rooms, glbOf);
  if (converted.problems.length > 0) throw new Error(converted.problems.join('\n'));
  const street = converted.rooms['high-street']!;
  street.camera = { follow: true, bounds: { minX: -6, maxX: 6 } };
  // Nobody on their rounds: a click on the pavement can land on the bug-walker strolling by just
  // then and open a chat, which ends the walk.
  street.hotspots = street.hotspots.filter((h: Json) => !h.target.patrol);
  const files: Record<string, unknown> = { 'manifest.json': bundle.manifest };
  for (const [path, json] of Object.entries(bundle.json)) if (!path.startsWith('characters/')) files[path] = json;
  for (const [id, room] of Object.entries(converted.rooms)) files[`content/rooms/${id}.json`] = room;
  const packed = deflateRawSync(Buffer.from(JSON.stringify({ files, start: { room: 'high-street' } }))).toString('base64url');
  return `/#draft=${packed}`;
}

/** Walks to a point of the room's scene and waits until the cat has got there and stands still. */
async function walkTo(page: Page, at: { x: number; y: number }): Promise<void> {
  const from = await game(page).getAttribute('data-player');
  await clickScene(page, at);
  // Moving first (a click at the floor's edge it already stands at leaves it where it is), then idle.
  await expect.poll(() => game(page).getAttribute('data-player'), { timeout: 5_000 }).not.toBe(from).catch(() => {});
  await expect(game(page)).toHaveAttribute('data-player-animation', 'idle', { timeout: 30_000 });
  // The view eases after the cat a moment longer than he walks: the next click lands on the floor
  // where the view has come to rest, not where it was a frame ago.
  let last = await viewAt(page);
  await expect
    .poll(async () => {
      await page.waitForTimeout(250);
      const now = await viewAt(page);
      const moved = Math.abs(now - last);
      last = now;
      return moved;
    }, { timeout: 15_000, intervals: [0], message: 'the view comes to rest' })
    .toBeLessThan(1);
}

/** Where the room's hotspot buttons are across the page, together: they move with the view. */
function viewAt(page: Page): Promise<number> {
  return page.evaluate(() =>
    [...document.querySelectorAll('#game button[data-hotspot]')].reduce((sum, b) => sum + b.getBoundingClientRect().x, 0),
  );
}

test('Walking along a room bigger than the view', async ({ page }) => {
  test.slow(); // a dozen walks along the street, on CI's software-drawn frames
  await page.goto(longStreetUrl());
  await expect(game(page)).toHaveAttribute('data-scene', content.highStreet);
  await expect.poll(() => playerPosition(page)).not.toBeNull();
  // In metres, to the centimetre.
  expect((await game(page).getAttribute('data-player')) ?? '').toMatch(/^-?\d+(\.\d+)?,-?\d+(\.\d+)?$/);
  // The Song Master's intercom, right of the music shop: a hotspot along the street.
  const intercom = hotspot(page, content.intercom);
  await expect.poll(() => intercom.boundingBox()).not.toBeNull();
  const before = (await intercom.boundingBox())!;
  const shop = hotspot(page, content.musicShop);
  await expect.poll(() => shop.boundingBox()).not.toBeNull();
  const shopBefore = (await shop.boundingBox())!;
  await page.screenshot({ path: test.info().outputPath('long-street-start.png') });

  // Walking right along the street: the view pans after the cat, and the intercom's button with it.
  for (let i = 0; i < 4; i++) await walkTo(page, { x: 1240, y: 600 });
  const far = (await playerPosition(page))!;
  expect(far.x).toBeGreaterThan(8);
  await expect(intercom).toBeAttached();
  const panned = await intercom.boundingBox();
  if (panned) expect(panned.x).toBeLessThan(before.x - 300);
  else await expect(intercom).toBeHidden();
  await page.screenshot({ path: test.info().outputPath('long-street-far.png') });

  // The view stops at the room's bounds (6 m): the cat walks on to the floor's end, near the frame's edge.
  await walkTo(page, { x: 1270, y: 600 });
  expect((await playerPosition(page))!.x).toBeGreaterThan(9.5);

  // And back: walking left a few metres at a time, the view comes back with the cat, and the
  // music shop's button with it, near where it was at the start.
  for (let i = 0; i < 10 && (await playerPosition(page))!.x > 0; i++) await walkTo(page, { x: 200, y: 600 });
  expect((await playerPosition(page))!.x).toBeLessThanOrEqual(0);
  await expect.poll(async () => Math.abs(((await shop.boundingBox())?.x ?? -9999) - shopBefore.x)).toBeLessThan(500);
  await page.screenshot({ path: test.info().outputPath('long-street-back.png') });
});

/** Tune Story on the High Street outside The Co-op, with a `co-op` door hotspot (`door: true`). */
function coOpDoorUrl(): string {
  const bundle = tuneStoryBundle();
  const rooms: Record<string, Json> = {};
  for (const [path, json] of Object.entries(bundle.json)) {
    const id = /^content\/rooms\/(.*)\.json$/.exec(path)?.[1];
    if (id) rooms[id] = json as Json;
  }
  const registry = bundle.json['assets/models.json'] as { models: { id: string; model3d: { file: string } }[] };
  const fileOf = Object.fromEntries(registry.models.map((m) => [m.id, m.model3d.file]));
  const glbOf = (room: string) => {
    const file = fileOf[rooms[room]?.model];
    return file ? readGlb(new Uint8Array(readFileSync(new URL(`../../public/${file}`, import.meta.url)))) : null;
  };
  const converted = roomsToMetres(rooms, glbOf);
  if (converted.problems.length > 0) throw new Error(converted.problems.join('\n'));
  const street = converted.rooms['high-street']!;
  street.start = { x: 8.8, z: -0.6 };
  street.camera = { follow: true, bounds: { minX: -8, maxX: 8 } };
  // In place of the story's own Co-op door (no door leaf to open), one that opens.
  street.hotspots = street.hotspots.filter((h: Json) => h.target?.node !== 'co-op');
  street.hotspots.push({
    id: 'co-op',
    name: 'The Co-op',
    verb: 'Go in',
    target: { node: 'co-op' },
    walkTo: { x: 8.15, z: -1.05 },
    door: true,
    interactions: [{ verb: 'go', effects: [{ goTo: 'music-shop', at: { x: -2.35, z: -0.59 }, via: 'door' }] }],
  });
  const files: Record<string, unknown> = { 'manifest.json': bundle.manifest };
  for (const [path, json] of Object.entries(bundle.json)) if (!path.startsWith('characters/')) files[path] = json;
  for (const [id, room] of Object.entries(converted.rooms)) files[`content/rooms/${id}.json`] = room;
  const packed = deflateRawSync(Buffer.from(JSON.stringify({ files, start: { room: 'high-street' } }))).toString('base64url');
  return `/#draft=${packed}`;
}

test('High Street Co-op door opens in game (#683)', async ({ page }) => {
  await page.goto(coOpDoorUrl());
  await expect(game(page)).toHaveAttribute('data-scene', content.highStreet);
  await expect.poll(() => hotspot(page, 'The Co-op').boundingBox()).not.toBeNull();
  await page.evaluate(() => {
    const el = document.querySelector<HTMLElement>('#game')!;
    const log: string[] = [];
    (window as unknown as { coopDoorLog: string[] }).coopDoorLog = log;
    const note = () => log.push(`${el.dataset.scene}|${el.dataset.doors ?? ''}`);
    new MutationObserver(note).observe(el, { attributes: true, attributeFilter: ['data-scene', 'data-doors'] });
  });
  await clickHotspot(page, 'The Co-op');
  await expect(game(page)).toHaveAttribute('data-doors', /\bco-op\b/, { timeout: 20_000 });
  await page.screenshot({ path: test.info().outputPath('coop-door-open.png') });
  await expect(game(page)).toHaveAttribute('data-scene', 'music-shop', { timeout: 20_000 });
  const log = await page.evaluate(() => (window as unknown as { coopDoorLog: string[] }).coopDoorLog);
  expect(log.some((entry) => /^high-street\|.*\bco-op\b/.test(entry))).toBe(true);
});
