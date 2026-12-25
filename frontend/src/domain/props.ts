import type { ModelId, ObjectId, PlaceId, PropState } from './content';

/**
 * Pure presentation scheduling for props standing on a room's `place_<id>` nodes (schema 1.45,
 * #581): deterministic given the same clock (`dtMs` steps, no randomness), reset on room entry,
 * and never saved.
 */

/** Intermediate state automatically visited halfway through a `becomes` timer if the model has `state_half`. */
export const HALF_STATE: PropState = 'half';

/** A prop standing on a place of the current room. */
export interface StandingProp {
  readonly object: ObjectId;
  readonly model: ModelId;
  /** The state currently shown, or undefined for the model's default (first `state_*` node). */
  readonly state?: PropState;
  /** State the prop transitions to on its own after `afterMs`. */
  readonly becomes?: PropState;
  /** Total time in ms from placement until `becomes` is reached. */
  readonly afterMs?: number;
  /** Time in ms the prop has stood on this place since placement. */
  readonly elapsedMs: number;
}

/** What stands on each occupied place of a room, by `PlaceId`. */
export type PropTable = Readonly<Record<PlaceId, StandingProp>>;

/** A prop to place on a place (without elapsed time, which starts at 0). */
export interface PlaceSpec {
  readonly object: ObjectId;
  readonly model: ModelId;
  readonly state?: PropState;
  readonly becomes?: PropState;
  readonly afterMs?: number;
}

/** A state change produced by advancing the clock. */
export interface PropChange {
  readonly at: PlaceId;
  readonly state: PropState;
}

/** An empty table of placed props (on room entry before initial props are placed). */
export function emptyProps(): PropTable {
  return {};
}

/** Places a prop on `at` (replacing anything already standing there), with elapsed time 0. */
export function putProp(table: PropTable, at: PlaceId, spec: PlaceSpec): PropTable {
  const entry: StandingProp = {
    object: spec.object,
    model: spec.model,
    ...(spec.state !== undefined && { state: spec.state }),
    ...(spec.becomes !== undefined && spec.afterMs !== undefined && { becomes: spec.becomes, afterMs: spec.afterMs }),
    elapsedMs: 0,
  };
  return { ...table, [at]: entry };
}

/** Picks up whatever prop stands on `at`, returning the updated table and the taken prop (or null). */
export function takeProp(table: PropTable, at: PlaceId): { props: PropTable; taken: StandingProp | null } {
  const taken = Object.hasOwn(table, at) ? table[at] : undefined;
  if (!taken) return { props: table, taken: null };
  const next: Record<PlaceId, StandingProp> = { ...table };
  delete next[at];
  return { props: next, taken };
}

/**
 * Explicitly sets the state of the prop standing on `at`, cancelling any pending `becomes` timer.
 * Does nothing when nothing stands on `at`.
 */
export function setPropState(
  table: PropTable,
  at: PlaceId,
  state: PropState,
): { props: PropTable; changed: boolean } {
  const existing = Object.hasOwn(table, at) ? table[at] : undefined;
  if (!existing) return { props: table, changed: false };
  if (existing.state === state && existing.becomes === undefined) return { props: table, changed: false };
  const updated: StandingProp = {
    object: existing.object,
    model: existing.model,
    state,
    elapsedMs: existing.elapsedMs,
  };
  return { props: { ...table, [at]: updated }, changed: true };
}

/**
 * Advances all standing props by `dtMs` on the patrol clock. A prop with `becomes` and `afterMs`
 * transitions to `HALF_STATE` (`half`) at `afterMs / 2` when its model has that state (`hasState`) (and
 * `becomes` is not `half`), and to `becomes` at `afterMs`.
 */
export function stepProps(
  table: PropTable,
  dtMs: number,
  hasState: (model: ModelId, state: PropState) => boolean = () => false,
): { props: PropTable; changes: readonly PropChange[] } {
  if (!(dtMs > 0)) return { props: table, changes: [] };
  let mutated = false;
  let next: Record<PlaceId, StandingProp> | null = null;
  const changes: PropChange[] = [];

  for (const [at, prop] of Object.entries(table)) {
    if (prop.becomes === undefined || prop.afterMs === undefined) continue;
    const elapsedMs = prop.elapsedMs + dtMs;
    if (!next) next = { ...table };
    mutated = true;

    if (elapsedMs >= prop.afterMs) {
      const target = prop.becomes;
      if (prop.state !== target) changes.push({ at, state: target });
      next[at] = {
        object: prop.object,
        model: prop.model,
        state: target,
        elapsedMs,
      };
      continue;
    }

    if (
      elapsedMs >= prop.afterMs / 2 &&
      prop.becomes !== HALF_STATE &&
      prop.state !== HALF_STATE &&
      hasState(prop.model, HALF_STATE)
    ) {
      changes.push({ at, state: HALF_STATE });
      next[at] = { ...prop, state: HALF_STATE, elapsedMs };
      continue;
    }

    next[at] = { ...prop, elapsedMs };
  }

  return { props: mutated && next ? next : table, changes };
}
