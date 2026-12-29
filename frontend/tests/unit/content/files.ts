import type { ContentFiles } from '../../../src/content';
import type { Content, Goal } from '../../../src/domain';

/** Every content file under src/ (section 2: content/ and the assets/ registry), by its path under src/. */
export const contentFiles: ContentFiles = Object.fromEntries(
  Object.entries(
    import.meta.glob(['/src/content/**/*.json', '/src/assets/**/*.json'], { eager: true, import: 'default' }),
  ).map(([path, data]) => [path.replace(/^\/src\//, ''), data]),
);

// Lookups by id, so that a test names the part of the story it is about and never quotes its text:
// rewording a line in Annie must not fail a test. Each throws on what the story no longer has.

function found<T>(it: T | undefined, what: string): T {
  if (it === undefined) throw new Error(`The story has no ${what}`);
  return it;
}

export const hotspotIn = (content: Content, room: string, id: string) =>
  found(content.rooms[room]?.hotspots.find((h) => h.id === id), `hotspot ${room}/${id}`);

export const triggerIn = (content: Content, character: string, id: string) =>
  found(content.characters[character]?.triggers?.find((t) => t.id === id), `trigger ${character}/${id}`);

export function goalIn(content: Content, id: string): Goal {
  const all = (goals: readonly Goal[]): Goal[] => goals.flatMap((g) => [g, ...all(g.goals ?? [])]);
  return found(content.acts.flatMap((act) => all(act.goals)).find((g) => g.id === id), `goal ${id}`);
}

const matches = (value: unknown, part: unknown): boolean =>
  typeof part === 'object' && part !== null
    ? typeof value === 'object' && value !== null && Object.entries(part).every(([k, v]) => matches((value as Record<string, unknown>)[k], v))
    : value === part;

/** The first of `list` (a hotspot's interactions, a room's starts) with each of `parts` among its conditions and effects. */
export function having<T extends { when?: readonly object[]; effects: readonly object[] }>(
  list: readonly T[] | undefined,
  ...parts: readonly object[]
): T {
  return found(
    list?.find((it) => parts.every((part) => [...(it.when ?? []), ...it.effects].some((e) => matches(e, part)))),
    `entry with ${JSON.stringify(parts)}`,
  );
}

/** Every line said and caption shown in a part of the story, in order; there is always one. */
export function linesOf(part: unknown): string[] {
  const collect = (value: unknown): string[] => {
    if (typeof value !== 'object' || value === null) return [];
    if (Array.isArray(value)) return value.flatMap(collect);
    return Object.entries(value).flatMap(([key, v]) =>
      (key === 'say' || key === 'caption') && typeof v === 'string' ? [v] : collect(v),
    );
  };
  const lines = collect(part);
  found(lines[0], `line in ${JSON.stringify(part)?.slice(0, 200)}`);
  return lines;
}

/** Matches `text` as the player reads it, with anything where the game fills in a `{band}` or a `{stat:...}`. */
export const asPlayed = (text: string) =>
  new RegExp(`^${text.split(/\{[^}]+\}/).map((s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.+')}$`, 's');
