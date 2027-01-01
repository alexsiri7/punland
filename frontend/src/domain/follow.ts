import { allHold } from './conditions';
import type { Content, RoomFollow } from './content';
import { type FloorPoint, footprint, insideObstacle, insidePolygon } from './geometry';
import type { GameState } from './state';
import { walkSpace } from './walkspace';

/**
 * A character walking along with the player (`Room.follows`, scenes spec "Walking along with the
 * player"): who does now, and, as pure geometry on the floor of a room in metres, where it stands
 * by the player. app/follow.ts walks it.
 */

/** How far behind the player it walks and stands, in metres. */
export const FOLLOW_M = 1.3;
/** Nearer than this to the player's way, it is in the way: it steps aside. */
export const FOLLOW_CLEAR_M = 0.6;
/** How near it may stand where there is no room further off. */
const FOLLOW_NEAR_M = 0.8;

/** Who of the player's room walks along with the player now. */
export function following(content: Content, state: GameState): RoomFollow[] {
  return (content.rooms[state.room]?.follows ?? []).filter((f) => allHold(content, state, f.when));
}

/** Whether the character of `hotspot` walks along with the player now, so it is not where its hotspot stands it. */
export function isFollowing(content: Content, state: GameState, hotspot: string): boolean {
  return following(content, state).some((f) => f.by === hotspot);
}

/** Whether someone at `at` stands in the way of the player at `player`, who walks towards `heading` (a unit vector). */
export function blocksWay(at: FloorPoint, player: FloorPoint, heading: FloorPoint, ahead: number = FOLLOW_M): boolean {
  const [dx, dy] = [at.x - player.x, at.y - player.y];
  const along = dx * heading.x + dy * heading.y;
  const aside = Math.abs(dy * heading.x - dx * heading.y);
  return along > 0 && along < ahead && aside < FOLLOW_CLEAR_M;
}

/**
 * The spot by the player nearest to `near` where it can stand, on `floor` and clear of those at
 * `standing` (all in metres), out of the player's way while they walk towards `heading`; null
 * where there is none.
 */
export function followSpot(
  player: FloorPoint,
  near: FloorPoint,
  floor: readonly FloorPoint[],
  standing: readonly FloorPoint[],
  heading?: FloorPoint,
): FloorPoint | null {
  const space = walkSpace('metres');
  const poly = floor.map((p) => space.to(p));
  const others = standing.map((p) => footprint(space.to(p)));
  for (const gap of [FOLLOW_M, FOLLOW_NEAR_M]) {
    let best: { at: FloorPoint; far: number } | null = null;
    for (let i = 0; i < 24; i++) {
      const turn = (i * Math.PI) / 12;
      const at = { x: player.x + gap * Math.cos(turn), y: player.y + gap * Math.sin(turn) };
      if (heading && blocksWay(at, player, heading, Infinity)) continue;
      const p = space.to(at);
      if (!insidePolygon(p, poly) || others.some((o) => insideObstacle(p, o))) continue;
      const far = Math.hypot(at.x - near.x, at.y - near.y);
      if (!best || far < best.far - 1e-9) best = { at, far };
    }
    if (best) return best.at;
  }
  return null;
}
