// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { bandPage } from '../../src/app/game';
import { loadContent } from '../../src/content';
import { type Command, type GameState, newGame } from '../../src/domain';
import { apply } from '../../src/rules';

const content = loadContent();

/** `state` after the command, and whatever plays because of it, is over. */
function play(state: GameState, command: Command): GameState {
  let step = apply(content, state, command);
  for (let guard = 0; (step.state.walk || step.state.cue) && guard < 4000; guard++) {
    step = apply(content, step.state, { type: 'tick', dtMs: 100 });
  }
  return step.state;
}

// Alex's dev-site report, 2026-12-27: "The band page should show no one in act 3. Everyone is gone."
describe('the band in Act 3', () => {
  const musicians = Object.entries(content.characters).flatMap(([character, { plays }]) =>
    plays?.length ? [{ character, instrument: plays[0]!.instrument }] : [],
  );
  const base = newGame(content);
  const act2: GameState = {
    ...base,
    act: '2',
    room: 'pub',
    at: { ...content.rooms['pub']!.start },
    band: musicians,
    flags: { ...base.flags, 'page-made': true },
  };
  const act3 = play(act2, { type: 'devGoal', goal: 'star-act2', reached: true });

  it("shows nobody in the page's photo frames, the player neither", () => {
    expect(bandPage({ content, state: act2 }).faces).not.toEqual([]);
    expect(act3.act).toBe('3');
    expect(bandPage({ content, state: act3 }).faces).toEqual([]);
  });

  it('takes every musician the player can recruit, the Co-op hens too, and gives them back in Act 4', () => {
    const room = 'literal-village';
    const home = play({ ...act3, room, at: { ...content.rooms[room]!.start } }, { type: 'begin' });
    expect(musicians.map(({ character }) => character)).toEqual(expect.arrayContaining(['henny-lennox', 'cluck-berry', 'egg-sheeran', 'eggy-pop']));
    expect(home.band).toEqual([]);
    expect(home.flags['band-quit-msgs']).toBe(true);

    let act4 = home;
    for (const goal of ['find-out', 'clear-name', 'play-prime-slot']) act4 = play(act4, { type: 'devGoal', goal, reached: true });
    expect(act4.act).toBe('4');
    expect(act4.band.map(({ character }) => character).sort()).toEqual(musicians.map(({ character }) => character).sort());
  });
});
