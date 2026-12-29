// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { bandPage } from '../../../src/app/game';
import { loadContent } from '../../../src/content';
import { type Command, type GameState, newGame } from '../../../src/domain';
import { apply, isPresent } from '../../../src/rules';
import { having, hotspotIn, linesOf } from './files';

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

  it('sends the quit messages for a band of nobody but the hens', () => {
    const hens = musicians.filter(({ character }) => ['henny-lennox', 'cluck-berry', 'egg-sheeran', 'eggy-pop'].includes(character));
    const room = 'literal-village';
    const home = play({ ...act3, band: hens, room, at: { ...content.rooms[room]!.start } }, { type: 'begin' });
    expect(home.band).toEqual([]);
    expect(home.flags['band-quit-msgs']).toBe(true);
  });

  it('stands no member beside the page, even in a game that still has them in the band', () => {
    const members = content.rooms['feed']!.hotspots.filter((h) => h.id.startsWith('member-'));
    const present = (act: string) => members.filter((h) => isPresent(content, { ...act2, room: 'feed', act } as GameState, h)).length;
    expect(present('2')).toBe(musicians.length);
    expect(present('3')).toBe(0);
  });

  it('says on a look at the page that they have gone, whatever the band wore', () => {
    const page = content.rooms['feed']!.hotspots.find((h) => h.id === 'page')!;
    const state: GameState = { ...act3, room: 'feed', at: { ...page.walkTo! }, bandName: 'Bandy', stats: { ...act3.stats, looks: 400 } };
    const said: string[] = [];
    let step = apply(content, state, { type: 'activate', hotspot: 'page' });
    for (let guard = 0; guard < 400; guard++) {
      for (const event of step.events) if (event.type === 'said') said.push(event.line);
      if (!step.state.walk && !step.state.cue) break;
      step = apply(content, step.state, { type: 'tick', dtMs: 100 });
    }
    expect(said).toEqual(linesOf(having(hotspotIn(content, 'feed', 'page').interactions, { act: '3' })));
  });
});
