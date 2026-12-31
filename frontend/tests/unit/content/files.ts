import type { ContentFiles } from '../../../src/content';
import type { Content, Goal } from '../../../src/domain';
import { found, having, lineAt, linesOf, nonEmpty } from '../../support/story';

export { found, having, lineAt, linesOf, nonEmpty };

/** Every content file under src/ (section 2: content/ and the assets/ registry), by its path under src/, a sheet's by its path in a bundle. */
export const contentFiles: ContentFiles = Object.fromEntries(
  Object.entries(
    import.meta.glob(['/src/content/**/*.json', '/src/assets/**/*.json'], { eager: true, import: 'default' }),
  ).map(([path, data]) => [path.replace(/^\/src\/(content\/(?=characters\/))?/, ''), data]),
);

// Lookups by id, so that a test names the part of the story it is about and never quotes its text:
// rewording a line in Annie must not fail a test. Each throws on what the story no longer has.

export const hotspotIn = (content: Content, room: string, id: string) =>
  found(content.rooms[room]?.hotspots.find((h) => h.id === id), `hotspot ${room}/${id}`);

export const triggerIn = (content: Content, character: string, id: string) =>
  found(content.characters[character]?.triggers?.find((t) => t.id === id), `trigger ${character}/${id}`);

export function goalIn(content: Content, id: string): Goal {
  const all = (goals: readonly Goal[]): Goal[] => goals.flatMap((g) => [g, ...all(g.goals ?? [])]);
  return found(content.acts.flatMap((act) => all(act.goals)).find((g) => g.id === id), `goal ${id}`);
}

/** Matches `text` as the player reads it, with anything where the game fills in a `{band}` or a `{stat:...}`. */
export const asPlayed = (text: string) =>
  new RegExp(`^${text.split(/\{[^}]+\}/).map((s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('.+')}$`, 's');
