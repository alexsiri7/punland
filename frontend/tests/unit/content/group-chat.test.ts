import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type GameEvent, type HotspotId, type RoomId, newGame } from '../../../src/domain';
import { frameShots } from '../../../src/app/framing';
import { GameSession } from '../../../src/app/session';

const content = loadContent();

describe('group chat mode (Three Crows table)', () => {
  it('emits chatStarted with all three crow participants under their own title, and frames them all with the player', () => {
    const pubId = 'pub' as RoomId;
    const pub = content.rooms[pubId]!;
    const edgar = pub.hotspots.find((h) => h.id === 'second-crow')!;
    const session = new GameSession(
      content,
      { ...newGame(content), act: '1', room: pubId, at: { ...edgar.walkTo } },
      { save: async () => {} },
    );

    const closeUps: { on: string | null; group: readonly string[] | undefined }[] = [];
    const faced: [string, string][] = [];
    frameShots(
      session,
      (on, group) => closeUps.push({ on, group }),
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
    // The panel is headed with what the three call themselves, not their three names.
    expect(started).toMatchObject({ title: 'The Three Crows' });
    // One shot of all three with Paws, never of a single crow.
    expect(closeUps).toHaveLength(1);
    expect(closeUps[0]!.on).toBe('second-crow');
    expect([...closeUps[0]!.group!].sort()).toEqual(['second-crow', 'sheryl-caw', 'third-crow']);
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
