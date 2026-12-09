import { isPatrolPool, type Patrol, type PatrolEntry, type PatrolPoint, type PatrolStop, type PropState } from './content';
import { mulberry32 } from './weeks';

/**
 * Pure deterministic errand helpers (schema 1.60, #583): FNV-1a seed mixing (no `Math.random`),
 * expanding `{ pick, from }` stop pools per visit, and stepping held-prop states (`empty -> some -> full`).
 */

/** A patrol point as a `PatrolStop`. */
function toStop(point: PatrolPoint): PatrolStop {
  return 'at' in point ? { ...point } : { at: { ...point } };
}

/**
 * Deterministic 32-bit seed for one visit's errand, mixing the game's seed, character id,
 * per-room visit counter, and room clock (ms). Identical inputs always yield the same stops.
 */
export function errandSeed(baseSeed: number, character: string, visitIndex: number, clockMs: number): number {
  let h = 0x811c9dc5 ^ (baseSeed >>> 0);
  const mixByte = (b: number) => {
    h ^= b & 0xff;
    h = Math.imul(h, 0x01000193);
  };
  const mixInt = (n: number) => {
    const u = n >>> 0;
    mixByte(u);
    mixByte(u >>> 8);
    mixByte(u >>> 16);
    mixByte(u >>> 24);
  };
  for (let i = 0; i < character.length; i++) mixByte(character.charCodeAt(i));
  mixByte(0xff);
  mixInt(visitIndex);
  mixInt(Math.floor(Math.max(0, clockMs)));
  return h >>> 0;
}

/**
 * Expands a patrol's `path` into a concrete ordered list of `PatrolStop`s using `seed`
 * (`mulberry32`, no `Math.random`). Each `{ pick, from }` pool draws `pick` distinct stops without
 * replacement and applies any `heldStates` progression in pick order.
 */
export function resolvePatrolPath(path: readonly PatrolEntry[], seed: number): PatrolStop[] {
  const rng = mulberry32(seed);
  const out: PatrolStop[] = [];
  for (const entry of path) {
    if (!isPatrolPool(entry)) {
      out.push(toStop(entry));
      continue;
    }
    const indices = entry.from.map((_, i) => i);
    const count = Math.max(0, Math.min(entry.pick, indices.length));
    // Partial Fisher-Yates shuffle without replacement.
    for (let i = 0; i < count; i++) {
      const j = i + Math.floor(rng() * (indices.length - i));
      [indices[i], indices[j]] = [indices[j]!, indices[i]!];
    }
    for (let k = 0; k < count; k++) {
      const stop = toStop(entry.from[indices[k]!]!);
      if (stop.heldState === undefined && entry.heldStates && entry.heldStates.length > 0) {
        stop.heldState = entry.heldStates[Math.min(k, entry.heldStates.length - 1)]!;
      }
      out.push(stop);
    }
  }
  return out;
}

/**
 * Iterates every authored `PatrolStop` in `patrol.path`, including stops nested inside
 * `{ pick, from }` pools, passing each stop's validation field path (`path[i]` or `path[i].from[j]`).
 */
export function eachPatrolStop(
  patrol: Patrol,
  fn: (stop: PatrolStop, field: string, barePoint: boolean, poolHeldStates?: readonly PropState[]) => void,
): void {
  patrol.path.forEach((entry, i) => {
    if (isPatrolPool(entry)) {
      entry.from.forEach((point, j) => {
        const bare = !('at' in point);
        fn(toStop(point), `path[${i}].from[${j}]`, bare, entry.heldStates);
      });
    } else {
      const bare = !('at' in entry);
      fn(toStop(entry), `path[${i}]`, bare);
    }
  });
}

/**
 * Resolves the next `state_<name>` for `heldState: 'next'`, stepping through the model's ordered
 * state list (e.g. `['empty', 'some', 'full']`), clamping at the last state.
 */
export function nextHeldState(current: PropState | undefined, states: readonly PropState[] | null): PropState | null {
  if (!states || states.length === 0) return null;
  if (current === undefined) return states[Math.min(1, states.length - 1)]!;
  const idx = states.indexOf(current);
  if (idx < 0) return states[0]!;
  return states[Math.min(idx + 1, states.length - 1)]!;
}
