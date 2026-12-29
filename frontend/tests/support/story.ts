// Pure story-content lookup helpers shared between unit content tests (files.ts) and e2e tests
// (play.ts), with no Vite or Playwright dependency. Every lookup throws loudly on missing content.

export function found<T>(it: T | undefined, what: string): T {
  if (it === undefined) throw new Error(`The story has no ${what}`);
  return it;
}

export function nonEmpty(text: string | undefined, what: string): string {
  if (typeof text !== 'string' || text.trim() === '') throw new Error(`The story has no ${what}`);
  return text;
}

export const matches = (value: unknown, part: unknown): boolean =>
  typeof part === 'object' && part !== null
    ? typeof value === 'object' && value !== null && Object.entries(part).every(([k, v]) => matches((value as Record<string, unknown>)[k], v))
    : value === part;

/** The first of `list` (a hotspot's interactions, a room's starts) with each of `parts` among its conditions and effects. */
export function having<T extends { when?: readonly object[]; effects?: readonly object[] }>(
  list: readonly T[] | undefined,
  ...parts: readonly object[]
): T {
  return found(
    list?.find((it) => parts.every((part) => [...(it.when ?? []), ...(it.effects ?? [])].some((e) => matches(e, part)))),
    `entry with ${JSON.stringify(parts)}`,
  );
}

/** Every non-empty `say` and `caption` string in a part of the story, in order; there is always one. */
export function linesOf(part: unknown): string[] {
  const collect = (value: unknown): string[] => {
    if (typeof value !== 'object' || value === null) return [];
    if (Array.isArray(value)) return value.flatMap(collect);
    return Object.entries(value).flatMap(([key, v]) =>
      (key === 'say' || key === 'caption') && typeof v === 'string' && v.trim() !== '' ? [v] : collect(v),
    );
  };
  const lines = collect(part);
  found(lines[0], `line in ${JSON.stringify(part)?.slice(0, 200)}`);
  return lines;
}

/** The `index`-th line from `linesOf(part)` (negative indexes from the end); throws when missing. */
export function lineAt(part: unknown, index: number): string {
  const lines = linesOf(part);
  const resolved = index < 0 ? lines.length + index : index;
  return nonEmpty(lines[resolved], `line at index ${index} (only ${lines.length})`);
}
