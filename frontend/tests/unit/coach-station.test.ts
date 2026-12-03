// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../src/content';
import { type Command, type GameEvent, type GameState, newGame, speechMs } from '../../src/domain';
import { apply, isPresent } from '../../src/rules';

// Act 1's opening as the story has it (story/CANON.md, #116): the Arrival in the coach station,
// the map stand, and the map, played through the rules on the real content.

const content = loadContent();
const activate = (hotspot: string): Command => ({ type: 'activate', hotspot });
const leave: Command = { type: 'leave' };
/** Takes a free map and has the cop mark The Three Crows on it: what the road up to the pub needs. */
const markedMap: Command[] = [activate('map-stand'), { type: 'select', item: 'map' }, activate('cop')];

/** Applies each command, ticking after each until the player stands still and no wait is left. */
function play(state: GameState, commands: readonly Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  for (const command of commands) {
    let step = apply(content, state, command);
    events.push(...step.events);
    while (step.state.walk || step.state.cue) {
      step = apply(content, step.state, { type: 'tick', dtMs: 50 });
      events.push(...step.events);
    }
    state = step.state;
  }
  return { state, events };
}

const present = (state: GameState, id: string) =>
  content.rooms[state.room]!.hotspots.some((h) => h.id === id && isPresent(content, state, h));

describe('the coach station', () => {
  const arrivalLines = (content.rooms['coach-station']?.onStart?.[0]?.effects ?? []).flatMap((e) =>
    'say' in e ? [{ say: e.say, by: e.by }] : [],
  );

  it('plays the Arrival on a new game: the coach comes and goes, then the lines in order', () => {
    const { state, events } = play(newGame(content), [{ type: 'begin' }]);
    const shown = events.flatMap((e) => (e.type === 'hotspotShown' || e.type === 'hotspotHidden' ? [e] : []));
    expect(shown).toEqual([
      { type: 'hotspotShown', hotspot: 'coach' },
      { type: 'hotspotHidden', hotspot: 'coach' },
    ]);
    const said = events.flatMap((e) => (e.type === 'said' ? [[e.by, e.line]] : []));
    // The lines are the story's (authored in Annie): the Arrival says each in its order.
    expect(said).toEqual(arrivalLines.map(({ by, say }) => [by ?? 'player', say]));
    expect(state).toMatchObject({ room: 'coach-station', cue: null, flags: { arrived: true } });
    expect(apply(content, state, { type: 'begin' })).toEqual({ state, events: [] });
  });

  it('keeps the player waiting until each line of the Arrival has been up its time, and the last has gone', () => {
    // The speech line shows each line for speechMs; a click before the cutscene ends would hush the rest.
    const lines: { line: string; at: number }[] = [];
    let step = apply(content, newGame(content), { type: 'begin' });
    let ms = 0;
    while (step.state.cue) {
      step = apply(content, step.state, { type: 'tick', dtMs: 50 });
      ms += 50;
      for (const e of step.events) if (e.type === 'said') lines.push({ line: e.line, at: ms });
    }
    expect(lines).toHaveLength(arrivalLines.length);
    lines.forEach(({ line, at }, i) => {
      expect((lines[i + 1]?.at ?? ms) - at, line).toBeGreaterThanOrEqual(speechMs(line));
    });

    let state = apply(content, newGame(content), { type: 'begin' }).state;
    for (let ms = 0; ms < lines[0]!.at + speechMs(arrivalLines[0]!.say) / 2; ms += 50) {
      state = apply(content, state, { type: 'tick', dtMs: 50 }).state;
    }
    expect(state.saying?.line).toBe(arrivalLines[0]!.say);
    expect(apply(content, state, { type: 'walk', to: state.at })).toEqual({ state, events: [] });
  });

  it("doesn't play the Arrival for a game that started outside The Three Crows", () => {
    const old = { ...newGame(content), visited: ['opening', 'coach-station'] };
    expect(apply(content, old, { type: 'begin' })).toEqual({ state: old, events: [] });
  });

  it('gives a map from the stand, which then only gets a look', () => {
    const start = newGame(content);
    expect([present(start, 'map-stand'), present(start, 'map-stand-taken')]).toEqual([true, false]);
    const { state, events } = play(start, [activate('map-stand')]);
    expect(state.inventory.carried).toContain('map');
    expect(events).toContainEqual({
      type: 'said',
      line: '"Punland: free map." Free? In Literal Village, even the free things cost something.',
      by: 'player',
    });
    expect([present(state, 'map-stand'), present(state, 'map-stand-taken')]).toEqual([false, true]);
    expect(play(state, [activate('map-stand-taken')]).state.saying?.line).toBe(
      "I've got one already. One map is plenty. Two maps is a library.",
    );
  });

  it('keeps the cat in the station until he has a map with The Three Crows marked on it', () => {
    const noMap = play(newGame(content), [activate('road')]).state;
    expect(noMap.room).toBe('coach-station');
    const unmarked = play(newGame(content), [activate('map-stand'), activate('road')]).state;
    expect(unmarked.room).toBe('coach-station');
    const marked = play(newGame(content), markedMap).state;
    expect(marked.flags['crows-marked']).toBe(true);
  });

  it('leads up the road to outside The Three Crows, where the cop is not, and back', () => {
    const { state } = play(newGame(content), [...markedMap, activate('road')]);
    expect(state.room).toBe('opening');
    expect(content.rooms.opening!.hotspots.map((h) => h.id)).not.toContain('cop');
    expect(play(state, [activate('station')]).state.room).toBe('coach-station');
  });
});

describe('the map', () => {
  const withMap = play(newGame(content), [...markedMap, activate('road')]).state;
  const useMap: Command = { type: 'useItem', item: 'map' };

  it('opens from the inventory, marking only the places the cat knows about', () => {
    const { state } = play(withMap, [useMap]);
    expect(state.room).toBe('map');
    expect(['coach-station', 'pub', 'high-street', 'mayors-office'].map((id) => present(state, id))).toEqual([
      true,
      true,
      false,
      false,
    ]);
    const known = { ...state, visited: [...state.visited, 'high-street'], flags: { 'mayor-lead': true } };
    expect(present(known, 'high-street')).toBe(true);
    expect(present(known, 'mayors-office')).toBe(true);
  });

  it('goes to a marked place, or closes back where it was opened', () => {
    const opened = play(withMap, [useMap]).state;
    expect(play(opened, [activate('coach-station')]).state.room).toBe('coach-station');
    const closed = play(opened, [activate('close')]).state;
    expect(closed).toMatchObject({ room: 'opening', at: withMap.at });
  });

  it("is only selected outside the street, where it can't take the cat", () => {
    const dreaming = { ...withMap, room: 'dream', at: content.rooms.dream!.start };
    expect(apply(content, dreaming, useMap).state).toMatchObject({ room: 'dream', selected: 'map' });
  });
});

// Act 1's crows, on the real content: each crow's condition shows only once that crow asks for it,
// and bringing Sheryl Caw the working guitar only once the guitar is fixed (its goal opens it).
describe("the crows' conditions", () => {
  const inPub: GameState = {
    ...newGame(content),
    room: 'pub',
    // The pub's own start, in whatever units its floor is in (#233).
    at: { ...content.rooms.pub!.start },
    act: '1',
    goals: ['arrival', 'go-crows'],
    addedGoals: ['become-star', 'go-crows', 'play-crows'],
    visited: ['coach-station', 'opening', 'pub'],
  };
  const shown = (state: GameState) => state.addedGoals;

  it('shows "Fix the guitar" once Sheryl Caw has seen the broken guitar, and "Bring the working guitar" once it is fixed', () => {
    // Each talk opens a conversation, which takes the player's other input until they leave it (#249).
    const met = play(inPub, [activate('sheryl-caw')]).state;
    expect(shown(met)).toEqual(expect.arrayContaining(['convince-sheryl', 'convince-edgar', 'convince-russell']));
    for (const id of ['fix-guitar', 'working-guitar', 'own-song', 'lives-here']) expect(shown(met)).not.toContain(id);
    // Shown the broken guitar in the conversation, she sets off her trigger (dialogue spec, "Objectives and triggers").
    const talked = play(met, [{ type: 'trigger', character: 'sheryl-caw', trigger: 'saw-broken-guitar' }, leave]).state;
    expect(shown(talked)).toContain('fix-guitar');
    for (const id of ['working-guitar', 'own-song', 'lives-here']) expect(shown(talked)).not.toContain(id);

    const holding = { ...talked, inventory: { carried: ['broken-guitar', 'mane-string'], pickedUp: [] } };
    const { state, events } = play(holding, [{ type: 'combine', item: 'mane-string', on: 'broken-guitar' }]);
    expect(state.goals).toContain('fix-guitar');
    expect(shown(state)).toContain('working-guitar');
    expect(events.filter((e) => e.type === 'goalAdded')).toEqual([{ type: 'goalAdded', goal: 'working-guitar' }]);
  });

  it("shows each other crow's condition at that crow's first talk", () => {
    const met = play(inPub, [activate('sheryl-caw'), leave]).state;
    const edgar = play(met, [activate('second-crow'), leave]).state;
    expect(shown(edgar)).toContain('own-song');
    expect(shown(edgar)).not.toContain('lives-here');
    const russell = play(edgar, [activate('third-crow')]).state;
    expect(shown(russell)).toContain('lives-here');
  });

  // Dialogue spec, "Objectives and triggers": shown the working guitar in a conversation, Sheryl
  // Caw sets off a trigger that reaches "Bring the working guitar", but never as the last crow to
  // agree. Then the cat hands her the guitar instead, whose interaction leads to the first show
  // in the Holding Pen, which a trigger can't (no goTo in a conversation).
  describe("Sheryl Caw's working-guitar trigger", () => {
    const fixed = (goals: string[]): GameState => ({
      ...inPub,
      goals: ['arrival', 'go-crows', 'meet-crows', 'fix-guitar', ...goals],
      addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell', 'working-guitar'],
      flags: { 'crows-explained': true, 'talked-sheryl-caw': true, 'talked-second-crow': true, 'talked-third-crow': true },
      inventory: { carried: ['guitar'], pickedUp: [] },
    });
    const offered = (state: GameState) =>
      (content.characters['sheryl-caw']!.triggers ?? [])
        .filter((t) => apply(content, { ...state, talking: 'sheryl-caw' }, { type: 'trigger', character: 'sheryl-caw', trigger: t.id }).events.length > 0)
        .map((t) => t.id);

    it('fires while another crow is still to agree, and reaches the working guitar', () => {
      for (const goals of [[], ['own-song', 'convince-edgar'], ['lives-here', 'convince-russell']]) {
        const state = fixed(goals);
        const [id] = offered(state);
        expect(id).toBeDefined();
        const { state: after } = play({ ...state, talking: 'sheryl-caw' }, [{ type: 'trigger', character: 'sheryl-caw', trigger: id! }]);
        expect(after.goals).toContain('working-guitar');
      }
    });

    it('is not offered to the last crow, whose guitar handed over leads to the Holding Pen', () => {
      const last = fixed(['own-song', 'convince-edgar', 'lives-here', 'convince-russell']);
      expect(offered(last)).toEqual([]);
      const { state, events } = play(last, [{ type: 'select', item: 'guitar' }, activate('sheryl-caw')]);
      expect(state.goals).toContain('working-guitar');
      expect(events).toContainEqual(expect.objectContaining({ type: 'roomChanged', room: 'holding-pen' }));
    });
  });
});
