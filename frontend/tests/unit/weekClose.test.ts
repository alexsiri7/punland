// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../src/content';
import { type Content, type GameState, newGame } from '../../src/domain';
import { gatherDirectorInput } from '../../src/rules';
import { climbedChart, decideWeek, showNightRecap, type ShowNightFacts } from '../../src/rules/weekClose';
import { files } from './fixtures/content';

// What closing a week decides (#570, #571), apart from the reducer that plays it.

type Json = Record<string, any>;

function weekContent(director: boolean): Content {
  const json: Json = structuredClone(files);
  json['content/stats.json'].stats.push({ id: 'music', name: 'Music', start: 50 });
  json['content/rankings.json'] = {
    rankings: [
      {
        id: 'charts',
        name: 'Charts',
        entries: [
          { id: 'dog', name: 'Bark Anthony', score: [{ value: 100 }] },
          { id: 'paws', name: 'Paws', player: true, score: [{ value: { stat: 'music' } }] },
        ],
      },
    ],
  };
  json['content/weeks.json'] = {
    actions: 6,
    show: { room: 'street', hotspot: 'sign' },
    from: { act: json['content/acts.json'].acts[0].id },
    ...(director && { director: { ranking: 'charts', rival: 'dog', scores: ['music'], maxSwing: 15 } }),
  };
  return loadContent(json);
}

const content = weekContent(true);
const withMusic = (music: number, state: GameState = newGame(content)): GameState => ({
  ...state,
  stats: { ...state.stats, music },
});

describe('what the week brings', () => {
  const proposal = { moves: [{ kind: 'swing', stat: 'music', by: 5 }], news: ['The basement is still ringing.'] };

  it("takes the director's valid proposal", () => {
    expect(decideWeek(content, newGame(content), 1, proposal)).toEqual({
      moves: [expect.objectContaining({ kind: 'swing', stat: 'music', by: 5 })],
      news: ['The basement is still ringing.'],
      source: 'ai',
    });
  });

  it('judges the proposal by what the director was asked, not by how things stand now', () => {
    const state = newGame(content);
    const asked = gatherDirectorInput(content, state, 1);
    const input = { ...asked, legalMoves: { ...asked.legalMoves, swings: [] } };
    const asking: GameState = { ...state, weekClosing: { week: 1, status: 'asking', input, after: [] } };
    expect(decideWeek(content, asking, 1, proposal).moves).toEqual([]);
  });

  it('falls back to the seeded director without a valid proposal', () => {
    const decided = decideWeek(content, newGame(content), 1, null);
    expect(decided.source).toBe('fallback');
    expect(decided.news.length).toBeGreaterThan(0);
  });

  it('brings stock news and no moves in a game without a director', () => {
    const plain = weekContent(false);
    expect(decideWeek(plain, newGame(plain), 1, proposal)).toEqual({
      moves: [],
      news: ['Another week in Punland is in the books.'],
      source: 'content',
    });
  });
});

describe('the Show Night recap', () => {
  const quiet: ShowNightFacts = { freshSongLine: null, streetBuzz: 0, looks: 69, bandSize: 2, climbed: false };

  it('says nothing of a quiet night', () => {
    expect(showNightRecap(quiet)).toEqual([]);
  });

  it.each<[string, Partial<ShowNightFacts>, string]>([
    [
      'a fresh song',
      { freshSongLine: 'Strung with a golden hair' },
      'The crowd caught onto your new song and sang back "Strung with a golden hair".',
    ],
    [
      'a fresh song whose line has a digit',
      { freshSongLine: 'Room 9 again' },
      'The crowd caught onto your fresh song by the second chorus.',
    ],
    ['street buzz', { streetBuzz: 1 }, 'Folk who caught you busking on the High Street packed out the basement.'],
    ['looks', { looks: 70 }, 'A queue formed by the stage after the set—everyone wanted a selfie with {band}.'],
    ['a full band', { bandSize: 3 }, '{band} filled the basement stage—proper headliner energy.'],
    ['a climb', { climbed: true }, 'Word spread fast—{band} climbed the Punland Charts tonight.'],
  ])('tells of %s', (_, facts, line) => {
    expect(showNightRecap({ ...quiet, ...facts })).toEqual([line]);
  });
});

describe('climbing the chart', () => {
  it('is a better place than before the week closed, or than when the player last looked', () => {
    expect(climbedChart(content, withMusic(50), withMusic(150))).toBe(true);
    expect(climbedChart(content, withMusic(150), withMusic(150))).toBe(false);
    const looked: GameState = { ...withMusic(150), lastPlaces: { charts: { paws: 2, dog: 1 } } };
    expect(climbedChart(content, looked, looked)).toBe(true);
  });
});
