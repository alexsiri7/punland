import { describe, expect, it } from 'vitest';
import { notice } from '../../src/app/notice';
import { patrols } from '../../src/app/patrol';
import { GameSession } from '../../src/app/session';
import { loadContent } from '../../src/content';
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
  GREET_M,
  GREETINGS,
  greetingOf,
  HEAR_M,
  newGame,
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
import { FakeRenderer } from './fakes/renderer';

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

describe('noticing in the pub (app)', () => {
  const content = loadContent();
  const goat = content.rooms.pub!.hotspots.find((h) => h.id === 'regular-goat')!;
  const goatAt = (goat.target as { at: { x: number; y: number } }).at;

  function start(
    over: { at?: { x: number; y: number }; talked?: string[]; still?: boolean; followers?: number; act?: string; worn?: string[]; partner?: string } = {},
  ) {
    const game = newGame(content);
    const state = {
      ...game,
      // Famous by default: everyone turns to look at him (schema 1.85).
      stats: { ...game.stats, followers: over.followers ?? 1000 },
      ...(over.act !== undefined && { act: over.act }),
      ...(over.worn !== undefined && { worn: over.worn }),
      room: 'pub',
      at: over.at ?? at(-5, -0.5),
      cue: null,
      hidden: false,
      met: Object.fromEntries((over.talked ?? []).map((c) => [c, { how: 'talked' as const, room: 'pub' }])),
    };
    const session = new GameSession(content, state, { save: async () => {} });
    const renderer = new FakeRenderer();
    const rounds = patrols(session, renderer);
    const noticing = notice(session, renderer, rounds, () => over.still ?? false, () => over.partner ?? null);
    rounds.shown();
    noticing.shown();
    const frames = (ms: number, each = 100) => {
      for (let t = 0; t < ms; t += each) {
        rounds.frame(each);
        noticing.frame(each);
      }
    };
    const moveTo = (to: { x: number; y: number }) => {
      (session as unknown as { current: { at: { x: number; y: number } } }).current = { ...session.state, at: to };
    };
    return { session, renderer, frames, moveTo, noticing };
  }

  const glances = (r: FakeRenderer, who: string) => r.calls.flatMap((c) => (c.method === 'glance' && c.hotspot === who ? [c.toward] : []));
  const gestures = (r: FakeRenderer, who: string) => r.calls.flatMap((c) => (c.method === 'gesture' && c.who === who ? [c.clip] : []));

  it('a regular at the bar turns its head to the player walking up, and back as he walks away', () => {
    const { renderer, frames, moveTo } = start();
    frames(200);
    expect(glances(renderer, 'regular-goat')).not.toContain('player');
    moveTo({ x: goatAt.x, y: goatAt.y + 1 });
    frames(200);
    expect(glances(renderer, 'regular-goat').at(-1)).toBe('player');
    moveTo(at(-5, -0.5));
    frames(200);
    expect(glances(renderer, 'regular-goat').at(-1)).not.toBe('player');
  });

  // Schema 1.85: the townsfolk turn to look at him as he walks by only as he gets famous.
  const lookers = (over: Parameters<typeof start>[0]) => {
    const { renderer, frames, moveTo } = start(over);
    const regulars = content.rooms.pub!.hotspots.filter((h) => h.id.startsWith('regular-'));
    let looked = 0;
    for (const h of regulars) {
      const { at: spot } = h.target as { at: { x: number; y: number } };
      moveTo({ x: spot.x, y: spot.y + 1 });
      frames(200);
      if (glances(renderer, h.id).at(-1) === 'player') looked++;
      moveTo(at(-5, -0.5));
      frames(200);
    }
    return looked;
  };

  it('nobody turns to look at the player walking by before he is known', () => {
    expect(lookers({ followers: 0 })).toBe(0);
  });

  it('once he is famous, the townsfolk turn to look at him walking by', () => {
    expect(lookers({ followers: 1000 })).toBeGreaterThan(0);
  });

  it('nobody turns to look at him in Act 3, or in his disguise, however famous', () => {
    expect(lookers({ act: '3' })).toBe(0);
    expect(lookers({ worn: ['incognito-glasses'] })).toBe(0);
  });

  it('one he is not famous to still looks at him while he points at it', () => {
    const { renderer, frames, noticing } = start({ followers: 0 });
    noticing.hovered('regular-goat');
    frames(200);
    expect(glances(renderer, 'regular-goat').at(-1)).toBe('player');
  });

  it('one the player has lines with looks at him, not at its companion or at who speaks nearby', () => {
    // Playtest (2026-12-27): "characters not looking at each other in chats".
    const crows = content.rooms.pub!.hotspots.filter((h) => /-crow$/.test(h.id)).map((h) => h.id);
    expect(crows.length).toBeGreaterThan(1);
    for (const partner of crows) {
      const { renderer, frames } = start({ followers: 0, partner });
      frames(5000);
      expect(new Set(glances(renderer, partner).filter((toward) => toward !== null))).toEqual(new Set(['player']));
    }
  });

  it('a character he has talked to greets him once, with a nod or a wave, as he comes up', () => {
    const { renderer, frames, moveTo } = start({ talked: ['pub-regular-goat'] });
    frames(200);
    expect(gestures(renderer, 'regular-goat')).toEqual([]);
    moveTo({ x: goatAt.x, y: goatAt.y + GREET_M - 0.5 });
    frames(500);
    const greeted = gestures(renderer, 'regular-goat');
    expect(greeted).toHaveLength(1);
    expect(GREETINGS).toContain(greeted[0]);
    // Away and back again in the same visit: no second greeting.
    moveTo(at(-5, -0.5));
    frames(200);
    moveTo({ x: goatAt.x, y: goatAt.y + 1 });
    frames(500);
    expect(gestures(renderer, 'regular-goat')).toHaveLength(1);
  });

  it('a stranger does not greet him', () => {
    const { renderer, frames, moveTo } = start();
    moveTo({ x: goatAt.x, y: goatAt.y + 1 });
    frames(500);
    expect(gestures(renderer, 'regular-goat')).toEqual([]);
  });

  it('a standing character with nothing to do does not stand frozen in idle', () => {
    const { renderer, frames } = start();
    // Melonia comes and goes: long enough for a few of her stays.
    frames(FIDGET_MAX_MS * 12);
    const played = gestures(renderer, 'melonia');
    expect(played.length).toBeGreaterThanOrEqual(2);
    for (const clip of played) expect(FIDGETS.map((f) => f.clip as string)).toContain(clip);
  });

  it('the bartender serves bar patrons and still fidgets while idle between orders', () => {
    const { renderer, frames } = start();
    frames(FIDGET_MAX_MS * 3);
    const played = gestures(renderer, 'bartender');
    const fidgetSet = new Set<string>(FIDGETS.map((f) => f.clip));
    expect(played).toContain('give');
    expect(played.filter((c) => fidgetSet.has(c)).length).toBeGreaterThanOrEqual(1);
  });

  it('paired seated diners in the pub chat, glance at each other, and match their table props', () => {
    const { renderer, frames } = start();
    // Run long enough for both bartender (bar stools) and Dolly (floor tables) to deliver orders.
    frames(240_000);
    const clipsOf = (who: string) =>
      renderer.calls.flatMap((c) => (c.method === 'play' && c.who === who ? [c.clip] : []));
    const goatClips = clipsOf('regular-goat');
    const leekClips = clipsOf('regular-leek');
    expect([...goatClips, ...leekClips].some((c) => c === 'chat' || c === 'laugh')).toBe(true);
    // They look at each other as companions at the bar.
    expect(glances(renderer, 'regular-goat')).toContain('regular-leek');
    expect(glances(renderer, 'regular-leek')).toContain('regular-goat');
    // Left banquette group (badger + fox): Foxy Chipps orders plate-of-chips, so eats when served.
    const foxClips = clipsOf('regular-fox');
    expect(foxClips.some((c) => c === 'chat' || c === 'laugh')).toBe(true);
    expect(foxClips).toContain('eat');
  });

  it('a lone seated patron fidgets gently while waiting for service instead of sitting frozen', () => {
    const { renderer, frames } = start();
    // Frank Sinatrout sits alone at high1_1; while waiting for Dolly to reach him he fidgets softly.
    frames(FIDGET_MAX_MS * 2);
    const played = gestures(renderer, 'frank-sinatrout');
    expect(played.length).toBeGreaterThanOrEqual(1);
    for (const clip of played) expect(['nod', 'shrug', 'listen']).toContain(clip);
  });

  it('with reduced motion, it only glances: no greetings, fidgets or table chatter', () => {
    const { renderer, frames, moveTo } = start({ talked: ['pub-regular-goat'], still: true });
    moveTo({ x: goatAt.x, y: goatAt.y + 1 });
    frames(FIDGET_MAX_MS * 2);
    expect(glances(renderer, 'regular-goat')).toContain('player');
    // None of its own once-clips (a round's own stop clips are app/patrol.ts's, as before).
    const noticed = new Set<string>([...GREETINGS, ...FIDGETS.map((f) => f.clip)]);
    expect(renderer.calls.filter((c) => c.method === 'gesture' && noticed.has(c.clip))).toEqual([]);
    // A customer drinking what it ordered is table service's (app/patrol.ts), not noticing.
    const customers = new Set<string>(content.rooms.pub!.hotspots.flatMap((h) => ('orders' in h.target && h.target.orders?.length ? [h.id] : [])));
    const chatter = renderer.calls.flatMap((c) => (c.method === 'play' && (c.clip === 'chat' || c.clip === 'laugh' || c.clip === 'drink') ? [c] : []));
    expect(chatter.filter((c) => !(c.clip === 'drink' && customers.has(c.who)))).toEqual([]);
  });
});
