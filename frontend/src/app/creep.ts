import { alongPath, allHold, CREEP_PACE, creepPath, creepWay, type CreepWay, type FloorPoint, type Hotspot, NPC_PACE, placedAt, type Room, type RoomCreep } from '../domain';
import type { Renderer } from '../presentation/renderer';
import type { GameSession } from './session';

/**
 * Characters creeping up on the one the player talks to (scenes spec, "Creeping up during a chat",
 * `Room.creeps`): waits until the player speaks, then creeps slowly up behind its back; as they get
 * close it turns round to look, and they stroll on past and wait until the player speaks again.
 * Once the chat is over they walk back to where they stood. Only drawn: no rule or save knows of it.
 */
export interface Creeping {
  /** Play goes on by `dtMs`. */
  frame(dtMs: number): void;
  /** The player spoke to `character` during a chat: start creeping up behind it. */
  spoke(character: string): void;
  /** Where the character of `hotspot` is while it is away from its spot, in the room's units; null while it isn't. */
  where(hotspot: string): FloorPoint | null;
  /** Whether the character of `hotspot` stands on its way home, talked to by the player. */
  held(hotspot: string): boolean;
  /** A cutscene moves the character of `hotspot`: it is the cutscene's from here on. Where it was, as `where`. */
  release(hotspot: string): FloorPoint | null;
}

/** From the chat's start, or a stroll's end, to setting off to creep up again (used if retrying when blocked). */
export const CREEP_WAIT_MS = 1_200;
/** How long the one crept up on looks round, at most: it turns back once the other has strolled off. */
export const CREEP_LOOK_MS = 2_600;

interface Creep {
  room: Room;
  def: RoomCreep;
  /** The way it goes, once it has set off. */
  way?: CreepWay;
  /** Which of the way's ends it creeps from next; null before it first sets off, for the nearer. */
  end: 0 | 1 | null;
  /** `idle` waiting for the player to speak, `over` to the end it creeps from, `wait` retrying if blocked, `creep`ing up, strolling `past`, or going `home`. */
  phase: 'idle' | 'over' | 'wait' | 'creep' | 'past' | 'home';
  at: FloorPoint;
  path: FloorPoint[];
  waitMs: number;
  /** How much longer the other looks round; 0 while it doesn't. */
  lookMs: number;
  /** Stands on the way home, for the player talks with it. */
  held: boolean;
  /** The player spoke again while it was strolling away: set off again once it reaches the end. */
  queued: boolean;
}

export function creeping(
  session: GameSession,
  renderer: Pick<Renderer, 'moveEntity' | 'play' | 'face' | 'lookRound'>,
  now: {
    /** Where the character of a hotspot is now, on its rounds; null where it stands still. */
    where(hotspot: string): FloorPoint | null;
    /** The one crept up on looks round at the one who creeps (its eyes too), or with null at the player again. */
    looking(toward: ReadonlyMap<string, string> | null): void;
    /** Whether the player asked for reduced motion: then no one creeps. */
    still(): boolean;
  },
): Creeping {
  let creep: Creep | null = null;

  const placed = (room: Room, id: string): FloorPoint | null => {
    const hotspot = room.hotspots.find((h) => h.id === id);
    if (!hotspot || !('entity' in hotspot.target)) return null;
    return now.where(id) ?? placedAt(session.state, session.state.room, id, hotspot.target.at);
  };
  const present = (room: Room, id: string): Hotspot | undefined => room.hotspots.find((h) => h.id === id && session.isPresent(h));
  /** Whether the player is in a conversation with the character of hotspot `id`. */
  const talkedTo = (room: Room, id: string): boolean => {
    const { state } = session;
    const target = present(room, id)?.target;
    return !!target && 'entity' in target && (state.talking === target.entity || state.chat === target.entity);
  };
  /** Where everything placed in the room stands, but the one who creeps. */
  const standing = (room: Room, by: string): FloorPoint[] =>
    room.hotspots.filter((h) => h.id !== by && 'entity' in h.target && session.isPresent(h)).map((h) => placed(room, h.id)!);

  const goTo = (c: Creep, phase: Creep['phase'], to: FloorPoint) => {
    c.phase = phase;
    const around = standing(c.room, c.def.by);
    if (!session.state.hidden) around.push(session.state.at);
    c.path = creepPath(c.at, to, c.room.walkable, around);
    renderer.play(c.def.by, 'walk');
  };
  const lookBack = (c: Creep) => {
    if (c.lookMs <= 0) return;
    c.lookMs = 0;
    renderer.lookRound?.(c.def.upOn, null);
    now.looking(null);
    if (talkedTo(c.room, c.def.upOn)) renderer.face(c.def.upOn, 'player');
  };
  const start = () => {
    const { content, state } = session;
    const room = content.rooms[state.room];
    if (!room?.creeps || room.units !== 'metres' || state.cue || now.still()) return;
    for (const def of room.creeps) {
      if (!present(room, def.by) || !talkedTo(room, def.upOn) || !allHold(content, state, def.when)) continue;
      creep = { room, def, end: null, phase: 'idle', at: placed(room, def.by)!, path: [], waitMs: 0, lookMs: 0, held: false, queued: false };
      return;
    }
  };
  /** The player spoke: off to creep up from where it is, or over to where it can first. */
  const setOff = (c: Creep) => {
    const { state } = session;
    // Found afresh each time: the other may have stepped out to talk since.
    const upOn = placed(c.room, c.def.upOn);
    const others = c.room.hotspots
      .filter((h) => h.id !== c.def.by && h.id !== c.def.upOn && 'entity' in h.target && session.isPresent(h))
      .map((h) => placed(c.room, h.id)!);
    const way = upOn && creepWay(upOn, state.at, c.room.walkable, others);
    if (!way) {
      c.phase = 'wait';
      c.waitMs = CREEP_WAIT_MS;
      return;
    }
    const apart = (p: FloorPoint) => Math.hypot(p.x - c.at.x, p.y - c.at.y);
    c.end ??= apart(way.ends[1]) < apart(way.ends[0]) ? 1 : 0;
    c.way = way;
    if (apart(way.ends[c.end]) > 0.05) goTo(c, 'over', way.ends[c.end]);
    else goTo(c, 'creep', way.near);
  };
  /** Its way is walked: what it does next. */
  const arrive = (c: Creep) => {
    if (c.phase === 'over') {
      goTo(c, 'creep', c.way!.near);
    } else if (c.phase === 'past') {
      lookBack(c);
      if (c.queued) {
        c.queued = false;
        setOff(c);
      } else {
        c.phase = 'idle';
        renderer.play(c.def.by, 'idle');
      }
    } else if (c.phase === 'creep') {
      // Close enough: the other looks round, and it was only ever passing.
      c.lookMs = CREEP_LOOK_MS;
      renderer.lookRound?.(c.def.upOn, c.def.by);
      now.looking(new Map([[c.def.upOn, c.def.by]]));
      c.end = c.end === 0 ? 1 : 0;
      goTo(c, 'past', c.way!.ends[c.end]);
    } else if (c.phase === 'home') {
      creep = null;
      renderer.play(c.def.by, 'idle');
    }
  };

  session.subscribe((event) => {
    if (event.type === 'roomChanged') {
      if (creep && creep.lookMs > 0) now.looking(null);
      creep = null;
    }
  });

  return {
    spoke(character) {
      if (!creep) start();
      const c = creep;
      if (!c || c.phase === 'home' || session.state.cue || now.still()) return;
      const target = present(c.room, c.def.upOn)?.target;
      if (!target || !('entity' in target) || target.entity !== character) return;
      if (!allHold(session.content, session.state, c.def.when)) return;
      if (c.phase === 'idle') setOff(c);
      else if (c.phase === 'past') c.queued = true;
    },
    frame(dtMs) {
      if (!creep) start();
      const c = creep;
      if (!c) return;
      if (!present(c.room, c.def.by)) {
        lookBack(c);
        creep = null;
        return;
      }
      if (c.phase !== 'home' && (!talkedTo(c.room, c.def.upOn) || !allHold(session.content, session.state, c.def.when))) {
        lookBack(c);
        const target = c.room.hotspots.find((h) => h.id === c.def.by)!.target as { at: FloorPoint };
        const home = placedAt(session.state, session.state.room, c.def.by, target.at);
        if (Math.hypot(home.x - c.at.x, home.y - c.at.y) <= 0.05) {
          creep = null;
          return;
        }
        goTo(c, 'home', home);
      }
      if (c.lookMs > 0) {
        if (c.lookMs <= dtMs) lookBack(c);
        else c.lookMs -= dtMs;
      }
      if (c.phase === 'idle') return;
      if (c.phase === 'wait') {
        c.waitMs -= dtMs;
        if (c.waitMs > 0) return;
        setOff(c);
        return;
      }
      if (c.phase === 'home') {
        // The player talks with it on its way: it stands there for that, and walks on after.
        c.held = talkedTo(c.room, c.def.by);
        if (c.held) return;
        // Asked for at every step: leaving that chat has it stand idle, walking or not.
        renderer.play(c.def.by, 'walk');
      }
      const pace = c.phase === 'creep' ? CREEP_PACE : NPC_PACE;
      const step = alongPath(c.at, c.path, (pace * dtMs) / 1000);
      if (step.at.x !== c.at.x || step.at.y !== c.at.y) renderer.moveEntity(c.def.by, c.at, step.at, 0);
      c.at = step.at;
      c.path = step.path;
      if (c.path.length === 0) arrive(c);
    },
    where(hotspot) {
      return creep?.def.by === hotspot && creep.phase !== 'idle' ? creep.at : null;
    },
    held(hotspot) {
      return creep?.def.by === hotspot && creep.held;
    },
    release(hotspot) {
      if (creep?.def.by !== hotspot) return null;
      const { at } = creep;
      lookBack(creep);
      creep = null;
      return at;
    },
  };
}
