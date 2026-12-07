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
  json['content/stats.json'].stats.push({ id: 'gigs', name: 'Gigs', start: 0 });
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
    {
      id: 'busk',
      name: 'Busk corner',
      verb: 'Busk',
      target: { node: 'busk' },
      walkTo: { x: 320, y: 520 },
      interactions: [{ verb: 'look', effects: [{ say: 'You play a quick tune.' }, { changeStat: 'fame', by: 1 }] }],
    },
  );
  // Sign is pure scenery look (must NOT count as a story step / week action).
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

    // 9 other actions (busking): still in band on action 9 (steps = 10, diff = 9 < 10).
    for (let i = 0; i < 9; i++) {
      s = play(c, s, { type: 'activate', hotspot: 'busk' }).state;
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
      s = play(c, s, { type: 'activate', hotspot: 'busk' }).state;
    }
    expect(s.steps).toBe(20);
    expect(s.flags['elvis-left']).toBeUndefined();

    // 10th action after last talking -> watch fires!
    s = play(c, s, { type: 'activate', hotspot: 'busk' }).state;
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

    // Do 12 non-gig actions (busking) -> watch must NOT fire.
    for (let i = 0; i < 12; i++) {
      s = play(c, s, { type: 'activate', hotspot: 'busk' }).state;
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

  it('explicitly counts talking, show/give, deals, gigs, busking, posting online — and NOT scenery, walking, travel, or dialogue choices', () => {
    const c = loadContent(
      setup((json) => {
        // Scripted conversation with a choice inside it.
        json['content/conversations/chat-elvis.json'] = {
          character: 'elvis',
          entry: 'ask',
          nodes: [
            {
              id: 'ask',
              type: 'choice',
              options: [
                { text: 'How are the drums?', next: 'reply' },
                { text: 'See you around.', next: null },
              ],
            },
            { id: 'reply', type: 'line', speaker: 'elvis', text: 'Tight as ever.', next: null },
          ],
        };
        const elvis = json['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'elvis');
        elvis.interactions = [
          { verb: 'talk', effects: [{ converse: 'chat-elvis' }] },
          { verb: 'use', item: 'guitar', effects: [{ say: 'Nice axe!', by: 'elvis' }] },
        ];
        json['content/rooms/street.json'].hotspots.push(
          {
            id: 'post',
            name: 'Post online',
            verb: 'Post',
            target: { node: 'post' },
            walkTo: { x: 340, y: 520 },
            interactions: [{ verb: 'look', effects: [{ set: 'posted-clip', to: true }, { changeStat: 'fame', by: 2 }] }],
          },
          {
            id: 'deal',
            name: 'Deal desk',
            verb: 'Sign',
            target: { node: 'deal' },
            walkTo: { x: 360, y: 520 },
            interactions: [{ verb: 'look', effects: [{ set: 'signed-deal', to: true }] }],
          },
        );
      }),
    );
    let s = newGame(c);
    expect(s.steps).toBe(0);

    // Non-actions: walking, selecting, looking at scenery, picking up floor flyer, room travel.
    s = play(c, s, { type: 'walk', to: { x: 250, y: 520 } }).state;
    expect(s.steps).toBe(0);
    s = play(c, s, { type: 'select', item: null }).state;
    expect(s.steps).toBe(0);
    s = play(c, s, { type: 'activate', hotspot: 'sign' }).state;
    expect(s.steps).toBe(0);
    s = play(c, s, { type: 'activate', hotspot: 'flyer' }).state;
    expect(s.steps).toBe(0);
    s = play(c, s, { type: 'activate', hotspot: 'door' }).state;
    expect(s.room).toBe('pub');
    expect(s.steps).toBe(0);
    // Travel back to street: still 0.
    s = play(c, s, { type: 'activate', hotspot: 'door' }).state;
    expect(s.room).toBe('street');
    expect(s.steps).toBe(0);

    // Talking (conversation started) -> 1; choosing an option inside the scripted conversation -> still 1!
    s = play(c, s, { type: 'activate', hotspot: 'elvis' }).state;
    expect(s.choosing).toBeDefined();
    expect(s.steps).toBe(1);
    s = play(c, s, { type: 'choose', option: 0 }).state;
    expect(s.choosing).toBeUndefined();
    expect(s.steps).toBe(1);

    // Show/give item to character -> 2.
    s = play(c, s, { type: 'select', item: 'guitar' }).state;
    s = play(c, s, { type: 'activate', hotspot: 'elvis' }).state;
    expect(s.steps).toBe(2);

    // Busking -> 3.
    s = play(c, s, { type: 'activate', hotspot: 'busk' }).state;
    expect(s.steps).toBe(3);

    // Gig -> 4.
    s = play(c, s, { type: 'activate', hotspot: 'gig' }).state;
    expect(s.steps).toBe(4);

    // Posting online -> 5.
    s = play(c, s, { type: 'activate', hotspot: 'post' }).state;
    expect(s.steps).toBe(5);

    // Deal -> 6.
    s = play(c, s, { type: 'activate', hotspot: 'deal' }).state;
    expect(s.steps).toBe(6);
  });

  it('counts Show in chat as a story step / week action (once per show, whether triggers fire or not)', () => {
    const c = loadContent(
      setup((json) => {
        const elvis = json['content/characters.json'].characters.find((ch: Json) => ch.id === 'elvis');
        elvis.triggers = [
          {
            id: 'saw-guitar-1',
            condition: 'cat showed guitar',
            useItem: 'guitar',
            onFire: [{ effects: [{ set: 'saw-1', to: true }] }],
            line: 'Nice guitar.',
          },
          {
            id: 'saw-guitar-2',
            condition: 'cat showed guitar again',
            when: [{ flag: 'saw-1' }],
            useItem: 'guitar',
            onFire: [{ effects: [{ set: 'saw-2', to: true }] }],
            line: 'Really nice.',
          },
        ];
        const spot = json['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'elvis');
        spot.interactions = [{ verb: 'talk', effects: [{ talk: 'elvis' }] }];
      }),
    );

    let s = newGame(c);
    // Refused show (not talking) does not advance steps.
    s = apply(c, s, { type: 'show', character: 'elvis', item: 'guitar' }).state;
    expect(s.steps).toBe(0);

    // Start talking -> step 1.
    s = play(c, s, { type: 'activate', hotspot: 'elvis' }).state;
    expect(s.talking).toBe('elvis');
    expect(s.steps).toBe(1);

    // Show guitar firing two matching triggers -> counts as 1 action (step 2), stamps flags at step 2.
    s = apply(c, s, { type: 'show', character: 'elvis', item: 'guitar' }).state;
    expect(s.steps).toBe(2);
    expect(s.flags['saw-1']).toBe(true);
    expect(s.flags['saw-2']).toBe(true);
    expect(s.stamps?.flags?.['saw-1']?.step).toBe(2);

    // Show guitar again (triggers already spent, fired: []) -> still counts as a Show action (step 3).
    const again = apply(c, s, { type: 'show', character: 'elvis', item: 'guitar' });
    expect(again.state.steps).toBe(3);
    expect(again.events).toEqual([{ type: 'itemShown', character: 'elvis', item: 'guitar', fired: [] }]);
  });

  it('tracks `ago: { shown }` from when a goal became shown', () => {
    const c = loadContent(setup());
    let s = newGame(c);
    const firstGoal = c.acts[0]!.goals[0]!.id;
    expect(holds(c, s, { ago: { shown: firstGoal }, steps: 0 })).toBe(true);
    expect(holds(c, s, { ago: { shown: firstGoal }, steps: 2 })).toBe(false);
    s = play(c, s, { type: 'activate', hotspot: 'busk' }).state;
    s = play(c, s, { type: 'activate', hotspot: 'busk' }).state;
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
    s = play(c, s, { type: 'activate', hotspot: 'busk' }).state;
    s = play(c, s, { type: 'activate', hotspot: 'busk' }).state;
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

  it('validates ago conditions', () => {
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
