import type { Content } from '../domain/content';
import { type ContentFiles, type ContentIssue, readContent } from './validate';

export type { ContentFiles, ContentIssue, ContentResult, ReadOptions } from './validate';
export { CONDITIONS, readContent, validateContent } from './validate';
export { validateOfflineNavigability } from './offline';
export { MANIFEST_FILE, type Manifest, readManifest, SUPPORTED_SCHEMA } from './manifest';
export {
  type CharacterSheet,
  SHEET_FILE,
  type SheetBrief,
  type SheetGoal,
  type SheetKnowledge,
  type SheetMustSay,
  type SheetQuestion,
  type SheetTrigger,
} from './sheets';

/**
 * The content files here (worlds.json, items.json, characters.json, objects.json, stats.json,
 * acts.json, rooms/<room>.json), by their path under src/, and the character sheets
 * (characters/<id>.json), by the path a bundle has them at (`SHEET_FILE`).
 */
const files: ContentFiles = Object.fromEntries(
  Object.entries(import.meta.glob('./**/*.json', { eager: true, import: 'default' })).map(([path, data]) => [
    path.replace(/^\.\/characters\//, 'characters/').replace(/^\.\//, 'content/'),
    data,
  ]),
);

/**
 * The worlds, rooms, items, characters, objects, stats and acts, checked, with what the validator warns the
 * story's author of: the real content files, or `given` in their place.
 * Content that doesn't hold together throws, listing every problem by file and field.
 */
export function readBuiltIn(given: ContentFiles = files): { content: Content; warnings: readonly ContentIssue[] } {
  const { content, issues, warnings } = readContent(given);
  if (content) return { content, warnings };
  const problems = issues.map(({ file, field, message }) => `  ${file}${field ? ` ${field}` : ''}: ${message}`);
  throw new Error(`The content doesn't hold together:\n${problems.join('\n')}`);
}

/** readBuiltIn's content alone. */
export function loadContent(given?: ContentFiles): Content {
  return readBuiltIn(given).content;
}
