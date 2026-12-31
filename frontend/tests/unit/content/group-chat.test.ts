import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type GameEvent, type HotspotId, type RoomId, newGame } from '../../../src/domain';
import { frameShots } from '../../../src/app/framing';
import { GameSession } from '../../../src/app/session';

const content = loadContent();

describe('group chat mode (Three Crows table)', () => {
  it('emits chatStarted with all three crow participants and keeps room framing instead of 1-on-1 close-up', () => {
    const pubId = 'pub' as RoomId;
    const pub = content.rooms[pubId]!;
    const edgar = pub.hotspots.find((h) => h.id === 'second-crow')!;
    const session = new GameSession(
      content,
      { ...newGame(content), act: '1', room: pubId, at: { ...edgar.walkTo } },
      { save: async () => {} },
    );

    const closeUps: (string | null)[] = [];
    const faced: [string, string][] = [];
    frameShots(
      session,
      (h) => closeUps.push(h),
      (h, toward) => faced.push([h, toward]),
    );

    const events: GameEvent[] = [];
    const unsub = session.subscribe((e) => events.push(e));
    session.dispatch({ type: 'activate', hotspot: 'second-crow' as HotspotId });
    for (let i = 0; i < 60 && (session.state.walk || session.state.cue); i += 1) {
      session.dispatch({ type: 'tick', dtMs: session.state.cue ? session.state.cue.ms + 1 : 200 });
    }
    unsub();

    const started = events.find((e) => e.type === 'chatStarted');
    expect(started?.type === 'chatStarted' ? started.participants : []).toEqual(
      expect.arrayContaining(['sheryl-caw', 'second-crow', 'third-crow']),
    );
    // Group chat keeps the wider room view (never crops to a single crow).
    expect(closeUps.filter((c) => c !== null)).toEqual([]);
    // All three crows turn to face Paws.
    expect(faced).toEqual(
      expect.arrayContaining([
        ['sheryl-caw', 'player'],
        ['second-crow', 'player'],
        ['third-crow', 'player'],
      ]),
    );
  });
});
