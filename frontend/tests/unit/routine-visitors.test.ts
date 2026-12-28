import { describe, expect, it } from 'vitest';
import { playGame } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { readContent } from '../../src/content';
import {
  type Content,
  type GameEvent,
  gameFacts,
  type GameState,
  newGame,
  pathFrom,
  routineHotspot,
  TOWN_MS_PER_MINUTE,
} from '../../src/domain';
import { apply, isPresent, whereIs } from '../../src/rules';
import { FakeRenderer } from './fakes/renderer';

// Fixture rooms (street with a Co-op door and Tina placed, a Co-op, a pub), as in town-clock.test.ts.
function baseFiles(extra: Record<string, unknown> = {}): Record<string, unknown> {
  return {
    'content/worlds.json': {
      worlds: [{ id: 'punland', name: 'Punland', start: 'street' }],
    },
    'content/items.json': {
      items: {},
      start: [],
    },
    'content/characters.json': {
      protagonist: { model: 'character/protagonist' },
      characters: [
        { id: 'tina', name: 'Tina Turnip', model: 'character/tina' },
        { id: 'gordon', name: 'Gordon', model: 'character/gordon' },
      ],
    },
    'content/objects.json': { objects: [] },
    'content/stats.json': { stats: [{ id: 'fame', name: 'Fame', start: 0 }] },
    'content/acts.json': {
      acts: [{ id: '1', name: 'Act 1', goals: [{ id: 'goal-1', name: 'Goal 1' }] }],
    },
    'content/rooms/street.json': {
      world: 'punland',
      model: 'scene/street',
      label: 'HIGH STREET',
      place: { verb: 'Look at', name: 'street' },
      hint: 'Walk around.',
      start: { x: 0, z: 0 },
      walkable: [
        { x: -4, z: -2 },
        { x: 4, z: -2 },
        { x: 4, z: 2 },
        { x: -4, z: 2 },
      ],
      hotspots: [
        {
          id: 'coop-door',
          name: 'Co-op door',
          verb: 'Enter',
          door: true,
          target: { node: 'coop-door' },
          walkTo: { x: 1, z: 0 },
          interactions: [{ verb: 'go', effects: [{ goTo: 'co-op' }] }],
        },
        {
          id: 'pub-door',
          name: 'Pub door',
          verb: 'Enter',
          door: true,
          target: { node: 'pub-door' },
          walkTo: { x: 2, z: 0 },
          interactions: [{ verb: 'go', effects: [{ goTo: 'pub' }] }],
        },
        {
          id: 'sign',
          name: 'Sign',
          verb: 'Look at',
          target: { node: 'sign' },
          walkTo: { x: 0, z: 0 },
          interactions: [{ verb: 'look', effects: [{ say: 'Line one.' }, { say: 'Line two.' }] }],
        },
        {
          id: 'tina-spot',
          name: 'Tina',
          verb: 'Talk to',
          target: { entity: 'tina', at: { x: -1, z: 0 } },
          walkTo: { x: 0, z: 0 },
          interactions: [{ verb: 'talk', effects: [{ talk: 'tina' }] }],
        },
        {
          id: 'same-room',
          name: 'Reset spot',
          verb: 'Go to',
          target: { node: 'same-room' },
          walkTo: { x: 0, z: 0 },
          interactions: [{ verb: 'go', effects: [{ goTo: 'street', at: { x: 0, z: 0 } }] }],
        },
        {
          id: 'sleep-bench',
          name: 'End day bench',
          verb: 'Look at',
          target: { node: 'sleep-bench' },
          walkTo: { x: 0, z: 0 },
          interactions: [{ verb: 'look', effects: [{ endDay: true }] }],
        },
        {
          id: 'start-day-spot',
          name: 'Start day spot',
          verb: 'Look at',
          target: { node: 'start-day-spot' },
          walkTo: { x: 0, z: 0 },
          interactions: [{ verb: 'look', effects: [{ startDay: true }] }],
        },
      ],
    },
    'content/rooms/co-op.json': {
      world: 'punland',
      model: 'scene/co-op',
      label: 'CO-OP',
      place: { verb: 'Look at', name: 'Co-op' },
      hint: 'Shop.',
      start: { x: 0, z: 0 },
      walkable: [
        { x: -4, z: -2 },
        { x: 4, z: -2 },
        { x: 4, z: 2 },
        { x: -4, z: 2 },
      ],
      hotspots: [
        {
          id: 'door',
          name: 'Exit',
          verb: 'Leave',
          door: true,
          target: { node: 'door' },
          walkTo: { x: 0, z: 0 },
          interactions: [{ verb: 'go', effects: [{ goBack: true }] }],
        },
      ],
    },
    'content/rooms/pub.json': {
      world: 'punland',
      model: 'scene/pub',
      label: 'PUB',
      place: { verb: 'Look at', name: 'pub' },
      hint: 'Drink.',
      start: { x: 0, z: 0 },
      walkable: [
        { x: -4, z: -2 },
        { x: 4, z: -2 },
        { x: 4, z: 2 },
        { x: -4, z: 2 },
      ],
      hotspots: [
        {
          id: 'door',
          name: 'Exit',
          verb: 'Leave',
          door: true,
          target: { node: 'door' },
          walkTo: { x: 0, z: 0 },
          interactions: [{ verb: 'go', effects: [{ goTo: 'street' }] }],
        },
        {
          id: 'show-stage',
          name: 'Stage',
          verb: 'Look at',
          target: { node: 'show-stage' },
          walkTo: { x: 0, z: 0 },
          interactions: [{ verb: 'look', effects: [{ closeWeek: true }] }],
        },
      ],
    },
    ...extra,
  };
}



/** Tina on the High Street 09:00-10:00, then in the Co-op 10:00-12:00 on Gordon's shopping errand. */
const ROUTINE = {
  'content/routines.json': {
    routines: [
      {
        character: 'tina',
        slots: [
          { from: '09:00', to: '10:00', room: 'street', door: 'coop-door' },
          { from: '10:00', to: '12:00', room: 'co-op', via: 'door', errand: 'gordon-shop' },
        ],
      },
    ],
  },
};

/** The fixture's Co-op with Gordon on a four-stop shopping round (the errand Tina borrows). */
function withErrand(files: Record<string, unknown>): Record<string, unknown> {
  const coop = files['content/rooms/co-op.json'] as { hotspots: unknown[] };
  return {
    ...files,
    'content/rooms/co-op.json': {
      ...coop,
      hotspots: [
        ...coop.hotspots,
        {
          id: 'gordon-shop',
          name: 'Gordon',
          verb: 'Talk to',
          target: {
            entity: 'gordon',
            at: { x: -3, z: 0 },
            patrol: {
              path: [
                { x: -3, z: 0 },
                { x: -1, z: 0 },
                { x: 1, z: 0 },
                { x: 3, z: 0 },
              ],
              once: true,
            },
          },
          walkTo: { x: -3, z: 1 },
          interactions: [{ verb: 'talk', effects: [{ talk: 'gordon' }] }],
        },
      ],
    },
  };
}

function load(): Content {
  const result = readContent(withErrand(baseFiles(ROUTINE)));
  if (!result.content) throw new Error(result.issues.map((i) => `${i.file} ${i.field}: ${i.message}`).join('\n'));
  return result.content;
}

const hotspot = (content: Content, room: string, id: string) => {
  const h = content.rooms[room]!.hotspots.find((s) => s.id === id);
  if (!h) throw new Error(`no ${id} in ${room}`);
  return h;
};

const at = (content: Content, minute: number, room = 'street'): GameState => ({ ...newGame(content, 7), room, townMinute: minute });

describe('Characters move between rooms on their routines (#685)', () => {
  // Requirement: Characters move between rooms on their routines — Scenario: one character, made from its defaults
  it('gives a routine room without a hotspot for the character one made from its defaults, and tags its own', () => {
    const content = load();
    const made = hotspot(content, 'co-op', routineHotspot('tina'));
    expect(made).toMatchObject({ name: 'Tina Turnip', verb: 'Talk to', routine: 'co-op' });
    expect(made.interactions).toEqual([{ verb: 'talk', effects: [{ talk: 'tina' }] }]);
    // It comes and goes by the slot's door and walks the errand it names, round and round.
    expect(made.target).toMatchObject({ entity: 'tina', via: 'door' });
    expect('entity' in made.target && made.target.patrol?.path).toHaveLength(4);
    expect('entity' in made.target && made.target.patrol?.once).toBeUndefined();
    // The pub, outside her routine, gets no Tina; her own street hotspot follows the routine.
    expect(content.rooms.pub!.hotspots.some((h) => 'entity' in h.target && h.target.entity === 'tina')).toBe(false);
    expect(hotspot(content, 'street', 'tina-spot')).toMatchObject({ routine: 'street', target: { via: 'coop-door' } });
  });

  // Requirement: Characters move between rooms on their routines — Scenario: one place at a time
  it('puts the character only in the room its routine names right now, and nowhere between slots', () => {
    const content = load();
    const street = hotspot(content, 'street', 'tina-spot');
    const coop = hotspot(content, 'co-op', routineHotspot('tina'));
    expect(isPresent(content, at(content, 570), street)).toBe(true);
    expect(isPresent(content, at(content, 570), coop)).toBe(false);
    expect(isPresent(content, at(content, 630), street)).toBe(false);
    expect(isPresent(content, at(content, 630), coop)).toBe(true);
    expect(isPresent(content, at(content, 800), street)).toBe(false);
    expect(isPresent(content, at(content, 800), coop)).toBe(false);
  });

  // Requirement: Characters move between rooms on their routines — Scenario: walking out at the end of a slot
  it('hides the character from the room it leaves as the clock passes the end of its slot', () => {
    const content = load();
    const events: GameEvent[] = [];
    let state = at(content, 599);
    for (let i = 0; i < 3; i++) {
      const result = apply(content, state, { type: 'tick', dtMs: TOWN_MS_PER_MINUTE / 2 });
      state = result.state;
      events.push(...result.events);
    }
    expect(state.townMinute).toBe(600);
    expect(events).toContainEqual({ type: 'hotspotHidden', hotspot: 'tina-spot' });
  });

  // Requirement: Characters move between rooms on their routines — Scenario: pointers name the live room
  it('names the room the routine puts the character in right now in pointer lines', () => {
    const content = load();
    expect(whereIs(content, at(content, 570), 'tina')).toBe('street');
    expect(whereIs(content, at(content, 630), 'tina')).toBe('Co-op');
  });

  it('says "around town" while the room keeps the character out by its own conditions', () => {
    // Blind run (2026-12-28): folk at the coach station said the corn cob was there, all of Act 1.
    const base = load();
    const street = base.rooms['street' as never] as Content['rooms'][keyof Content['rooms']];
    const hotspots = street.hotspots.map((h) => (h.id === 'tina-spot' ? { ...h, presentWhen: [{ flag: 'tina-out' }] } : h));
    const content = { ...base, rooms: { ...base.rooms, street: { ...street, hotspots } } } as Content;
    const state = at(content, 570);
    expect(whereIs(content, state, 'tina')).toBe('around town');
    expect(whereIs(content, { ...state, flags: { ...state.flags, 'tina-out': true } }, 'tina')).toBe('street');
  });

  it('starts an errand part way round for a visitor found mid-errand', () => {
    const path = [{ x: 0, y: 0 }, { x: 1, y: 0 }, { x: 2, y: 0 }, { x: 3, y: 0 }];
    expect(pathFrom(path, 0)).toEqual(path);
    expect(pathFrom(path, 0.5)).toEqual([path[2], path[3], path[0], path[1]]);
    expect(pathFrom(path, 0.99)[0]).toEqual(path[3]);
  });

  // Requirement: Characters move between rooms on their routines — Scenario: found mid-errand
  it('walks out by the door in the game and is found mid-errand in the Co-op', async () => {
    const content = load();
    const session = new GameSession(content, { ...newGame(content, 7), townMinute: 599 }, { save: async () => {} });
    const renderer = new FakeRenderer();
    const container = document.createElement('div');
    document.body.appendChild(container);
    await playGame(container, session, renderer, { turn: async () => ({ line: 'Hi!', options: [], ended: false }) });

    renderer.calls.length = 0;
    renderer.step(TOWN_MS_PER_MINUTE);
    expect(session.state.townMinute).toBe(600);
    expect(renderer.calls).toContainEqual(expect.objectContaining({ method: 'through', who: 'tina-spot', door: 'coop-door', way: 'out' }));

    container.remove();

    // Coming into the Co-op half way through her slot there, she is at the third of the errand's four stops.
    const coop = new GameSession(content, { ...newGame(content, 7), room: 'co-op', townMinute: 660 }, { save: async () => {} });
    const coopRenderer = new FakeRenderer();
    const coopContainer = document.createElement('div');
    document.body.appendChild(coopContainer);
    await playGame(coopContainer, coop, coopRenderer, { turn: async () => ({ line: 'Hi!', options: [], ended: false }) });
    const tina = routineHotspot('tina');
    expect(coopRenderer.calls).toContainEqual(expect.objectContaining({ method: 'moveEntity', hotspot: tina, to: { x: 1, y: 0 }, ms: 0 }));
    const shown = coopRenderer.calls.find((c) => c.method === 'show') as { view: { entities: { hotspot: string; visible: boolean }[] } };
    expect(shown.view.entities).toContainEqual(expect.objectContaining({ hotspot: tina, visible: true }));
    coopContainer.remove();
  });
});

/** The fixture with Tina also on the pub's online-style poster (a room her routine never names) and a sign that says where she is. */
function storyFiles(text = 'Tina? Try {where:tina}.'): Record<string, unknown> {
  const files = withErrand(baseFiles(ROUTINE));
  const pub = files['content/rooms/pub.json'] as { hotspots: unknown[] };
  const street = files['content/rooms/street.json'] as { hotspots: { id: string }[] };
  return {
    ...files,
    'content/rooms/pub.json': {
      ...pub,
      hotspots: [
        ...pub.hotspots,
        {
          id: 'tina-poster',
          name: 'Tina',
          verb: 'Talk to',
          target: { entity: 'tina', at: { x: 2, z: 0 } },
          walkTo: { x: 2, z: 1 },
          interactions: [{ verb: 'talk', effects: [{ talk: 'tina' }] }],
          presentWhen: [{ stat: 'fame', atLeast: 1 }],
        },
      ],
    },
    'content/rooms/street.json': {
      ...street,
      hotspots: street.hotspots.map((h) =>
        h.id === 'sign' ? { ...h, interactions: [{ verb: 'look', effects: [{ say: text }] }] } : h,
      ),
    },
  };
}

function loadStory(text?: string): Content {
  const result = readContent(storyFiles(text));
  if (!result.content) throw new Error(result.issues.map((i) => `${i.file} ${i.field}: ${i.message}`).join('\n'));
  return result.content;
}

function lookAtSign(content: Content, state: GameState): string[] {
  let step = apply(content, state, { type: 'activate', hotspot: 'sign' });
  const events: GameEvent[] = [...step.events];
  while (step.state.walk || step.state.cue) {
    step = apply(content, step.state, { type: 'tick', dtMs: 50 });
    events.push(...step.events);
  }
  return events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
}

describe('Story characters on routines (#733)', () => {
  // Requirement: Characters move between rooms on their routines — Scenario: rooms a routine doesn't name
  it('leaves the hotspots in rooms the routine never names to their own presentWhen', () => {
    const content = loadStory();
    const poster = hotspot(content, 'pub', 'tina-poster');
    expect(poster.routine).toBeUndefined();
    const famous = (minute: number) => ({ ...at(content, minute, 'pub'), stats: { fame: 1 } });
    // Present by its own condition whatever the clock says, also while her routine has her elsewhere.
    expect(isPresent(content, famous(570), poster)).toBe(true);
    expect(isPresent(content, famous(800), poster)).toBe(true);
    expect(isPresent(content, at(content, 570, 'pub'), poster)).toBe(false);
  });

  // Requirement: Characters move between rooms on their routines — Scenario: lines say where someone is
  it('reads {where:<character>} in a line as where the routine has them right now', () => {
    const content = loadStory();
    expect(lookAtSign(content, at(content, 570))).toEqual(['Tina? Try street.']);
    expect(lookAtSign(content, at(content, 630))).toEqual(['Tina? Try Co-op.']);
    expect(lookAtSign(content, at(content, 800))).toEqual(['Tina? Try home.']);
  });

  it('refuses a {where:<id>} that names no character', () => {
    const result = readContent(storyFiles('Try {where:nobody}.'));
    expect(result.content).toBeNull();
    expect(result.issues).toContainEqual(
      expect.objectContaining({ file: 'content/rooms/street.json', message: '{where:nobody} names no character of the game' }),
    );
  });

  // Requirement: Characters move between rooms on their routines — Scenario: anyone can say where someone is
  it("tells the backend where routine characters are right now, but not the one talked to", () => {
    const content = loadStory();
    expect(gameFacts(content, at(content, 630)).whereabouts).toEqual([{ name: 'Tina Turnip', where: 'Co-op' }]);
    expect(gameFacts(content, at(content, 630), [], [], { character: 'tina' }).whereabouts).toBeUndefined();
  });
});

describe('Stat values in lines', () => {
  it('reads {stat:<id>} in a line as the stat\'s value now', () => {
    const content = loadStory('The dial says {stat:fame}.');
    expect(lookAtSign(content, { ...at(content, 570), stats: { fame: 14 } })).toEqual(['The dial says 14.']);
    expect(lookAtSign(content, at(content, 570))).toEqual(['The dial says 0.']);
  });

  it('refuses a {stat:<id>} that names no stat', () => {
    const result = readContent(storyFiles('Weighs {stat:nothing}.'));
    expect(result.content).toBeNull();
    expect(result.issues).toContainEqual(
      expect.objectContaining({ file: 'content/rooms/street.json', message: '{stat:nothing} names no stat of the game' }),
    );
  });
});
