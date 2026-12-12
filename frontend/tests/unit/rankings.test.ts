// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent, validateContent } from '../../src/content';
import { type Condition, type Content, type GameEvent, type GameState, gameFacts, newGame } from '../../src/domain';
import { allHold, apply, type Command, rankOf, rankingsOf } from '../../src/rules';
import { files } from './fixtures/content';

// Rankings (progress spec, "Rankings"; issue #403): entries placed by their scores, highest first,
// a tie going to the entry listed first, each score the first of its rows whose conditions hold.

/** The charts of Act 2: the dog 50 ahead of the player until he is fed, and two acts at fixed scores. */
const CHARTS = {
  id: 'charts',
  name: 'Charts',
  entries: [
    { id: 'crows', name: 'The Crows', score: [{ value: 120 }] },
    { id: 'dog', name: 'Dog', character: 'busker', score: [{ when: [{ flag: 'fed' }], value: 0 }, { value: { stat: 'fame', plus: 50 } }] },
    { id: 'paws', name: 'Paws', player: true, score: [{ value: { stat: 'fame' } }] },
    { id: 'hum', name: 'The Hum', score: [{ value: 60 }] },
  ],
};

/** The fixture content with `rankings` in content/rankings.json, after `edit`. */
function given(rankings: unknown[] = [CHARTS], edit: (copy: Record<string, any>) => void = () => {}): Content {
  const copy = structuredClone(files);
  copy['content/rankings.json'] = { rankings };
  edit(copy);
  return loadContent(copy);
}

const charts = given();
const at = (state: Partial<GameState>): GameState => ({ ...newGame(charts), ...state });
const order = (c: Content, state: GameState, ranking = 'charts') =>
  rankOf(c, state, c.rankings[ranking]!).map(({ entry, score }) => `${entry.id} ${score}`);

describe('rankOf', () => {
  it('orders the entries by score, highest first', () => {
    expect(order(charts, at({ stats: { fame: 80, skill: 1 } }))).toEqual(['dog 130', 'crows 120', 'paws 80', 'hum 60']);
    expect(rankOf(charts, at({}), charts.rankings.charts!).map(({ place }) => place)).toEqual([1, 2, 3, 4]);
  });

  // Scenario: A tie on the charts
  it('places a tie by the order the entries are listed in', () => {
    expect(order(charts, at({ stats: { fame: 70, skill: 1 } }))).toEqual(['crows 120', 'dog 120', 'paws 70', 'hum 60']);
    expect(order(charts, at({ stats: { fame: 60, skill: 1 } }))).toEqual(['crows 120', 'dog 110', 'paws 60', 'hum 60']);
  });

  it("scores an entry by its first row whose conditions hold, switching on a flag", () => {
    expect(order(charts, at({ stats: { fame: 10, skill: 1 }, flags: { fed: true } }))).toEqual([
      'crows 120',
      'hum 60',
      'paws 10',
      'dog 0',
    ]);
  });

  it('leaves an entry off the chart while none of its rows holds, and scores by a total', () => {
    const ranking = {
      id: 'charts',
      name: 'Charts',
      entries: [
        { id: 'new', name: 'Newcomer', score: [{ when: [{ flag: 'debut' }], value: 500 }] },
        { id: 'paws', name: 'Paws', player: true, score: [{ value: { stat: 'total', plus: 1 } }] },
      ],
    };
    const c = given([ranking], (copy) =>
      copy['content/stats.json'].stats.push({ id: 'total', name: 'Total', sumOf: ['fame', 'skill'], hidden: true }),
    );
    expect(order(c, { ...newGame(c), stats: { fame: 5, skill: 2 } })).toEqual(['paws 8']);
    expect(order(c, { ...newGame(c), stats: { fame: 5, skill: 2 }, flags: { debut: true } })).toEqual(['new 500', 'paws 8']);
  });

  // Scenario: Overtaking on the charts
  it('keeps the dog ahead of the player, however high, until the flag', () => {
    for (const fame of [0, 100, 1000]) {
      const places = order(charts, at({ stats: { fame, skill: 1 } }));
      expect(places.findIndex((p) => p.startsWith('dog'))).toBeLessThan(places.findIndex((p) => p.startsWith('paws')));
    }
    const fed = at({ stats: { fame: 1000, skill: 1 }, flags: { fed: true } });
    expect(order(charts, fed)[0]).toBe('paws 1000');
    expect(allHold(charts, fed, [{ rank: 'charts', entry: 'paws', atMost: 1 } as Condition])).toBe(true);
  });

  // Issue #541: ScoreRow.name overrides the entry's name while that row is in force.
  it('uses ScoreRow.name while that row is in force, falling back to entry.name', () => {
    const dynamic = {
      id: 'charts',
      name: 'Charts',
      entries: [
        {
          id: 'dog',
          name: 'Elvis Parsley',
          score: [
            { when: [{ flag: 'poached-bark' }], value: 150, name: 'Elvis Parsley (with Bark Anthony)' },
            { value: 100 },
          ],
        },
        { id: 'paws', name: 'Paws', player: true, score: [{ value: { stat: 'fame' } }] },
      ],
    };
    const c = given([dynamic]);
    const base = { ...newGame(c), stats: { fame: 50, skill: 1 } };
    expect(rankOf(c, base, c.rankings.charts!).map(({ entry, name, place }) => ({ id: entry.id, name, place }))).toEqual([
      { id: 'dog', name: 'Elvis Parsley', place: 1 },
      { id: 'paws', name: 'Paws', place: 2 },
    ]);
    const poached = { ...base, flags: { 'poached-bark': true } };
    expect(rankOf(c, poached, c.rankings.charts!).map(({ entry, name, place }) => ({ id: entry.id, name, place }))).toEqual([
      { id: 'dog', name: 'Elvis Parsley (with Bark Anthony)', place: 1 },
      { id: 'paws', name: 'Paws', place: 2 },
    ]);
  });
});

describe('the rank condition', () => {
  const top = (entry: string, atMost: number): Condition[] => [{ rank: 'charts', entry, atMost } as Condition];

  it('holds while the entry is placed atMost or better', () => {
    const state = at({ stats: { fame: 80, skill: 1 } });
    expect(allHold(charts, state, top('paws', 3))).toBe(true);
    expect(allHold(charts, state, top('paws', 2))).toBe(false);
    expect(allHold(charts, state, top('dog', 1))).toBe(true);
    expect(allHold(charts, at({ stats: { fame: 80, skill: 1 }, flags: { fed: true } }), top('paws', 2))).toBe(true);
    expect(allHold(charts, state, [{ not: top('paws', 2)[0]! }])).toBe(true);
  });

  it("tells the backend each ranking's placed entries in order", () => {
    const state = at({ stats: { fame: 80, skill: 1 } });
    expect(rankingsOf(charts, state)).toEqual({ charts: ['dog', 'crows', 'paws', 'hum'] });
    expect(gameFacts(charts, state, [], [], {}, rankingsOf(charts, state)).rankings).toEqual({
      charts: ['dog', 'crows', 'paws', 'hum'],
    });
  });

  it('tells the characters each chart in words: its top three, and the cat below them', () => {
    const third = at({ stats: { fame: 80, skill: 1 } });
    expect(gameFacts(charts, third).story.charts).toEqual(['Charts: #1 Dog, #2 The Crows, #3 the cat']);
    const fourth = at({ stats: { fame: 10, skill: 1 } });
    expect(gameFacts(charts, fourth).story.charts).toEqual(['Charts: #1 The Crows, #2 Dog, #3 The Hum; the cat is #4']);
  });
});

describe('rankChanged', () => {
  /** The charts, with looking at the bar adding `by` fame. */
  const fameBy = (by: number) =>
    given([CHARTS], (copy) => {
      const bar = copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'bar');
      bar.interactions.unshift({ verb: 'look', effects: [{ changeStat: 'fame', by }] });
    });

  function play(c: Content, state: GameState, command: Command): GameEvent[] {
    const events: GameEvent[] = [];
    let step = apply(c, state, command);
    events.push(...step.events);
    while (step.state.walk || step.state.cue) {
      step = apply(c, step.state, { type: 'tick', dtMs: 50 });
      events.push(...step.events);
    }
    return events;
  }

  const inPub = (c: Content, fame: number): GameState => ({
    ...newGame(c),
    room: 'pub',
    at: { x: 800, y: 550 },
    stats: { fame, skill: 1 },
  });
  const moved = (events: GameEvent[]) => events.filter((e) => e.type === 'rankChanged');

  it("follows the player's place as it moves", () => {
    const up = fameBy(100);
    expect(moved(play(up, inPub(up, 0), { type: 'activate', hotspot: 'bar' }))).toEqual([
      { type: 'rankChanged', ranking: 'charts', place: 3, was: 4 },
    ]);
    const down = fameBy(-100);
    expect(moved(play(down, inPub(down, 100), { type: 'activate', hotspot: 'bar' }))).toEqual([
      { type: 'rankChanged', ranking: 'charts', place: 4, was: 3 },
    ]);
  });

  it('says nothing when the place stays, or in a ranking with no player entry', () => {
    const little = fameBy(1);
    expect(moved(play(little, inPub(little, 0), { type: 'activate', hotspot: 'bar' }))).toEqual([]);
    const noPlayer = given([{ ...CHARTS, entries: CHARTS.entries.filter((e) => !('player' in e)) }], (copy) => {
      const bar = copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'bar');
      bar.interactions.unshift({ verb: 'look', effects: [{ changeStat: 'fame', by: 100 }] });
    });
    expect(moved(play(noPlayer, inPub(noPlayer, 0), { type: 'activate', hotspot: 'bar' }))).toEqual([]);
  });

  // Issue #541: changing a ScoreRow's name without changing place does not fire rankChanged.
  it('is unaffected when a score row name changes without changing place', () => {
    const withRowName = {
      id: 'charts',
      name: 'Charts',
      entries: [
        {
          id: 'dog',
          name: 'Elvis Parsley',
          score: [
            { when: [{ flag: 'poached-bark' }], value: 150, name: 'Elvis Parsley (with Bark Anthony)' },
            { value: 120 },
          ],
        },
        { id: 'paws', name: 'Paws', player: true, score: [{ value: { stat: 'fame' } }] },
      ],
    };
    const c = given([withRowName], (copy) => {
      const bar = copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'bar');
      bar.interactions.unshift({ verb: 'look', effects: [{ set: 'poached-bark', to: true }] });
    });
    expect(moved(play(c, inPub(c, 50), { type: 'activate', hotspot: 'bar' }))).toEqual([]);
  });
});

describe('rankings.json', () => {
  it('may be left out: no rankings', () => {
    expect(loadContent(files).rankings).toEqual({});
  });

  it("loads the rankings as Annie's export writes them", () => {
    // word-coach-annie's game-export test, "names schema 1.24 and writes the rankings to their own file".
    const annie = {
      id: 'charts',
      name: 'Charts',
      entries: [
        { id: 'paws', name: 'Paws', player: true, score: [{ value: { stat: 'fame' } }] },
        { id: 'dog', name: 'Dog', score: [{ when: [{ flag: 'fed' }], value: 0 }, { value: { stat: 'fame', plus: 50 } }] },
      ],
    };
    expect(given([annie]).rankings).toEqual({ charts: annie });
  });

  it('refuses unknown stats, characters, rankings and entries, duplicate ids, an entry both player and character, and a score with no rows', () => {
    const copy = structuredClone(files);
    copy['content/rankings.json'] = {
      rankings: [
        {
          id: 'charts',
          name: 'Charts',
          entries: [
            { id: 'a', name: 'A', character: 'nobody', score: [{ value: { stat: 'nothing' } }] },
            { id: 'a', name: 'B', player: true, character: 'bartender', score: [] },
            { id: 'c', name: 'C', player: true, score: [{ when: [{ rank: 'charts', entry: 'a', atMost: 1 }], value: 1 }, { value: 'high' }] },
          ],
        },
        { id: 'charts', name: 'Again', entries: [{ id: 'a', name: 'A', score: [{ value: 1 }] }] },
        { id: 'empty', name: 'Empty', entries: [] },
      ],
    };
    const bar = copy['content/rooms/pub.json'].hotspots[1];
    bar.interactions[0].when = [
      { rank: 'missing', entry: 'a', atMost: 1 },
      { rank: 'charts', entry: 'z', atMost: 1 },
      { rank: 'charts', entry: 'a', atMost: 0 },
    ];
    const issues = validateContent(copy);
    const file = 'content/rankings.json';
    expect(issues).toEqual([
      { file, field: 'rankings[0].entries[0].character', message: '"nobody" is not a known character' },
      { file, field: 'rankings[0].entries[0].score[0].value.stat', message: '"nothing" is not a known stat' },
      { file, field: 'rankings[0].entries[1].id', message: 'is used by another entry of the ranking' },
      { file, field: 'rankings[0].entries[1].character', message: "is left out of the player's entry: an entry is the player or a character, not both" },
      { file, field: 'rankings[0].entries[1].score', message: 'must list at least one score' },
      { file, field: 'rankings[0].entries[2].score[0].when', message: "can't have a rank condition" },
      { file, field: 'rankings[0].entries[2].score[1].value', message: 'must be a number or { stat, plus }' },
      { file, field: 'rankings[0].entries', message: 'may have only one player entry' },
      { file, field: 'rankings[1].id', message: 'is used by another ranking' },
      { file, field: 'rankings[2].entries', message: 'must list at least one entry' },
      { file: 'content/rooms/pub.json', field: 'hotspots[1].interactions[0].when[0].rank', message: '"missing" is not a known ranking' },
      { file: 'content/rooms/pub.json', field: 'hotspots[1].interactions[0].when[1].entry', message: '"z" is not an entry of the ranking "charts"' },
      { file: 'content/rooms/pub.json', field: 'hotspots[1].interactions[0].when[2].atMost', message: 'must be a place: a whole number from 1' },
    ]);
  });

  it('accepts optional ScoreRow.name and refuses empty or non-string ScoreRow.name (#541)', () => {
    const copy = structuredClone(files);
    copy['content/rankings.json'] = {
      rankings: [
        {
          id: 'charts',
          name: 'Charts',
          entries: [
            {
              id: 'dog',
              name: 'Elvis Parsley',
              score: [
                { when: [{ flag: 'poached' }], value: 150, name: 'Elvis Parsley (with Bark Anthony)' },
                { value: 100 },
              ],
            },
          ],
        },
      ],
    };
    expect(validateContent(copy)).toEqual([]);

    copy['content/rankings.json'].rankings[0].entries[0].score[0].name = '   ';
    copy['content/rankings.json'].rankings[0].entries[0].score[1].name = 42;
    expect(validateContent(copy).map((p) => `${p.field}: ${p.message}`)).toEqual([
      'rankings[0].entries[0].score[0].name: is empty',
      'rankings[0].entries[0].score[1].name: must be a string',
    ]);
  });
});

describe("the game's charts", () => {
  // progress spec, "Rankings": the charts always list ten acts, however many musicians join the band.
  it('lists ten acts with every charted musician in the band', () => {
    const game = loadContent();
    const charts = game.rankings.charts!;
    const musicians = charts.entries.flatMap((e) => (e.character !== undefined && e.character !== 'rival' ? [e.character] : []));
    const state: GameState = { ...newGame(game), act: '2', band: musicians.map((character) => ({ character, instrument: 'vocals' })) };
    expect(rankOf(game, state, charts).length).toBeGreaterThanOrEqual(10);
    expect(rankOf(game, newGame(game), charts).length).toBeGreaterThanOrEqual(10);
  });

  it('can be looked at online, on the Trending screen', () => {
    const board = loadContent().rooms.trending!.hotspots.find((h) => h.board === 'charts');
    expect(board?.size).toBe(10);
  });
});

describe("the game's charts", () => {
  // Act 3 canon: the cat is in hiding, presumed to have done away with the Song Master, so he is
  // off the Punland Charts, and Bark Anthony tops them with the stolen songs.
  const game = loadContent();
  const ranking = game.rankings.charts!;
  const top = (act: string) => rankOf(game, { ...newGame(game), act }, ranking);

  it('leave the cat off in Act 3, with the dog on top and the board still full', () => {
    const act3 = top('3');
    expect(act3.some(({ entry }) => entry.player)).toBe(false);
    expect(act3[0]!.entry.id).toBe('rival');
    expect(act3.length).toBeGreaterThanOrEqual(10);
  });

  it('keep the cat on them in Act 2', () => {
    expect(top('2').some(({ entry }) => entry.player)).toBe(true);
  });
});
