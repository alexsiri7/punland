import { describe, expect, it } from 'vitest';
import { loadContent } from '../../src/content';
import { type GameState, newGame, type RoomId } from '../../src/domain';
import { isPresent } from '../../src/rules';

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

  for (const [id, at] of Object.entries(ROOMS))
    it(`shows every member once in ${id}`, () => {
      const room = content.rooms[id as RoomId]!;
      for (const c of players) {
        const state = {
          ...newGame(content),
          ...at,
          room: id,
          band: [{ character: c.id, instrument: c.plays![0]!.instrument }],
        } as GameState;
        const shown = room.hotspots.filter(
          (h) => 'entity' in h.target && h.target.entity === c.id && isPresent(content, state, h),
        );
        expect(shown, `${c.id} in ${id}`).toHaveLength(1);
      }
    });
});
