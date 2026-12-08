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
  const begun = play(newGame(content), [{ type: 'begin' }, leave]).state;

  /**
   * Up to the crows met, asked and the guitar fixed, the Song Master's song carried: ready for the
   * three yeses. The music shop's owner mends the guitar with the Mayor's hair for its string, in
   * either order: the guitar left with him first, or the guitar and the hair brought together.
   */
  function ready(order: 'guitar first' | 'both together'): GameState {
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

    // The bartender's first hint, by the broken guitar shown to her: the music shop.
    const shopHint = play(state, use('broken-guitar', 'bartender'));
    expect(shopHint.events).toContainEqual(expect.objectContaining({ type: 'triggerFired', character: 'bartender', trigger: 'answer-shop-strings' }));
    state = shopHint.state;
    if (order === 'both together') {
      // Her second, by the broken guitar again: the Mayor.
      const mayorHint = play(state, use('broken-guitar', 'bartender'));
      expect(mayorHint.events).toContainEqual(expect.objectContaining({ type: 'triggerFired', character: 'bartender', trigger: 'answer-meet-mayor' }));
      state = mayorHint.state;
    }

    // The High Street by the map: the music shop, its owner, its flyer, and the Song Master's lesson.
    state = play(state, [activate('door'), ...travel('high-street')]).state;
    expect(state.room).toBe('high-street');
    state = play(state, [activate('shop'), activate('shop-owner'), leave, activate('lesson-flyer')]).state;
    expect(state.inventory.carried).toContain('lesson-flyer');
    expect(state.flags['string-sold-out']).toBe(true);
    if (order === 'guitar first') {
      // The broken guitar left with the owner, for a repair ticket: he will mend it once there is a string.
      const left = play(state, use('broken-guitar', 'shop-owner'));
      expect(left.events).toContainEqual(expect.objectContaining({ type: 'triggerFired', character: 'shop-owner', trigger: 'took-guitar' }));
      expect(left.state.inventory.carried).not.toContain('broken-guitar');
      expect(left.state.inventory.carried).toContain('repair-ticket');
      expect(left.state.addedGoals).toContain('new-string');
      state = left.state;
    }
    state = play(state, [activate('door'), activate('intercom'), activate('flat-door')]).state;
    expect(state.room).toBe('high-street');
    expect(state.inventory.carried).toContain('master-song');

    if (order === 'guitar first') {
      // With the guitar at the shop, the bartender's hint about the Mayor comes by its repair ticket.
      state = play(state, [...travel('pub'), activate('door')]).state;
      const mayorHint = play(state, use('repair-ticket', 'bartender'));
      expect(mayorHint.events).toContainEqual(
        expect.objectContaining({ type: 'triggerFired', character: 'bartender', trigger: 'answer-meet-mayor' }),
      );
      state = play(mayorHint.state, [activate('door')]).state;
    }
    expect(state.flags['mayor-lead']).toBe(true);

    // The Mayor's office by the map: talked to, she is convinced the cat is staying (her trigger,
    // by the broken guitar, or the repair ticket for it, shown to her without the AI) and gives
    // him a hair from her mane.
    state = play(state, [...travel('mayors-office'), activate('mayor'), leave]).state;
    expect(state.inventory.carried).not.toContain('mane-string');
    const shown = order === 'guitar first' ? 'repair-ticket' : 'broken-guitar';
    const mane = play(state, use(shown, 'mayor'));
    expect(mane.events).toContainEqual(
      expect.objectContaining({ type: 'triggerFired', character: 'mayor', trigger: order === 'guitar first' ? 'gave-mane-ticket' : 'gave-mane' }),
    );
    state = mane.state;
    expect(state.inventory.carried).toContain('mane-string');
    expect(state.goals).toContain('new-string');

    // Back to the music shop: the owner strings the guitar with her hair.
    state = play(state, [activate('door'), ...travel('high-street'), activate('shop')]).state;
    const mended = play(state, use('mane-string', 'shop-owner'));
    expect(mended.events).toContainEqual(expect.objectContaining({ type: 'triggerFired', character: 'shop-owner', trigger: 'mended-guitar' }));
    state = mended.state;
    expect(state.inventory.carried).toContain('guitar');
    expect(state.inventory.carried).not.toContain('broken-guitar');
    expect(state.inventory.carried).not.toContain('mane-string');
    expect(state.inventory.carried).not.toContain('repair-ticket');
    expect(state.goals).toEqual(expect.arrayContaining(['shop-mend', 'new-string', 'fix-guitar']));
    expect(state.addedGoals).toContain('working-guitar');

    state = play(state, [activate('door'), ...travel('pub'), activate('door')]).state;
    expect(state.room).toBe('pub');
    return state;
  }
  const start = ready('both together');
  const guitarFirst = ready('guitar first');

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
    // The dog's song, then the cat's realisation: a dolly zoom on his surprised face as he thinks it;
    // then, in the bathroom, the camera on the mirror while he talks to himself.
    expect(zooms(dog.events)).toEqual(['rival', 'player', null, 'mirror', null]);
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
    // Scenes spec, "In the mirror": he walks up to the mirror, his back to the room,
    // and the camera frames him and his reflection while he talks himself round to the dream.
    const bathroom = dog.events.slice(dog.events.findIndex((e) => e.type === 'roomChanged' && e.room === 'bathroom'));
    const mirror = bathroom.findIndex((e) => e.type === 'zoomed' && e.hotspot === 'mirror');
    expect(mirror).toBeGreaterThan(0);
    expect(bathroom.slice(mirror).some((e) => e.type === 'said' && /mirror/.test(e.line))).toBe(true);
    const out = bathroom.findIndex((e) => e.type === 'zoomed' && e.hotspot === null);
    expect(out).toBeGreaterThan(mirror);
    expect(bathroom.slice(out).some((e) => e.type === 'said' && /I can dream/.test(e.line))).toBe(true);
    // He ends at the mirror, his back to the room (the room is in metres: y is its depth).
    expect(dog.state.room).toBe('bathroom');
    expect(dog.state.at.y).toBeLessThan(-1.8);
    expect(dog.state.flags['dream-open']).toBe(true);
    // The song from the dream: four of the candidates, composed without the AI.
    let state = play(dog.state, [{ type: 'enterWorld', world: 'dream' }]).state;
    const picks = (state.composing?.candidates ?? []).slice(0, 4).map((id) => activate(`memory:${id}`));
    state = play(state, [...picks, { type: 'songComposed', lines: null }, { type: 'enterWorld', world: 'street' }]).state;
    state = play(state, [activate('door')]).state;
    const cat = play(state, use('own-song', 'stage'));
    expect(zooms(cat.events)).toEqual(['player', null]);
  });

  for (const [order, from] of [
    ...orders.map((o) => [o, 'both together'] as const),
    ...orders.slice(0, 2).map((o) => [o, 'guitar first'] as const),
  ]) {
    it(`plays the first show and Acts 2 and 3, the guitar and the hair ${from === 'guitar first' ? 'brought one after the other' : 'brought together'}: ${order.join(', then ')}`, () => {
      let state = play(from === 'guitar first' ? guitarFirst : start, order.flatMap((crow) => yes[crow]!)).state;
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
      state = play(state, [activate('stairs')]).state;
      expect(state.room).toBe('opening');
      // Back down the steps outside the pub, and up again: the Holding Pen is reached from the street.
      const back = play(state, [activate('stairs')]);
      expect(back.state.room).toBe('holding-pen');
      expect(back.events.some((e) => e.type === 'said' && /Bark!/.test(e.line))).toBe(false);
      state = play(back.state, [activate('stairs'), activate('door')]).state;
      expect(state.room).toBe('pub');
      const act2 = play(state, use('guitar', 'bartender'));
      const reached = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'goalReached' ? [e.goal] : []));
      expect(reached(act2.events)).toEqual(expect.arrayContaining(['act2-first', 'act2-last']));
      expect(act2.state.act).toBe('3');
      const act3 = play(act2.state, use('guitar', 'bartender'));
      expect(reached(act3.events)).toEqual(expect.arrayContaining(['act3-first', 'act3-last']));
    });
  }

  // Progress spec, "The first show": "All three crows agree" is one moment, whichever crow says
  // the last yes and however it is said. It plays once, the first show is added, and the cat goes
  // down to the Holding Pen (whose cutscene takes him on to the bathroom).
  describe('all three crows agree, however the last yes lands', () => {
    const AGREE = 'All three crows agree. My first show, at The Three Crows!';
    const lastYes: Record<string, { first: string[]; last: Command[] }> = {
      'Sheryl Caw, shown the guitar': { first: ['edgar', 'russell'], last: yes.sheryl! },
      'Edgar Allan Caw, given the song': { first: ['sheryl', 'russell'], last: yes.edgar! },
      'Russell Caw, shown the guitar': { first: ['sheryl', 'edgar'], last: yes.russell! },
      'the bartender, shown the guitar': { first: ['sheryl', 'edgar'], last: yes['russell by the bartender']! },
      // The same yeses said by the AI: a conversation, and the character's trigger it sets off.
      'Sheryl Caw, in a conversation': { first: ['edgar', 'russell'], last: [activate('sheryl-caw'), trigger('sheryl-caw', 'saw-working-guitar')] },
      'Edgar Allan Caw, in a conversation': { first: ['sheryl', 'russell'], last: [activate('second-crow'), trigger('second-crow', 'heard-own-song')] },
      'Russell Caw, in a conversation': { first: ['sheryl', 'edgar'], last: [activate('third-crow'), trigger('third-crow', 'saw-mayors-hair')] },
      'the bartender, in a conversation': { first: ['sheryl', 'edgar'], last: [activate('bartender'), trigger('bartender', 'saw-mayors-hair')] },
      // Without the AI, the conversation offers what the character still holds for the cat (PR 284).
      'Sheryl Caw, offered in a conversation': { first: ['edgar', 'russell'], last: [activate('sheryl-caw'), offer('sheryl-caw', 'guitar')] },
      'Edgar Allan Caw, offered in a conversation': { first: ['sheryl', 'russell'], last: [activate('second-crow'), offer('second-crow', 'master-song')] },
      'Russell Caw, offered in a conversation': { first: ['sheryl', 'edgar'], last: [activate('third-crow'), offer('third-crow', 'guitar')] },
      'the bartender, offered in a conversation': { first: ['sheryl', 'edgar'], last: [activate('bartender'), offer('bartender', 'guitar')] },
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
        // The agreement is said before the cat leaves the pub.
        const agreed = events.findIndex((e) => e.type === 'said' && e.line === AGREE);
        expect(agreed).toBeLessThan(events.findIndex((e) => e.type === 'roomChanged'));
        // A conversation it came in ends as the cat leaves.
        expect(state.talking).toBeUndefined();
        // The bartender's yes is hers: a job in her kitchen, and 60 followers (the ones that take
        // Act 3 past 1000, to "The Star"). Nobody else's adds any.
        const byBartender = how.startsWith('the bartender');
        expect(state.flags['kitchen-job'] ?? false).toBe(byBartender);
        expect(state.stats['followers'] ?? 0).toBe(byBartender ? 60 : 0);
      });
    }
  });

  it("won't go down the steps to the Holding Pen before all three crows agree", () => {
    const outside = { ...start, room: 'opening', at: { ...content.rooms.opening!.start } };
    const refused = play(outside, [activate('stairs')]);
    expect(refused.state.room).toBe('opening');
    expect(refused.events.some((e) => e.type === 'said' && /Not yet/.test(e.line))).toBe(true);
  });

  it('can always open the map in the street once the pub is marked on it, outside the pub and Holding Pen gates', () => {
    for (const room of ['coach-station', 'opening', 'high-street', 'music-shop', 'mayors-office', 'pub']) {
      const there = { ...start, room, at: { ...content.rooms[room]!.start } };
      expect(play(there, [useMap]).state.room, room).toBe('map');
    }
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

  it('is about the cat while his guitar is broken', () => {
    expect(lesson('broken-guitar')).toContain("That's... about me!");
  });

  it('was about the cat once the shop has mended his guitar (the guitar first, then the lesson)', () => {
    const lines = lesson('guitar');
    expect(lines).not.toContain("That's... about me!");
    expect(lines.join(' ')).toMatch(/mended my guitar/);
  });
});
