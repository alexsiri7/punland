import { allHold } from './conditions';
import type { CharacterId, Content, Hotspot } from './content';
import type { GameState } from './state';

/**
 * Names the player has yet to hear (scenes spec, "Strangers until they say their name", schema
 * 1.65): a character with a `stranger` description is called by it, on hover, on its hotspot's
 * button and over the conversation panel, until its name is said in a line the player hears
 * (by the character itself or by anyone else). A character without one is known by name from the start.
 */

/** Words before a name that don't make it on their own: "Mr" isn't Mr P. Ano. */
const TITLES: ReadonlySet<string> = new Set(['the', 'mr', 'mrs', 'ms', 'miss', 'dr', 'sir', 'lady', 'lord', 'colonel', 'captain']);

const escape = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/** A word or words, whole, in a line: not inside another word ("Husk" isn't in "Husky"). */
const wholeIn = (words: string, line: string, caseSensitive: boolean): boolean =>
  new RegExp(`(?<![\\p{L}\\p{N}'’-])${escape(words)}(?![\\p{L}\\p{N}-])`, caseSensitive ? 'u' : 'iu').test(line);

/**
 * Whether a line says a name: the whole name in any case, or with its hyphens as spaces or
 * dropped ("Kurt Cobbain" for "Kurt Cobb-ain"), or its first word, capitalised as in the name
 * (so "Egg Sheeran"'s "Egg" isn't an egg), unless that word is a title or shorter than three letters.
 */
export function saysName(name: string, line: string): boolean {
  const full = name.trim();
  if (full === '') return false;
  const forms = new Set([full, full.replace(/-/g, ' '), full.replace(/-/g, '')]);
  if ([...forms].some((form) => wholeIn(form, line, false))) return true;
  const first = full.split(/\s+/)[0]!;
  if (first === full || first.length < 3 || TITLES.has(first.toLowerCase().replace(/\.$/, ''))) return false;
  return wholeIn(first, line, true);
}

/** Whether the player knows a character's name: it has no `stranger` description, or its name was heard. */
export function isNamed(content: Content, state: GameState, character: CharacterId | string): boolean {
  const c = Object.hasOwn(content.characters, character) ? content.characters[character as CharacterId] : undefined;
  if (!c?.stranger) return true;
  return (state.named ?? []).includes(character);
}

/** What the player calls a character now: its name once heard, else its `stranger` description. */
export function nameOf(content: Content, state: GameState, character: CharacterId | string): string {
  const c = Object.hasOwn(content.characters, character) ? content.characters[character as CharacterId] : undefined;
  if (!c) return character;
  return isNamed(content, state, character) ? c.name : c.stranger!;
}

/** The characters still strangers to the player: they have a `stranger` description and the name wasn't heard. */
export function strangers(content: Content, state: GameState): CharacterId[] {
  return (Object.keys(content.characters) as CharacterId[]).filter((id) => !isNamed(content, state, id));
}

/** The strangers whose names a line says, in content order. */
export function namesIn(content: Content, state: GameState, line: string): CharacterId[] {
  if (line.trim() === '') return [];
  return strangers(content, state).filter((id) => saysName(content.characters[id]!.name, line));
}

/**
 * A hotspot's name as the player knows it now: the first of its `names` whose conditions hold
 * (schema 1.67), else its name; and in that, a character still a stranger is its `stranger`
 * description, wherever its name stands; and one named by that description is the character's
 * name once the player has heard it.
 */
export function hotspotName(content: Content, state: GameState, hotspot: Hotspot): string {
  const name = hotspot.names?.find((n) => allHold(content, state, n.when))?.name ?? hotspot.name;
  const target = hotspot.target;
  const entity = 'entity' in target ? target.entity : undefined;
  if (entity === undefined) return name;
  const c = Object.hasOwn(content.characters, entity) ? content.characters[entity as CharacterId] : undefined;
  if (!c?.stranger) return name;
  // Once heard, a hotspot called by the stranger description ("Bartender") goes by the name.
  if (isNamed(content, state, entity)) return name === c.stranger ? c.name : name;
  if (name === c.name) return c.stranger!;
  return name.includes(c.name) ? name.split(c.name).join(c.stranger!) : name;
}
