// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type GameState, newGame } from '../../../src/domain';
import { rankOf } from '../../../src/rules';

// Rankings (progress spec, "Rankings"; issue #403): entries placed by their scores, highest first,
// a tie going to the entry listed first, each score the first of its rows whose conditions hold.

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
