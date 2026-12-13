import { describe, expect, it } from 'vitest';
import { validateContent } from '../../src/content';
import { type Content, type GameState, newGame } from '../../src/domain';
import { apply, type Command, type GameEvent } from '../../src/rules';
import { files, edited } from './fixtures/content';

// Scenes spec, "Lying on a bed" and "Running in a cutscene" (schema 1.63): a `lie` effect puts the
// player on a seat, lying, where a click that would move them says the effect's `stay` line and
// its `allow` hotspots run where they lie; a `move` of the player with `run` runs there; and a
// world's `press` reactions answer its button before it goes in.

type Json = Record<string, any>;
const hotspot = (room: Json, id: string): Json => room.hotspots.find((h: Json) => h.id === id);

/** The fixture pub, where the bar lays the player on stool-1 (it lies in bed), the busker is allowed. */
const lyingPub = (lie: Json = { lie: 'stool-1', stay: "Don't want to move right now.", allow: ['busker'] }) =>
  edited({
    'rooms/pub': (room) => {
      hotspot(room, 'bar').interactions.unshift({ verb: 'look', effects: [lie] });
      hotspot(room, 'busker').interactions.unshift({ verb: 'talk', effects: [{ say: 'From bed, then.' }] });
    },
  });
const inPub = (given: Content): GameState => ({ ...newGame(given), room: 'pub', at: { x: 800, y: 550 } });
function run(given: Content, state: GameState, command: Command): { state: GameState; events: GameEvent[] } {
  let step = apply(given, state, command);
  let events = step.events;
  for (let i = 0; i < 2000 && (step.state.walk || step.state.cue); i++) {
    step = apply(given, step.state, { type: 'tick', dtMs: 100 });
    events = [...events, ...step.events];
  }
  return { state: step.state, events };
}
const lines = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
const lying = (given: Content) => run(given, inPub(given), { type: 'activate', hotspot: 'bar' }).state;

describe('lying on a seat (rules)', () => {
  it('lies with a lie effect', () => {
    const given = lyingPub();
    const { state, events } = run(given, inPub(given), { type: 'activate', hotspot: 'bar' });
    expect(events).toContainEqual({ type: 'sat', seat: 'stool-1', lying: true });
    expect(state.seated).toBe('stool-1');
    expect(state.lying).toEqual({ stay: "Don't want to move right now.", allow: ['busker'] });
  });

  it('stays put and says the stay line to a click on the floor or on a hotspot it does not allow', () => {
    const given = lyingPub();
    const lain = lying(given);
    for (const command of [
      { type: 'walk', to: { x: 300, y: 560 } },
      { type: 'walkToward', toward: { x: 1, y: 0 } },
      { type: 'activate', hotspot: 'door' },
    ] satisfies Command[]) {
      const { state, events } = run(given, lain, command);
      expect(lines(events)).toEqual(["Don't want to move right now."]);
      expect(events.some((e) => e.type === 'stood' || e.type === 'roomChanged')).toBe(false);
      expect(state.lying).toBeDefined();
      expect(state.room).toBe('pub');
    }
  });

  it('runs an allowed hotspot where it lies, without walking to it', () => {
    const given = lyingPub();
    const lain = lying(given);
    const step = apply(given, lain, { type: 'activate', hotspot: 'busker' });
    expect(step.state.walk).toBeNull();
    const { state, events } = run(given, lain, { type: 'activate', hotspot: 'busker' });
    expect(lines(events)).toEqual(['From bed, then.']);
    expect(state.lying).toBeDefined();
  });

  it('without a stay line, a click does nothing', () => {
    const given = lyingPub({ lie: 'stool-1' });
    const lain = lying(given);
    const step = apply(given, lain, { type: 'walk', to: { x: 300, y: 560 } });
    expect(step.state).toBe(lain);
    expect(step.events).toEqual([]);
  });

  it('gets up on a stand effect, or leaving the room', () => {
    const given = lyingPub();
    const lain = lying(given);
    const stood = apply(given, lain, { type: 'enterWorld', world: 'dream' });
    expect(stood.state.room).toBe('dream');
    expect(stood.state.lying).toBeUndefined();
    expect(stood.state.seated).toBeUndefined();
    const stand = edited({
      'rooms/pub': (room) => hotspot(room, 'bar').interactions.unshift({ verb: 'look', effects: [{ lie: 'stool-1' }, { stand: true }] }),
    });
    const { state, events } = run(stand, inPub(stand), { type: 'activate', hotspot: 'bar' });
    expect(events.filter((e) => e.type === 'sat' || e.type === 'stood')).toEqual([{ type: 'sat', seat: 'stool-1', lying: true }, { type: 'stood' }]);
    expect(state.lying).toBeUndefined();
  });
});

describe('running in a cutscene (rules)', () => {
  const moving = (run?: true) =>
    edited({
      'rooms/pub': (room) =>
        hotspot(room, 'bar').interactions.unshift({ verb: 'look', effects: [{ move: 'player', to: { x: 300, y: 560 }, ...(run && { run }) }] }),
    });
  const cueMs = (given: Content) => {
    let step = apply(given, inPub(given), { type: 'activate', hotspot: 'bar' });
    for (let i = 0; i < 2000 && !step.state.cue; i++) step = apply(given, step.state, { type: 'tick', dtMs: 100 });
    return step.state;
  };

  it('runs the player there with run, in less time than a walk', () => {
    const walked = cueMs(moving());
    const ran = cueMs(moving(true));
    expect(ran.walk?.run).toBe(true);
    expect(walked.walk?.run).toBeUndefined();
    expect(ran.cue!.ms).toBeLessThan(walked.cue!.ms);
  });

  it('refuses run on anything but the player, or not true', () => {
    const broken = (effect: Json) => {
      const copy = structuredClone(files);
      hotspot(copy['content/rooms/pub.json'] as Json, 'bar').interactions.unshift({ verb: 'look', effects: [effect] });
      return validateContent(copy);
    };
    expect(broken({ move: 'busker', to: { x: 300, y: 560 }, run: true })).toContainEqual(
      expect.objectContaining({ field: expect.stringMatching(/\.run$/), message: expect.stringMatching(/only with the player/) }),
    );
    expect(broken({ move: 'player', to: { x: 300, y: 560 }, run: 'fast' })).toContainEqual(
      expect.objectContaining({ field: expect.stringMatching(/\.run$/), message: 'must be true' }),
    );
    expect(broken({ lie: 'stool-1', allow: ['nowhere'] })).toContainEqual(
      expect.objectContaining({ field: expect.stringMatching(/\.allow\[0\]$/), message: 'must be a hotspot of the room' }),
    );
  });
});

describe("a world's press (rules)", () => {
  const pressing = edited({
    'worlds': (file) => {
      file.worlds.find((w: Json) => w.id === 'dream').press = [
        { when: [{ not: { flag: 'warned' } }], effects: [{ say: 'Not sure about this.' }, { set: 'warned', to: true }] },
      ];
    },
  });

  it('runs the first press that holds instead of going in, then goes in', () => {
    const start = inPub(pressing);
    const first = run(pressing, start, { type: 'enterWorld', world: 'dream' });
    expect(lines(first.events)).toEqual(['Not sure about this.']);
    expect(first.state.room).toBe('pub');
    const second = run(pressing, first.state, { type: 'enterWorld', world: 'dream' });
    expect(second.state.room).toBe('dream');
  });

  it('runs a press that says a line and then goes in with enterWorld, once', () => {
    const grudging = edited({
      'worlds': (file) => {
        file.worlds.find((w: Json) => w.id === 'dream').press = [
          { when: [{ not: { flag: 'warned' } }], effects: [{ say: 'Not sure about this.' }, { set: 'warned', to: true }] },
          {
            when: [{ flag: 'warned' }, { not: { flag: 'resigned' } }],
            effects: [{ say: 'Fine. But I will not like it.' }, { set: 'resigned', to: true }, { enterWorld: 'dream' }],
          },
        ];
      },
    });
    const first = run(grudging, inPub(grudging), { type: 'enterWorld', world: 'dream' });
    const second = run(grudging, first.state, { type: 'enterWorld', world: 'dream' });
    expect(lines(second.events)).toEqual(['Fine. But I will not like it.']);
    expect(second.state.room).toBe('dream');
    const back = run(grudging, second.state, { type: 'enterWorld', world: 'street' });
    expect(back.state.room).toBe('pub');
    const third = run(grudging, back.state, { type: 'enterWorld', world: 'dream' });
    expect(lines(third.events)).toEqual([]);
    expect(third.state.room).toBe('dream');
  });

  it('reads a press like a reaction, refusing an effect only hotspots may run', () => {
    const copy = structuredClone(files);
    (copy['content/worlds.json'] as Json).worlds[2].press = [{ effects: [{ talk: 'busker' }] }];
    expect(validateContent(copy)).toContainEqual(
      expect.objectContaining({ field: expect.stringMatching(/press\[0\]\.effects/), message: expect.stringMatching(/only in a hotspot/) }),
    );
  });
});
