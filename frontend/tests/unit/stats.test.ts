import { describe, expect, it } from 'vitest';
import { GameSession } from '../../src/app/session';
import { startState } from '../../src/app/draft';
import { validateContent } from '../../src/content';
import { type Content, fromSave, gameFacts, type GameState, newGame, statValue, toSave } from '../../src/domain';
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
      [{ not: { highest: 'music', among: ['music', 'looks'] } }],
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
});
