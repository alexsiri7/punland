import { describe, expect, it } from 'vitest';
import { readContent } from '../../src/content';
import { fromSave, newGame, toSave, walkSpace } from '../../src/domain';
import { apply, WALK_SPEED } from '../../src/rules';
import { files } from './fixtures/content';

// Floor points in metres (issue #233; architecture spec, "Floor points in metres"): a room's file
// writes its points `{x, z}` in metres or `{x, y}` in scene pixels, every point of a room as its
// floor is, and an exit's `at` as the floor of the room it leads to. The rules walk a room in
// metres at metres per second, and saves write each point as its room's content does.

type Json = Record<string, any>;

/** A fixture room's points in metres: 100 scene px to the metre, its floor's front at z = 0. */
function inMetres(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(inMetres);
  if (typeof value !== 'object' || value === null) return value;
  const v = value as Json;
  if (Object.keys(v).length === 2 && typeof v.x === 'number' && typeof v.y === 'number') {
    return { x: v.x / 100, z: (v.y - 600) / 100 };
  }
  return Object.fromEntries(Object.entries(v).map(([k, child]) => [k, inMetres(child)]));
}

/** The fixture files with the rooms `metres` names in metres, then `edit` applied. */
function withRooms(metres: string[], edit: (copy: Json) => void = () => {}) {
  const copy = structuredClone(files) as Json;
  for (const room of metres) copy[`content/rooms/${room}.json`] = inMetres(copy[`content/rooms/${room}.json`]);
  edit(copy);
  return readContent(copy);
}

const STREET = 'content/rooms/street.json';
const PUB = 'content/rooms/pub.json';

describe('a room in metres', () => {
  it('loads, its points across and towards the camera', () => {
    const { content, issues } = withRooms(['street', 'pub']);
    expect(issues).toEqual([]);
    expect(content?.rooms.street?.units).toBe('metres');
    expect(content?.rooms.feed?.units).toBe('scene');
    expect(content?.rooms.street?.start).toEqual({ x: 1, y: -0.5 });
    expect(content?.rooms.street?.walkable[0]).toEqual({ x: 0, y: -1 });
  });

  it('reports a point written the other way from its floor, with its file and field', () => {
    const { issues } = withRooms(['street'], (copy) => {
      copy[STREET].hotspots[0].walkTo = { x: 500, y: 550 };
    });
    expect(issues).toContainEqual({
      file: STREET,
      field: 'hotspots[0].walkTo',
      message: "is in scene pixels ({x, y}), and this room's floor is in metres ({x, z})",
    });
  });

  it('reports a point with both y and z', () => {
    const { issues } = withRooms(['street'], (copy) => {
      copy[STREET].start = { x: 1, y: 2, z: -0.5 };
    });
    expect(issues).toContainEqual({ file: STREET, field: 'start', message: 'must be {x, z} in metres or {x, y} in scene pixels, not both' });
  });

  it("reports an exit's `at` written the other way from the floor it leads to", () => {
    // The pub's way out lands in the street at a point in scene pixels, and the street is in metres.
    const { issues } = withRooms(['street']);
    expect(issues).toContainEqual({
      file: PUB,
      field: 'hotspots[0].interactions[0].effects[0].at',
      message: 'is in scene pixels ({x, y}), and the floor of "street" is in metres ({x, z})',
    });
  });

  it('takes a camera that follows the player, only in metres, within sound bounds', () => {
    const follow = withRooms(['street', 'pub'], (copy) => {
      copy[STREET].camera = { follow: true, bounds: { minX: 0, maxX: 8 } };
    });
    expect(follow.issues.filter((i) => i.file === STREET)).toEqual([]);
    expect(follow.content?.rooms.street?.camera).toEqual({ follow: true, bounds: { minX: 0, maxX: 8 } });

    const { issues } = withRooms(['street'], (copy) => {
      copy[STREET].camera = { follow: true, bounds: { minX: 8, maxX: 0, minZ: -1 } };
      copy['content/rooms/feed.json'].camera = { follow: true };
    });
    expect(issues).toContainEqual({ file: STREET, field: 'camera.bounds.maxX', message: 'must not be less than minX' });
    expect(issues).toContainEqual({ file: STREET, field: 'camera.bounds', message: 'must give both minZ and maxZ, or neither' });
    expect(issues).toContainEqual({
      file: 'content/rooms/feed.json',
      field: 'camera',
      message: 'can follow the player only in a room whose floor is in metres ({x, z})',
    });
  });
});

describe('the walk space of a room in metres', () => {
  it("is the scene as the rooms' camera sees the floor: its front centre at the middle of row 612, there and back", () => {
    const space = walkSpace('metres');
    const origin = space.to({ x: 0, y: 0 });
    expect(origin.x).toBeCloseTo(640);
    expect(origin.y).toBeCloseTo(612);
    for (const p of [{ x: 2.5, y: -1.2 }, { x: -6, y: -0.3 }, { x: 1, y: -30 }]) {
      const back = space.from(space.to(p));
      expect(back.x).toBeCloseTo(p.x);
      expect(back.y).toBeCloseTo(p.y);
    }
    expect(walkSpace('scene').to({ x: 3, y: 4 })).toEqual({ x: 3, y: 4 });
  });
});

describe('the rules in a room in metres', () => {
  const content = withRooms(['street', 'pub']).content!;

  it('walks at the pace it would in scene pixels, as the camera sees the floor', () => {
    const space = walkSpace('metres');
    let { state } = apply(content, newGame(content), { type: 'walk', to: { x: 0.1, y: -0.5 } });
    const from = space.to(state.at);
    state = apply(content, state, { type: 'tick', dtMs: 250 }).state;
    const to = space.to(state.at);
    expect(Math.hypot(to.x - from.x, to.y - from.y)).toBeCloseTo(WALK_SPEED / 4);
    expect(state.at.y).toBeCloseTo(-0.5);
  });

  it('walks round what stands on the floor, its footprint as it is drawn', () => {
    // The flyer stands at (2, -0.8): a straight walk past it at z -0.8 bends round it.
    let { state } = apply(content, { ...newGame(content), at: { x: 1, y: -0.8 } }, { type: 'walk', to: { x: 3, y: -0.8 } });
    let nearest = Infinity;
    for (let i = 0; i < 40 && state.walk; i++) {
      state = apply(content, state, { type: 'tick', dtMs: 50 }).state;
      nearest = Math.min(nearest, Math.hypot(state.at.x - 2, state.at.y + 0.8));
    }
    expect(nearest).toBeGreaterThan(0.25);
    expect(state.at.x).toBeCloseTo(3);
  });
});

describe('a save in a room in metres', () => {
  const content = withRooms(['street', 'pub']).content!;

  it('writes the points as the room does, and resumes them', () => {
    const state = { ...newGame(content), at: { x: 2.5, y: -0.3 }, placed: { 'street/flyer': { x: 4, y: -0.9 } } };
    const save = toSave(state, content);
    expect(save.at).toEqual({ x: 2.5, z: -0.3 });
    expect(save.placed).toEqual({ 'street/flyer': { x: 4, z: -0.9 } });
    const resumed = fromSave(JSON.parse(JSON.stringify(save)), content);
    expect(resumed.at).toEqual({ x: 2.5, y: -0.3 });
    expect(resumed.placed).toEqual({ 'street/flyer': { x: 4, y: -0.9 } });
  });

  it('resumes a point saved in scene pixels before its room moved to metres at the start, or where content puts it', () => {
    const resumed = fromSave(
      {
        version: 1,
        room: 'street',
        at: { x: 400, y: 560 },
        placed: { 'street/flyer': { x: 700, y: 520 } },
        back: { room: 'pub', at: { x: 300, y: 560 } },
        journey: { left: { street: { room: 'street', at: { x: 400, y: 560 } } }, gathered: [] },
      },
      content,
    );
    expect(resumed.at).toEqual(content.rooms.street!.start);
    expect(resumed.placed).toEqual({});
    expect(resumed.back).toEqual({ room: 'pub' });
    expect(resumed.journey.left).toEqual({ street: { room: 'street' } });
  });
});
