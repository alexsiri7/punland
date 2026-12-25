import { afterEach, describe, expect, it } from 'vitest';
import { sceneView } from '../../src/app/game';
import { createMirror } from '../../src/app/mirror';
import { GameSession } from '../../src/app/session';
import { loadContent, SUPPORTED_SCHEMA, validateContent } from '../../src/content';
import {
  type CharacterId,
  type Content,
  dealState,
  fromSave,
  type GameState,
  gameFacts,
  isSaveGame,
  newGame,
  toSave,
  weekActionsLeft,
  weekDayInWeek,
} from '../../src/domain';
import { createProgress } from '../../src/presentation/ui/progress';
import { apply, type Command, type GameEvent, holds, isPresent, offers } from '../../src/rules';
import { triggerOf } from '../../src/rules/apply';
import { meeting } from '../../src/rules/meeting';
import { files } from './fixtures/content';

// Days in a week (progress spec, "Days in a week", "Day-end sequence and first sleep",
// "Day conditions and HUD", schema 1.51, #604).

type Json = Record<string, any>;

function dayFiles(edit?: (json: Json) => void): Json {
  const json: Json = structuredClone(files);
  json['content/instruments.json'] = {
    instruments: [{ id: 'bass', name: 'Bass' }],
  };
  json['content/stats.json'].stats.push({ id: 'music', name: 'Music', start: 50 });
  const existingBartender = json['content/characters.json'].characters.find((c: Json) => c.id === 'bartender');
  if (existingBartender) {
    existingBartender.triggers = [
      {
        id: 'opening-done',
        condition: 'the cat agrees to work',
        onFire: [{ effects: [{ set: 'got-bar-job', to: true }, { startDay: true }] }],
      },
    ];
  }
  json['content/characters.json'].characters.push(
    {
      id: 'kurt',
      name: 'Kurt',
      model: 'character/bartender',
      plays: [{ instrument: 'bass', skill: 4 }],
      deals: [
        {
          id: 'recruit-kurt',
          asks: 'join the band',
          judge: 'model',
          say: 'join us',
          gives: {
            line: 'Count me in!',
            effects: [{ join: 'kurt', as: 'bass' }, { endDay: true }],
          },
        },
        {
          id: 'jam-kurt',
          asks: 'jam together',
          judge: 'model',
          say: 'let us jam',
          gives: {
            line: 'Great jam!',
            effects: [{ changeStat: 'music', by: 2 }, { endDay: true }],
          },
        },
      ],
    },
  );
  // Add a second room ("bedroom") in the same world for sleep destination tests.
  json['content/rooms/bedroom.json'] = {
    world: json['content/worlds.json'].worlds[0].id,
    model: 'scene/street',
    label: 'PUB · BEDROOM',
    place: { verb: 'Look', name: 'bedroom' },
    hint: 'Time to sleep.',
    start: { x: 260, y: 520 },
    walkable: [
      { x: 100, y: 460 },
      { x: 900, y: 460 },
      { x: 900, y: 600 },
      { x: 100, y: 600 },
    ],
    hotspots: [
      {
        id: 'door',
        name: 'Out to street',
        verb: 'Go',
        target: { node: 'door' },
        walkTo: { x: 200, y: 520 },
        interactions: [{ verb: 'go', effects: [{ goTo: 'street', at: { x: 220, y: 520 } }] }],
      },
    ],
  };

  const sign = json['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'sign');
  sign.interactions = [{ verb: 'look', effects: [{ say: 'A weathered street sign.' }] }];

  json['content/rooms/street.json'].hotspots.push(
    {
      id: 'practice',
      name: 'Practice guitar',
      verb: 'Practice',
      target: { node: 'practice' },
      walkTo: { x: 300, y: 520 },
      interactions: [
        {
          verb: 'look',
          effects: [{ say: 'A solid practice session!' }, { changeStat: 'music', by: 2 }, { endDay: true }],
        },
      ],
    },
    {
      id: 'stage',
      name: 'Show Stage',
      verb: 'Play',
      target: { node: 'stage' },
      walkTo: { x: 500, y: 520 },
      interactions: [{ verb: 'look', effects: [{ say: 'Showtime!' }, { changeStat: 'fame', by: 5 }] }],
    },
    {
      id: 'bartender',
      name: 'Bartender',
      verb: 'Talk to',
      target: { entity: 'bartender', at: { x: 380, y: 520 } },
      walkTo: { x: 360, y: 520 },
      interactions: [{ verb: 'talk', effects: [{ talk: 'bartender' }] }],
    },
    {
      id: 'kurt',
      name: 'Kurt',
      verb: 'Talk to',
      target: { entity: 'kurt', at: { x: 440, y: 520 } },
      walkTo: { x: 420, y: 520 },
      interactions: [{ verb: 'talk', effects: [{ talk: 'kurt' }] }],
    },
    {
      id: 'chatter',
      name: 'Street chat',
      verb: 'Talk to',
      target: { node: 'chatter' },
      walkTo: { x: 340, y: 520 },
      interactions: [{ verb: 'talk', effects: [{ say: 'Nice weather today.', by: 'bartender' }] }],
    },
  );

  json['content/weeks.json'] = {
    actions: 6,
    unit: 'days',
    show: { room: 'street', hotspot: 'stage' },
    from: { act: json['content/acts.json'].acts[0].id },
    nudge: 'Time to play the show!',
    onClose: [{ effects: [{ changeStat: 'skill', by: 1 }] }],
    day: {
      endLine: "It's late, {protagonist} needs to go to work at the bar!",
      sleep: { room: 'bedroom', at: { x: 320, y: 520 } },
      morningLine: 'A brand new morning.',
      fadeMs: 100,
      startWith: [{ effects: [{ set: 'first-sleep-ran', to: true }] }],
      onEnd: [
        {
          when: [{ day: { atMost: 1 } }],
          effects: [{ set: 'ended-day-1', to: true }],
        },
        { effects: [{ set: 'worked-bar', to: true }] },
      ],
      onMorning: [
        {
          when: [{ day: { atLeast: 2 } }],
          effects: [{ set: 'woke-day-2-plus', to: true }],
        },
      ],
    },
    director: {
      scores: ['music'],
      maxSwing: 10,
      maxLeaves: 1,
      maxJoins: 1,
      maxMoves: 2,
      minBand: 0,
    },
  };

  edit?.(json);
  return json;
}

function play(content: Content, state: GameState, command: Command): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  let step = apply(content, state, command);
  events.push(...step.events);
  for (let i = 0; i < 4000 && (step.state.walk || step.state.cue); i++) {
    step = apply(content, step.state, { type: 'tick', dtMs: 50 });
    events.push(...step.events);
  }
  return { state: step.state, events };
}

describe('schema 1.51 and days validation (#604)', () => {
  it('supports schema 1.51 in SUPPORTED_SCHEMA', () => {
    expect(SUPPORTED_SCHEMA.major).toBe(1);
    expect(SUPPORTED_SCHEMA.minor).toBeGreaterThanOrEqual(51);
  });

  it('validates weeks.unit, weeks.day, day condition, ago of: day, startDay, and endDay', () => {
    const json = dayFiles((j) => {
      j['content/watches.json'] = {
        watches: [
          {
            id: 'day-watch',
            when: [
              { day: { atLeast: 2, atMost: 5 } },
              { ago: { flag: 'worked-bar' }, steps: 2, of: 'day' },
            ],
            effects: [{ set: 'watched-day', to: true }],
          },
        ],
      };
    });
    expect(validateContent(json)).toEqual([]);
    const content = loadContent(json);
    expect(content.weeks?.unit).toBe('days');
    expect(content.weeks?.day?.endLine).toContain(content.protagonist.name);
    expect(content.weeks?.day?.sleep).toEqual({ room: 'bedroom', at: { x: 320, y: 520 } });
    expect(content.weeks?.day?.morningLine).toBe('A brand new morning.');
    expect(content.weeks?.day?.fadeMs).toBe(100);
  });

  it('refuses invalid weeks.unit, bad sleep room/point/units, negative fadeMs, and disallowed day reaction effects', () => {
    const badUnit = dayFiles((j) => {
      j['content/weeks.json'].unit = 'hours';
    });
    expect(validateContent(badUnit).some((i) => i.file === 'content/weeks.json' && i.field === 'unit')).toBe(true);

    const badSleepRoom = dayFiles((j) => {
      j['content/weeks.json'].day.sleep = { room: 'nowhere' };
    });
    expect(validateContent(badSleepRoom).some((i) => i.file === 'content/weeks.json' && i.field === 'day.sleep.room')).toBe(
      true,
    );

    const offFloorSleep = dayFiles((j) => {
      j['content/weeks.json'].day.sleep = { room: 'bedroom', at: { x: 10, y: 10 } };
    });
    expect(validateContent(offFloorSleep).some((i) => i.file === 'content/weeks.json' && i.field === 'day.sleep.at')).toBe(
      true,
    );

    const wrongUnitsSleep = dayFiles((j) => {
      j['content/weeks.json'].day.sleep = { room: 'bedroom', at: { x: 0, z: 0 } };
    });
    expect(validateContent(wrongUnitsSleep).some((i) => i.file === 'content/weeks.json' && i.field === 'day.sleep.at')).toBe(
      true,
    );

    const badFadeMs = dayFiles((j) => {
      j['content/weeks.json'].day.fadeMs = -10;
    });
    expect(validateContent(badFadeMs).some((i) => i.file === 'content/weeks.json' && i.field === 'day.fadeMs')).toBe(true);

    const disallowedReaction = dayFiles((j) => {
      j['content/weeks.json'].day.onEnd = [{ effects: [{ talk: 'bartender' }] }];
    });
    expect(
      validateContent(disallowedReaction).some((i) => i.file === 'content/weeks.json' && i.field.startsWith('day.onEnd')),
    ).toBe(true);

    const nestedEndDay = dayFiles((j) => {
      j['content/weeks.json'].day.onMorning = [{ effects: [{ endDay: true }] }];
    });
    expect(
      validateContent(nestedEndDay).some((i) => i.file === 'content/weeks.json' && i.field.startsWith('day.onMorning')),
    ).toBe(true);

    const nestedStartDay = dayFiles((j) => {
      j['content/weeks.json'].day.startWith = [{ effects: [{ startDay: true }] }];
    });
    expect(
      validateContent(nestedStartDay).some((i) => i.file === 'content/weeks.json' && i.field.startsWith('day.startWith')),
    ).toBe(true);
  });

  it('allows onClose-compatible effects (goTo, goBack, converse) inside weeks.day reactions', () => {
    const json = dayFiles((j) => {
      j['content/conversations/morning-chat.json'] = {
        character: 'bartender',
        entry: 'n1',
        nodes: [{ id: 'n1', type: 'line', speaker: 'bartender', text: 'Morning!', next: null }],
      };
      j['content/weeks.json'].day.onEnd = [{ effects: [{ goTo: 'bedroom' }] }];
      j['content/weeks.json'].day.onMorning = [{ effects: [{ converse: 'morning-chat' }] }];
      j['content/weeks.json'].day.startWith = [{ effects: [{ goBack: true }] }];
    });
    expect(validateContent(json)).toEqual([]);
  });

  it('refuses invalid day, showNight, and dayOver conditions and non-true startDay/endDay effects', () => {
    const badDayCond = dayFiles((j) => {
      j['content/watches.json'] = {
        watches: [
          { id: 'w1', when: [{ day: {} }], effects: [{ set: 'a', to: true }] },
          { id: 'w2', when: [{ day: { atLeast: 5, atMost: 2 } }], effects: [{ set: 'b', to: true }] },
          { id: 'w3', when: [{ day: { atLeast: -1 } }], effects: [{ set: 'c', to: true }] },
          { id: 'w4', when: [{ showNight: false }], effects: [{ set: 'd', to: true }] },
          { id: 'w5', when: [{ dayOver: 1 }], effects: [{ set: 'e', to: true }] },
        ],
      };
    });
    const issues = validateContent(badDayCond);
    expect(issues.filter((i) => i.file === 'content/watches.json')).toHaveLength(5);

    const goodCond = dayFiles((j) => {
      j['content/watches.json'] = {
        watches: [
          { id: 'w-sn', when: [{ showNight: true }], effects: [{ set: 'a', to: true }] },
          { id: 'w-do', when: [{ dayOver: true }], effects: [{ set: 'b', to: true }] },
        ],
      };
    });
    expect(validateContent(goodCond)).toEqual([]);

    const badEffects = dayFiles((j) => {
      const spot = j['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'practice');
      spot.interactions[0].effects = [{ startDay: false }, { endDay: 1 }];
    });
    const effIssues = validateContent(badEffects);
    expect(effIssues.some((i) => i.field.includes('startDay'))).toBe(true);
    expect(effIssues.some((i) => i.field.includes('endDay'))).toBe(true);
  });
});

describe('startDay, endDay, day-end sequence, and unit: days (#604)', () => {
  it('startDay runs first sleep to begin day 1 without burning a day of the week, and is idempotent', () => {
    const content = loadContent(dayFiles());
    let state = newGame(content, 42);
    expect(state.week).toBe(1);
    expect(state.day ?? 0).toBe(0);
    expect(weekActionsLeft(content, state)).toBe(6);

    // Open chat with bartender, fire opening-done trigger (contains startDay).
    const opened = play(content, state, { type: 'activate', hotspot: 'bartender' });
    expect(opened.state.talking).toBe('bartender');
    const fired = apply(content, opened.state, { type: 'trigger', character: 'bartender', trigger: 'opening-done' });
    // While still talking, startDay waits in dayPending.
    expect(fired.state.flags['got-bar-job']).toBe(true);
    expect(fired.state.dayPending).toBe('start');
    expect(fired.state.day ?? 0).toBe(0);

    // Leaving the conversation runs the first-sleep sequence.
    const left = play(content, fired.state, { type: 'leave' });
    expect(left.state.day).toBe(1);
    expect(left.state.weekStartDay).toBe(1);
    expect(left.state.dayPending).toBeUndefined();
    expect(weekActionsLeft(content, left.state)).toBe(6);
    expect(weekDayInWeek(content, left.state)).toBe(1);
    expect(left.state.flags['first-sleep-ran']).toBe(true);
    expect(left.state.flags['woke-day-2-plus']).toBeUndefined();
    expect(left.state.room).toBe('bedroom');
    expect(left.state.at).toEqual({ x: 320, y: 520 });
    expect(left.events.some((e) => e.type === 'dayStarted' && e.day === 1)).toBe(true);
    // startDay does NOT say endLine, does fade out -> move -> fade in -> morningLine.
    expect(left.events.some((e) => e.type === 'said' && e.line.includes('work at the bar'))).toBe(false);
    expect(left.events.some((e) => e.type === 'faded' && e.fade === 'out')).toBe(true);
    expect(left.events.some((e) => e.type === 'faded' && e.fade === 'in')).toBe(true);
    expect(left.events.some((e) => e.type === 'said' && e.line === 'A brand new morning.')).toBe(true);

    // Calling startDay again once day >= 1 is a no-op.
    const again = loadContent(
      dayFiles((j) => {
        j['content/rooms/bedroom.json'].hotspots.push({
          id: 'nap',
          name: 'Nap',
          verb: 'Sleep',
          target: { node: 'nap' },
          walkTo: { x: 260, y: 520 },
          interactions: [{ verb: 'look', effects: [{ startDay: true }] }],
        });
      }),
    );
    const repeat = play(again, left.state, { type: 'activate', hotspot: 'nap' });
    expect(repeat.state.day).toBe(1);
    expect(repeat.events.some((e) => e.type === 'dayStarted')).toBe(false);
  });

  it('endDay runs after its reaction finishes, plays endLine -> onEnd -> fade out -> sleep -> fade in -> morningLine -> onMorning', () => {
    const content = loadContent(
      dayFiles((j) => {
        const spot = j['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'practice');
        // Put endDay FIRST in the effects list to prove the rest of the reaction still finishes first.
        spot.interactions[0].effects = [{ endDay: true }, { say: 'Practice complete!' }, { changeStat: 'music', by: 3 }];
      }),
    );
    let state: GameState = { ...newGame(content, 42), day: 1, weekStartDay: 1 };

    const res = play(content, state, { type: 'activate', hotspot: 'practice' });
    state = res.state;
    expect(state.stats.music).toBe(53);
    expect(state.day).toBe(2);
    expect(weekActionsLeft(content, state)).toBe(5);
    expect(weekDayInWeek(content, state)).toBe(2);
    expect(state.room).toBe('bedroom');
    expect(state.at).toEqual({ x: 320, y: 520 });
    // onEnd saw day === 1, onMorning saw day === 2.
    expect(state.flags['ended-day-1']).toBe(true);
    expect(state.flags['worked-bar']).toBe(true);
    expect(state.flags['woke-day-2-plus']).toBe(true);

    // Verify sequence order in events: reaction line -> endLine -> fade out -> roomChanged -> fade in -> morningLine.
    const types = res.events
      .map((e) => {
        if (e.type === 'said') return `said:${e.line}`;
        if (e.type === 'faded') return `fade:${e.fade}`;
        if (e.type === 'roomChanged') return `room:${e.room}`;
        return null;
      })
      .filter((x): x is string => x !== null);
    expect(types).toEqual([
      'said:Practice complete!',
      `said:It's late, ${content.protagonist.name} needs to go to work at the bar!`,
      'fade:out',
      'room:bedroom',
      'fade:in',
      'said:A brand new morning.',
    ]);
  });

  // Requirement: Story steps. The game remembers when each character was talked with.
  it('stamps a talk that ends the day with the day it was on, not the morning after', () => {
    const content = loadContent(
      dayFiles((j) => {
        const spot = j['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'practice');
        spot.interactions[0].effects = [{ say: 'Good session.', by: 'kurt' }, { endDay: true }];
      }),
    );
    const { state } = play(content, { ...newGame(content, 42), day: 1, weekStartDay: 1 }, { type: 'activate', hotspot: 'practice' });
    expect(state.day).toBe(2);
    expect(state.stamps?.talked?.kurt?.day).toBe(1);
    expect(holds(content, state, { ago: { talked: 'kurt' as CharacterId }, steps: 1, of: 'day' })).toBe(true);
  });

  // Requirement: a night slept on a seat (`weeks.day.sleep.lie`, schema 1.96) wakes lying on it, then gets up.
  it('a day slept on a bed fades in on the cat lying in it, and he gets up before the morning line', () => {
    const content = loadContent(
      dayFiles((j) => {
        j['content/weeks.json'].day.sleep.lie = 'bed';
      }),
    );
    expect(content.weeks?.day?.sleep?.lie).toBe('bed');
    let state: GameState = { ...newGame(content, 42), day: 1, weekStartDay: 1 };
    const res = play(content, state, { type: 'activate', hotspot: 'practice' });
    state = res.state;
    expect(state.room).toBe('bedroom');
    expect(state.seated).toBeUndefined();
    const types = res.events
      .map((e) => {
        if (e.type === 'said') return `said:${e.line}`;
        if (e.type === 'faded') return `fade:${e.fade}`;
        if (e.type === 'roomChanged') return `room:${e.room}`;
        if (e.type === 'sat') return `sat:${e.seat}${e.lying ? ' lying' : ''}`;
        if (e.type === 'stood') return 'stood';
        return null;
      })
      .filter((x): x is string => x !== null);
    expect(types.slice(-6)).toEqual(['fade:out', 'room:bedroom', 'sat:bed lying', 'fade:in', 'stood', 'said:A brand new morning.']);
  });

  // Playtest report cmxynssde: he slid across the room from the bed, then walked on the spot.
  it('gets up beside the bed and walks to the sleep spot, standing there for the morning line', () => {
    const content = loadContent(
      dayFiles((j) => {
        j['content/weeks.json'].day.sleep.lie = 'bed';
        const [first] = j['content/rooms/bedroom.json'].hotspots;
        j['content/rooms/bedroom.json'].hotspots = [{ ...first, id: 'bed', target: { node: 'bed' }, walkTo: { x: 300, y: 560 } }];
      }),
    );
    const at = content.weeks!.day!.sleep!.at!;
    const state: GameState = { ...newGame(content, 42), day: 1, weekStartDay: 1 };
    const { events, state: after } = play(content, state, { type: 'activate', hotspot: 'practice' });
    const woke = events.slice(events.findIndex((e) => e.type === 'stood'));
    const walked = woke.filter((e): e is Extract<GameEvent, { type: 'moved' }> => e.type === 'moved');
    expect(walked.length).toBeGreaterThan(1);
    expect(Math.hypot(walked[0]!.at.x - 300, walked[0]!.at.y - 560)).toBeLessThan(40);
    expect(walked.at(-1)!.at).toEqual(at);
    const said = woke.findIndex((e) => e.type === 'said');
    const arrived = woke.findIndex((e) => e.type === 'arrived');
    expect(arrived).toBeGreaterThan(0);
    expect(arrived).toBeLessThan(said);
    expect(after.at).toEqual(at);
  });

  it('refuses a sleep seat that is not a seat id', () => {
    const problems = validateContent(
      dayFiles((j) => {
        j['content/weeks.json'].day.sleep.lie = 'not a seat!';
      }),
    );
    expect(problems.some((p) => p.file === 'content/weeks.json' && p.field.includes('lie'))).toBe(true);
  });

  it('unit: days — 6 endDay actions make the show due while wandering, looking, and chatting do not', () => {
    const content = loadContent(
      dayFiles((j) => {
        // Keep sleep in street so we can practice repeatedly in one room.
        j['content/weeks.json'].day.sleep = { room: 'street', at: { x: 240, y: 520 } };
      }),
    );
    let state: GameState = { ...newGame(content, 7), day: 1, weekStartDay: 1 };

    // Wander, look at scenery, and chat freely 10 times — week days left MUST stay at 6!
    for (let i = 0; i < 4; i++) {
      state = play(content, state, { type: 'walk', to: { x: 250 + i * 20, y: 520 } }).state;
      state = play(content, state, { type: 'activate', hotspot: 'sign' }).state;
      state = play(content, state, { type: 'activate', hotspot: 'chatter' }).state;
    }
    // Even opening a real AI chat and leaving does not burn a day.
    state = play(content, state, { type: 'activate', hotspot: 'kurt' }).state;
    expect(state.talking).toBe('kurt');
    state = apply(content, state, { type: 'leave' }).state;

    expect(state.steps).toBeGreaterThanOrEqual(5);
    expect(state.day).toBe(1);
    expect(weekActionsLeft(content, state)).toBe(6);
    expect(weekDayInWeek(content, state)).toBe(1);

    // Now perform 5 endDay actions -> 1 day left, show NOT due yet.
    for (let i = 0; i < 5; i++) {
      const r = play(content, state, { type: 'activate', hotspot: 'practice' });
      state = r.state;
      expect(r.events.some((e) => e.type === 'weekShowDue')).toBe(false);
    }
    expect(state.day).toBe(6);
    expect(weekActionsLeft(content, state)).toBe(1);
    expect(weekDayInWeek(content, state)).toBe(6);

    // 6th endDay action -> 0 days left, weekShowDue emitted!
    const sixth = play(content, state, { type: 'activate', hotspot: 'practice' });
    state = sixth.state;
    expect(state.day).toBe(7);
    expect(weekActionsLeft(content, state)).toBe(0);
    expect(sixth.events.some((e) => e.type === 'weekShowDue' && e.week === 1)).toBe(true);

    // Play the show -> week director runs as today, week 1 closes, week 2 begins with 6 days left.
    const show = play(content, state, { type: 'activate', hotspot: 'stage' });
    expect(show.events.some((e) => e.type === 'weekDirectorRequested' && e.week === 1)).toBe(true);
    const directed = apply(content, show.state, { type: 'weekDirected', week: 1, proposal: null });
    expect(directed.events.some((e) => e.type === 'weekClosed' && e.week === 1)).toBe(true);
    const dismissed = apply(content, directed.state, { type: 'dismissWeekResults' });
    expect(dismissed.state.week).toBe(2);
    // The show was day 7's evening: that day ends, and week 2 starts on the morning of day 8 with all six days.
    expect(dismissed.events.some((e) => e.type === 'dayEnded' && e.day === 8)).toBe(true);
    state = dismissed.state;
    for (let i = 0; i < 2000 && state.cue; i++) state = apply(content, state, { type: 'tick', dtMs: 50 }).state;
    expect(state.day).toBe(8); // cumulative!
    expect(state.weekStartDay).toBe(8);
    expect(weekActionsLeft(content, state)).toBe(6);
    expect(weekDayInWeek(content, state)).toBe(1);

    // Week 2 gets the full six days too: five big actions leave one, the sixth makes the show due on day 14.
    for (let i = 0; i < 5; i++) {
      const r = play(content, state, { type: 'activate', hotspot: 'practice' });
      state = r.state;
      expect(r.events.some((e) => e.type === 'weekShowDue')).toBe(false);
    }
    expect(weekActionsLeft(content, state)).toBe(1);
    const last = play(content, state, { type: 'activate', hotspot: 'practice' });
    expect(last.state.day).toBe(14);
    expect(last.events.some((e) => e.type === 'weekShowDue' && e.week === 2)).toBe(true);
  });

  it('only one day action per day: dayOver holds while dayPending is end and refuses a second endDay deal/trigger/interaction', () => {
    const content = loadContent(
      dayFiles((j) => {
        j['content/weeks.json'].day.sleep = { room: 'street', at: { x: 240, y: 520 } };
        const kurt = j['content/characters.json'].characters.find((c: Json) => c.id === 'kurt');
        kurt.triggers = [
          {
            id: 'big-rehearse',
            condition: 'the cat books a big rehearsal with Kurt',
            onFire: [{ effects: [{ set: 'rehearsed-with-kurt', to: true }, { endDay: true }] }],
          },
          {
            id: 'small-tip',
            condition: 'the cat asks Kurt for a quick tip',
            onFire: [{ effects: [{ set: 'got-kurt-tip', to: true }] }],
          },
        ];
      }),
    );
    let state: GameState = { ...newGame(content, 7), day: 1, weekStartDay: 1 };
    expect(holds(content, state, { dayOver: true })).toBe(false);
    expect(gameFacts(content, state).dayOver).toBeUndefined();

    state = play(content, state, { type: 'activate', hotspot: 'kurt' }).state;
    expect(state.talking).toBe('kurt');

    const jamDeal = content.characters.kurt!.deals!.find((d) => d.id === 'jam-kurt')!;
    expect(dealState(content, state, 'kurt', jamDeal)).toBe('ready');
    expect(triggerOf(content, state, 'kurt', 'big-rehearse')).toBeDefined();

    // First day action succeeds and sets dayPending: 'end' (dayOver).
    const d1 = apply(content, state, { type: 'trigger', character: 'kurt', trigger: 'give:recruit-kurt' });
    expect(d1.state.band).toEqual([{ character: 'kurt', instrument: 'bass' }]);
    expect(d1.state.dayPending).toBe('end');
    expect(d1.state.day).toBe(1);
    expect(holds(content, d1.state, { dayOver: true })).toBe(true);
    expect(gameFacts(content, d1.state).dayOver).toBe(true);

    // Second endDay deal in the same chat is unavailable and refused: its effects do NOT apply!
    expect(dealState(content, d1.state, 'kurt', jamDeal)).toBe('stated');
    expect(offers(content, d1.state, 'kurt').some((o) => o.kind === 'deal' && o.deal === 'jam-kurt')).toBe(false);
    const d2 = apply(content, d1.state, { type: 'trigger', character: 'kurt', trigger: 'give:jam-kurt' });
    expect(d2.state).toBe(d1.state);
    expect(d2.events).toEqual([]);
    expect(d2.state.stats.music).toBe(50);
    expect(d2.state.fired).not.toContain('kurt/jam-kurt');

    // An endDay trigger in the same chat is also unavailable and refused without applying its effects.
    expect(triggerOf(content, d1.state, 'kurt', 'big-rehearse')).toBeUndefined();
    const tBig = apply(content, d1.state, { type: 'trigger', character: 'kurt', trigger: 'big-rehearse' });
    expect(tBig.state).toBe(d1.state);
    expect(tBig.state.flags['rehearsed-with-kurt']).toBeUndefined();

    // A small (non-endDay) trigger in the same chat still works.
    expect(triggerOf(content, d1.state, 'kurt', 'small-tip')).toBeDefined();
    const tSmall = apply(content, d1.state, { type: 'trigger', character: 'kurt', trigger: 'small-tip' });
    expect(tSmall.state.flags['got-kurt-tip']).toBe(true);
    expect(tSmall.state.dayPending).toBe('end');

    // A hotspot interaction with endDay is also refused while dayPending is 'end' (its effects do not run).
    const pendingInRoom: GameState = { ...newGame(content, 7), day: 1, weekStartDay: 1, dayPending: 'end' };
    const practiceHotspot = content.rooms.street!.hotspots.find((h) => h.id === 'practice')!;
    const blockedInteract = play(content, { ...pendingInRoom, at: { ...practiceHotspot.walkTo } }, {
      type: 'activate',
      hotspot: 'practice',
    });
    expect(blockedInteract.state.stats.music).toBe(50);
    expect(blockedInteract.events.some((e) => e.type === 'interacted' && e.hotspot === 'practice')).toBe(false);
    // Only the already-pending day ends (once).
    expect(blockedInteract.state.day).toBe(2);

    // Leaving the conversation ends exactly ONE day, clears dayOver, and makes jam-kurt ready on day 2.
    const left = play(content, tSmall.state, { type: 'leave' });
    expect(left.state.day).toBe(2);
    expect(left.state.dayPending).toBeUndefined();
    expect(holds(content, left.state, { dayOver: true })).toBe(false);
    expect(weekActionsLeft(content, left.state)).toBe(5);
    expect(dealState(content, left.state, 'kurt', jamDeal)).toBe('ready');

    const day2Chat = play(content, left.state, { type: 'activate', hotspot: 'kurt' }).state;
    const d2NextDay = apply(content, day2Chat, { type: 'trigger', character: 'kurt', trigger: 'give:jam-kurt' });
    expect(d2NextDay.state.stats.music).toBe(52);
    expect(d2NextDay.state.dayPending).toBe('end');
  });

  it('showNight holds when weekActionsLeft === 0: Holding Pen character only appears on show night and show hotspot stays usable', () => {
    const content = loadContent(
      dayFiles((j) => {
        j['content/weeks.json'].actions = 2;
        j['content/weeks.json'].show = { room: 'holding-pen', hotspot: 'stage' };
        j['content/weeks.json'].day.sleep = { room: 'street', at: { x: 240, y: 520 } };
        j['content/characters.json'].characters.push({
          id: 'crowd-fan',
          name: 'Show Crowd',
          model: 'character/bartender',
        });
        j['content/rooms/holding-pen.json'] = {
          world: j['content/worlds.json'].worlds[0].id,
          model: 'scene/street',
          label: 'THE HOLDING PEN',
          place: { verb: 'Look', name: 'the Holding Pen' },
          hint: 'Check the charts or play the show.',
          start: { x: 260, y: 520 },
          walkable: [
            { x: 100, y: 460 },
            { x: 900, y: 460 },
            { x: 900, y: 600 },
            { x: 100, y: 600 },
          ],
          hotspots: [
            {
              id: 'crowd',
              name: 'Show Crowd',
              verb: 'Talk to',
              target: { entity: 'crowd-fan', at: { x: 420, y: 520 } },
              walkTo: { x: 380, y: 520 },
              presentWhen: [{ showNight: true }],
              interactions: [{ verb: 'talk', effects: [{ say: 'What a crowd tonight!', by: 'crowd-fan' }] }],
            },
            {
              id: 'charts-board',
              name: 'Charts',
              verb: 'Look at',
              target: { node: 'charts-board' },
              walkTo: { x: 220, y: 520 },
              interactions: [{ verb: 'look', effects: [{ say: 'You check the chart positions.' }] }],
            },
            {
              id: 'stage',
              name: 'Show Stage',
              verb: 'Play',
              target: { node: 'stage' },
              walkTo: { x: 520, y: 520 },
              interactions: [{ verb: 'look', effects: [{ say: 'Showtime!' }, { changeStat: 'fame', by: 5 }] }],
            },
            {
              id: 'exit-street',
              name: 'Back to street',
              verb: 'Go',
              target: { node: 'exit-street' },
              walkTo: { x: 160, y: 520 },
              interactions: [{ verb: 'go', effects: [{ goTo: 'street', at: { x: 220, y: 520 } }] }],
            },
          ],
        };
        j['content/rooms/street.json'].hotspots.push({
          id: 'to-holding-pen',
          name: 'Holding Pen',
          verb: 'Go to',
          target: { node: 'to-holding-pen' },
          walkTo: { x: 600, y: 520 },
          interactions: [{ verb: 'go', effects: [{ goTo: 'holding-pen' }] }],
        });
      }),
    );

    const crowdHotspot = content.rooms['holding-pen']!.hotspots.find((h) => h.id === 'crowd')!;
    let state: GameState = { ...newGame(content, 7), day: 1, weekStartDay: 1 };

    // Ordinary day (2 days left): visit Holding Pen -> empty (crowd not placed), charts usable.
    state = play(content, state, { type: 'activate', hotspot: 'to-holding-pen' }).state;
    expect(state.room).toBe('holding-pen');
    expect(holds(content, state, { showNight: true })).toBe(false);
    expect(isPresent(content, state, crowdHotspot)).toBe(false);
    const ordinarySession = new GameSession(content, state, { save: async () => {} });
    expect(sceneView(ordinarySession).entities.find((e) => e.hotspot === 'crowd')?.visible).toBe(false);
    const chartLook = play(content, state, { type: 'activate', hotspot: 'charts-board' });
    expect(chartLook.events.some((e) => e.type === 'said' && e.line === 'You check the chart positions.')).toBe(true);

    // Go back to street and spend the 2 day actions -> show night!
    state = play(content, chartLook.state, { type: 'activate', hotspot: 'exit-street' }).state;
    state = play(content, state, { type: 'activate', hotspot: 'practice' }).state;
    expect(holds(content, state, { showNight: true })).toBe(false);
    state = play(content, state, { type: 'activate', hotspot: 'practice' }).state;
    expect(weekActionsLeft(content, state)).toBe(0);
    expect(holds(content, state, { showNight: true })).toBe(true);
    expect(gameFacts(content, state).weekActionsLeft).toBe(0);

    // Visit Holding Pen on show night -> crowd IS placed and show hotspot stays usable.
    state = play(content, state, { type: 'activate', hotspot: 'to-holding-pen' }).state;
    expect(isPresent(content, state, crowdHotspot)).toBe(true);
    const showNightSession = new GameSession(content, state, { save: async () => {} });
    expect(sceneView(showNightSession).entities.find((e) => e.hotspot === 'crowd')?.visible).toBe(true);

    const show = play(content, state, { type: 'activate', hotspot: 'stage' });
    expect(show.events.some((e) => e.type === 'weekDirectorRequested' && e.week === 1)).toBe(true);
    const directed = apply(content, show.state, { type: 'weekDirected', week: 1, proposal: null });
    // Closing the week ends show night and hides the show-night-only crowd.
    expect(holds(content, directed.state, { showNight: true })).toBe(false);
    expect(isPresent(content, directed.state, crowdHotspot)).toBe(false);
    expect(directed.events.some((e) => e.type === 'hotspotHidden' && e.hotspot === 'crowd')).toBe(true);
  });

  it('on show night (weekActionsLeft === 0), endDay does nothing and big endDay actions are unavailable until the show closes the week', () => {
    const content = loadContent(
      dayFiles((j) => {
        j['content/weeks.json'].actions = 2;
        j['content/weeks.json'].day.sleep = { room: 'street', at: { x: 240, y: 520 } };
        const kurt = j['content/characters.json'].characters.find((c: Json) => c.id === 'kurt');
        kurt.triggers = [
          {
            id: 'big-rehearse',
            condition: 'the cat books a big rehearsal with Kurt',
            onFire: [{ effects: [{ set: 'rehearsed-on-show-night', to: true }, { endDay: true }] }],
          },
          {
            id: 'small-chat',
            condition: 'the cat chats with Kurt',
            onFire: [{ effects: [{ set: 'chatted-on-show-night', to: true }] }],
          },
        ];
        j['content/watches.json'] = {
          watches: [
            {
              id: 'forced-end-day',
              when: [{ flag: 'force-end' }],
              effects: [{ endDay: true }],
            },
          ],
        };
        j['content/rooms/street.json'].hotspots.push({
          id: 'trigger-watch',
          name: 'Trigger watch',
          verb: 'Use',
          target: { node: 'trigger-watch' },
          walkTo: { x: 250, y: 520 },
          interactions: [{ verb: 'look', effects: [{ set: 'force-end', to: true }] }],
        });
      }),
    );

    let state: GameState = { ...newGame(content, 7), day: 1, weekStartDay: 1 };
    state = play(content, state, { type: 'activate', hotspot: 'practice' }).state;
    state = play(content, state, { type: 'activate', hotspot: 'practice' }).state;
    expect(state.day).toBe(3);
    expect(state.stats.music).toBe(54);
    expect(weekActionsLeft(content, state)).toBe(0);
    expect(holds(content, state, { showNight: true })).toBe(true);

    // 1. Hotspot interaction with endDay (`practice`) is refused on show night: no stat change, day does NOT rise.
    const triedPractice = play(content, state, { type: 'activate', hotspot: 'practice' });
    expect(triedPractice.state.day).toBe(3);
    expect(triedPractice.state.stats.music).toBe(54);
    expect(triedPractice.events.some((e) => e.type === 'dayEnded')).toBe(false);
    expect(triedPractice.events.some((e) => e.type === 'interacted' && e.hotspot === 'practice')).toBe(false);

    // 2. Deals and triggers with endDay are unavailable and refused in conversation on show night.
    const inChat = play(content, triedPractice.state, { type: 'activate', hotspot: 'kurt' }).state;
    const jamDeal = content.characters.kurt!.deals!.find((d) => d.id === 'jam-kurt')!;
    expect(dealState(content, inChat, 'kurt', jamDeal)).toBe('stated');
    expect(offers(content, inChat, 'kurt').some((o) => o.kind === 'deal' && o.deal === 'jam-kurt')).toBe(false);
    const triedDeal = apply(content, inChat, { type: 'trigger', character: 'kurt', trigger: 'give:jam-kurt' });
    expect(triedDeal.state).toBe(inChat);
    expect(triedDeal.state.stats.music).toBe(54);
    expect(triedDeal.state.day).toBe(3);

    expect(triggerOf(content, inChat, 'kurt', 'big-rehearse')).toBeUndefined();
    const triedTrigger = apply(content, inChat, { type: 'trigger', character: 'kurt', trigger: 'big-rehearse' });
    expect(triedTrigger.state).toBe(inChat);
    expect(triedTrigger.state.flags['rehearsed-on-show-night']).toBeUndefined();

    // Small non-endDay trigger still works on show night.
    const smallChat = apply(content, inChat, { type: 'trigger', character: 'kurt', trigger: 'small-chat' });
    expect(smallChat.state.flags['chatted-on-show-night']).toBe(true);
    state = apply(content, smallChat.state, { type: 'leave' }).state;

    // 3. Direct endDay effect (e.g. from a watch or stale dayPending: 'end') does nothing on show night.
    const forced = play(content, state, { type: 'activate', hotspot: 'trigger-watch' });
    expect(forced.state.day).toBe(3);
    expect(forced.state.dayPending).toBeUndefined();
    expect(forced.events.some((e) => e.type === 'dayEnded')).toBe(false);

    const stalePending = apply(content, { ...forced.state, dayPending: 'end' }, { type: 'tick', dtMs: 50 });
    expect(stalePending.state.day).toBe(3);
    expect(stalePending.state.dayPending).toBeUndefined();
    expect(stalePending.events.some((e) => e.type === 'dayEnded')).toBe(false);

    // 4. Playing the show closes week 1 -> week 2 starts with 2 days left and big actions work again!
    const show = play(content, stalePending.state, { type: 'activate', hotspot: 'stage' });
    const directed = apply(content, show.state, { type: 'weekDirected', week: 1, proposal: null });
    const dismissed = apply(content, directed.state, { type: 'dismissWeekResults' });
    expect(dismissed.state.week).toBe(2);
    expect(dismissed.state.day).toBe(4); // the show night ended: week 2's first morning
    expect(weekActionsLeft(content, dismissed.state)).toBe(2);
    expect(holds(content, dismissed.state, { showNight: true })).toBe(false);

    let morning = dismissed.state;
    for (let i = 0; i < 2000 && morning.cue; i++) morning = apply(content, morning, { type: 'tick', dtMs: 50 }).state;
    const musicBeforeWeek2Practice = morning.stats.music!;
    const week2Practice = play(content, morning, { type: 'activate', hotspot: 'practice' });
    expect(week2Practice.state.day).toBe(5);
    expect(week2Practice.state.stats.music).toBe(musicBeforeWeek2Practice + 2);
    expect(weekActionsLeft(content, week2Practice.state)).toBe(1);
  });

  it('endDay runs after compose finishes', () => {
    const content = loadContent(
      dayFiles((j) => {
        j['content/weeks.json'].day = undefined;
        j['content/objects.json'].objects.push({ id: 'star', name: 'Star', model: 'character/bartender' });
        j['content/rooms/street.json'].hotspots.push({
          id: 'songspot',
          name: 'Write song',
          verb: 'Write',
          target: { node: 'songspot' },
          walkTo: { x: 280, y: 520 },
          interactions: [
            {
              verb: 'write',
              effects: [
                {
                  compose: 1,
                  essentials: ['star'],
                  spots: [{ x: 350, y: 520 }],
                },
                { endDay: true },
              ],
            },
          ],
        });
      }),
    );
    let state: GameState = { ...newGame(content, 7), day: 1, weekStartDay: 1 };
    state = play(content, state, { type: 'activate', hotspot: 'songspot' }).state;
    expect(state.composing).toBeDefined();
    expect(state.day).toBe(1);

    // Pick candidate -> requests song -> compose completes -> endDay runs!
    const picked = apply(content, state, { type: 'activate', hotspot: 'memory:star' });
    expect(picked.events.some((e) => e.type === 'songRequested')).toBe(true);
    const done = apply(content, picked.state, { type: 'songComposed', lines: ['Line one', 'Line two'] });
    expect(done.state.day).toBe(2);
    expect(done.events.some((e) => e.type === 'dayEnded' && e.day === 2)).toBe(true);
    expect(weekActionsLeft(content, done.state)).toBe(5);
  });

  it('respects from and until gates: no day starts or ends before from or after until', () => {
    const content = loadContent(
      dayFiles((j) => {
        j['content/weeks.json'].from = { flag: 'act2-on' };
        j['content/weeks.json'].until = { flag: 'act2-done' };
        // Add a hotspot that triggers startDay and one that trips until + endDay together.
        j['content/rooms/street.json'].hotspots.push(
          {
            id: 'begin-days',
            name: 'Begin days',
            verb: 'Sleep',
            target: { node: 'begin-days' },
            walkTo: { x: 250, y: 520 },
            interactions: [{ verb: 'look', effects: [{ startDay: true }] }],
          },
          {
            id: 'trip-until',
            name: 'Finish act',
            verb: 'Finish',
            target: { node: 'trip-until' },
            walkTo: { x: 260, y: 520 },
            interactions: [{ verb: 'look', effects: [{ endDay: true }, { set: 'act2-done', to: true }] }],
          },
        );
      }),
    );
    let state = newGame(content, 11);

    // Before `from`: startDay and endDay do nothing.
    const beforeStart = play(content, state, { type: 'activate', hotspot: 'begin-days' });
    expect(beforeStart.state.day ?? 0).toBe(0);
    expect(beforeStart.events.some((e) => e.type === 'dayStarted')).toBe(false);

    const beforeEnd = play(content, beforeStart.state, { type: 'activate', hotspot: 'practice' });
    expect(beforeEnd.state.day ?? 0).toBe(0);
    expect(beforeEnd.events.some((e) => e.type === 'dayEnded')).toBe(false);

    // Turn on `from` -> startDay and endDay work.
    state = { ...beforeEnd.state, flags: { ...beforeEnd.state.flags, 'act2-on': true } };
    const started = play(content, state, { type: 'activate', hotspot: 'begin-days' });
    expect(started.state.day).toBe(1);
    expect(started.state.week).toBe(1);

    // Go back to street and trip `until` in the same reaction as `endDay` -> day must NOT end!
    const back = play(content, started.state, { type: 'activate', hotspot: 'door' });
    const tripped = play(content, back.state, { type: 'activate', hotspot: 'trip-until' });
    expect(tripped.state.flags['act2-done']).toBe(true);
    expect(tripped.state.day).toBe(1);
    expect(tripped.events.some((e) => e.type === 'dayEnded')).toBe(false);

    // After `until`, another endDay does nothing.
    const afterUntil = play(content, tripped.state, { type: 'activate', hotspot: 'practice' });
    expect(afterUntil.state.day).toBe(1);
    expect(afterUntil.events.some((e) => e.type === 'dayEnded')).toBe(false);
  });

  it('keeps default weeks.unit as steps so legacy content is unchanged', () => {
    const content = loadContent(
      dayFiles((j) => {
        delete j['content/weeks.json'].unit;
        delete j['content/weeks.json'].day;
      }),
    );
    let state = newGame(content, 1);
    expect(weekActionsLeft(content, state)).toBe(6);
    expect(weekDayInWeek(content, state)).toBeUndefined();
    // Talking to chatter advances steps -> burns 1 action in steps mode.
    state = play(content, state, { type: 'activate', hotspot: 'chatter' }).state;
    expect(weekActionsLeft(content, state)).toBe(5);
  });
});

describe('day conditions, ago of: day, meeting, and save/load (#604)', () => {
  it('evaluates { day } and { ago, of: day } across weeks and exports day in gameFacts', () => {
    const content = loadContent(
      dayFiles((j) => {
        delete j['content/weeks.json'].day;
      }),
    );
    let state: GameState = { ...newGame(content, 3), day: 1, weekStartDay: 1 };
    // Set a flag on day 1 via practice + stamp.
    const withFlag = apply(content, state, { type: 'activate', hotspot: 'bartender' });
    state = apply(content, withFlag.state, { type: 'leave' }).state;
    // Manually set a flag on day 1 by running a practice on a cloned content with set.
    const flaggedContent = loadContent(
      dayFiles((j) => {
        delete j['content/weeks.json'].day;
        j['content/rooms/street.json'].hotspots.push({
          id: 'mark',
          name: 'Mark',
          verb: 'Use',
          target: { node: 'mark' },
          walkTo: { x: 280, y: 520 },
          interactions: [{ verb: 'look', effects: [{ set: 'marked', to: true }] }],
        });
      }),
    );
    state = play(flaggedContent, state, { type: 'activate', hotspot: 'mark' }).state;
    expect(state.stamps?.flags?.marked?.day).toBe(1);

    expect(holds(flaggedContent, state, { day: { atLeast: 1, atMost: 1 } })).toBe(true);
    expect(holds(flaggedContent, state, { day: { atLeast: 2 } })).toBe(false);
    expect(holds(flaggedContent, state, { ago: { flag: 'marked' }, steps: 2, of: 'day' })).toBe(false);

    // End 2 days -> day is 3.
    state = play(flaggedContent, state, { type: 'activate', hotspot: 'practice' }).state;
    state = play(flaggedContent, state, { type: 'activate', hotspot: 'practice' }).state;
    expect(state.day).toBe(3);
    expect(holds(flaggedContent, state, { day: { atLeast: 3 } })).toBe(true);
    expect(holds(flaggedContent, state, { ago: { flag: 'marked' }, steps: 2, of: 'day' })).toBe(true);

    const facts = gameFacts(flaggedContent, state);
    expect(facts.day).toBe(3);
    expect(facts.stamps?.flags?.marked?.day).toBe(1);

    // gameFacts omits day, dayOver, and stamp.day when 0/default (and weekActionsLeft when weeks are inactive).
    const initial = newGame(flaggedContent, 1);
    const initialFacts = gameFacts(flaggedContent, initial);
    expect('day' in initialFacts).toBe(false);
    expect('dayOver' in initialFacts).toBe(false);
    expect(initialFacts.day).toBeUndefined();
    expect(initialFacts.dayOver).toBeUndefined();

    const zeroDayFacts = gameFacts(flaggedContent, {
      ...initial,
      day: 0,
      stamps: { flags: { zero: { step: 1, day: 0 } } },
    });
    expect('day' in zeroDayFacts).toBe(false);
    expect('dayOver' in zeroDayFacts).toBe(false);
    expect('day' in (zeroDayFacts.stamps?.flags?.zero ?? {})).toBe(false);

    const noWeeksContent = loadContent(
      dayFiles((j) => {
        delete j['content/weeks.json'];
      }),
    );
    const noWeeksFacts = gameFacts(noWeeksContent, newGame(noWeeksContent));
    expect('day' in noWeeksFacts).toBe(false);
    expect('dayOver' in noWeeksFacts).toBe(false);
    expect('weekActionsLeft' in noWeeksFacts).toBe(false);

    // meeting() satisfies day, ago of: day, showNight, and dayOver conditions.
    const met = meeting(flaggedContent, newGame(flaggedContent, 1), [
      { day: { atLeast: 4 } },
      { ago: { flag: 'marked' }, steps: 3, of: 'day' },
      { showNight: true },
      { dayOver: true },
    ]);
    expect(holds(flaggedContent, met, { day: { atLeast: 4 } })).toBe(true);
    expect(holds(flaggedContent, met, { ago: { flag: 'marked' }, steps: 3, of: 'day' })).toBe(true);
    expect(holds(flaggedContent, met, { showNight: true })).toBe(true);
    expect(holds(flaggedContent, met, { dayOver: true })).toBe(true);
    const unmet = meeting(flaggedContent, met, [{ not: { showNight: true } }, { not: { dayOver: true } }]);
    expect(holds(flaggedContent, unmet, { showNight: true })).toBe(false);
    expect(holds(flaggedContent, unmet, { dayOver: true })).toBe(false);
  });

  it('round-trips day, weekStartDay, dayPending, and day stamps through save/load', () => {
    const content = loadContent(
      dayFiles((j) => {
        delete j['content/weeks.json'].day;
      }),
    );
    let state: GameState = { ...newGame(content, 9), day: 1, weekStartDay: 1 };
    state = play(content, state, { type: 'activate', hotspot: 'practice' }).state;
    state = play(content, state, { type: 'activate', hotspot: 'practice' }).state;
    state = { ...state, dayPending: 'end' };

    const raw = { ...toSave(state, content), savedAt: '2026-12-07T00:00:00Z' };
    expect(isSaveGame(raw)).toBe(true);
    expect(raw.day).toBe(3);
    expect(raw.weekStartDay).toBe(1);
    expect(raw.dayPending).toBe('end');

    const restored = fromSave(raw, content);
    expect(restored.day).toBe(3);
    expect(restored.weekStartDay).toBe(1);
    expect(restored.dayPending).toBe('end');
    expect(weekActionsLeft(content, restored)).toBe(4);
    expect(weekDayInWeek(content, restored)).toBe(3);

    // Reject malformed save values for day fields.
    expect(isSaveGame({ ...raw, day: -1 })).toBe(false);
    expect(isSaveGame({ ...raw, weekStartDay: 1.5 })).toBe(false);
    expect(isSaveGame({ ...raw, dayPending: 'bogus' })).toBe(false);

    // Older save without day fields loads cleanly.
    const { day: _d, weekStartDay: _wsd, dayPending: _dp, ...oldSave } = raw;
    expect(isSaveGame(oldSave)).toBe(true);
    const oldRestored = fromSave(oldSave, content);
    expect(oldRestored.day).toBeUndefined();
    expect(weekActionsLeft(content, oldRestored)).toBe(6);
  });
});

describe('HUD and mirror for weeks.unit: days (#604)', () => {
  afterEach(() => document.body.replaceChildren());

  it('shows "Day N of Week W · M days left" in HUD and updates data-day on #game', () => {
    const content = loadContent(
      dayFiles((j) => {
        j['content/weeks.json'].actions = 2;
        delete j['content/weeks.json'].day;
      }),
    );
    const session = new GameSession(content, { ...newGame(content, 5), day: 1, weekStartDay: 1 }, { save: async () => {} });
    const container = document.createElement('div');
    const mirror = createMirror(container, session);
    const progress = createProgress(document, session);
    document.body.append(container, progress.goals);
    mirror.shown();

    const weekEl = progress.goals.querySelector('.goals-week')!;
    expect(weekEl.textContent).toBe('Day 1 of Week 1 · 2 days left');
    expect(container.dataset.week).toBe('1');
    expect(container.dataset.day).toBe('1');
    expect(container.dataset.weekActionsLeft).toBe('2');

    // Chatting does not change the HUD.
    session.dispatch({ type: 'activate', hotspot: 'chatter' });
    for (let i = 0; i < 2000 && (session.state.walk || session.state.cue); i++) {
      session.dispatch({ type: 'tick', dtMs: 50 });
    }
    expect(weekEl.textContent).toBe('Day 1 of Week 1 · 2 days left');

    // 1st endDay -> Day 2 of Week 1 · 1 day left.
    session.dispatch({ type: 'activate', hotspot: 'practice' });
    for (let i = 0; i < 2000 && (session.state.walk || session.state.cue); i++) {
      session.dispatch({ type: 'tick', dtMs: 50 });
    }
    expect(weekEl.textContent).toBe('Day 2 of Week 1 · 1 day left');
    expect(container.dataset.day).toBe('2');
    expect(container.dataset.weekActionsLeft).toBe('1');

    // 2nd endDay -> Show night
    session.dispatch({ type: 'activate', hotspot: 'practice' });
    for (let i = 0; i < 2000 && (session.state.walk || session.state.cue); i++) {
      session.dispatch({ type: 'tick', dtMs: 50 });
    }
    expect(weekEl.textContent).toBe('Show night · Week 1');
    expect(weekEl.classList.contains('goals-week-due')).toBe(true);
    expect(container.dataset.day).toBe('3');
    expect(container.dataset.weekActionsLeft).toBe('0');

    // Close Week 1 -> Day 1 of Week 2 · 2 days left.
    session.dispatch({ type: 'activate', hotspot: 'stage' });
    for (let i = 0; i < 2000 && (session.state.walk || session.state.cue); i++) {
      session.dispatch({ type: 'tick', dtMs: 50 });
    }
    session.dispatch({ type: 'weekDirected', week: 1, proposal: null });
    session.dispatch({ type: 'dismissWeekResults' });
    expect(weekEl.textContent).toBe('Day 1 of Week 2 · 2 days left');
    expect(weekEl.classList.contains('goals-week-due')).toBe(false);
    expect(container.dataset.week).toBe('2');
    expect(container.dataset.day).toBe('4');
    expect(container.dataset.weekActionsLeft).toBe('2');
  });

  // Issue #606 + #604: day hooks (onEnd/onMorning) and day/showNight `stays` quits keep `musicians` equal to band size.
  it('keeps the musicians stat synced when day hooks or day/showNight stays remove a band member', () => {
    // 1. weeks.day.onEnd `{ leave }` decrements musicians to match band size.
    const onEndContent = loadContent(
      dayFiles((j) => {
        j['content/stats.json'].stats.push({ id: 'musicians', name: 'Musicians', start: 0 });
        j['content/weeks.json'].day = {
          onEnd: [{ effects: [{ leave: 'kurt' }] }],
          sleep: { room: 'bedroom' },
        };
      }),
    );
    const startOnEnd: GameState = {
      ...newGame(onEndContent, 5),
      day: 1,
      weekStartDay: 1,
      band: [{ character: 'kurt', instrument: 'bass' }],
      stats: { ...newGame(onEndContent, 5).stats, musicians: 1 },
    };
    const afterOnEnd = play(onEndContent, startOnEnd, { type: 'activate', hotspot: 'practice' });
    expect(afterOnEnd.state.band).toHaveLength(0);
    expect(afterOnEnd.state.stats.musicians).toBe(0);
    expect(gameFacts(onEndContent, afterOnEnd.state).stats.musicians).toBe(0);
    expect(afterOnEnd.events).toContainEqual({ type: 'statChanged', stat: 'musicians', value: 0 });

    // 2. weeks.day.onMorning `{ leave }` decrements musicians to match band size.
    const onMorningContent = loadContent(
      dayFiles((j) => {
        j['content/stats.json'].stats.push({ id: 'musicians', name: 'Musicians', start: 0 });
        j['content/weeks.json'].day = {
          sleep: { room: 'bedroom' },
          onMorning: [{ effects: [{ leave: 'kurt' }] }],
        };
      }),
    );
    const startOnMorning: GameState = {
      ...newGame(onMorningContent, 5),
      day: 1,
      weekStartDay: 1,
      band: [{ character: 'kurt', instrument: 'bass' }],
      stats: { ...newGame(onMorningContent, 5).stats, musicians: 1 },
    };
    const afterOnMorning = play(onMorningContent, startOnMorning, { type: 'activate', hotspot: 'practice' });
    expect(afterOnMorning.state.band).toHaveLength(0);
    expect(afterOnMorning.state.stats.musicians).toBe(0);
    expect(gameFacts(onMorningContent, afterOnMorning.state).stats.musicians).toBe(0);
    expect(afterOnMorning.events).toContainEqual({ type: 'statChanged', stat: 'musicians', value: 0 });

    // 3. Band member whose `stays` fails on showNight quits and decrements musicians.
    const staysContent = loadContent(
      dayFiles((j) => {
        j['content/stats.json'].stats.push({ id: 'musicians', name: 'Musicians', start: 0 });
        j['content/weeks.json'].actions = 1;
        delete j['content/weeks.json'].day;
        j['content/characters.json'].characters.find((c: Json) => c.id === 'kurt').stays = [
          { not: { showNight: true } },
        ];
      }),
    );
    const startStays: GameState = {
      ...newGame(staysContent, 5),
      day: 1,
      weekStartDay: 1,
      band: [{ character: 'kurt', instrument: 'bass' }],
      stats: { ...newGame(staysContent, 5).stats, musicians: 1 },
    };
    const afterShowNight = play(staysContent, startStays, { type: 'activate', hotspot: 'practice' });
    expect(afterShowNight.state.band).toHaveLength(0);
    expect(afterShowNight.state.stats.musicians).toBe(0);
    expect(gameFacts(staysContent, afterShowNight.state).stats.musicians).toBe(0);
    expect(afterShowNight.events).toContainEqual({ type: 'statChanged', stat: 'musicians', value: 0 });
  });
});

// The eve before show night (progress spec, "The eve before show night", schema 1.72).
describe('the eve before show night (1.72)', () => {
  function eveFiles(edit?: (json: Json) => void): Json {
    return dayFiles((j) => {
      j['content/weeks.json'].day.sleep = { room: 'bedroom', at: { x: 320, y: 520 } };
      j['content/weeks.json'].day.eve = {
        room: 'street',
        at: { x: 240, y: 520 },
        onArrive: [{ effects: [{ set: 'closing-shift', to: true }, { say: 'Glasses everywhere.', by: 'bartender' }] }],
      };
      j['content/weeks.json'].day.onEnd = [{ effects: [{ set: 'worked-bar', to: true }, { set: 'closing-shift', to: false }] }];
      j['content/rooms/street.json'].hotspots.push({
        id: 'go-home',
        name: 'Home to bed',
        verb: 'Go',
        target: { node: 'go-home' },
        walkTo: { x: 260, y: 520 },
        presentWhen: [{ flag: 'closing-shift' }],
        interactions: [{ verb: 'look', effects: [{ say: 'Night, all.' }, { sleep: true }] }],
      });
      edit?.(j);
    });
  }

  it('validates eve and sleep, and refuses sleep in day reactions and an eve room that does not exist', () => {
    expect(validateContent(eveFiles())).toEqual([]);
    expect(loadContent(eveFiles()).weeks?.day?.eve?.room).toBe('street');
    const badRoom = eveFiles((j) => {
      j['content/weeks.json'].day.eve.room = 'nowhere';
    });
    expect(validateContent(badRoom).some((i) => i.file === 'content/weeks.json' && i.field === 'day.eve.room')).toBe(true);
    const nested = eveFiles((j) => {
      j['content/weeks.json'].day.eve.onArrive = [{ effects: [{ sleep: true }] }];
    });
    expect(validateContent(nested).some((i) => i.file === 'content/weeks.json' && i.field.startsWith('day.eve.onArrive'))).toBe(true);
    const notTrue = eveFiles((j) => {
      const home = j['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'go-home');
      home.interactions[0].effects = [{ sleep: 1 }];
    });
    expect(validateContent(notTrue).length).toBeGreaterThan(0);
  });

  it('the last day of the week ends at the eve room, waits there, and sleep ends it into show night', () => {
    const content = loadContent(eveFiles());
    let state: GameState = { ...newGame(content, 7), day: 1, weekStartDay: 1, week: 1 };

    // Ordinary days end in sleep as before.
    for (let i = 0; i < 5; i++) {
      const r = play(content, state, { type: 'activate', hotspot: 'practice' });
      state = r.state;
      expect(r.events.some((e) => e.type === 'eveStarted')).toBe(false);
      expect(state.room).toBe('bedroom');
      state = { ...state, room: 'street', at: { x: 260, y: 520 } };
    }
    expect(state.day).toBe(6);
    expect(state.flags['closing-shift']).not.toBe(true);

    // The sixth day's big action: the eve.
    const eve = play(content, state, { type: 'activate', hotspot: 'practice' });
    state = eve.state;
    expect(eve.events.some((e) => e.type === 'eveStarted' && e.day === 6)).toBe(true);
    const said = eve.events.filter((e) => e.type === 'said').map((e) => (e as { line: string }).line);
    expect(said).toContain(`It's late, ${content.protagonist.name} needs to go to work at the bar!`);
    expect(said).toContain('Glasses everywhere.');
    expect(state.room).toBe('street');
    expect(state.at).toEqual({ x: 240, y: 520 });
    expect(state.day).toBe(6);
    expect(state.dayPending).toBe('eve');
    expect(state.flags['closing-shift']).toBe(true);
    expect(holds(content, state, { dayOver: true })).toBe(true);
    expect(holds(content, state, { showNight: true })).toBe(false);
    expect(isPresent(content, state, content.rooms.street!.hotspots.find((h) => h.id === 'go-home')!)).toBe(true);

    // It waits, however long it is played; another big action is refused.
    for (let i = 0; i < 20; i++) state = apply(content, state, { type: 'tick', dtMs: 500 }).state;
    state = play(content, state, { type: 'activate', hotspot: 'sign' }).state;
    expect(state.dayPending).toBe('eve');
    expect(state.day).toBe(6);
    const again = play(content, state, { type: 'activate', hotspot: 'practice' }).state;
    expect(again.day).toBe(6);
    expect(again.dayPending).toBe('eve');

    // A save on the eve comes back on the eve.
    const saved = { ...toSave(state, content), savedAt: '2026-12-12T00:00:00Z' };
    expect(isSaveGame(saved)).toBe(true);
    expect(fromSave(saved, content).dayPending).toBe('eve');

    // Sleep ends it: onEnd, no second endLine, the bedroom, and show night.
    const slept = play(content, state, { type: 'activate', hotspot: 'go-home' });
    state = slept.state;
    const lines = slept.events.filter((e) => e.type === 'said').map((e) => (e as { line: string }).line);
    expect(lines).toContain('Night, all.');
    expect(lines.filter((l) => l.startsWith("It's late"))).toEqual([]);
    expect(slept.events.some((e) => e.type === 'dayEnded' && e.day === 7)).toBe(true);
    expect(state.room).toBe('bedroom');
    expect(state.day).toBe(7);
    expect(state.dayPending).toBeUndefined();
    expect(state.flags['worked-bar']).toBe(true);
    expect(state.flags['closing-shift']).toBe(false);
    expect(holds(content, state, { showNight: true })).toBe(true);
  });

  it('sleep does nothing when no eve is being played', () => {
    const content = loadContent(eveFiles());
    const state: GameState = { ...newGame(content, 7), day: 2, weekStartDay: 1, week: 1, flags: { 'closing-shift': true } };
    const r = play(content, state, { type: 'activate', hotspot: 'go-home' });
    expect(r.state.day).toBe(2);
    expect(r.state.dayPending).toBeUndefined();
    expect(r.events.some((e) => e.type === 'dayEnded')).toBe(false);
  });
});
