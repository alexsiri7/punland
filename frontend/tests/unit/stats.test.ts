import { describe, expect, it } from 'vitest';
import { GameSession } from '../../src/app/session';
import { startState } from '../../src/app/draft';
import { loadContent, SUPPORTED_SCHEMA, validateContent } from '../../src/content';
import { type Content, fromSave, gameFacts, type GameState, isSaveGame, newGame, statValue, toSave } from '../../src/domain';
import { createProgress } from '../../src/presentation/ui/progress';
import { allHold, apply } from '../../src/rules';
import { edited, files } from './fixtures/content';

// Progress spec: "Hidden stats" (schema 1.19), "Stats that add others up" (1.20), "Comparing
// stats" (1.21) and "The highest stat" (1.22), as Annie writes them.

const STATS = [
  { id: 'music', name: 'Music', start: 4, hidden: true },
  { id: 'looks', name: 'Looks', start: 4, hidden: true },
  { id: 'lyrics', name: 'Lyrics', start: 1, hidden: true },
  { id: 'total', name: 'Score', sumOf: ['music', 'looks', 'lyrics'] },
  { id: 'dog', name: 'Dog', start: 10, hidden: true },
  { id: 'fame', name: 'Fame', start: 0 },
];

/** The fixture game with these stats and the street sign's look running `effects` under `when`. */
const game = (effects: unknown[] = [{ say: 'A sign.' }], when?: unknown[]): Content =>
  edited({
    stats: (file) => (file.stats = STATS),
    'rooms/street': (room) => {
      const sign = room.hotspots.find((h: { id: string }) => h.id === 'sign');
      sign.interactions = [{ verb: 'look', ...(when && { when }), effects }, { verb: 'look', effects: [{ say: 'Nothing.' }] }];
    },
  });

/** Looks at the sign from the street: the events and the state after. */
function look(content: Content, state: GameState = { ...newGame(content), room: 'street', at: { x: 420, y: 550 } }) {
  const events = [];
  let step = apply(content, state, { type: 'activate', hotspot: 'sign' });
  events.push(...step.events);
  while (step.state.walk || step.state.cue) {
    step = apply(content, step.state, { type: 'tick', dtMs: 100 });
    events.push(...step.events);
  }
  return { state: step.state, events };
}

const said = (events: { type: string }[]) => events.flatMap((e) => (e.type === 'said' ? [(e as unknown as { line: string }).line] : []));

describe('stats that add others up', () => {
  it('follow their parts, report a change of the total too, and are left out of saves', () => {
    const content = game([{ changeStat: 'looks', by: 3 }]);
    const start = newGame(content);
    expect(statValue(content, start, 'total')).toBe(9);
    expect(start.stats).not.toHaveProperty('total');
    const { state, events } = look(content);
    expect(events.filter((e) => e.type === 'statChanged')).toEqual([
      { type: 'statChanged', stat: 'looks', value: 7 },
      { type: 'statChanged', stat: 'total', value: 12 },
    ]);
    const save = toSave(state);
    expect(save.stats).not.toHaveProperty('total');
    const resumed = fromSave({ ...save, stats: { ...save.stats, total: 999 } }, content);
    expect(statValue(content, resumed, 'total')).toBe(12);
    expect(gameFacts(content, resumed).stats).toMatchObject({ total: 12, looks: 7 });
  });

  it('a sum of sums adds up all the way down', () => {
    const content = edited({ stats: (file) => (file.stats = [...STATS, { id: 'all', name: 'All', sumOf: ['total', 'dog'] }]) });
    expect(statValue(content, newGame(content), 'all')).toBe(19);
  });
});

describe('the stat conditions', () => {
  const holdsIn = (content: Content, stats: Record<string, number>, when: unknown[]) =>
    allHold(content, { ...newGame(content), stats: { ...newGame(content).stats, ...stats } }, when as never);
  const content = game();

  it('a stat against another stat, plus an offset, under not, and against a total', () => {
    const ahead = [{ stat: 'total', atLeast: { stat: 'dog', plus: 1 } }];
    expect(holdsIn(content, { music: 5, looks: 4, lyrics: 1 }, ahead)).toBe(false);
    expect(holdsIn(content, { music: 6, looks: 4, lyrics: 1 }, ahead)).toBe(true);
    expect(holdsIn(content, { music: 5, looks: 4, lyrics: 1 }, [{ stat: 'total', atLeast: { stat: 'dog' } }])).toBe(true);
    expect(holdsIn(content, { music: 6, looks: 4, lyrics: 1 }, [{ not: ahead[0] }])).toBe(false);
    expect(holdsIn(content, {}, [{ stat: 'total', atLeast: 9 }])).toBe(true);
  });

  it('the highest stat: a clear winner, and a tie goes to the one listed first', () => {
    const among = ['music', 'looks', 'lyrics'];
    expect(holdsIn(content, { music: 2, looks: 5 }, [{ highest: 'looks', among }])).toBe(true);
    // music and looks both 4: music is listed first.
    expect(holdsIn(content, {}, [{ highest: 'music', among }])).toBe(true);
    expect(holdsIn(content, {}, [{ highest: 'looks', among }])).toBe(false);
    expect(holdsIn(content, {}, [{ highest: 'looks', among: ['looks', 'music'] }])).toBe(true);
    // All four level: the first of them.
    const four = ['lyrics', 'music', 'looks', 'fame'];
    expect(holdsIn(content, { music: 1, looks: 1, fame: 1 }, [{ highest: 'lyrics', among: four }])).toBe(true);
    expect(holdsIn(content, { music: 1, looks: 1, fame: 1 }, [{ highest: 'fame', among: four }])).toBe(false);
    // A total among them.
    expect(holdsIn(content, {}, [{ highest: 'total', among: ['dog', 'total'] }])).toBe(false);
  });

  it('decide what an interaction does', () => {
    const content = game([{ say: 'Ahead of the dog.' }], [{ stat: 'total', atLeast: { stat: 'dog', plus: 1 } }]);
    expect(said(look(content).events)).toEqual(['Nothing.']);
    const ahead = { ...newGame(content), room: 'street', at: { x: 420, y: 550 }, stats: { ...newGame(content).stats, music: 9 } };
    expect(said(look(content, ahead).events)).toEqual(['Ahead of the dog.']);
  });

  it("a draft's cutscene starts with them met", () => {
    const withWhen = (when: unknown[]) =>
      edited({
        stats: (file) => (file.stats = STATS),
        'rooms/street': (room) => (room.onStart = [{ when, effects: [{ say: 'Go.' }] }]),
      });
    for (const when of [
      [{ stat: 'total', atLeast: { stat: 'dog', plus: 1 } }],
      [{ highest: 'lyrics', among: ['music', 'looks', 'lyrics'] }],
      [{ highest: 'lyrics', among: ['music', 'looks', 'lyrics'], tie: 'recent' }],
      [{ not: { highest: 'music', among: ['music', 'looks'] } }],
      [{ not: { highest: 'music', among: ['music', 'looks'], tie: 'recent' } }],
      [{ not: { stat: 'dog', atLeast: { stat: 'total' } } }],
    ]) {
      const game = withWhen(when);
      const start = startState(game, { room: 'street', cutscene: 0 });
      if (!('state' in start)) throw new Error(start.problem);
      expect(allHold(game, start.state, when as never)).toBe(true);
    }
  });
});

describe('hidden stats', () => {
  it('stay out of the stats panel, and work as any other', () => {
    const content = game([{ changeStat: 'music', by: 2 }, { changeStat: 'fame', by: 1 }]);
    const session = new GameSession(content, { ...newGame(content), room: 'street', at: { x: 420, y: 550 } }, { save: async () => {} });
    const { stats } = createProgress(document, session);
    const shown = () => [...stats.querySelectorAll('li')].map((li) => li.textContent);
    expect(shown()).toEqual(['Score 9', 'Fame 0']);
    session.dispatch({ type: 'activate', hotspot: 'sign' });
    while (session.state.walk || session.state.cue) session.dispatch({ type: 'tick', dtMs: 100 });
    expect(session.state.stats.music).toBe(6);
    expect(shown()).toEqual(['Score 11', 'Fame 1']);
  });
});

describe('the content check', () => {
  const problems = (stats: unknown[], effects: unknown[] = [{ say: 'A sign.' }]) => {
    const copy = structuredClone(files);
    copy['content/stats.json'].stats = stats;
    copy['content/rooms/street.json'].hotspots[2].interactions[0].effects = effects;
    return validateContent(copy).map((p) => `${p.field}: ${p.message}`);
  };

  it('accepts what Annie writes', () => {
    expect(problems(STATS, [{ changeStat: 'music', by: 1 }])).toEqual([]);
  });

  it('refuses a sum with a start, a stat with neither, a sum of itself, a loop and an unknown part', () => {
    expect(
      problems([
        { id: 'fame', name: 'Fame', start: 0 },
        { id: 'a', name: 'A', start: 1 },
        { id: 'b', name: 'B', sumOf: ['a'], start: 2 },
        { id: 'c', name: 'C' },
        { id: 'd', name: 'D', sumOf: ['d'] },
        { id: 'e', name: 'E', sumOf: ['f'] },
        { id: 'f', name: 'F', sumOf: ['e', 'a', 'a'] },
        { id: 'g', name: 'G', sumOf: ['nope'], hidden: 'yes' },
      ]),
    ).toEqual([
      'stats[2].start: is left out of a stat that is the sum of other stats',
      'stats[3].start: is missing',
      "stats[4].sumOf[0]: is the stat itself: a stat can't be part of its own sum",
      'stats[6].sumOf[2]: lists "a" twice',
      'stats[7].hidden: must be true or false',
      'stats[7].sumOf[0]: "nope" is not a known stat',
      'stats[5].sumOf: comes back to "e" through another stat\'s sum',
      'stats[6].sumOf: comes back to "f" through another stat\'s sum',
    ]);
  });

  it('refuses changing a sum, and a highest that is not among its stats', () => {
    expect(problems(STATS, [{ changeStat: 'total', by: 1 }])).toEqual([
      'hotspots[2].interactions[0].effects[0].changeStat: "total" is the sum of other stats: change those instead',
    ]);
    const copy = structuredClone(files);
    copy['content/stats.json'].stats = STATS;
    copy['content/rooms/street.json'].hotspots[2].interactions[0].when = [
      { highest: 'fame', among: ['music'] },
      { highest: 'fame', among: ['music', 'looks', 'music'] },
      { stat: 'fame', atLeast: { stat: 'nope', minus: 1 } },
    ];
    expect(validateContent(copy).map((p) => `${p.field}: ${p.message}`)).toEqual([
      'hotspots[2].interactions[0].when[0].among: must list at least two stats to compare',
      'hotspots[2].interactions[0].when[0].among: must include "fame", the stat it says is highest',
      'hotspots[2].interactions[0].when[1].among[2]: lists "music" twice',
      'hotspots[2].interactions[0].when[1].among: must include "fame", the stat it says is highest',
      'hotspots[2].interactions[0].when[2].atLeast.minus: is not part of a stat offset',
      'hotspots[2].interactions[0].when[2].atLeast.stat: "nope" is not a known stat',
    ]);
  });

  it('supports schema 1.54 in SUPPORTED_SCHEMA', () => {
    expect(SUPPORTED_SCHEMA.major).toBe(1);
    expect(SUPPORTED_SCHEMA.minor).toBeGreaterThanOrEqual(54);
  });
});

// Issue #539: Computed amounts for `changeStat` (schema 1.54).
describe('computed changeStat amounts (#539)', () => {
  it('computes stat * times + plus, defaults times=1 and plus=0, and caps at max', () => {
    const content = edited({
      stats: (file) =>
        (file.stats = [
          ...STATS,
          { id: 'musicians', name: 'Musicians', start: 0 },
          { id: 'postGain', name: 'Post gain', start: 30, hidden: true },
        ]),
      'rooms/street': (room) => {
        const sign = room.hotspots.find((h: { id: string }) => h.id === 'sign');
        sign.interactions = [
          {
            verb: 'look',
            effects: [
              // gig: musicians(2) * 15 + 20 = 50
              { changeStat: 'music', by: { stat: 'musicians', times: 15, plus: 20 } },
              // capped: postGain(30) * 2 + 10 = 70 -> capped at 40
              { changeStat: 'looks', by: { stat: 'postGain', times: 2, plus: 10, max: 40 } },
              // repost (times omitted -> defaults to 1): postGain(30)
              { changeStat: 'fame', by: { stat: 'postGain' } },
            ],
          },
        ];
      },
    });
    const base = {
      ...newGame(content),
      room: 'street',
      at: { x: 420, y: 550 },
      band: [
        { character: 'busker', instrument: 'guitar' },
        { character: 'bartender', instrument: 'drums' },
      ],
    };
    const { state, events } = look(content, base);
    expect(state.stats.music).toBe(4 + 50);
    expect(state.stats.looks).toBe(4 + 40);
    expect(state.stats.fame).toBe(30);
    expect(events.filter((e) => e.type === 'statChanged')).toContainEqual({ type: 'statChanged', stat: 'music', value: 54 });
    expect(events.filter((e) => e.type === 'statChanged')).toContainEqual({ type: 'statChanged', stat: 'total', value: 54 + 44 + 1 });
  });

  it('allows a computed (sumOf) stat as the source and skips raise stamp when amount <= 0', () => {
    // total = music(4) + looks(4) + lyrics(1) = 9
    const content = game([
      { changeStat: 'fame', by: { stat: 'total', times: 3, plus: 1 } },
      { changeStat: 'lyrics', by: { stat: 'total', times: 0 } },
      { changeStat: 'dog', by: { stat: 'total', times: -1 } },
    ]);
    const { state } = look(content);
    expect(state.stats.fame).toBe(28); // 9 * 3 + 1
    expect(state.stats.lyrics).toBe(1); // +0
    expect(state.stats.dog).toBe(1); // 10 - 9
    expect(state.stamps?.stats?.fame?.step).toBe(1);
    expect(state.stamps?.stats?.lyrics).toBeUndefined();
    expect(state.stamps?.stats?.dog).toBeUndefined();
  });

  it('validator accepts valid computed amounts (including sumOf source) and refuses unknown stats or bad fields', () => {
    const check = (effects: unknown[]) => {
      const copy = structuredClone(files);
      copy['content/stats.json'].stats = STATS;
      copy['content/rooms/street.json'].hotspots[2].interactions[0].effects = effects;
      return validateContent(copy).map((p) => `${p.field}: ${p.message}`);
    };
    expect(
      check([
        { changeStat: 'fame', by: { stat: 'total', times: 2, plus: 5, max: 100 } },
        { changeStat: 'music', by: { stat: 'lyrics' } },
      ]),
    ).toEqual([]);
    expect(
      check([
        { changeStat: 'fame', by: { stat: 'nope', times: '2', plus: 1, min: 0 } },
        { changeStat: 'music', by: 'lots' },
      ]),
    ).toEqual([
      'hotspots[2].interactions[0].effects[0].by.min: is not part of a stat amount',
      'hotspots[2].interactions[0].effects[0].by.stat: "nope" is not a known stat',
      'hotspots[2].interactions[0].effects[0].by.times: must be a number',
      'hotspots[2].interactions[0].effects[1].by: must be a number or { stat, times?, plus?, max? }',
    ]);
  });
});

// Issue #540: `highest` ties go to the most recent gain (schema 1.54).
describe('highest tie: recent (#540)', () => {
  it('breaks ties in favour of the most recently raised stat, falling back to first listed when unraised', () => {
    const content = edited({
      stats: (file) =>
        (file.stats = [
          { id: 'fame', name: 'Fame', start: 0 },
          { id: 'lyrics', name: 'Lyrics', start: 0, hidden: true },
          { id: 'looks', name: 'Looks', start: 0, hidden: true },
          { id: 'music', name: 'Music', start: 0, hidden: true },
        ]),
      'rooms/street': (room) => {
        const sign = room.hotspots.find((h: { id: string }) => h.id === 'sign');
        sign.interactions = [
          { verb: 'look', when: [{ flag: 'do-looks' }], effects: [{ changeStat: 'looks', by: 5 }] },
          { verb: 'look', when: [{ flag: 'drop-looks' }], effects: [{ changeStat: 'looks', by: -1 }] },
          { verb: 'look', effects: [{ changeStat: 'lyrics', by: 5 }, { set: 'do-looks', to: true }] },
        ];
      },
    });
    const among = ['lyrics', 'looks', 'music'];
    let s: GameState = { ...newGame(content), room: 'street', at: { x: 420, y: 550 } };

    // None raised yet (all 0): first listed wins even with tie: 'recent'.
    expect(allHold(content, s, [{ highest: 'lyrics', among, tie: 'recent' }] as never)).toBe(true);
    expect(allHold(content, s, [{ highest: 'looks', among, tie: 'recent' }] as never)).toBe(false);

    // Step 1: raise lyrics to 5.
    s = look(content, s).state;
    expect(s.stamps?.stats?.lyrics?.step).toBe(1);
    expect(allHold(content, s, [{ highest: 'lyrics', among, tie: 'recent' }] as never)).toBe(true);

    // Step 2: raise looks to 5 (now tied 5-5; looks was raised more recently!).
    s = look(content, s).state;
    expect(s.stamps?.stats?.looks?.step).toBe(2);
    expect(allHold(content, s, [{ highest: 'looks', among, tie: 'recent' }] as never)).toBe(true);
    expect(allHold(content, s, [{ highest: 'lyrics', among, tie: 'recent' }] as never)).toBe(false);
    // Default / explicit tie: 'first' still picks lyrics (listed first).
    expect(allHold(content, s, [{ highest: 'lyrics', among }] as never)).toBe(true);
    expect(allHold(content, s, [{ highest: 'lyrics', among, tie: 'first' }] as never)).toBe(true);

    // Save and reload preserves stat raise stamps and tie-break result.
    const saved = { ...toSave(s, content), savedAt: '2026-12-08T00:00:00Z' };
    expect(isSaveGame(saved)).toBe(true);
    const loaded = fromSave(saved, content);
    expect(loaded.stamps?.stats?.looks?.step).toBe(2);
    expect(loaded.stamps?.stats?.lyrics?.step).toBe(1);
    expect(allHold(content, loaded, [{ highest: 'looks', among, tie: 'recent' }] as never)).toBe(true);
    expect(gameFacts(content, loaded).stamps?.stats?.looks?.step).toBe(2);

    // Old save without stamps loads cleanly and falls back to first listed.
    const oldSave = { ...saved };
    delete oldSave.stamps;
    const fromOld = fromSave(oldSave, content);
    expect(fromOld.stamps).toBeUndefined();
    expect('stats' in (gameFacts(content, fromOld).stamps ?? {})).toBe(false);
    expect(allHold(content, fromOld, [{ highest: 'lyrics', among, tie: 'recent' }] as never)).toBe(true);
    expect(allHold(content, fromOld, [{ highest: 'looks', among, tie: 'recent' }] as never)).toBe(false);
  });

  it('counts band join raises as stat raises for tie: recent', () => {
    const copy = structuredClone(files);
    copy['content/stats.json'].stats = [
      { id: 'fame', name: 'Fame', start: 0 },
      { id: 'lyrics', name: 'Lyrics', start: 0, hidden: true },
      { id: 'looks', name: 'Looks', start: 0, hidden: true },
    ];
    copy['content/instruments.json'] = { instruments: [{ id: 'guitar', name: 'Guitar' }] };
    copy['content/characters.json'].characters.find((c: { id: string }) => c.id === 'busker').plays = [
      { instrument: 'guitar', skill: 3, raises: [{ stat: 'looks', by: 3 }] },
    ];
    const streetSign = copy['content/rooms/street.json'].hotspots.find((h: { id: string }) => h.id === 'sign');
    streetSign.interactions = [
      { verb: 'look', when: [{ flag: 'recruit' }], effects: [{ join: 'busker', as: 'guitar' }] },
      { verb: 'look', effects: [{ changeStat: 'lyrics', by: 3 }, { set: 'recruit', to: true }] },
    ];
    expect(validateContent(copy)).toEqual([]);
    const c = loadContent(copy);
    let s: GameState = { ...newGame(c), room: 'street', at: { x: 420, y: 550 } };
    // Step 1: raise lyrics to 3.
    s = look(c, s).state;
    expect(s.stamps?.stats?.lyrics?.step).toBe(1);
    // Step 2: busker joins, raising looks to 3.
    s = look(c, s).state;
    expect(s.stats.looks).toBe(3);
    expect(s.stamps?.stats?.looks?.step).toBe(2);
    expect(allHold(c, s, [{ highest: 'looks', among: ['lyrics', 'looks'], tie: 'recent' }] as never)).toBe(true);
    expect(allHold(c, s, [{ highest: 'lyrics', among: ['lyrics', 'looks'], tie: 'recent' }] as never)).toBe(false);
  });

  it('validator accepts tie: first/recent and refuses any other value', () => {
    const copy = structuredClone(files);
    copy['content/stats.json'].stats = STATS;
    copy['content/rooms/street.json'].hotspots[2].interactions[0].when = [
      { highest: 'looks', among: ['lyrics', 'looks'], tie: 'recent' },
      { highest: 'looks', among: ['lyrics', 'looks'], tie: 'first' },
      { highest: 'looks', among: ['lyrics', 'looks'], tie: 'latest' },
    ];
    expect(validateContent(copy).map((p) => `${p.field}: ${p.message}`)).toEqual([
      'hotspots[2].interactions[0].when[2].tie: must be "first" or "recent"',
    ]);
  });
});
