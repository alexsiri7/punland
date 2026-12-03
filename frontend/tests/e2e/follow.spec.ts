import { readFileSync } from 'node:fs';
import { deflateRawSync } from 'node:zlib';
import type { Page } from '@playwright/test';
import { readGlb } from '../../src/assets/glb';
import { roomsToMetres } from '../../src/assets/metres';
import { expect, test } from './fixtures';
import { clickScene, content, game, hotspot, playerPosition, tuneStoryBundle } from './play';

// Acceptance tests for "A room bigger than the view" in openspec/specs/scenes/spec.md and "Floor
// points in metres" in openspec/specs/architecture/spec.md (#233): Tune Story with every room
// converted to metres, and its High Street made a long street, 20 m of pavement, whose camera
// follows the cat within 6 m either side of the middle.

type Json = Record<string, any>;

/** The page that plays Tune Story's rooms in metres from the High Street, its pavement 20 m long and followed. */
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
  street.walkable = [
    { x: -10, z: -1.56 },
    { x: 10, z: -1.56 },
    { x: 10, z: 0 },
    { x: -10, z: 0 },
  ];
  street.camera = { follow: true, bounds: { minX: -6, maxX: 6 } };
  const files: Record<string, unknown> = { 'manifest.json': bundle.manifest };
  for (const [path, json] of Object.entries(bundle.json)) if (!path.startsWith('characters/')) files[path] = json;
  for (const [id, room] of Object.entries(converted.rooms)) files[`content/rooms/${id}.json`] = room;
  const packed = deflateRawSync(Buffer.from(JSON.stringify({ files, start: { room: 'high-street' } }))).toString('base64url');
  return `/#draft=${packed}`;
}

/** Walks to a point of the room's scene and waits until the cat stands still. */
async function walkTo(page: Page, at: { x: number; y: number }): Promise<void> {
  await clickScene(page, at);
  let last = '';
  await expect
    .poll(async () => {
      const now = (await game(page).getAttribute('data-player')) ?? '';
      const still = now === last;
      last = now;
      return still;
    }, { intervals: [400] })
    .toBe(true);
}

test('Walking along a room bigger than the view', async ({ page }) => {
  await page.goto(longStreetUrl());
  await expect(game(page)).toHaveAttribute('data-scene', content.highStreet);
  await expect.poll(() => playerPosition(page)).not.toBeNull();
  // In metres, to the centimetre.
  expect((await game(page).getAttribute('data-player')) ?? '').toMatch(/^-?\d+(\.\d+)?,-?\d+(\.\d+)?$/);
  const flyer = hotspot(page, content.lessonFlyer);
  await expect.poll(() => flyer.boundingBox()).not.toBeNull();
  const before = (await flyer.boundingBox())!;
  await page.screenshot({ path: test.info().outputPath('long-street-start.png') });

  // Walking right along the street: the view pans after the cat, and the flyer's button with it.
  for (let i = 0; i < 4; i++) await walkTo(page, { x: 1240, y: 600 });
  const far = (await playerPosition(page))!;
  expect(far.x).toBeGreaterThan(8);
  const panned = await flyer.boundingBox();
  if (panned) expect(panned.x).toBeLessThan(before.x - 300);
  await page.screenshot({ path: test.info().outputPath('long-street-far.png') });

  // The view stops at the room's bounds (6 m): the cat walks on to the floor's end, near the frame's edge.
  await walkTo(page, { x: 1270, y: 600 });
  expect((await playerPosition(page))!.x).toBeGreaterThan(9.5);

  // And back: the view comes back with the cat, and the flyer with it.
  for (let i = 0; i < 6 && (await playerPosition(page))!.x > 2; i++) await walkTo(page, { x: 40, y: 600 });
  expect((await playerPosition(page))!.x).toBeLessThanOrEqual(2);
  await expect.poll(() => flyer.boundingBox()).not.toBeNull();
  await page.screenshot({ path: test.info().outputPath('long-street-back.png') });
});
