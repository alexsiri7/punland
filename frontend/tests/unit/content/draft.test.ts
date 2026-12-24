import { describe, expect, it } from 'vitest';
import { draftFragment, readDraft, startState } from '../../../src/app/draft';
import { loadContent } from '../../../src/content';
import { type Condition, type Content, goalTree } from '../../../src/domain';
import { allHold } from '../../../src/rules';

describe('a draft played from Annie', () => {
  it('reads back what Annie packs into the fragment', async () => {
    const draft = { files: { 'manifest.json': { game: 'g' } }, start: { room: 'pub', cutscene: 2 } };
    expect(await readDraft(await draftFragment(draft))).toEqual({ draft });
  });

  it('has none when the fragment carries none', async () => {
    expect(await readDraft('')).toBeNull();
    expect(await readDraft('#other=1')).toBeNull();
  });

  it('says a damaged or malformed draft is so', async () => {
    expect(await readDraft('#draft=@@@')).toEqual({ problems: [expect.stringMatching(/damaged/)] });
    const noRoom = await draftFragment({ files: {}, start: {} as never });
    expect(await readDraft(noRoom)).toEqual({ problems: ['draft start.room: must be a room id'] });
    const badCutscene = await draftFragment({ files: {}, start: { room: 'pub', cutscene: -1 } });
    const both = await draftFragment({ files: {}, start: { room: 'pub', cutscene: 0, talk: 'bartender' } });
    expect(await readDraft(both)).toEqual({ problems: ['draft start: a cutscene or a conversation, not both'] });
    expect(await readDraft(badCutscene)).toEqual({ problems: ['draft start.cutscene: must be a whole number'] });
  });

  it('starts a new game in its room, with only a cutscene that room has', () => {
    const content = loadContent();
    const start = startState(content, { room: 'music-shop', cutscene: 0 });
    expect(start).toMatchObject({ state: { room: 'music-shop', at: content.rooms['music-shop']!.start, visited: ['music-shop'] } });
    expect(startState(content, { room: 'music-shop', cutscene: 99 })).toEqual({ problem: 'draft start.cutscene: music-shop has no cutscene 99' });
    expect(startState(content, { room: 'pub', talk: 'nobody' })).toEqual({ problem: 'draft start.talk: "nobody" is not a character of this game' });
    expect(startState(content, { room: 'pub', talk: 'bartender' })).toMatchObject({ state: { room: 'pub' } });
    expect(startState(content, { room: 'nowhere' })).toEqual({ problem: 'draft start.room: "nowhere" is not a room of this game' });
  });
  it('starts a new game in an act, in the start room unless a room is given, and nothing else set', () => {
    const content = loadContent();
    const second = content.acts[1]!.id;
    const fresh = startState(content, {});
    if (!('state' in fresh)) throw new Error(fresh.problem);
    const start = startState(content, { act: second });
    // The goals of the acts before it on its path are reached (#479), and nothing else is set.
    const pastGoals = goalTree(content.acts[0]!).map(({ goal }) => goal.id);
    // Each new game draws its own week seed.
    expect(start).toEqual({ state: { ...fresh.state, act: second, pastGoals, weekSeed: expect.any(Number) } });
    expect(startState(content, { act: second, room: 'pub' })).toMatchObject({ state: { act: second, room: 'pub', goals: [], flags: {} } });
    expect(startState(content, { act: 'nope' })).toEqual({ problem: 'act: "nope" is not an act of this game' });
  });

  it("starts a game in an act in that act's own start room, at its point, unless the draft names a room (schema 1.34)", () => {
    const content = loadContent();
    const second = content.acts[1]!;
    const at = { ...content.rooms.pub!.hotspots[0]!.walkTo };
    const withStart = (start: NonNullable<Content['acts'][number]['start']>): Content => ({
      ...content,
      acts: content.acts.map((a) => (a === second ? { ...a, start } : a)),
    });
    const game = withStart({ room: 'pub' as never, at });
    expect(startState(game, { act: second.id })).toMatchObject({ state: { act: second.id, room: 'pub', at, visited: ['pub'] } });
    // Without `at`, the room's own start.
    expect(startState(withStart({ room: 'pub' as never }), { act: second.id })).toMatchObject({ state: { room: 'pub', at: content.rooms.pub!.start } });
    // A room the draft names wins, at that room's start.
    expect(startState(game, { act: second.id, room: 'music-shop' })).toMatchObject({
      state: { room: 'music-shop', at: content.rooms['music-shop']!.start },
    });
    // Another act, or none, starts where it always did.
    expect(startState(game, {})).toMatchObject({ state: { room: content.start.room } });
  });

  it("begins a game started in an act with what that act's startWith says, under a cutscene's own conditions", () => {
    const content = loadContent();
    const second = content.acts[1]!;
    const item = Object.keys(content.items)[0]!;
    const stat = content.stats.find((s) => s.start !== undefined)!.id;
    const startWith = [{ flag: 'arrived' }, { has: item }, { stat, atLeast: 3 }, { visited: 'pub' }] as Condition[];
    const game: Content = { ...content, acts: content.acts.map((a) => (a === second ? { ...a, startWith } : a)) };
    const start = startState(game, { act: second.id, room: 'music-shop' });
    if (!('state' in start)) throw new Error(start.problem);
    expect(start.state).toMatchObject({ act: second.id, room: 'music-shop', flags: { arrived: true }, goals: [] });
    expect(start.state.inventory.carried).toContain(item);
    expect(start.state.stats[stat]).toBe(3);
    expect(start.state.visited).toEqual(expect.arrayContaining(['music-shop', 'pub']));
    expect(allHold(game, start.state, startWith)).toBe(true);
    // Another act, or no act, begins with none of it.
    const plain = startState(game, {});
    expect(plain).toMatchObject({ state: { flags: {} } });

    // A cutscene's conditions are met on top: where they clash, the cutscene's win.
    const dream = game.rooms.dream!;
    const clash: Content = {
      ...game,
      rooms: { ...game.rooms, dream: { ...dream, onStart: [{ ...dream.onStart![0]!, when: [{ not: { flag: 'arrived' } }] }] } },
    };
    const cut = startState(clash, { act: second.id, room: 'dream', cutscene: 0 });
    if (!('state' in cut)) throw new Error(cut.problem);
    expect(cut.state.flags.arrived).toBe(false);
    expect(cut.state.inventory.carried).toContain(item);

    const contradicts = [{ flag: 'arrived' }, { not: { flag: 'arrived' } }] as Condition[];
    const bad: Content = { ...content, acts: content.acts.map((a) => (a === second ? { ...a, startWith: contradicts } : a)) };
    expect(startState(bad, { act: second.id })).toEqual({ problem: `act: the startWith of "${second.id}" can't all hold at once` });
  });

  describe("a cutscene's start meets its conditions", () => {
    const content = loadContent();
    /** The built-in game with the dream's first cutscene's `when` replaced (plain ids, unbranded). */
    const withWhen = (when: unknown[]): Content => {
      const dream = content.rooms.dream!;
      return { ...content, rooms: { ...content.rooms, dream: { ...dream, onStart: [{ ...dream.onStart![0]!, when: when as Condition[] }] } } };
    };
    const startIn = (game: Content) => {
      const start = startState(game, { room: 'dream', cutscene: 0 });
      if (!('state' in start)) throw new Error(start.problem);
      return start.state;
    };

    it.each(
      Object.entries(content.rooms).flatMap(([room, r]) => (r.onStart ?? []).map((_, cutscene) => [room, cutscene] as const)),
    )('in the built-in game: %s cutscene %i', (room, cutscene) => {
      const start = startState(content, { room, cutscene });
      expect(start).toHaveProperty('state');
      if ('state' in start) {
        expect(start.state.room).toBe(room);
        expect(allHold(content, start.state, content.rooms[room]!.onStart![cutscene]!.when)).toBe(true);
      }
    });

    it('the dream with the guitar: the flag set and the guitar in the bag', () => {
      // The dream's cutscene for the lesson with the guitar in the bag (its place among the dream's cutscenes is the story's).
      const withGuitar = content.rooms.dream!.onStart!.findIndex((o) => o.when?.some((c) => 'has' in c && c.has === 'guitar'));
      const start = startState(content, { room: 'dream', cutscene: withGuitar });
      expect(start).toMatchObject({
        state: { flags: { 'lesson-dreaming': true }, inventory: { carried: expect.arrayContaining(['guitar']), pickedUp: expect.arrayContaining(['guitar']) } },
      });
    });

    it('an item, a flag value, a stat, a room, material and knowledge', () => {
      const state = startIn(
        withWhen([
          { pickedUp: 'map' },
          { flag: 'mood', is: 'blue' },
          { stat: content.stats[0]!.id, atLeast: 7 },
          { visited: 'pub' },
          { gathered: 'same-song' },
          { known: 'mayor-office' },
        ]),
      );
      expect(state.inventory.pickedUp).toContain('map');
      expect(state.inventory.carried).not.toContain('map');
      expect(state.flags.mood).toBe('blue');
      expect(state.stats[content.stats[0]!.id]).toBe(7);
      expect(state.visited).toEqual(expect.arrayContaining(['dream', 'pub']));
      expect(state.journey.gathered).toContain('same-song');
      expect(state.known).toContain('mayor-office');
    });

    it("a goal of a later act: that act played, the goal reached", () => {
      const later = content.acts[1]!;
      const goal = later.goals[0]!.id;
      const state = startIn(withWhen([{ goal }]));
      expect(state.act).toBe(later.id);
      expect(state.goals).toEqual([goal]);
    });

    it('a hidden goal shown: it and the hidden goals above it added', () => {
      const acts = content.acts.map((a, i) =>
        i === 0 ? { ...a, goals: [{ id: 'outer', name: 'Outer', hidden: true, goals: [{ id: 'inner', name: 'Inner', hidden: true }] }, ...a.goals] } : a,
      );
      const state = startIn({ ...withWhen([{ shown: 'inner' }]), acts: acts as Content['acts'] });
      expect(state.addedGoals).toEqual(['outer', 'inner']);
    });

    it("a `not` undoes what a new game starts with, and leaves the rest", () => {
      const game = { ...withWhen([{ not: { has: 'guitar' } }, { not: { flag: 'arrived', is: false } }, { not: { not: { flag: 'x' } } }]), start: { ...content.start, items: ['guitar', 'map'] as never } };
      const state = startIn(game);
      expect(state.inventory.carried).toEqual(['map']);
      expect(state.flags).toEqual({ x: true });
    });

    it('a stat kept under a `not`', () => {
      const stat = content.stats[0]!;
      const state = startIn(withWhen([{ not: { stat: stat.id, atLeast: stat.start! } }]));
      expect(state.stats[stat.id]).toBe(stat.start! - 1);
    });

    it("conditions that can't all hold are a problem, not a play", () => {
      const game = withWhen([{ has: 'guitar' }, { not: { has: 'guitar' } }]);
      expect(startState(game, { room: 'dream', cutscene: 0 })).toEqual({
        problem: "draft start.cutscene: the conditions of dream's cutscene 0 can't all hold at once",
      });
    });

    it('a conversation start is a plain new game', () => {
      const start = startState(content, { room: 'pub', talk: 'bartender' });
      expect(start).toMatchObject({ state: { flags: {}, goals: [] } });
    });
  });
});
