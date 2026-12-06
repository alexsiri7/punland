import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';
import { type Glb, type Mat4, readGlb, type Vec3 } from '../../src/assets/glb';

const PUBLIC = resolve(__dirname, '../../public');

const IDENTITY: Mat4 = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];

function multiply(a: Mat4, b: Mat4): Mat4 {
  const out = new Array<number>(16).fill(0);
  for (let col = 0; col < 4; col++) {
    for (let row = 0; row < 4; row++) {
      let sum = 0;
      for (let k = 0; k < 4; k++) sum += a[k * 4 + row]! * b[col * 4 + k]!;
      out[col * 4 + row] = sum;
    }
  }
  return out;
}

function transform(m: Mat4, p: Vec3): Vec3 {
  return [
    m[0]! * p[0] + m[4]! * p[1] + m[8]! * p[2] + m[12]!,
    m[1]! * p[0] + m[5]! * p[1] + m[9]! * p[2] + m[13]!,
    m[2]! * p[0] + m[6]! * p[1] + m[10]! * p[2] + m[14]!,
  ];
}

function worldBoundsY(glb: Glb, match: (name: string) => boolean): { minY: number; maxY: number } | null {
  let minY = Infinity;
  let maxY = -Infinity;

  const visit = (index: number, parent: Mat4) => {
    const node = glb.nodes[index];
    if (!node) return;
    const world = multiply(parent, node.local);
    if (match(node.name)) {
      if (node.mesh !== null) {
        for (const prim of glb.meshes[node.mesh] ?? []) {
          if (!prim.bounds) continue;
          const { min, max } = prim.bounds;
          for (const x of [min[0], max[0]]) {
            for (const y of [min[1], max[1]]) {
              for (const z of [min[2], max[2]]) {
                const wy = transform(world, [x, y, z])[1];
                if (wy < minY) minY = wy;
                if (wy > maxY) maxY = wy;
              }
            }
          }
        }
      } else {
        const wy = world[13]!;
        if (wy < minY) minY = wy;
        if (wy > maxY) maxY = wy;
      }
    }
    for (const child of node.children) visit(child, world);
  };

  for (const root of glb.roots) visit(root, IDENTITY);
  return Number.isFinite(minY) ? { minY, maxY } : null;
}

function loadGlb(relativePath: string): Glb {
  return readGlb(new Uint8Array(readFileSync(resolve(PUBLIC, relativePath))));
}

describe('waist-height counters (#396, #397)', () => {
  const protagonist = loadGlb('models/characters/protagonist.glb');
  const protagonistBounds = worldBoundsY(protagonist, () => true);

  it.each([
    { name: 'The Three Crows bar', file: 'models/scenes/pub.glb' },
    { name: 'the music shop counter', file: 'models/scenes/music-shop.glb' },
  ])('$name sits at or below 65% of the protagonist height', ({ file }) => {
    expect(protagonistBounds).not.toBeNull();
    const protagonistHeight = protagonistBounds!.maxY - protagonistBounds!.minY;
    const scene = loadGlb(file);
    const counterTop = worldBoundsY(scene, (node) => node === 'counter-top');
    expect(counterTop, `${file} is missing a "counter-top" node`).not.toBeNull();
    expect(counterTop!.maxY).toBeGreaterThan(0.5);
    expect(counterTop!.maxY).toBeLessThanOrEqual(0.65 * protagonistHeight);
  });
});
