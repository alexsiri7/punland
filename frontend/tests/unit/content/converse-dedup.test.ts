import { describe, expect, it } from 'vitest';
import {
  type CharacterId,
  type Content,
  type ConversationId,
  type GameEvent,
  type HotspotId,
  type RoomId,
  newGame,
} from '../../../src/domain';
import { apply } from '../../../src/rules';
import { loadContent } from '../../../src/content';

const baseContent: Content = loadContent();

function runCommand(
  content: Content,
  state: ReturnType<typeof newGame>,
  cmd: Parameters<typeof apply>[2],
  events: GameEvent[],
) {
  const step = apply(content, state, cmd);
  events.push(...step.events);
  let cur = step.state;
  for (let i = 0; i < 60 && (cur.cue || cur.walk); i += 1) {
    const dtMs = cur.cue ? cur.cue.ms + 1 : 500;
    const tick = apply(content, cur, { type: 'tick', dtMs });
    events.push(...tick.events);
    cur = tick.state;
  }
  return cur;
}

describe('converse duplicate-option suppression', () => {
  it('suppresses a start option matching a leading { say, to } cutscene line, and clears on leave', () => {
    const copId = 'cop' as CharacterId;
    const convId = 'leading-test' as ConversationId;
    const roomId = 'coach-station' as RoomId;
    const copHotspot = baseContent.rooms[roomId]!.hotspots.find((h) => h.id === 'cop')!;
    const testContent: Content = {
      ...baseContent,
      conversations: {
        ...baseContent.conversations,
        [convId]: {
          id: convId,
          character: copId,
          entry: 'start',
          nodes: {
            start: {
              id: 'start',
              type: 'choice',
              options: [
                { text: "I'm Paws Anka, and I want to be a star!", next: 'reply' },
                { text: 'Where do musicians play?', next: null },
              ],
            },
            reply: { id: 'reply', type: 'line', speaker: copId, text: 'Sure kid.', next: 'start' },
          },
        },
      },
      rooms: {
        ...baseContent.rooms,
        [roomId]: {
          ...baseContent.rooms[roomId]!,
          hotspots: [
            ...baseContent.rooms[roomId]!.hotspots.filter((h) => h.id !== 'cop'),
            {
              ...copHotspot,
              interactions: [
                {
                  verb: 'talk',
                  effects: [
                    { say: "Hi, I'm Paws Anka, and I want to be a star!", to: copId },
                    { converse: convId },
                  ],
                },
              ],
            },
          ],
        },
      },
    };

    const events: GameEvent[] = [];
    const s0 = { ...newGame(testContent), room: roomId, at: copHotspot.walkTo };
    const s1 = runCommand(testContent, s0, { type: 'activate', hotspot: 'cop' as HotspotId }, events);
    const offer = [...events].reverse().find((e) => e.type === 'choiceOffered');
    expect(offer?.type === 'choiceOffered' ? offer.options : []).toEqual(['Where do musicians play?']);

    // Leaving clears saidInChat.
    const s2 = runCommand(testContent, s1, { type: 'choose', option: 0 }, events);
    expect(s2.saidInChat).toBeUndefined();
    expect(s2.chat).toBeUndefined();
  });
});
