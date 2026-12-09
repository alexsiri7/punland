import { describe, expect, it } from 'vitest';
import { playGame } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { readContent, readManifest, SUPPORTED_SCHEMA, validateContent } from '../../src/content';
import {
  advanceTownClock,
  clampTownMinute,
  type Content,
  formatTownTime,
  fromSave,
  type GameState,
  hasRoutines,
  isSaveGame,
  isTownClockPaused,
  newGame,
  parseTownTime,
  routineAt,
  routineSeed,
  routinesInRoom,
  slotWindow,
  timeOfDayOf,
  toSave,
  TOWN_MAX_MINUTE,
  TOWN_MORNING_MINUTE,
  TOWN_MS_PER_MINUTE,
  TOWN_TRAVEL_MINUTES,
} from '../../src/domain';
import { apply } from '../../src/rules';
import { FakeRenderer } from './fakes/renderer';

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

function loadOrThrow(files: Record<string, unknown>): Content {
  const result = readContent(files);
  if (!result.content) throw new Error(result.issues.map((i) => `${i.file} ${i.field}: ${i.message}`).join('\n'));
  return result.content;
}

/** Activate a hotspot the player is already standing at, arriving on a tiny tick. */
function activateNow(content: Content, state: GameState, hotspot: string): GameState {
  let next = apply(content, state, { type: 'activate', hotspot }).state;
  if (next.walk) next = apply(content, next, { type: 'tick', dtMs: 10 }).state;
  return next;
}

describe('Schema 1.61 manifest', () => {
  it('supports schema 1.61 or later and accepts 1.61 manifests', () => {
    expect(SUPPORTED_SCHEMA.major).toBe(1);
    expect(SUPPORTED_SCHEMA.minor).toBeGreaterThanOrEqual(61);
    const res = readManifest({ game: 'living-town', name: 'Living Town', schemaVersion: '1.61', files: [] });
    expect(res.issues).toEqual([]);
    expect(res.manifest?.game).toBe('living-town');
  });
});

describe('Town clock pure helpers', () => {
  it('parses and formats HH:MM clock times cleanly', () => {
    expect(parseTownTime('00:00')).toBe(0);
    expect(parseTownTime('09:00')).toBe(540);
    expect(parseTownTime('10:30')).toBe(630);
    expect(parseTownTime('23:59')).toBe(1439);
    expect(parseTownTime('24:00')).toBeNull();
    expect(parseTownTime('24:00', true)).toBe(1440);
    expect(parseTownTime('9:00')).toBeNull();
    expect(parseTownTime('24:01', true)).toBeNull();
    expect(parseTownTime('12:60')).toBeNull();
    expect(parseTownTime('noon')).toBeNull();

    expect(formatTownTime(0)).toBe('00:00');
    expect(formatTownTime(540)).toBe('09:00');
    expect(formatTownTime(1439)).toBe('23:59');
    expect(formatTownTime(1440)).toBe('24:00');
  });

  it('derives time of day and clamps minutes safely', () => {
    expect(timeOfDayOf(0)).toBe('morning');
    expect(timeOfDayOf(540)).toBe('morning');
    expect(timeOfDayOf(719)).toBe('morning');
    expect(timeOfDayOf(720)).toBe('afternoon');
    expect(timeOfDayOf(1019)).toBe('afternoon');
    expect(timeOfDayOf(1020)).toBe('evening');
    expect(timeOfDayOf(1439)).toBe('evening');

    expect(clampTownMinute(-5)).toBe(0);
    expect(clampTownMinute(9999)).toBe(TOWN_MAX_MINUTE);
    expect(clampTownMinute(Number.NaN)).toBe(TOWN_MORNING_MINUTE);
  });

  it('accumulates sub-minute ticks without floating-point drift and clamps at 23:59', () => {
    let townMinute = TOWN_MORNING_MINUTE;
    let townClockMs = 0;
    for (let i = 0; i < 300; i++) {
      ({ townMinute, townClockMs } = advanceTownClock(townMinute, townClockMs, 10));
    }
    expect(townMinute).toBe(TOWN_MORNING_MINUTE + 1);
    expect(townClockMs).toBe(0);

    const late = advanceTownClock(TOWN_MAX_MINUTE - 2, 0, TOWN_MS_PER_MINUTE * 10);
    expect(late).toEqual({ townMinute: TOWN_MAX_MINUTE, townClockMs: 0 });
  });
});

describe('Town clock in rules: ticks, travel, pauses, and endDay reset', () => {
  // Requirement: Town clock and daily routines — Scenario: Clock advances, pauses and resets
  it('starts at morning, advances on room ticks and room travel, and ignores same-room goTo', () => {
    const content = loadOrThrow(baseFiles());
    let state = newGame(content);
    expect(state.townMinute).toBe(TOWN_MORNING_MINUTE);

    // Sub-minute ticks accumulate without changing minute until TOWN_MS_PER_MINUTE is reached.
    state = apply(content, state, { type: 'tick', dtMs: 1500 }).state;
    expect(state.townMinute).toBe(540);
    state = apply(content, state, { type: 'tick', dtMs: 1500 }).state;
    expect(state.townMinute).toBe(541);

    // Multiple minutes in one tick.
    state = apply(content, state, { type: 'tick', dtMs: TOWN_MS_PER_MINUTE * 4 + 500 }).state;
    expect(state.townMinute).toBe(545);
    expect(state.townClockMs).toBe(500);

    // Same-room goTo does not add travel time.
    state = activateNow(content, state, 'same-room');
    expect(state.room).toBe('street');
    expect(state.townMinute).toBe(545);

    // Travelling to another room via goTo adds TOWN_TRAVEL_MINUTES (+5).
    state = activateNow(content, { ...state, at: { x: 1, y: 0 } }, 'coop-door');
    // Door takes DOOR_MS in a cue (cutscene) before changing room; ticking the cue does not advance townMinute.
    expect(state.cue).not.toBeNull();
    state = apply(content, state, { type: 'tick', dtMs: 2000 }).state;
    expect(state.room).toBe('co-op');
    expect(state.townMinute).toBe(545 + TOWN_TRAVEL_MINUTES);

    // Returning via goBack also adds TOWN_TRAVEL_MINUTES (+5).
    state = activateNow(content, state, 'door');
    expect(state.room).toBe('street');
    expect(state.townMinute).toBe(545 + TOWN_TRAVEL_MINUTES * 2);
  });

  it('pauses in chat (talking), cutscene chat, choices, cutscenes (cue), and composing', () => {
    const content = loadOrThrow(baseFiles());
    const start = newGame(content);

    // Open chat with Tina.
    const inChat = activateNow(content, start, 'tina-spot');
    expect(inChat.talking).toBe('tina');
    expect(isTownClockPaused(inChat)).toBe(true);
    const afterChatTicks = apply(content, inChat, { type: 'tick', dtMs: TOWN_MS_PER_MINUTE * 20 }).state;
    expect(afterChatTicks.townMinute).toBe(TOWN_MORNING_MINUTE);

    // Leaving chat resumes ticking.
    const leftChat = apply(content, afterChatTicks, { type: 'leave' }).state;
    expect(leftChat.talking).toBeUndefined();
    const afterLeave = apply(content, leftChat, { type: 'tick', dtMs: TOWN_MS_PER_MINUTE * 3 }).state;
    expect(afterLeave.townMinute).toBe(TOWN_MORNING_MINUTE + 3);

    // Cutscene exchange (two lines -> two cue waits) pauses clock throughout both cues, even on the finishing ticks.
    const inCutscene = activateNow(content, afterLeave, 'sign');
    expect(inCutscene.cue).not.toBeNull();
    expect(isTownClockPaused(inCutscene)).toBe(true);
    const afterLine1 = apply(content, inCutscene, { type: 'tick', dtMs: 10_000 }).state;
    expect(afterLine1.cue).not.toBeNull();
    expect(afterLine1.townMinute).toBe(TOWN_MORNING_MINUTE + 3);
    const cueDone = apply(content, afterLine1, { type: 'tick', dtMs: 10_000 }).state;
    expect(cueDone.cue).toBeNull();
    expect(cueDone.townMinute).toBe(TOWN_MORNING_MINUTE + 3);
    // Once cutscene ends, ticking resumes the town clock.
    const afterCutscene = apply(content, cueDone, { type: 'tick', dtMs: TOWN_MS_PER_MINUTE }).state;
    expect(afterCutscene.townMinute).toBe(TOWN_MORNING_MINUTE + 4);

    // Synthetic modal states also freeze the clock.
    for (const paused of [
      { ...afterLeave, chat: 'tina' },
      { ...afterLeave, choosing: { conversation: 'c', node: 'n', effects: [], hotspot: null } },
      { ...afterLeave, hidden: true },
      {
        ...afterLeave,
        composing: { need: 3, candidates: [], picks: [], effects: [], hotspot: null },
      },
      { ...afterLeave, board: { ranking: 'r', name: 'R', places: [], effects: [], hotspot: null } },
      { ...afterLeave, namingBand: { effects: [], hotspot: null } },
      {
        ...afterLeave,
        weekClosing: {
          week: 1,
          status: 'showing' as const,
          result: { week: 1, moves: [], news: [], source: 'fallback' as const },
          after: [],
        },
      },
    ]) {
      expect(isTownClockPaused(paused)).toBe(true);
      const ticked = apply(content, paused, { type: 'tick', dtMs: TOWN_MS_PER_MINUTE * 10 }).state;
      expect(ticked.townMinute).toBe(afterLeave.townMinute);
    }
  });

  it('resets townMinute to morning on startDay and endDay (including with sleep goTo)', () => {
    const content = loadOrThrow(
      baseFiles({
        'content/weeks.json': {
          actions: 3,
          unit: 'days',
          show: { room: 'pub', hotspot: 'show-stage' },
          from: { act: '1' },
          day: {
            endLine: 'Time to call it a day.',
            sleep: { room: 'pub', at: { x: 0, z: 0 } },
            morningLine: 'A fresh morning.',
            fadeMs: 100,
          },
        },
      }),
    );

    // Advance time on day 0, then trigger startDay.
    let state = newGame(content, 42);
    state = apply(content, state, { type: 'tick', dtMs: TOWN_MS_PER_MINUTE * 120 + 1234 }).state;
    expect(state.townMinute).toBe(TOWN_MORNING_MINUTE + 120);
    expect(state.townClockMs).toBe(1234);

    state = activateNow(content, state, 'start-day-spot');
    // Drain the sleep cutscene (fade out -> goTo pub -> fade in -> morningLine).
    for (let i = 0; i < 10 && state.cue !== null; i++) {
      state = apply(content, state, { type: 'tick', dtMs: 5000 }).state;
    }
    expect(state.day).toBe(1);
    expect(state.room).toBe('pub');
    expect(state.townMinute).toBe(TOWN_MORNING_MINUTE);
    expect(state.townClockMs).toBeUndefined();
    expect(state.waking).toBeUndefined();

    // Travel back to street (+5), advance to evening, then endDay -> sleeps back to pub at exact 09:00!
    state = activateNow(content, state, 'door');
    state = apply(content, state, { type: 'tick', dtMs: 2000 }).state;
    expect(state.room).toBe('street');
    expect(state.townMinute).toBe(TOWN_MORNING_MINUTE + TOWN_TRAVEL_MINUTES);

    state = apply(content, state, { type: 'tick', dtMs: TOWN_MS_PER_MINUTE * 400 + 750 }).state;
    expect(state.townMinute).toBe(TOWN_MORNING_MINUTE + TOWN_TRAVEL_MINUTES + 400);

    state = activateNow(content, state, 'sleep-bench');
    for (let i = 0; i < 10 && state.cue !== null; i++) {
      state = apply(content, state, { type: 'tick', dtMs: 5000 }).state;
    }
    expect(state.day).toBe(2);
    expect(state.room).toBe('pub');
    expect(state.townMinute).toBe(TOWN_MORNING_MINUTE);
    expect(state.townClockMs).toBeUndefined();

    // Subsequent normal room travel bumps +5 again.
    state = activateNow(content, state, 'door');
    state = apply(content, state, { type: 'tick', dtMs: 2000 }).state;
    expect(state.room).toBe('street');
    expect(state.townMinute).toBe(TOWN_MORNING_MINUTE + TOWN_TRAVEL_MINUTES);
  });

  it('resets townMinute on endDay without weeks.day config and after chat closes', () => {
    const content = loadOrThrow(
      baseFiles({
        'content/weeks.json': {
          actions: 3,
          unit: 'days',
          show: { room: 'pub', hotspot: 'show-stage' },
          from: { act: '1' },
        },
      }),
    );

    const late: GameState = {
      ...newGame(content, 7),
      day: 1,
      weekStartDay: 1,
      townMinute: 1180,
      townClockMs: 900,
      talking: 'tina',
      dayPending: 'end',
    };

    // Still in chat: clock stays paused and day does not end yet.
    const stillChatting = apply(content, late, { type: 'tick', dtMs: TOWN_MS_PER_MINUTE * 5 }).state;
    expect(stillChatting.townMinute).toBe(1180);
    expect(stillChatting.day).toBe(1);

    // Leaving chat executes pending endDay and resets townMinute to morning.
    const nextMorning = apply(content, stillChatting, { type: 'leave' }).state;
    expect(nextMorning.day).toBe(2);
    expect(nextMorning.townMinute).toBe(TOWN_MORNING_MINUTE);
    expect(nextMorning.townClockMs).toBeUndefined();
  });
});

describe('SaveGame townMinute round-trip and backward compatibility', () => {
  it('round-trips townMinute through saves, omits transient fields, and defaults old saves to morning', () => {
    const content = loadOrThrow(baseFiles());

    // Fresh morning save omits townMinute and restores to morning.
    const fresh = newGame(content);
    const freshSave = toSave(fresh, content);
    expect(freshSave).not.toHaveProperty('townMinute');
    expect(freshSave).not.toHaveProperty('townClockMs');
    expect(isSaveGame({ ...freshSave, savedAt: '2026-12-08T00:00:00Z' })).toBe(true);
    expect(fromSave(freshSave, content).townMinute).toBe(TOWN_MORNING_MINUTE);

    // Progressed time round-trips cleanly through JSON.
    const evening: GameState = { ...fresh, townMinute: 1125, townClockMs: 2100, waking: true };
    const saved = JSON.parse(JSON.stringify({ ...toSave(evening, content), savedAt: '2026-12-08T00:00:00Z' }));
    expect(saved.townMinute).toBe(1125);
    expect(saved).not.toHaveProperty('townClockMs');
    expect(saved).not.toHaveProperty('waking');
    expect(isSaveGame(saved)).toBe(true);
    const restored = fromSave(saved, content);
    expect(restored.townMinute).toBe(1125);
    expect(restored.townClockMs).toBeUndefined();
    expect(restored.waking).toBeUndefined();

    // Midnight (0) also round-trips (must not be dropped as falsy!).
    const midnightSave = { ...toSave({ ...fresh, townMinute: 0 }, content), savedAt: '2026-12-08T00:00:00Z' };
    expect(midnightSave.townMinute).toBe(0);
    expect(isSaveGame(midnightSave)).toBe(true);
    expect(fromSave(midnightSave, content).townMinute).toBe(0);

    // Older save without townMinute loads at morning.
    const oldSave = { version: 1 as const, room: 'street', savedAt: '2025-01-01T00:00:00Z' };
    expect(isSaveGame(oldSave)).toBe(true);
    expect(fromSave(oldSave, content).townMinute).toBe(TOWN_MORNING_MINUTE);

    // Invalid townMinute values are rejected by isSaveGame.
    for (const bad of [-1, 1440, 540.5, '09:00', null, Number.NaN]) {
      expect(isSaveGame({ ...oldSave, townMinute: bad })).toBe(false);
    }
  });
});

describe('content/routines.json validation', () => {
  it('accepts valid routines.json with via/door, HH:MM/numeric times, conditional overrides, and jitter', () => {
    const content = loadOrThrow(
      baseFiles({
        'content/routines.json': {
          routines: [
            {
              character: 'tina',
              slots: [
                {
                  id: 'morning-coop',
                  from: '09:00',
                  to: '10:30',
                  room: 'co-op',
                  via: 'door',
                  errand: 'coop-shop',
                  when: [{ not: { flag: 'coop-closed' } }],
                },
                {
                  from: '10:30',
                  to: '11:30',
                  room: 'street',
                  door: 'coop-door',
                  errand: 'stroll',
                  jitter: 10,
                },
                {
                  from: '17:00',
                  to: '24:00',
                  room: 'pub',
                  via: 'door',
                  when: [{ flag: 'pub-night' }],
                },
                {
                  from: 1020,
                  to: 1440,
                  room: 'street',
                },
              ],
            },
          ],
        },
      }),
    );

    expect(hasRoutines(content)).toBe(true);
    expect(content.routines?.tina?.slots).toHaveLength(4);
    expect(content.routines?.tina?.slots[0]).toMatchObject({
      id: 'morning-coop',
      from: 540,
      to: 630,
      room: 'co-op',
      door: 'door',
      errand: 'coop-shop',
    });
    // Games with routines automatically get a weekSeed from newGame.
    expect(newGame(content).weekSeed).toBeTypeOf('number');
  });

  it('refuses invalid characters, duplicate routines/slot ids, bad times, non-door via/door, and unconditional overlaps', () => {
    const issues = validateContent(
      baseFiles({
        'content/routines.json': {
          routines: [
            {
              character: 'ghost',
              slots: [
                { id: 's1', from: '25:00', to: '09:00', room: 'nowhere' },
                { id: 's1', from: '12:00', to: '11:00', room: 'street', via: 'sign', door: 'coop-door', errand: '   ', jitter: -5 },
              ],
            },
            {
              character: 'tina',
              slots: [
                { from: '09:00', to: '11:00', room: 'co-op', via: 'missing-door' },
                { from: '10:00', to: '12:00', room: 'pub' },
              ],
            },
            {
              character: 'tina',
              slots: [],
            },
          ],
        },
      }),
    );

    const byField = (field: string) => issues.filter((i) => i.file === 'content/routines.json' && i.field === field);
    expect(byField('routines[0].character')).toHaveLength(1);
    expect(byField('routines[0].slots[0].from')).toHaveLength(1);
    expect(byField('routines[0].slots[0].room')).toHaveLength(1);
    expect(byField('routines[0].slots[1].id')).toHaveLength(1);
    expect(byField('routines[0].slots[1].to')).toHaveLength(1);
    expect(byField('routines[0].slots[1].door')).toHaveLength(1);
    expect(byField('routines[0].slots[1].via')).toHaveLength(1);
    expect(byField('routines[0].slots[1].errand')).toHaveLength(1);
    expect(byField('routines[0].slots[1].jitter')).toHaveLength(1);
    expect(byField('routines[1].slots[0].via')).toHaveLength(1);
    expect(byField('routines[1].slots[1].from')[0]?.message).toContain('overlaps');
    expect(byField('routines[2].character')[0]?.message).toContain('already has a routine');
  });
});

describe('Pure routineAt resolver & determinism', () => {
  const routineFiles = () =>
    baseFiles({
      'content/weeks.json': {
        actions: 3,
        unit: 'days',
        show: { room: 'pub', hotspot: 'show-stage' },
        from: { act: '1' },
      },
      'content/routines.json': {
        routines: [
          {
            character: 'tina',
            slots: [
              {
                id: 'coop-morning',
                from: '09:00',
                to: '10:30',
                room: 'co-op',
                via: 'door',
                errand: 'coop-shop',
                when: [{ not: { showNight: true } }],
              },
              {
                id: 'street-stroll',
                from: '10:30',
                to: '11:30',
                room: 'street',
                via: 'coop-door',
                errand: 'stroll',
              },
              {
                id: 'pub-evening',
                from: '17:00',
                to: '22:00',
                room: 'pub',
                via: 'door',
                errand: 'pub-pint',
              },
            ],
          },
          {
            character: 'gordon',
            slots: [
              {
                id: 'jittered-shop',
                from: '10:00',
                to: '11:00',
                room: 'co-op',
                via: 'door',
                errand: 'grocery-run',
                jitter: 20,
              },
            ],
          },
        ],
      },
    });

  // Requirement: Town clock and daily routines — Scenario: Resolving a character's routine
  it('resolves room, door, errand, slotId, and progress across boundaries and gaps', () => {
    const content = loadOrThrow(routineFiles());
    const base: GameState = { ...newGame(content, 12345), day: 1, weekStartDay: 1 };

    // Start of first slot (09:00 = 540): progress 0.
    const at900 = routineAt(content, { ...base, townMinute: 540 }, 'tina');
    expect(at900).toMatchObject({
      room: 'co-op',
      slotId: 'coop-morning',
      door: 'door',
      errand: 'coop-shop',
      progress: 0,
      from: 540,
      to: 630,
    });

    // Midpoint (09:45 = 585): progress 0.5.
    const at945 = routineAt(content, { ...base, townMinute: 585 }, 'tina');
    expect(at945?.progress).toBeCloseTo(0.5, 6);

    // Exact boundary (10:30 = 630): flips cleanly from co-op to street with progress 0.
    const at1030 = routineAt(content, { ...base, townMinute: 630 }, 'tina');
    expect(at1030).toMatchObject({
      room: 'street',
      slotId: 'street-stroll',
      door: 'coop-door',
      errand: 'stroll',
      progress: 0,
    });

    // Gap between slots (14:00 = 840): off-screen -> null.
    expect(routineAt(content, { ...base, townMinute: 840 }, 'tina')).toBeNull();

    // Evening slot (19:30 = 1170): progress (1170 - 1020) / 300 = 0.5.
    const at1930 = routineAt(content, { ...base, townMinute: 1170 }, 'tina');
    expect(at1930).toMatchObject({ room: 'pub', slotId: 'pub-evening', errand: 'pub-pint', door: 'door' });
    expect(at1930?.progress).toBeCloseTo(0.5, 6);

    // On showNight (day - weekStartDay >= actions), morning co-op slot's `when` fails -> null at 09:00.
    const onShowNight: GameState = { ...base, day: 4, weekStartDay: 1, townMinute: 540 };
    expect(routineAt(content, onShowNight, 'tina')).toBeNull();

    // Unknown character or game without routines -> null.
    expect(routineAt(content, base, 'nobody')).toBeNull();
    const noRoutines = loadOrThrow(baseFiles());
    expect(routineAt(noRoutines, newGame(noRoutines), 'tina')).toBeNull();
  });

  it('is strictly deterministic for (weekSeed, day, character) and varies cleanly when any input changes', () => {
    const content = loadOrThrow(routineFiles());

    // Identical (weekSeed, day, character, townMinute) -> identical output every time.
    const s1: GameState = { ...newGame(content, 98765), day: 2, weekStartDay: 1, townMinute: 585 };
    const s2: GameState = { ...newGame(content, 98765), day: 2, weekStartDay: 1, townMinute: 585 };
    expect(routineAt(content, s1, 'tina')).toEqual(routineAt(content, s2, 'tina'));

    // Changing weekSeed, day, or character changes the deterministic seed.
    const seedA = routineSeed(111, 1, 'tina', 'coop-morning');
    const seedB = routineSeed(222, 1, 'tina', 'coop-morning');
    const seedC = routineSeed(111, 2, 'tina', 'coop-morning');
    const seedD = routineSeed(111, 1, 'gordon', 'coop-morning');
    expect(new Set([seedA, seedB, seedC, seedD]).size).toBe(4);

    // Jittered slots stay within ±jitter and preserve duration, deterministically per (weekSeed, day, character).
    const gordonSlot = content.routines!.gordon!.slots[0]!;
    const windows = new Set<string>();
    for (let day = 1; day <= 12; day++) {
      const seed = routineSeed(42, day, 'gordon', 'jittered-shop');
      const win = slotWindow(gordonSlot, seed);
      expect(win.from).toBeGreaterThanOrEqual(gordonSlot.from - 20);
      expect(win.from).toBeLessThanOrEqual(gordonSlot.from + 20);
      expect(win.to - win.from).toBe(60);
      expect(slotWindow(gordonSlot, seed)).toEqual(win);
      windows.add(`${win.from}-${win.to}`);
    }
    expect(windows.size).toBeGreaterThan(1);

    // routinesInRoom collects every character scheduled in that room now.
    const inCoop = routinesInRoom(content, { ...newGame(content, 42), day: 1, weekStartDay: 1, townMinute: 625 }, 'co-op');
    expect(inCoop.map((r) => r.character)).toContain('tina');
  });
});

describe('App frame loop ticks townMinute and pauses during chat', () => {
  it('advances townMinute on idle room frames and freezes while talking', async () => {
    const content = loadOrThrow(baseFiles());
    const session = new GameSession(content, newGame(content), { save: async () => {} });
    const renderer = new FakeRenderer();
    const container = document.createElement('div');
    document.body.appendChild(container);
    const dialogue = {
      turn: async () => ({ line: 'Hi!', options: [], ended: false }),
    };

    await playGame(container, session, renderer, dialogue);
    expect(session.state.townMinute).toBe(TOWN_MORNING_MINUTE);

    // Standing idle in the room still advances townMinute on frames.
    renderer.step(TOWN_MS_PER_MINUTE * 2);
    expect(session.state.townMinute).toBe(TOWN_MORNING_MINUTE + 2);

    // Start conversation: clock freezes during frames.
    session.dispatch({ type: 'activate', hotspot: 'tina-spot' });
    renderer.step(10);
    expect(session.state.talking).toBe('tina');
    renderer.step(TOWN_MS_PER_MINUTE * 5);
    expect(session.state.townMinute).toBe(TOWN_MORNING_MINUTE + 2);

    // Leave conversation: clock resumes advancing.
    session.dispatch({ type: 'leave' });
    renderer.step(TOWN_MS_PER_MINUTE);
    expect(session.state.townMinute).toBe(TOWN_MORNING_MINUTE + 3);

    container.remove();
  });
});
