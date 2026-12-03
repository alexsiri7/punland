import type { FloorPoint, FloorUnits } from './geometry';

/**
 * Where the rules walk a room (issue #233): the floor as a room's camera sees it, so walking
 * looks the same whichever units the room's content is in. A room in scene pixels is walked in
 * them as it always was. A room in metres is walked in the scene pixels of the camera every room
 * is built with (art/blender/lib/scene.py `Lens`, scripts/make-placeholders.mjs `lens`: 25° high,
 * 2.5 m up, tipped 6° down, the front centre of the walkable area at the origin, drawn at
 * 1280 x 640), a projective map of the ground, so lines on the floor stay straight. The player
 * then keeps the pace on screen, and walks the ways round things, that the room had in scene
 * pixels: 320 px a second, round each footprint as drawn. A camera that pans keeps the map: it
 * moves across, and the map is the same shifted.
 */
export interface WalkSpace {
  /** A floor point of the room, where the rules walk it. */
  to(point: FloorPoint): FloorPoint;
  /** A point where the rules walk the room, as a floor point of the room. */
  from(point: FloorPoint): FloorPoint;
}

const SCENE_W = 1280;
const SCENE_H = 640;
const YFOV = (25 * Math.PI) / 180;
const EYE = 2.5;
const TILT = (-6 * Math.PI) / 180;
/** The scene pixel row the rooms' walkable areas have their front at (they were laid out from 606 to 620). */
const FRONT_ROW = 612;

const TAN = Math.tan(YFOV / 2);
const ASPECT = SCENE_W / SCENE_H;
// The camera's axes: across, up, and the way it looks, tipped down by TILT.
const UP = { y: Math.cos(TILT), z: Math.sin(TILT) };
const FORWARD = { y: Math.sin(TILT), z: -Math.cos(TILT) };

/** The ray from the camera through a scene pixel, in its world axes. */
function direction(x: number, y: number): { x: number; y: number; z: number } {
  const dx = ((2 * x) / SCENE_W - 1) * TAN * ASPECT;
  const dy = (1 - (2 * y) / SCENE_H) * TAN;
  return { x: dx, y: dy * UP.y + FORWARD.y, z: dy * UP.z + FORWARD.z };
}

// Placed so the ray through the middle of the front row meets the ground at the origin.
const front = direction(SCENE_W / 2, FRONT_ROW);
const reach = EYE / -front.y;
const EYE_AT = { x: -reach * front.x, y: EYE, z: -reach * front.z };

const SAME: WalkSpace = { to: (p) => ({ ...p }), from: (p) => ({ ...p }) };

const LENS: WalkSpace = {
  to({ x, y: z }) {
    const v = { x: x - EYE_AT.x, y: -EYE_AT.y, z: z - EYE_AT.z };
    const ahead = v.y * FORWARD.y + v.z * FORWARD.z;
    const up = v.y * UP.y + v.z * UP.z;
    return { x: (SCENE_W / 2) * (1 + v.x / (ahead * TAN * ASPECT)), y: (SCENE_H / 2) * (1 - up / (ahead * TAN)) };
  },
  from({ x, y }) {
    const ray = direction(x, y);
    // A point at or above the horizon has no ground under it: as far back as the floor goes.
    const t = ray.y < -1e-9 ? -EYE_AT.y / ray.y : 1e6;
    return { x: EYE_AT.x + t * ray.x, y: EYE_AT.z + t * ray.z };
  },
};

/** Where the rules walk a room in `units`. */
export function walkSpace(units: FloorUnits): WalkSpace {
  return units === 'metres' ? LENS : SAME;
}
