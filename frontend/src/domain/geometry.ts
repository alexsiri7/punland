/**
 * Coordinates on a room's floor (docs/ARCHITECTURE.md, section 3), in the room's `FloorUnits`:
 * `x` across and `y` towards the camera. In a room in metres they are the scene model's ground
 * plane, glTF x and z (content writes them `{x, z}`); in a room in scene pixels, the position
 * (1280 x 640) where that spot of floor appears on screen through its `cam_main` (content writes
 * them `{x, y}`). Either way larger `y` is nearer the camera, so a polygon's corners run the same
 * way round in both.
 */
export interface FloorPoint {
  x: number;
  y: number;
}

/**
 * What a room's floor points are in (issue #233): `metres` on the scene's ground plane, which any
 * camera can see from anywhere, or the older `scene` pixels of its fixed `cam_main`, read during
 * the move to metres.
 */
export type FloorUnits = 'scene' | 'metres';

/** The scene in scene pixels: room art, floors and hotspot rects are laid out on it. */
export const SCENE = { width: 1280, height: 640 } as const;

export interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** Whether `p` is inside the polygon or on its edge. */
export function insidePolygon(p: FloorPoint, poly: readonly FloorPoint[]): boolean {
  let inside = false;
  for (const [a, b] of edges(poly)) {
    if (distance(p, nearestOnSegment(p, a, b)) < 1e-9) return true;
    if (a.y > p.y !== b.y > p.y && p.x < ((b.x - a.x) * (p.y - a.y)) / (b.y - a.y) + a.x) inside = !inside;
  }
  return inside;
}

/**
 * Whether the polygon is a floor: at least 3 corners, some area, and no two edges that cross or
 * touch other than neighbours at their shared corner. It may have dents (concave corners): the
 * player walks round them (`walkPath`).
 */
export function isSimplePolygon(poly: readonly FloorPoint[]): boolean {
  const n = poly.length;
  if (n < 3 || Math.abs(twiceArea(poly)) < 1e-9) return false;
  const sides = [...edges(poly)];
  for (let i = 0; i < n; i++) {
    for (let j = i + 1; j < n; j++) {
      const neighbours = j === i + 1 || (i === 0 && j === n - 1);
      const [a, b] = sides[i]!;
      const [c, d] = sides[j]!;
      if (neighbours) {
        // Neighbours share one corner; they must not fold back over each other.
        if (cross(a, b, c) === 0 && cross(a, b, d) === 0 && dot(sub(b, a), sub(d, c)) < 0) return false;
        continue;
      }
      if (segmentsTouch(a, b, c, d)) return false;
    }
  }
  return true;
}

/**
 * How far the player keeps from a character or prop standing on the floor, in metres: the
 * entity's own half-width and the player's together, since the player walks as a point.
 */
export const FOOTPRINT_RADIUS = 0.4;

/** How much bigger a seated character's footprint is than a standing one's: its knees and the seat's front (#495). */
export const SEATED_FOOTPRINT = 1.6;

/**
 * The floor under a placed character or prop that the player walks round: an octagon on an
 * ellipse round where it stands, `FOOTPRINT_RADIUS` across each way on the 3D floor, in scene
 * pixels (a room in metres is walked in them too, domain/walkspace.ts). Every room's `cam_main`
 * stands the same way over the front of its floor (art/blender/lib/scene.py,
 * `Lens`), so a metre of floor spans about 124 scene px across at row 480 and 176 at row 612,
 * and a quarter to a third of that from front to back: the footprint is wide and shallow, and
 * grows towards the camera. Its corners run the same way round as every footprint's. `scale`
 * grows it: a seated character's (SEATED_FOOTPRINT) covers its knees and the seat's front too.
 */
export function footprint(at: FloorPoint, scale = 1): FloorPoint[] {
  const metre = 124 + ((at.y - 480) * (176 - 124)) / (612 - 480);
  const across = FOOTPRINT_RADIUS * scale * metre;
  const deep = (across * metre) / 580;
  return Array.from({ length: 8 }, (_, i) => {
    const turn = (i * Math.PI) / 4;
    return { x: at.x + across * Math.cos(turn), y: at.y + deep * Math.sin(turn) };
  });
}

/** Whether `p` is inside the obstacle (a convex polygon), not on its edge. */
export function insideObstacle(p: FloorPoint, obstacle: readonly FloorPoint[]): boolean {
  const way = Math.sign(twiceArea(obstacle));
  if (way === 0) return false;
  for (const [a, b] of edges(obstacle)) if (cross(a, b, p) * way <= EPSILON * distance(a, b)) return false;
  return true;
}

/**
 * Whether the straight step from `a` to `b` stays on `poly` (when given) and clear of every
 * obstacle in `obstacles` (neither ending inside nor crossing through any).
 */
export function segmentFree(
  a: FloorPoint,
  b: FloorPoint,
  poly: readonly FloorPoint[],
  obstacles: readonly (readonly FloorPoint[])[] = [],
): boolean {
  if (poly.length >= 3 && (!insidePolygon(b, poly) || !inSight(a, b, poly))) return false;
  for (const o of obstacles) {
    if (insideObstacle(b, o) || crossesObstacle(a, b, solid(o))) return false;
  }
  return true;
}

/**
 * The corners the player walks through from `from` towards `to` on the floor, round the floor's
 * dents and the `obstacles` (convex polygons: the footprints of what stands on it), the last one
 * where they stop. A shortest way bends only at the corners of the free floor: the floor's
 * concave corners, the obstacles' corners, and where an obstacle's edge crosses the floor's or
 * another obstacle's. So it is Dijkstra over those that are free, joined where they are in sight.
 *
 * An obstacle `from` or `to` is inside is left out: the player steps out of one they stand in,
 * and a point they are sent to is theirs to reach. A `to` off the floor is first brought to its
 * nearest point. With no way there, the player stops at the reachable corner nearest to `to`,
 * or where they are; starting off the floor (they never do), straight to `to`.
 */
export function walkPath(
  from: FloorPoint,
  to: FloorPoint,
  poly: readonly FloorPoint[],
  obstacles: readonly (readonly FloorPoint[])[] = [],
): FloorPoint[] {
  return pathFrom(from, to, poly, obstacles, false);
}

/** walkPath; `offEdge`: `from` is a hair past the edge it stands on, and may step off it (inSight). */
function pathFrom(
  from: FloorPoint,
  to: FloorPoint,
  poly: readonly FloorPoint[],
  obstacles: readonly (readonly FloorPoint[])[],
  offEdge: boolean,
): FloorPoint[] {
  if (poly.length < 3 || !insidePolygon(from, poly)) return [to];
  const goalPoint = insidePolygon(to, poly) ? to : nearestWalkable(to, poly);
  const blocking = obstacles.filter((o) => !insideObstacle(from, o) && !insideObstacle(goalPoint, o));
  const solids = blocking.map(solid);
  const free = (a: FloorPoint, b: FloorPoint) => !solids.some((o) => crossesObstacle(a, b, o)) && inSight(a, b, poly, offEdge && a === from, b === goalPoint);
  if (free(from, goalPoint)) return [{ ...goalPoint }];
  const nodes = [from, ...corners(poly, blocking), goalPoint];
  const goal = nodes.length - 1;
  // Dijkstra over the points in sight of each other, nearest the goal first (A*, the straight
  // distance left being never more than the walk): quick enough to do on every tick of a walk.
  const best = nodes.map(() => Infinity);
  const left = nodes.map((p) => distance(p, goalPoint));
  const previous: number[] = nodes.map(() => -1);
  const done = nodes.map(() => false);
  best[0] = 0;
  for (;;) {
    let u = -1;
    for (let i = 0; i < nodes.length; i++) {
      if (!done[i] && best[i]! < Infinity && (u < 0 || best[i]! + left[i]! < best[u]! + left[u]!)) u = i;
    }
    if (u < 0 || u === goal) break;
    done[u] = true;
    for (let v = 0; v < nodes.length; v++) {
      const d = best[u]! + distance(nodes[u]!, nodes[v]!);
      if (done[v] || d >= best[v]! || !free(nodes[u]!, nodes[v]!)) continue;
      [best[v], previous[v]] = [d, u];
    }
  }
  let end = goal;
  if (best[goal] === Infinity) {
    // No way there: as near as the reachable corners get, the nearer by the shorter walk.
    end = 0;
    for (let i = 1; i < goal; i++) {
      if (best[i] === Infinity) continue;
      const gap = distance(nodes[i]!, goalPoint) - distance(nodes[end]!, goalPoint);
      if (gap < -EPSILON || (gap <= EPSILON && best[i]! < best[end]!)) end = i;
    }
    // Nothing in sight from the edge the last walk ended on: the edge itself is what is in the way.
    if (end === 0) return offEdge ? [{ ...from }] : pathFrom(from, to, poly, obstacles, true);
  }
  const path: FloorPoint[] = [];
  for (let i = end; i > 0; i = previous[i]!) path.unshift({ ...nodes[i]! });
  return path;
}

/** How far the path from `from` through its corners is. */
export function pathLength(from: FloorPoint, path: readonly FloorPoint[]): number {
  let at = from;
  let length = 0;
  for (const corner of path) [length, at] = [length + distance(at, corner), corner];
  return length;
}

/**
 * The nearest point to `p` that the player can stand on: on the floor, and inside none of the
 * `obstacles` (on an edge is fine). `p` itself when it is; with no free point at all, the nearest
 * point of the floor.
 */
export function nearestFree(p: FloorPoint, poly: readonly FloorPoint[], obstacles: readonly (readonly FloorPoint[])[]): FloorPoint {
  const onFloor = poly.length >= 3 ? nearestWalkable(p, poly) : p;
  const isFree = (q: FloorPoint) => (poly.length < 3 || insidePolygon(q, poly)) && !obstacles.some((o) => insideObstacle(q, o));
  if (isFree(onFloor)) return onFloor;
  // The nearest free point is on an edge of the free floor: on an obstacle's or the floor's
  // edge, or at a corner where two meet.
  const candidates = [...corners(poly, obstacles)];
  for (const shape of [poly, ...obstacles]) for (const [a, b] of edges(shape)) candidates.push(nearestOnSegment(p, a, b));
  let best = onFloor;
  let bestDistance = Infinity;
  for (const q of candidates) {
    const d = distance(p, q);
    if (d < bestDistance - EPSILON && isFree(q)) [best, bestDistance] = [q, d];
  }
  return best;
}

/** Tolerance, in scene px, for points on an edge. */
const EPSILON = 1e-7;

/**
 * Where a walk round the floor may bend, inside it and outside every obstacle: the floor's
 * concave corners, the obstacles' corners, and where an obstacle's edge crosses another edge.
 */
function corners(poly: readonly FloorPoint[], obstacles: readonly (readonly FloorPoint[])[]): FloorPoint[] {
  const way = Math.sign(twiceArea(poly));
  const found = poly.filter((b, i) => {
    const a = poly[(i + poly.length - 1) % poly.length]!;
    const c = poly[(i + 1) % poly.length]!;
    return cross(a, b, c) * way < 0;
  });
  for (const [i, obstacle] of obstacles.entries()) {
    found.push(...obstacle);
    for (const [a, b] of edges(obstacle)) {
      for (const shape of [poly, ...obstacles.slice(i + 1)]) {
        for (const [c, d] of edges(shape)) {
          const meet = crossing(a, b, c, d);
          if (meet) found.push(meet);
        }
      }
    }
  }
  return found.filter((q) => (poly.length < 3 || insidePolygon(q, poly)) && !obstacles.some((o) => insideObstacle(q, o)));
}

/** Where ab and cd cross, if they do inside both. */
function crossing(a: FloorPoint, b: FloorPoint, c: FloorPoint, d: FloorPoint): FloorPoint | undefined {
  if (!segmentsCross(a, b, c, d)) return undefined;
  const t = cross(c, d, a) / (cross(c, d, a) - cross(c, d, b));
  return { x: a.x + t * (b.x - a.x), y: a.y + t * (b.y - a.y) };
}

/** An obstacle ready for many `crossesObstacle` checks: its corners, the way they run round, and its bounding box. */
interface Solid {
  corners: readonly FloorPoint[];
  way: number;
  left: number;
  right: number;
  top: number;
  bottom: number;
}

function solid(corners: readonly FloorPoint[]): Solid {
  const xs = corners.map((p) => p.x);
  const ys = corners.map((p) => p.y);
  const [left, right, top, bottom] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  return { corners, way: Math.sign(twiceArea(corners)), left, right, top, bottom };
}

/**
 * Whether the segment ab passes through the inside of the convex obstacle: the part of it
 * strictly inside every edge has some length. Running along an edge or touching a corner does not.
 */
function crossesObstacle(a: FloorPoint, b: FloorPoint, { corners, way, left, right, top, bottom }: Solid): boolean {
  // Most obstacles are nowhere near: their bounding box is off to one side of ab's.
  if (Math.max(a.x, b.x) <= left || Math.min(a.x, b.x) >= right || Math.max(a.y, b.y) <= top || Math.min(a.y, b.y) >= bottom) return false;
  let low = 0;
  let high = 1;
  for (const [c, d] of edges(corners)) {
    // How far inside this edge a point of ab is, along ab: it must be more than the tolerance.
    const margin = EPSILON * distance(c, d);
    const start = cross(c, d, a) * way - margin;
    const end = cross(c, d, b) * way - margin;
    if (start <= 0 && end <= 0) return false;
    if (start < 0) low = Math.max(low, start / (start - end));
    else if (end < 0) high = Math.min(high, start / (start - end));
    if (high - low <= 1e-9) return false;
  }
  return true;
}

/**
 * Whether the straight way from `a` to `b` stays on the floor, its edges included. `fromEdge`, `toEdge`:
 * an `a` or `b` on an edge is there for the leaving and reaching, though rounding may leave it a hair
 * past that edge (a point sent to a corner, measured into the walk space and back).
 */
function inSight(a: FloorPoint, b: FloorPoint, poly: readonly FloorPoint[], fromEdge = false, toEdge = false): boolean {
  for (const [c, d] of edges(poly)) {
    const on = (p: FloorPoint) => distance(p, nearestOnSegment(p, c, d)) < 1e-9;
    if (segmentsCross(a, b, c, d) && !(fromEdge && on(a)) && !(toEdge && on(b))) return false;
  }
  // No edge crosses it, so it leaves the floor only where it runs through a corner: each piece
  // between the corners on it is all in or all out.
  const along = [0, 1];
  const length2 = dot(sub(b, a), sub(b, a));
  if (length2 === 0) return insidePolygon(a, poly);
  for (const corner of poly) {
    if (distance(corner, nearestOnSegment(corner, a, b)) < 1e-9) along.push(dot(sub(corner, a), sub(b, a)) / length2);
  }
  along.sort((p, q) => p - q);
  for (let i = 1; i < along.length; i++) {
    const t = (along[i - 1]! + along[i]!) / 2;
    if (along[i]! - along[i - 1]! > 1e-9 && !insidePolygon({ x: a.x + t * (b.x - a.x), y: a.y + t * (b.y - a.y) }, poly)) return false;
  }
  return true;
}

/** Whether ab and cd cross at a point inside both (not at an end of either). */
function segmentsCross(a: FloorPoint, b: FloorPoint, c: FloorPoint, d: FloorPoint): boolean {
  const d1 = Math.sign(cross(a, b, c));
  const d2 = Math.sign(cross(a, b, d));
  const d3 = Math.sign(cross(c, d, a));
  const d4 = Math.sign(cross(c, d, b));
  return d1 * d2 < 0 && d3 * d4 < 0;
}

/** Whether ab and cd have any point in common, their ends included. */
function segmentsTouch(a: FloorPoint, b: FloorPoint, c: FloorPoint, d: FloorPoint): boolean {
  if (segmentsCross(a, b, c, d)) return true;
  const on = (p: FloorPoint, q: FloorPoint, r: FloorPoint) => distance(r, nearestOnSegment(r, p, q)) < 1e-9;
  return on(a, b, c) || on(a, b, d) || on(c, d, a) || on(c, d, b);
}

/** The z of (b − a) × (c − a): its sign says which side of ab c is on. */
function cross(a: FloorPoint, b: FloorPoint, c: FloorPoint): number {
  return (b.x - a.x) * (c.y - a.y) - (b.y - a.y) * (c.x - a.x);
}

function dot(u: FloorPoint, v: FloorPoint): number {
  return u.x * v.x + u.y * v.y;
}

function sub(a: FloorPoint, b: FloorPoint): FloorPoint {
  return { x: a.x - b.x, y: a.y - b.y };
}

/** Twice the signed area: its sign is the way the corners run round. */
function twiceArea(poly: readonly FloorPoint[]): number {
  return poly.reduce((sum, a, i) => {
    const b = poly[(i + 1) % poly.length]!;
    return sum + a.x * b.y - b.x * a.y;
  }, 0);
}

/**
 * Where the player should walk to for a click at `p`: `p` itself, or the nearest point of the
 * floor. With no floor there is nothing to clamp to, so `p` itself.
 */
export function nearestWalkable(p: FloorPoint, poly: readonly FloorPoint[]): FloorPoint {
  if (insidePolygon(p, poly)) return p;
  let best = p;
  let bestDistance = Infinity;
  for (const [a, b] of edges(poly)) {
    const q = nearestOnSegment(p, a, b);
    const d = distance(p, q);
    if (d < bestDistance) [best, bestDistance] = [q, d];
  }
  return best;
}

/** Each side of the polygon, from the previous corner to the next, closing the last one. */
function* edges(poly: readonly FloorPoint[]): Generator<[FloorPoint, FloorPoint]> {
  let previous = poly.at(-1);
  if (!previous) return;
  for (const corner of poly) {
    yield [previous, corner];
    previous = corner;
  }
}

function nearestOnSegment(p: FloorPoint, a: FloorPoint, b: FloorPoint): FloorPoint {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const length2 = dx * dx + dy * dy;
  const t = length2 === 0 ? 0 : Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / length2));
  return { x: a.x + t * dx, y: a.y + t * dy };
}

function distance(a: FloorPoint, b: FloorPoint): number {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

/** A map from where a path is found to the floor's own units and back (domain/walkspace.ts); the same point by default. */
interface Measure {
  to(point: FloorPoint): FloorPoint;
  from(point: FloorPoint): FloorPoint;
}
const UNMAPPED: Measure = { to: (p) => ({ ...p }), from: (p) => ({ ...p }) };

/** How many points an arc of a rounded corner is drawn with. */
const ARC_POINTS = 6;

/**
 * The corners of a way (`walkPath`'s, from `from`) with each bend rounded (#494): a short curve of
 * up to `radius` (in the floor's units, measured through `space`) either side of the corner instead
 * of a pivot on it. The curve swings out a little and touches the corner at its middle, so it never
 * cuts into what the corner goes round (a footprint, a dent in the floor); a curve that would leave
 * the floor or cross an obstacle is made tighter, and failing that the corner stays sharp. The last
 * point is the way's own end. Corners and points are in the walk space, like the way's.
 */
export function smoothPath(
  from: FloorPoint,
  path: readonly FloorPoint[],
  poly: readonly FloorPoint[],
  obstacles: readonly (readonly FloorPoint[])[] = [],
  radius = 0,
  space: Measure = UNMAPPED,
): FloorPoint[] {
  if (path.length < 2 || radius <= 0) return path.map((p) => ({ ...p }));
  const end = path[path.length - 1]!;
  // As walkPath: an obstacle the walk starts or ends in is no obstacle.
  const solids = obstacles.filter((o) => !insideObstacle(from, o) && !insideObstacle(end, o)).map(solid);
  const clear = (a: FloorPoint, b: FloorPoint) =>
    (poly.length < 3 || inSight(a, b, poly)) && !solids.some((o) => crossesObstacle(a, b, o));
  const ground = [from, ...path].map((p) => space.from(p));
  const out: FloorPoint[] = [];
  let last = from;
  for (let i = 1; i < ground.length - 1; i++) {
    const [a, b, c] = [ground[i - 1]!, ground[i]!, ground[i + 1]!];
    const ab = distance(a, b);
    const bc = distance(b, c);
    const corner = path[i - 1]!;
    // Half of each leg at most, so curves never overlap; the whole first leg, which has none before it.
    let reach = Math.min(radius, i === 1 ? ab : ab / 2, bc / 2);
    const turn = ab > EPSILON && bc > EPSILON ? Math.abs(cross(a, b, c)) / (ab * bc) : 0;
    let arc: FloorPoint[] | null = null;
    for (let tries = 0; tries < 3 && reach > EPSILON && turn > 0.05; tries++, reach /= 2) {
      const p1 = { x: b.x + ((a.x - b.x) * reach) / ab, y: b.y + ((a.y - b.y) * reach) / ab };
      const p2 = { x: b.x + ((c.x - b.x) * reach) / bc, y: b.y + ((c.y - b.y) * reach) / bc };
      // The control point out past the corner, so the curve's middle is the corner itself.
      const q = { x: 2 * b.x - (p1.x + p2.x) / 2, y: 2 * b.y - (p1.y + p2.y) / 2 };
      const points = Array.from({ length: ARC_POINTS + 1 }, (_, k) => {
        const t = k / ARC_POINTS;
        const [u, v, w] = [(1 - t) * (1 - t), 2 * t * (1 - t), t * t];
        return space.to({ x: u * p1.x + v * q.x + w * p2.x, y: u * p1.y + v * q.y + w * p2.y });
      });
      let ok = clear(last, points[0]!);
      for (let k = 1; ok && k < points.length; k++) ok = clear(points[k - 1]!, points[k]!);
      if (ok) {
        arc = points;
        break;
      }
    }
    if (arc) {
      out.push(...arc);
      last = arc[arc.length - 1]!;
    } else {
      out.push({ ...corner });
      last = corner;
    }
  }
  out.push({ ...end });
  return out;
}
