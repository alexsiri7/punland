import type { GameState } from '../../src/domain';
import { describe, expect, it } from 'vitest';
import { readContent } from '../../src/content';
import {
  type FloorPoint,
  footprint,
  fromSave,
  KEEP_APART_M,
  type GameEvent,
  insideObstacle,
  insidePolygon,
  newGame,
  NPC_PACE,
  pathLength,
  patroller,
  patrolStep,
  RUN_SCALE,
  smoothPath,
  toSave,
  visitor,
  visitStep,
  WALK_PACE,
  walkPath,
  walkSpace,
} from '../../src/domain';
import { easedTrip } from '../../src/presentation/three3d/room';
import { apply } from '../../src/rules';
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

  // Scenes spec, "Click to walk": the player walks at a real ground pace (#492), whichever way.
  it('walks at WALK_PACE metres a second on the floor, across, into the depth and on the slant', () => {
    // The fixture's floor is 10 m across and 1 m deep.
    for (const to of [{ x: 6, y: -0.1 }, { x: 1, y: -0.95 }, { x: 1.6, y: -0.95 }]) {
      const at = { x: 1, y: -0.1 };
      let { state } = apply(content, { ...newGame(content), at }, { type: 'walk', to });
      state = apply(content, state, { type: 'tick', dtMs: 250 }).state;
      expect(Math.hypot(state.at.x - at.x, state.at.y - at.y)).toBeCloseTo(WALK_PACE / 4, 3);
    }
  });

  it('runs RUN_SCALE times as fast on a double click', () => {
    const at = { x: 1, y: -0.5 };
    let { state } = apply(content, { ...newGame(content), at }, { type: 'walk', to: { x: 6, y: -0.5 }, run: true });
    state = apply(content, state, { type: 'tick', dtMs: 250 }).state;
    expect(Math.hypot(state.at.x - at.x, state.at.y - at.y)).toBeCloseTo((WALK_PACE * RUN_SCALE) / 4, 3);
  });

  // Progress spec, "Watches", scenario "Running in a room" (schema 1.105).
  it('tells a watch that the player ran in the room, once the run ends', () => {
    const watched = withRooms(['street', 'pub'], (copy) => {
      copy['content/watches.json'] = {
        watches: [{ id: 'runner', when: [{ ran: 'street' }], effects: [{ say: 'Where are you running to?' }, { set: 'ran-past', to: true }] }],
      };
    }).content!;
    const go = (to: { x: number; y: number }, run: boolean) => {
      let { state } = apply(watched, { ...newGame(watched), at: { x: 1, y: -0.5 } }, { type: 'walk', to, ...(run && { run }) });
      for (let i = 0; i < 400 && (state.walk || state.cue); i++) state = apply(watched, state, { type: 'tick', dtMs: 50 }).state;
      return state;
    };
    expect(go({ x: 6, y: -0.5 }, false).flags['ran-past']).toBeUndefined(); // walked
    expect(go({ x: 1.7, y: -0.5 }, true).flags['ran-past']).toBeUndefined(); // a step or two
    expect(go({ x: 2.5, y: -0.5 }, true).flags['ran-past']).toBe(true); // a short run
    const ran = go({ x: 6, y: -0.5 }, true);
    expect(ran.flags['ran-past']).toBe(true);
    expect(apply(watched, ran, { type: 'tick', dtMs: 50 }).state.ran).toBeUndefined(); // only as the run ends

    // With the keys: Shift held to run, and let go mid-room.
    const keys = (ms: number) => {
      let { state } = apply(watched, { ...newGame(watched), at: { x: 2.5, y: -0.5 } }, { type: 'walkToward', toward: { x: 1, y: 0 }, run: true });
      const { x } = state.at;
      for (let t = 0; t < ms && state.walk; t += 50) state = apply(watched, state, { type: 'tick', dtMs: 50 }).state;
      expect(state.walk).not.toBeNull();
      const far = state.at.x - x;
      state = apply(watched, state, { type: 'walkToward', toward: { x: 0, y: 0 } }).state;
      for (let i = 0; i < 400 && (state.walk || state.cue); i++) state = apply(watched, state, { type: 'tick', dtMs: 50 }).state;
      return { far, ran: state.flags['ran-past'] };
    };
    const short = keys(150);
    expect(short.far).toBeLessThan(1);
    expect(short.ran).toBeUndefined();
    const long = keys(1300);
    expect(long.far).toBeGreaterThan(1);
    expect(long.ran).toBe(true);
  });

  it('counts a run to a hotspot, and plays the watch instead of what the hotspot does, once', () => {
    const { content: watched } = withRooms(['street', 'pub'], (copy) => {
      copy['content/watches.json'] = { watches: [{ id: 'runner', when: [{ ran: 'street' }], effects: [{ set: 'ran-past', to: true }] }] };
    });
    const go = (from: GameState, run: boolean) => {
      const said: string[] = [];
      let state = from;
      for (let i = 0; i < 400 && (i === 0 || state.walk || state.cue); i++) {
        const next = apply(watched!, state, i === 0 ? { type: 'activate', hotspot: 'sign', ...(run && { run }) } : { type: 'tick', dtMs: 50 });
        state = next.state;
        said.push(...next.events.flatMap((event) => (event.type === 'said' ? [event.line] : [])));
      }
      expect(state.at.x).toBeGreaterThan(4);
      return { state, said };
    };
    const start = { ...newGame(watched!), at: { x: 1, y: -0.5 } };
    const walked = go(start, false);
    expect(walked.said).toEqual(['A sign.']);
    expect(walked.state.flags['ran-past']).toBeUndefined();
    const ran = go(start, true);
    expect(ran.said).toEqual([]);
    expect(ran.state.flags['ran-past']).toBe(true);
    // The watch has played: running to the sign reads it.
    expect(go({ ...ran.state, at: { x: 1, y: -0.5 } }, true).said).toEqual(['A sign.']);
  });

  it('counts a run that turns back, or slows to a walk', () => {
    const { content: watched } = withRooms(['street', 'pub'], (copy) => {
      copy['content/watches.json'] = { watches: [{ id: 'runner', when: [{ ran: 'street' }], effects: [{ set: 'ran-past', to: true }] }] };
    });
    for (const run of [true, false]) {
      let state = apply(watched!, { ...newGame(watched!), at: { x: 1, y: -0.5 } }, { type: 'walk', to: { x: 6, y: -0.5 }, run: true }).state;
      while (state.at.x < 2.5) state = apply(watched!, state, { type: 'tick', dtMs: 50 }).state;
      state = apply(watched!, state, { type: 'walk', to: { x: 1, y: -0.5 }, ...(run && { run }) }).state;
      for (let i = 0; i < 400 && state.walk; i++) state = apply(watched!, state, { type: 'tick', dtMs: 50 }).state;
      expect(state.at.x).toBeCloseTo(1);
      expect(state.flags['ran-past']).toBe(true);
    }
  });

  it('counts a run in several clicks as one, and only takes `ran` in a watch', () => {
    const { content: watched } = withRooms(['street', 'pub'], (copy) => {
      copy['content/watches.json'] = { watches: [{ id: 'runner', when: [{ ran: 'street' }], effects: [{ set: 'ran-past', to: true }] }] };
    });
    let state = apply(watched!, { ...newGame(watched!), at: { x: 1, y: -0.5 } }, { type: 'walk', to: { x: 3, y: -0.5 }, run: true }).state;
    state = apply(watched!, state, { type: 'tick', dtMs: 300 }).state;
    state = apply(watched!, state, { type: 'walk', to: { x: 4.5, y: -0.5 }, run: true }).state;
    for (let i = 0; i < 400 && state.walk; i++) state = apply(watched!, state, { type: 'tick', dtMs: 50 }).state;
    expect(state.flags['ran-past']).toBe(true);

    const { issues } = withRooms(['street', 'pub'], (copy) => {
      copy[STREET].hotspots[0].presentWhen = [{ ran: 'street' }];
    });
    expect(issues.map((i) => i.field)).toEqual(['hotspots[0].presentWhen[0]']);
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

describe('characters walking a room in metres', () => {
  const space = walkSpace('metres');
  const gait = { space, pace: NPC_PACE };
  const floor = [{ x: -4, y: 0 }, { x: 4, y: 0 }, { x: 4, y: -5 }, { x: -4, y: -5 }].map((p) => space.to(p));

  // Scenes spec, "Characters walk their rounds": at NPC_PACE on the floor, whichever way (#492).
  it('walk their rounds at NPC_PACE metres a second, into the depth as across', () => {
    for (const to of [{ x: 3, y: -1 }, { x: 0, y: -4.5 }]) {
      const from = { x: 0, y: -1 };
      const start = patroller(space.to(from), { path: [space.to(to)], pauseMs: 0 }, floor, [], gait);
      const step = patrolStep(start, 1000);
      const at = space.from(step.patroller.at);
      expect(Math.hypot(at.x - from.x, at.y - from.y)).toBeCloseTo(NPC_PACE, 3);
    }
  });

  it('come and go at NPC_PACE metres a second', () => {
    const spot = { x: 0, y: -4 };
    let v = visitor(space.to(spot), space.to({ x: 0, y: -0.5 }), { from: { x: 0, y: -0.5 }, stayMs: 10, awayMs: 10 }, 0, floor, [], gait);
    v = visitStep(v, 20);
    expect(v.phase).toBe('going');
    const before = space.from(v.at);
    v = visitStep(v, 1000);
    const after = space.from(v.at);
    expect(Math.hypot(after.x - before.x, after.y - before.y)).toBeCloseTo(NPC_PACE, 3);
  });
});

// Scenes spec, "Click to walk" and "Moves" (#494): ways with their bends rounded, walks easing in
// and out, and a character's cutscene move on a way round what stands on the floor.
describe('rounded ways', () => {
  const space = walkSpace('metres');
  // An L of floor: a dent at the back right, so a way from the front right to the back left bends.
  const floor = [
    { x: -3, y: 0 },
    { x: 3, y: 0 },
    { x: 3, y: -1 },
    { x: 0, y: -1 },
    { x: 0, y: -3 },
    { x: -3, y: -3 },
  ].map((p) => space.to(p));
  const post = footprint(space.to({ x: -1.5, y: -0.5 }));

  for (const [name, from, to] of [
    ['round a dent in the floor', { x: 2.5, y: -0.5 }, { x: -1, y: -2.5 }],
    ['round a footprint', { x: -2.8, y: -0.5 }, { x: -0.2, y: -0.5 }],
  ] as const) {
    it(`stays on the floor and off every footprint, ${name}, no longer than 5% more than its corners`, () => {
      const [a, b] = [space.to(from), space.to(to)];
      const corners = walkPath(a, b, floor, [post]);
      expect(corners.length).toBeGreaterThan(1);
      const round = smoothPath(a, corners, floor, [post], 0.35, space);
      expect(round.length).toBeGreaterThan(corners.length);
      expect(round.at(-1)).toEqual(corners.at(-1));
      for (const p of round) {
        expect(insidePolygon(p, floor) || floor.some((c) => Math.hypot(c.x - p.x, c.y - p.y) < 1e-6)).toBe(true);
        expect(insideObstacle(p, post)).toBe(false);
      }
      const metres = (start: FloorPoint, way: FloorPoint[]) => pathLength(space.from(start), way.map((p) => space.from(p)));
      expect(Math.abs(metres(a, round) / metres(a, corners) - 1)).toBeLessThan(0.05);
    });
  }

  it('keeps a sharp corner where a curve would leave the floor', () => {
    const tight = [{ x: 0, y: 0 }, { x: 1, y: 0 }, { x: 1, y: -1 }, { x: 0.9, y: -1 }, { x: 0.9, y: -0.1 }, { x: 0, y: -0.1 }];
    const way = smoothPath({ x: 0.05, y: -0.05 }, [{ x: 0.95, y: -0.05 }, { x: 0.95, y: -0.9 }], tight, [], 0.35);
    for (const p of way) expect(insidePolygon(p, tight) || Math.abs(p.x - 0.95) < 1e-9).toBe(true);
  });
});

describe('walks easing in and out, in a room in metres', () => {
  const content = withRooms(['street', 'pub']).content!;

  it('sets off from a standstill, at its pace within a quarter second, and slows to a stop', () => {
    let { state } = apply(content, { ...newGame(content), at: { x: 1, y: -0.5 } }, { type: 'walk', to: { x: 6, y: -0.5 } });
    const speeds: number[] = [];
    for (let i = 0; i < 400 && state.walk; i++) {
      const before = state.at;
      state = apply(content, state, { type: 'tick', dtMs: 16 }).state;
      speeds.push(Math.hypot(state.at.x - before.x, state.at.y - before.y) / 0.016);
    }
    expect(speeds[0]).toBeLessThan(0.3);
    expect(speeds[Math.ceil(250 / 16)]).toBeCloseTo(WALK_PACE, 3);
    expect(Math.max(...speeds)).toBeLessThanOrEqual(WALK_PACE + 1e-9);
    // The last few frames slow down to it.
    expect(speeds.at(-2)!).toBeLessThan(WALK_PACE / 2);
    expect(state.at.x).toBeCloseTo(6);
  });

  it("goes on at the pace it had when clicked somewhere else on the way", () => {
    let { state } = apply(content, { ...newGame(content), at: { x: 1, y: -0.5 } }, { type: 'walk', to: { x: 8, y: -0.5 } });
    for (let i = 0; i < 40; i++) state = apply(content, state, { type: 'tick', dtMs: 16 }).state;
    state = apply(content, state, { type: 'walk', to: { x: 9, y: -0.5 } }).state;
    const before = state.at;
    state = apply(content, state, { type: 'tick', dtMs: 16 }).state;
    expect(Math.hypot(state.at.x - before.x, state.at.y - before.y) / 0.016).toBeCloseTo(WALK_PACE, 3);
  });
});

describe("a character's move in a room in metres", () => {
  // The bartender (7, -0.8) sent to the far left, past the busker (4, -0.8).
  const content = withRooms(['street', 'pub'], (copy) => {
    const bar = copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'bar');
    bar.interactions = [{ verb: 'look', effects: [{ move: 'bartender', to: { x: 1, z: -0.8 } }] }];
  }).content!;

  it('walks round what stands in the way, its ends as written, taking as long as the way at NPC_PACE', () => {
    let state = { ...newGame(content), room: 'pub', at: { x: 8, y: -0.5 } };
    let moved: Extract<GameEvent, { type: 'entityMoved' }> | undefined;
    let result = apply(content, state, { type: 'activate', hotspot: 'bar' });
    for (let i = 0; i < 200 && !moved; i++) {
      moved = result.events.find((e): e is Extract<GameEvent, { type: 'entityMoved' }> => e.type === 'entityMoved');
      state = result.state;
      result = apply(content, state, { type: 'tick', dtMs: 50 });
    }
    expect(moved).toBeDefined();
    expect(moved!.from).toEqual({ x: 7, y: -0.8 });
    expect(moved!.to).toEqual({ x: 1, y: -0.8 });
    expect(moved!.via?.length).toBeGreaterThan(0);
    const space = walkSpace('metres');
    const busker = footprint(space.to({ x: 4, y: -0.8 }));
    for (const p of moved!.via!) expect(insideObstacle(space.to(p), busker)).toBe(false);
    const way = [moved!.from, ...moved!.via!, moved!.to];
    const length = way.slice(1).reduce((sum, p, i) => sum + Math.hypot(p.x - way[i]!.x, p.y - way[i]!.y), 0);
    expect(length).toBeGreaterThan(6);
    // Eased in and out, a little longer than at a steady pace.
    expect(moved!.ms).toBeGreaterThan((length / NPC_PACE) * 1000);
    expect(moved!.ms).toBeLessThan((length / NPC_PACE) * 1000 + 600);
  });

  it("is drawn speeding up from a standstill and slowing to one, all the way there in its time", () => {
    expect(easedTrip(0, 3)).toBe(0);
    expect(easedTrip(1, 3)).toBeCloseTo(1, 9);
    let last = 0;
    for (let t = 0.01; t <= 1; t += 0.01) {
      const s = easedTrip(t, 3);
      expect(s).toBeGreaterThanOrEqual(last);
      last = s;
    }
    // Slow at first: less than its share of the way in its first 5% of the time.
    expect(easedTrip(0.05, 3)).toBeLessThan(0.05);
  });
});

// Scenes spec "Characters walk their rounds", #495: walkers give way to each other, waiting for
// someone in their way and then finding a way round them.
describe('walkers giving way, in a room in metres', () => {
  const space = walkSpace('metres');
  const gait = { space, pace: NPC_PACE, ease: true };
  const floor = [{ x: -4, y: 0 }, { x: 4, y: 0 }, { x: 4, y: -5 }, { x: -4, y: -5 }].map((p) => space.to(p));
  const metres = (a: FloorPoint, b: FloorPoint) => {
    const [p, q] = [space.from(a), space.from(b)];
    return Math.hypot(p.x - q.x, p.y - q.y);
  };

  it('never come closer than two footprints apart on crossing ways, and both get where they go', () => {
    let a = patroller(space.to({ x: -3, y: -2.5 }), { path: [space.to({ x: 3, y: -2.5 })], pauseMs: 60_000 }, floor, [], gait);
    let b = patroller(space.to({ x: 0, y: -0.6 }), { path: [space.to({ x: 0, y: -4.4 })], pauseMs: 60_000 }, floor, [], gait);
    a = { ...a, pauseLeft: 0 };
    b = { ...b, pauseLeft: 0 };
    let nearest = Infinity;
    for (let t = 0; t < 20_000; t += 33) {
      const nextA = patrolStep(a, 33, [b.at]).patroller;
      const nextB = patrolStep(b, 33, [a.at]).patroller;
      a = nextA;
      b = nextB;
      nearest = Math.min(nearest, metres(a.at, b.at));
    }
    expect(nearest).toBeGreaterThanOrEqual(KEEP_APART_M);
    expect(metres(a.at, space.to({ x: 3, y: -2.5 }))).toBeLessThan(0.05);
    expect(metres(b.at, space.to({ x: 0, y: -4.4 }))).toBeLessThan(0.05);
  });

  it('steers smoothly round the player standing in its way in open space without stopping', () => {
    const player = space.to({ x: 0, y: -2.5 });
    let p = patroller(space.to({ x: -3, y: -2.5 }), { path: [space.to({ x: 3, y: -2.5 })], pauseMs: 60_000 }, floor, [], gait);
    p = { ...p, pauseLeft: 0 };
    let waited = false;
    let nearest = Infinity;
    for (let t = 0; t < 15_000; t += 33) {
      const step = patrolStep(p, 33, [player]);
      if (step.waiting) waited = true;
      p = step.patroller;
      nearest = Math.min(nearest, metres(p.at, player));
    }
    expect(waited).toBe(false);
    expect(nearest).toBeGreaterThanOrEqual(KEEP_APART_M);
    expect(metres(p.at, space.to({ x: 3, y: -2.5 }))).toBeLessThan(0.05);
  });

  it('walks on with no one in its way', () => {
    let p = patroller(space.to({ x: -3, y: -2.5 }), { path: [space.to({ x: 3, y: -2.5 })], pauseMs: 60_000 }, floor, [], gait);
    p = { ...p, pauseLeft: 0 };
    const step = patrolStep(p, 500, [space.to({ x: 0, y: -4.5 })]);
    expect(step.waiting).toBeFalsy();
    expect(step.walking).toBe(true);
  });

  it('a visitor waits for someone in its way in, then walks round them', () => {
    const spot = { x: 3, y: -2.5 };
    let v = visitor(space.to(spot), space.to({ x: -3, y: -2.5 }), { from: { x: -3, y: -2.5 }, stayMs: 10, awayMs: 10 }, 0.999, floor, [], gait);
    const someone = space.to({ x: 0, y: -2.5 });
    let nearest = Infinity;
    for (let t = 0; t < 15_000 && v.phase !== 'here'; t += 33) {
      v = visitStep(v, 33, [someone]);
      if (v.phase === 'coming') nearest = Math.min(nearest, metres(v.at, someone));
    }
    expect(v.phase).toBe('here');
    expect(nearest).toBeGreaterThanOrEqual(KEEP_APART_M);
  });

  // #495: the player stops clear of a seated character, not in its lap.
  it("puts a seated character's footprint over its knees and the seat's front", () => {
    const at = space.to({ x: 0, y: -2 });
    const knees = space.to({ x: 0, y: -1.5 });
    expect(insideObstacle(knees, footprint(at))).toBe(false);
    expect(insideObstacle(knees, footprint(at, 1.6))).toBe(true);
  });
});
