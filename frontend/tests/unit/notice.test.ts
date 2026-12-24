import { describe, expect, it } from 'vitest';
import {
  FIDGET_MAX_MS,
  FIDGET_MIN_MS,
  type FidgetClock,
  fidgetClock,
  FIDGETS,
  FRESH_GREET,
  GLANCE_M,
  glanceOf,
  type Greet,
  GREETINGS,
  greetingOf,
  HEAR_M,
  noticeSeed,
  noticesPlayer,
  type Onlooker,
  stepFidget,
  stepGreet,
  stepTableChat,
  TABLE_BEAT_MAX_MS,
  type TableChat,
  tableChat,
  tablesOf,
  usesHands,
} from '../../src/domain';

// Issue #731: NPCs notice the player. They glance at him when he is near or points at them, greet
// him once a visit when they know him, fidget instead of standing frozen, chatter at their tables
// and look at whoever is talking. All seeded, never Math.random.

const at = (x: number, y: number) => ({ x, y });
const onlooker = (over: Partial<Onlooker> = {}): Onlooker => ({ hotspot: 'goat', at: at(0, 0), free: true, ...over });

describe('who a character glances at (domain)', () => {
  it('does not turn to the player walking by when he is not famous to it, but does when he points at it', () => {
    expect(glanceOf(onlooker({ noticesPlayer: false }), { player: at(0.5, 0), hovered: null, speaker: null })).toBeNull();
    expect(glanceOf(onlooker({ noticesPlayer: false }), { player: at(0.5, 0), hovered: 'goat', speaker: null })).toBe('player');
  });

  it('a share of the townsfolk notice him: none at 0, all at 1, the same ones and more as it grows', () => {
    const seeds = Array.from({ length: 200 }, (_, i) => noticeSeed(7, 0, `c${i}`, 4));
    const at = (share: number) => seeds.filter((seed) => noticesPlayer(seed, share));
    expect(at(0)).toEqual([]);
    expect(at(1)).toHaveLength(200);
    const half = at(0.5);
    expect(half.length).toBeGreaterThan(70);
    expect(half.length).toBeLessThan(130);
    for (const seed of at(0.25)) expect(half).toContain(seed);
  });

  it('glances at the player within GLANCE_M, and at no one beyond it', () => {
    expect(glanceOf(onlooker(), { player: at(GLANCE_M - 0.1, 0), hovered: null, speaker: null })).toBe('player');
    expect(glanceOf(onlooker(), { player: at(GLANCE_M + 0.1, 0), hovered: null, speaker: null })).toBeNull();
  });

  it('glances at the player pointing at it from anywhere in the room', () => {
    expect(glanceOf(onlooker(), { player: at(9, 0), hovered: 'goat', speaker: null })).toBe('player');
    expect(glanceOf(onlooker(), { player: at(9, 0), hovered: 'leek', speaker: null })).toBeNull();
  });

  it('glances at no one while it is not free: walking, on a cutscene move, on stage or with its hands busy', () => {
    expect(glanceOf(onlooker({ free: false }), { player: at(0.5, 0), hovered: 'goat', speaker: null })).toBeNull();
  });

  it('turns to the speaker of the line up within HEAR_M, over the player near it', () => {
    const speaker = { who: 'leek', at: at(HEAR_M - 0.5, 0) };
    expect(glanceOf(onlooker(), { player: at(1, 0), hovered: null, speaker })).toBe('leek');
    const far = { who: 'leek', at: at(HEAR_M + 0.5, 0) };
    expect(glanceOf(onlooker(), { player: at(1, 0), hovered: null, speaker: far })).toBe('player');
    // Its own line: it looks at the player near it, not at itself.
    expect(glanceOf(onlooker(), { player: at(1, 0), hovered: null, speaker: { who: 'goat', at: at(0, 0) } })).toBe('player');
  });

  it('with nothing else to look at, looks at its companion at the table', () => {
    expect(glanceOf(onlooker({ companion: 'leek' }), { player: null, hovered: null, speaker: null })).toBe('leek');
    expect(glanceOf(onlooker({ companion: 'leek' }), { player: at(1, 0), hovered: null, speaker: null })).toBe('player');
  });

  it('keeps its eyes on clips that use its hands, not on gestures', () => {
    for (const clip of ['use', 'take', 'strum', 'pickup']) expect(usesHands(clip)).toBe(true);
    for (const clip of ['idle', 'nod', 'lean', 'listen', null, undefined]) expect(usesHands(clip)).toBe(false);
  });
});

describe('greeting the player it knows (domain)', () => {
  /** Steps a greeting through `steps`, returning how many times it greeted. */
  function walk(steps: { near: boolean; knows?: boolean; busy?: boolean }[], start: Greet = FRESH_GREET): number {
    let greet = start;
    let greets = 0;
    for (const s of steps) {
      const step = stepGreet(greet, { near: s.near, knows: s.knows ?? true, busy: s.busy ?? false });
      greet = step.greet;
      if (step.greets) greets++;
    }
    return greets;
  }

  it('greets him once a visit, the first time he comes within GREET_M', () => {
    expect(walk([{ near: false }, { near: true }, { near: true }, { near: false }, { near: true }])).toBe(1);
  });

  it('never greets a stranger', () => {
    expect(walk([{ near: true, knows: false }, { near: false, knows: false }, { near: true, knows: false }])).toBe(0);
  });

  it('does not greet while he is first talking to it, only on a later approach', () => {
    // Near while a stranger, then talked to (now known) while still near: no greeting yet.
    expect(walk([{ near: true, knows: false }, { near: true, knows: true }])).toBe(0);
    expect(walk([{ near: true, knows: false }, { near: true, knows: true }, { near: false }, { near: true }])).toBe(1);
  });

  it('never greets during a conversation or cutscene; that approach is used up', () => {
    expect(walk([{ near: true, busy: true }, { near: true }])).toBe(0);
    expect(walk([{ near: true, busy: true }, { near: false }, { near: true }])).toBe(1);
  });

  it('picks a nod or a wave by its seed, the same each time', () => {
    const picks = new Set<string>();
    for (let s = 0; s < 64; s++) {
      const seed = noticeSeed(1234, 3, `who-${s}`, 1);
      expect(greetingOf(seed)).toBe(greetingOf(seed));
      picks.add(greetingOf(seed));
    }
    expect([...picks].sort()).toEqual([...GREETINGS].sort());
  });

  it('seeds differ by week, day and character', () => {
    const base = noticeSeed(1, 1, 'goat');
    expect(noticeSeed(1, 1, 'goat')).toBe(base);
    expect(noticeSeed(2, 1, 'goat')).not.toBe(base);
    expect(noticeSeed(1, 2, 'goat')).not.toBe(base);
    expect(noticeSeed(1, 1, 'leek')).not.toBe(base);
  });
});

describe('no frozen idles (domain)', () => {
  /** The clips a clock plays and when, over `totalMs` in `dt` steps while idle. */
  function run(clock: FidgetClock, totalMs: number, dt = 100): { at: number; clip: string }[] {
    const out: { at: number; clip: string }[] = [];
    let c = clock;
    for (let t = dt; t <= totalMs; t += dt) {
      const step = stepFidget(c, dt, true);
      c = step.clock;
      if (step.clip) out.push({ at: t, clip: step.clip });
    }
    return out;
  }

  it('plays a once-clip every FIDGET_MIN_MS to FIDGET_MAX_MS while it stands idle', () => {
    const played = run(fidgetClock(noticeSeed(7, 1, 'bartender', 2)), 120_000);
    expect(played.length).toBeGreaterThanOrEqual(Math.floor(120_000 / FIDGET_MAX_MS));
    expect(played.length).toBeLessThanOrEqual(Math.ceil(120_000 / FIDGET_MIN_MS));
    let last = 0;
    for (const { at: t } of played) {
      expect(t - last).toBeGreaterThanOrEqual(FIDGET_MIN_MS);
      expect(t - last).toBeLessThanOrEqual(FIDGET_MAX_MS + 100);
      last = t;
    }
  });

  it('only plays clips that fit standing still, and is seeded: the same clock plays the same', () => {
    const seed = noticeSeed(7, 1, 'bartender', 2);
    const played = run(fidgetClock(seed), 600_000);
    const allowed = new Set<string>(FIDGETS.map((f) => f.clip));
    for (const { clip } of played) expect(allowed.has(clip)).toBe(true);
    expect(run(fidgetClock(seed), 600_000)).toEqual(played);
    // `point` only rarely.
    const points = played.filter((p) => p.clip === 'point').length;
    expect(points).toBeLessThan(played.length / 4);
  });

  it('holds its clock while the character is not idle', () => {
    const clock = fidgetClock(42);
    const held = stepFidget(clock, 60_000, false);
    expect(held.clip).toBeNull();
    expect(held.clock).toEqual(clock);
  });
});

describe('table chatter (domain)', () => {
  it('seats the sitters of one seat group, or near each other, at one table, and no lone sitters', () => {
    const tables = tablesOf(
      [
        { hotspot: 'a', seat: 's1', at: at(0, 0) },
        { hotspot: 'b', seat: 's9', at: at(5, 0) },
        { hotspot: 'c', at: at(10, 0) },
        { hotspot: 'd', at: at(11, 0) },
        { hotspot: 'e', at: at(20, 0) },
        // Near a, but in no group with it while a's seat is in one.
        { hotspot: 'f', seat: 's2', at: at(0.5, 0) },
      ],
      [['s1', 's9'], ['s2']],
    );
    expect(tables).toEqual([
      ['a', 'b'],
      ['c', 'd'],
    ]);
  });

  it('every beat one member talks to another, and the rest look at the talker; seeded', () => {
    let chat: TableChat = tableChat(['a', 'b', 'c'], 99);
    const beats: ReturnType<typeof stepTableChat>['actions'][] = [];
    for (let t = 0; t < 60_000; t += 100) {
      const step = stepTableChat(chat, 100);
      chat = step.chat;
      if (step.actions.length > 0) beats.push(step.actions);
    }
    expect(beats.length).toBeGreaterThanOrEqual(Math.floor(60_000 / TABLE_BEAT_MAX_MS));
    let lastSpeaker: string | null = null;
    for (const actions of beats) {
      const clips = actions.filter((a) => a.type === 'clip');
      const looks = actions.filter((a) => a.type === 'look');
      expect(clips).toHaveLength(3);
      expect(looks).toHaveLength(3);
      // The talker is the one everyone else looks at, and it chats or laughs.
      const towards = looks.flatMap((a) => (a.type === 'look' ? [a.toward] : []));
      const talker = ['a', 'b', 'c'].find((m) => towards.filter((t) => t === m).length === 2)!;
      expect(talker).toBeDefined();
      expect(clips).toContainEqual({ type: 'clip', hotspot: talker, clip: expect.stringMatching(/^(chat|laugh)$/) });
      // Nobody looks at itself, and the talker changes each beat.
      for (const look of looks) if (look.type === 'look') expect(look.toward).not.toBe(look.hotspot);
      expect(talker).not.toBe(lastSpeaker);
      lastSpeaker = talker;
    }
    const again: TableChat = tableChat(['a', 'b', 'c'], 99);
    expect(stepTableChat(again, 10_000)).toEqual(stepTableChat(tableChat(['a', 'b', 'c'], 99), 10_000));
  });
});
