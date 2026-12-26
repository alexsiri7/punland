import { describe, expect, it } from 'vitest';
import {
  BEAT_MS,
  type Effect,
  type ObjectId,
  type RoomId,
} from '../../src/domain';
import { beats } from '../../src/rules/beats';

// Requirement: Beats one at a time (scenes spec).
describe('beats', () => {
  const pause = { wait: BEAT_MS, beat: true };

  it('A sound, then a line: the line comes a moment after the sound', () => {
    const effects: Effect[] = [{ sound: 'sfx/door' }, { say: 'Who is it?' }];
    expect(beats(effects)).toEqual([
      { sound: 'sfx/door' },
      pause,
      { say: 'Who is it?' },
    ]);
  });

  it('Picking up a guitar and strumming: one beat, then a pause before what comes next', () => {
    const effects: Effect[] = [
      { hold: 'guitar' as ObjectId },
      { perform: 'strum' },
      { sound: 'sfx/crowd-cheer' },
    ];
    expect(beats(effects)).toEqual([
      { hold: 'guitar' as ObjectId },
      { perform: 'strum' },
      pause,
      { sound: 'sfx/crowd-cheer' },
    ]);
  });

  it('The whole band waves: together, and one pause after them all', () => {
    const wave = (by?: string) => ({ gesture: 'wave', ...(by && { by }) }) as Effect;
    const line: Effect = { say: 'Cheese!' };
    expect(beats([wave('bob'), wave('elvis'), wave(), line])).toEqual([wave('bob'), wave('elvis'), wave(), pause, line]);
    // Different gestures, or one person's twice, are still one after the other.
    const nod = { gesture: 'nod', by: 'elvis' } as Effect;
    expect(beats([wave('bob'), nod])).toEqual([wave('bob'), pause, nod]);
    expect(beats([wave('bob'), wave('bob')])).toEqual([wave('bob'), pause, wave('bob')]);
  });

  it('skips what no one sees when looking for the next beat, and pauses before it', () => {
    const effects: Effect[] = [
      { gesture: 'wave' },
      { set: 'waved', to: true },
      { say: 'Hi.' },
    ];
    expect(beats(effects)).toEqual([
      { gesture: 'wave' },
      pause,
      { set: 'waved', to: true },
      { say: 'Hi.' },
    ]);
  });

  it("adds nothing where content already waits, at the end, before leaving, or to singing's lines", () => {
    const already: Effect[] = [
      { sound: 'sfx/door' },
      { wait: 2000 },
      { say: 'Hi.' },
    ];
    expect(beats(already)).toBe(already);
    const last: Effect[] = [{ say: 'Bye.' }, { gesture: 'wave' }];
    expect(beats(last)).toBe(last);
    const leaving: Effect[] = [
      { sound: 'sfx/door' },
      { goTo: 'street' as RoomId },
    ];
    expect(beats(leaving)).toBe(leaving);
    const singing: Effect[] = [{ perform: 'sing' }, { say: 'La la.' }];
    expect(beats(singing)).toBe(singing);
  });

  it('adds nothing when run again', () => {
    const once = beats([
      { sound: 'sfx/door' },
      { expression: 'surprised' },
      { say: 'Hi.' },
    ]);
    expect(beats(once)).toBe(once);
    expect(once.filter((e) => 'wait' in e)).toHaveLength(2);
  });
});
