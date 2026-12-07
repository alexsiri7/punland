// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent, validateContent } from '../../src/content';
import { type CharacterId, type Content, fromSave, type GameState, gameFacts, isSaveGame, newGame, toSave } from '../../src/domain';
import { apply, type Command, type GameEvent, holds } from '../../src/rules';
import { files } from './fixtures/content';

// Story steps and `ago` conditions (progress spec, "Story steps", schema 1.49, #538).

type Json = Record<string, any>;

function setup(edit?: (json: Json) => void): Json {
  const json: Json = structuredClone(files);
  json['content/instruments.json'] = { instruments: [{ id: 'drums', name: 'Drums' }] };
  json['content/characters.json'].characters.push({
    id: 'elvis',
    name: 'Elvis Parsley',
    model: 'character/bartender',
    plays: [{ instrument: 'drums', skill: 3 }],
  });
  json['content/stats.json'].stats.push({ id: 'gigs', name: 'Gigs', start: 0, counter: true });
  json['content/rooms/street.json'].hotspots.push(
    {
      id: 'elvis',
      name: 'Elvis Parsley',
      verb: 'Talk to',
      target: { entity: 'elvis', at: { x: 400, y: 520 } },
      walkTo: { x: 380, y: 520 },
      interactions: [{ verb: 'talk', effects: [{ say: 'Hey Elvis.', by: 'elvis' }] }],
    },
    {
      id: 'gig',
      name: 'Stage',
      verb: 'Play',
      target: { node: 'gig' },
      walkTo: { x: 500, y: 520 },
      interactions: [{ verb: 'look', effects: [{ changeStat: 'gigs', by: 1 }] }],
    },
  );
  // Make the sign hotspot a simple look action and add an exit hotspot for travel-only testing.
  const sign = json['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'sign');
  sign.interactions = [{ verb: 'look', effects: [{ say: 'A weathered street sign.' }] }];
  edit?.(json);
  return json;
}

function play(content: Content, state: GameState, command: Command): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  let step = apply(content, state, command);
  events.push(...step.events);
  for (let i = 0; i < 2000 && (step.state.walk || step.state.cue); i++) {
    step = apply(content, step.state, { type: 'tick', dtMs: 50 });
    events.push(...step.events);
  }
  return { state: step.state, events };
}

describe('story-step clock and ago condition (#538)', () => {
  // Scenario: Neglected after story steps
  it('fires a watch on the 10th action after last talking to a band member, and talking resets it', () => {
    const c = loadContent(
      setup((json) => {
        json['content/watches.json'] = {
          watches: [
            {
              id: 'elvis-drifts',
              when: [{ inBand: 'elvis' }, { ago: { talked: 'elvis' }, steps: 10 }],
              effects: [{ leave: 'elvis' }, { set: 'elvis-left', to: true }],
              repeat: true,
            },
          ],
        };
        const elvis = json['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'elvis');
        elvis.interactions = [{ verb: 'talk', effects: [{ join: 'elvis', as: 'drums' }, { say: 'Count me in.', by: 'elvis' }] }];
      }),
    );

    // Talk to Elvis (step 1) -> joins band & stamps met.elvis.at = step 1.
    let s = play(c, newGame(c), { type: 'activate', hotspot: 'elvis' }).state;
    expect(s.steps).toBe(1);
    expect(s.band).toEqual([{ character: 'elvis', instrument: 'drums' }]);

    // 9 other actions: still in band on action 9 (steps = 10, diff = 9 < 10).
    for (let i = 0; i < 9; i++) {
      s = play(c, s, { type: 'activate', hotspot: 'sign' }).state;
    }
    expect(s.steps).toBe(10);
    expect(s.flags['elvis-left']).toBeUndefined();
    expect(s.band).toHaveLength(1);

    // Talking to Elvis resets the counter (steps = 11, met.elvis.at.step = 11).
    s = play(c, s, { type: 'activate', hotspot: 'elvis' }).state;
    expect(s.steps).toBe(11);
    expect(s.flags['elvis-left']).toBeUndefined();

    // 9 more actions -> still not fired (steps = 20, diff = 9 < 10).
    for (let i = 0; i < 9; i++) {
      s = play(c, s, { type: 'activate', hotspot: 'sign' }).state;
    }
    expect(s.steps).toBe(20);
    expect(s.flags['elvis-left']).toBeUndefined();

    // 10th action after last talking -> watch fires!
    s = play(c, s, { type: 'activate', hotspot: 'sign' }).state;
    expect(s.steps).toBe(21);
    expect(s.flags['elvis-left']).toBe(true);
    expect(s.band).toEqual([]);
  });

  // Scenario: Counting on a counter stat
  it('counts on a named counter stat (`of: gigs`) regardless of other actions in between', () => {
    const c = loadContent(
      setup((json) => {
        json['content/watches.json'] = {
          watches: [
            {
              id: 'three-gigs-since',
              when: [{ ago: { flag: 'gig-elvis' }, steps: 3, of: 'gigs' }],
              effects: [{ set: 'overdue', to: true }],
            },
          ],
        };
        const elvis = json['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'elvis');
        elvis.interactions = [{ verb: 'talk', effects: [{ set: 'gig-elvis', to: true }] }];
        const gig = json['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'gig');
        gig.interactions = [{ verb: 'look', effects: [{ changeStat: 'gigs', by: 1 }] }];
      }),
    );

    // Set flag gig-elvis at gigs = 0.
    let s = play(c, newGame(c), { type: 'activate', hotspot: 'elvis' }).state;
    expect(s.stamps?.flags?.['gig-elvis']?.stats?.gigs).toBe(0);

    // Do 12 non-gig actions -> watch must NOT fire.
    for (let i = 0; i < 12; i++) {
      s = play(c, s, { type: 'activate', hotspot: 'sign' }).state;
    }
    expect(s.flags.overdue).toBeUndefined();

    // 2 gigs -> still not 3.
    s = play(c, s, { type: 'activate', hotspot: 'gig' }).state;
    s = play(c, s, { type: 'activate', hotspot: 'gig' }).state;
    expect(s.stats.gigs).toBe(2);
    expect(s.flags.overdue).toBeUndefined();

    // 3rd gig -> fires!
    s = play(c, s, { type: 'activate', hotspot: 'gig' }).state;
    expect(s.stats.gigs).toBe(3);
    expect(s.flags.overdue).toBe(true);
  });

  it('does not count walking, selecting, or pure room travel as story steps', () => {
    const c = loadContent(setup());
    let s = newGame(c);
    expect(s.steps).toBe(0);
    s = play(c, s, { type: 'walk', to: { x: 250, y: 520 } }).state;
    expect(s.steps).toBe(0);
    s = play(c, s, { type: 'select', item: null }).state;
    expect(s.steps).toBe(0);
    // Door in street goes to pub (pure travel).
    s = play(c, s, { type: 'activate', hotspot: 'door' }).state;
    expect(s.room).toBe('pub');
    expect(s.steps).toBe(0);
  });

  it('tracks `ago: { shown }` from when a goal became shown', () => {
    const c = loadContent(setup());
    let s = newGame(c);
    const firstGoal = c.acts[0]!.goals[0]!.id;
    expect(holds(c, s, { ago: { shown: firstGoal }, steps: 0 })).toBe(true);
    expect(holds(c, s, { ago: { shown: firstGoal }, steps: 2 })).toBe(false);
    s = play(c, s, { type: 'activate', hotspot: 'sign' }).state;
    s = play(c, s, { type: 'activate', hotspot: 'sign' }).state;
    expect(holds(c, s, { ago: { shown: firstGoal }, steps: 2 })).toBe(true);
  });

  // Scenario: Story steps survive a reload
  it('preserves steps, stamps, and met.at across save/load round-trip and includes them in gameFacts', () => {
    const c = loadContent(
      setup((json) => {
        const elvis = json['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'elvis');
        elvis.interactions = [{ verb: 'talk', effects: [{ set: 'met-elvis', to: true }, { say: 'Hi.', by: 'elvis' }] }];
      }),
    );
    let s = play(c, newGame(c), { type: 'activate', hotspot: 'elvis' }).state;
    s = play(c, s, { type: 'activate', hotspot: 'sign' }).state;
    s = play(c, s, { type: 'activate', hotspot: 'sign' }).state;
    expect(s.steps).toBe(3);

    const saved = { ...toSave(s, c), savedAt: '2026-12-07T00:00:00.000Z' };
    expect(isSaveGame(saved)).toBe(true);
    const loaded = fromSave(saved, c);
    expect(loaded.steps).toBe(3);
    expect(loaded.stamps?.flags?.['met-elvis']?.step).toBe(1);
    expect(loaded.stamps?.talked?.elvis?.step).toBe(1);
    expect(holds(c, loaded, { ago: { flag: 'met-elvis' }, steps: 2 })).toBe(true);
    expect(holds(c, loaded, { ago: { talked: 'elvis' as CharacterId }, steps: 2 })).toBe(true);

    const facts = gameFacts(c, loaded);
    expect(facts.steps).toBe(3);
    expect(facts.stamps?.flags?.['met-elvis']?.step).toBe(1);
    expect(facts.stamps?.talked?.elvis?.step).toBe(1);
  });

  it('validates ago conditions and counter stats', () => {
    const badAgo = setup((json) => {
      json['content/watches.json'] = {
        watches: [
          {
            id: 'bad',
            when: [
              { ago: { talked: 'nobody' }, steps: -1, of: 'no-stat' },
              { ago: { flag: 'a', talked: 'elvis' }, steps: 1 },
            ],
            effects: [{ say: 'x' }],
          },
        ],
      };
    });
    const issues = validateContent(badAgo);
    expect(issues.some((i) => i.field.includes('talked') && i.message.includes('nobody'))).toBe(true);
    expect(issues.some((i) => i.field.includes('steps'))).toBe(true);
    expect(issues.some((i) => i.field.includes('of') && i.message.includes('no-stat'))).toBe(true);
    expect(issues.some((i) => i.message.includes('exactly one'))).toBe(true);
  });
});
