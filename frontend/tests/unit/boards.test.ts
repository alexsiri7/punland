// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent, validateContent } from '../../src/content';
import { type Content, type GameEvent, type GameState, newGame } from '../../src/domain';
import { apply, BOARD_SIZE, type Command } from '../../src/rules';
import { files } from './fixtures/content';

// Ranking boards (progress spec, "Ranking boards"; issue #404): a hotspot whose `board` names a
// ranking shows its chart when looked at, and a `showRanking` effect shows one from a cutscene,
// the effects after it waiting until the player closes it.

const CHARTS = {
  id: 'charts',
  name: 'Charts',
  entries: [
    { id: 'crows', name: 'The Crows', score: [{ value: 120 }] },
    { id: 'hum', name: 'The Hum', score: [{ value: 60 }] },
    { id: 'paws', name: 'Paws', player: true, score: [{ value: { stat: 'fame' } }] },
  ],
};

/** The fixture with the charts, the street's sign a board of them after `edit`. */
function given(edit: (copy: Record<string, any>) => void = () => {}): Content {
  const copy = structuredClone(files);
  copy['content/rankings.json'] = { rankings: [CHARTS] };
  edit(copy);
  return loadContent(copy);
}
const sign = (copy: Record<string, any>) => copy['content/rooms/street.json'].hotspots.find((h: { id: string }) => h.id === 'sign');

function play(c: Content, state: GameState, command: Command): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  let step = apply(c, state, command);
  events.push(...step.events);
  while (step.state.walk || step.state.cue) {
    step = apply(c, step.state, { type: 'tick', dtMs: 50 });
    events.push(...step.events);
  }
  return { state: step.state, events };
}
const start = (c: Content, fame = 80): GameState => ({ ...newGame(c), stats: { fame, skill: 1 } });
const said = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'said' ? [e.line] : []));

describe('a board hotspot', () => {
  // Scenario: Reading the charts
  it('shows the chart after its own look, placed as things stand', () => {
    const c = given((copy) => Object.assign(sign(copy), { board: 'charts' }));
    const { state, events } = play(c, start(c), { type: 'activate', hotspot: 'sign' });
    expect(said(events)).toEqual(['A sign.']);
    expect(events).toContainEqual({ type: 'boardShown', ranking: 'charts' });
    expect(state.board?.name).toBe('Charts');
    expect(state.board?.places).toEqual([
      { place: 1, name: 'The Crows' },
      { place: 2, name: 'Paws', player: true },
      { place: 3, name: 'The Hum' },
    ]);
  });

  it('shows the top `size`, and the player below them on a line of their own', () => {
    const c = given((copy) => Object.assign(sign(copy), { board: 'charts', size: 1 }));
    const { state } = play(c, start(c, 10), { type: 'activate', hotspot: 'sign' });
    expect(state.board?.places).toEqual([
      { place: 1, name: 'The Crows' },
      { place: 3, name: 'Paws', player: true },
    ]);
  });

  it('takes no other input until it is closed', () => {
    const c = given((copy) => Object.assign(sign(copy), { board: 'charts' }));
    const { state } = play(c, start(c), { type: 'activate', hotspot: 'sign' });
    expect(apply(c, state, { type: 'walk', to: { x: 300, y: 550 } }).state).toBe(state);
    const closed = apply(c, state, { type: 'closeBoard' });
    expect(closed.state.board).toBeUndefined();
    expect(closed.events).toContainEqual({ type: 'boardClosed', ranking: 'charts' });
  });

  it('shows ten places unless it says', () => {
    expect(BOARD_SIZE).toBe(10);
  });

  // Issue #606: `{protagonist}` and `{band}` substitute in ranking title and entry names.
  it('substitutes {protagonist} and {band} in chart title and entry names', () => {
    const c = given((copy) => {
      copy['content/characters.json'].protagonist.name = 'Paws Anka';
      copy['content/rankings.json'] = {
        rankings: [
          {
            id: 'charts',
            name: "{protagonist}'s Charts ({band})",
            entries: [
              { id: 'crows', name: 'The Crows', score: [{ value: 120 }] },
              { id: 'paws', name: '{protagonist}', player: true, score: [{ value: 90 }] },
              { id: 'band-entry', name: '{band}', score: [{ value: 60 }] },
            ],
          },
        ],
      };
      Object.assign(sign(copy), { board: 'charts' });
    });

    const unnamed = play(c, start(c), { type: 'activate', hotspot: 'sign' });
    expect(unnamed.state.board?.name).toBe("Paws Anka's Charts (the band)");
    expect(unnamed.state.board?.places).toEqual([
      { place: 1, name: 'The Crows' },
      { place: 2, name: 'Paws Anka', player: true },
      { place: 3, name: 'the band' },
    ]);

    const named = play(c, { ...start(c), bandName: 'The Alley Cats' }, { type: 'activate', hotspot: 'sign' });
    expect(named.state.board?.name).toBe("Paws Anka's Charts (The Alley Cats)");
    expect(named.state.board?.places).toEqual([
      { place: 1, name: 'The Crows' },
      { place: 2, name: 'Paws Anka', player: true },
      { place: 3, name: 'The Alley Cats' },
    ]);
  });

  // Issue #541: ScoreRow.name overrides entry name on board and showRanking, with {protagonist}/{band} substitution.
  it('shows ScoreRow.name when in force on board and showRanking, applying {protagonist} and {band}', () => {
    const c = given((copy) => {
      copy['content/characters.json'].protagonist.name = 'Paws Anka';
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
                  { when: [{ flag: 'poached-bark' }], value: 150, name: 'Elvis Parsley (with Bark Anthony)' },
                  { value: 120 },
                ],
              },
              {
                id: 'paws',
                name: '{protagonist}',
                player: true,
                score: [
                  { when: [{ flag: 'headlining' }], value: 200, name: '{protagonist} & {band}' },
                  { value: 80 },
                ],
              },
            ],
          },
        ],
      };
      Object.assign(sign(copy), { board: 'charts' });
      copy['content/rooms/street.json'].hotspots[0].interactions = [
        { verb: 'look', effects: [{ showRanking: 'charts' }] },
      ];
    });

    // Default rows in force: entry names shown.
    const initial = play(c, start(c), { type: 'activate', hotspot: 'sign' });
    expect(initial.state.board?.places).toEqual([
      { place: 1, name: 'Elvis Parsley' },
      { place: 2, name: 'Paws Anka', player: true },
    ]);

    // Flag switches both rows: row names override entry names, with {protagonist}/{band} substitution.
    const switched = play(
      c,
      { ...start(c), flags: { 'poached-bark': true, headlining: true } },
      { type: 'activate', hotspot: 'sign' },
    );
    expect(switched.state.board?.places).toEqual([
      { place: 1, name: 'Paws Anka & the band', player: true },
      { place: 2, name: 'Elvis Parsley (with Bark Anthony)' },
    ]);

    // Named band + showRanking effect.
    const viaEffect = play(
      c,
      { ...start(c), flags: { 'poached-bark': true, headlining: true }, bandName: 'The Alley Cats' },
      { type: 'activate', hotspot: c.rooms.street!.hotspots[0]!.id },
    );
    expect(viaEffect.state.board?.places).toEqual([
      { place: 1, name: 'Paws Anka & The Alley Cats', player: true },
      { place: 2, name: 'Elvis Parsley (with Bark Anthony)' },
    ]);
  });
});

describe('showRanking', () => {
  // Scenario: The charts in a cutscene
  it('waits with the effects after it until the chart is closed', () => {
    const c = given((copy) => {
      sign(copy).interactions = [{ verb: 'look', effects: [{ say: 'Before.' }, { showRanking: 'charts' }, { say: 'After.' }] }];
    });
    const open = play(c, start(c), { type: 'activate', hotspot: 'sign' });
    expect(said(open.events)).toEqual(['Before.']);
    expect(open.state.board?.ranking).toBe('charts');
    const closed = play(c, open.state, { type: 'closeBoard' });
    expect(said(closed.events)).toEqual(['After.']);
    expect(closed.state.board).toBeUndefined();
  });

  it('is not saved with the game', () => {
    const c = given((copy) => {
      sign(copy).interactions = [{ verb: 'look', effects: [{ showRanking: 'charts' }] }];
    });
    const { state } = play(c, start(c), { type: 'activate', hotspot: 'sign' });
    expect(state.board).toBeDefined();
    expect(JSON.stringify(newGame(c))).not.toContain('board');
  });
});

describe('validateContent: boards', () => {
  const problems = (edit: (copy: Record<string, any>) => void) => {
    const copy = structuredClone(files);
    copy['content/rankings.json'] = { rankings: [CHARTS] };
    edit(copy);
    return validateContent(copy).map((p) => `${p.field}: ${p.message}`);
  };

  it('accepts a board and a showRanking', () => {
    expect(
      problems((copy) => {
        Object.assign(sign(copy), { board: 'charts', size: 5 });
        sign(copy).interactions[0].effects.push({ showRanking: 'charts', size: 3 });
      }),
    ).toEqual([]);
  });

  it('refuses an unknown ranking, a size that is not a whole number, and a size with no board', () => {
    const found = problems((copy) => {
      Object.assign(sign(copy), { board: 'nope', size: 0 });
      copy['content/rooms/street.json'].hotspots[0].size = 2;
      sign(copy).interactions[0].effects.push({ showRanking: 'charts', size: 1.5, at: 1 });
    });
    expect(found.some((p) => p.includes('board') && p.includes('nope'))).toBe(true);
    expect(found.filter((p) => p.includes('whole number, 1 or more'))).toHaveLength(2);
    expect(found.some((p) => p.includes('goes only with board'))).toBe(true);
    expect(found.some((p) => p.includes('is not part of a showRanking'))).toBe(true);
  });
});
