// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { startState } from '../../src/app/draft';
import { loadContent, readContent, SUPPORTED_SCHEMA } from '../../src/content';
import {
  type CharacterId,
  type Condition,
  type GameState,
  gameFacts,
  type ItemId,
  newGame,
} from '../../src/domain';
import { allHold, apply, type Command, type GameEvent, holds, isPresent, meeting } from '../../src/rules';
import { content, edited, files } from './fixtures/content';

// Progress spec, "Conditions" (#529, schema 1.43): `talked` holds once the player has talked with
// the character (a conversation, a cutscene's chat, a trigger fired by them), and `any` holds when
// at least one of its conditions holds; an empty `any` is refused.

const char = (id: string) => id as CharacterId;
const item = (id: string) => id as ItemId;

const tick = (dtMs = 100): Command => ({ type: 'tick', dtMs });
type Step = { state: GameState; events: GameEvent[] };

function run(given: typeof content, state: GameState, command: Command): Step {
  let step = apply(given, state, command);
  let events = step.events;
  for (let i = 0; i < 2000 && (step.state.walk || step.state.cue); i++) {
    step = apply(given, step.state, tick());
    events = [...events, ...step.events];
  }
  return { state: step.state, events };
}

describe('schema 1.43', () => {
  it('supports schema 1.43 or newer', () => {
    expect(SUPPORTED_SCHEMA.major).toBe(1);
    expect(SUPPORTED_SCHEMA.minor).toBeGreaterThanOrEqual(43);
  });
});

describe('talked and any condition table', () => {
  const base = newGame(content);
  const stateWith = (patch: Partial<GameState>): GameState => ({ ...base, ...patch });

  const table: [string, Partial<GameState>, Condition, boolean][] = [
    ['talked: false when never met', { met: {} }, { talked: char('busker') }, false],
    ['talked: false when only seen', { met: { busker: { how: 'seen', room: 'pub' } } }, { talked: char('busker') }, false],
    ['talked: true once talked', { met: { busker: { how: 'talked', room: 'pub' } } }, { talked: char('busker') }, true],
    [
      'talked: false for another character',
      { met: { bartender: { how: 'talked', room: 'pub' } } },
      { talked: char('busker') },
      false,
    ],
    ['not talked: true before talking', { met: {} }, { not: { talked: char('busker') } }, true],
    [
      'not talked: false after talking',
      { met: { busker: { how: 'talked', room: 'pub' } } },
      { not: { talked: char('busker') } },
      false,
    ],
    [
      'any: true when first holds',
      { inventory: { carried: ['guitar'], pickedUp: ['guitar'] } },
      { any: [{ has: item('guitar') }, { has: item('flyer') }] },
      true,
    ],
    [
      'any: true when second holds',
      { inventory: { carried: ['flyer'], pickedUp: ['flyer'] } },
      { any: [{ has: item('guitar') }, { has: item('flyer') }] },
      true,
    ],
    [
      'any: true when both hold',
      { inventory: { carried: ['guitar', 'flyer'], pickedUp: ['guitar', 'flyer'] } },
      { any: [{ has: item('guitar') }, { has: item('flyer') }] },
      true,
    ],
    [
      'any: false when none holds',
      { inventory: { carried: [], pickedUp: [] } },
      { any: [{ has: item('guitar') }, { has: item('flyer') }] },
      false,
    ],
    [
      'not any: true when none holds',
      { inventory: { carried: [], pickedUp: [] } },
      { not: { any: [{ has: item('guitar') }, { has: item('flyer') }] } },
      true,
    ],
    [
      'not any: false when one holds',
      { inventory: { carried: ['flyer'], pickedUp: ['flyer'] } },
      { not: { any: [{ has: item('guitar') }, { has: item('flyer') }] } },
      false,
    ],
    [
      'nested any with talked',
      { met: { busker: { how: 'talked', room: 'pub' } }, flags: {} },
      { any: [{ flag: 'skip' }, { any: [{ talked: char('bartender') }, { talked: char('busker') }] }] },
      true,
    ],
    [
      'any containing not',
      { flags: {} },
      { any: [{ has: item('flyer') }, { not: { flag: 'locked' } }] },
      true,
    ],
  ];

  it.each(table)('%s -> %s', (_label, patch, condition, expected) => {
    expect(holds(content, stateWith(patch), condition)).toBe(expected);
  });

  it('sends talked characters in gameFacts from state.met', () => {
    const state = stateWith({
      met: {
        guitar: { how: 'held', room: 'street' },
        bartender: { how: 'seen', room: 'pub' },
        busker: { how: 'talked', room: 'pub' },
      },
    });
    expect(gameFacts(content, state).talked).toEqual(['busker']);
  });
});

describe('hotspot gated on talked', () => {
  // Acceptance: A hotspot gated on `talked: third-crow` opens only after the player talks to him.
  const given = edited({
    characters: (file) => {
      file.characters.push({
        id: 'third-crow',
        name: 'Russell Caw',
        model: 'character/bartender',
        triggers: [
          {
            id: 'vouch',
            condition: 'the cat asks for a vouch',
            onFire: [{ effects: [{ set: 'vouched', to: true }] }],
          },
        ],
      });
    },
    'rooms/pub': (room) => {
      room.hotspots.push(
        {
          id: 'third-crow',
          name: 'Russell Caw',
          verb: 'Talk to',
          target: { entity: 'third-crow', at: { x: 520, y: 540 } },
          walkTo: { x: 520, y: 560 },
          interactions: [{ verb: 'talk', effects: [{ talk: 'third-crow' }] }],
        },
        {
          id: 'back-room',
          name: 'Back room',
          verb: 'Enter',
          target: { node: 'door' },
          walkTo: { x: 700, y: 560 },
          presentWhen: [{ talked: 'third-crow' }],
          interactions: [{ verb: 'go', effects: [{ say: 'Open!' }] }],
        },
      );
    },
  });

  const backRoom = () => given.rooms.pub!.hotspots.find((h) => h.id === 'back-room')!;

  it('stays closed while only seen and opens when a conversation starts', () => {
    // Entering the pub lets the player see Russell Caw, which must not satisfy `talked`.
    const entered = run(given, newGame(given), { type: 'activate', hotspot: 'door' });
    expect(entered.state.room).toBe('pub');
    expect(entered.state.met['third-crow']).toEqual({ how: 'seen', room: 'pub' });
    expect(isPresent(given, entered.state, backRoom())).toBe(false);

    // Talking to Russell Caw satisfies `talked` and emits `hotspotShown` for the gated hotspot.
    const talked = run(given, entered.state, { type: 'activate', hotspot: 'third-crow' });
    expect(talked.state.met['third-crow']).toEqual({ how: 'talked', room: 'pub' });
    expect(isPresent(given, talked.state, backRoom())).toBe(true);
    expect(talked.events).toContainEqual({ type: 'hotspotShown', hotspot: 'back-room' });
  });

  it('opens on a cutscene chat with the character', () => {
    const withChat = edited({
      characters: (file) => {
        file.characters.push({ id: 'third-crow', name: 'Russell Caw', model: 'character/bartender' });
      },
      'rooms/pub': (room) => {
        room.hotspots.push({
          id: 'back-room',
          name: 'Back room',
          verb: 'Enter',
          target: { node: 'door' },
          walkTo: { x: 700, y: 560 },
          presentWhen: [{ talked: 'third-crow' }],
          interactions: [{ verb: 'go', effects: [{ say: 'Open!' }] }],
        });
        room.hotspots
          .find((h: { id: string }) => h.id === 'bar')
          .interactions.unshift({ verb: 'look', effects: [{ chat: 'third-crow' }, { say: 'Hello?' }] });
      },
    });
    const hotspot = withChat.rooms.pub!.hotspots.find((h) => h.id === 'back-room')!;
    const start: GameState = { ...newGame(withChat), room: 'pub', at: { x: 800, y: 550 } };
    expect(isPresent(withChat, start, hotspot)).toBe(false);
    const after = run(withChat, start, { type: 'activate', hotspot: 'bar' });
    // The chat alone is a talk: the crow says nothing.
    expect(after.events.some((e) => e.type === 'said' && e.by === 'third-crow')).toBe(false);
    expect(after.state.stamps?.talked?.['third-crow']).toBeDefined();
    expect(isPresent(withChat, after.state, hotspot)).toBe(true);
    expect(after.events).toContainEqual({ type: 'hotspotShown', hotspot: 'back-room' });
  });

  it('opens when a trigger fires for the character', () => {
    const start: GameState = { ...newGame(given), room: 'pub', at: { x: 520, y: 560 }, talking: 'third-crow' };
    expect(isPresent(given, start, backRoom())).toBe(false);
    const after = apply(given, start, { type: 'trigger', character: 'third-crow', trigger: 'vouch' });
    expect(after.state.met['third-crow']).toEqual({ how: 'talked', room: 'pub' });
    expect(isPresent(given, after.state, backRoom())).toBe(true);
    expect(after.events).toContainEqual({ type: 'hotspotShown', hotspot: 'back-room' });
  });
});

describe('watch on talked', () => {
  it('comes due as a voice calls from a part of the room', () => {
    const raw = structuredClone(files) as Record<string, any>;
    raw['content/rooms/pub.json'].calls = [{ by: 'busker', from: 'bar', say: ['Psst.'], every: 6 }];
    raw['content/watches.json'] = {
      watches: [{ id: 'heard', when: [{ talked: 'busker' }], effects: [{ set: 'heard-busker', to: true }] }],
    };
    const calling = loadContent(raw);
    const start: GameState = { ...newGame(calling), room: 'pub', at: { x: 800, y: 550 } };
    const { state } = run(calling, start, { type: 'call', call: 0, n: 0 });
    expect(state.met.busker?.how).toBe('talked');
    expect(state.flags['heard-busker']).toBe(true);
  });
});

describe('trigger gated on any', () => {
  // Acceptance: A trigger with `when: [{ any: [{has: mayors-approval}, {has: mayors-rosette}] }]`
  // fires with either item.
  const given = edited({
    items: (file) => {
      file.items['mayors-approval'] = { name: "Mayor's approval", noUse: 'No.' };
      file.items['mayors-rosette'] = { name: "Mayor's rosette", noUse: 'No.' };
    },
    characters: (file) => {
      file.characters.find((c: { id: string }) => c.id === 'bartender').triggers = [
        {
          id: 'saw-mayor-proof',
          condition: 'the cat shows proof from the Mayor',
          when: [{ any: [{ has: 'mayors-approval' }, { has: 'mayors-rosette' }] }],
          onFire: [{ effects: [{ set: 'impressed', to: true }] }],
        },
      ];
    },
  });

  const talkingWith = (carried: string[]): GameState => ({
    ...newGame(given),
    room: 'pub',
    at: { x: 800, y: 550 },
    talking: 'bartender',
    inventory: { carried, pickedUp: carried },
  });

  it('does not fire with neither item, and fires with either', () => {
    const cmd: Command = { type: 'trigger', character: 'bartender', trigger: 'saw-mayor-proof' };

    const neither = apply(given, talkingWith(['guitar']), cmd);
    expect(neither.events).toEqual([]);
    expect(neither.state.flags.impressed).toBeUndefined();

    const approval = apply(given, talkingWith(['mayors-approval']), cmd);
    expect(approval.events).toContainEqual({ type: 'triggerFired', character: 'bartender', trigger: 'saw-mayor-proof' });
    expect(approval.state.flags.impressed).toBe(true);

    const rosette = apply(given, talkingWith(['mayors-rosette']), cmd);
    expect(rosette.events).toContainEqual({ type: 'triggerFired', character: 'bartender', trigger: 'saw-mayor-proof' });
    expect(rosette.state.flags.impressed).toBe(true);
  });
});

describe('startWith and meeting with talked and any', () => {
  // Acceptance: `startWith` with `talked` seeds the meeting.
  it('seeds met when an act starts with talked', () => {
    const given = edited({
      acts: (file) => {
        file.acts[1].startWith = [{ talked: 'busker' }, { any: [{ has: 'flyer' }, { has: 'guitar' }] }];
      },
    });
    const started = startState(given, { act: 'two', room: 'pub' });
    if (!('state' in started)) throw new Error(started.problem);
    expect(started.state.met.busker).toEqual({ how: 'talked', room: 'pub', parted: true });
    expect(allHold(given, started.state, given.acts[1]!.startWith)).toBe(true);
    expect(gameFacts(given, started.state).talked).toContain('busker');
    expect(gameFacts(given, started.state).met).toContain('busker');
  });

  it('handles negated talked and negated any in meeting', () => {
    const base: GameState = {
      ...newGame(content),
      inventory: { carried: ['guitar', 'flyer'], pickedUp: ['guitar', 'flyer'] },
      met: { busker: { how: 'talked', room: 'pub' } },
    };
    const unmet = meeting(content, base, [
      { not: { talked: char('busker') } },
      { not: { any: [{ has: item('guitar') }, { has: item('flyer') }] } },
    ]);
    expect(holds(content, unmet, { talked: char('busker') })).toBe(false);
    expect(holds(content, unmet, { any: [{ has: item('guitar') }, { has: item('flyer') }] })).toBe(false);
  });

  it('refuses contradictory talked in startWith', () => {
    const given = edited({
      acts: (file) => {
        file.acts[1].startWith = [{ talked: 'busker' }, { not: { talked: 'busker' } }];
      },
    });
    expect(startState(given, { act: 'two' })).toEqual({
      problem: 'act: the startWith of "two" can\'t all hold at once',
    });
  });
});

describe('validator checks for talked and any', () => {
  const copy = () => structuredClone(files) as Record<string, any>;

  it('refuses an empty any list', () => {
    const raw = copy();
    raw['content/rooms/pub.json'].hotspots[0].presentWhen = [{ any: [] }];
    const { issues } = readContent(raw);
    expect(issues).toContainEqual({
      file: 'content/rooms/pub.json',
      field: 'hotspots[0].presentWhen[0].any',
      message: expect.stringMatching(/at least one condition/),
    });
  });

  it('refuses an unknown character in talked', () => {
    const raw = copy();
    raw['content/rooms/pub.json'].hotspots[0].presentWhen = [{ talked: 'nobody' }];
    const { issues } = readContent(raw);
    expect(issues).toContainEqual({
      file: 'content/rooms/pub.json',
      field: 'hotspots[0].presentWhen[0].talked',
      message: expect.stringMatching(/"nobody" is not a known character/),
    });
  });

  it('refuses world inside any outside an item onUse, and allows it inside onUse', () => {
    const bad = copy();
    bad['content/rooms/pub.json'].hotspots[0].presentWhen = [{ any: [{ world: 'street' }] }];
    expect(readContent(bad).issues).toContainEqual({
      file: 'content/rooms/pub.json',
      field: 'hotspots[0].presentWhen[0].any[0].world',
      message: expect.stringMatching(/goes only in an item's onUse/),
    });

    const ok = copy();
    ok['content/items.json'].items.guitar.onUse = [
      { when: [{ any: [{ world: 'street' }, { flag: 'ok' }] }], effects: [{ say: 'Strum.' }] },
    ];
    expect(readContent(ok).issues).toEqual([]);
  });

  it('refuses rank inside any in a ranking score row', () => {
    const raw = copy();
    raw['content/rankings.json'] = {
      rankings: [
        {
          id: 'charts',
          name: 'Charts',
          entries: [
            {
              id: 'paws',
              name: 'Paws',
              player: true,
              score: [{ when: [{ any: [{ rank: 'charts', entry: 'paws', atMost: 1 }] }], value: 1 }],
            },
          ],
        },
      ],
    };
    expect(readContent(raw).issues).toContainEqual({
      file: 'content/rankings.json',
      field: 'rankings[0].entries[0].score[0].when',
      message: expect.stringMatching(/rank condition/),
    });
  });

  it('refuses goal inside any in an act startWith, and allows talked', () => {
    const raw = copy();
    raw['content/acts.json'].acts[1].startWith = [{ talked: 'busker' }, { any: [{ flag: 'ok' }, { goal: 'guitar' }] }];
    expect(readContent(raw).issues).toContainEqual({
      file: 'content/acts.json',
      field: 'acts[1].startWith[1].any[1].goal',
      message: expect.stringMatching(/can't be in an act's startWith/),
    });
  });

  it('validates talked and any in character sheets and refuses empty any', () => {
    const ok = copy();
    ok['characters/bartender.json'] = {
      name: 'Bartender',
      sheet: 'You pour drinks.',
      canned: 'Busy.',
      brief: [
        { line: 'Talked to busker.', when: [{ talked: 'busker' }] },
        { line: 'Has something.', when: [{ any: [{ has: 'guitar' }, { has: 'flyer' }] }] },
      ],
    };
    expect(readContent(ok).issues).toEqual([]);

    const bad = copy();
    bad['characters/bartender.json'] = {
      name: 'Bartender',
      sheet: 'You pour drinks.',
      canned: 'Busy.',
      brief: [{ line: 'Broken.', when: [{ any: [] }] }],
    };
    expect(readContent(bad).issues).toContainEqual({
      file: 'characters/bartender.json',
      field: 'brief[0].when[0].any',
      message: expect.stringMatching(/at least one condition/),
    });
  });
});

// Progress spec, "A name is a fact" (schema 1.70): `named` holds once the player knows the
// character's name: it has no `stranger` description, or a line he heard said it.
describe('named condition', () => {
  const strange = edited({
    characters: (file) => {
      file.characters[0].stranger = 'Woman behind the bar';
    },
  });
  const id = strange.characters[Object.keys(strange.characters)[0] as CharacterId]!.id;
  const other = Object.keys(strange.characters).find((k) => k !== id) as CharacterId;

  it('holds for a character with no stranger description', () => {
    expect(holds(strange, newGame(strange), { named: other })).toBe(true);
  });

  it('holds for a stranger only once the name was heard', () => {
    expect(holds(strange, newGame(strange), { named: id })).toBe(false);
    expect(holds(strange, { ...newGame(strange), named: [id] }, { named: id })).toBe(true);
  });

  it('is read from content and made to hold by meeting', () => {
    expect(meeting(strange, newGame(strange), [{ named: id }]).named).toContain(id);
  });
});
