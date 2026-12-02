import { describe, expect, it } from 'vitest';
import {
  type FloorPoint,
  footprint,
  insideObstacle,
  insidePolygon,
  isSimplePolygon,
  nearestFree,
  nearestWalkable,
  pathLength,
  walkPath,
} from '../../src/domain/geometry';

const floor = [
  { x: 100, y: 500 },
  { x: 900, y: 500 },
  { x: 900, y: 600 },
  { x: 100, y: 600 },
];

describe('insidePolygon', () => {
  it('is true inside, false outside, and true on the edge', () => {
    expect(insidePolygon({ x: 500, y: 550 }, floor)).toBe(true);
    expect(insidePolygon({ x: 500, y: 300 }, floor)).toBe(false);
    expect(insidePolygon({ x: 950, y: 550 }, floor)).toBe(false);
    expect(insidePolygon({ x: 500, y: 500 }, floor)).toBe(true);
    expect(insidePolygon({ x: 100, y: 600 }, floor)).toBe(true);
  });
});

/** The floor with a dent in its back edge, as round a stand the player walks behind elsewhere. */
const dented = [
  { x: 100, y: 500 },
  { x: 600, y: 500 },
  { x: 600, y: 580 },
  { x: 700, y: 580 },
  { x: 700, y: 500 },
  { x: 900, y: 500 },
  { x: 900, y: 600 },
  { x: 100, y: 600 },
];

describe('isSimplePolygon', () => {
  it('takes a convex floor, a corner on a straight edge and a dent', () => {
    expect(isSimplePolygon(floor)).toBe(true);
    expect(isSimplePolygon([...floor.slice(0, 2), { x: 900, y: 550 }, ...floor.slice(2)])).toBe(true);
    expect(isSimplePolygon([...floor.slice(0, 2), { x: 500, y: 550 }, ...floor.slice(2)])).toBe(true);
    expect(isSimplePolygon(dented)).toBe(true);
  });

  it('refuses fewer than three corners, no area, crossing edges and a corner on another edge', () => {
    expect(isSimplePolygon(floor.slice(0, 2))).toBe(false);
    expect(isSimplePolygon([{ x: 0, y: 0 }, { x: 10, y: 0 }, { x: 20, y: 0 }])).toBe(false);
    expect(isSimplePolygon([floor[0]!, floor[2]!, floor[1]!, floor[3]!])).toBe(false);
    expect(isSimplePolygon([...floor, { x: 500, y: 600 }])).toBe(false);
  });
});

describe('walkPath', () => {
  it('goes straight when nothing is in the way', () => {
    expect(walkPath({ x: 100, y: 550 }, { x: 800, y: 550 }, floor)).toEqual([{ x: 800, y: 550 }]);
    expect(walkPath({ x: 100, y: 590 }, { x: 800, y: 590 }, dented)).toEqual([{ x: 800, y: 590 }]);
  });

  it('goes round a dent by its corners, the shortest way', () => {
    expect(walkPath({ x: 100, y: 550 }, { x: 800, y: 550 }, dented)).toEqual([
      { x: 600, y: 580 },
      { x: 700, y: 580 },
      { x: 800, y: 550 },
    ]);
    expect(walkPath({ x: 650, y: 590 }, { x: 800, y: 520 }, dented)).toEqual([
      { x: 700, y: 580 },
      { x: 800, y: 520 },
    ]);
  });

  it('walks along an edge, and to the nearest point of the floor for an end off it', () => {
    expect(walkPath({ x: 100, y: 500 }, { x: 600, y: 500 }, dented)).toEqual([{ x: 600, y: 500 }]);
    expect(walkPath({ x: 100, y: 550 }, { x: 650, y: 540 }, dented)).toEqual([
      { x: 600, y: 580 },
      { x: 650, y: 580 },
    ]);
  });
});

describe('nearestWalkable', () => {
  it('keeps a point on the floor', () => {
    expect(nearestWalkable({ x: 420, y: 560 }, floor)).toEqual({ x: 420, y: 560 });
  });

  it('moves a point off the floor to the closest point of its edge', () => {
    expect(nearestWalkable({ x: 420, y: 300 }, floor)).toEqual({ x: 420, y: 500 });
    expect(nearestWalkable({ x: 20, y: 560 }, floor)).toEqual({ x: 100, y: 560 });
    expect(nearestWalkable({ x: 0, y: 0 }, floor)).toEqual({ x: 100, y: 500 });
  });
});

/** Every point of the walk from `from` along `path`, a px apart, is on the floor and clear of `obstacles`. */
function expectClear(from: FloorPoint, path: readonly FloorPoint[], poly: readonly FloorPoint[], obstacles: readonly FloorPoint[][]) {
  let at = from;
  for (const corner of path) {
    const steps = Math.ceil(Math.hypot(corner.x - at.x, corner.y - at.y));
    for (let i = 0; i <= steps; i++) {
      const p = { x: at.x + ((corner.x - at.x) * i) / steps, y: at.y + ((corner.y - at.y) * i) / steps };
      expect(insidePolygon(p, poly)).toBe(true);
      for (const o of obstacles) expect(insideObstacle(p, o)).toBe(false);
    }
    at = corner;
  }
}

describe('footprint', () => {
  it('is wider than deep round where it stands, and bigger nearer the camera', () => {
    const back = footprint({ x: 500, y: 520 });
    const front = footprint({ x: 500, y: 600 });
    const size = (o: FloorPoint[]) => ({
      across: Math.max(...o.map((p) => p.x)) - Math.min(...o.map((p) => p.x)),
      deep: Math.max(...o.map((p) => p.y)) - Math.min(...o.map((p) => p.y)),
    });
    expect(insideObstacle({ x: 500, y: 520 }, back)).toBe(true);
    expect(size(back).across).toBeGreaterThan(3 * size(back).deep);
    expect(size(front).across).toBeGreaterThan(size(back).across);
    expect(size(front).deep).toBeGreaterThan(size(back).deep);
    // A character's walk-to point, a step in front of it, is outside it.
    expect(insideObstacle({ x: 500, y: 550 }, back)).toBe(false);
  });
});

describe('walkPath round what stands on the floor', () => {
  const cat = footprint({ x: 500, y: 550 });

  it('goes round a character in the way, by its corners', () => {
    const path = walkPath({ x: 100, y: 550 }, { x: 900, y: 550 }, floor, [cat]);
    expect(path.length).toBeGreaterThan(1);
    expect(path.at(-1)).toEqual({ x: 900, y: 550 });
    expectClear({ x: 100, y: 550 }, path, floor, [cat]);
    // Only just round it: barely longer than straight through.
    expect(pathLength({ x: 100, y: 550 }, path)).toBeLessThan(820);
  });

  it('goes straight past a character that is not in the way', () => {
    expect(walkPath({ x: 100, y: 590 }, { x: 900, y: 590 }, floor, [cat])).toEqual([{ x: 900, y: 590 }]);
  });

  it('goes round a counter (a dent in the floor) and a character in front of it together', () => {
    const shopkeeper = footprint({ x: 760, y: 560 });
    const path = walkPath({ x: 100, y: 550 }, { x: 850, y: 520 }, dented, [shopkeeper]);
    expect(path.at(-1)).toEqual({ x: 850, y: 520 });
    expectClear({ x: 100, y: 550 }, path, dented, [shopkeeper]);
    expect(path).toContainEqual({ x: 600, y: 580 });
  });

  it('takes a walk-to point inside an obstacle as reachable, and steps out of one it starts in', () => {
    expect(walkPath({ x: 100, y: 550 }, { x: 500, y: 555 }, floor, [cat]).at(-1)).toEqual({ x: 500, y: 555 });
    expect(walkPath({ x: 500, y: 552 }, { x: 900, y: 550 }, floor, [cat])).toEqual([{ x: 900, y: 550 }]);
  });

  it('with no way through, stops at the reachable point nearest the target, never through it', () => {
    const corridor = [
      { x: 100, y: 540 },
      { x: 900, y: 540 },
      { x: 900, y: 560 },
      { x: 100, y: 560 },
    ];
    const path = walkPath({ x: 100, y: 550 }, { x: 900, y: 550 }, corridor, [cat]);
    expectClear({ x: 100, y: 550 }, path, corridor, [cat]);
    expect(path.at(-1)!.x).toBeLessThan(500);
    expect(path.at(-1)!.x).toBeGreaterThan(400);
    // Already there: stays put.
    expect(walkPath(path.at(-1)!, { x: 900, y: 550 }, corridor, [cat])).toEqual([path.at(-1)]);
  });
});

describe('nearestFree', () => {
  const cat = footprint({ x: 500, y: 550 });

  it('keeps a free point, and moves one inside an obstacle to its nearest free edge', () => {
    expect(nearestFree({ x: 300, y: 560 }, floor, [cat])).toEqual({ x: 300, y: 560 });
    const out = nearestFree({ x: 500, y: 556 }, floor, [cat]);
    expect(insideObstacle(out, cat)).toBe(false);
    expect(insidePolygon(out, floor)).toBe(true);
    expect(Math.hypot(out.x - 500, out.y - 556)).toBeLessThan(15);
  });

  it('brings a point off the floor onto it first', () => {
    expect(nearestFree({ x: 300, y: 300 }, floor, [cat])).toEqual({ x: 300, y: 500 });
  });
});
