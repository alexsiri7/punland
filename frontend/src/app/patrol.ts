import {
  type FloorPoint,
  footprint,
  type GameEvent,
  type Patroller,
  type PatrolClip,
  patroller,
  patrolStep,
  speechMs,
  walkSpace,
} from '../domain';
import { ONCE_MS } from './animation';
import type { Renderer } from '../presentation/renderer';
import type { GameSession } from './session';

/** How often a character on its rounds goes at its clip (its patrol's `clip`) while it stands at a point. */
export const BUSY_EVERY_MS = 1400;

/** How long a character stays put after the player stops dealing with it, before it walks on. */
export const LINGER_MS = 1500;

/** The characters of the room on their rounds (scenes spec, "Characters walk their rounds"). */
export interface Patrols {
  /** Where the character of `hotspot` is now on its rounds, in the room's units; null if it is on none. */
  where(hotspot: string): FloorPoint | null;
  /** The hotspot under the pointer or focus: its character stops for the player. */
  hovered(hotspot: string | null): void;
  /** The session's room is drawn: its characters with a patrol set off from where they stand. */
  shown(): void;
  /** Walks the rounds on by `dtMs`, or stops the characters the player is dealing with. */
  frame(dtMs: number): void;
}

interface Round {
  hotspot: string;
  character: string;
  patroller: Patroller;
  walking: boolean;
  /** The clock time it stays put until: the player dealt with it until shortly before. */
  until: number;
  /** What it busies itself with at each point (its patrol's `clip`), if anything. */
  clip?: PatrolClip;
  /** When it next goes at its clip, standing at a point; 0 to go at once. */
  nextBusy: number;
  /** When its clip is over and it stands idle again; 0 while it is not at it. */
  idleAt: number;
}

/**
 * Walks the room's characters round their patrols in the renderer (`moveEntity` one frame at a
 * time, `walk` and `idle` clips, and at each point its patrol's `clip` now and then), in the room's walk space (domain/walkspace.ts), round the floor's
 * dents and the footprints of what stands still. A character stops, turns to the player and plays
 * `idle` while the player points at it, goes to it, talks or chats with it, or a line of its own is
 * up, and for LINGER_MS after; then it walks on from where it stopped. A cutscene's `move` of it
 * ends its rounds for the visit: it stays where the move leaves it, as it is saved. Its rounds
 * aren't saved: in a room shown again, it starts from where its hotspot stands it.
 */
export function patrols(session: GameSession, renderer: Pick<Renderer, 'moveEntity' | 'play' | 'face'>): Patrols {
  let rounds = new Map<string, Round>();
  let clock = 0;
  let hovered: string | null = null;
  /** When the lines up now are over, as lines are up one after another. */
  let linesEnd = 0;

  const space = () => walkSpace(session.content.rooms[session.state.room]!.units);
  const roundOf = (character: string) => [...rounds.values()].find((r) => r.character === character);

  const dealtWith = (round: Round): boolean => {
    const { state } = session;
    return (
      hovered === round.hotspot ||
      state.walk?.then?.hotspot === round.hotspot ||
      state.talking === round.character ||
      state.chat === round.character
    );
  };

  /** It stands idle where it is (subscribed before app/animation.ts, so a `talk` it is given wins). */
  const stop = (round: Round) => {
    if (!round.walking && !round.idleAt) return;
    round.walking = false;
    round.idleAt = 0;
    round.nextBusy = 0;
    renderer.play(round.hotspot, 'idle');
  };

  /** At a point, it goes at its clip every BUSY_EVERY_MS, standing idle in between. */
  const busy = (round: Round) => {
    if (round.idleAt && clock >= round.idleAt) {
      round.idleAt = 0;
      renderer.play(round.hotspot, 'idle');
    }
    if (clock >= round.nextBusy && round.clip) {
      // Turned to the back of the room, where the shelves are: a step away from the camera.
      const at = space().from(round.patroller.at);
      renderer.moveEntity(round.hotspot, { x: at.x, y: at.y + 0.01 }, at, 0);
      renderer.play(round.hotspot, round.clip);
      round.idleAt = clock + ONCE_MS;
      round.nextBusy = clock + BUSY_EVERY_MS;
    }
  };

  session.subscribe((event: GameEvent) => {
    if (event.type === 'roomChanged') {
      rounds = new Map();
    } else if (event.type === 'entityMoved') {
      // A cutscene moves it: where it goes is the story's, not its rounds'.
      rounds.delete(event.hotspot);
    } else if (event.type === 'said') {
      linesEnd = Math.max(linesEnd, clock) + speechMs(event.line);
      const round = event.by === 'player' ? undefined : roundOf(event.by);
      if (round) {
        round.until = Math.max(round.until, linesEnd + LINGER_MS);
        stop(round);
      }
    } else if (event.type === 'hushed') {
      linesEnd = clock;
    }
  });

  return {
    where(hotspot) {
      const round = rounds.get(hotspot);
      return round ? space().from(round.patroller.at) : null;
    },
    hovered(hotspot) {
      hovered = hotspot;
    },
    shown() {
      rounds = new Map();
      const { content, state } = session;
      const room = content.rooms[state.room];
      if (!room) return;
      const walk = walkSpace(room.units);
      const floor = room.walkable.map((p) => walk.to(p));
      const placed = (id: string) => Object.hasOwn(state.placed, `${state.room}/${id}`);
      // What stands still, where it stands: the characters on their rounds walk round it.
      const still = room.hotspots
        .filter((h) => 'entity' in h.target && !h.target.patrol && session.isPresent(h))
        .map((h) => footprint(walk.to(state.placed[`${state.room}/${h.id}`] ?? (h.target as { at: FloorPoint }).at)));
      for (const h of room.hotspots) {
        if (!('entity' in h.target) || !h.target.patrol || placed(h.id)) continue;
        if (!content.characters[h.target.entity]) continue;
        rounds.set(h.id, {
          hotspot: h.id,
          character: h.target.entity,
          patroller: patroller(
            walk.to(h.target.at),
            { ...h.target.patrol, path: h.target.patrol.path.map((p) => walk.to(p)) },
            floor,
            still,
          ),
          walking: false,
          until: 0,
          ...(h.target.patrol.clip && { clip: h.target.patrol.clip }),
          nextBusy: 0,
          idleAt: 0,
        });
      }
    },
    frame(dtMs) {
      clock += dtMs;
      if (rounds.size === 0) return;
      const walk = space();
      for (const round of rounds.values()) {
        if (dealtWith(round)) round.until = Math.max(round.until, clock + LINGER_MS);
        if (clock < round.until) {
          stop(round);
          renderer.face(round.hotspot, 'player');
          continue;
        }
        const step = patrolStep(round.patroller, dtMs);
        const from = round.patroller.at;
        round.patroller = step.patroller;
        const to = step.patroller.at;
        if (from.x !== to.x || from.y !== to.y) renderer.moveEntity(round.hotspot, walk.from(from), walk.from(to), 0);
        if (step.walking !== round.walking) {
          round.walking = step.walking;
          round.idleAt = 0;
          round.nextBusy = 0;
          renderer.play(round.hotspot, step.walking ? 'walk' : 'idle');
        }
        if (!round.walking && round.clip) busy(round);
      }
    },
  };
}
