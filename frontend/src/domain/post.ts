import type { Content, Effect, Hotspot, Interaction } from './content';
import type { GameState } from './state';

/**
 * What a post's photo shows (worlds spec, "A post's photo"): the characters it is about, as
 * portraits; the band, as the band's faces; the band's group chat, as the members in it, who wrote
 * its messages (bandChatters); a placed object, drawn on its own; or, for a look at a
 * part of the scene that names nobody, that part of the scene. Never just the room around it.
 */
export type PostSubject =
  | { characters: readonly string[] }
  | { band: true }
  | { bandChat: true }
  | { object: string }
  | { node: string };

/** Words that make a line about the player's band: its name, or "the band", "our", "us"... */
const BAND_WORDS = /\{band\}|\bband'?s?\b|\bours?\b|\bus\b|\bwe\b|\blikes\b/iu;

/** Words that make a line about the band's group chat, whose messages the members wrote. */
const BAND_CHAT = /(?:\{band\}|\bband)(?:['’]?s)? group chat\b/iu;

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
    if (!character.model || character.model === content.protagonist?.model) continue;
    // By name, or by what the player calls it before then (the bartender, Nina, schema 1.65).
    for (const called of [character.name, character.stranger]) {
      const name = called?.trim();
      if (!name) continue;
      const handle = name.replace(/[^\p{L}\p{N}]/gu, '');
      // By name, by handle (@RubyRadish), or inside a hashtag (#FindTheSongMaster).
      const pattern = new RegExp(
        `(^|${notWord})(?:${escape(name)}(?=$|${notWord})|@${escape(handle)}(?=$|${notWord})|#[\\p{L}\\p{N}]*${escape(handle)})`,
        'iu',
      );
      const match = pattern.exec(line);
      if (match) found.push({ id, at: match.index + match[1]!.length, length: name.length });
    }
  }
  found.sort((a, b) => a.at - b.at || b.length - a.length);
  // Of two names that start at once (Bob, Bob Marrow), only the longer; each character once.
  const ids = found.filter((f, i) => i === 0 || f.at !== found[i - 1]!.at).map((f) => f.id);
  return [...new Set(ids)];
}

/** The lines the player says in `effects`, as written. */
function playerLines(effects: readonly Effect[]): string[] {
  return effects.flatMap((effect) => ('say' in effect && effect.by === undefined ? [effect.say] : []));
}

/**
 * The subject of a post made by looking at `hotspot` with `interaction` (worlds spec, "A post's
 * photo"): a character looked at, with whoever the line that names it names with it; else the
 * members in the band's group chat, when a line is about it, whoever else is named after; else the
 * characters named in the first of its lines that names any (Starchy & Husk on their ad, the Song
 * Master on a story about him); else the object looked at; else the band, when a line is about
 * the band; else, on a part of the scene, whoever its other looks in the same act are about; else
 * the part of the scene itself. Null only for a hotspot that is none of those.
 */
export function postSubject(
  content: Pick<Content, 'characters' | 'objects' | 'protagonist'>,
  hotspot: Pick<Hotspot, 'target'> & Partial<Pick<Hotspot, 'interactions'>>,
  interaction: Pick<Interaction, 'effects'> & Partial<Pick<Interaction, 'when' | 'verb'>>,
  inherited = false,
): PostSubject | null {
  const lines = playerLines(interaction.effects);
  const named = namedBy(content, interaction);
  const target = hotspot.target;
  // A character looked at is the post's subject, with whoever its lines name with it (Starchy & Husk).
  if ('entity' in target && Object.hasOwn(content.characters, target.entity)) {
    const character = content.characters[target.entity]!;
    // The player's own stand-in (the wanted cat): the player.
    if (character.model === content.protagonist?.model) return { characters: ['player'] };
    if (!character.model) return null;
    return { characters: named.includes(target.entity) ? named : [target.entity] };
  }
  if (lines.some((line) => BAND_CHAT.test(line))) return { bandChat: true };
  if (named.length > 0) return { characters: named };
  if ('entity' in target) {
    if (Object.hasOwn(content.objects, target.entity)) return { object: target.entity };
    return lines.some((line) => BAND_WORDS.test(line)) ? { band: true } : null;
  }
  if (lines.some((line) => BAND_WORDS.test(line))) return { band: true };
  // What holds the message (the pigeonholes, the stories rack) is never the point: a look that
  // names nobody is about whoever this spot's other looks in the same act (or, with no act, the
  // others with none) are about: the red stain is the Song Master's, the answered fan mail Ruby's.
  if (!inherited) {
    const act = actOf(interaction);
    for (const other of hotspot.interactions ?? []) {
      if (other === interaction || other.verb !== 'look' || other.item !== undefined || actOf(other) !== act) continue;
      const theirs = postSubject(content, { target }, other, true);
      if (theirs && ('characters' in theirs || 'band' in theirs || 'bandChat' in theirs)) return theirs;
    }
  }
  if ('node' in target) return { node: target.node };
  return null;
}

/**
 * Whether a look carries a message (worlds spec, "A message is in its post"): a post, ad, comment
 * or headline the player reads (a `caption`), or a line someone else posted (a `say` with a `by`).
 * Its post shows the message in the picture, and the player's own lines are said over his head.
 */
export function postMessage(interaction: Pick<Interaction, 'effects'>): boolean {
  return interaction.effects.some((effect) => 'caption' in effect || ('say' in effect && effect.by !== undefined && effect.by !== 'player'));
}

/**
 * The characters named first in a look: by the first of its lines or captions (an ad's text) that
 * names any, or whoever posted a message in it (a `say` by them), whichever comes first.
 */
function namedBy(content: Pick<Content, 'characters' | 'protagonist'>, interaction: Pick<Interaction, 'effects'>): string[] {
  for (const effect of interaction.effects) {
    if ('say' in effect && effect.by !== undefined && effect.by !== 'player') {
      if (Object.hasOwn(content.characters, effect.by) && content.characters[effect.by]!.model) return [effect.by];
      continue;
    }
    const text = 'say' in effect ? effect.say : 'caption' in effect ? effect.caption : undefined;
    const named = text === undefined ? [] : namedIn(content, text);
    if (named.length > 0) return named;
  }
  return [];
}

/**
 * Who wrote in the band's group chat: the members, not the player; once nobody is in the band,
 * whoever the story took out of it: each watch's `leave` whose flag, set with it, holds (Bark's
 * poaching). Read from the flags, so a game started after the break-up knows them too.
 */
export function bandChatters(content: Pick<Content, 'watches'>, state: Pick<GameState, 'band' | 'flags'>): string[] {
  if (state.band.length > 0) return state.band.map((member) => member.character);
  const gone = content.watches.flatMap(({ effects }) => {
    const flags = effects.flatMap((e) => ('set' in e && e.to === true ? [e.set] : []));
    if (flags.length === 0 || !flags.every((flag) => state.flags[flag] === true)) return [];
    return effects.flatMap((e) => ('leave' in e ? [e.leave] : []));
  });
  return [...new Set(gone)];
}

/** Whether the band's page shows nobody, in its photo frames or its posts: in Act 3 the band has left and the player is wanted. */
export function bandPageEmptied(state: Pick<GameState, 'act'>): boolean {
  return state.act === '3';
}

/** The act a look's conditions hold it to, if they name one at the top. */
function actOf(interaction: Partial<Pick<Interaction, 'when'>>): string | undefined {
  for (const condition of interaction.when ?? []) if ('act' in condition) return String(condition.act);
  return undefined;
}
