// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { GameSession } from '../../../src/app/session';
import { CROWD_LOOK_MS, stageBand } from '../../../src/app/stage';
import { loadContent } from '../../../src/content';
import { type FloorPoint, type GameState, newGame } from '../../../src/domain';
import { isPresent } from '../../../src/rules';

const content = loadContent();
const HENS = ['henny-lennox', 'cluck-berry', 'egg-sheeran', 'eggy-pop'];
const base = newGame(content);
/** Down in the Holding Pen in Act 3, Bark's show on. */
const show = (state: Partial<GameState>): GameState => ({
  ...base,
  act: '3',
  room: 'holding-pen',
  at: { ...content.rooms['holding-pen']!.start },
  ...state,
  flags: { ...base.flags, 'crows-agreed': true, 'first-show-played': true, 'bark-on-stage': true, 'bark-show-seen': true, ...state.flags },
});
const onStage = (state: GameState) =>
  content.rooms['holding-pen']!.hotspots.flatMap((h) =>
    'entity' in h.target && h.target.pose === 'play' && isPresent(content, state, h) ? [h.target.entity] : [],
  );

// Alex's dev-site report, 2026-12-27: "the band we used to have is now Bark's band, so they should be on stage".
// Scenes spec, "Playing on stage". Scenario: Bark's band
describe("Bark's band in Act 3", () => {
  const taken = Object.fromEntries(HENS.map((hen) => [`bark-took-${hen}`, true]));

  it('has the Co-op hens he poached on stage, and only those', () => {
    expect(onStage(show({ flags: taken })).sort()).toEqual([...HENS].sort());
    expect(onStage(show({}))).toEqual([]);
    expect(onStage(show({ flags: { 'bark-took-eggy-pop': true, 'bark-took-kurt-cobbain': true } })).sort()).toEqual(['eggy-pop', 'kurt-cobbain']);
  });

  it('has them on stage in a game saved before he poached hens, still in the band', () => {
    expect(onStage(show({ band: [{ character: 'eggy-pop', instrument: 'drums' }] as GameState['band'] }))).toEqual(['eggy-pop']);
  });

  it('plays while he performs, each on their own instrument', () => {
    const loops: Record<string, string | null> = {};
    const band = stageBand(new GameSession(content, show({ flags: taken }), { save: async () => {} }), {
      perform: (hotspot, clip) => void (loops[hotspot] = clip),
    });
    band.shown();
    expect(loops).toEqual({});
    band.event({ type: 'performed', who: 'rival', perform: 'strum' });
    expect(loops).toEqual({ 'stage-henny-lennox': 'keys', 'stage-cluck-berry': 'bass', 'stage-egg-sheeran': 'strum', 'stage-eggy-pop': 'drum' });
  });
});

// "looking at a corner of the crowd... he should change from one end to another."
// Scenes spec, "Playing to the whole crowd". Scenario: Bark works the crowd
describe('a performer on a stage', () => {
  const play = (still: boolean) => {
    const at: FloorPoint = { x: -0.1, y: -2.8 };
    const looks: number[] = [];
    const faced: string[][] = [];
    const session = new GameSession(content, show({ placed: { 'holding-pen/rival': at } }), { save: async () => {} });
    const band = stageBand(
      session,
      {
        perform: () => {},
        turnToward: (who, to) => void (who === 'rival' && to !== 'camera' && looks.push(Math.round((to.x - at.x) * 10) / 10)),
        face: (...who) => void faced.push(who),
      },
      () => still,
    );
    band.event({ type: 'performed', who: 'rival', perform: 'strum' });
    const on = (ms: number) => {
      for (let t = 0; t < ms; t += 50) band.frame(50);
    };
    return { band, looks, faced, on };
  };

  it('looks over the crowd from one end to the other and back, the player watching, until he stops', () => {
    const { band, looks, faced, on } = play(false);
    on(CROWD_LOOK_MS * 5);
    expect(looks.slice(0, 5)).toEqual([0, -2.3, 0, 2.3, 0]);
    expect(faced).toEqual([['player', 'rival']]);
    band.event({ type: 'performed', who: 'rival', perform: null });
    const before = looks.length;
    on(CROWD_LOOK_MS * 2);
    expect(looks).toHaveLength(before);
  });

  it('with reduced motion, faces the middle of it', () => {
    const { looks, on } = play(true);
    on(CROWD_LOOK_MS * 4);
    expect(looks).toEqual([0]);
  });
});
