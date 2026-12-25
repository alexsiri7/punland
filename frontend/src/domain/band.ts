import type { Condition, Content, Plays, StageClip } from './content';

/** Minimum and maximum length of a band name after trimming (schema 1.50, #602). */
export const BAND_NAME_MIN = 1;
export const BAND_NAME_MAX = 24;
/** Text substituted for `{band}` while the band has not been named yet. */
export const BAND_NAME_FALLBACK = 'the band';
/** Placeholder label shown on the feed banner while the band is unnamed. */
export const BAND_BANNER_DEFAULT = '[BAND NAME]';
/** Allowed characters in a band name: letters, digits, spaces and basic punctuation. */
export const BAND_NAME_PATTERN = /^[\p{L}\p{N} .,'’&!?():/+_-]+$/u;

export type BandNameCheck = { ok: true; name: string } | { ok: false; error: string };

/**
 * Validates and trims a candidate band name (schema 1.50, #602):
 * 1–24 characters after trimming, letters/digits/spaces/basic punctuation, non-empty.
 */
export function validateBandName(raw: string): BandNameCheck {
  const name = raw.trim();
  if (name.length < BAND_NAME_MIN) return { ok: false, error: 'Enter a band name.' };
  if (name.length > BAND_NAME_MAX) {
    return { ok: false, error: `Band name must be at most ${BAND_NAME_MAX} characters.` };
  }
  if (!BAND_NAME_PATTERN.test(name)) {
    return { ok: false, error: 'Use letters, numbers, spaces and basic punctuation only.' };
  }
  return { ok: true, name };
}

/** Names of acts already on the chart that a new band is refused, compared without "the", case and symbols. */
const TAKEN_BAND_NAMES: Readonly<Record<string, string>> = {
  beetles: "The Beetles are taken. They've got six legs each. I'm not arguing with that many legs.",
};

/** A name typed for the band: `validateBandName`, and refused with a line when another act has it. */
export function checkNewBandName(raw: string): BandNameCheck {
  const check = validateBandName(raw);
  if (!check.ok) return check;
  const key = check.name.toLowerCase().replace(/^the\s+/, '').replace(/[^\p{L}\p{N}]/gu, '');
  const error = Object.hasOwn(TAKEN_BAND_NAMES, key) ? TAKEN_BAND_NAMES[key] : undefined;
  return error === undefined ? check : { ok: false, error };
}

/** Whether `value` is a valid band name string (for save validation). */
export function isValidBandName(value: unknown): value is string {
  return typeof value === 'string' && validateBandName(value).ok;
}

/** Replaces `{band}` with the band's name, or `"the band"` while unnamed. */
export function withBandName(text: string, bandName: string | undefined): string {
  if (!text.includes('{band}')) return text;
  const trimmed = bandName?.trim();
  return text.replaceAll('{band}', trimmed && trimmed.length > 0 ? trimmed : BAND_NAME_FALLBACK);
}

/** Formats the online page banner's subtitle with live followers (and posts when given; schema 1.56, #598 / #608). */
export function formatBandSub(followers: number, posts?: number): string {
  const count = Math.max(0, Math.round(Number.isFinite(followers) ? followers : 0));
  const f = `${count} ${count === 1 ? 'FOLLOWER' : 'FOLLOWERS'}`;
  if (posts === undefined) return f;
  const pCount = Math.max(0, Math.round(Number.isFinite(posts) ? posts : 0));
  return `${f} · ${pCount} ${pCount === 1 ? 'POST' : 'POSTS'}`;
}

/**
 * The likes on the band's page: every follower likes the page and each post on it, so they start
 * at none with no followers and grow with both.
 */
export function pageLikes(followers: number, posts: number): number {
  const f = Math.max(0, Math.round(Number.isFinite(followers) ? followers : 0));
  const p = Math.max(0, Math.round(Number.isFinite(posts) ? posts : 0));
  return f * (p + 1);
}

/** The like counter's number: in full below ten thousand, then 12.3K and 4.5M. */
export function formatLikes(likes: number): string {
  const n = Math.max(0, Math.round(Number.isFinite(likes) ? likes : 0));
  if (n < 10_000) return String(n);
  if (n < 1_000_000) return `${(Math.floor(n / 100) / 10).toFixed(n < 100_000 ? 1 : 0)}K`;
  return `${(Math.floor(n / 100_000) / 10).toFixed(1)}M`;
}

/** A character in the band and the instrument they play in it. */
export interface BandMember {
  character: string;
  instrument: string;
}

/** What the character plays of the instrument, if they play it. */
export function playsOf(content: Content, character: string, instrument: string): Plays | undefined {
  const plays = Object.hasOwn(content.characters, character) ? content.characters[character]!.plays : undefined;
  return plays?.find((p) => p.instrument === instrument);
}

/** Whether a band condition holds of `band`. */
export function bandHolds(
  content: Content,
  band: readonly BandMember[],
  condition: Extract<Condition, { inBand: string } | { bandHas: string } | { bandSize: object }>,
): boolean {
  if ('inBand' in condition) return band.some((m) => m.character === condition.inBand);
  if ('bandHas' in condition) {
    const skill = condition.skill ?? 0;
    return band.some(
      (m) => m.instrument === condition.bandHas && (playsOf(content, m.character, m.instrument)?.skill ?? 0) >= skill,
    );
  }
  const { atLeast = 0, atMost = Infinity } = condition.bandSize;
  return band.length >= atLeast && band.length <= atMost;
}

/**
 * The stage loop `character` plays in the pose `play`: the `clip` of the instrument they play in
 * `band`, if they are in it and it has one.
 */
export function stageClip(content: Content, band: readonly BandMember[], character: string): StageClip | undefined {
  const member = band.find((m) => m.character === character);
  return member && Object.hasOwn(content.instruments, member.instrument) ? content.instruments[member.instrument]!.clip : undefined;
}
