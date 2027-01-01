import { describe, expect, it, vi } from 'vitest';
import { loadContent } from '../../../src/content';
import { type Conversation, type GameEvent, type HotspotId, type RoomId, newGame } from '../../../src/domain';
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

  it('keeps a 1-on-1 conversation (no title) as 1-on-1 until a guest speaker actually speaks', () => {
    vi.useFakeTimers();
    try {
      const pubId = 'pub' as RoomId;
      const pub = content.rooms[pubId]!;
      const bartender = pub.hotspots.find((h) => h.id === 'bartender')!;
      const goatHotspot = pub.hotspots.find((h) => 'entity' in h.target && h.target.entity === 'pub-regular-goat')!;
      const customContent = structuredClone(content);
      (customContent.conversations as Record<string, Conversation>)['bartender-offline'] = {
        id: 'bartender-offline' as never,
        character: 'bartender' as never,
        entry: 'hi',
        nodes: {
          hi: { id: 'hi', type: 'line', speaker: 'bartender' as never, text: 'Evening.', next: 'ask' },
          ask: {
            id: 'ask',
            type: 'choice',
            options: [
              { text: 'Ask about the goat', next: 'goat-chimes-in' },
              { text: 'Leave', next: null },
            ],
          },
          'goat-chimes-in': {
            id: 'goat-chimes-in',
            type: 'line',
            speaker: 'pub-regular-goat' as never,
            text: 'Hey, I heard that!',
            next: 'ask',
          },
        },
      };

      const session = new GameSession(
        customContent,
        { ...newGame(customContent), act: '1', room: pubId, at: { ...bartender.walkTo } },
        { save: async () => {} },
      );
      session.offline = () => true;

      const closeUps: { on: string | null; group: readonly string[] | undefined }[] = [];
      frameShots(session, (on, group) => closeUps.push({ on, group }));

      const events: GameEvent[] = [];
      const unsub = session.subscribe((e) => events.push(e));
      session.dispatch({ type: 'activate', hotspot: 'bartender' as HotspotId });
      for (let i = 0; i < 60 && (session.state.walk || session.state.cue); i += 1) {
        const dt = session.state.cue ? session.state.cue.ms + 1 : 200;
        session.dispatch({ type: 'tick', dtMs: dt });
        vi.advanceTimersByTime(dt);
      }

      // Starts 1-on-1: no upfront participants, single close-up on bartender
      const started = events.find((e) => e.type === 'chatStarted');
      expect(started).toEqual({ type: 'chatStarted', character: 'bartender' });
      expect(closeUps.at(-1)).toEqual({ on: 'bartender', group: undefined });

      // Pick the option where the goat chimes in: guest is framed only while speaking
      session.dispatch({ type: 'choose', option: 0 });
      for (let i = 0; i < 30 && session.state.cue; i += 1) {
        session.dispatch({ type: 'tick', dtMs: 500 });
        vi.advanceTimersByTime(500);
      }
      vi.advanceTimersByTime(5000);
      unsub();

      expect(closeUps.some((c) => c.on === 'bartender' && c.group?.includes(goatHotspot.id))).toBe(true);
      // Back at the choice menu, returns to just the bartender
      expect(closeUps.at(-1)).toEqual({ on: 'bartender', group: undefined });
    } finally {
      vi.useRealTimers();
    }
  });
});
