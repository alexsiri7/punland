import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { fromSave, isSaveGame, newGame, type SaveGame, toSave } from '../../../src/domain';
import { edited } from '../fixtures/content';

const content = loadContent();

/** A floor point as a save writes it: as its room's content does, {x, z} in metres (#233), {x, y} in scene pixels. */
const savedAs = (room: string, { x, y }: { x: number; y: number }) =>
  content.rooms[room]?.units === 'metres' ? { x, z: y } : { x, y };

describe('toSave', () => {
  it('saves the room, the spot, the inventory, the journey, the flags and the progress, and nothing transient', () => {
    const state = {
      ...newGame(content),
      flags: { 'pinned-flyer': true },
      goals: ['working-guitar'],
      stats: { followers: 10, musicians: 0, practice: 0, instruments: 1 },
      room: 'pub',
      at: { x: 300, y: 580 },
      selected: 'lesson-flyer',
      saying: { line: 'Hi.', by: 'player' },
    };
    expect(toSave(state)).toEqual({
      version: 1,
      room: 'pub',
      at: { x: 300, y: 580 },
      inventory: { items: ['broken-guitar'], pickedUp: [] },
      journey: { left: {}, gathered: [] },
      flags: { 'pinned-flyer': true },
      act: 'arrive',
      goals: ['working-guitar'],
      stats: { followers: 10, musicians: 0, practice: 0, instruments: 1 },
      visited: ['coach-station'],
      met: { 'broken-guitar': { how: 'held', room: 'coach-station' } },
      // A game with weeks keeps its seed, so the week director plays the same weeks after a load.
      ...(state.weekSeed === undefined ? {} : { weekSeed: state.weekSeed }),
      // A game with strangers keeps the names the player has heard.
      ...(state.named === undefined ? {} : { named: state.named }),
    });
  });

  it('saves the rooms visited and where going back returns to', () => {
    const back = { room: 'opening', at: { x: 700, y: 580 } };
    const state = { ...newGame(content), room: 'map', visited: ['coach-station', 'opening', 'map'], back };
    const save = toSave(state, content);
    expect(save).toMatchObject({ visited: ['coach-station', 'opening', 'map'], back: { room: 'opening', at: savedAs('opening', back.at) } });
    expect(isSaveGame({ ...save, savedAt: 'now' })).toBe(true);
    expect(fromSave(save, content)).toMatchObject({ visited: state.visited, back });
  });

  it('saves where moves left placed entities, and drops ones the content no longer has', () => {
    const placed = { 'coach-station/coach': { x: 1700, y: 541 }, 'coach-station/gone': { x: 1, y: 1 } };
    const save = toSave({ ...newGame(content), placed }, content);
    expect(save.placed).toEqual({
      'coach-station/coach': savedAs('coach-station', placed['coach-station/coach']),
      'coach-station/gone': savedAs('coach-station', placed['coach-station/gone']),
    });
    expect(isSaveGame({ ...save, savedAt: 'now' })).toBe(true);
    expect(isSaveGame({ ...save, savedAt: 'now', placed: { x: 'here' } })).toBe(false);
    expect(fromSave(save, content).placed).toEqual({ 'coach-station/coach': { x: 1700, y: 541 } });
    expect(toSave(newGame(content))).not.toHaveProperty('placed');
  });
});

describe('goal trees in saves', () => {
  const tree = edited({
    acts: (file) =>
      file.acts[0].goals.push({
        id: 'star',
        name: 'Become a star',
        hidden: true,
        goals: [{ id: 'crow', name: 'Win a crow', hidden: true }],
      }),
  });

  // Requirement: Goals as a tree (progress spec). Added and reached goals, nested ones included, survive a reload.
  it('Goals across a reload', () => {
    const state = { ...newGame(tree), goals: ['crow'], addedGoals: ['star', 'crow'] };
    const save = JSON.parse(JSON.stringify({ ...toSave(state), savedAt: 'now' }));
    expect(save).toMatchObject({ goals: ['crow'], addedGoals: ['star', 'crow'] });
    expect(isSaveGame(save)).toBe(true);
    expect(isSaveGame({ ...save, addedGoals: [1] })).toBe(false);
    expect(fromSave(save, tree)).toMatchObject({ goals: ['crow'], addedGoals: ['star', 'crow'] });
    expect(toSave(newGame(tree))).not.toHaveProperty('addedGoals');
  });

  it('loads a save from before #188 with no goal added', () => {
    expect(fromSave({ version: 1, room: 'pub', act: 'one', goals: ['guitar'] }, tree)).toMatchObject({
      goals: ['guitar'],
      addedGoals: [],
    });
  });

  it('drops goals the content no longer has, nested ones included', () => {
    const save = { version: 1 as const, room: 'pub', act: 'one', goals: ['crow', 'gone'], addedGoals: ['star', 'gone'] };
    expect(fromSave(save, tree)).toMatchObject({ goals: ['crow'], addedGoals: ['star'] });
    expect(fromSave(save, edited({}))).toMatchObject({ goals: [], addedGoals: [] });
  });
});

describe('fromSave', () => {
  it('resumes a save from before #116 having visited only its room, with nowhere to go back to', () => {
    const state = fromSave({ version: 1, room: 'pub' }, content);
    expect(state.visited).toEqual(['pub']);
    expect(state.back).toBeNull();
  });

  it('drops a place to go back to that the content no longer has', () => {
    expect(fromSave({ version: 1, room: 'map', back: { room: 'gone' } }, content).back).toBeNull();
  });

  it("resumes a save without a spot at the room's start", () => {
    const state = fromSave({ version: 1, room: 'pub' }, content);
    expect(state.at).toEqual(content.rooms.pub?.start);
    expect(state.inventory).toEqual(newGame(content).inventory);
    expect(state.flags).toEqual({});
    expect(state.act).toBe(content.acts[0]?.id);
    expect(state.goals).toEqual([]);
    expect(state.stats).toEqual(newGame(content).stats);
  });

  it('resumes the act, its reached goals and the stats', () => {
    const state = fromSave(
      { version: 1, room: 'pub', act: '3', goals: ['clear-name'], stats: { followers: 5000, instruments: 2 } },
      content,
    );
    expect(state.act).toBe('3');
    expect(state.goals).toEqual(['clear-name']);
    expect(state.stats).toEqual({ ...newGame(content).stats, followers: 5000, instruments: 2 });
  });

  it('drops acts, goals and stats the content no longer has', () => {
    const gone = fromSave({ version: 1, room: 'pub', act: 'gone', goals: ['working-guitar'] }, content);
    expect(gone.act).toBe(content.acts[0]?.id);
    expect(gone.goals).toEqual([]);
    const state = fromSave(
      { version: 1, room: 'pub', act: '1', goals: ['working-guitar', 'clear-name', 'gone'], stats: { fame: 3 } },
      content,
    );
    expect(state.act).toBe('1');
    expect(state.goals).toEqual(['working-guitar']);
    expect(state.stats).toEqual(newGame(content).stats);
  });

  it('drops items and rooms the content no longer has, and keeps the flags', () => {
    const state = fromSave(
      {
        version: 1,
        room: 'gone',
        at: { x: 1, y: 2 },
        inventory: { items: ['broken-guitar', 'gone-item'], pickedUp: ['gone-item'] },
        journey: { left: { street: { room: 'pub' }, dream: { room: 'gone' } }, gathered: ['open-mic'] },
        flags: { 'pinned-flyer': true },
      },
      content,
    );
    expect(state.room).toBe(content.start.room);
    expect(state.at).toEqual(newGame(content).at);
    expect(state.inventory).toEqual({ carried: ['broken-guitar'], pickedUp: ['gone-item'] });
    expect(state.journey).toEqual({ left: { street: { room: 'pub' } }, gathered: ['open-mic'] });
    expect(state.flags).toEqual({ 'pinned-flyer': true });
  });

  it('drops a room named after a property every object inherits', () => {
    const state = fromSave({ version: 1, room: 'constructor', at: { x: 1, y: 2 } }, content);
    expect(state.room).toBe(content.start.room);
    expect(state.at).toEqual(newGame(content).at);
  });
});

describe('isSaveGame', () => {
  const game: SaveGame = { version: 1, room: 'opening', savedAt: '2026-10-24T12:00:00.000Z' };

  it('accepts what toSave makes, once stamped', () => {
    expect(isSaveGame({ ...toSave(newGame(content)), savedAt: game.savedAt })).toBe(true);
  });

  it('accepts a save from before inventory and journey were saved', () => {
    expect(isSaveGame(game)).toBe(true);
  });

  it('accepts inventory, journey, flags and progress, and ignores fields it does not know', () => {
    const full = {
      ...game,
      inventory: { items: ['flyer'], pickedUp: ['flyer'] },
      journey: { left: { street: { room: 'pub', at: { x: 1, y: 2 } }, dream: { room: 'dream' } }, gathered: [] },
      at: { x: 3, y: 4 },
      flags: { 'pinned-flyer': true, coins: 2, band: 'The Crows' },
      act: '2',
      goals: ['act2-first'],
      stats: { followers: 10, practice: 0 },
      mood: 'hopeful',
    };
    expect(isSaveGame(full)).toBe(true);
  });

  it('rejects a malformed spot, inventory, journey, flags, progress, visited rooms or place to go back to', () => {
    expect(isSaveGame({ ...game, at: { x: 1 } })).toBe(false);
    expect(isSaveGame({ ...game, inventory: { items: 'flyer', pickedUp: [] } })).toBe(false);
    expect(isSaveGame({ ...game, journey: { left: { street: { at: { x: 1, y: 2 } } }, gathered: [] } })).toBe(false);
    expect(isSaveGame({ ...game, journey: { left: { street: { room: 'pub', at: 'here' } }, gathered: [] } })).toBe(false);
    expect(isSaveGame({ ...game, flags: { 'pinned-flyer': null } })).toBe(false);
    expect(isSaveGame({ ...game, flags: [true] })).toBe(false);
    expect(isSaveGame({ ...game, act: 2 })).toBe(false);
    expect(isSaveGame({ ...game, goals: 'pub-job' })).toBe(false);
    expect(isSaveGame({ ...game, stats: { followers: '10' } })).toBe(false);
    expect(isSaveGame({ ...game, stats: [10] })).toBe(false);
    expect(isSaveGame({ ...game, visited: 'pub' })).toBe(false);
    expect(isSaveGame({ ...game, back: { at: { x: 1, y: 2 } } })).toBe(false);
  });
});
