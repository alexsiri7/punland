// @vitest-environment node
import { describe, expect, it } from 'vitest';
import {
  type CharacterId,
  CAPTION_MS,
  PRINT_MS,
  type Content,
  FADE_MS,
  SMOKE_MS,
  type FloorPoint,
  footprint,
  type GameState,
  insideObstacle,
  newGame,
  pathLength,
  speechMs,
  walkPath,
  BEAT_MS,
} from '../../src/domain';
import { gameFacts } from '../../src/domain/dialogue';
import { apply, CHAT_DISTANCE, type Command, type GameEvent, GLIDE_SPEED, hiddenOnBegin, RUN_SPEED, WALK_SPEED } from '../../src/rules';
import { content, edited, editedRoom } from './fixtures/content';

const activate = (hotspot: string): Command => ({ type: 'activate', hotspot });
const select = (item: string | null): Command => ({ type: 'select', item });
const enterWorld = (world: string): Command => ({ type: 'enterWorld', world });
const tick = (dtMs = 50): Command => ({ type: 'tick', dtMs });

type Step = { state: GameState; events: GameEvent[] };

/** Ticks until the player stands still. */
function walkOn({ state, events }: Step, given = content): Step {
  while (state.walk !== null) {
    const step = apply(given, state, tick());
    state = step.state;
    events = [...events, ...step.events];
  }
  return { state, events };
}

/** Applies each command, walking on after each. */
function play(state: GameState, commands: readonly Command[], given = content): Step {
  let played: Step = { state, events: [] };
  for (const command of commands) {
    const step = apply(given, played.state, command);
    played = walkOn({ state: step.state, events: [...played.events, ...step.events] }, given);
  }
  return played;
}

function deepFreeze<T>(value: T): T {
  if (typeof value === 'object' && value !== null) {
    for (const child of Object.values(value)) deepFreeze(child);
    Object.freeze(value);
  }
  return value;
}

const start = () => newGame(content);

describe('newGame', () => {
  it('starts at the start room, carrying the start items, in the first act with the start stats', () => {
    expect(start()).toEqual({
      room: 'street',
      at: { x: 100, y: 550 },
      inventory: { carried: ['guitar'], pickedUp: [] },
      journey: { left: {}, gathered: [] },
      flags: {},
      stats: { fame: 0, skill: 1 },
      act: 'one',
      goals: [],
      addedGoals: [],
      visited: ['street'],
      fired: [],
      band: [],
      placed: {},
      // The start items, held from the start (worlds spec, "A song from the dream").
      met: { guitar: { how: 'held', room: 'street' } },
      song: null,
      songsWritten: 0,
      hidden: false,
      back: null,
      selected: null,
      walk: null,
      saying: null,
      cue: null,
      steps: 0,
      townMinute: 540,
    });
  });
});

describe('walk and tick', () => {
  it('clamps a walk to the floor', () => {
    const { state } = apply(content, start(), { type: 'walk', to: { x: 400, y: 100 } });
    expect(state.walk).toEqual({ target: { x: 400, y: 500 }, then: null });
  });

  it('walks at 320 px/s and stops on the target', () => {
    let { state } = apply(content, start(), { type: 'walk', to: { x: 420, y: 550 } });
    let step = apply(content, state, tick(500));
    expect(step.state.at).toEqual({ x: 260, y: 550 });
    expect(step.events).toEqual([{ type: 'moved', at: { x: 260, y: 550 } }]);
    step = apply(content, step.state, tick(500));
    state = step.state;
    expect(state.at).toEqual({ x: 420, y: 550 });
    expect(state.walk).toBeNull();
    expect(step.events).toEqual([{ type: 'moved', at: { x: 420, y: 550 } }, { type: 'arrived' }]);
  });

  it('deselects the item and hushes the player on a floor click', () => {
    const talking = play(start(), [activate('sign'), select('guitar')]).state;
    expect(talking.saying).not.toBeNull();
    const { state, events } = apply(content, talking, { type: 'walk', to: { x: 300, y: 550 } });
    expect(state.selected).toBeNull();
    expect(state.saying).toBeNull();
    expect(events).toEqual([{ type: 'selected', item: null }, { type: 'hushed' }]);
  });

  it('walks round a dent in the floor, by its corners, at the same speed', () => {
    const given = editedRoom('street', (room) => {
      room.walkable = [
        { x: 100, y: 500 }, { x: 600, y: 500 }, { x: 600, y: 580 }, { x: 700, y: 580 },
        { x: 700, y: 500 }, { x: 900, y: 500 }, { x: 900, y: 600 }, { x: 100, y: 600 },
      ];
    });
    const { state } = apply(given, newGame(given), { type: 'walk', to: { x: 800, y: 550 } });
    const seen: { x: number; y: number }[] = [];
    let step: Step = { state, events: [] };
    while (step.state.walk) {
      step = apply(given, step.state, tick(100));
      seen.push(step.state.at);
    }
    expect(step.state.at).toEqual({ x: 800, y: 550 });
    // Never through the dent: every point it passes is on the floor, below y 580 between x 600 and 700.
    for (const at of seen) if (at.x > 600 && at.x < 700) expect(at.y).toBeGreaterThanOrEqual(580 - 1e-9);
    const way = Math.hypot(500, 30) + 100 + Math.hypot(100, 30);
    expect(seen.length).toBe(Math.ceil(way / (WALK_SPEED / 10)));
  });

  it('zooms in on a hotspot and back out, as events for the renderer', () => {
    const given = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions.unshift({ verb: 'look', effects: [{ zoom: 'sign' }, { say: 'Close up.' }, { zoomOut: true }] });
    });
    const step = walkOn(apply(given, newGame(given), activate('sign')), given);
    expect(step.events).toContainEqual({ type: 'zoomed', hotspot: 'sign' });
    // The camera's move is a beat: the line waits for it, and the zoom out comes after.
    expect(step.state.cue).toMatchObject({ ms: BEAT_MS, line: true });
    expect(apply(given, step.state, tick(BEAT_MS)).events).toContainEqual({ type: 'zoomed', hotspot: null });
  });

  it('pulls the camera back to a scene camera and zooms back out, as events for the renderer', () => {
    // Requirement: Pulling the camera back (scenes spec).
    const given = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions.unshift({
        verb: 'look',
        effects: [{ pullBack: 'wide' }, { say: 'Far out.' }, { pullBack: 'wide', ms: 3000 }, { zoomOut: true }],
      });
    });
    const step = walkOn(apply(given, newGame(given), activate('sign')), given);
    expect(step.events).toEqual(
      expect.arrayContaining([
        { type: 'pulledBack', shot: 'wide', ms: 8000 },
        { type: 'pulledBack', shot: 'wide', ms: 3000 },
        { type: 'zoomed', hotspot: null },
      ]),
    );
  });

  it("holds an object and puts it away, as events for the renderer: the player's, or a placed character's", () => {
    // Requirement: Holding things (scenes spec).
    const given = editedRoom('pub', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'bar').interactions.unshift({
        verb: 'look',
        effects: [{ hold: 'flyer', by: 'busker' }, { hold: 'flyer' }, { putAway: true, by: 'busker' }, { putAway: true }, { say: 'Done.' }],
      });
    });
    const step = walkOn(apply(given, { ...newGame(given), room: 'pub' }, activate('bar')), given);
    expect(step.events.filter((e) => e.type === 'held')).toEqual([
      { type: 'held', who: 'busker', model: 'object/flyer', object: 'flyer' },
      { type: 'held', who: 'player', model: 'object/flyer', object: 'flyer' },
      { type: 'held', who: 'busker', model: null },
      { type: 'held', who: 'player', model: null },
    ]);
  });

  it("turns a placed character to a point, the player or the camera, as events for the renderer (#452)", () => {
    // Requirement: Characters face a point (scenes spec).
    const given = editedRoom('pub', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'bar').interactions.unshift({
        verb: 'look',
        effects: [
          { face: { x: 300, y: 500 }, by: 'busker' },
          { face: 'player', by: 'busker' },
          { face: 'camera', by: 'busker' },
          { say: 'Done.' },
        ],
      });
    });
    const step = walkOn(apply(given, { ...newGame(given), room: 'pub' }, activate('bar')), given);
    expect(step.events.filter((e) => e.type === 'faced')).toEqual([
      { type: 'faced', who: 'busker', toward: { x: 300, y: 500 } },
      { type: 'faced', who: 'busker', toward: 'player' },
      { type: 'faced', who: 'busker', toward: 'camera' },
    ]);
  });

  it('holds nothing for a character the room does not place', () => {
    const given = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions.unshift({ verb: 'look', effects: [{ hold: 'flyer', by: 'busker' }, { say: 'Hm.' }] });
    });
    const step = walkOn(apply(given, newGame(given), activate('sign')), given);
    expect(step.events.some((e) => e.type === 'held')).toBe(false);
  });

  it('runs at RUN_SPEED on a double click, to a spot or a hotspot', () => {
    const { state } = apply(content, start(), { type: 'walk', to: { x: 740, y: 550 }, run: true });
    expect(state.walk).toEqual({ target: { x: 740, y: 550 }, then: null, run: true, from: start().at });
    expect(apply(content, state, tick(500)).state.at).toEqual({ x: 100 + RUN_SPEED / 2, y: 550 });
    expect(apply(content, start(), { type: 'activate', hotspot: 'sign', run: true }).state.walk?.run).toBe(true);
  });

  it('fast-exits immediately on double-click (run: true) for an unlocked goTo/goBack exit without walking', () => {
    // Even if a first click started walking, the double-click transitions immediately.
    const walking = apply(content, start(), { type: 'activate', hotspot: 'door' }).state;
    expect(walking.walk).not.toBeNull();
    const { state, events } = apply(content, walking, { type: 'activate', hotspot: 'door', run: true });
    expect(state.room).toBe('pub');
    expect(state.walk).toBeNull();
    expect(events).toContainEqual({ type: 'roomChanged', room: 'pub', at: content.rooms.pub!.start });
  });

  it('still run-walks instead of fast-exiting when an exit is blocked, an item is selected, or the hotspot is not a go exit', () => {
    // Locked exit (goTo condition unmet -> falls back to say): run-walks normally.
    const lockedDoor = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'door').interactions = [
        { verb: 'go', when: [{ flag: 'unlocked' }], effects: [{ goTo: 'pub' }] },
        { verb: 'go', effects: [{ say: 'Locked.' }] },
      ];
    });
    const locked = apply(lockedDoor, newGame(lockedDoor), { type: 'activate', hotspot: 'door', run: true });
    expect(locked.state.room).toBe('street');
    expect(locked.state.walk?.run).toBe(true);

    // Selected inventory item on an unlocked exit: run-walks to use the item instead of fast-exiting.
    const holding = apply(content, start(), { type: 'select', item: 'guitar' }).state;
    const withItem = apply(content, holding, { type: 'activate', hotspot: 'door', run: true });
    expect(withItem.state.room).toBe('street');
    expect(withItem.state.walk?.run).toBe(true);
    expect(withItem.state.walk?.then).toEqual({ hotspot: 'door', item: 'guitar' });

    // Non-go interaction that happens to include goTo (e.g. talking to a character): still run-walks.
    const talkExit = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions = [
        { verb: 'talk', effects: [{ say: 'Onward.' }, { goTo: 'pub' }] },
      ];
    });
    const talked = apply(talkExit, newGame(talkExit), { type: 'activate', hotspot: 'sign', run: true });
    expect(talked.state.room).toBe('street');
    expect(talked.state.walk?.run).toBe(true);
  });

  it('does nothing when the player is standing still', () => {
    const state = start();
    expect(apply(content, state, tick())).toEqual({ state: { ...state, townClockMs: 50 }, events: [] });
  });
});

describe('walking round characters and props', () => {
  /** The pub, with the busker standing at `at` (bartender at the bar, as in the fixture). */
  const pubWith = (at: FloorPoint, edit: (room: any) => void = () => {}) =>
    editedRoom('pub', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'busker').target.at = at;
      edit(room);
    });
  const inPub = (given: Content): GameState => ({ ...newGame(given), room: 'pub', at: { x: 300, y: 550 } });

  /** Every point the player is at on the way, until they stand still. */
  function trail(given: Content, state: GameState): { state: GameState; seen: FloorPoint[]; events: GameEvent[] } {
    const seen: FloorPoint[] = [];
    let step: Step = { state, events: [] };
    while (step.state.walk) {
      const next = apply(given, step.state, tick(20));
      step = { state: next.state, events: [...step.events, ...next.events] };
      seen.push(step.state.at);
    }
    return { state: step.state, seen, events: step.events };
  }

  it('walks round a character standing in the way, not through it', () => {
    const given = pubWith({ x: 600, y: 550 });
    const busker = footprint({ x: 600, y: 550 });
    const { state, seen } = trail(given, apply(given, inPub(given), { type: 'walk', to: { x: 900, y: 550 } }).state);
    expect(state.at).toEqual({ x: 900, y: 550 });
    for (const at of seen) expect(insideObstacle(at, busker)).toBe(false);
    expect(seen.some((at) => at.y !== 550)).toBe(true);
  });

  it('walks to the edge of a character clicked inside its footprint', () => {
    const given = pubWith({ x: 600, y: 550 });
    const { state } = apply(given, inPub(given), { type: 'walk', to: { x: 600, y: 556 } });
    const target = state.walk!.target;
    expect(insideObstacle(target, footprint({ x: 600, y: 550 }))).toBe(false);
    expect(Math.hypot(target.x - 600, target.y - 556)).toBeLessThan(15);
    expect(trail(given, state).state.at).toEqual(target);
  });

  // #495: not in a character's lap; its action runs all the same.
  it("stops outside a character's footprint when its walk-to point is inside it, and its action runs", () => {
    const given = pubWith({ x: 600, y: 550 }, (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'busker').walkTo = { x: 600, y: 556 };
    });
    const { state, events } = trail(given, apply(given, inPub(given), activate('busker')).state);
    expect(insideObstacle(state.at, footprint({ x: 600, y: 550 }))).toBe(false);
    // Out to talking distance from it (CHAT_DISTANCE), not further.
    expect(Math.hypot(state.at.x - 600, state.at.y - 550)).toBeGreaterThanOrEqual(CHAT_DISTANCE.scene - 1);
    expect(Math.hypot(state.at.x - 600, state.at.y - 556)).toBeLessThan(CHAT_DISTANCE.scene + 20);
    expect(events).toContainEqual({ type: 'said', line: 'Evening.', by: 'busker' });
  });

  it('walks round a character where a move left it, not where its hotspot puts it', () => {
    const given = pubWith({ x: 400, y: 520 });
    const moved = { ...inPub(given), placed: { 'pub/busker': { x: 600, y: 550 } } };
    const { seen } = trail(given, apply(given, moved, { type: 'walk', to: { x: 900, y: 550 } }).state);
    for (const at of seen) expect(insideObstacle(at, footprint({ x: 600, y: 550 }))).toBe(false);
    // Where it first stood is in the way no longer.
    const there = trail(given, apply(given, inPub(given), { type: 'walk', to: { x: 420, y: 525 } }).state);
    const gone = trail(given, apply(given, moved, { type: 'walk', to: { x: 420, y: 525 } }).state);
    expect(there.state.at).not.toEqual({ x: 420, y: 525 });
    expect(gone.state.at).toEqual({ x: 420, y: 525 });
  });

  it('with no way past, stops as near as it can get, without passing through', () => {
    const given = pubWith({ x: 600, y: 550 }, (room) => {
      room.walkable = [{ x: 0, y: 540 }, { x: 1000, y: 540 }, { x: 1000, y: 560 }, { x: 0, y: 560 }];
    });
    const { state, seen, events } = trail(given, apply(given, inPub(given), { type: 'walk', to: { x: 900, y: 550 } }).state);
    expect(state.walk).toBeNull();
    expect(events.at(-1)).toEqual({ type: 'arrived' });
    for (const at of seen) expect(at.x).toBeLessThan(600);
    expect(state.at.x).toBeGreaterThan(500);
  });

  it('walks round a counter (a dent in the floor) and the character in front of it', () => {
    const counter = [
      { x: 0, y: 500 }, { x: 520, y: 500 }, { x: 520, y: 575 }, { x: 620, y: 575 },
      { x: 620, y: 500 }, { x: 1000, y: 500 }, { x: 1000, y: 600 }, { x: 0, y: 600 },
    ];
    const given = pubWith({ x: 660, y: 560 }, (room) => {
      room.walkable = counter;
    });
    const { state, seen } = trail(given, apply(given, inPub(given), { type: 'walk', to: { x: 900, y: 520 } }).state);
    expect(state.at).toEqual({ x: 900, y: 520 });
    for (const at of seen) {
      expect(insideObstacle(at, footprint({ x: 660, y: 560 }))).toBe(false);
      if (at.x > 520 && at.x < 620) expect(at.y).toBeGreaterThanOrEqual(575 - 1e-9);
    }
  });

  it("walks the player round a character in a cutscene's move, the next effect waiting as long as the way", () => {
    const given = pubWith({ x: 600, y: 550 }, (room) => {
      room.onStart = [{ effects: [{ move: 'player', to: { x: 900, y: 550 } }, { set: 'there', to: true }] }];
    });
    const { state } = apply(given, inPub(given), { type: 'begin' });
    const way = walkPath({ x: 300, y: 550 }, { x: 900, y: 550 }, given.rooms.pub!.walkable, [
      footprint({ x: 700, y: 520 }),
      footprint({ x: 600, y: 550 }),
    ]);
    expect(way.length).toBeGreaterThan(1);
    expect(state.cue?.ms).toBeCloseTo((pathLength({ x: 300, y: 550 }, way) / WALK_SPEED) * 1000);
    const { seen } = trail(given, state);
    for (const at of seen) expect(insideObstacle(at, footprint({ x: 600, y: 550 }))).toBe(false);
  });

  it("puts the player where a cutscene's walk ends, and goes on, when it is skipped", () => {
    // Requirement: Skipping a line (scenes spec): "." cuts a cutscene's walk short.
    const given = pubWith({ x: 600, y: 550 }, (room) => {
      room.onStart = [{ effects: [{ move: 'player', to: { x: 900, y: 550 } }, { set: 'there', to: true }] }];
    });
    const { state } = apply(given, inPub(given), { type: 'begin' });
    const skipped = apply(given, state, { type: 'skip' });
    expect(skipped.events.slice(0, 3)).toEqual([
      { type: 'skipped', hurried: true },
      { type: 'moved', at: state.walk!.target },
      { type: 'arrived' },
    ]);
    expect(skipped.state).toMatchObject({ at: state.walk!.target, walk: null, cue: null, flags: { there: true } });
  });
});

describe('activate', () => {
  it('walks to the hotspot, then runs its action', () => {
    const first = apply(content, start(), activate('sign'));
    expect(first.events).toEqual([]);
    expect(first.state.walk).toEqual({ target: { x: 420, y: 550 }, then: { hotspot: 'sign', item: null } });
    const { state, events } = walkOn(first);
    expect(state.at).toEqual({ x: 420, y: 550 });
    expect(state.saying).toEqual({ line: 'A sign.', by: 'player' });
    expect(events.slice(-5)).toEqual([
      { type: 'arrived' },
      { type: 'turned', hotspot: 'sign' },
      { type: 'interacted', hotspot: 'sign', verb: 'look', post: { node: 'sign' } },
      { type: 'said', line: 'A sign.', by: 'player' },
      { type: 'saved' },
    ]);
  });

  it('replaces the pending action when issued mid-walk', () => {
    let { state } = apply(content, start(), activate('door'));
    state = apply(content, state, tick()).state;
    state = apply(content, state, activate('sign')).state;
    expect(state.walk).toEqual({ target: { x: 420, y: 550 }, then: { hotspot: 'sign', item: null } });
    const { state: after, events } = walkOn({ state, events: [] });
    expect(after.room).toBe('street');
    expect(after.saying?.line).toBe('A sign.');
    expect(events.some((e) => e.type === 'roomChanged')).toBe(false);
  });

  it('ignores a hotspot that is not in the room', () => {
    const state = start();
    expect(apply(content, state, activate('bar'))).toEqual({ state, events: [] });
  });
});

describe('pickup', () => {
  it('puts the item in the inventory and hides the hotspot', () => {
    const { state, events } = play(start(), [activate('flyer')]);
    expect(state.inventory).toEqual({ carried: ['guitar', 'flyer'], pickedUp: ['flyer'] });
    expect(events).toEqual(
      expect.arrayContaining([
        { type: 'pickedUp', item: 'flyer', hotspot: 'flyer' },
        { type: 'hotspotHidden', hotspot: 'flyer' },
        { type: 'saved' },
      ]),
    );
    expect(apply(content, state, activate('flyer'))).toEqual({ state, events: [] });
  });

  it('turns the player to face what he picks up once he is there, before he picks it up', () => {
    const { events } = play(start(), [activate('flyer')]);
    const types = events.map((e) => e.type);
    expect(events).toContainEqual({ type: 'turned', hotspot: 'flyer' });
    expect(types.indexOf('turned')).toBe(types.indexOf('arrived') + 1);
    expect(types.indexOf('turned')).toBeLessThan(types.indexOf('pickedUp'));
  });

  it('turns the player to face whatever he deals with: looks, uses and talks too', () => {
    for (const hotspot of ['sign', 'door']) {
      expect(play(start(), [activate(hotspot)]).events).toContainEqual({ type: 'turned', hotspot });
    }
    expect(play(start(), [{ type: 'walk', to: { x: 420, y: 550 } }]).events.map((e) => e.type)).not.toContain('turned');
  });

  it('never brings back an item that was picked up and later removed', () => {
    const { state } = play(start(), [
      activate('flyer'),
      activate('door'),
      select('flyer'),
      activate('bar'),
      activate('door'),
    ]);
    expect(state.room).toBe('street');
    expect(state.inventory).toEqual({ carried: ['guitar'], pickedUp: ['flyer'] });
    expect(apply(content, state, activate('flyer'))).toEqual({ state, events: [] });
  });
});

describe('use X on Y', () => {
  const inPub = () => play(start(), [activate('flyer'), activate('door')]).state;

  it("gives the hotspot's response and takes the item it removes", () => {
    const selected = apply(content, inPub(), select('flyer'));
    expect(selected.events).toEqual([{ type: 'selected', item: 'flyer' }]);
    const activated = apply(content, selected.state, activate('bar'));
    expect(activated.state.selected).toBeNull();
    expect(activated.state.walk?.then).toEqual({ hotspot: 'bar', item: 'flyer' });
    const { state, events } = walkOn(activated);
    expect(state.inventory.carried).toEqual(['guitar']);
    expect(events.slice(-4)).toEqual([
      { type: 'used', item: 'flyer', hotspot: 'bar' },
      { type: 'said', line: 'Pinned up.', by: 'player' },
      { type: 'itemRemoved', item: 'flyer' },
      { type: 'saved' },
    ]);
  });

  it("says the item's noUse on a hotspot that doesn't take it, and keeps the item", () => {
    const { state, events } = play(inPub(), [select('guitar'), activate('bar')]);
    expect(state.saying?.line).toBe('Not the guitar.');
    expect(state.inventory.carried).toEqual(['guitar', 'flyer']);
    expect(events.at(-1)).toEqual({ type: 'said', line: 'Not the guitar.', by: 'player' });
    expect(events.map((e) => e.type)).not.toContain('used');
  });
});

describe('use X on another item', () => {
  const combine = (item: string, on: string): Command => ({ type: 'combine', item, on });
  const fix = [{ say: 'Fixed.' }, { take: 'guitar' }, { take: 'flyer' }, { set: 'fixed', to: true }];
  const given = edited({
    items: (file) => {
      file.items.guitar.uses = [
        { item: 'flyer', when: [{ not: { flag: 'torn' } }], effects: fix },
        { item: 'flyer', effects: [{ say: 'Too torn.' }] },
      ];
    },
  });
  const carrying = (flags = {}): GameState => ({
    ...newGame(given),
    inventory: { carried: ['guitar', 'flyer'], pickedUp: [] },
    selected: 'flyer',
    flags,
  });

  it("runs the first of the items' uses for each other whose conditions hold, used either way round", () => {
    for (const [item, on] of [
      ['flyer', 'guitar'],
      ['guitar', 'flyer'],
    ]) {
      const { state, events } = apply(given, { ...carrying(), selected: item! }, combine(item!, on!));
      expect(state).toMatchObject({ selected: null, flags: { fixed: true }, inventory: { carried: [] } });
      expect(events).toEqual([
        { type: 'selected', item: null },
        { type: 'said', line: 'Fixed.', by: 'player' },
        { type: 'itemRemoved', item: 'guitar' },
        { type: 'itemRemoved', item: 'flyer' },
        { type: 'saved' },
      ]);
    }
    expect(apply(given, carrying({ torn: true }), combine('flyer', 'guitar')).state.saying?.line).toBe('Too torn.');
  });

  it('hushes the line said before', () => {
    const saying = { ...carrying(), saying: { line: 'Hm.', by: 'player' } };
    expect(apply(given, saying, combine('flyer', 'guitar')).events.slice(0, 2)).toEqual([
      { type: 'selected', item: null },
      { type: 'hushed' },
    ]);
  });

  it('selects the other item when no use holds, or the items have none for each other, as a select would', () => {
    const gated = edited({
      items: (file) => {
        file.items.guitar.uses = [{ item: 'flyer', when: [{ flag: 'torn' }], effects: fix }];
      },
    });
    const cases: [Content, GameState][] = [
      [gated, carrying()],
      [content, carrying()],
      [given, { ...carrying(), inventory: { carried: ['guitar'], pickedUp: [] } }],
    ];
    for (const [using, state] of cases) {
      expect(apply(using, state, combine('flyer', 'guitar'))).toEqual(apply(using, state, select('guitar')));
    }
    const same = carrying();
    expect(apply(given, same, combine('flyer', 'flyer'))).toEqual({ state: same, events: [] });
  });
});

describe('visited rooms and going back', () => {
  const goBack = { id: 'close', name: 'Close', verb: 'Click', target: { node: 'close' }, walkTo: { x: 300, y: 550 } };
  const given = edited({
    items: (file) => {
      file.items.flyer.onUse = [{ when: [{ world: 'street' }], effects: [{ goTo: 'pub' }] }];
    },
    'rooms/street': (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'sign').presentWhen = [{ visited: 'pub' }];
    },
    'rooms/pub': (room) => room.hotspots.push({ ...goBack, interactions: [{ verb: 'go', effects: [{ goBack: true }] }] }),
  });
  const withFlyer = (): GameState => ({ ...newGame(given), inventory: { carried: ['guitar', 'flyer'], pickedUp: [] } });
  const useFlyer: Command = { type: 'useItem', item: 'flyer' };

  it('records every room the player has been in, for visited conditions', () => {
    const state = newGame(given);
    expect(state.visited).toEqual(['street']);
    expect(state.room).toBe('street');
    const { state: there } = play(state, [activate('door'), activate('door')], given);
    expect(there.visited).toEqual(['street', 'pub']);
    expect(play(state, [activate('sign')], given).state.saying).toBeNull();
    expect(play(there, [activate('sign')], given).state.saying?.line).toBe('A sign.');
  });

  it('goes back to the room and the spot the player left it from', () => {
    const walked = play(withFlyer(), [{ type: 'walk', to: { x: 250, y: 580 } }], given).state;
    const opened = play(walked, [useFlyer], given).state;
    expect(opened).toMatchObject({ room: 'pub', back: { room: 'street', at: { x: 250, y: 580 } } });
    const { state, events } = play(opened, [activate('close')], given);
    expect(state).toMatchObject({ room: 'street', at: { x: 250, y: 580 }, back: { room: 'pub', at: { x: 300, y: 550 } } });
    expect(events).toContainEqual({ type: 'roomChanged', room: 'street', at: { x: 250, y: 580 } });
  });

  it('goes back within the world, past a trip to another world', () => {
    const opened = play(withFlyer(), [useFlyer], given).state;
    const away = play(opened, [enterWorld('dream'), enterWorld('street')], given).state;
    expect(away).toMatchObject({ room: 'pub', back: { room: 'street' } });
    expect(play(away, [activate('close')], given).state.room).toBe('street');
  });

  it("goes back to the world's start with nowhere to go back to", () => {
    const inPub = { ...newGame(given), room: 'pub', at: { x: 300, y: 550 } };
    expect(play(inPub, [activate('close')], given).state).toMatchObject({ room: 'street', at: { x: 100, y: 550 } });
  });
});

describe('use an item on its own', () => {
  const given = edited({
    items: (file) => {
      file.items.flyer.onUse = [{ when: [{ world: 'street' }], effects: [{ say: 'Open mic tonight.' }] }];
    },
  });
  const carrying = (state = newGame(given)): GameState => ({
    ...state,
    inventory: { carried: ['guitar', 'flyer'], pickedUp: [] },
    saying: { line: 'Hm.', by: 'player' },
  });
  const useItem = (item: string): Command => ({ type: 'useItem', item });

  it('runs its first reaction that holds, with nothing selected', () => {
    const { state, events } = apply(given, { ...carrying(), selected: null }, useItem('flyer'));
    expect(state).toMatchObject({ selected: null, saying: { line: 'Open mic tonight.' } });
    expect(events).toEqual([{ type: 'hushed' }, { type: 'said', line: 'Open mic tonight.', by: 'player' }, { type: 'saved' }]);
  });

  it('selects an item with no use of its own, or none that holds, as a select would', () => {
    const inDream = carrying({ ...newGame(given), room: 'dream' });
    const cases: [Content, GameState, string][] = [
      [given, carrying(), 'guitar'],
      [given, inDream, 'flyer'],
      [content, carrying(), 'flyer'],
    ];
    for (const [using, state, item] of cases) {
      expect(apply(using, state, useItem(item))).toEqual(apply(using, state, select(item)));
    }
  });

  it('puts away the item held, used again with no use of its own that holds', () => {
    const { state } = apply(given, { ...carrying(), selected: 'guitar' }, useItem('guitar'));
    expect(state.selected).toBeNull();
  });

  it('runs its reaction whatever is held, and puts the held item away', () => {
    const { state } = apply(given, { ...carrying(), selected: 'guitar' }, useItem('flyer'));
    expect(state).toMatchObject({ selected: null, saying: { line: 'Open mic tonight.' } });
  });

  it('does nothing with an item the player does not carry', () => {
    const state = newGame(given);
    expect(apply(given, state, useItem('flyer'))).toEqual({ state, events: [] });
  });
});

describe('cutscenes', () => {
  const begin: Command = { type: 'begin' };
  const scene = [{ wait: 500 }, { set: 'echo', to: true }, { say: 'Hear that?' }, { say: 'Gone.' }, { set: 'met', to: true }];
  const paced = [...scene.slice(0, 3), { wait: speechMs('Hear that?') }, scene[3], { wait: speechMs('Gone.') }, scene[4]];
  const given = editedRoom('street', (room) => {
    room.hotspots.find((h: { id: string }) => h.id === 'echo').presentWhen = [{ flag: 'echo' }];
    room.onStart = [{ when: [{ not: { flag: 'met' } }], effects: scene }];
  });

  it("begins with the room's cutscene, once its conditions hold", () => {
    const { state, events } = apply(given, newGame(given), begin);
    expect(state.cue).toEqual({ ms: 500, effects: paced.slice(1), hotspot: null });
    expect(events).toEqual([{ type: 'saved' }]);
    const met = { ...newGame(given), flags: { met: true } };
    expect(apply(given, met, begin)).toEqual({ state: met, events: [] });
    expect(apply(content, newGame(content), begin)).toEqual({ state: newGame(content), events: [] });
  });

  it("plays a room's cutscene each time the player enters it, while its conditions hold", () => {
    const entered = edited({
      'rooms/pub': (room) => (room.onStart = [{ when: [{ not: { flag: 'met' } }], effects: [{ set: 'met', to: true }, { say: 'In.' }] }]),
    });
    const inside = play(newGame(entered), [activate('door')], entered);
    expect(inside.state).toMatchObject({ room: 'pub', flags: { met: true } });
    expect(inside.events).toContainEqual({ type: 'said', line: 'In.', by: 'player' });
    const out = play(inside.state, [{ type: 'walk', to: { x: 120, y: 560 } }, activate('door')], entered);
    const again = play(out.state, [activate('door')], entered);
    expect(again.state.room).toBe('pub');
    expect(again.events).not.toContainEqual({ type: 'said', line: 'In.', by: 'player' });
  });

  it('plays the cutscene of the room a world is entered at, and of one a cutscene leaves to', () => {
    const dreaming = edited({ 'rooms/dream': (room) => (room.onStart = [{ effects: [{ set: 'dreamt', to: true }] }]) });
    expect(play(newGame(dreaming), [enterWorld('dream')], dreaming).state).toMatchObject({ room: 'dream', flags: { dreamt: true } });
    const chained = edited({
      'rooms/pub': (room) => (room.onStart = [{ when: [{ not: { flag: 'back' } }], effects: [{ set: 'back', to: true }, { goTo: 'street' }] }]),
      'rooms/street': (room) => (room.onStart = [{ when: [{ flag: 'back' }], effects: [{ set: 'out', to: true }] }]),
    });
    const { state } = play(newGame(chained), [activate('door')], chained);
    expect(state).toMatchObject({ room: 'street', flags: { back: true, out: true } });
  });

  it('stops chaining cutscenes that send the player between rooms for ever', () => {
    const looping = edited({
      'rooms/pub': (room) => (room.onStart = [{ effects: [{ goTo: 'street' }] }]),
      'rooms/street': (room) => (room.onStart = [{ effects: [{ goTo: 'pub' }] }]),
    });
    expect(() => play(newGame(looping), [activate('door')], looping)).not.toThrow();
  });

  it('skips the line up with "." and goes on at once', () => {
    let step = apply(given, newGame(given), begin);
    step = apply(given, step.state, tick(500));
    expect(step.state.cue?.line).toBe(true);
    step = apply(given, step.state, { type: 'skip' });
    expect(step.events[0]).toEqual({ type: 'skipped' });
    expect(step.events).toContainEqual({ type: 'said', line: 'Gone.', by: 'player' });
  });

  it('skips a plain wait with "." too, hurried, and with nothing waiting only says it skipped', () => {
    // Requirement: Skipping a line (scenes spec): "." also cuts short what a cutscene waits for.
    const step = apply(given, newGame(given), begin);
    const skipped = apply(given, step.state, { type: 'skip' });
    expect(skipped.events[0]).toEqual({ type: 'skipped', hurried: true });
    expect(skipped.events).toContainEqual({ type: 'said', line: 'Hear that?', by: 'player' });
    expect(skipped.state.cue).toMatchObject({ line: true });
    expect(apply(given, newGame(given), { type: 'skip' }).events).toEqual([{ type: 'skipped' }]);
  });

  it('skips a whole cutscene, one wait after another, to where the player has a say again', () => {
    // Requirement: Skipping a cutscene (scenes spec).
    let state = apply(given, newGame(given), begin).state;
    for (let i = 0; i < 10 && state.cue; i++) state = apply(given, state, { type: 'skip' }).state;
    expect(state).toMatchObject({ cue: null, flags: { echo: true, met: true } });
  });

  it('runs the rest of the effects once each wait is over, each line waiting while it is up', () => {
    let step = apply(given, newGame(given), begin);
    step = apply(given, step.state, tick(200));
    expect(step).toEqual({ state: { ...step.state, cue: { ms: 300, effects: paced.slice(1), hotspot: null } }, events: [] });
    step = apply(given, step.state, tick(300));
    expect(step.state.cue).toEqual({ ms: speechMs('Hear that?'), effects: paced.slice(4), hotspot: null, line: true });
    expect(step.events).toEqual([
      { type: 'said', line: 'Hear that?', by: 'player' },
      { type: 'hotspotShown', hotspot: 'echo' },
      { type: 'saved' },
    ]);
    step = apply(given, step.state, tick(speechMs('Hear that?')));
    expect(step.state.cue).toEqual({ ms: speechMs('Gone.'), effects: paced.slice(6), hotspot: null, line: true });
    expect(step.events).toEqual([{ type: 'said', line: 'Gone.', by: 'player' }, { type: 'saved' }]);
    step = apply(given, step.state, tick(speechMs('Gone.')));
    expect(step.state).toMatchObject({ cue: null, flags: { echo: true, met: true } });
  });

  it("ignores the player's commands until the cutscene is over", () => {
    const waiting = apply(given, newGame(given), begin).state;
    const input: Command[] = [
      { type: 'walk', to: { x: 400, y: 550 } },
      activate('door'),
      select('guitar'),
      { type: 'combine', item: 'guitar', on: 'guitar' },
      { type: 'useItem', item: 'guitar' },
      enterWorld('dream'),
      begin,
    ];
    for (const command of input) expect(apply(given, waiting, command)).toEqual({ state: waiting, events: [] });
  });

  it("waits in a hotspot's interaction, which carries on with that hotspot", () => {
    const waits = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'flyer').interactions[0].effects = [{ wait: 100 }, { pickUp: 'flyer' }];
    });
    const at = play(newGame(waits), [activate('flyer')], waits).state;
    expect(at.cue).toEqual({ ms: 100, effects: [{ pickUp: 'flyer' }], hotspot: 'flyer' });
    const { state, events } = apply(waits, at, tick(100));
    expect(state.inventory.carried).toContain('flyer');
    expect(events).toEqual([
      { type: 'pickedUp', item: 'flyer', hotspot: 'flyer' },
      { type: 'hotspotHidden', hotspot: 'flyer' },
      { type: 'saved' },
    ]);
  });
});

// scenes spec, "A title card"
describe('caption', () => {
  const captioned = (effects: object[]) =>
    editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'flyer').interactions[0].effects = effects;
    });

  // Scenario: Time passes
  it('shows the card, and holds the effects after it until it is gone', () => {
    const c = captioned([{ caption: 'Three months later.', ms: 1200 }, { set: 'later', to: true }]);
    const shown = play(newGame(c), [activate('flyer')], c);
    expect(shown.events).toContainEqual({ type: 'captioned', text: 'Three months later.', ms: 1200 });
    expect(shown.state.cue).toMatchObject({ ms: 1200, effects: [{ set: 'later', to: true }] });
    expect(apply(c, shown.state, tick(1199)).state.flags.later).toBeUndefined();
    expect(apply(c, shown.state, tick(1200)).state.flags.later).toBe(true);
  });

  it('stays up for CAPTION_MS when the effect gives no time', () => {
    const c = captioned([{ caption: 'Later.' }]);
    const { events, state } = play(newGame(c), [activate('flyer')], c);
    expect(events).toContainEqual({ type: 'captioned', text: 'Later.', ms: CAPTION_MS });
    expect(state.cue?.ms).toBe(CAPTION_MS);
  });
});

// scenes spec, "A photo taken in a cutscene"
describe('snap', () => {
  const snapped = (effects: object[]) =>
    editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'flyer').interactions[0].effects = effects;
    });

  it("goes off with the shutter, the band's name on the print, and holds the effects after it", () => {
    const c = snapped([{ sound: 'sfx/camera-shutter' }, { snap: '{band}', ms: 1200 }, { set: 'later', to: true }]);
    const { state, events } = play({ ...newGame(c), bandName: 'The Strays' }, [activate('flyer')], c);
    expect(events).toContainEqual({ type: 'snapped', text: 'The Strays', ms: 1200 });
    expect(state.cue).toMatchObject({ ms: 1200, effects: [{ set: 'later', to: true }] });
    expect(apply(c, state, tick(1199)).state.flags.later).toBeUndefined();
    expect(apply(c, state, tick(1200)).state.flags.later).toBe(true);
  });

  it('shows the print for PRINT_MS when the effect gives no time', () => {
    const c = snapped([{ snap: 'Us' }]);
    expect(play(newGame(c), [activate('flyer')], c).events).toContainEqual({ type: 'snapped', text: 'Us', ms: PRINT_MS });
  });
});

// worlds spec, "Into a world by an effect"
describe('enterWorld effect', () => {
  const entering = (effects: object[]) =>
    editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'flyer').interactions[0].effects = effects;
    });

  // Scenario: A cutscene takes the player into another world
  it('takes the player into the world as its button would, and runs the effects after it there', () => {
    const c = entering([{ enterWorld: 'dream' }, { set: 'dreamt-in', to: true }]);
    const { state, events } = play(newGame(c), [activate('flyer')], c);
    expect(state.room).toBe('dream');
    expect(state.flags['dreamt-in']).toBe(true);
    expect(state.journey.left.street).toMatchObject({ room: 'street' });
    expect(events).toContainEqual({ type: 'worldChanged', world: 'dream' });
  });

  it('leaves the player where they are for a locked world', () => {
    const c = entering([{ enterWorld: 'online' }, { set: 'tried', to: true }]);
    const { state } = play(newGame(c), [activate('flyer')], c);
    expect(state.room).toBe('street');
    expect(state.flags.tried).toBe(true);
  });
});

// scenes spec, "A cloud of smoke"
describe('smoke', () => {
  const smoking = (effects: object[]) =>
    editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'flyer').interactions[0].effects = effects;
    });

  // Scenario: Something changes in the smoke
  it('holds the effects after it until the cloud hides what it covers', () => {
    const c = smoking([{ smoke: ['flyer'], ms: 400 }, { set: 'arrived', to: true }]);
    const up = play(newGame(c), [activate('flyer')], c);
    expect(up.events).toContainEqual({ type: 'smoked', hotspots: ['flyer'], ms: 400 });
    expect(apply(c, up.state, tick(399)).state.flags.arrived).toBeUndefined();
    expect(apply(c, up.state, tick(400)).state.flags.arrived).toBe(true);
  });

  it('takes SMOKE_MS when the effect gives no time', () => {
    const c = smoking([{ smoke: ['flyer'] }, { set: 'arrived', to: true }]);
    expect(play(newGame(c), [activate('flyer')], c).state.cue?.ms).toBe(SMOKE_MS);
  });
});

// scenes spec, "Fading the view"
describe('fade', () => {
  const fading = (effects: object[]) =>
    editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'flyer').interactions[0].effects = effects;
    });

  // Scenario: A smooth room change
  it('holds the effects after a fade out until it is done, and those after a fade in until that is', () => {
    const c = fading([{ fade: 'out', ms: 400 }, { goTo: 'pub' }, { fade: 'in', ms: 300 }, { set: 'arrived', to: true }]);
    const out = play(newGame(c), [activate('flyer')], c);
    expect(out.events).toContainEqual({ type: 'faded', fade: 'out', colour: 'black', ms: 400 });
    expect(out.state.fade).toBe('black');
    expect(out.state.cue).toMatchObject({ ms: 400, effects: [{ goTo: 'pub' }, { fade: 'in', ms: 300 }, { set: 'arrived', to: true }] });
    expect(apply(c, out.state, tick(399)).state.room).toBe('street');

    const moved = apply(c, out.state, tick(400));
    expect(moved.state.room).toBe('pub');
    expect(moved.events).toContainEqual({ type: 'faded', fade: 'in', colour: 'black', ms: 300 });
    expect(moved.state.fade).toBeUndefined();
    expect(moved.state.cue).toMatchObject({ ms: 300, effects: [{ set: 'arrived', to: true }] });
    expect(apply(c, moved.state, tick(299)).state.flags.arrived).toBeUndefined();
    expect(apply(c, moved.state, tick(300)).state.flags.arrived).toBe(true);
  });

  it('takes FADE_MS to black when the effect gives neither', () => {
    const c = fading([{ fade: 'out' }, { fade: 'in' }]);
    const { events, state } = play(newGame(c), [activate('flyer')], c);
    expect(events).toContainEqual({ type: 'faded', fade: 'out', colour: 'black', ms: FADE_MS });
    expect(state.cue?.ms).toBe(FADE_MS);
  });

  // Scenario: Never left faded
  it('fades back in from its colour as the cutscene ends faded', () => {
    const c = fading([{ fade: 'out', colour: 'white', ms: 200 }, { pickUp: 'flyer' }]);
    const out = play(newGame(c), [activate('flyer')], c).state;
    const { state, events } = apply(c, out, tick(200));
    expect(events).toContainEqual({ type: 'faded', fade: 'in', colour: 'white', ms: FADE_MS });
    expect(state.fade).toBeUndefined();
  });

  it('fades back in as the player leaves the conversation the faded cutscene opened', () => {
    const talking: GameState = { ...newGame(content), talking: 'bartender', fade: 'black' };
    const { state, events } = apply(content, talking, { type: 'leave' });
    expect(events).toContainEqual({ type: 'faded', fade: 'in', colour: 'black', ms: FADE_MS });
    expect(state.fade).toBeUndefined();
  });

  it("keeps the view faded as the player leaves while a trigger's cutscene still runs, until it ends", () => {
    const c = edited({
      characters: (file) => {
        file.characters[0].triggers = [
          {
            id: 'cut',
            condition: 'done',
            onFire: [{ effects: [{ fade: 'out' }, { say: 'Later that night.' }, { wait: 2000 }, { fade: 'in' }] }],
          },
        ];
      },
    });
    const talking: GameState = { ...newGame(c), room: 'pub', talking: 'bartender' };
    const goal = apply(c, talking, { type: 'trigger', character: 'bartender', trigger: 'cut' }).state;
    const left = apply(c, goal, { type: 'leave' });
    expect(left.state.fade).toBe('black');
    expect(left.state.cue).not.toBeNull();
    expect(left.events.some((e) => e.type === 'faded')).toBe(false);
    const ended = play(left.state, [tick(FADE_MS), tick(5000), tick(FADE_MS)], c);
    expect(ended.events).toContainEqual({ type: 'faded', fade: 'in', colour: 'black', ms: FADE_MS });
    expect(ended.state.fade).toBeUndefined();
  });
});

describe('exit', () => {
  it("arrives at the exit's arrival point", () => {
    const { state, events } = play(start(), [activate('door'), activate('door')]);
    expect(state.room).toBe('street');
    expect(state.at).toEqual({ x: 510, y: 560 });
    expect(events).toContainEqual({ type: 'roomChanged', room: 'street', at: { x: 510, y: 560 } });
  });

  it("arrives at the room's start when the exit names no point", () => {
    const { state, events } = play(start(), [activate('door')]);
    expect(state.room).toBe('pub');
    expect(state.at).toEqual({ x: 300, y: 550 });
    expect(events.slice(-2)).toEqual([{ type: 'roomChanged', room: 'pub', at: { x: 300, y: 550 } }, { type: 'saved' }]);
  });

  it('ends the selection made on the way to the door', () => {
    const walking = apply(content, start(), activate('door')).state;
    const selected = apply(content, walking, select('guitar')).state;
    const { state, events } = walkOn({ state: selected, events: [] });
    expect(state.room).toBe('pub');
    expect(state.selected).toBeNull();
    expect(events).toContainEqual({ type: 'selected', item: null });
  });
});

describe('chat', () => {
  it("starts a cutscene's chat with a character, and ends it with the cutscene", () => {
    const given = editedRoom('pub', (room) => {
      room.onStart = [{ effects: [{ chat: 'bartender' }, { say: 'Evening.', by: 'bartender' }] }];
    });
    let step = apply(given, { ...newGame(given), room: 'pub' }, { type: 'begin' });
    expect(step.events).toContainEqual({ type: 'chatStarted', character: 'bartender' });
    expect(step.state.chat).toBe('bartender');
    while (step.state.cue) step = apply(given, step.state, tick(100));
    expect(step.state.chat).toBeUndefined();
  });
});

describe('exchanges', () => {
  it("holds the player's input while a click's lines are up, as a cutscene does, and lets one line be clicked away", () => {
    const pub = { ...newGame(content), room: 'pub' };
    const talking = play(pub, [activate('busker')]).state;
    expect(talking.cue).not.toBeNull();
    expect(apply(content, talking, { type: 'walk', to: { x: 300, y: 580 } }).state.walk).toBeNull();
    const looked = play(newGame(content), [activate('sign')]).state;
    expect(looked.cue).toBeNull();
  });
});

describe('say', () => {
  it('has the player say a line, or the character it is said by', () => {
    const given = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions[0].effects.push({
        say: 'Move along.',
        by: 'busker',
      });
    });
    let { state, events } = play(newGame(given), [activate('sign')], given);
    // Two lines are an exchange, paced like a cutscene: each comes once the one before has been up.
    while (state.cue) {
      const step = apply(given, state, tick(100));
      state = step.state;
      events = [...events, ...step.events];
    }
    expect(events.filter((e) => e.type === 'said')).toEqual([
      { type: 'said', line: 'A sign.', by: 'player' },
      { type: 'said', line: 'Move along.', by: 'busker' },
    ]);
    expect(state.saying).toEqual({ line: 'Move along.', by: 'busker' });
  });
});

describe('talk', () => {
  const talkingInPub = () => play(play(start(), [activate('door')]).state, [activate('bartender')]).state;

  it('starts a conversation with the character, leaving the rest of the state as it is', () => {
    const inPub = play(start(), [activate('door')]).state;
    const { state, events } = play(inPub, [activate('bartender')]);
    // The bartender, seen on coming in, is now talked to (worlds spec, "A song from the dream").
    const met = { ...inPub.met, bartender: { how: 'talked', room: 'pub' } };
    // Stopped at talking distance from her (CHAT_DISTANCE).
    const bartender = content.rooms.pub!.hotspots.find((h) => h.id === 'bartender')!.target as { at: { x: number; y: number } };
    expect(Math.hypot(state.at.x - bartender.at.x, state.at.y - bartender.at.y)).toBeGreaterThanOrEqual(CHAT_DISTANCE.scene - 1);
    expect(state).toEqual({
      ...inPub,
      at: state.at,
      talking: 'bartender',
      met,
      steps: 1,
      // The town's clock ran on while the player walked over.
      townClockMs: state.townClockMs,
      stamps: { talked: { bartender: { step: 1, stats: { fame: 0, skill: 1 } } } },
    });
    expect(events.slice(-2)).toEqual([{ type: 'conversationStarted', character: 'bartender' }, { type: 'saved' }]);
  });

  it('refuses interacting with another character, or anything else, during the conversation', () => {
    const talking = deepFreeze(talkingInPub());
    const refused: Command[] = [
      activate('busker'),
      activate('bartender'),
      activate('door'),
      { type: 'walk', to: { x: 300, y: 550 } },
      select('guitar'),
      { type: 'useItem', item: 'guitar' },
      { type: 'combine', item: 'guitar', on: 'guitar' },
      enterWorld('dream'),
    ];
    for (const command of refused) {
      const { state, events } = apply(content, talking, command);
      expect(state).toBe(talking);
      expect(events).toEqual([]);
    }
  });

  it('takes the conversation panel\'s results and skips while it is open', () => {
    const talking = talkingInPub();
    expect(apply(content, talking, { type: 'skip' }).events).toEqual([{ type: 'skipped' }]);
    expect(apply(content, talking, tick()).state).toEqual(talking);
  });

  it('gives the room back once the player leaves', () => {
    const left = apply(content, talkingInPub(), { type: 'leave' });
    expect(left.state.talking).toBeUndefined();
    expect(left.events).toEqual([]);
    const { state, events } = play(left.state, [activate('busker')]);
    expect(events).toContainEqual({ type: 'said', line: 'Evening.', by: 'busker' });
    expect(state.talking).toBeUndefined();
  });

  // Play-test 2026-12-12: "Hello, Edgar. Nice to see you again." on the first talk. Talking
  // counts from its start (talked conditions); meeting only once the talk is over.
  it('has met the character only once the first conversation is over', () => {
    const talking = talkingInPub();
    expect(talking.met.bartender).toEqual({ how: 'talked', room: 'pub' });
    expect(gameFacts(content, talking).talked).toContain('bartender');
    expect(gameFacts(content, talking).met).not.toContain('bartender');
    const left = apply(content, talking, { type: 'leave' }).state;
    expect(left.met.bartender).toEqual({ how: 'talked', room: 'pub', parted: true });
    expect(gameFacts(content, left).met).toContain('bartender');
  });

  it('leaving with no conversation open changes nothing', () => {
    const inPub = play(start(), [activate('door')]).state;
    const { state, events } = apply(content, inPub, { type: 'leave' });
    expect(state).toBe(inPub);
    expect(events).toEqual([]);
  });

  it('ends the conversation when the room changes', () => {
    const given = editedRoom('pub', (room: any) =>
      room.hotspots
        .find((h: { id: string }) => h.id === 'bartender')
        .interactions.unshift({ verb: 'talk', effects: [{ talk: 'bartender' }, { goTo: 'street' }] }),
    );
    const inPub = play(newGame(given), [activate('door')], given).state;
    const { state } = play(inPub, [activate('bartender')], given);
    expect(state.room).toBe('street');
    expect(state.talking).toBeUndefined();
  });
});

describe('stats and acts', () => {
  const inPub = (given = content) => play(newGame(given), [activate('door')], given).state;
  /** The fixture content, with the bar running `effects` when looked at, while `when` holds. */
  const barDoes = (effects: unknown[], when?: unknown[]) =>
    editedRoom('pub', (room) =>
      room.hotspots
        .find((h: { id: string }) => h.id === 'bar')
        .interactions.unshift({ verb: 'look', ...(when && { when }), effects }),
    );

  it('changes a stat by any amount', () => {
    const given = barDoes([{ changeStat: 'skill', by: -3 }]);
    const { state, events } = play(inPub(given), [activate('bar')], given);
    expect(state.stats).toEqual({ fame: 0, skill: -2 });
    expect(events.slice(-2)).toEqual([{ type: 'statChanged', stat: 'skill', value: -2 }, { type: 'saved' }]);
  });

  it("reaches only the current act's goals, once", () => {
    const given = barDoes([{ reachGoal: 'gig' }, { reachGoal: 'guitar' }, { reachGoal: 'guitar' }]);
    const { state, events } = play(inPub(given), [activate('bar')], given);
    expect(state.goals).toEqual(['guitar']);
    expect(events.slice(-2)).toEqual([{ type: 'goalReached', goal: 'guitar' }, { type: 'saved' }]);
  });

  it("starts the next act once all the act's goals are reached, and runs the effects after in it", () => {
    const given = barDoes([{ reachGoal: 'job' }, { reachGoal: 'guitar' }, { reachGoal: 'gig' }]);
    const { state, events } = play(inPub(given), [activate('bar')], given);
    expect(state).toMatchObject({ act: 'band', goals: [] });
    expect(events.slice(-6)).toEqual([
      { type: 'goalReached', goal: 'job' },
      { type: 'goalReached', goal: 'guitar' },
      { type: 'actStarted', act: 'two' },
      { type: 'goalReached', goal: 'gig' },
      { type: 'actStarted', act: 'band' },
      { type: 'saved' },
    ]);
  });

  it('chooses the next act from the stats', () => {
    const given = barDoes([{ reachGoal: 'gig' }]);
    const inActTwo = { ...inPub(given), act: 'two' };
    const famous = play({ ...inActTwo, stats: { fame: 100, skill: 1 } }, [activate('bar')], given);
    expect(famous.state).toMatchObject({ act: 'star', goals: [] });
    expect(famous.events).toContainEqual({ type: 'actStarted', act: 'star' });
    expect(play({ ...inActTwo, stats: { fame: 99, skill: 50 } }, [activate('bar')], given).state.act).toBe('band');
  });

  it('stays in a final act once its goals are reached', () => {
    const given = barDoes([{ reachGoal: 'headline' }]);
    const done = play({ ...inPub(given), act: 'star' }, [activate('bar')], given).state;
    expect(done).toMatchObject({ act: 'star', goals: ['headline'] });
  });

  it('gates interactions on stats, the act and its goals', () => {
    const given = barDoes(
      [{ say: 'Regular.' }],
      [{ stat: 'fame', atLeast: 10 }, { act: 'one' }, { goal: 'job' }],
    );
    const said = (state: GameState) => play(state, [activate('bar')], given).state.saying?.line;
    const pub = inPub(given);
    expect(said(pub)).toBe('A bar.');
    expect(said({ ...pub, stats: { fame: 10, skill: 1 } })).toBe('A bar.');
    expect(said({ ...pub, stats: { fame: 10, skill: 1 }, goals: ['job'] })).toBe('Regular.');
    expect(said({ ...pub, stats: { fame: 10, skill: 1 }, goals: ['job'], act: 'two' })).toBe('A bar.');
  });
});

describe('interactions as data', () => {
  const inPub = (given = content) => play(newGame(given), [activate('door')], given).state;
  const bartender = (room: any) => room.hotspots.find((h: { id: string }) => h.id === 'bartender');

  it('plays a puzzle step added to the content, with no code change', () => {
    const line = 'I show the bartender my broken guitar. She winces.';
    const given = editedRoom('pub', (room) =>
      bartender(room).interactions.push({
        verb: 'use',
        item: 'guitar',
        effects: [{ say: line }, { set: 'showed-guitar', to: true }],
      }),
    );
    const { state, events } = play(inPub(given), [select('guitar'), activate('bartender')], given);
    expect(state.flags).toEqual({ 'showed-guitar': true });
    expect(state.inventory.carried).toEqual(['guitar']);
    expect(events.slice(-2)).toEqual([{ type: 'said', line, by: 'player' }, { type: 'saved' }]);
  });

  it('runs the first interaction whose conditions hold', () => {
    const given = editedRoom('pub', (room) =>
      bartender(room).interactions.unshift(
        { verb: 'talk', when: [{ flag: 'served' }], effects: [{ say: 'Already served.' }] },
        { verb: 'talk', when: [{ not: { has: 'guitar' } }], effects: [{ say: 'No guitar?' }] },
        { verb: 'use', item: 'guitar', when: [{ flag: 'served', is: false }], effects: [{ set: 'served', to: true }] },
      ),
    );
    let { state, events } = play(inPub(given), [activate('bartender')], given);
    expect(events).toContainEqual({ type: 'conversationStarted', character: 'bartender' });
    // No use takes the guitar: the bartender's chat opens on it (dialogue spec, "Showing a character an item").
    ({ state, events } = play(state, [{ type: 'leave' }, select('guitar'), activate('bartender')], given));
    expect(events).toContainEqual({ type: 'conversationStarted', character: 'bartender', item: 'guitar' });
    ({ state } = play(state, [{ type: 'leave' }], given));
    state = { ...state, flags: { served: false } };
    ({ state } = play(state, [select('guitar'), activate('bartender'), activate('bartender')], given));
    expect(state.flags).toEqual({ served: true });
    expect(state.saying?.line).toBe('Already served.');
  });

  it('gives and takes items', () => {
    const given = editedRoom('pub', (room) =>
      bartender(room).interactions.unshift({ verb: 'talk', effects: [{ give: 'flyer' }, { take: 'guitar' }] }),
    );
    const { state, events } = play(inPub(given), [activate('bartender')], given);
    expect(state.inventory).toEqual({ carried: ['flyer'], pickedUp: [] });
    expect(events.slice(-3)).toEqual([
      { type: 'itemAdded', item: 'flyer' },
      { type: 'itemRemoved', item: 'guitar' },
      { type: 'saved' },
    ]);
    expect(play(state, [activate('bartender')], given).events.slice(-1)).toEqual([{ type: 'saved' }]);
  });

  it('picks up an item the player already carries without carrying it twice', () => {
    const given = editedRoom('pub', (room) =>
      bartender(room).interactions.unshift({ verb: 'talk', effects: [{ give: 'flyer' }, { pickUp: 'flyer' }] }),
    );
    const once = play(inPub(given), [activate('bartender')], given).state;
    expect(once.inventory).toEqual({ carried: ['guitar', 'flyer'], pickedUp: ['flyer'] });
    const { state, events } = play(once, [activate('bartender')], given);
    expect(state.inventory).toEqual(once.inventory);
    expect(events.slice(-2)).toEqual([{ type: 'pickedUp', item: 'flyer', hotspot: 'bartender' }, { type: 'saved' }]);
  });

  it('gathers dream material only once', () => {
    const given = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions[0].effects.push({ gather: 'open-mic' });
    });
    const once = play(newGame(given), [activate('sign')], given).state;
    expect(once.journey.gathered).toEqual(['open-mic']);
    const { state, events } = play(once, [activate('sign')], given);
    expect(state.journey.gathered).toEqual(['open-mic']);
    expect(events).not.toContainEqual({ type: 'gathered', material: 'open-mic' });
  });

  it("shows and hides the room's hotspots as their conditions change", () => {
    const given = editedRoom('pub', (room) => {
      bartender(room).presentWhen = [{ flag: 'open' }];
      room.hotspots.find((h: { id: string }) => h.id === 'bar').interactions.unshift(
        { verb: 'look', when: [{ flag: 'open' }], effects: [{ set: 'open', to: false }] },
        { verb: 'look', effects: [{ set: 'open', to: true }] },
      );
    });
    const closed = inPub(given);
    expect(apply(given, closed, activate('bartender'))).toEqual({ state: closed, events: [] });
    const opened = play(closed, [activate('bar')], given);
    expect(opened.events.slice(-2)).toEqual([{ type: 'hotspotShown', hotspot: 'bartender' }, { type: 'saved' }]);
    const closedAgain = play(opened.state, [activate('bar')], given);
    expect(closedAgain.events.slice(-2)).toEqual([{ type: 'hotspotHidden', hotspot: 'bartender' }, { type: 'saved' }]);
  });

  it('does nothing when no interaction holds', () => {
    const given = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions[0].when = [{ has: 'flyer' }];
    });
    const walked = apply(given, newGame(given), activate('sign'));
    const { state, events } = walkOn(walked, given);
    expect(state.saying).toBeNull();
    // He turns to it, and nothing else.
    expect(events.slice(-2)).toEqual([{ type: 'arrived' }, { type: 'turned', hotspot: 'sign' }]);
  });
});

describe('enterWorld', () => {
  it('enters a world at its start the first time, and comes back to the spot the player left', () => {
    const walked = play(start(), [{ type: 'walk', to: { x: 250, y: 580 } }]).state;
    const dream = play(walked, [enterWorld('dream')]);
    expect(dream.state.room).toBe('dream');
    expect(dream.state.at).toEqual({ x: 600, y: 550 });
    expect(dream.events).toEqual([
      { type: 'roomChanged', room: 'dream', at: { x: 600, y: 550 } },
      { type: 'worldChanged', world: 'dream' },
      { type: 'saved' },
    ]);
    const moved = play(dream.state, [{ type: 'walk', to: { x: 900, y: 520 } }]).state;
    const back = play(moved, [enterWorld('street')]).state;
    expect(back.room).toBe('street');
    expect(back.at).toEqual({ x: 250, y: 580 });
    const again = play(back, [enterWorld('dream')]).state;
    expect(again.at).toEqual({ x: 900, y: 520 });
  });

  it('ends the selection and speech', () => {
    const talking = play(start(), [activate('sign'), select('guitar')]).state;
    expect(talking.saying).not.toBeNull();
    const { state, events } = apply(content, talking, enterWorld('dream'));
    expect(state).toMatchObject({ room: 'dream', selected: null, saying: null });
    expect(events.slice(0, 2)).toEqual([{ type: 'selected', item: null }, { type: 'hushed' }]);
  });

  it("can't enter a locked world, an unknown one, or the one the player is in", () => {
    const state = start();
    for (const world of ['online', 'nowhere', 'street']) {
      expect(apply(content, state, enterWorld(world))).toEqual({ state, events: [] });
    }
  });

  describe('a locked world with unlock conditions', () => {
    const both = edited({
      worlds: (file) => {
        Object.assign(file.worlds[2], { locked: 'Not dreaming yet.', unlockWhen: [{ flag: 'dreaming' }] });
      },
      'rooms/street': (room) => {
        const sign = room.hotspots.find((h: { id: string }) => h.id === 'sign');
        sign.interactions[0].effects.push({ set: 'dreaming', to: true });
      },
    });

    it("can't be entered until they hold, and unlocks once, as they come to hold", () => {
      expect(apply(both, start(), enterWorld('dream'))).toEqual({ state: start(), events: [] });
      const { state, events } = play(newGame(both), [activate('sign')], both);
      expect(events.filter((e) => e.type === 'worldUnlocked')).toEqual([{ type: 'worldUnlocked', world: 'dream' }]);
      expect(events.slice(-2)).toEqual([{ type: 'worldUnlocked', world: 'dream' }, { type: 'saved' }]);
      const again = play(state, [activate('sign')], both);
      expect(again.events).not.toContainEqual({ type: 'worldUnlocked', world: 'dream' });
      expect(play(state, [enterWorld('dream')], both).state.room).toBe('dream');
    });

    it('a locked world without them never unlocks', () => {
      const { state, events } = play(newGame(both), [activate('sign')], both);
      expect(events).not.toContainEqual({ type: 'worldUnlocked', world: 'online' });
      expect(apply(both, state, enterWorld('online'))).toEqual({ state, events: [] });
    });
  });
});

describe('dream material', () => {
  it('is gathered by doing the hotspot that gives it, and shows the dream hotspot shown with it', () => {
    const first = play(start(), [enterWorld('dream')]).state;
    expect(apply(content, first, activate('flyer'))).toEqual({ state: first, events: [] });
    expect(apply(content, start(), activate('echo')).events).toEqual([]);
    const { state, events } = play(start(), [activate('flyer'), enterWorld('dream')]);
    expect(events).toContainEqual({ type: 'gathered', material: 'open-mic' });
    expect(events).toContainEqual({ type: 'hotspotShown', hotspot: 'echo' });
    expect(state.journey.gathered).toEqual(['open-mic']);
    expect(play(state, [activate('flyer')]).state.saying?.line).toBe('Open mic.');
  });
});

describe('apply', () => {
  const states = [
    start(),
    play(start(), [activate('flyer'), activate('door'), select('flyer')]).state,
    play(start(), [enterWorld('dream')]).state,
  ];
  const commands: Command[] = [
    { type: 'walk', to: { x: 2000, y: 0 } },
    activate('door'),
    activate('bar'),
    activate('bartender'),
    activate('flyer'),
    { type: 'trigger', character: 'bartender', trigger: 'job' },
    select('guitar'),
    select(null),
    { type: 'combine', item: 'flyer', on: 'guitar' },
    enterWorld('dream'),
    enterWorld('street'),
    tick(),
  ];

  it('is deterministic and never mutates its inputs', () => {
    for (const initial of states) {
      for (const command of commands) {
        const state = deepFreeze(structuredClone(initial));
        const frozenContent = deepFreeze(structuredClone(content));
        let first = apply(frozenContent, state, deepFreeze({ ...command }));
        expect(apply(frozenContent, state, command)).toEqual(first);
        while (first.state.walk !== null) {
          const walking = deepFreeze(first.state);
          first = apply(frozenContent, walking, tick());
          expect(apply(frozenContent, walking, tick())).toEqual(first);
        }
        expect(state).toEqual(initial);
      }
    }
  });
});

describe('moves', () => {
  const begin: Command = { type: 'begin' };
  const drive = (effects: unknown[]) =>
    editedRoom('street', (room) => {
      room.onStart = [{ effects }];
    });

  it('sends an object in from off-screen, keeps where it ends up, and waits for it before the next effect', () => {
    const given = drive([{ move: 'flyer', from: { x: -400, y: 520 }, to: { x: 200, y: 520 } }, { set: 'there', to: true }]);
    const { state, events } = apply(given, newGame(given), begin);
    const ms = (600 / GLIDE_SPEED) * 1000;
    expect(events[0]).toEqual({ type: 'entityMoved', hotspot: 'flyer', from: { x: -400, y: 520 }, to: { x: 200, y: 520 }, ms });
    expect(state.placed).toEqual({ 'street/flyer': { x: 200, y: 520 } });
    expect(state.cue).toEqual({ ms, effects: [{ set: 'there', to: true }], hotspot: null });
    expect(apply(given, state, tick(ms)).state.flags).toEqual({ there: true });
    // Skipped, it is there at once (the renderer is told to hurry it) and what waited for it goes on.
    const skipped = apply(given, state, { type: 'skip' });
    expect(skipped.events[0]).toEqual({ type: 'skipped', hurried: true });
    expect(skipped.state).toMatchObject({ cue: null, flags: { there: true }, placed: { 'street/flyer': { x: 200, y: 520 } } });
  });

  it('moves on from where the last move left it, off-screen too', () => {
    const given = drive([
      { move: 'flyer', to: { x: 300, y: 520 } },
      { move: 'flyer', to: { x: 1700, y: 520 } },
    ]);
    let step = apply(given, newGame(given), begin);
    expect(step.events[0]).toMatchObject({ from: { x: 200, y: 520 }, to: { x: 300, y: 520 } });
    step = apply(given, step.state, tick(step.state.cue!.ms));
    expect(step.events[0]).toMatchObject({ type: 'entityMoved', from: { x: 300, y: 520 }, to: { x: 1700, y: 520 } });
    expect(step.state.placed['street/flyer']).toEqual({ x: 1700, y: 520 });
  });

  it('walks a character at walking pace', () => {
    const given = editedRoom('pub', (room) => {
      room.onStart = [{ effects: [{ move: 'bartender', to: { x: 1020, y: 520 } }] }];
    });
    const { events } = apply(given, { ...newGame(given), room: 'pub' }, begin);
    expect(events[0]).toMatchObject({ type: 'entityMoved', hotspot: 'bartender', ms: (320 / WALK_SPEED) * 1000 });
  });

  // Scenes spec, "Running in a cutscene": a character's move with run runs there in half the time.
  it('The bartender runs out to stop him', () => {
    const given = editedRoom('pub', (room) => {
      room.onStart = [{ effects: [{ move: 'bartender', to: { x: 1020, y: 520 }, run: true }] }];
    });
    const { events } = apply(given, { ...newGame(given), room: 'pub' }, begin);
    expect(events[0]).toMatchObject({ type: 'entityMoved', hotspot: 'bartender', run: true, ms: (320 / WALK_SPEED / 2) * 1000 });
  });

  it('walks the player there, the next effect waiting as long', () => {
    const given = drive([{ move: 'player', to: { x: 420, y: 550 } }, { say: 'Here.' }]);
    const at = newGame(given).at;
    const { state } = apply(given, newGame(given), begin);
    expect(state.walk).toEqual({ target: { x: 420, y: 550 }, then: null });
    expect(state.cue?.ms).toBeCloseTo((Math.hypot(420 - at.x, 550 - at.y) / WALK_SPEED) * 1000);
  });

  it('hides the player, ignores their clicks, and shows them again where the cutscene says', () => {
    const given = drive([
      { hide: 'player' },
      { move: 'flyer', to: { x: 300, y: 520 } },
      { show: 'player', at: { x: 420, y: 550 } },
    ]);
    let step = apply(given, newGame(given), begin);
    expect(step.events[0]).toEqual({ type: 'playerHidden' });
    expect(step.state.hidden).toBe(true);
    const hidden = { ...step.state, cue: null };
    expect(apply(given, hidden, { type: 'walk', to: { x: 600, y: 560 } }).state).toEqual(hidden);
    step = apply(given, step.state, tick(step.state.cue!.ms));
    expect(step.events.slice(0, 2)).toEqual([{ type: 'moved', at: { x: 420, y: 550 } }, { type: 'playerShown' }]);
    expect(step.state).toMatchObject({ hidden: false, at: { x: 420, y: 550 } });
  });

  it('knows the first room is drawn without the player when its cutscene hides them first', () => {
    const hides = drive([{ set: 'x', to: true }, { hide: 'player' }, { show: 'player' }]);
    expect(hiddenOnBegin(hides, newGame(hides))).toBe(true);
    const saysFirst = drive([{ say: 'Hi.' }, { hide: 'player' }, { show: 'player' }]);
    expect(hiddenOnBegin(saysFirst, newGame(saysFirst))).toBe(false);
  });

  it('begins with the cutscene it is told to, whatever its conditions (a Play from Annie)', () => {
    const given = editedRoom('street', (room) => {
      room.onStart = [
        { effects: [{ set: 'first', to: true }] },
        { when: [{ flag: 'never' }], effects: [{ hide: 'player' }, { set: 'second', to: true }, { show: 'player' }] },
      ];
    });
    expect(apply(given, newGame(given), begin).state.flags).toEqual({ first: true });
    expect(apply(given, newGame(given), { type: 'begin', reaction: 1 }).state.flags).toEqual({ second: true });
    expect(hiddenOnBegin(given, newGame(given))).toBe(false);
    expect(hiddenOnBegin(given, newGame(given), 1)).toBe(true);
    const talking = apply(given, newGame(given), { type: 'begin', talk: 'bartender' as CharacterId });
    expect(talking.state.flags).toEqual({});
    expect(talking.events).toContainEqual({ type: 'conversationStarted', character: 'bartender' });
  });

  it("moves nothing for a hotspot the room does not have, from a character's trigger", () => {
    const given = edited({
      characters: (file) => {
        file.characters[0].triggers = [
          { id: 'mv', condition: 'done', onFire: [{ effects: [{ move: 'flyer', to: { x: 1, y: 1 } }, { set: 'after', to: true }] }] },
        ];
      },
    });
    const { state, events } = apply(given, { ...newGame(given), room: 'pub', talking: 'bartender' }, {
      type: 'trigger',
      character: 'bartender',
      trigger: 'mv',
    });
    expect(events.some((e) => e.type === 'entityMoved')).toBe(false);
    expect(state.flags).toEqual({ after: true });
  });
});

describe('goal trees', () => {
  /** A hidden goal in act one, the first two levels hidden, with a goal that shows with its parent. */
  const star = {
    id: 'star',
    name: 'Become a star',
    hidden: true,
    goals: [
      {
        id: 'crows',
        name: 'Win the crows',
        hidden: true,
        goals: [
          { id: 'crow-1', name: 'The first crow', hidden: true },
          { id: 'crow-2', name: 'The second crow', hidden: true },
        ],
      },
      { id: 'stage', name: 'Find the stage' },
    ],
  };
  /** The fixture content with `star` in act one, and the bar running `effects` when looked at, while `when` holds. */
  const given = (effects: unknown[], when?: unknown[], more: Record<string, (file: any) => void> = {}) =>
    edited({
      acts: (file) => file.acts[0].goals.push(structuredClone(star)),
      'rooms/pub': (room) =>
        room.hotspots
          .find((h: { id: string }) => h.id === 'bar')
          .interactions.unshift({ verb: 'look', ...(when && { when }), effects }),
      ...more,
    });
  const inPub = (state: Partial<GameState> = {}, at = content): GameState => ({
    ...newGame(at),
    room: 'pub',
    at: { x: 800, y: 550 },
    ...state,
  });
  const look = (effects: unknown[], state: Partial<GameState> = {}) => {
    const c = given(effects);
    return play(inPub(state, c), [activate('bar')], c);
  };
  const goalEvents = (events: GameEvent[]) =>
    events.filter((e) => e.type === 'goalAdded' || e.type === 'goalReached' || e.type === 'actStarted');

  // Requirement: Goals as a tree (progress spec). An added goal shows with its hidden parents, once.
  it('Adding a hidden goal', () => {
    const { state, events } = look([{ addGoal: 'crow-1' }, { addGoal: 'crow-1' }]);
    expect(state.addedGoals).toEqual(['star', 'crows', 'crow-1']);
    expect(state.goals).toEqual([]);
    expect(goalEvents(events)).toEqual([{ type: 'goalAdded', goal: 'crow-1' }]);
  });

  // Requirement: Goals as a tree (progress spec). A goal reached opens the goals it names.
  it('Reaching a goal that opens others', () => {
    const c = given([{ reachGoal: 'crow-1' }], undefined, {
      acts: (file) => {
        const tree = structuredClone(star);
        (tree.goals[0]!.goals![0] as { opens?: string[] }).opens = ['crow-2'];
        file.acts[0].goals.push(tree);
      },
    });
    const { state, events } = play(inPub({}, c), [activate('bar')], c);
    expect(state.goals).toEqual(['crow-1']);
    expect(state.addedGoals).toEqual(['star', 'crows', 'crow-1', 'crow-2']);
    expect(goalEvents(events)).toEqual([
      { type: 'goalReached', goal: 'crow-1' },
      { type: 'goalAdded', goal: 'crow-2' },
    ]);
  });

  it('adds nothing for a goal already shown or of another act', () => {
    const effects = [{ addGoal: 'guitar' }, { addGoal: 'stage' }, { addGoal: 'gig' }];
    const { state, events } = look(effects, { addedGoals: ['star'] });
    expect(state.addedGoals).toEqual(['star']);
    expect(goalEvents(events)).toEqual([]);
  });

  // Requirement: Goals as a tree. A hidden goal reached is added at the same moment, ticked.
  it('Reaching a hidden goal', () => {
    const { state, events } = look([{ reachGoal: 'crow-2' }]);
    expect(state.goals).toEqual(['crow-2']);
    expect(state.addedGoals).toEqual(['star', 'crows', 'crow-2']);
    expect(goalEvents(events)).toEqual([{ type: 'goalReached', goal: 'crow-2' }]);
  });

  // Requirement: Goals as a tree. A parent is reached with its last child, hidden children included.
  it('A parent reached by its last child', () => {
    const first = look([{ reachGoal: 'crow-1' }]);
    expect(first.state.goals).toEqual(['crow-1']);
    expect(first.state.addedGoals).not.toContain('crow-2');
    const { state, events } = look([{ reachGoal: 'crow-2' }], first.state);
    expect(state.goals).toEqual(['crow-1', 'crow-2', 'crows']);
    expect(goalEvents(events)).toEqual([
      { type: 'goalReached', goal: 'crow-2' },
      { type: 'goalReached', goal: 'crows', completedBy: 'crow-2' },
    ]);
  });

  it('reaches a parent aimed at, leaving its children as they are', () => {
    const { state, events } = look([{ reachGoal: 'crows' }]);
    expect(state.goals).toEqual(['crows']);
    expect(goalEvents(events)).toEqual([{ type: 'goalReached', goal: 'crows' }]);
  });

  // Requirement: Goals as a tree. A chain is reached child first, upward; the effects after it
  // and the next act come after.
  it('A chain of parents', () => {
    const c = given([], undefined, {
      characters: (file) =>
        (file.characters[0].triggers = [
          {
            id: 'crow',
            condition: 'agreed',
            onFire: [{ effects: [{ reachGoal: 'crow-2' }, { say: 'Showtime.' }] }],
          },
        ]),
    });
    const before = inPub(
      { goals: ['guitar', 'job', 'crow-1', 'stage'], addedGoals: ['star', 'crows', 'crow-1'], talking: 'bartender' },
      c,
    );
    const { state, events } = apply(c, before, { type: 'trigger', character: 'bartender', trigger: 'crow' });
    expect(state).toMatchObject({ act: 'two', goals: [], addedGoals: [] });
    expect(events).toEqual([
      { type: 'triggerFired', character: 'bartender', trigger: 'crow' },
      { type: 'goalReached', goal: 'crow-2' },
      { type: 'goalReached', goal: 'crows', completedBy: 'crow-2' },
      { type: 'goalReached', goal: 'star', completedBy: 'crows' },
      { type: 'actStarted', act: 'two' },
      { type: 'said', line: 'Showtime.', by: 'player' },
      { type: 'saved' },
    ]);
  });

  // Requirement: Goals as a tree. `shown` holds once a goal and the goals above it show, or it is
  // reached; `not: shown` until then.
  it('A condition on a shown goal', () => {
    const said = (goal: string, state: Partial<GameState>) => {
      const c = given([{ say: 'Shown.' }], [{ shown: goal }]);
      const shown = play(inPub(state, c), [activate('bar')], c).state.saying?.line;
      const notShown = given([{ say: 'Not yet.' }], [{ not: { shown: goal } }]);
      const hidden = play(inPub(state, notShown), [activate('bar')], notShown).state.saying?.line;
      return [shown, hidden];
    };
    expect(said('guitar', {})).toEqual(['Shown.', 'A bar.']);
    expect(said('stage', {})).toEqual(['A bar.', 'Not yet.']);
    expect(said('stage', { addedGoals: ['star'] })).toEqual(['Shown.', 'A bar.']);
    expect(said('crows', { addedGoals: ['star'] })).toEqual(['A bar.', 'Not yet.']);
    expect(said('crows', { goals: ['crows'] })).toEqual(['Shown.', 'A bar.']);
    expect(said('gig', {})).toEqual(['A bar.', 'Not yet.']);
  });

  // Requirement: What reaching a goal does (progress spec). Written once on the goal, it runs
  // however the goal is reached: here the parent `crows`, reached by its last child.
  describe('a goal\'s onReach', () => {
    /** `star` with `onReach` on its goal `id`, the bar running `effects` when looked at. */
    const hooked = (id: string, onReach: unknown[], effects: unknown[] = [], more: Record<string, (file: any) => void> = {}) =>
      given(effects, undefined, {
        acts: (file) => {
          const tree = structuredClone(star) as any;
          const find = (goals: any[]): any => goals.map((g) => (g.id === id ? g : find(g.goals ?? []))).find(Boolean);
          find([tree]).onReach = onReach;
          file.acts[0].goals.push(tree);
        },
        ...more,
      });
    const lines = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    /** Applies each command, ticking after each until the player stands still and no wait is left. */
    const played = (state: GameState, commands: readonly Command[], c: Content): Step => {
      let step: Step = { state, events: [] };
      for (const command of commands) {
        let next = apply(c, step.state, command);
        const events = [...step.events, ...next.events];
        while (next.state.walk || next.state.cue) {
          next = apply(c, next.state, tick());
          events.push(...next.events);
        }
        step = { state: next.state, events };
      }
      return step;
    };
    const both = [{ when: [{ act: 'one' }], effects: [{ say: 'Both crows agree.' }, { set: 'agreed', to: true }] }];

    it('runs once its goal is reached by its last child, right after the effect that reached it', () => {
      const c = hooked('crows', both, [{ say: 'Caw.' }, { reachGoal: 'crow-2' }, { say: 'After.' }]);
      const { state, events } = played(inPub({ goals: ['crow-1'], addedGoals: ['star', 'crows', 'crow-1'] }, c), [activate('bar')], c);
      expect(lines(events)).toEqual(['Caw.', 'Both crows agree.', 'After.']);
      expect(state.flags['agreed']).toBe(true);
      const reached = events.findIndex((e) => e.type === 'goalReached' && e.goal === 'crows');
      const agreed = events.findIndex((e) => e.type === 'said' && e.line === 'Both crows agree.');
      expect(reached).toBeGreaterThan(-1);
      expect(agreed).toBeGreaterThan(reached);
    });

    it('holds up the line before it and each of its own, so none is covered at once', () => {
      const c = hooked('crows', both, [{ say: 'Caw.' }, { reachGoal: 'crow-2' }]);
      const step = apply(c, inPub({ goals: ['crow-1'], addedGoals: ['star', 'crows', 'crow-1'], at: { x: 800, y: 550 } }, c), activate('bar'));
      const arrived = walkOn(step, c);
      // "Caw." is up and held; the goal's line waits for it.
      expect(arrived.state.saying?.line).toBe('Caw.');
      expect(arrived.state.cue).toMatchObject({ ms: speechMs('Caw.'), line: true });
      const said = apply(c, arrived.state, tick(speechMs('Caw.')));
      expect(said.state.saying?.line).toBe('Both crows agree.');
      expect(said.state.cue).toMatchObject({ ms: speechMs('Both crows agree.'), line: true });
    });

    it('does not run when its goal is reached before, or for a goal of another act', () => {
      const c = hooked('crows', both, [{ reachGoal: 'crow-2' }]);
      const { events } = played(inPub({ goals: ['crow-1', 'crow-2', 'crows'], addedGoals: ['star', 'crows'] }, c), [activate('bar')], c);
      expect(lines(events)).toEqual([]);
    });

    it('runs the first reaction whose conditions hold as the goal is reached, before the next act starts', () => {
      const c = hooked('star', [
        { when: [{ act: 'two' }], effects: [{ say: 'Wrong act.' }] },
        { when: [{ act: 'one' }, { goal: 'star' }], effects: [{ say: 'A star!' }] },
      ], [], {
        characters: (file) =>
          (file.characters[0].triggers = [
            {
              id: 'crow',
              condition: 'agreed',
              onFire: [{ effects: [{ reachGoal: 'crow-2' }] }],
            },
          ]),
      });
      const before = inPub(
        { goals: ['guitar', 'job', 'crow-1', 'stage'], addedGoals: ['star', 'crows', 'crow-1'], talking: 'bartender' },
        c,
      );
      const { state, events } = played(before, [{ type: 'trigger', character: 'bartender', trigger: 'crow' }], c);
      // The act ends with the chain; the goal's effects run after, in the act that started.
      expect(state.act).toBe('two');
      expect(lines(events)).toEqual(['A star!']);
      expect(events.findIndex((e) => e.type === 'actStarted')).toBeLessThan(events.findIndex((e) => e.type === 'said'));
    });

    it('runs for a goal reached by name, and for each goal of a chain, child first', () => {
      const c = given([{ reachGoal: 'crow-2' }], undefined, {
        acts: (file) => {
          const tree = structuredClone(star) as any;
          tree.goals[0].goals[1].onReach = [{ effects: [{ set: 'second', to: true }, { say: 'The second crow.' }] }];
          tree.goals[0].onReach = [{ effects: [{ say: 'Both crows.' }] }];
          file.acts[0].goals.push(tree);
        },
      });
      const { state, events } = played(inPub({ goals: ['crow-1'], addedGoals: ['star', 'crows', 'crow-1'] }, c), [activate('bar')], c);
      expect(lines(events)).toEqual(['The second crow.', 'Both crows.']);
      expect(state.flags['second']).toBe(true);
    });

    it('may take the player to another room, which ends the conversation that reached it', () => {
      const c = hooked('crows', [{ effects: [{ say: 'Downstairs!' }, { goTo: 'street' }] }], [], {
        characters: (file) =>
          (file.characters[0].triggers = [
            { id: 'crow', condition: 'agreed', onFire: [{ effects: [{ reachGoal: 'crow-2' }] }] },
          ]),
      });
      const talking = inPub({ goals: ['crow-1'], addedGoals: ['star', 'crows', 'crow-1'], talking: 'bartender' as CharacterId }, c);
      const { state, events } = played(talking, [{ type: 'trigger', character: 'bartender', trigger: 'crow' }], c);
      expect(lines(events)).toEqual(['Downstairs!']);
      expect(state.room).toBe('street');
      expect(state.talking).toBeUndefined();
    });

    it('refuses a trigger or an offer in the conversation while its lines are held up', () => {
      const c = hooked('crows', both, [], {
        characters: (file) => {
          file.characters[0].triggers = [
            { id: 'second', condition: 'the second crow agrees', onFire: [{ effects: [{ reachGoal: 'crow-2' }] }] },
            { id: 'more', condition: 'anything else', onFire: [{ effects: [{ set: 'more', to: true }] }] },
            { id: 'gift', condition: 'a gift', onFire: [{ effects: [{ give: 'flyer' }] }] },
          ];
        },
      });
      const talking = inPub({ goals: ['crow-1'], addedGoals: ['star', 'crows', 'crow-1'], talking: 'bartender' as CharacterId }, c);
      const fired = apply(c, talking, { type: 'trigger', character: 'bartender', trigger: 'second' });
      expect(fired.state.cue).not.toBeNull();
      expect(apply(c, fired.state, { type: 'trigger', character: 'bartender', trigger: 'more' }).state).toBe(fired.state);
      // Nor an offer picked in the panel meanwhile (PR 284's "Ask for").
      expect(apply(c, fired.state, { type: 'offer', character: 'bartender', trigger: 'gift' }).state).toBe(fired.state);
      const done = played(fired.state, [tick()], c);
      expect(apply(c, done.state, { type: 'trigger', character: 'bartender', trigger: 'more' }).state.flags['more']).toBe(true);
    });
  });

});
