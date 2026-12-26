import { describe, expect, it } from 'vitest';
import { GROUP_STAGGER_MS, type GroupVisit, type GroupVisitAction, stepGroupVisit, type VisitPhase } from '../../src/domain';

// Scenes spec, "Errands, queues and groups" (#583): a `visit.with` group comes, stays and leaves together.

const STAY_MS = 3000;
const AWAY_MS = 1000;

/** A group of three driven without a renderer: the test walks its members, as app/patrol.ts does. */
function group() {
  const phases: Record<string, VisitPhase> = { ann: 'away', ben: 'away', cat: 'away' };
  let clock = 0;
  let visit: GroupVisit = {
    phase: 'away', left: 100, stayMs: STAY_MS, awayMs: AWAY_MS, visitIndex: 0, chat: null, releaseAt: {},
  };
  return {
    phases,
    get visit() {
      return visit;
    },
    frame(dtMs: number, held = false): readonly GroupVisitAction[] {
      clock += dtMs;
      const members = Object.entries(phases).map(([hotspot, phase]) => ({ hotspot, phase }));
      const step = stepGroupVisit(visit, dtMs, { leader: 'ann', members, held, clock, seed: 7 });
      visit = step.visit;
      for (const action of step.actions) {
        if (action.type === 'release') phases[action.hotspot] = 'coming';
        if (action.type === 'leave') for (const id of Object.keys(phases)) phases[id] = 'going';
      }
      return step.actions;
    },
  };
}

describe("a group's visit (domain)", () => {
  it('comes one after another, settles once all are in, is held while one is talked to, and leaves together', () => {
    const g = group();
    expect(g.frame(50)).toEqual([]);
    // Its time away over, it claims its seats and the first is in at once, in the same frame.
    expect(g.frame(50)).toEqual([{ type: 'claimSeats' }, { type: 'release', hotspot: 'ann' }]);
    expect(g.visit).toMatchObject({ phase: 'coming', visitIndex: 1 });
    expect(g.frame(GROUP_STAGGER_MS - 1)).toEqual([]);
    expect(g.frame(1)).toEqual([{ type: 'release', hotspot: 'ben' }]);
    expect(g.frame(GROUP_STAGGER_MS)).toEqual([{ type: 'release', hotspot: 'cat' }]);

    // The last is kept on the way in: the others wait for them.
    g.phases.ann = g.phases.ben = 'here';
    expect(g.frame(10_000)).toEqual([]);
    expect(g.visit.phase).toBe('coming');
    g.phases.cat = 'here';
    expect(g.frame(50)).toEqual([{ type: 'settle' }]);
    expect(g.visit).toMatchObject({ phase: 'here', left: STAY_MS });

    expect(g.frame(1000).some((a) => a.type === 'clip' && a.clip === 'chat')).toBe(true);
    const before = g.visit;
    expect(g.frame(60_000, true)).toEqual([]);
    expect(g.visit).toEqual(before);
    expect(g.frame(STAY_MS - 1001).some((a) => a.type === 'leave')).toBe(false);
    expect(g.frame(1).at(-1)).toEqual({ type: 'leave' });
    expect(g.visit).toMatchObject({ phase: 'going', chat: null });

    // Away only once the last is out, and then for all its time away.
    g.phases.ann = g.phases.ben = 'away';
    expect(g.frame(50)).toEqual([]);
    expect(g.visit.phase).toBe('going');
    g.phases.cat = 'away';
    expect(g.frame(50)).toEqual([]);
    expect(g.visit).toMatchObject({ phase: 'away', left: AWAY_MS });
    g.frame(AWAY_MS);
    expect(g.visit).toMatchObject({ phase: 'coming', visitIndex: 2 });
  });
});
