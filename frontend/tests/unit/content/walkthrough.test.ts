// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type Command, type GameEvent, type GameState, newGame } from '../../../src/domain';
import { apply, offers } from '../../../src/rules';
import { goalIn, having, linesOf } from './files';

// Every story path stays completable on the real content (progress spec, "Story as content"),
// travelling only by the map between the outdoor places (scenes spec, "The map is the way to
// navigate") and with ZERO AI: every conversation step is reached by an actual offline offer
// returned by `offers()` or a direct item use (dialogue spec, "Triggers without the AI").

const content = loadContent();
const activate = (hotspot: string): Command => ({ type: 'activate', hotspot });
/** Everything on Gordon's recipe card into the mixing bowl. */
const BOWL_UP: Command[] = ['egg', 'herbs', 'butter', 'glass-of-milk'].map((item) => ({ type: 'combine', item, on: 'mixing-bowl' }));
const use = (item: string, hotspot: string): Command[] => [{ type: 'select', item }, activate(hotspot)];
const leave: Command = { type: 'leave' };
/** The Holding Pen's amps wired as the shop's manual says. */
const AMP_LEADS: Command[] = [
  ['lead-bass', 'socket-1'],
  ['lead-treble', 'socket-4'],
  ['lead-mic', 'socket-3'],
  ['lead-mains', 'socket-2'],
].map(([a, b]) => ({ type: 'tieString', a: a!, b: b! }));
/** The bathroom chore: the mess flushed down the last stall (which breaks it), the floor mopped, the stall shut. */
const CLEAN_BATHROOM: Command[] = [
  activate('mess-chips'),
  activate('mess-glass'),
  activate('mess-pint'),
  activate('mess-cloth'),
  activate('last-stall'),
  ...use('bathroom-mess', 'last-stall-open'),
  activate('mop'),
  activate('last-stall-open'),
];
const useMap: Command = { type: 'useItem', item: 'map' };
/** The AI's judgement in a conversation: the character's trigger fires. */
const trigger = (character: string, id: string): Command => ({ type: 'trigger', character, trigger: id });
/** Picking "Show: <item>" in a conversation the AI didn't answer. */
const offer = (character: string, item: string): Command => ({ type: 'offer', character, item });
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

/** The rooms an act sends the player to: its start, and every goTo in its effects (Act 4's endings). */
function actRooms(): string[] {
  const rooms = new Set<string>();
  const walk = (value: unknown): void => {
    if (Array.isArray(value)) value.forEach(walk);
    else if (value !== null && typeof value === 'object') {
      const entry = value as Record<string, unknown>;
      if (typeof entry.goTo === 'string') rooms.add(entry.goTo);
      Object.values(entry).forEach(walk);
    }
  };
  for (const act of Object.values(content.acts)) {
    if (act.start?.room) rooms.add(act.start.room);
    walk(act);
  }
  return [...rooms];
}

/** The places outdoors, each a pin on the map. */
const OUTDOORS = ['coach-station', 'opening', 'high-street'];

describe('getting around by the map', () => {
  it('has no markers: no outdoor place leads straight to another, only to the map or indoors', () => {
    for (const room of OUTDOORS) {
      for (const to of exits(room)) expect(OUTDOORS, `${room} -> ${to}`).not.toContain(to);
    }
    const pins = exits('map');
    for (const room of [...OUTDOORS, 'city-hall']) expect(pins).toContain(room);
  });

  it('reaches every room of the street from the coach station or where an act takes the player, the map opening anywhere in the street', () => {
    const street = Object.keys(content.rooms).filter((id) => content.rooms[id]!.world === 'street');
    const seen = new Set(['coach-station', ...actRooms().filter((id) => content.rooms[id]?.world === 'street')]);
    const queue = [...seen];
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

describe('Act 1 to Act 2 completely offline (zero AI), by the map', () => {
  const begun = play(newGame(content), [{ type: 'begin' }, leave]).state;
  const offerTrigger = (character: string, id: string): Command => ({ type: 'offer', character, trigger: id });

  /** Asserts that `triggerId` is genuinely offered offline by `offers()` right now, then picks it. */
  function pickOfflineTrigger(state: GameState, character: string, triggerId: string): GameState {
    const available = offers(content, state, character);
    expect(
      available.some((o) => (o.kind === 'say' || o.kind === 'ask') && o.trigger === triggerId),
      `expected offline offer "${triggerId}" on "${character}", got: ${JSON.stringify(available)}`,
    ).toBe(true);
    return play(state, [offerTrigger(character, triggerId)]).state;
  }

  /**
   * Up to Russell's three conditions met, the guitar mended and the Song Master's song carried: ready
   * for the three yeses, using ONLY offline options (zero AI `trigger` commands).
   */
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

    // The crows: Sheryl explains the rules via her offline offer (no AI!), and each asks for its condition.
    state = play(state, [activate('sheryl-caw')]).state;
    state = pickOfflineTrigger(state, 'sheryl-caw', 'explained-rules');
    state = play(state, [...use('broken-guitar', 'sheryl-caw')]).state;
    state = play(state, [...use('broken-guitar', 'second-crow'), activate('second-crow'), leave]).state;
    // Russell asks for the approval of a long-standing Punlander via his offline offer or broken guitar.
    state = play(state, [activate('third-crow')]).state;
    state = pickOfflineTrigger(state, 'third-crow', 'asked-for-proof');
    expect(state.addedGoals).toEqual(expect.arrayContaining(['fix-guitar', 'own-song', 'lives-here', 'get-approval']));

    // The bartender's answer: the music shop. Nobody names the Mayor.
    state = play(state, [activate('bartender'), offerTrigger('bartender', 'answer-shop-strings')]).state;
    expect(state.flags['mayor-lead']).toBeUndefined();

    // Bob Marrow won't have the cat busk without a permit, and marks City Hall on his map. The permit
    // is on its counter, and the Mayor's office through its grand door: she explains you need a flat key
    // (opening get-address), and Paws plucks a golden hair straight from her hairbrush.
    // Then Lionel in the Co-op explains he only rents to folk with a job (opening get-job).
    state = play(state, [activate('door'), ...travel('high-street'), activate('bob-marrow'), offerTrigger('bob-marrow', 'mark-city-hall'), leave]).state;
    expect(state.flags['mayor-lead']).toBe(true);
    state = play(state, [
      ...travel('mayors-office'),
      activate('permits-counter'),
      activate('mayors-door'),
      ...use('broken-guitar', 'mayor'),
      activate('hairbrush'),
      // Her door leads to City Hall, whose own opens the map.
      activate('door'),
      activate('door'),
      activate('high-street'),
      activate('co-op-door'),
      activate('landlord'),
      offerTrigger('landlord', 'answer-landlord-own'),
      ...travel('pub'),
      activate('door'),
      activate('bartender'),
      offerTrigger('bartender', 'answer-trial-job'),
    ]).state;
    expect(state.inventory.carried).toEqual(expect.arrayContaining(['mane-string', 'busking-permit']));
    expect(state.flags['mane-plucked']).toBe(true);

    // The kitchen: Gordon's brief (and 20 for the ingredients) and the pantry's butter (the cheese is
    // chained up). The sink gives a dirty plate from the first click, before Gordon asks for one.
    state = play(state, [activate('kitchen'), activate('gordon-ram-sey'), activate('pantry-closed'), activate('butter-dish'), activate('cheese-bell'), activate('sink'), activate('door')]).state;
    expect(state.inventory.carried).toEqual(expect.arrayContaining(['butter', 'ingredient-money']));
    expect(state.inventory.carried).not.toContain('cheese');
    expect(state.inventory.carried).toContain('dirty-plate');
    // The bartender pours the milk.
    state = play(state, [activate('bartender'), offerTrigger('bartender', 'serve-milk'), leave]).state;

    // The Holding Pen, and out by its steps to the street.
    state = play(state, [activate('stairs'), activate('amps'), { type: 'closeStrings' }, activate('bathroom-door'), ...CLEAN_BATHROOM, activate('door'), activate('stairs')]).state;
    expect(state.room).toBe('opening');

    // The High Street by the map: the shop's last string gone, and the Song Master's flyer.
    state = play(state, [...travel('high-street'), activate('shop'), activate('shop-owner'), leave, activate('amp-manual'), activate('door'), activate('co-op-door'), activate('lesson-flyer'), activate('door')]).state;
    expect(state.flags['string-sold-out']).toBe(true);

    // The shop strings the guitar with the hair and mends it for Gordon's 20, and busking by Bob earns the herbs.
    state = play(state, [activate('shop'), ...use('mane-string', 'shop-owner'), ...use('ingredient-money', 'shop-owner'), activate('door'), activate('busking-pitch')]).state;
    expect(state.inventory.carried).toEqual(expect.arrayContaining(['guitar', 'herbs']));
    expect(state.inventory.carried).not.toContain('broken-guitar');
    expect(state.addedGoals).toContain('working-guitar');

    // An egg from a Co-op hen: take the spray can Baa-nksy hands over in the alley, graffiti the outside NO FOXES sign into NO LOXES, then invite the fox inside to startle her out of her hiccups.
    state = play(state, [
      activate('alley'),
        activate('door'),
      ...use('spray-can', 'no-foxes-outside-clean'),
      activate('passer-fox'),
      { type: 'trigger', character: 'pub-regular-fox', trigger: 'follow-to-coop' },
      { type: 'leave' },
      activate('co-op-door'),
      activate('laid-egg'),
      activate('door'),
    ]).state;
    expect(state.inventory.carried).toContain('egg');
    state = play(state, [...travel('pub'), activate('door'), activate('kitchen'), activate('mixing-bowl'), ...BOWL_UP, ...use('mixing-bowl', 'stove')]).state;
    expect(state.inventory.carried).toContain('omelette-pan');
    // Straight from the pan won't do for Gordon: the dirty plate from the sink, which the goat at the bar licks clean.
    state = play(state, [...use('omelette-pan', 'gordon-ram-sey'), activate('door'), ...use('dirty-plate', 'regular-goat'), leave]).state;
    expect(state.flags['plate-cleaned']).toBe(true);
    state = play(state, [{ type: 'combine', item: 'omelette-pan', on: 'clean-plate' }, activate('kitchen')]).state;
    expect(state.inventory.carried).toContain('herb-omelette');
    // The omelette gives Gordon the munchies: he unchains the cheese, and a slice goes missing.
    state = play(state, [...use('herb-omelette', 'gordon-ram-sey'), activate('cheese-bell')]).state;
    expect(state.inventory.carried).toContain('cheese');
    // Down to the Holding Pen: the amps wired by the shop's manual.
    state = play(state, [activate('door'), activate('stairs'), activate('amps'), ...AMP_LEADS, { type: 'closeStrings' }]).state;
    expect(state.goals).toContain('connect-amps');
    state = play(state, [activate('stairs'), activate('door'), activate('bartender'), offerTrigger('bartender', 'answer-job-hired')]).state;
    expect(state.goals).toContain('hired');

    // The landlord in the Co-op rents him a room on Gutter Lane, now he has a job.
    state = play(state, [activate('door'), ...travel('high-street'), activate('co-op-door'), activate('landlord'), activate('door')]).state;
    expect(state.inventory.carried).toContain('gutter-lane-key');
    expect(state.flags['room-rented']).toBe(true);

    // Back to the Mayor's office: showing her the flat key earns her official seal of approval.
    state = play(state, [...travel('mayors-office'), activate('mayors-door'), ...use('gutter-lane-key', 'mayor'), activate('door'), activate('door')]).state;
    expect(state.inventory.carried).toContain('mayors-approval');
    expect(state.goals).toContain('get-approval');

    // The Song Master's lesson, which the intercom lets in only with the cheese.
    state = play(state, [activate('high-street'), ...use('cheese', 'intercom'), activate('flat-door')]).state;
    expect(state.room).toBe('high-street');
    expect(state.inventory.carried).toContain('master-song');

    state = play(state, [...travel('pub'), activate('door')]).state;
    expect(state.room).toBe('pub');
    return state;
  }
  const start = ready();

  const yes: Record<string, Command[]> = {
    sheryl: use('guitar', 'sheryl-caw'),
    edgar: use('master-song', 'second-crow'),
    russell: use('mayors-approval', 'third-crow'),
  };
  const orders = [
    ['sheryl', 'edgar', 'russell'],
    ['sheryl', 'russell', 'edgar'],
    ['edgar', 'sheryl', 'russell'],
    ['edgar', 'russell', 'sheryl'],
    ['russell', 'sheryl', 'edgar'],
    ['russell', 'edgar', 'sheryl'],
  ];

  // Scenes spec, "Zooming in": the stage camera zooms on whoever sings, the dog and then the cat.
  it('zooms in on each song on the Holding Pen stage, the dog\'s and the cat\'s, and back out', () => {
    const zooms = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'zoomed' ? [e.hotspot] : []));
    const dog = play(start, ['sheryl', 'edgar', 'russell'].flatMap((crow) => yes[crow]!));
    expect(zooms(dog.events)).toEqual(['rival', 'player', null, 'mirror', null]);
    const dolly = dog.events.findIndex((e) => e.type === 'zoomed' && e.dolly !== undefined);
    const realisation = dog.events
      .slice(dolly)
      .filter((e) => e.type === 'zoomed' || e.type === 'expressed' || (e.type === 'said' && e.by === 'player'));
    // It is the Song Master's song, and singing it now would look like copying: his two lines as it sinks in.
    const dogSings = having(content.rooms['holding-pen']!.onStart, { set: 'dog-sang-first' }).effects;
    const realised = linesOf(dogSings.slice(dogSings.findIndex((e) => 'expression' in e && e.expression === 'surprised'))).slice(0, 2);
    expect(realised).toHaveLength(2);
    expect(realisation.slice(0, 4)).toEqual([
      { type: 'zoomed', hotspot: 'player', dolly: 3000 },
      { type: 'expressed', who: 'player', expression: 'surprised' },
      ...realised.map((line) => expect.objectContaining({ type: 'said', line })),
    ]);
    expect(dog.events).toContainEqual({ type: 'expressed', who: 'player', expression: 'neutral' });
    // Scenes spec, "In the mirror".
    const bathroom = dog.events.slice(dog.events.findIndex((e) => e.type === 'roomChanged' && e.room === 'bathroom'));
    const mirror = bathroom.findIndex((e) => e.type === 'zoomed' && e.hotspot === 'mirror');
    expect(mirror).toBeGreaterThan(0);
    // What he says to the glass while it is close up, and what he can do about it once it is not.
    const dreamOpens = having(content.rooms.bathroom!.onStart, { set: 'dream-open' }).effects;
    const seen = linesOf(dreamOpens.slice(dreamOpens.findIndex((e) => 'zoom' in e), dreamOpens.findIndex((e) => 'zoomOut' in e)));
    const after = linesOf(dreamOpens.slice(dreamOpens.findIndex((e) => 'zoomOut' in e)));
    const lines = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    const out = bathroom.findIndex((e) => e.type === 'zoomed' && e.hotspot === null);
    expect(out).toBeGreaterThan(mirror);
    expect(lines(bathroom.slice(mirror, out))).toEqual(seen);
    expect(lines(bathroom.slice(out))).toEqual(after);
    expect(dog.state.room).toBe('bathroom');
    expect(dog.state.at.y).toBeLessThan(-1.8);
    expect(dog.state.flags['dream-open']).toBe(true);
    let state = play(dog.state, [{ type: 'enterWorld', world: 'dream' }, activate('songbook')]).state;
    const picks = (state.composing?.candidates ?? []).slice(0, 3).map((memory): Command => ({ type: 'songPick', memory }));
    state = play(state, [...picks, { type: 'songComposed', lines: null }]).state;
    expect(state.room).toBe('holding-pen');
    const cat = play(state, use('own-song', 'stage'));
    // His song, then the gloomy crow dancing at the party upstairs.
    expect(zooms(cat.events)).toEqual(['player', null, 'second-crow', null]);
    // Up from the basement to the party, and on to the pub once it is over, closed for the night.
    expect(cat.events.flatMap((e) => (e.type === 'roomChanged' ? [e.room] : []))).toEqual(['pub-party', 'pub']);
    expect(cat.state.flags['pub-closed']).toBe(true);
  });

  for (const order of orders) {
    it(`plays the first show and starts Act 2: ${order.join(', then ')}`, () => {
      let state = play(start, order.flatMap((crow) => yes[crow]!)).state;
      expect(state.goals).toEqual(expect.arrayContaining(['working-guitar', 'own-song', 'lives-here']));
      // The last yes leads down to the Holding Pen, where the dog sings first and the cat runs to the bathroom.
      expect(state.room).toBe('bathroom');
      // In the dream he writes in the songbook as in every act: three memories make a song, and
      // without the AI the game composes it from their lines (worlds spec, "A song from the dream").
      state = play(state, [{ type: 'enterWorld', world: 'dream' }, activate('songbook')]).state;
      expect(state.composing).toMatchObject({ need: 3, memories: true });
      const candidates = state.composing?.candidates ?? [];
      expect(candidates.length).toBeGreaterThanOrEqual(3);
      const picks = candidates.slice(0, 3);
      state = play(state, [...picks.map((memory): Command => ({ type: 'songPick', memory })), { type: 'songComposed', lines: null }]).state;
      expect(state.song?.memories).toEqual(picks);
      // Eyes open: he wakes back in the street, by the Holding Pen's stage.
      expect(state.room).toBe('holding-pen');
      expect(state.inventory.carried).toContain('own-song');
      // On the stage he sings the song he dreamed.
      const show = play(state, use('own-song', 'stage'));
      const said = show.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
      expect(said).toContain(`"${state.song!.lines[0]} / ${state.song!.lines[1]}"`);
      expect(show.events).toContainEqual(expect.objectContaining({ type: 'goalReached', goal: 'first-show' }));
      expect(show.state.act).toBe('2');
      expect(show.state.room).toBe('pub');
    });
  }

  // Progress spec, "The first show": "All three crows agree" is one moment, whichever crow says
  // the last yes and however it is said.
  describe('all three crows agree, however the last yes lands', () => {
    const AGREE = linesOf(goalIn(content, 'play-crows').onReach)[0];
    const lastYes: Record<string, { first: string[]; last: Command[] }> = {
      'Sheryl Caw, shown the guitar': { first: ['edgar', 'russell'], last: yes.sheryl! },
      'Edgar Allan Caw, given the song': { first: ['sheryl', 'russell'], last: yes.edgar! },
      'Russell Caw, shown the approval': { first: ['sheryl', 'edgar'], last: yes.russell! },
      'Sheryl Caw, in a conversation': { first: ['edgar', 'russell'], last: [activate('sheryl-caw'), trigger('sheryl-caw', 'saw-working-guitar')] },
      'Edgar Allan Caw, in a conversation': { first: ['sheryl', 'russell'], last: [activate('second-crow'), trigger('second-crow', 'heard-own-song')] },
      'Russell Caw, in a conversation': { first: ['sheryl', 'edgar'], last: [activate('third-crow'), trigger('third-crow', 'saw-approval')] },
      'Sheryl Caw, offered in a conversation': { first: ['edgar', 'russell'], last: [activate('sheryl-caw'), offer('sheryl-caw', 'guitar')] },
      'Edgar Allan Caw, offered in a conversation': { first: ['sheryl', 'russell'], last: [activate('second-crow'), offer('second-crow', 'master-song')] },
      'Russell Caw, offered in a conversation': { first: ['sheryl', 'edgar'], last: [activate('third-crow'), offer('third-crow', 'mayors-approval')] },
    };
    for (const [how, { first, last }] of Object.entries(lastYes)) {
      it(`by ${how}`, () => {
        const before = play(start, first.flatMap((crow) => yes[crow]!)).state;
        expect(before.goals).not.toContain('play-crows');
        const { state, events } = play(before, last);
        const said = events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
        expect(said.filter((line) => line === AGREE)).toHaveLength(1);
        expect(events).toContainEqual({ type: 'goalAdded', goal: 'first-show' });
        expect(state.goals).toContain('play-crows');
        const rooms = events.flatMap((e) => (e.type === 'roomChanged' ? [e.room] : []));
        expect(rooms.slice(0, 2)).toEqual(['holding-pen', 'bathroom']);
        const agreed = events.findIndex((e) => e.type === 'said' && e.line === AGREE);
        expect(agreed).toBeLessThan(events.findIndex((e) => e.type === 'roomChanged'));
        expect(state.talking).toBeUndefined();
      });
    }
  });

  it('can always open the map in the street once the pub is marked on it, outside the pub and Holding Pen gates', () => {
    for (const room of ['coach-station', 'opening', 'high-street', 'music-shop', 'mayors-office', 'pub']) {
      const there = { ...start, room, at: { ...content.rooms[room]!.start } };
      expect(play(there, [useMap]).state.room, room).toBe('map');
    }
  });

  it('stays offline-completable when dropping off the broken guitar at the music shop BEFORE visiting the Mayor or crows', () => {
    // Reproduces the exact blind-playtester order: leave broken-guitar at Mr P. Ano's shop first
    // (carrying repair-ticket, NOT broken-guitar), then talk to Edgar, Russell, the Mayor, and Bartender offline.
    let { state } = play(begun, [
      activate('map-stand'),
      ...use('map', 'cop'),
      activate('road'),
      activate('pub'),
      activate('door'),
      activate('sheryl-caw'),
    ]);
    state = pickOfflineTrigger(state, 'sheryl-caw', 'explained-rules');
    state = play(state, [
      ...use('broken-guitar', 'sheryl-caw'),
      activate('second-crow'),
      leave,
      activate('third-crow'),
      leave,
      activate('bartender'),
    ]).state;
    state = pickOfflineTrigger(state, 'bartender', 'answer-shop-strings');

    // Visit music shop first and hand over broken-guitar (so player no longer carries broken-guitar).
    state = play(state, [activate('door'), ...travel('high-street'), activate('shop')]).state;
    expect(state.room).toBe('music-shop');
    state = play(state, [activate('shop-owner')]).state;
    expect(state.talking).toBe('shop-owner');
    expect(offers(content, state, 'shop-owner')).toContainEqual({ kind: 'show', item: 'broken-guitar', name: content.items['broken-guitar']!.name });
    state = play(state, [offer('shop-owner', 'broken-guitar'), activate('door')]).state;
    expect(state.inventory.carried).not.toContain('broken-guitar');
    expect(state.inventory.carried).toContain('repair-ticket');

    // Back in the pub WITHOUT broken-guitar: Edgar & Russell still offer their offline questions!
    state = play(state, [...travel('pub'), activate('door'), activate('second-crow')]).state;
    state = pickOfflineTrigger(state, 'second-crow', 'asked-for-song');
    expect(state.addedGoals).toContain('own-song');

    state = play(state, [activate('third-crow')]).state;
    state = pickOfflineTrigger(state, 'third-crow', 'asked-for-proof');
    expect(state.addedGoals).toContain('lives-here');

    // The bartender offers the trial job offline!
    state = play(state, [activate('bartender')]).state;
    state = pickOfflineTrigger(state, 'bartender', 'offered-job');
    expect(state.flags['job-offered']).toBe(true);
    expect(state.addedGoals).toContain('do-chores');

    // Mayor's Office WITHOUT broken-guitar: Mayor still offers asked-for-key offline!
    state = play(state, [activate('door'), ...travel('high-street'), activate('bob-marrow')]).state;
    state = pickOfflineTrigger(state, 'bob-marrow', 'mark-city-hall');
    state = play(state, [leave, ...travel('mayors-office'), activate('mayors-door'), activate('mayor')]).state;
    state = pickOfflineTrigger(state, 'mayor', 'asked-for-key');
    expect(state.addedGoals).toContain('get-address');
  });

  it('starts Act 2 day loop offline via the bartender prime-slot-plan offer', () => {
    const act2Start: GameState = {
      ...start,
      act: '2',
      room: 'pub',
      at: { ...content.rooms.pub!.start },
      goals: ['help-close'],
      addedGoals: ['star-act2', 'help-close', 'prime-slot'],
      flags: { ...start.flags },
    };
    let state = play(act2Start, [activate('bartender')]).state;
    state = pickOfflineTrigger(state, 'bartender', 'prime-slot-plan');
    expect(state.flags['band-name-asked']).toBe(true);
    expect(state.day).toBeGreaterThanOrEqual(1);
  });
});

describe("the Song Master's song in the dream", () => {
  /** The cat's lines as the Song Master's lesson dreams, carrying `guitar` (the broken one, or mended). */
  function lesson(guitar: 'broken-guitar' | 'guitar'): string[] {
    const begun = newGame(content);
    const dreaming: GameState = {
      ...begun,
      room: 'dream',
      flags: { ...begun.flags, 'lesson-dreaming': true },
      inventory: { ...begun.inventory, carried: [guitar] },
    };
    // The lesson's dream ends back in the flat, and the flat's own cutscene sees him out.
    const { state, events } = play(dreaming, [{ type: 'begin' }]);
    expect(state.flags['lesson-dreamed']).toBe(true);
    return events.flatMap((e) => (e.type === 'said' && e.by === 'player' ? [e.line] : []));
  }

  /** The cat's own lines in the lesson's dream as written for one guitar, and for the other. */
  const his = (guitar: object) =>
    linesOf(having(content.rooms.dream!.onStart, { flag: 'lesson-dreaming' }, guitar).effects.filter((e) => 'say' in e && e.by === undefined));
  const [broken, mended] = [his({ not: { has: 'guitar' } }), his({ has: 'guitar' })];

  it('is about the cat while his guitar is broken', () => {
    expect(lesson('broken-guitar')).toEqual(expect.arrayContaining(broken));
  });

  it('was about the cat once the shop has mended his guitar (the guitar first, then the lesson)', () => {
    const lines = lesson('guitar');
    expect(lines).toEqual(expect.arrayContaining(mended));
    expect(broken.filter((line) => lines.includes(line))).toEqual([]);
  });
});
