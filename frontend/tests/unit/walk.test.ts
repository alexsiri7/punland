import { describe, expect, it } from 'vitest';
import { insidePolygon, isSimplePolygon, nearestWalkable, walkPath } from '../../src/domain/geometry';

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

  it('walks along an edge, and straight to an end it cannot reach', () => {
    expect(walkPath({ x: 100, y: 500 }, { x: 600, y: 500 }, dented)).toEqual([{ x: 600, y: 500 }]);
    expect(walkPath({ x: 100, y: 550 }, { x: 650, y: 540 }, dented)).toEqual([{ x: 650, y: 540 }]);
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
