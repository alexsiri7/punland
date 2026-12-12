import type { Condition } from "../domain";

/**
 * Whether two lists of conditions (each all-of) could hold at once, as far as their own terms
 * tell: every leaf condition is a free yes or no, except that only one act is played at a time
 * and a stat at least N is also at least anything below N. Used to find two hotspots that place
 * the same character and could both be present, which draws it twice. Lists with more than
 * `MAX_TERMS` different leaves are not checked (false).
 */
export function couldBothHold(
  a: readonly Condition[],
  b: readonly Condition[],
): boolean {
  const leaves = new Map<string, Condition>();
  const collect = (c: Condition): void => {
    if ("any" in c) c.any.forEach(collect);
    else if ("not" in c) collect(c.not);
    else leaves.set(JSON.stringify(c), c);
  };
  [...a, ...b].forEach(collect);
  const keys = [...leaves.keys()];
  if (keys.length > MAX_TERMS) return false;
  const all = [...a, ...b];
  for (let mask = 0; mask < 1 << keys.length; mask++) {
    const value = new Map(keys.map((k, i) => [k, (mask & (1 << i)) !== 0]));
    if (!consistent(leaves, value)) continue;
    const holds = (c: Condition): boolean =>
      "any" in c
        ? c.any.some(holds)
        : "not" in c
          ? !holds(c.not)
          : value.get(JSON.stringify(c)) === true;
    if (all.every(holds)) return true;
  }
  return false;
}

const MAX_TERMS = 14;

function consistent(
  leaves: Map<string, Condition>,
  value: Map<string, boolean>,
): boolean {
  let acts = 0;
  const stats: { stat: string; at: number; on: boolean }[] = [];
  for (const [key, c] of leaves) {
    const on = value.get(key) === true;
    if ("act" in c && on && ++acts > 1) return false;
    if ("stat" in c && "atLeast" in c && typeof c.atLeast === "number")
      stats.push({ stat: c.stat, at: c.atLeast, on });
  }
  return stats.every(
    (s) => !s.on || stats.every((t) => t.stat !== s.stat || t.at > s.at || t.on),
  );
}
