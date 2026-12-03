import type { FloorPoint } from '../domain';
import { groundSeen, offFloor, seenAt } from './contract';
import type { Glb } from './glb';

/**
 * Moving content's floor points from scene pixels to metres (issue #233): each `{x, y}` point of
 * a room's file becomes `{x, z}`, where its room's `cam_main` sees the ground through that pixel
 * (contract.ts `groundSeen`, the raycast the 3D renderer stands a model with), to the centimetre.
 * A `goTo`'s `at` goes through the camera of the room it leads to. Nothing but floor points
 * changes, and a point already in metres is left as it is, so converting twice changes nothing.
 */

type Json = Record<string, unknown>;

/** One point converted: where it is (its room and field), what it was and is, and how far, in scene pixels, the new point is drawn from the old. */
export interface ConvertedPoint {
  room: string;
  field: string;
  from: { x: number; y: number };
  to: { x: number; z: number };
  /** The scene pixels between where `cam_main` draws `to` (at the ground's height there) and `from`. */
  error: number;
}

export interface MetresResult {
  /** The rooms by id, converted; a room with a problem is left as it was. */
  rooms: Record<string, Json>;
  points: ConvertedPoint[];
  /** Points that could not be converted, by room and field. */
  problems: string[];
}

const isObject = (value: unknown): value is Json => typeof value === 'object' && value !== null && !Array.isArray(value);

const isPixelPoint = (value: unknown): value is { x: number; y: number } =>
  isObject(value) &&
  typeof value.x === 'number' &&
  typeof value.y === 'number' &&
  !Object.hasOwn(value, 'z') &&
  Object.keys(value).length === 2;

/** To the centimetre, with no -0. */
const centimetre = (n: number): number => Math.round(n * 100) / 100 + 0;

/**
 * Every room of `rooms` (room files, or Annie's room objects, by room id) with its floor points in
 * metres, through the scene of each room, `glbOf(room id)`.
 */
export function roomsToMetres(rooms: Readonly<Record<string, Json>>, glbOf: (room: string) => Glb | null): MetresResult {
  const points: ConvertedPoint[] = [];
  const problems: string[] = [];
  const converted: Record<string, Json> = {};
  for (const [id, room] of Object.entries(rooms)) {
    const copy = structuredClone(room);
    const before = problems.length;
    const found: ConvertedPoint[] = [];
    const convert = (holder: Json, key: string, field: string, through: string) => {
      const value = holder[key];
      if (!isPixelPoint(value)) return;
      const glb = glbOf(through);
      const to = glb && toMetres(glb, value);
      if (!glb || !to) {
        problems.push(`${id}: ${field} (${value.x}, ${value.y}) can't be converted: ${glb ? "the camera doesn't see ground there" : `no scene for "${through}"`}`);
        return;
      }
      holder[key] = { x: to.at.x, z: to.at.z };
      found.push({ room: id, field, from: { ...value }, to: { ...to.at }, error: to.error });
    };
    convert(copy, 'start', 'start', id);
    if (Array.isArray(copy.walkable)) {
      const walkable = copy.walkable as unknown as Json;
      copy.walkable.forEach((_, i) => convert(walkable, String(i), `walkable[${i}]`, id));
    }
    const hotspots = Array.isArray(copy.hotspots) ? copy.hotspots.filter(isObject) : [];
    for (const hotspot of hotspots) {
      const name = `hotspots[id=${String(hotspot.id)}]`;
      convert(hotspot, 'walkTo', `${name}.walkTo`, id);
      if (isObject(hotspot.target)) convert(hotspot.target, 'at', `${name}.target.at`, id);
      const interactions = Array.isArray(hotspot.interactions) ? hotspot.interactions.filter(isObject) : [];
      interactions.forEach((interaction, i) => effects(interaction, `${name}.interactions[${i}]`));
    }
    const reactions = Array.isArray(copy.onStart) ? copy.onStart.filter(isObject) : [];
    reactions.forEach((reaction, i) => effects(reaction, `onStart[${i}]`));
    function effects(holder: Json, field: string): void {
      const list = Array.isArray(holder.effects) ? holder.effects : [];
      list.forEach((effect, j) => {
        if (!isObject(effect)) return;
        const at = `${field}.effects[${j}]`;
        if (typeof effect.goTo === 'string') convert(effect, 'at', `${at}.at`, effect.goTo);
        else if ('show' in effect) convert(effect, 'at', `${at}.at`, id);
        else if ('move' in effect) {
          convert(effect, 'to', `${at}.to`, id);
          convert(effect, 'from', `${at}.from`, id);
        }
      });
    }
    if (problems.length > before) {
      converted[id] = structuredClone(room);
      continue;
    }
    converted[id] = copy;
    points.push(...found);
  }
  return { rooms: converted, points, problems };
}

/**
 * A point of the scene in metres: where `cam_main` sees the ground through it, to the centimetre.
 * A point on the floor stays on it: of the four ways to round it, the nearest that is still on it.
 */
export function toMetres(glb: Glb, pixel: FloorPoint): { at: { x: number; z: number }; error: number } | null {
  const ground = groundSeen(glb, pixel);
  if (!ground) return null;
  const [x, y, z] = ground;
  let at = { x: centimetre(x), z: centimetre(z) };
  const onFloor = (p: { x: number; z: number }) => offFloor(glb, [{ x: p.x, y: p.z }], 'metres').length === 0;
  if (onFloor({ x, z }) && !onFloor(at)) {
    const candidates = [Math.floor, Math.ceil]
      .flatMap((fx) => [Math.floor, Math.ceil].map((fz) => ({ x: fx(x * 100) / 100 + 0, z: fz(z * 100) / 100 + 0 })))
      .filter(onFloor)
      .sort((a, b) => Math.hypot(a.x - x, a.z - z) - Math.hypot(b.x - x, b.z - z));
    at = candidates[0] ?? at;
  }
  const seen = seenAt(glb, [at.x, y, at.z]);
  const error = seen ? Math.hypot(seen.x - pixel.x, seen.y - pixel.y) : Infinity;
  return { at, error };
}
