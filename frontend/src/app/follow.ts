import {
  alongPath,
  creepPath,
  FOLLOW_CLEAR_M,
  FOLLOW_M,
  type FloorPoint,
  following,
  followSpot,
  groundLength,
  blocksWay,
  NPC_PACE,
  placedAt,
  type Room,
  RUN_SCALE,
  WALK_PACE,
} from '../domain';
import type { Renderer } from '../presentation/renderer';
import type { GameSession } from './session';

/**
 * Characters walking along with the player (scenes spec, "Walking along with the player",
 * `Room.follows`): while its conditions hold, one keeps a few steps behind, waits where the player
 * stops, and steps out of the way. Coming into the room it is there beside the player; once the
 * conditions no longer hold it walks back to its spot. Only drawn: no save knows of it.
 */
export interface Following {
  /** The room is drawn: those who walk along come in beside the player. */
  shown(): void;
  /** Play goes on by `dtMs`. */
  frame(dtMs: number): void;
  /** Where the character of `hotspot` is, in the room's units, while it is away from its spot; null while it isn't. */
  where(hotspot: string): FloorPoint | null;
  /** Whether the character of `hotspot` is walking now. */
  walking(hotspot: string): boolean;
  /** The hotspots of those walking now. */
  moving(): string[];
  /** Where those away from their spots are, but the one of `except`. */
  others(except?: string): FloorPoint[];
  /** A cutscene moves the character of `hotspot`: it is the cutscene's until that is over. Where it was, as `where`. */
  release(hotspot: string): FloorPoint | null;
}

/** How much further off than it stands the player gets before it sets off after them, in metres. */
const SLACK_M = 0.3;
/** How much faster it goes (m/s) for each metre it is behind. */
const CATCH_UP = 1.5;
/** Slower than this (m/s) it has arrived. */
const STOPPED = 0.15;
/** How fast it picks up and loses pace, in m/s each second. */
const QUICKEN = 6;
/** From this pace (m/s) on it runs, and from the lower one down it walks again. */
const RUNS = { from: 2.3, until: 1.9 } as const;

interface Follower {
  by: string;
  at: FloorPoint;
  speed: number;
  clip: 'idle' | 'walk' | 'run';
  /** Where it steps out of the player's way, or null while it just follows. */
  aside: FloorPoint | null;
}

const gap = (a: FloorPoint, b: FloorPoint) => Math.hypot(a.x - b.x, a.y - b.y);

export function followers(
  session: GameSession,
  renderer: Pick<Renderer, 'moveEntity' | 'play' | 'face'>,
  /** Where the character of a hotspot is now, on its rounds; null where it stands still. */
  onRounds: (hotspot: string) => FloorPoint | null,
): Following {
  let all = new Map<string, Follower>();
  let drawn = false;
  let player: { at: FloorPoint; speed: number; heading: FloorPoint | null } | null = null;

  const roomNow = (): Room | undefined => session.content.rooms[session.state.room];
  const spotOf = (room: Room, by: string): FloorPoint => {
    const target = room.hotspots.find((h) => h.id === by)!.target as { at: FloorPoint };
    return placedAt(session.state, session.state.room, by, target.at);
  };
  const isHere = (room: Room, by: string) => room.hotspots.some((h) => h.id === by && session.isPresent(h));
  /** Where everyone and everything else placed in the room is. */
  const standing = (room: Room, by: string): FloorPoint[] =>
    room.hotspots
      .filter((h) => h.id !== by && 'entity' in h.target && session.isPresent(h))
      .map((h) => all.get(h.id)?.at ?? onRounds(h.id) ?? spotOf(room, h.id));
  /** Whether the player deals with it, or is on the way to: it stands still for that. */
  const held = (room: Room, by: string): boolean => {
    const { state } = session;
    const target = room.hotspots.find((h) => h.id === by)?.target;
    const character = target && 'entity' in target ? target.entity : null;
    return state.walk?.then?.hotspot === by || state.talking === character || state.chat === character;
  };
  const play = (f: Follower, clip: Follower['clip']) => {
    if (f.clip === clip) return;
    f.clip = clip;
    renderer.play(f.by, clip);
  };
  const stand = (f: Follower) => {
    f.speed = 0;
    if (f.clip === 'idle') return;
    play(f, 'idle');
    renderer.face(f.by, 'player');
  };
  /** Goes on along `path` by `dtMs`, working up to `pace` and down from it. */
  const walk = (f: Follower, path: FloorPoint[], pace: number, dtMs: number) => {
    const change = (QUICKEN * dtMs) / 1000;
    f.speed = Math.min(Math.max(pace, f.speed - change), f.speed + change);
    play(f, f.speed >= (f.clip === 'run' ? RUNS.until : RUNS.from) ? 'run' : 'walk');
    const step = alongPath(f.at, path, (f.speed * dtMs) / 1000);
    if (gap(step.at, f.at) > 1e-9) renderer.moveEntity(f.by, f.at, step.at, 0);
    f.at = step.at;
  };
  /** How the player has moved since the last frame. */
  const watchPlayer = (dtMs: number) => {
    const at = session.state.at;
    const far = player ? gap(player.at, at) : 0;
    const speed = dtMs > 0 ? (far * 1000) / dtMs : 0;
    player = {
      at: { ...at },
      speed: Math.min(speed, WALK_PACE * RUN_SCALE),
      heading: session.state.walk && player && far > 1e-6 ? { x: (at.x - player.at.x) / far, y: (at.y - player.at.y) / far } : null,
    };
    return player;
  };

  const along = (room: Room, f: Follower, dtMs: number, now: NonNullable<typeof player>) => {
    const around = standing(room, f.by);
    const away = gap(f.at, now.at);
    // In the player's way, or nearly on their toes: out of it, to the nearest spot beside them.
    if (!f.aside && (now.heading ? blocksWay(f.at, now.at, now.heading) : away < FOLLOW_CLEAR_M))
      f.aside = followSpot(now.at, f.at, room.walkable, around, now.heading ?? undefined);
    if (f.aside) {
      const path = creepPath(f.at, f.aside, room.walkable, [...around, now.at]);
      const left = groundLength(f.at, path);
      if (left > 0.03 && away < 2 * FOLLOW_M) {
        walk(f, path, Math.max(0.3, Math.min(WALK_PACE, left * 4)), dtMs);
        return;
      }
      f.aside = null;
    }
    if (f.clip === 'idle' && away < FOLLOW_M + SLACK_M) return;
    const path = creepPath(f.at, now.at, room.walkable, around);
    const behind = Math.max(away, groundLength(f.at, path)) - FOLLOW_M;
    const top = Math.max(WALK_PACE * 1.2, now.speed * 1.2);
    const pace = Math.min(top, now.speed + CATCH_UP * behind);
    // Arrived, or the floor goes no nearer to the player.
    if ((pace < STOPPED && now.speed === 0) || path.length === 0) stand(f);
    else walk(f, path, Math.max(0, pace), dtMs);
  };
  /** Back to its spot, once it no longer follows; whether it is there. */
  const home = (room: Room, f: Follower, dtMs: number): boolean => {
    const to = spotOf(room, f.by);
    const path = creepPath(f.at, to, room.walkable, [...standing(room, f.by), session.state.at]);
    const left = groundLength(f.at, path);
    if (left <= 0.02) {
      if (f.clip !== 'idle') play(f, 'idle');
      return true;
    }
    walk(f, path, Math.min(NPC_PACE, Math.max(STOPPED, left * 4)), dtMs);
    return false;
  };

  session.subscribe((event) => {
    if (event.type !== 'roomChanged') return;
    all = new Map();
    player = null;
    drawn = false;
  });

  return {
    shown() {
      const room = roomNow();
      all = new Map();
      player = null;
      drawn = true;
      if (!room || room.units !== 'metres') return;
      for (const { by } of following(session.content, session.state)) {
        if (!isHere(room, by)) continue;
        const spot = spotOf(room, by);
        const at = followSpot(session.state.at, spot, room.walkable, standing(room, by)) ?? spot;
        all.set(by, { by, at, speed: 0, clip: 'idle', aside: null });
        renderer.moveEntity(by, at, at, 0);
        renderer.face(by, 'player');
      }
    },
    frame(dtMs) {
      const room = roomNow();
      if (!room?.follows || room.units !== 'metres' || !drawn) return;
      const now = watchPlayer(dtMs);
      const cutscene = session.state.cue !== null || session.state.hidden === true;
      const on = new Set<string>(following(session.content, session.state).map((f) => f.by));
      if (!cutscene)
        for (const by of on) if (!all.has(by) && isHere(room, by)) all.set(by, { by, at: spotOf(room, by), speed: 0, clip: 'idle', aside: null });
      for (const f of [...all.values()]) {
        if (!isHere(room, f.by)) all.delete(f.by);
        else if (cutscene || held(room, f.by)) {
          f.aside = null;
          stand(f);
        } else if (on.has(f.by)) along(room, f, dtMs, now);
        else if (home(room, f, dtMs)) all.delete(f.by);
      }
    },
    where: (hotspot) => all.get(hotspot)?.at ?? null,
    walking: (hotspot) => (all.get(hotspot)?.clip ?? 'idle') !== 'idle',
    moving: () => [...all.values()].filter((f) => f.clip !== 'idle').map((f) => f.by),
    others: (except) => [...all.values()].filter((f) => f.by !== except).map((f) => f.at),
    release(hotspot) {
      const at = all.get(hotspot)?.at ?? null;
      all.delete(hotspot);
      return at;
    },
  };
}
