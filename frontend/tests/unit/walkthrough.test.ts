// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../src/content';
import { type Command, type GameEvent, type GameState, newGame } from '../../src/domain';
import { apply } from '../../src/rules';

// Every story path stays completable on the real content (progress spec, "Story as content"),
// travelling only by the map between the outdoor places (scenes spec, "The map is the way to
// navigate") and with no AI at all: each conversation's step is reached by its trigger's item
// (dialogue spec, "Triggers without the AI").

const content = loadContent();
const activate = (hotspot: string): Command => ({ type: 'activate', hotspot });
const use = (item: string, hotspot: string): Command[] => [{ type: 'select', item }, activate(hotspot)];
const leave: Command = { type: 'leave' };
const useMap: Command = { type: 'useItem', item: 'map' };
/** Opens the map from the inventory and goes to one of its places. */
const travel = (place: string): Command[] => [useMap, activate(place)];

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

/** Where a room's interactions, cutscenes and the map pins lead, whatever their conditions. */
function exits(room: string): string[] {
  const r = content.rooms[room]!;
  const effects = [
    ...r.hotspots.flatMap((h) => h.interactions.flatMap((i) => i.effects)),
    ...(r.onStart ?? []).flatMap((o) => o.effects),
  ];
  return effects.flatMap((e) => ('goTo' in e ? [e.goTo] : []));
}

/** The places outdoors, each a pin on the map. */
const OUTDOORS = ['coach-station', 'opening', 'high-street'];

describe('getting around by the map', () => {
  it('has no markers: no outdoor place leads straight to another, only to the map or indoors', () => {
    for (const room of OUTDOORS) {
      for (const to of exits(room)) expect(OUTDOORS, `${room} -> ${to}`).not.toContain(to);
    }
    const pins = exits('map');
    for (const room of [...OUTDOORS, 'mayors-office']) expect(pins).toContain(room);
  });

  it('reaches every room of the street from the coach station, the map opening anywhere in the street', () => {
    const street = Object.keys(content.rooms).filter((id) => content.rooms[id]!.world === 'street');
    const seen = new Set(['coach-station']);
    const queue = ['coach-station'];
    while (queue.length > 0) {
      const room = queue.shift()!;
      for (const to of [...exits(room), 'map']) {
        if (!seen.has(to) && content.rooms[to]?.world === 'street') {
          seen.add(to);
          queue.push(to);
        }
      }
    }
    expect([...seen].sort()).toEqual(street.sort());
  });
});

describe('Act 1 to Act 3 with no AI, by the map', () => {
  const begun = play(newGame(content), [{ type: 'begin' }]).state;

  /** Up to the crows met, asked and the guitar fixed, the Song Master's song carried: ready for the three yeses. */
  function ready(): GameState {
    let { state } = play(begun, [
      activate('map-stand'),
      // Without the AI, the map handed to the cop sets off his trigger, which marks it.
      ...use('map', 'cop'),
      activate('road'),
      activate('pub'),
      activate('door'),
    ]);
    expect(state.room).toBe('pub');
    state = play(state, [activate('sheryl-caw'), leave, activate('second-crow'), leave, activate('third-crow'), leave]).state;
    // Each crow asks for its condition when shown the broken guitar.
    state = play(state, [...use('broken-guitar', 'sheryl-caw'), ...use('broken-guitar', 'second-crow'), ...use('broken-guitar', 'third-crow')]).state;
    expect(state.addedGoals).toEqual(expect.arrayContaining(['fix-guitar', 'own-song', 'lives-here']));

    // The bartender's two hints, by the broken guitar shown to her.
    const hints = play(state, [...use('broken-guitar', 'bartender'), ...use('broken-guitar', 'bartender')]);
    expect(hints.events).toContainEqual(expect.objectContaining({ type: 'triggerFired', character: 'bartender', trigger: 'shop-tip' }));
    expect(hints.events).toContainEqual(expect.objectContaining({ type: 'triggerFired', character: 'bartender', trigger: 'mayor-tip' }));
    expect(hints.state.flags).toMatchObject({ 'shop-lead': true, 'mayor-lead': true });
    state = hints.state;

    // The High Street by the map: the music shop, its flyer, and the Song Master's lesson.
    state = play(state, [activate('door'), ...travel('high-street')]).state;
    expect(state.room).toBe('high-street');
    state = play(state, [activate('shop'), activate('shop-owner'), activate('lesson-flyer')]).state;
    expect(state.inventory.carried).toContain('lesson-flyer');
    expect(state.flags['string-sold-out']).toBe(true);
    state = play(state, [activate('door'), activate('intercom'), activate('flat-door')]).state;
    expect(state.room).toBe('high-street');
    expect(state.inventory.carried).toContain('master-song');

    // The Mayor's office by the map, and the guitar strung with her hair.
    state = play(state, [...travel('mayors-office'), activate('mayor')]).state;
    expect(state.inventory.carried).toContain('mane-string');
    state = play(state, [{ type: 'combine', item: 'mane-string', on: 'broken-guitar' }]).state;
    expect(state.inventory.carried).toContain('guitar');

    state = play(state, [activate('door'), ...travel('pub'), activate('door')]).state;
    expect(state.room).toBe('pub');
    return state;
  }
  const start = ready();

  const yes: Record<string, Command[]> = {
    sheryl: use('guitar', 'sheryl-caw'),
    edgar: use('master-song', 'second-crow'),
    russell: use('guitar', 'third-crow'),
    'russell by the bartender': use('guitar', 'bartender'),
  };
  const orders = [
    ['sheryl', 'edgar', 'russell'],
    ['sheryl', 'russell', 'edgar'],
    ['edgar', 'sheryl', 'russell'],
    ['edgar', 'russell', 'sheryl'],
    ['russell', 'sheryl', 'edgar'],
    ['russell', 'edgar', 'sheryl'],
    ['sheryl', 'edgar', 'russell by the bartender'],
    ['russell by the bartender', 'edgar', 'sheryl'],
  ];

  // Scenes spec, "Zooming in": the stage camera zooms on whoever sings, the dog and then the cat.
  it('zooms in on each song on the Holding Pen stage, the dog\'s and the cat\'s, and back out', () => {
    const zooms = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'zoomed' ? [e.hotspot] : []));
    const dog = play(start, ['sheryl', 'edgar', 'russell'].flatMap((crow) => yes[crow]!));
    // The dog's song, then the cat's realisation: a dolly zoom on his surprised face as he thinks it.
    expect(zooms(dog.events)).toEqual(['rival', 'player', null]);
    const dolly = dog.events.findIndex((e) => e.type === 'zoomed' && e.dolly !== undefined);
    const realisation = dog.events
      .slice(dolly)
      .filter((e) => e.type === 'zoomed' || e.type === 'expressed' || (e.type === 'said' && e.by === 'player'));
    expect(realisation.slice(0, 4)).toEqual([
      { type: 'zoomed', hotspot: 'player', dolly: 3000 },
      { type: 'expressed', who: 'player', expression: 'surprised' },
      expect.objectContaining({ type: 'said', line: expect.stringContaining("That's the Song Master's song!") }),
      expect.objectContaining({ type: 'said', line: expect.stringContaining("they'll think I copied him") }),
    ]);
    expect(dog.events).toContainEqual({ type: 'expressed', who: 'player', expression: 'neutral' });
    // The song from the dream: four of the candidates, composed without the AI.
    let state = play(dog.state, [{ type: 'enterWorld', world: 'dream' }]).state;
    const picks = (state.composing?.candidates ?? []).slice(0, 4).map((id) => activate(`memory:${id}`));
    state = play(state, [...picks, { type: 'songComposed', lines: null }, { type: 'enterWorld', world: 'street' }]).state;
    state = play(state, [activate('door')]).state;
    const cat = play(state, use('own-song', 'stage'));
    expect(zooms(cat.events)).toEqual(['player', null]);
  });

  for (const order of orders) {
    it(`plays the first show and Acts 2 and 3: ${order.join(', then ')}`, () => {
      let state = play(start, order.flatMap((crow) => yes[crow]!)).state;
      expect(state.goals).toEqual(expect.arrayContaining(['working-guitar', 'own-song', 'lives-here']));
      // The last yes leads down to the Holding Pen, where the dog sings first and the cat runs to the bathroom.
      expect(state.room).toBe('bathroom');
      // In the dream, what the cat came across turns up: he picks four, and without the AI the
      // game composes the song from them (worlds spec, "A song from the dream").
      state = play(state, [{ type: 'enterWorld', world: 'dream' }]).state;
      const candidates = state.composing?.candidates ?? [];
      expect(candidates).toEqual(expect.arrayContaining(['rival', 'sheryl-caw', 'second-crow', 'third-crow']));
      const picks = candidates.slice(0, 4);
      state = play(state, [...picks.map((id) => activate(`memory:${id}`)), { type: 'songComposed', lines: null }]).state;
      expect(state.song?.picks).toEqual(picks);
      state = play(state, [{ type: 'enterWorld', world: 'street' }]).state;
      expect(state.inventory.carried).toContain('own-song');
      // On the stage he sings the song he dreamed.
      const show = play(state, [activate('door'), ...use('own-song', 'stage')]);
      const said = show.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
      expect(said).toContain(`"${state.song!.lines[0]} / ${state.song!.lines[1]}"`);
      expect(show.events).toContainEqual(expect.objectContaining({ type: 'goalReached', goal: 'first-show' }));
      state = show.state;
      expect(state.act).toBe('2');

      // Acts 2 and 3: the bartender's triggers, by the guitar shown to her.
      state = play(state, [activate('stairs'), activate('door')]).state;
      expect(state.room).toBe('pub');
      const act2 = play(state, use('guitar', 'bartender'));
      const reached = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'goalReached' ? [e.goal] : []));
      expect(reached(act2.events)).toEqual(expect.arrayContaining(['act2-first', 'act2-last']));
      expect(act2.state.act).toBe('3');
      const act3 = play(act2.state, use('guitar', 'bartender'));
      expect(reached(act3.events)).toEqual(expect.arrayContaining(['act3-first', 'act3-last']));
    });
  }

  it('can always open the map in the street once the pub is marked on it, outside the pub and Holding Pen gates', () => {
    for (const room of ['coach-station', 'opening', 'high-street', 'music-shop', 'mayors-office', 'pub']) {
      const there = { ...start, room, at: { ...content.rooms[room]!.start } };
      expect(play(there, [useMap]).state.room, room).toBe('map');
    }
  });
});
