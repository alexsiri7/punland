// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { startState } from '../../src/app/draft';
import { actsBefore, fromSave, type GameState, goalsBefore, newGame, speechMs, toSave } from '../../src/domain';
import { allHold, apply, type Command, type GameEvent, hiddenOnBegin, meeting } from '../../src/rules';
import { content, edited } from './fixtures/content';

// Progress spec, "Goals of finished acts" (#479) and "An act's opening" (#481, schema 1.35).

const tick = (dtMs = 50): Command => ({ type: 'tick', dtMs });
type Step = { state: GameState; events: GameEvent[] };

/** Applies the command, then ticks until the player stands still and no cutscene waits. */
function run(given: typeof content, state: GameState, command: Command): Step {
  let step = apply(given, state, command);
  let events = step.events;
  for (let i = 0; i < 2000 && (step.state.walk || step.state.cue); i++) {
    step = apply(given, step.state, tick(100));
    events = [...events, ...step.events];
  }
  return { state: step.state, events };
}

/** Applies the command, then ticks only until the player stands still. */
function arrive(given: typeof content, state: GameState, command: Command): Step {
  let step = apply(given, state, command);
  let events = step.events;
  while (step.state.walk) {
    step = apply(given, step.state, tick(20));
    events = [...events, ...step.events];
  }
  return { state: step.state, events };
}

const said = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'said' ? [e.line] : []));

/** The fixture with the bar running `effects` when looked at, and `edits` to other files. */
const barDoes = (effects: unknown[], edits: Record<string, (file: any) => void> = {}) =>
  edited({
    'rooms/pub': (room) =>
      room.hotspots.find((h: { id: string }) => h.id === 'bar').interactions.unshift({ verb: 'look', effects }),
    ...edits,
  });

const inPub = (given = content, state: Partial<GameState> = {}): GameState => ({
  ...newGame(given),
  room: 'pub',
  at: { x: 800, y: 550 },
  ...state,
});

/** Act two's opening: `effects`. */
const opening = (effects: unknown[]) => ({ acts: (file: any) => (file.acts[1].onStart = effects) });

describe('the acts before an act on its path', () => {
  it('follows `next` from the first act, the shortest way', () => {
    expect(actsBefore(content, 'one')).toEqual([]);
    expect(actsBefore(content, 'two').map((a) => a.id)).toEqual(['one']);
    expect(actsBefore(content, 'star').map((a) => a.id)).toEqual(['one', 'two']);
    expect(actsBefore(content, 'band').map((a) => a.id)).toEqual(['one', 'two']);
    expect(actsBefore(content, 'nowhere')).toEqual([]);
  });

  it('has their goals, nested ones too', () => {
    expect(goalsBefore(content, 'band')).toEqual(['guitar', 'job', 'gig']);
    const nested = edited({ acts: (file) => (file.acts[0].goals[0].goals = [{ id: 'strings', name: 'Strings' }]) });
    expect(goalsBefore(nested, 'two')).toEqual(['guitar', 'strings', 'job']);
  });
});

describe('goals of finished acts (#479)', () => {
  const finishActOne = barDoes([{ reachGoal: 'job' }, { reachGoal: 'guitar' }]);

  // Requirement: Goals of finished acts. Scenario: A goal of the act before.
  it('A goal of the act before', () => {
    const { state } = run(finishActOne, inPub(finishActOne), { type: 'activate', hotspot: 'bar' });
    expect(state).toMatchObject({ act: 'two', goals: [], pastGoals: ['job', 'guitar'] });
    expect(allHold(finishActOne, state, [{ goal: 'job' as never }])).toBe(true);
    expect(allHold(finishActOne, state, [{ shown: 'guitar' as never }])).toBe(true);
    expect(allHold(finishActOne, state, [{ not: { goal: 'guitar' as never } }])).toBe(false);
    // A goal of the act being played that isn't reached still doesn't hold.
    expect(allHold(finishActOne, state, [{ goal: 'gig' as never }])).toBe(false);
  });

  it('keeps them across every act that ends', () => {
    const given = barDoes([{ reachGoal: 'job' }, { reachGoal: 'guitar' }, { reachGoal: 'gig' }]);
    const { state } = run(given, inPub(given), { type: 'activate', hotspot: 'bar' });
    expect(state).toMatchObject({ act: 'band', pastGoals: ['job', 'guitar', 'gig'] });
  });

  // Scenario: Across a reload.
  it('Across a reload', () => {
    const state: GameState = { ...inPub(), act: 'two', pastGoals: ['job', 'guitar'] };
    const save = toSave(state, content);
    expect(save.pastGoals).toEqual(['job', 'guitar']);
    expect(fromSave(save, content).pastGoals).toEqual(['job', 'guitar']);
    // A goal the content no longer has is dropped.
    expect(fromSave({ ...save, pastGoals: ['job', 'gone'] }, content).pastGoals).toEqual(['job']);
    // None in the first act are saved, and none are resumed.
    expect(toSave(inPub(), content)).not.toHaveProperty('pastGoals');
    expect(fromSave(toSave(inPub(), content), content)).not.toHaveProperty('pastGoals');
  });

  it('resumes a save from before they were kept with every goal of the acts before its act on its path', () => {
    const { pastGoals: _, ...old } = toSave({ ...inPub(), act: 'star', pastGoals: ['job'] }, content);
    expect(fromSave(old, content).pastGoals).toEqual(['guitar', 'job', 'gig']);
    expect(fromSave({ ...old, act: 'nowhere' }, content)).not.toHaveProperty('pastGoals');
  });

  // Scenario: Playing from a later act.
  it('Playing from a later act', () => {
    const start = startState(content, { act: 'band' });
    if (!('state' in start)) throw new Error(start.problem);
    expect(start.state).toMatchObject({ act: 'band', goals: [], pastGoals: ['guitar', 'job', 'gig'] });
    expect(allHold(content, start.state, [{ goal: 'guitar' as never }])).toBe(true);
    const first = startState(content, { act: 'one' });
    if (!('state' in first)) throw new Error(first.problem);
    expect(first.state).not.toHaveProperty('pastGoals');
  });

  it("meets a goal of an act before the one played without going back to it, and a `not` of it by undoing it", () => {
    const state: GameState = { ...inPub(), act: 'two', pastGoals: ['guitar', 'job'] };
    expect(meeting(content, state, [{ goal: 'job' as never }])).toMatchObject({ act: 'two', pastGoals: ['guitar', 'job'] });
    const undone = meeting(content, state, [{ not: { goal: 'job' as never } }]);
    expect(undone).toMatchObject({ act: 'two', pastGoals: ['guitar'] });
    expect(allHold(content, undone, [{ not: { goal: 'job' as never } }])).toBe(true);
    // Going on to a later act for a goal of it: the acts before it are over.
    expect(meeting(content, inPub(), [{ goal: 'record' as never }])).toMatchObject({
      act: 'band',
      goals: ['record'],
      pastGoals: ['guitar', 'job', 'gig'],
    });
  });

  it('tells the backend they are reached, for the sheet\'s goal and shown conditions', async () => {
    const { gameFacts } = await import('../../src/domain/dialogue');
    const facts = gameFacts(content, { ...inPub(), act: 'two', goals: ['gig'], pastGoals: ['guitar', 'job'] });
    expect(facts.goals).toEqual(['guitar', 'job', 'gig']);
    expect(facts.shown).toEqual(['guitar', 'job', 'gig']);
  });
});

describe("an act's opening (#481)", () => {
  // Requirement: An act's opening. Scenario: Reached in play.
  it('Reached in play', () => {
    const given = barDoes(
      [{ reachGoal: 'job' }, { reachGoal: 'guitar' }, { say: 'That was the act.' }],
      opening([{ say: 'Act two begins.' }, { set: 'opened', to: true }]),
    );
    const first = arrive(given, inPub(given), { type: 'activate', hotspot: 'bar' });
    // The rest of the effects first, the line held up, then the act's opening.
    expect(first.state.saying?.line).toBe('That was the act.');
    expect(first.state.cue).toMatchObject({ ms: speechMs('That was the act.'), line: true });
    const { state, events } = run(given, first.state, tick(speechMs('That was the act.')));
    expect(said([...first.events, ...events])).toEqual(['That was the act.', 'Act two begins.']);
    expect(state.flags).toEqual({ opened: true });
    expect(state.act).toBe('two');
  });

  it("plays after the goal's own onReach and the rest of a cutscene", () => {
    const given = barDoes(
      [{ say: 'Here goes.' }, { wait: 100 }, { reachGoal: 'job' }, { reachGoal: 'guitar' }, { say: 'Encore!' }, { wait: 100 }],
      {
        acts: (file) => {
          file.acts[0].goals[1].onReach = [{ effects: [{ say: 'Hired.' }] }];
          file.acts[1].onStart = [{ say: 'Act two begins.' }];
        },
      },
    );
    const { events } = run(given, inPub(given), { type: 'activate', hotspot: 'bar' });
    expect(said(events)).toEqual(['Here goes.', 'Hired.', 'Encore!', 'Act two begins.']);
  });

  it('plays when reaching the last goal says nothing else, holding up the line before it', () => {
    const given = barDoes([{ reachGoal: 'job' }, { say: 'Done.' }, { reachGoal: 'guitar' }], opening([{ say: 'Act two.' }]));
    const first = arrive(given, inPub(given), { type: 'activate', hotspot: 'bar' });
    expect(first.state.saying?.line).toBe('Done.');
    expect(first.state.cue).toMatchObject({ ms: speechMs('Done.'), line: true });
    expect(said(run(given, first.state, tick(speechMs('Done.'))).events)).toEqual(['Act two.']);
  });

  it('may take the player to another room', () => {
    const given = barDoes([{ reachGoal: 'job' }, { reachGoal: 'guitar' }], opening([{ goTo: 'street' }]));
    expect(run(given, inPub(given), { type: 'activate', hotspot: 'bar' }).state).toMatchObject({ act: 'two', room: 'street' });
  });

  it('does nothing when no act starts', () => {
    const given = barDoes([{ reachGoal: 'job' }, { say: 'One down.' }], opening([{ say: 'Act two.' }]));
    expect(said(run(given, inPub(given), { type: 'activate', hotspot: 'bar' }).events)).toEqual(['One down.']);
  });

  // Scenario: A new game in that act.
  describe('A new game in that act', () => {
    const given = edited({
      acts: (file) => (file.acts[0].onStart = [{ hide: 'player' }, { say: 'Once upon a time.' }, { set: 'opened', to: true }, { show: 'player' }]),
      'rooms/pub': (room) => (room.onStart = [{ effects: [{ say: 'The pub.' }] }]),
    });
    const fresh = (): GameState => ({ ...newGame(given), room: 'pub', at: { x: 300, y: 550 }, visited: ['pub'] });

    it("plays the act's opening first, then the room's own cutscene", () => {
      const { state, events } = run(given, fresh(), { type: 'begin', opening: true });
      expect(said(events)).toEqual(['Once upon a time.', 'The pub.']);
      expect(state.flags).toEqual({ opened: true });
      expect(hiddenOnBegin(given, fresh(), undefined, true)).toBe(true);
    });

    it('does not play it again in a game resumed from a save', () => {
      const { events } = run(given, fresh(), { type: 'begin' });
      expect(said(events)).toEqual(['The pub.']);
      expect(hiddenOnBegin(given, fresh())).toBe(false);
    });

    it('plays the opening of the act a game starts in', () => {
      const later = edited({ acts: (file) => (file.acts[1].onStart = [{ say: 'Act two.' }]) });
      const start = startState(later, { act: 'two' });
      if (!('state' in start)) throw new Error(start.problem);
      expect(said(run(later, start.state, { type: 'begin', opening: true }).events)).toEqual(['Act two.']);
    });
  });
});
