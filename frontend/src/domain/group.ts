import type { Facing, Gesture, Hotspot, HotspotId, Room, SeatId } from './content';
import { errandSeed } from './errand';
import type { FloorPoint } from './geometry';
import type { VisitPhase } from './visit';
import type { WalkSpace } from './walkspace';
import { mulberry32 } from './weeks';

/**
 * Pure group-visit logic (schema 1.60, #583): resolving `visit.with` companions in a room,
 * claiming adjacent seats from `Room.seatGroups` / `seats` pools, bar half-turn angles, and
 * deterministic idle chatter (`chat`, talk gestures, `laugh`) with zero AI calls.
 */

/** Stagger between group members stepping through the door so they arrive together without overlapping. */
export const GROUP_STAGGER_MS = 500;

/** Minimum and maximum duration of each chatter beat in ms. */
export const CHAT_TURN_MIN_MS = 2600;
export const CHAT_TURN_MAX_MS = 4600;

/** Probability of a `laugh` beat during group idle chatter (deterministic via `mulberry32`). */
export const GROUP_LAUGH_CHANCE = 0.28;

/** Upper-body talk gestures mixed into group idle chatter. */
export const GROUP_TALK_GESTURES: readonly Gesture[] = ['nod', 'shrug', 'point', 'headshake'];

/** Maps each currently claimed `SeatId` to the hotspot id holding it. */
export type SeatClaims = Readonly<Record<SeatId, string>>;

/** An empty seat-claims table. */
export function emptySeatClaims(): SeatClaims {
  return {};
}

/**
 * Resolves the ordered hotspot ids of a `visit.with` group starting from `leaderHotspotId`:
 * `[leader, ...companions]`. Returns `[leader]` if the leader has no `visit.with`.
 */
export function visitGroupMembers(room: Room, leaderHotspotId: string): HotspotId[] {
  const leader = room.hotspots.find((h) => h.id === leaderHotspotId);
  if (!leader || !('entity' in leader.target) || !leader.target.visit?.with?.length) {
    return leader ? [leader.id] : [];
  }
  const members: HotspotId[] = [leader.id];
  const used = new Set<string>([leader.id]);
  for (const charId of leader.target.visit.with) {
    const match = room.hotspots.find(
      (h) => !used.has(h.id) && 'entity' in h.target && h.target.entity === charId,
    );
    if (match) {
      members.push(match.id);
      used.add(match.id);
    }
  }
  return members;
}

/**
 * If `hotspot` is a companion listed in another hotspot's `visit.with` in `room`, returns that
 * leader's hotspot; otherwise `undefined`.
 */
export function visitGroupLeader(room: Room, hotspot: Hotspot): Hotspot | undefined {
  if (!('entity' in hotspot.target)) return undefined;
  const charId = hotspot.target.entity;
  return room.hotspots.find(
    (h) => h.id !== hotspot.id && 'entity' in h.target && h.target.visit?.with?.includes(charId as never),
  );
}

/**
 * Whether `hotspot` comes and goes with a visit — either via its own `visit` or as a companion
 * in another hotspot's `visit.with` group.
 */
export function isVisitingHotspot(room: Room, hotspot: Hotspot): boolean {
  if (!('entity' in hotspot.target)) return false;
  if (hotspot.target.visit !== undefined) return true;
  return visitGroupLeader(room, hotspot) !== undefined;
}

/**
 * Claims one unclaimed seat from `candidates` for `hotspotId`, deterministically seeded by `seed`.
 * Returns `seat: null` when every candidate is already claimed by someone else.
 */
export function claimSeat(
  claims: SeatClaims,
  candidates: readonly SeatId[],
  hotspotId: string,
  seed: number,
): { claims: SeatClaims; seat: SeatId | null } {
  const free = candidates.filter((s) => !Object.hasOwn(claims, s) || claims[s] === hotspotId);
  if (free.length === 0) return { claims, seat: null };
  const rng = mulberry32(seed);
  const chosen = free[Math.floor(rng() * free.length)]!;
  return { claims: { ...claims, [chosen]: hotspotId }, seat: chosen };
}

/**
 * Claims `memberIds.length` adjacent unclaimed seats for a group, preferring contiguous slices of
 * `seatGroups`, then contiguous slices of `fallbackPool`. Deterministically seeded by `seed`.
 */
export function claimGroupSeats(
  claims: SeatClaims,
  memberIds: readonly string[],
  seatGroups: readonly (readonly SeatId[])[] | undefined,
  fallbackPool: readonly SeatId[] | undefined,
  seed: number,
): { claims: SeatClaims; seats: Readonly<Record<string, SeatId>> | null } {
  const n = memberIds.length;
  if (n === 0) return { claims, seats: {} };
  const groupSet = new Set(memberIds);
  const isFree = (s: SeatId) => !Object.hasOwn(claims, s) || groupSet.has(claims[s]!);

  const slices: SeatId[][] = [];
  const collect = (lists: readonly (readonly SeatId[])[]) => {
    for (const group of lists) {
      if (group.length < n) continue;
      for (let start = 0; start <= group.length - n; start++) {
        const slice = group.slice(start, start + n);
        if (slice.every(isFree)) slices.push(slice);
      }
    }
  };
  if (seatGroups && seatGroups.length > 0) collect(seatGroups);
  if (slices.length === 0 && fallbackPool && fallbackPool.length >= n) collect([fallbackPool]);
  if (slices.length === 0) return { claims, seats: null };

  const rng = mulberry32(seed);
  const chosen = slices[Math.floor(rng() * slices.length)]!;
  const nextClaims: Record<string, string> = { ...claims };
  const seats: Record<string, SeatId> = {};
  for (let i = 0; i < n; i++) {
    nextClaims[chosen[i]!] = memberIds[i]!;
    seats[memberIds[i]!] = chosen[i]!;
  }
  return { claims: nextClaims, seats };
}

/** Releases all seat claims held by any hotspot in `hotspotIds`. */
export function releaseSeats(claims: SeatClaims, hotspotIds: readonly string[]): SeatClaims {
  const drop = new Set(hotspotIds);
  let mutated = false;
  const next: Record<string, string> = {};
  for (const [seat, holder] of Object.entries(claims)) {
    if (drop.has(holder)) mutated = true;
    else next[seat] = holder;
  }
  return mutated ? next : claims;
}

/** Shortest signed angle from `from` to `to` in (-pi, pi]. */
function angleDelta(from: number, to: number): number {
  let d = (to - from) % (Math.PI * 2);
  if (d > Math.PI) d -= Math.PI * 2;
  if (d <= -Math.PI) d += Math.PI * 2;
  return d;
}

/**
 * Computes a half-turn yaw (radians about +Y, 0 = camera, pi = back of room) for a character
 * leaning at the bar next to a companion: halfway between their bar-facing angle and the angle
 * toward their companion, so they stay angled toward the bar while turned half to each other.
 */
export function halfTurnYaw(
  memberAt: FloorPoint,
  neighbourAt: FloorPoint,
  homeFaces: Facing | undefined,
  ground: WalkSpace,
  walk: WalkSpace,
): number {
  const m = ground.from(memberAt);
  const n = ground.from(neighbourAt);
  const toNeighbour = Math.atan2(n.x - m.x, n.y - m.y);
  let baseYaw = Math.PI; // default: facing the bar at the back of the room (-Z)
  if (homeFaces === 'camera') {
    baseYaw = 0;
  } else if (homeFaces !== undefined) {
    const f = ground.from(walk.to(homeFaces));
    if (Math.hypot(f.x - m.x, f.y - m.y) > 1e-6) {
      baseYaw = Math.atan2(f.x - m.x, f.y - m.y);
    }
  }
  const raw = baseYaw + angleDelta(baseYaw, toNeighbour) * 0.5;
  return angleDelta(0, raw);
}

/** One presentation action emitted by the group idle-chatter scheduler (no AI calls). */
export type GroupChatAction =
  | { type: 'face'; hotspot: string; toward: string }
  | { type: 'clip'; hotspot: string; clip: 'chat' | 'laugh' }
  | { type: 'gesture'; hotspot: string; clip: Gesture };

/** Pure state of a group's idle chatter while settled at a table or bar. */
export interface GroupChat {
  readonly members: readonly string[];
  /** Deterministic PRNG state (seed for the next beat, derived purely with `mulberry32`). */
  readonly seed: number;
  /** Number of chatter beats played so far. */
  readonly beat: number;
  /** Index in `members` of the current speaker. */
  readonly speaker: number;
  /** Time remaining (ms) until the next chatter beat. */
  readonly nextInMs: number;
}

/** Creates an idle-chatter schedule for `members` (runs immediately on the first step). */
export function createGroupChat(members: readonly string[], seed: number): GroupChat {
  return {
    members: [...members],
    seed: seed >>> 0,
    beat: 0,
    speaker: -1,
    nextInMs: 0,
  };
}

/**
 * Advances a settled group's idle chatter by `dtMs`: picks a speaker and companion, turns them
 * toward each other, plays `chat` + talk gestures (`nod`/`shrug`/`point`/`headshake`), and mixes
 * in a `laugh` now and then — completely deterministic, zero AI calls.
 */
export function stepGroupChat(
  chat: GroupChat,
  dtMs: number,
): { chat: GroupChat; actions: readonly GroupChatAction[] } {
  if (chat.members.length < 2) return { chat, actions: [] };
  const dt = Math.max(0, dtMs);
  if (chat.nextInMs > dt) {
    return { chat: { ...chat, nextInMs: chat.nextInMs - dt }, actions: [] };
  }

  const rng = mulberry32((chat.seed + Math.imul(chat.beat + 1, 0x9e3779b1)) >>> 0);
  const n = chat.members.length;
  let speaker = Math.floor(rng() * n);
  if (speaker === chat.speaker) speaker = (speaker + 1) % n;
  const listener = (speaker + 1 + Math.floor(rng() * (n - 1))) % n;
  const speakerId = chat.members[speaker]!;
  const listenerId = chat.members[listener]!;

  // Guarantee a laugh now and then: either by roll or every 4th beat if none happened recently.
  const isLaugh = chat.beat > 0 && (rng() < GROUP_LAUGH_CHANCE || chat.beat % 4 === 3);
  const gesture = GROUP_TALK_GESTURES[Math.floor(rng() * GROUP_TALK_GESTURES.length)]!;
  const durationMs = Math.round(CHAT_TURN_MIN_MS + rng() * (CHAT_TURN_MAX_MS - CHAT_TURN_MIN_MS));

  const actions: GroupChatAction[] = [];
  // Every member turns to face the conversation (speaker faces listener; others face speaker).
  for (let i = 0; i < n; i++) {
    const id = chat.members[i]!;
    actions.push({ type: 'face', hotspot: id, toward: i === speaker ? listenerId : speakerId });
  }
  if (isLaugh) {
    actions.push({ type: 'clip', hotspot: speakerId, clip: 'laugh' });
    actions.push({ type: 'clip', hotspot: listenerId, clip: 'laugh' });
  } else {
    actions.push({ type: 'clip', hotspot: speakerId, clip: 'chat' });
    actions.push({ type: 'gesture', hotspot: speakerId, clip: gesture });
    // Listener nods back occasionally while listening.
    if (rng() < 0.6) actions.push({ type: 'gesture', hotspot: listenerId, clip: 'nod' });
  }

  return {
    chat: {
      members: chat.members,
      seed: chat.seed,
      beat: chat.beat + 1,
      speaker,
      nextInMs: durationMs,
    },
    actions,
  };
}

/** Pure state of a `visit.with` group's visits: its members come, stay and leave together (#583). */
export interface GroupVisit {
  readonly phase: VisitPhase;
  /** Away or here: how long the group still stays so, in ms. */
  readonly left: number;
  readonly stayMs: number;
  readonly awayMs: number;
  /** Incremented each time the group sets off in, for deterministic per-visit seeding. */
  readonly visitIndex: number;
  /** Its idle chatter while it is here. */
  readonly chat: GroupChat | null;
  /** Coming: the clock time each member steps in. */
  readonly releaseAt: Readonly<Record<string, number>>;
}

/** What a group's visit has its driver do, in order. */
export type GroupVisitAction =
  /** The group sets off in: claim its seats, before anyone is released. */
  | { readonly type: 'claimSeats' }
  /** A member steps in at the door. */
  | { readonly type: 'release'; readonly hotspot: string }
  /** Everyone is in: turn them to each other. */
  | { readonly type: 'settle' }
  | GroupChatAction
  /** The stay is over: everyone stands up and sets off out. */
  | { readonly type: 'leave' };

/** The group as its driver finds it this frame, once its walkers have walked. */
export interface GroupVisitInput {
  readonly leader: string;
  /** The members in the room, leader first, each with where it is in its own visit. */
  readonly members: readonly { readonly hotspot: string; readonly phase: VisitPhase }[];
  /** Whether any member is kept where it is, by the player or a talk of its own: that holds a group that is here. */
  readonly held: boolean;
  /** The patrol clock, `dtMs` already added. */
  readonly clock: number;
  /** The day's base seed, for the idle chatter (`errandSeed`). */
  readonly seed: number;
}

/**
 * A group's visit `dtMs` later: away, it sets off in once its time away is over, its members
 * GROUP_STAGGER_MS apart, the first at once; coming, it is here once every member is; here, it
 * chats and stays until its stay is over, all of which waits while a member is held; going, it is
 * away once every member is. Call it after the frame's walking, so the last arrival counts at once.
 */
export function stepGroupVisit(
  visit: GroupVisit,
  dtMs: number,
  { leader, members, held, clock, seed }: GroupVisitInput,
): { visit: GroupVisit; actions: readonly GroupVisitAction[] } {
  if (members.length === 0) return { visit, actions: [] };
  const release = (releaseAt: Readonly<Record<string, number>>): GroupVisitAction[] =>
    members
      .filter((m) => m.phase === 'away' && clock >= (releaseAt[m.hotspot] ?? 0))
      .map((m) => ({ type: 'release', hotspot: m.hotspot }));
  switch (visit.phase) {
    case 'away': {
      if (visit.left > dtMs) return { visit: { ...visit, left: visit.left - dtMs }, actions: [] };
      const releaseAt = Object.fromEntries(members.map((m, i) => [m.hotspot, clock + i * GROUP_STAGGER_MS]));
      return {
        visit: { ...visit, phase: 'coming', left: 0, visitIndex: visit.visitIndex + 1, releaseAt },
        actions: [{ type: 'claimSeats' }, ...release(releaseAt)],
      };
    }
    case 'coming': {
      if (!members.every((m) => m.phase === 'here')) return { visit, actions: release(visit.releaseAt) };
      const chat = createGroupChat(
        members.map((m) => m.hotspot),
        errandSeed(seed, leader, visit.visitIndex, clock),
      );
      return { visit: { ...visit, phase: 'here', left: visit.stayMs, chat }, actions: [{ type: 'settle' }] };
    }
    case 'here': {
      if (held) return { visit, actions: [] };
      const stepped = visit.chat ? stepGroupChat(visit.chat, dtMs) : { chat: null, actions: [] };
      if (visit.left > dtMs) {
        return { visit: { ...visit, left: visit.left - dtMs, chat: stepped.chat }, actions: stepped.actions };
      }
      return { visit: { ...visit, phase: 'going', left: 0, chat: null }, actions: [...stepped.actions, { type: 'leave' }] };
    }
    case 'going':
      if (!members.every((m) => m.phase === 'away')) return { visit, actions: [] };
      return { visit: { ...visit, phase: 'away', left: visit.awayMs }, actions: [] };
  }
}
