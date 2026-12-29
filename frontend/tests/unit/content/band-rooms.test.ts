import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type GameState, newGame, type RoomId, stageCoords } from '../../../src/domain';
import { isPresent } from '../../../src/rules';

// The band is drawn by one hotspot per member in each room that shows it, so a character who can
// join but has no hotspot there is in the band and nowhere to be seen (the Co-op's hens, dev-site
// report cmy65wxzy000m01mzrd6w7bl3).
describe('the rooms that show the band', () => {
  const content = loadContent();
  const ROOMS: Record<string, Pick<GameState, 'act' | 'flags'>> = {
    'holding-pen': { act: '2', flags: { 'band-on-stage': true } },
    'rehearsal-room': { act: '2', flags: {} },
    'photo-booth': { act: '2', flags: { 'photo-shoot': true } },
    'photo-booth-later': { act: '4-online', flags: {} },
    backstage: { act: '4-band', flags: {} },
    stadium: { act: '4-band', flags: {} },
    'band-stage': { act: '2', flags: {} },
    feed: { act: '2', flags: {} },
  };
  const players = Object.values(content.characters).filter((c) => (c.plays ?? []).length > 0);

  it('has the hens among the players', () => {
    expect(players.map((c) => c.id)).toEqual(
      expect.arrayContaining(['egg-sheeran', 'eggy-pop', 'cluck-berry', 'henny-lennox']),
    );
  });

  const inBand = (ids: readonly string[]) =>
    players
      .filter((c) => ids.includes(c.id))
      .map((c) => ({ character: c.id, instrument: c.plays![0]!.instrument }));
  /** The hotspots that draw a player in the room, by who they draw, with this band. */
  const shown = (id: string, band: readonly string[], more: Partial<GameState> = {}) => {
    const state = { ...newGame(content), ...ROOMS[id]!, ...more, room: id, band: inBand(band) } as GameState;
    return content.rooms[id as RoomId]!.hotspots.flatMap((h) =>
      'entity' in h.target && players.some((c) => c.id === (h.target as { entity: string }).entity) && isPresent(content, state, h)
        ? [{ hotspot: h.id, entity: h.target.entity as string, at: h.target.at }]
        : [],
    );
  };
  const HENS = ['egg-sheeran', 'eggy-pop', 'cluck-berry', 'henny-lennox'];

  for (const id of Object.keys(ROOMS)) {
    it(`shows every member once in ${id}`, () => {
      for (const c of players)
        expect(shown(id, [c.id]).filter((h) => h.entity === c.id), `${c.id} in ${id}`).toHaveLength(1);
    });

    it(`shows no hen who has not joined in ${id}`, () => {
      expect(shown(id, []).filter((h) => HENS.includes(h.entity))).toEqual([]);
    });
  }

  it('puts a hen in the band on stage only, not in the show-night crowd too', () => {
    const night: Partial<GameState> = {
      flags: { 'band-on-stage': true, 'prime-slot-booked': true },
      stats: { ...newGame(content).stats, 'music-quality': 100_000 },
    };
    const crowd = ['fan-egg', 'fan-henny'];
    const without = shown('holding-pen', [], night).map((h) => h.hotspot);
    expect(without).toEqual(expect.arrayContaining(crowd));
    const joined = shown('holding-pen', HENS, night);
    for (const hen of HENS) expect(joined.filter((h) => h.entity === hen), hen).toHaveLength(1);
  });

  it('stands no hen inside another member', () => {
    const everyone = players.map((c) => c.id);
    for (const id of Object.keys(ROOMS)) {
      if (id === 'band-stage') continue; // Placed by stageCoords, below.
      const spots = shown(id, everyone);
      for (const a of spots.filter((h) => HENS.includes(h.entity)))
        for (const b of spots) {
          if (a.entity === b.entity) continue;
          const [p, q] = [a.at as { x: number; z?: number; y?: number }, b.at as { x: number; z?: number; y?: number }];
          const apart = Math.hypot(p.x - q.x, (p.z ?? p.y ?? 0) - (q.z ?? q.y ?? 0));
          expect(apart, `${a.entity} and ${b.entity} in ${id}`).toBeGreaterThan(0.2);
        }
    }
  });

  it('gives everyone on the Band Stage a spot of their own, past the six slots too', () => {
    const coords = stageCoords(inBand(players.map((c) => c.id)) as GameState['band']);
    expect(Object.keys(coords)).toHaveLength(players.length + 1);
    const spots = Object.entries(coords);
    for (const [i, [a, p]] of spots.entries())
      for (const [b, q] of spots.slice(i + 1))
        expect(Math.hypot(p.x - q.x, p.y - q.y), `${a} and ${b}`).toBeGreaterThan(0.45);
  });
});
