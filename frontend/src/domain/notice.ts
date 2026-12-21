import { allHold } from './conditions';
import type { Content } from './content';
import { errandSeed } from './errand';
import type { FloorPoint } from './geometry';
import type { GameState } from './state';
import { statValue } from './stats';
import { mulberry32 } from './weeks';

/**
 * Characters noticing the player and each other (#731), as pure, seeded decisions: whom a
 * character glances at, when it greets the player it knows, which once-clip a character standing
 * idle plays and when, and the chatter of characters seated at one table. All presentation-side:
 * nothing here is saved, and every choice comes from `mulberry32` seeded by the week's seed, the
 * day and the character, never `Math.random`. Distances are in metres on the floor.
 */

/** A character glances at the player within this many metres of it. */
export const GLANCE_M = 2.5;
/** A character the player has talked to greets him the first time per visit he comes within this many metres. */
export const GREET_M = 2;
/** While a line is spoken, the characters within this many metres of its speaker glance at it. */
export const HEAR_M = 4;
/** A character standing idle with nothing to do plays a once-clip every so often: between these many ms. */
export const FIDGET_MIN_MS = 6000;
export const FIDGET_MAX_MS = 12000;
/** Seated characters this near each other (metres), with no `seatGroups` saying otherwise, sit at one table. */
export const TABLE_M = 1.6;
/** How long one beat of a table's chatter lasts, in ms. */
export const TABLE_BEAT_MIN_MS = 4000;
export const TABLE_BEAT_MAX_MS = 8000;

/** The once-clips a character standing idle plays, with their weights: `point` rarely. */
export const FIDGETS = [
  { clip: 'nod', weight: 0.34 },
  { clip: 'shrug', weight: 0.3 },
  { clip: 'listen', weight: 0.28 },
  { clip: 'point', weight: 0.08 },
] as const;
export type Fidget = (typeof FIDGETS)[number]['clip'];

/** How a character greets the player it knows. */
export const GREETINGS = ['nod', 'wave'] as const;
export type Greeting = (typeof GREETINGS)[number];

/** The clips characters at one table alternate. */
export type TableClip = 'chat' | 'laugh' | 'drink';

/**
 * The clips a character plays with its hands busy on something in front of it (#731): while one
 * plays, where it faces is the clip's, and it glances at no one until it is done.
 */
export const HANDS_CLIPS: ReadonlySet<string> = new Set([
  'use',
  'take',
  'give',
  'pickup',
  'reach_mid',
  'reach_high',
  'knock',
  'open_door',
  'strum',
  'drum',
  'keys',
  'trumpet',
  'bass',
  'tambourine',
  'bongos',
  'dance',
  'disco',
  'twist',
]);

/** Whether `clip` keeps the character's hands (and eyes) on what it does. */
export function usesHands(clip: string | null | undefined): boolean {
  return clip !== null && clip !== undefined && HANDS_CLIPS.has(clip);
}

/** The seed of one character's noticing on one day of one week (`salt` tells its uses apart). */
export function noticeSeed(weekSeed: number, day: number, character: string, salt = 0): number {
  return errandSeed(((weekSeed >>> 0) ^ Math.imul(day >>> 0, 0x9e3779b1)) >>> 0, character, salt, 0);
}

/**
 * The share of the townsfolk who turn to look at the player as he walks by (schema 1.85), 0 to 1:
 * by the stat with `notice`, his fame, none below its `from`, all at its `full`, growing in
 * between; none at all while its `when` fails (a disguise, an act where nobody knows him). With no
 * stat that has `notice`, everyone looks, as before.
 */
export function noticeShare(content: Content, state: GameState): number {
  const stat = content.stats.find((s) => s.notice !== undefined);
  if (!stat?.notice) return 1;
  const { from, full, when } = stat.notice;
  if (!allHold(content, state, when)) return 0;
  const value = statValue(content, state, stat.id);
  if (value < from) return 0;
  return Math.min(1, (value - from) / (full - from));
}

/**
 * Whether the character seeded `seed` is one of the `share` of townsfolk who notice the player:
 * each character has its own seeded place in the line, so as the share grows more of them turn to
 * look, and those who did keep doing so. A share of 0 is no one, 1 everyone.
 */
export function noticesPlayer(seed: number, share: number): boolean {
  if (share <= 0) return false;
  if (share >= 1) return true;
  return mulberry32(seed >>> 0)() < share;
}

/** Metres between two floor points in metres. */
export function apart(a: FloorPoint, b: FloorPoint): number {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

/** One character that may glance at someone, as it is this frame. */
export interface Onlooker {
  hotspot: string;
  /** Where it is, in metres. */
  at: FloorPoint;
  /**
   * Whether it may turn its head now: placed and in the room, not walking, not on a cutscene's
   * move, not on stage and not at a clip that keeps its hands busy.
   */
  free: boolean;
  /** Whom it glances at when nobody else draws its eye: the one talking at its table, if any. */
  companion?: string | null;
  /**
   * Whether the player is someone it turns to look at as he walks by (`noticesPlayer`, his fame);
   * true when left out. It still looks at him while he points at it or speaks.
   */
  noticesPlayer?: boolean;
}

/** What draws the characters' eyes this frame. */
export interface Noticed {
  /** Where the player stands, in metres; null while the player is hidden. */
  player: FloorPoint | null;
  /** The hotspot under the pointer. */
  hovered: string | null;
  /** Who is saying the line up (a speech line with `by`): the player or a character's hotspot, and where it is. */
  speaker: { who: 'player' | string; at: FloorPoint } | null;
}

/**
 * Whom the character glances at (#731): the speaker of the line up, within HEAR_M of it; else the
 * player, while he points at it, or stands within GLANCE_M and it notices him (his fame, schema
 * 1.85); else its companion at the table; else no one (null). A character that is not free glances
 * at no one.
 */
export function glanceOf(onlooker: Onlooker, noticed: Noticed): 'player' | string | null {
  if (!onlooker.free) return null;
  const { speaker, player } = noticed;
  if (speaker && speaker.who !== onlooker.hotspot && apart(onlooker.at, speaker.at) <= HEAR_M) {
    if (speaker.who !== 'player' || player !== null) return speaker.who;
  }
  if (player !== null) {
    if (noticed.hovered === onlooker.hotspot) return 'player';
    if (onlooker.noticesPlayer !== false && apart(onlooker.at, player) <= GLANCE_M) return 'player';
  }
  return onlooker.companion ?? null;
}

/** Where a character's greeting of the player stands this visit. */
export interface Greet {
  /** Whether the player has been away from it (beyond GREET_M) since it last could greet him. */
  armed: boolean;
  /** Whether it greeted him this visit: once is enough. */
  greeted: boolean;
}

/** A visit's greeting, before the player came near. */
export const FRESH_GREET: Greet = { armed: true, greeted: false };

/**
 * Steps a character's greeting (#731): the first time per visit the player comes within GREET_M
 * of a character he has talked to (`knows`), it greets him once, never during a conversation or a
 * cutscene (`busy`). Coming near while it can't greet (busy, or before he knew it, as when he
 * first talks to it) uses that approach up: it greets on a later one, after he has been away.
 */
export function stepGreet(greet: Greet, now: { near: boolean; knows: boolean; busy: boolean }): { greet: Greet; greets: boolean } {
  if (greet.greeted) return { greet, greets: false };
  if (!now.near) return { greet: greet.armed ? greet : { ...greet, armed: true }, greets: false };
  if (!greet.armed) return { greet, greets: false };
  if (now.knows && !now.busy) return { greet: { armed: false, greeted: true }, greets: true };
  return { greet: { ...greet, armed: false }, greets: false };
}

/** The greeting seeded by `seed`: a `nod` or a `wave`. */
export function greetingOf(seed: number): Greeting {
  return mulberry32(seed)() < 0.5 ? 'nod' : 'wave';
}

/** A character's clock of once-clips while it stands idle. */
export interface FidgetClock {
  readonly seed: number;
  /** How many it has played. */
  readonly beat: number;
  /** How long until the next, in ms of standing idle. */
  readonly leftMs: number;
}

/** The wait before beat `beat` of a clock seeded `seed`, FIDGET_MIN_MS to FIDGET_MAX_MS. */
function fidgetWait(seed: number, beat: number): number {
  const rng = mulberry32((seed + Math.imul(beat + 1, 0x9e3779b1)) >>> 0);
  return Math.round(FIDGET_MIN_MS + rng() * (FIDGET_MAX_MS - FIDGET_MIN_MS));
}

/** The clip of beat `beat`, by FIDGETS' weights. */
function fidgetClip(seed: number, beat: number): Fidget {
  const rng = mulberry32((seed ^ Math.imul(beat + 1, 0x85ebca6b)) >>> 0);
  let roll = rng();
  for (const { clip, weight } of FIDGETS) {
    if (roll < weight) return clip;
    roll -= weight;
  }
  return FIDGETS[0].clip;
}

/** A clock of once-clips seeded `seed`, its first in FIDGET_MIN_MS to FIDGET_MAX_MS. */
export function fidgetClock(seed: number): FidgetClock {
  return { seed: seed >>> 0, beat: 0, leftMs: fidgetWait(seed >>> 0, 0) };
}

/**
 * Steps the clock by `dtMs` (#731): only while the character stands idle (`idle`) does it run;
 * when it runs out, the character plays the clip it gives (`nod`, `shrug`, `listen` for a loop,
 * `point` rarely) and waits again, FIDGET_MIN_MS to FIDGET_MAX_MS.
 */
export function stepFidget(clock: FidgetClock, dtMs: number, idle: boolean): { clock: FidgetClock; clip: Fidget | null } {
  if (!idle) return { clock, clip: null };
  const dt = Math.max(0, dtMs);
  if (clock.leftMs > dt) return { clock: { ...clock, leftMs: clock.leftMs - dt }, clip: null };
  const clip = fidgetClip(clock.seed, clock.beat);
  const beat = clock.beat + 1;
  return { clock: { seed: clock.seed, beat, leftMs: fidgetWait(clock.seed, beat) }, clip };
}

/** A seated character, for finding who sits at one table. */
export interface Sitter {
  hotspot: string;
  seat?: string;
  /** Where it sits, in metres. */
  at: FloorPoint;
}

/**
 * The tables of the seated characters (#731): those whose seats are in one of the room's
 * `seatGroups` sit together; the rest sit together with whoever sits within `nearM` of them, or of
 * one sitting with them. Only tables of two or more, each in the order the sitters are given.
 */
export function tablesOf(sitters: readonly Sitter[], seatGroups: readonly (readonly string[])[] = [], nearM = TABLE_M): string[][] {
  const group = new Map<string, number>();
  seatGroups.forEach((seats, i) => {
    for (const seat of seats) if (!group.has(seat)) group.set(seat, i);
  });
  // Union-find over the sitters: by seat group, else by distance among those in none.
  const parent = sitters.map((_, i) => i);
  const root = (i: number): number => {
    while (parent[i] !== i) i = parent[i] = parent[parent[i]!]!;
    return i;
  };
  const join = (a: number, b: number) => {
    const [ra, rb] = [root(a), root(b)];
    if (ra !== rb) parent[Math.max(ra, rb)] = Math.min(ra, rb);
  };
  const groupOf = (s: Sitter) => (s.seat !== undefined ? group.get(s.seat) : undefined);
  for (let i = 0; i < sitters.length; i++) {
    for (let j = i + 1; j < sitters.length; j++) {
      const [a, b] = [sitters[i]!, sitters[j]!];
      const [ga, gb] = [groupOf(a), groupOf(b)];
      if (ga !== undefined || gb !== undefined) {
        if (ga === gb) join(i, j);
      } else if (apart(a.at, b.at) <= nearM) join(i, j);
    }
  }
  const tables = new Map<number, string[]>();
  sitters.forEach((s, i) => {
    const r = root(i);
    tables.set(r, [...(tables.get(r) ?? []), s.hotspot]);
  });
  return [...tables.values()].filter((t) => t.length >= 2);
}

/** What a table's chatter does in a beat: a member plays a clip (`idle`: back to how it sits), or looks at another. */
export type TableAction =
  | { type: 'clip'; hotspot: string; clip: TableClip | 'idle' }
  | { type: 'look'; hotspot: string; toward: string };

/** The chatter of one table: who talks, and when the next beat is. */
export interface TableChat {
  readonly members: readonly string[];
  readonly seed: number;
  readonly beat: number;
  /** Index in `members` of who talked last beat, -1 before the first. */
  readonly speaker: number;
  readonly leftMs: number;
}

/** A table's chatter seeded `seed`, its first beat within the first two seconds. */
export function tableChat(members: readonly string[], seed: number): TableChat {
  return { members: [...members], seed: seed >>> 0, beat: 0, speaker: -1, leftMs: Math.round(mulberry32(seed >>> 0)() * 2000) };
}

/**
 * Steps a table's chatter by `dtMs` (#731): each beat (TABLE_BEAT_MIN_MS to TABLE_BEAT_MAX_MS)
 * another member talks (`chat`) to one of the others, or the two `laugh`; the rest now and then
 * `drink`, else sit as they sit (`idle`). The talker looks at whom it talks to, and the rest look at
 * the talker. Seeded and deterministic.
 */
export function stepTableChat(chat: TableChat, dtMs: number): { chat: TableChat; actions: TableAction[] } {
  const n = chat.members.length;
  if (n < 2) return { chat, actions: [] };
  const dt = Math.max(0, dtMs);
  if (chat.leftMs > dt) return { chat: { ...chat, leftMs: chat.leftMs - dt }, actions: [] };
  const rng = mulberry32((chat.seed + Math.imul(chat.beat + 1, 0x9e3779b1)) >>> 0);
  let speaker = Math.floor(rng() * n);
  if (speaker === chat.speaker) speaker = (speaker + 1) % n;
  const listener = (speaker + 1 + Math.floor(rng() * (n - 1))) % n;
  const laugh = chat.beat > 0 && rng() < 0.25;
  const actions: TableAction[] = [];
  chat.members.forEach((hotspot, i) => {
    let clip: TableClip | 'idle';
    if (i === speaker) clip = laugh ? 'laugh' : 'chat';
    else if (i === listener && laugh) clip = 'laugh';
    else clip = rng() < 0.3 ? 'drink' : 'idle';
    actions.push({ type: 'clip', hotspot, clip });
    actions.push({ type: 'look', hotspot, toward: chat.members[i === speaker ? listener : speaker]! });
  });
  const leftMs = Math.round(TABLE_BEAT_MIN_MS + rng() * (TABLE_BEAT_MAX_MS - TABLE_BEAT_MIN_MS));
  return { chat: { members: chat.members, seed: chat.seed, beat: chat.beat + 1, speaker, leftMs }, actions };
}
