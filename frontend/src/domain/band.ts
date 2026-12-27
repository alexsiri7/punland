import type { Condition, Content, Plays, StageClip } from './content';
import type { FloorPoint } from './geometry';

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

/** Identifier used for the protagonist on the Band Lineup stage plot. */
export const PROTAGONIST_STAGE_ID = 'player' as const;

/**
 * The six stage positions on the Band Page rearrangement plot: front line (closest to the crowd)
 * and back line. Order matches left-to-right visual scanning from front to back.
 */
export const STAGE_SLOTS = [
  'front-left',
  'front-center',
  'front-right',
  'back-left',
  'back-center',
  'back-right',
] as const;

export type StageSlot = (typeof STAGE_SLOTS)[number];

/** Human-readable labels for each stage position. */
export const STAGE_SLOT_LABELS: Readonly<Record<StageSlot, string>> = {
  'front-left': 'Front Left',
  'front-center': 'Front Center',
  'front-right': 'Front Right',
  'back-left': 'Back Left',
  'back-center': 'Back Center',
  'back-right': 'Back Right',
};

/** Room id of the physical 3D Band Stage in the Online World. */
export const BAND_STAGE_ROOM = 'band-stage' as const;

/** Exact floor coordinates (metres, `y` = scene `z`) of each physical stage spot in `scene/band-stage`. */
export const STAGE_SPOT_COORDS: Readonly<Record<StageSlot, FloorPoint>> = {
  'front-left': { x: -1.85, y: -1.2 },
  'front-center': { x: 0, y: -1.1 },
  'front-right': { x: 1.85, y: -1.2 },
  'back-left': { x: -2.05, y: -2.35 },
  'back-center': { x: 0, y: -2.45 },
  'back-right': { x: 2.05, y: -2.35 },
};

/** Hotspot / scene-node id (`hit_slot-*`) for a physical stage spot in `scene/band-stage`. */
export function stageSlotHotspotId(slot: StageSlot): string {
  return `slot-${slot}`;
}

/** Default fill priority when assigning stage positions to performers without a saved slot. */
const STAGE_SLOT_PRIORITY: readonly StageSlot[] = [
  'front-center',
  'front-left',
  'front-right',
  'back-center',
  'back-left',
  'back-right',
];

/** Whether `value` is a known stage position id. */
export function isStageSlot(value: unknown): value is StageSlot {
  return typeof value === 'string' && (STAGE_SLOTS as readonly string[]).includes(value);
}

/**
 * Resolves a complete, collision-free stage position map for the protagonist (`'player'`) and every
 * current band member (up to `STAGE_SLOTS.length` performers). Valid saved slots are preserved;
 * unplaced performers fill remaining slots in natural stage priority order.
 */
export function resolveStagePositions(
  band: readonly BandMember[],
  saved?: Readonly<Record<string, StageSlot>>,
): Record<string, StageSlot> {
  const performers = [PROTAGONIST_STAGE_ID, ...band.map((m) => m.character)].slice(0, STAGE_SLOTS.length);
  const resolved: Record<string, StageSlot> = {};
  const taken = new Set<StageSlot>();

  if (saved) {
    for (const id of performers) {
      const slot = Object.hasOwn(saved, id) ? saved[id] : undefined;
      if (slot && isStageSlot(slot) && !taken.has(slot)) {
        resolved[id] = slot;
        taken.add(slot);
      }
    }
  }

  for (const id of performers) {
    if (Object.hasOwn(resolved, id)) continue;
    const free = STAGE_SLOT_PRIORITY.find((s) => !taken.has(s));
    if (!free) break;
    resolved[id] = free;
    taken.add(free);
  }

  return resolved;
}

/** Where the band past the six stage spots stands in `scene/band-stage`, in band order: the gaps between the spots. */
const STAGE_OVERFLOW_COORDS: readonly FloorPoint[] = [
  { x: 0.95, y: -2.4 },
  { x: -0.95, y: -2.4 },
  { x: 0.95, y: -1.4 },
  { x: -0.95, y: -1.4 },
  { x: 2.95, y: -1.75 },
  { x: -2.95, y: -1.75 },
  { x: 0.5, y: -1.85 },
];

/** Where every performer stands on the Band Stage: on their stage spot, or in a gap of their own once all six are taken. */
export function stageCoords(
  band: readonly BandMember[],
  saved?: Readonly<Record<string, StageSlot>>,
): Record<string, FloorPoint> {
  const slots = resolveStagePositions(band, saved);
  const coords: Record<string, FloorPoint> = {};
  for (const [id, slot] of Object.entries(slots)) coords[id] = { ...STAGE_SPOT_COORDS[slot] };
  const rest = band.map((m) => m.character).filter((id) => !Object.hasOwn(slots, id));
  rest.slice(0, STAGE_OVERFLOW_COORDS.length).forEach((id, i) => {
    coords[id] = { ...STAGE_OVERFLOW_COORDS[i]! };
  });
  return coords;
}

/**
 * Moves `member` (`'player'` or a recruited character) to `slot`. If another performer already
 * stands in `slot`, the two swap positions. Returns `null` if `member` is not on stage, `slot` is
 * invalid, or `member` is already in `slot`.
 */
export function moveStageMember(
  band: readonly BandMember[],
  saved: Readonly<Record<string, StageSlot>> | undefined,
  member: string,
  slot: StageSlot,
): { positions: Record<string, StageSlot>; swapped?: string } | null {
  if (!isStageSlot(slot)) return null;
  const positions = resolveStagePositions(band, saved);
  if (!Object.hasOwn(positions, member)) return null;
  const from = positions[member]!;
  if (from === slot) return null;

  const occupant = Object.entries(positions).find(([id, s]) => id !== member && s === slot)?.[0];
  const next: Record<string, StageSlot> = { ...positions, [member]: slot };
  if (occupant !== undefined) {
    next[occupant] = from;
    return { positions: next, swapped: occupant };
  }
  return { positions: next };
}

/**
 * Returns performer ids (`'player'` and band members) ordered by their stage slot (front-left to
 * back-right). Useful for reflecting stage layout in visual summaries and band page frames.
 */
export function orderedStagePerformers(
  band: readonly BandMember[],
  saved?: Readonly<Record<string, StageSlot>>,
): string[] {
  const positions = resolveStagePositions(band, saved);
  return STAGE_SLOTS.flatMap((slot) => {
    const found = Object.entries(positions).find(([, s]) => s === slot)?.[0];
    return found !== undefined ? [found] : [];
  });
}

export type InstrumentFit = 'star' | 'solid' | 'rough' | 'clash';

/** Qualitative fit rating for a character's skill on an instrument (1–5, or 0 if unable). */
export function instrumentFit(skill: number): InstrumentFit {
  if (skill >= 4) return 'star';
  if (skill === 3) return 'solid';
  if (skill >= 1) return 'rough';
  return 'clash';
}

export type InstrumentCheck = { ok: true; skill: number } | { ok: false; skill: 0; reason: string };

/**
 * Checks whether a character can play `instrument` right now, including story-gated instruments
 * (e.g. Jimi Hen-dricks won't play lead guitar until her red guitar is redeemed).
 */
export function canPlayInstrument(
  content: Content,
  state: { flags: Readonly<Record<string, unknown>> },
  character: string,
  instrument: string,
): InstrumentCheck {
  const charName = Object.hasOwn(content.characters, character) ? content.characters[character]!.name : character;
  const instName = Object.hasOwn(content.instruments, instrument) ? content.instruments[instrument]!.name : instrument;
  const plays = playsOf(content, character, instrument);
  if (!plays) {
    return { ok: false, skill: 0, reason: `${charName} doesn't play ${instName.toLowerCase()}.` };
  }
  if (character === 'jimi-hendricks' && instrument === 'lead-guitar' && state.flags['jimi-plays-lead'] !== true) {
    return {
      ok: false,
      skill: 0,
      reason: "Jimi won't touch lead guitar until she gets her own red guitar back.",
    };
  }
  return { ok: true, skill: plays.skill };
}

/**
 * Instruments relevant to the current band's rack: every instrument at least one recruited band
 * member can play (or is currently assigned to), in content order.
 */
export function playableInstrumentsOfBand(content: Content, band: readonly BandMember[]): string[] {
  const set = new Set<string>();
  for (const member of band) {
    set.add(member.instrument);
    const plays = Object.hasOwn(content.characters, member.character) ? content.characters[member.character]!.plays : undefined;
    if (plays) {
      for (const p of plays) set.add(p.instrument);
    }
  }
  return Object.keys(content.instruments).filter((id) => set.has(id));
}

export interface BandHarmony {
  /** Average skill across current band members (0 if solo). */
  averageSkill: number;
  /** Whether someone in the band plays drums or hand drums. */
  hasRhythm: boolean;
  /** Whether someone in the band plays bass or double bass. */
  hasBass: boolean;
  /** Whether someone in the band sings vocals. */
  hasVocals: boolean;
  /** Instruments currently played by more than one band member. */
  duplicates: string[];
  /** Concise, player-friendly stage verdict line. */
  verdict: string;
}

/** Computes live musical harmony and arrangement feedback for the Band Lineup stage UI. */
export function bandHarmony(
  content: Content,
  state: { band: readonly BandMember[]; flags: Readonly<Record<string, unknown>> },
): BandHarmony {
  const { band } = state;
  if (band.length === 0) {
    return {
      averageSkill: 0,
      hasRhythm: false,
      hasBass: false,
      hasVocals: false,
      duplicates: [],
      verdict: 'Just you and your guitar for now — recruit musicians around Punland to fill the stage.',
    };
  }

  let totalSkill = 0;
  let weakMember: { name: string; instrument: string } | undefined;
  const counts = new Map<string, number>();

  for (const m of band) {
    const skill = playsOf(content, m.character, m.instrument)?.skill ?? 0;
    totalSkill += skill;
    counts.set(m.instrument, (counts.get(m.instrument) ?? 0) + 1);
    if (skill <= 2 && !weakMember) {
      const name = Object.hasOwn(content.characters, m.character) ? content.characters[m.character]!.name : m.character;
      const inst = Object.hasOwn(content.instruments, m.instrument) ? content.instruments[m.instrument]!.name : m.instrument;
      weakMember = { name, instrument: inst.toLowerCase() };
    }
  }

  const averageSkill = Math.round((totalSkill / band.length) * 10) / 10;
  const hasRhythm = band.some((m) => m.instrument === 'drums' || m.instrument === 'hand-drums');
  const hasBass = band.some((m) => m.instrument === 'bass' || m.instrument === 'double-bass');
  const hasVocals = band.some((m) => m.instrument === 'vocals');
  const duplicates = [...counts.entries()].filter(([, n]) => n > 1).map(([id]) => id);

  let verdict: string;
  if (weakMember) {
    verdict = `${weakMember.name} is rough on ${weakMember.instrument} — try dragging a stronger instrument fit.`;
  } else if (duplicates.length > 0) {
    const dupName = Object.hasOwn(content.instruments, duplicates[0]!)
      ? content.instruments[duplicates[0]!]!.name.toLowerCase()
      : duplicates[0]!;
    verdict = `Doubled up on ${dupName} — spreading instruments out makes the sound fuller.`;
  } else if (band.length >= 2 && !hasRhythm) {
    verdict = "Nobody's keeping a beat — try putting someone on drums or hand drums.";
  } else if (band.length >= 2 && !hasBass) {
    verdict = 'Sound is thin underneath — bass or double bass would anchor the stage.';
  } else if (averageSkill >= 4) {
    verdict = 'Electric lineup — everyone is locked in on their best chops!';
  } else {
    verdict = 'Solid stage balance. Drag performers or instruments anytime to tweak the sound.';
  }

  return { averageSkill, hasRhythm, hasBass, hasVocals, duplicates, verdict };
}
