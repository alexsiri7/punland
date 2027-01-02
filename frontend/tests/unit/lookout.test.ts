// @vitest-environment node
import { describe, expect, it } from 'vitest';
import {
  type CharacterId,
  type Content,
  createLookout,
  type GameState,
  isCopInWindow,
  isTownClockPaused,
  LOOKOUT_ALLEY_ENTRY_Z,
  LOOKOUT_ALLEY_EXIT,
  LOOKOUT_ALLEY_INSPECT,
  LOOKOUT_ALLEY_MOUTH,
  LOOKOUT_NEAR_M,
  LOOKOUT_ROUTES,
  newGame,
  type RoomId,
  statValue,
  stepLookout,
  triggerLookoutAlert,
} from '../../src/domain';
import { apply } from '../../src/rules';

function fixtureContent(): Content {
  const emptyRoom = (id: string, model: string) => ({
    id: id as RoomId,
    model,
    units: 'metres' as const,
    label: id,
    place: { verb: 'In', name: id },
    start: { x: 0, y: -1 },
    walkable: [
      { x: -4, y: -3 },
      { x: 4, y: -3 },
      { x: 4, y: 0 },
      { x: -4, y: 0 },
    ],
    hotspots: [],
  });
  return {
    title: 'Fixture',
    protagonist: { name: 'Paws', model: 'character/paws' },
    acts: [
      {
        id: '1',
        name: 'Act 1',
        goals: [],
        start: { room: 'alley' as RoomId, at: { x: 0, y: -1 }, items: [], flags: {} },
      },
    ],
    worlds: [{ id: 'street', label: 'Street' }],
    stats: [{ id: 'looks', label: 'Looks', start: 0 }],
    items: {},
    objects: {},
    characters: {
      'baa-nksy': {
        id: 'baa-nksy' as CharacterId,
        name: 'Baa-nksy',
        model: 'character/baa-nksy',
      },
    },
    rooms: {
      alley: {
        ...emptyRoom('alley', 'scene/alley'),
        hotspots: [
          {
            id: 'baa-nksy-act2',
            name: 'Baa-nksy',
            verb: 'Talk to',
            target: { entity: 'baa-nksy' as CharacterId, at: { x: 0.9, y: -2.25 } },
            walkTo: { x: 0.3, y: -1.35 },
            interactions: [
              {
                verb: 'talk',
                effects: [{ lookout: true }],
              },
            ],
          },
        ],
      },
      map: emptyRoom('map', 'scene/map'),
    },
    conversations: {},
    knowledge: {},
    questions: [],
    rankings: {},
    watches: [],
    start: { room: 'alley' as RoomId, at: { x: 0, y: -1 }, items: [], flags: {} },
  } as unknown as Content;
}

describe('lookout domain state machine', () => {
  it('cycles deterministically across all 3 patrol routes', () => {
    expect(LOOKOUT_ROUTES).toHaveLength(3);
    expect(createLookout(0).routeIndex).toBe(0);
    expect(createLookout(1).routeIndex).toBe(1);
    expect(createLookout(2).routeIndex).toBe(2);
    expect(createLookout(3).routeIndex).toBe(0);
    expect(createLookout(-1).routeIndex).toBe(2);
  });

  it('opens the window only on the committed approach leg within LOOKOUT_NEAR_M and outside the alley', () => {
    const start = createLookout(0);
    const route = LOOKOUT_ROUTES[0]!;
    expect(isCopInWindow(start)).toBe(false);

    const farOnApproach = {
      ...start,
      cop: {
        ...start.cop,
        leg: route.approachLeg,
        at: { x: LOOKOUT_ALLEY_MOUTH.x + LOOKOUT_NEAR_M + 0.1, y: LOOKOUT_ALLEY_MOUTH.y },
      },
    };
    expect(isCopInWindow(farOnApproach)).toBe(false);

    const inWindow = {
      ...start,
      cop: {
        ...start.cop,
        leg: route.approachLeg,
        at: { x: LOOKOUT_ALLEY_MOUTH.x + 0.4, y: LOOKOUT_ALLEY_MOUTH.y },
      },
    };
    expect(isCopInWindow(inWindow)).toBe(true);

    const insideAlley = {
      ...start,
      cop: {
        ...start.cop,
        leg: route.approachLeg + 1,
        at: { x: LOOKOUT_ALLEY_MOUTH.x, y: LOOKOUT_ALLEY_ENTRY_Z },
      },
    };
    expect(isCopInWindow(insideAlley)).toBe(false);
  });

  it('resolves too-early when alerted before the cop enters the window', () => {
    let lo = triggerLookoutAlert(createLookout(0));
    expect(lo.phase).toBe('alerted');
    expect(lo.outcome).toBe('too-early');
    expect(lo.baa.running).toBe(true);

    let finished: string | undefined;
    for (let i = 0; i < 60 && !finished; i++) {
      const res = stepLookout(lo, 100);
      lo = res.lookout;
      finished = res.finished;
    }
    expect(finished).toBe('too-early');
    expect(lo.baa.visible).toBe(false);
    expect(lo.callout?.text).toMatch(/close/i);
  });

  it('emits whistle and resolves too-late when the cop steps into the alley unwarned', () => {
    let lo = createLookout(0);
    let sawWhistle = false;
    let finished: string | undefined;
    for (let i = 0; i < 200 && !finished; i++) {
      const res = stepLookout(lo, 100);
      lo = res.lookout;
      if (res.sound === 'sfx/whistle') sawWhistle = true;
      if (res.finished) finished = res.finished;
    }
    expect(sawWhistle).toBe(true);
    expect(finished).toBe('too-late');
    expect(lo.phase).toBe('caught');
    expect(lo.cop.at.y).toBeCloseTo(LOOKOUT_ALLEY_INSPECT.y, 1);
  });

  it('has the cop inspect the empty alley and depart on a well-timed warning', () => {
    let lo = createLookout(0);
    let alerted = false;
    let finished: string | undefined;
    for (let i = 0; i < 250 && !finished; i++) {
      if (!alerted && isCopInWindow(lo)) {
        lo = triggerLookoutAlert(lo);
        expect(lo.outcome).toBe('success');
        alerted = true;
      }
      const res = stepLookout(lo, 100);
      lo = res.lookout;
      finished = res.finished;
    }
    expect(alerted).toBe(true);
    expect(finished).toBe('success');
    expect(lo.baa.visible).toBe(false);
    expect(lo.cop.at.x).toBeCloseTo(LOOKOUT_ALLEY_EXIT.x, 1);
  });
});

describe('lookout rules integration (fixture content)', () => {
  const content = fixtureContent();

  function runToSettled(state: GameState) {
    const events = [];
    for (let i = 0; (state.walk || state.cue) && i < 4000; i++) {
      const res = apply(content, state, { type: 'tick', dtMs: 50 });
      state = res.state;
      events.push(...res.events);
    }
    return { state, events };
  }

  it('pauses town clock, blocks room input, cancels cleanly, and rewards +250 looks on success', () => {
    const start = newGame(content);
    const act = apply(content, start, { type: 'activate', hotspot: 'baa-nksy-act2' });
    const opened = runToSettled(act.state);
    expect(opened.state.lookout).toBeDefined();
    expect(isTownClockPaused(opened.state)).toBe(true);

    const blocked = apply(content, opened.state, { type: 'walk', to: { x: 1, y: -1 } });
    expect(blocked.state).toBe(opened.state);
    expect(blocked.events).toEqual([]);

    const cancelled = apply(content, opened.state, { type: 'closeLookout' });
    expect(cancelled.state.lookout).toBeUndefined();
    expect(cancelled.events).toEqual([{ type: 'lookoutClosed', outcome: 'cancelled' }]);

    // Re-open, wait until cop is in window, trigger buzzer, and let it play out.
    let state = runToSettled(apply(content, start, { type: 'activate', hotspot: 'baa-nksy-act2' }).state).state;
    let buzzeled = false;
    let closedOutcome: string | undefined;
    for (let i = 0; i < 300 && state.lookout; i++) {
      if (!buzzeled && isCopInWindow(state.lookout)) {
        const res = apply(content, state, { type: 'lookoutAlert' });
        state = res.state;
        expect(res.events).toContainEqual({ type: 'sounded', sound: 'sfx/buzzer' });
        expect(res.events).toContainEqual({ type: 'lookoutAlerted', outcome: 'success' });
        buzzeled = true;
      }
      const res = apply(content, state, { type: 'tick', dtMs: 100 });
      state = res.state;
      for (const e of res.events) {
        if (e.type === 'lookoutClosed') closedOutcome = e.outcome;
      }
    }
    expect(buzzeled).toBe(true);
    expect(closedOutcome).toBe('success');
    const done = runToSettled(state).state;
    expect(done.flags['portrait-painted']).toBe(true);
    expect(done.flags['baanksy-mural']).toBe(true);
    expect(statValue(content, done, 'looks') - statValue(content, start, 'looks')).toBe(250);
  });
});
