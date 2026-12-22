import { describe, expect, it } from 'vitest';
import { calling } from '../../src/app/calls';
import { GameSession } from '../../src/app/session';
import { thinking } from '../../src/app/think';
import { newGame, THINK_AFTER_MS } from '../../src/domain';
import { apply } from '../../src/rules';
import { editedRoom } from './fixtures/content';

// Scenes spec: "Voices calling from a part of the room" (schema 1.102).

const given = editedRoom('street', (room) => {
  room.calls = [{ by: 'busker', from: 'sign', say: ['Psst!', 'Pspsps.'], every: 10, when: [{ not: { flag: 'went' } }] }];
});
const start = { ...newGame(given), room: 'street' };

function playing() {
  const game = new GameSession(given, start, { save: async () => {} });
  const heard: string[] = [];
  game.subscribe((event) => {
    if (event.type === 'said' && event.call) heard.push(event.line);
  });
  return { game, heard };
}

describe('voices calling from a part of the room', () => {
  it('call every so often, their lines in turn, but not over a line', () => {
    const { game, heard } = playing();
    let up = false;
    const calls = calling(game, () => up);
    const play = (ms: number) => {
      for (let t = 0; t < ms; t += 100) calls.frame(100);
    };
    play(9_900);
    expect(heard).toEqual([]);
    play(100);
    expect(heard).toEqual(['Psst!']);
    up = true;
    play(30_000);
    expect(heard).toHaveLength(1);
    up = false;
    play(20_000);
    expect(heard).toEqual(['Psst!', 'Pspsps.', 'Psst!']);
  });

  it('are quiet in a cutscene or a chat, and once their conditions no longer hold', () => {
    const call = { type: 'call', call: 0, n: 0 } as const;
    expect(apply(given, start, call).events).toEqual([{ type: 'said', line: 'Psst!', by: 'busker', call: true }]);
    expect(apply(given, { ...start, talking: 'busker' }, call).events).toEqual([]);
    expect(apply(given, { ...start, cue: { ms: 100, effects: [], hotspot: null } }, call).events).toEqual([]);
    expect(apply(given, { ...start, flags: { went: true } }, call).events).toEqual([]);
  });

  it("do not put off the cat's own thoughts", () => {
    const { game } = playing();
    let thoughts = 0;
    game.subscribe((event) => {
      if (event.type === 'said' && event.thought) thoughts += 1;
    });
    const think = thinking(game, () => false);
    const calls = calling(game, () => false);
    for (let t = 0; t < THINK_AFTER_MS; t += 100) {
      calls.frame(100);
      think.frame(100);
    }
    expect(thoughts).toBe(1);
  });

  it('must come from a hotspot of the room', () => {
    expect(() =>
      editedRoom('street', (room) => {
        room.calls = [{ by: 'busker', from: 'nowhere', say: ['Psst!'], every: 10 }];
      }),
    ).toThrow(/no hotspot of the room/);
  });
});
