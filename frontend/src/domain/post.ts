import type { Content, Effect, Hotspot, Interaction } from './content';

/**
 * What a post's photo shows (worlds spec, "A post's photo"): the characters it is about, as
 * portraits; the band, as the band's faces; a placed object, drawn on its own; or, for a look at a
 * part of the scene that names nobody, that part of the scene. Never just the room around it.
 */
export type PostSubject =
  | { characters: readonly string[] }
  | { band: true }
  | { object: string }
  | { node: string };

/** Words that make a line about the player's band: its name, or "the band", "our", "us"... */
const BAND_WORDS = /\{band\}|\bband'?s?\b|\bours?\b|\bus\b|\bwe\b/iu;

const escape = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const notWord = '[^\\p{L}\\p{N}]';

/**
 * The characters `line` names, by name or by online handle (`@RubyRadish` for Ruby Radish), in
 * the order they come, the longest name where two start at once. The protagonist's own stand-ins
 * (a character with the protagonist's model) are not a subject.
 */
export function namedIn(content: Pick<Content, 'characters' | 'protagonist'>, line: string): string[] {
  const found: { id: string; at: number; length: number }[] = [];
  for (const [id, character] of Object.entries(content.characters)) {
    const name = character.name?.trim();
    if (!name || !character.model || character.model === content.protagonist?.model) continue;
    const handle = name.replace(/[^\p{L}\p{N}]/gu, '');
    // By name, by handle (@RubyRadish), or inside a hashtag (#FindTheSongMaster).
    const pattern = new RegExp(
      `(^|${notWord})(?:${escape(name)}(?=$|${notWord})|@${escape(handle)}(?=$|${notWord})|#[\\p{L}\\p{N}]*${escape(handle)})`,
      'iu',
    );
    const match = pattern.exec(line);
    if (match) found.push({ id, at: match.index + match[1]!.length, length: name.length });
  }
  found.sort((a, b) => a.at - b.at || b.length - a.length);
  // Of two names that start at once (Bob, Bob Marrow), only the longer.
  return found.filter((f, i) => i === 0 || f.at !== found[i - 1]!.at).map((f) => f.id);
}

/** The lines the player says in `effects`, as written. */
function playerLines(effects: readonly Effect[]): string[] {
  return effects.flatMap((effect) => ('say' in effect && effect.by === undefined ? [effect.say] : []));
}

/**
 * The subject of a post made by looking at `hotspot` with `interaction` (worlds spec, "A post's
 * photo"): a character looked at, with whoever the line that names it names with it; else the
 * characters named in the first of its lines that names any (Starchy & Husk on their ad, the Song
 * Master on a story about him); else the band, when a line is about the band; else what the
 * hotspot is: its object, or the part of the scene it is. Null only for a hotspot that is none of
 * those.
 */
export function postSubject(
  content: Pick<Content, 'characters' | 'objects' | 'protagonist'>,
  hotspot: Pick<Hotspot, 'target'>,
  interaction: Pick<Interaction, 'effects'>,
): PostSubject | null {
  const lines = playerLines(interaction.effects);
  // A caption on the look (an ad's text) names who the post is about as well as a line does.
  const captions = interaction.effects.flatMap((effect) => ('caption' in effect ? [effect.caption] : []));
  const named = [...lines, ...captions].map((line) => namedIn(content, line)).find((ids) => ids.length > 0) ?? [];
  const target = hotspot.target;
  // A character looked at is the post's subject, with whoever its lines name with it (Starchy & Husk).
  if ('entity' in target && Object.hasOwn(content.characters, target.entity)) {
    const character = content.characters[target.entity]!;
    // The player's own stand-in (the wanted cat): the player.
    if (character.model === content.protagonist?.model) return { characters: ['player'] };
    if (!character.model) return null;
    return { characters: named.includes(target.entity) ? named : [target.entity] };
  }
  if (named.length > 0) return { characters: named };
  if (lines.some((line) => BAND_WORDS.test(line))) return { band: true };
  if ('entity' in target) return Object.hasOwn(content.objects, target.entity) ? { object: target.entity } : null;
  if ('node' in target) return { node: target.node };
  return null;
}
