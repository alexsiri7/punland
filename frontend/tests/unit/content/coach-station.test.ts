// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import {
  type Command,
  type FloorPoint,
  type GameEvent,
  type GameState,
  KEEP_APART_M,
  newGame,
  paceIn,
  patroller,
  patrolStep,
  patrolStop,
  speechMs,
  walkSpace,
} from '../../../src/domain';
import { apply, isPresent } from '../../../src/rules';
import { type Step, chooseNext, commandOf, nextsNow } from '../support/chat';
import { ACT1_REPLIES } from './act1Replies';
import { having, hotspotIn, lineAt, linesOf } from './files';

// Act 1's opening as the story has it (story/CANON.md, #116): the Arrival in the coach station,
// the map stand, and the map, played through the rules on the real content.

const content = loadContent();
const activate = (hotspot: string): Command => ({ type: 'activate', hotspot });
/** Picks a reply of the written conversation going on by its target node id (null leaves). */
const pick = (...targets: readonly (string | null)[]): Step => chooseNext(content, ...targets);
/** Picks each reply of one of Act 1's written chats in turn. */
const replies = (chat: keyof typeof ACT1_REPLIES): Step[] => ACT1_REPLIES[chat].map((next) => pick(next));
/** Lionel talked down from his fifty-Pund flat to the room on Gutter Lane, the monitoring box ticked. */
const HAGGLE: Step[] = [
  pick('r-haggle-2'),
  pick('r-haggle-cozy'),
  pick('r-haggle-monitor'),
  pick('r-haggle-stare'),
  pick('r-haggle-some-read', 'r-haggle-zero-deal'),
];
const leave: Command = { type: 'leave' };
/** Takes a free map and has the cop mark The Three Crows on it: what the road up to the pub needs. */
const markedMap: Command[] = [activate('map-stand'), { type: 'select', item: 'map' }, activate('cop')];
/** The map used from the inventory: it opens the Map room in the street world. */
const useMap: Command = { type: 'useItem', item: 'map' };

/** Applies each command, ticking after each until the player stands still and no wait is left. */
function play(state: GameState, commands: readonly Step[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  for (const command of commands) {
    let step = apply(content, state, commandOf(command, state));
    events.push(...step.events);
    while (step.state.walk || step.state.cue) {
      step = apply(content, step.state, { type: 'tick', dtMs: 50 });
      events.push(...step.events);
    }
    state = step.state;
  }
  return { state, events };
}

/** In the music shop, the dog gone with the last string and the sold-out exchange over, at the room's start. */
const inMusicShop = (state: GameState): GameState => ({
  ...state,
  room: 'music-shop',
  at: { ...content.rooms['music-shop']!.start },
  flags: { ...state.flags, 'dog-left': true, 'last-string-bought': true, 'string-sold-out': true },
});

const present = (state: GameState, id: string) =>
  content.rooms[state.room]!.hotspots.some((h) => h.id === id && isPresent(content, state, h));

describe('the coach station', () => {
  // The Arrival is the coach station's start that marks the cat arrived (Act 3's return is another).
  const arrival = content.rooms['coach-station']?.onStart?.find((o) => o.effects.some((e) => 'set' in e && e.set === 'arrived'));
  // Its last effect opens the cop's written chat, which answers him and waits for his reply.
  const arrivalLines = (arrival?.effects ?? []).flatMap((e): { say: string; by?: string }[] => {
    if ('say' in e) return [{ say: e.say, ...(e.by !== undefined && { by: e.by }) }];
    const node = 'converse' in e ? content.conversations[e.converse]?.nodes[e.at ?? ''] : undefined;
    return node?.type === 'line' ? [{ say: node.text, by: node.speaker }] : [];
  });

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
      line: linesOf(hotspotIn(content, 'coach-station', 'map-stand'))[0],
      by: 'player',
    });
    expect([present(state, 'map-stand'), present(state, 'map-stand-taken')]).toEqual([false, true]);
    expect(play(state, [activate('map-stand-taken')]).state.saying?.line).toBe(
      linesOf(hotspotIn(content, 'coach-station', 'map-stand-taken'))[0],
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

  it("talks with the cop, who marks the map only once he has it in hand: his trigger (dialogue spec, \"Objectives and triggers\")", () => {
    // Talking to him, even with an unmarked map, opens his conversation; nothing is marked by talk alone.
    const talking = play(newGame(content), [activate('map-stand'), activate('cop')]).state;
    expect(talking.talking).toBe('cop');
    expect(talking.flags['crows-marked']).toBeUndefined();
    // The model sets off his trigger once the cat has handed him the map: it marks The Three Crows, once.
    const fired = play(talking, [{ type: 'trigger', character: 'cop', trigger: 'answer-crows-pub' }]);
    expect(fired.events).toContainEqual({ type: 'triggerFired', character: 'cop', trigger: 'answer-crows-pub' });
    expect(fired.state.flags['crows-marked']).toBe(true);
    expect(play(fired.state, [leave, activate('road')]).state.room).toBe('map');
    // Not without the map: the rules never take the model on trust.
    const noMap = play(newGame(content), [activate('cop')]).state;
    expect(apply(content, noMap, { type: 'trigger', character: 'cop', trigger: 'answer-crows-pub' }).state.flags['crows-marked']).toBeUndefined();
  });

  it('without the AI, the map handed to the cop sets off his trigger, then only opens his chat', () => {
    const { state, events } = play(newGame(content), markedMap);
    expect(events).toContainEqual({ type: 'triggerFired', character: 'cop', trigger: 'answer-crows-pub' });
    // The scripted exchange as before: his line, the cat's thanks, and his last word.
    const said = events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    const marking = content.knowledge['crows-pub']!;
    expect(marking.line).toBeTruthy();
    expect(said.slice(-3)).toEqual([marking.line, ...linesOf(marking.effects)]);
    expect(state.flags['crows-marked']).toBe(true);
    // An exchange, a cutscene: his line is held up before the cat's thanks, not said over at once.
    let step = apply(content, play(newGame(content), markedMap.slice(0, -1)).state, markedMap.at(-1)!);
    while (step.state.walk && !step.state.cue) step = apply(content, step.state, { type: 'tick', dtMs: 50 });
    expect(step.state.saying?.line).toBe(marking.line);
    expect(step.state.cue).toMatchObject({ line: true });
    const again = play(state, [{ type: 'select', item: 'map' }, activate('cop')]);
    // Marked already, the map handed to him again only opens his chat (the story's, in Annie).
    expect(again.events).toContainEqual(expect.objectContaining({ type: 'conversationStarted', character: 'cop' }));
    expect(again.events).not.toContainEqual(expect.objectContaining({ type: 'triggerFired' }));
  });

  it('opens the map at the way out, which goes to outside The Three Crows, where the cop is not, and back', () => {
    // No markers (#owner, 2026-12-03): the outdoor places are reached only through the map.
    const { state, events } = play(newGame(content), [...markedMap, activate('road')]);
    expect(state.room).toBe('map');
    expect(events).toContainEqual({ type: 'said', line: linesOf(having(hotspotIn(content, 'coach-station', 'road').interactions, { goTo: 'map' }))[0], by: 'player' });
    const outside = play(state, [activate('pub')]).state;
    expect(outside.room).toBe('opening');
    expect(content.rooms.opening!.hotspots.map((h) => h.id)).not.toContain('cop');
    // Back from town, the cat comes in by the town-side door, the way out; only the coach sets him down at the stop.
    const back = play(outside, [useMap, activate('coach-station')]).state;
    expect(back.room).toBe('coach-station');
    const door = content.rooms['coach-station']!.hotspots.find((h) => h.id === 'road')!.walkTo;
    expect(back.at).toEqual(door);
  });
});

describe('the map', () => {
  const withMap = play(newGame(content), [...markedMap, activate('road'), activate('pub')]).state;

  it('opens from the inventory, marking only the places the cat knows about', () => {
    // From the coach station's way out, before the cat has been anywhere: the station and the pub.
    const first = play(newGame(content), [...markedMap, activate('road')]).state;
    expect(['coach-station', 'pub', 'high-street', 'mayors-office'].map((id) => present(first, id))).toEqual([
      true,
      true,
      false,
      false,
    ]);
    // Once he has stood outside the pub, on the High Street, it is marked too; the Mayor's office
    // once the bartender has let her slip.
    const { state } = play(withMap, [useMap]);
    expect(state.room).toBe('map');
    expect(['coach-station', 'pub', 'high-street', 'mayors-office'].map((id) => present(state, id))).toEqual([
      true,
      true,
      true,
      false,
    ]);
    expect(present({ ...state, flags: { ...state.flags, 'mayor-lead': true } }, 'mayors-office')).toBe(true);
  });

  it('opens with the cat standing by the pin of the place he is at', () => {
    // Requirement (scenes spec, "The map"): the cat stands next to the pin of the place he is in.
    const map = content.rooms['map']!;
    const pin = (id: string) => map.hotspots.find((h) => h.id === id)!.walkTo;
    expect(play(withMap, [useMap]).state.at).toEqual(pin('pub'));
    const station = play(withMap, [useMap, activate('coach-station'), useMap]).state;
    expect(station).toMatchObject({ room: 'map', at: pin('coach-station') });
  });

  it('marks the Co-op once the cat has been in it, and opens by its pin from there', () => {
    const opened = play(withMap, [useMap]).state;
    expect(present(opened, 'co-op')).toBe(false);
    const shopped = { ...withMap, visited: [...withMap.visited, 'co-op'], room: 'co-op' };
    const map = play(shopped, [useMap]).state;
    expect(present(map, 'co-op')).toBe(true);
    expect(map.at).toEqual(content.rooms['map']!.hotspots.find((h) => h.id === 'co-op')!.walkTo);
    expect(play(map, [activate('co-op')]).state.room).toBe('co-op');
  });

  it('goes to a marked place, or closes, the map used again, back where it was opened', () => {
    const opened = play(withMap, [useMap]).state;
    expect(play(opened, [activate('coach-station')]).state.room).toBe('coach-station');
    const closed = play(opened, [useMap]).state;
    expect(closed).toMatchObject({ room: 'opening', at: withMap.at });
  });

  it('stays shut until The Three Crows is marked on it: the cat says why, as the way out does', () => {
    const mapBlocked = linesOf(
      having(content.items.map!.onUse, { not: { known: 'crows-named' } }, { not: { flag: 'crows-marked' } }),
    )[0];
    const roadBlocked = linesOf(
      having(hotspotIn(content, 'coach-station', 'road').interactions, { not: { known: 'crows-named' } }, { not: { flag: 'crows-marked' } }),
    )[0];
    const unmarked = play(newGame(content), [activate('map-stand'), useMap]);
    expect(unmarked.state).toMatchObject({ room: 'coach-station', selected: null });
    expect(unmarked.events).toContainEqual({ type: 'said', line: mapBlocked, by: 'player' });
    // Held, whatever else was: a tap on it in the bag never leaves it held instead of answering.
    const holding = play(newGame(content), [activate('map-stand'), { type: 'select', item: 'map' }, useMap]);
    expect(holding.state.selected).toBeNull();
    const out = play(newGame(content), [activate('map-stand'), activate('road')]);
    expect(out.state.room).toBe('coach-station');
    expect(out.events).toContainEqual({ type: 'said', line: roadBlocked, by: 'player' });
  });

  it("can't skip the pub's door before all three crows are met, nor the Holding Pen's stairs before the first show", () => {
    const inPub = play(withMap, [activate('door')]).state;
    expect(inPub.room).toBe('pub');
    const crowsBlocked = linesOf(
      having(content.items.map!.onUse, { visited: 'pub' }, { not: { flag: 'talked-sheryl-caw' } }),
    )[0];
    const notYet = play(inPub, [useMap]);
    expect(notYet.state.room).toBe('pub');
    expect(notYet.events).toContainEqual({ type: 'said', line: crowsBlocked, by: 'player' });
    const waiting = { ...inPub, act: '1', room: 'holding-pen', at: { ...content.rooms['holding-pen']!.start }, addedGoals: ['become-star', 'play-crows', 'first-show'],
      flags: { ...inPub.flags, 'talked-sheryl-caw': true, 'talked-second-crow': true, 'talked-third-crow': true } };
    expect(play(waiting, [useMap]).state.room).toBe('holding-pen');
    const played = { ...waiting, flags: { ...waiting.flags, 'first-show-played': true } };
    expect(play(played, [useMap]).state.room).toBe('map');
  });

  it('opens in reality from any other world, and closes back where the cat was in reality', () => {
    // Requirement (worlds spec): The map from any world. Used in the dream or online, it takes
    // the cat back to reality, with the map open; the world left keeps where the cat was in it.
    const reality = withMap.room;
    for (const room of ['dream', 'feed']) {
      const away = { ...withMap, room, at: { ...content.rooms[room]!.start }, journey: { ...withMap.journey, left: { street: { room: reality, at: { ...withMap.at } } } } };
      const { state, events } = play(away, [useMap]);
      expect(state.room).toBe('map');
      expect(events).toContainEqual({ type: 'worldChanged', world: 'street' });
      expect(state.journey.left[content.rooms[room]!.world]?.room).toBe(room);
      expect(play(state, [useMap]).state).toMatchObject({ room: reality, at: withMap.at });
    }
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
    // Each talk opens a conversation, which takes the player's other input until it ends (#249).
    const met = play(inPub, [activate('sheryl-caw'), ...replies('crowsRules')]).state;
    expect(shown(met)).toEqual(expect.arrayContaining(['convince-sheryl', 'convince-edgar', 'convince-russell']));
    for (const id of ['fix-guitar', 'working-guitar', 'own-song', 'lives-here']) expect(shown(met)).not.toContain(id);
    // Asked what she wants, she sees the broken guitar.
    const talked = play(met, [...replies('askSheryl'), pick(null)]).state;
    expect(shown(talked)).toContain('fix-guitar');
    // The music shop is not named before the cat has talked to its owner.
    for (const id of ['shop-mend', 'working-guitar', 'own-song', 'lives-here']) expect(shown(talked)).not.toContain(id);

    // The cat can't string it himself: the music shop's owner mends it, with the Mayor's hair.
    const holding = { ...talked, inventory: { carried: ['broken-guitar', 'mane-string'], pickedUp: [] } };
    const tied = play(holding, [{ type: 'combine', item: 'mane-string', on: 'broken-guitar' }]);
    expect(tied.state.inventory.carried).toEqual(['broken-guitar', 'mane-string']);
    expect(tied.state.goals).not.toContain('fix-guitar');
    // He strings it with the hair, then hands it over for Gordon's twenty.
    const inShop = { ...inMusicShop(holding), addedGoals: holding.addedGoals, inventory: { carried: [...holding.inventory.carried, 'ingredient-money'], pickedUp: [] } };
    const { state, events } = play(inShop, [
      activate('shop-owner'),
      ...replies('stringGuitar'),
      ...replies('payChef'),
    ]);
    expect(state.goals).toEqual(expect.arrayContaining(['shop-mend', 'new-string', 'fix-guitar']));
    expect(shown(state)).toContain('working-guitar');
    expect(events).toContainEqual({ type: 'goalAdded', goal: 'working-guitar' });
  });

  // Dialogue spec, "Objectives and triggers": Edgar Allan Caw and Russell Caw ask for their
  // conditions in the conversation, once the cat asks what it takes.
  it("adds Edgar's and Russell's conditions only once each has asked for it", () => {
    const met = play(inPub, [activate('sheryl-caw'), ...replies('crowsRules'), pick(null)]).state;
    const talked = play(met, [activate('second-crow'), pick(null), activate('third-crow'), pick(null)]).state;
    expect(shown(talked)).not.toContain('own-song');
    expect(shown(talked)).not.toContain('lives-here');
    const edgar = play(talked, [activate('second-crow'), ...replies('askEdgar'), pick(null)]).state;
    expect(shown(edgar)).toContain('own-song');
    expect(shown(edgar)).not.toContain('lives-here');
    const russell = play(edgar, [activate('third-crow'), ...replies('askRussell'), pick(null)]).state;
    // Russell asks for the approval of a long-standing Punlander.
    expect(shown(russell)).toEqual(expect.arrayContaining(['lives-here', 'get-approval']));
  });

  // Dialogue spec, "Objectives and triggers": shown the working guitar in a conversation, Sheryl
  // Caw sets off a trigger that reaches "Bring the working guitar", the last crow to agree or not.
  // As the last, "Get a slot to play" is reached, and what reaching it does (its `onReach`) takes
  // the cat down to the Holding Pen, out of the conversation.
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

    it('is offered to the last crow too, and leads to the Holding Pen, as the guitar handed over does', () => {
      const last = fixed(['own-song', 'convince-edgar', 'lives-here', 'convince-russell']);
      expect(offered(last)).toEqual(['saw-working-guitar']);
      const chat = play({ ...last, talking: 'sheryl-caw' }, [{ type: 'trigger', character: 'sheryl-caw', trigger: 'saw-working-guitar' }]);
      const { state, events } = play(last, [{ type: 'select', item: 'guitar' }, activate('sheryl-caw')]);
      for (const way of [chat, { state, events }]) {
        expect(way.state.goals).toEqual(expect.arrayContaining(['working-guitar', 'play-crows']));
        expect(way.events).toContainEqual(expect.objectContaining({ type: 'roomChanged', room: 'holding-pen' }));
        expect(way.state.talking).toBeUndefined();
      }
    });
  });
  // Progress spec, Act 1 "The first show": whichever crow agrees last, and however (its trigger in
  // a conversation, or the item given), the cat goes down to the Holding Pen: "Get a slot to play"
  // says so once, in its `onReach` (progress spec, "What reaching a goal does").
  describe('whichever crow agrees last', () => {
    /** What each crow asks for before it says yes, all done already: the guitar mended, the
     * Song Master's cheese brought, and the Mayor's approval, the job and the room on Gutter Lane. */
    const ready = {
      sheryl: ['shop-mend', 'new-string', 'fix-guitar'],
      edgar: ['bring-cheese'],
      russell: [
        'get-approval',
        'connect-amps',
        'clean-bathroom',
        'get-egg',
        'get-herbs',
        'get-butter',
        'get-milk',
        'wash-plates',
        'serve-dish',
        'cook-for-chef',
        'do-chores',
        'hired',
        'get-job',
        'get-address',
      ],
    };
    /** What each crow's yes reaches. */
    const reached = {
      sheryl: ['working-guitar', 'convince-sheryl'],
      edgar: ['own-song', 'convince-edgar'],
      russell: ['lives-here', 'convince-russell'],
    };
    type Crow = keyof typeof reached;
    const crows: { crow: Crow; id: string; item: string; triggers: string[]; goal: string; parent: string }[] = [
      { crow: 'sheryl', id: 'sheryl-caw', item: 'guitar', triggers: ['saw-working-guitar'], goal: 'working-guitar', parent: 'convince-sheryl' },
      { crow: 'edgar', id: 'second-crow', item: 'master-song', triggers: ['heard-own-song'], goal: 'own-song', parent: 'convince-edgar' },
      { crow: 'russell', id: 'third-crow', item: 'mayors-approval', triggers: ['saw-approval'], goal: 'lives-here', parent: 'convince-russell' },
    ];
    /** In the pub with the crows met and asked, every crow's condition met, `agreed` crows won over. */
    const agreed = (crows: Crow[]): GameState => ({
      ...inPub,
      goals: ['arrival', 'go-crows', 'meet-crows', ...Object.values(ready).flat(), ...crows.flatMap((c) => reached[c])],
      addedGoals: [...inPub.addedGoals, 'convince-sheryl', 'convince-edgar', 'convince-russell', 'working-guitar', 'own-song', 'lives-here'],
      flags: {
        'crows-explained': true,
        'talked-sheryl-caw': true,
        'talked-second-crow': true,
        'talked-third-crow': true,
        'dog-sang-first': true,
        'room-rented': true,
      },
      inventory: { carried: ['guitar', 'master-song', 'mayors-approval'], pickedUp: [] },
    });
    const offered = (state: GameState, id: string) =>
      (content.characters[id]!.triggers ?? [])
        .filter((t) => apply(content, { ...state, talking: id }, { type: 'trigger', character: id, trigger: t.id }).events.length > 0)
        .map((t) => t.id);
    const toHoldingPen = expect.objectContaining({ type: 'roomChanged', room: 'holding-pen' });

    for (const { crow, id, item, triggers, goal, parent } of crows) {
      const others = (Object.keys(reached) as Crow[]).filter((c) => c !== crow);

      it(`${crow}: agrees through a trigger while another crow is still to agree`, () => {
        for (const before of [[], [others[0]!], [others[1]!]]) {
          const state = agreed(before);
          const ids = offered(state, id);
          expect(ids, `after ${before.join() || 'nobody'}`).toHaveLength(1);
          expect(triggers).toContain(ids[0]);
          const { state: after, events } = play({ ...state, talking: id }, [{ type: 'trigger', character: id, trigger: ids[0]! }]);
          expect(after.goals).toEqual(expect.arrayContaining([goal, parent]));
          expect(events).not.toContainEqual(toHoldingPen);
        }
      });

      it(`${crow}: as the last crow, its trigger in a conversation and the ${item} given both lead to the Holding Pen`, () => {
        const last = agreed(others);
        expect(offered(last, id)).toEqual(triggers);
        const chat = play({ ...last, talking: id }, [{ type: 'trigger', character: id, trigger: triggers[0]! }]);
        const given = play(last, [{ type: 'select', item }, activate(id)]);
        for (const { state, events } of [chat, given]) {
          expect(state.goals).toEqual(expect.arrayContaining([goal, parent, 'play-crows']));
          expect(events).toContainEqual(toHoldingPen);
          expect(state.talking).toBeUndefined();
        }
      });
    }

    it('after all three have agreed, a talk to any crow or the bartender leads to the Holding Pen', () => {
      const all = { ...agreed(['sheryl', 'edgar', 'russell']), goals: [...agreed(['sheryl', 'edgar', 'russell']).goals, 'play-crows'] };
      for (const who of ['bartender', 'sheryl-caw', 'second-crow', 'third-crow']) {
        const { events } = play(all, [activate(who)]);
        expect(events, who).toContainEqual(toHoldingPen);
      }
    });
  });
});

// Act 1's guitar (dialogue spec, "Objectives and triggers"): the cat takes a hair of the
// Mayor's mane from her hairbrush, and the music shop's owner mends the guitar with it, by his
// triggers, the guitar left with him first or brought with the hair.
describe('the guitar mended at the music shop', () => {
  const act1: GameState = {
    ...newGame(content),
    act: '1',
    goals: ['arrival', 'go-crows', 'meet-crows'],
    addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell', 'fix-guitar'],
    flags: { arrived: true, 'crows-explained': true, 'talked-sheryl-caw': true, 'mayor-lead': true },
    inventory: { carried: ['broken-guitar', 'map'], pickedUp: ['map'] },
    visited: ['coach-station', 'opening', 'pub', 'high-street', 'music-shop'],
  };
  const atMayor: GameState = { ...act1, room: 'mayors-office', at: { ...content.rooms['mayors-office']!.start } };

  it('the dog buys the last pack of strings off the wall: from then on it is gone', () => {
    const entering = { ...act1, room: 'high-street', at: { ...content.rooms['high-street']!.start }, flags: { ...act1.flags } };
    const shop = play(entering, [activate('shop')]);
    expect(shop.state.room).toBe('music-shop');
    const hidden = shop.events.findIndex((e) => e.type === 'hotspotHidden' && e.hotspot === 'last-string');
    const sale = having(content.rooms['music-shop']!.onStart, { set: 'last-string-bought' }).effects;
    const paid = sale.findIndex((e) => 'set' in e && e.set === 'last-string-bought');
    const [sold, off] = [lineAt(sale.slice(0, paid), -1), lineAt(sale.slice(paid), 1)];
    const bought = shop.events.findIndex((e) => e.type === 'said' && e.line === sold);
    const walksOff = shop.events.findIndex((e) => e.type === 'said' && e.line === off);
    expect(bought).toBeGreaterThan(-1);
    // Gone as the owner sells it, before the dog walks off.
    expect(hidden).toBeGreaterThan(bought);
    expect(hidden).toBeLessThan(walksOff);
    expect(present(shop.state, 'last-string')).toBe(false);
    expect(present(shop.state, 'strings')).toBe(true);
    // Before the dog has been, it hangs on the rack.
    expect(present({ ...shop.state, flags: {} }, 'last-string')).toBe(true);
    // A save from before the pack had its flag, the strings sold out: gone too.
    expect(present({ ...shop.state, flags: { 'string-sold-out': true } }, 'last-string')).toBe(false);
  });

  /** Gordon's twenty for the ingredients, which the repair costs. */
  const paid = (state: GameState): GameState => ({ ...state, stats: { ...state.stats, money: 20 } });

  it("plucks a golden mane hair from the Mayor's hairbrush beside her makeup station", () => {
    const plucked = play(atMayor, [activate('hairbrush')]);
    expect(plucked.state.inventory.carried).toContain('mane-string');
    expect(plucked.state.flags['mane-plucked']).toBe(true);
    expect(plucked.state.known).toContain('mem-mayor');
  });

  it('the Mayor grants her official approval only once the cat has the keys to his flat, once', () => {
    // Without the flat key she asks for one, and has nothing to give.
    const noKey = play(atMayor, [activate('mayor')]).state;
    expect(nextsNow(content, noKey)).not.toContain('m-key-1');
    const asked = play({ ...noKey, addedGoals: [...noKey.addedGoals, 'get-approval'] }, [pick(null), activate('mayor'), ...replies('mayorNeedsKey')]).state;
    expect(asked.addedGoals).toContain('get-address');
    expect(asked.inventory.carried).not.toContain('mayors-approval');

    // With gutter-lane-key, she grants mayors-approval and get-approval is reached.
    const withKey: GameState = {
      ...atMayor,
      inventory: { carried: ['broken-guitar', 'map', 'gutter-lane-key'], pickedUp: ['map'] },
    };
    const sealNode = content.conversations['mayor-act1']!.nodes['m-key-3'];
    const sealLine = sealNode?.type === 'line' ? sealNode.text : undefined;
    expect(sealLine).toBeTruthy();
    const given = play(withKey, [activate('mayor'), ...replies('mayorSeal')]);
    expect(given.events).toContainEqual({ type: 'said', by: 'mayor', line: sealLine });
    // Shown the key instead, she gives it too: her trigger.
    const shownKey = play(withKey, [{ type: 'select', item: 'gutter-lane-key' }, activate('mayor')]);
    for (const { state } of [given, shownKey]) {
      expect(state.inventory.carried).toContain('mayors-approval');
      expect(state.flags['mane-given']).toBe(true);
      expect(state.goals).toContain('get-approval');
      // Once only.
      const after = nextsNow(content, play(state, [activate('mayor')]).state);
      expect(after).not.toContain('m-key-1');
      expect(after).not.toContain('m-stand-1');
    }
  });

  it('the guitar left with the owner first: he takes it, needs a string, strings it once handed the hair, and mends it once paid', () => {
    const talking = play(inMusicShop(act1), [activate('shop-owner')]).state;
    // Without the hair, only the guitar can be left; it can't be strung or paid for yet.
    expect(nextsNow(content, talking)).not.toContain('p-string-1');
    expect(nextsNow(content, talking)).not.toContain('p-pay-branch');
    const left = play(talking, replies('leaveGuitar')).state;
    expect(left.inventory.carried).not.toContain('broken-guitar');
    expect(left.inventory.carried).toContain('repair-ticket');
    expect(left.flags['guitar-at-shop']).toBe(true);
    expect(left.addedGoals).toContain('new-string');
    expect(left.goals).not.toContain('fix-guitar');

    const withHair = { ...left, inventory: { carried: ['map', 'repair-ticket', 'mane-string'], pickedUp: ['map'] } };
    const strung = play(withHair, [activate('shop-owner'), ...replies('stringGuitar')]).state;
    expect(strung.goals).toContain('new-string');
    // Not without the twenty the repair costs.
    expect(nextsNow(content, { ...strung, stats: { ...strung.stats, money: 0 } })).not.toContain('p-pay-branch');
    const mended = play(paid(strung), replies('payOwn')).state;
    expect(mended.inventory.carried).toEqual(['map', 'guitar']);
    expect(mended.stats.money).toBe(0);
    expect(mended.flags['guitar-at-shop']).toBe(false);
    expect(mended.goals).toEqual(expect.arrayContaining(['new-string', 'shop-mend', 'fix-guitar']));
    expect(mended.addedGoals).toContain('working-guitar');
  });

  it('the guitar and the hair brought together: he strings it there and then, and mends it once paid', () => {
    const both = { ...inMusicShop(act1), inventory: { carried: ['broken-guitar', 'map', 'mane-string'], pickedUp: ['map'] } };
    const talking = play(both, [activate('shop-owner')]).state;
    // With the hair in hand, he doesn't just keep the guitar.
    expect(nextsNow(content, talking)).not.toContain('p-take-1');
    // Paid from his own money, or with Gordon's twenty.
    for (const way of [paid(both), { ...both, stats: { ...both.stats, money: 0 }, inventory: { ...both.inventory, carried: [...both.inventory.carried, 'ingredient-money'] } }]) {
      const mended = play(way, [activate('shop-owner'), ...replies('stringGuitar'), ...replies(way.stats.money === 0 ? 'payChef' : 'payOwn')]).state;
      expect(mended.inventory.carried).toEqual(['map', 'guitar']);
      expect(mended.stats.money).toBe(0);
      expect(mended.goals).toEqual(expect.arrayContaining(['shop-mend', 'new-string', 'fix-guitar']));
    }
    // The hair and the twenty handed to him, without a word: his triggers.
    const withTwenty = { ...both, inventory: { ...both.inventory, carried: [...both.inventory.carried, 'ingredient-money'] } };
    const handed = play(withTwenty, [
      { type: 'select', item: 'mane-string' },
      activate('shop-owner'),
      { type: 'select', item: 'ingredient-money' },
      activate('shop-owner'),
    ]);
    expect(handed.state.inventory.carried).toEqual(['map', 'guitar']);
  });
});

describe('Lionel Rent-chie in the Co-op', () => {
  it('asked for a room without a job, he sends the cat to find one; with one, he is talked down to the room on Gutter Lane', () => {
    const inCoop: GameState = { ...newGame(content), act: '1', room: 'co-op', at: { ...content.rooms['co-op']!.start }, goals: ['arrival', 'go-crows', 'meet-crows'] };
    const refused = play(inCoop, [activate('landlord'), pick('r-room'), pick('r-price-branch'), pick(null)]).state;
    expect(refused.addedGoals).toContain('get-job');
    expect(refused.flags['room-rented']).toBeUndefined();
    // The rent is whatever the cat has on him, and nothing when he is broke.
    for (const money of [0, 7]) {
      const hired = { ...refused, goals: [...refused.goals, 'hired'], stats: { ...refused.stats, money } };
      const rented = play(hired, [activate('landlord'), pick('r-haggle-1'), ...HAGGLE]).state;
      expect(rented.inventory.carried).toContain('gutter-lane-key');
      expect(rented.flags['room-rented']).toBe(true);
      expect(rented.goals).toContain('get-address');
      expect(rented.stats.money).toBe(0);
    }
  });
});

// #495: walkers give way. The player stands at the map stand, by the cop's rounds: the cop waits
// for him or walks round him, never closer than two footprints apart, and goes on with his rounds.
describe('the cop on his rounds, the player at the map stand', () => {
  const room = content.rooms['coach-station']!;
  const space = walkSpace(room.units);
  const cop = room.hotspots.find((h) => h.id === 'cop')!.target as { at: FloorPoint; patrol: { path: FloorPoint[]; pauseMs?: number } };
  const stand = room.hotspots.find((h) => h.id === 'map-stand')!.walkTo;
  const stops = cop.patrol.path.map((point) => patrolStop(point).at);
  const gait = { space, pace: paceIn(room.units, 'npc'), ease: true };
  const floor = room.walkable.map((point) => space.to(point));
  const metres = (a: FloorPoint) => Math.hypot(space.from(a).x - stand.x, space.from(a).y - stand.y);
  const rounds = (others: FloorPoint[]) => {
    let p = patroller(space.to(cop.at), { ...cop.patrol, path: stops.map((point) => space.to(point)) }, floor, [], gait);
    let nearest = Infinity;
    const reached = new Set<number>();
    for (let t = 0; t < 40_000; t += 33) {
      const step = patrolStep(p, 33, others);
      for (const point of step.arrived) reached.add(point);
      p = step.patroller;
      nearest = Math.min(nearest, metres(p.at));
    }
    return { nearest, reached };
  };

  it('keeps clear of him, and still walks his rounds', () => {
    const { nearest, reached } = rounds([space.to(stand)]);
    expect(nearest).toBeGreaterThanOrEqual(KEEP_APART_M);
    expect(reached.size).toBeGreaterThanOrEqual(2);
  });
});
