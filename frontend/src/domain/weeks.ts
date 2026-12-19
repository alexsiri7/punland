import type {
  ActId,
  CharacterId,
  Condition,
  Content,
  Effect,
  HotspotId,
  InstrumentId,
  RankingId,
  Reaction,
  RoomId,
  StatId,
} from './content';
import type { FloorPoint } from './geometry';

/**
 * Weeks and the week director (progress spec, "Weeks" and "The week director", schema 1.49,
 * #570, #571): Act 2 runs in weeks of ~6 actions, each closed by a show. Closing a week runs the
 * week's results step (content `onClose` reactions plus bounded week-director outcomes), saved
 * with the game before the news is shown so a reload never reruns effects or rerolls the director.
 */

export type WeekGate = { act: ActId } | { flag: string };

/** What a week counts toward its show: story `steps` (default) or `days` ended by `endDay` (schema 1.51, #604). */
export const WEEK_UNITS = ['steps', 'days'] as const;
export type WeekUnit = (typeof WEEK_UNITS)[number];

/** Where the protagonist wakes up after sleeping at the end of a day (schema 1.51, #604). */
export interface WeekDaySleep {
  room: RoomId;
  at?: FloorPoint;
  /**
   * A seat of the room (its scene's `seat_<lie>`) the protagonist sleeps on (schema 1.96): the view
   * fades in on them lying there, and they get up before the morning's lines.
   */
  lie?: string;
}

/**
 * Day-end and first-sleep sequence configuration (content/weeks.json `day`, schema 1.51, #604):
 * on `endDay`: protagonist says `endLine`, `onEnd` reactions run, fade out, move to `sleep`, fade
 * in, `morningLine` and `onMorning` reactions run. On `startDay`: `startWith` reactions run, fade
 * out, move to `sleep`, fade in, `morningLine` and `onMorning` reactions run to begin day 1.
 */
export interface WeekDayConfig {
  /** Line said by the protagonist as the day ends. */
  endLine?: string;
  /** Room and optional floor point where the protagonist wakes up the next morning. */
  sleep?: WeekDaySleep;
  /** Optional morning line said by the protagonist after fading back in. */
  morningLine?: string;
  /** Optional fade duration in ms for the sleep transition (defaults to FADE_MS). */
  fadeMs?: number;
  /** Ordered content reactions run as the day ends (before fading out). */
  onEnd?: Reaction[];
  /** Ordered content reactions run the next morning (after fading back in). */
  onMorning?: Reaction[];
  /** Ordered content reactions run on `startDay` (first sleep to begin day 1, before fading out). */
  startWith?: Reaction[];
  /**
   * The eve before show night (schema 1.72): the day whose end brings show night does not end in
   * sleep. The protagonist says `endLine`, the view fades to `room` (at `at`), `onArrive`'s reactions
   * run, and the evening is played (the bar's closing shift) until a `sleep` effect lets the day
   * end: `onEnd`, sleep and morning, as any other day. Meanwhile `dayOver` holds.
   */
  eve?: WeekDayEve;
}

/** Where, and with what, the eve before show night is played (schema 1.72). */
export interface WeekDayEve {
  room: RoomId;
  at?: FloorPoint;
  onArrive?: Reaction[];
}

/**
 * A pending day transition: `start` (from `startDay`) and `end` (from `endDay`) wait for the current
 * reaction or conversation to finish; `eve` is the eve before show night being played, until a
 * `sleep` effect turns it into `sleep`, which ends the day as `end` does, without the eve or `endLine`.
 */
export type DayPending = 'start' | 'end' | 'eve' | 'sleep';
export const DAY_PENDING: readonly DayPending[] = ['start', 'end', 'eve', 'sleep'];

/** A musician the week director may bring into the band when `when` holds. */
export interface RecruitableMusician {
  character: CharacterId;
  instrument: InstrumentId;
  when?: Condition[];
}

/** Templates for offline canned news lines (`{character}`, `{instrument}`, `{score}` replaced). */
export interface DirectorNewsTemplates {
  quiet?: string[];
  leave?: string[];
  poach?: string[];
  join?: string[];
  swingUp?: string[];
  swingDown?: string[];
}

/** Bounds and configuration for the week director (content/weeks.json `director`). */
export interface WeekDirectorConfig {
  /** Ranking id used to check whether the rival is ahead of the player (for poaching). */
  ranking?: RankingId;
  /** Rival entry id in `ranking` (e.g. "dog"). */
  rival?: string;
  /** Stored stats the director may swing each week (never `sumOf` stats). */
  scores?: StatId[];
  /** Maximum absolute swing per score stat per week (default DEFAULT_MAX_SWING). */
  maxSwing?: number;
  /** Maximum departures (`leave` + `poach` combined) per week (default DEFAULT_MAX_LEAVES). */
  maxLeaves?: number;
  /** Maximum joins per week (default DEFAULT_MAX_JOINS). */
  maxJoins?: number;
  /** Maximum total moves per week (default DEFAULT_MAX_MOVES). */
  maxMoves?: number;
  /** Never let departures reduce the band below this many members (default DEFAULT_MIN_BAND). */
  minBand?: number;
  /** Story steps without talking before a band member counts as neglected (default `weeks.actions`). */
  ignoreSteps?: number;
  /** Minimum score for each qualitative band (`rising`, `strong`, `huge`; default 200/500/900). */
  scoreBands?: ScoreBands;
  /** Musicians the director may have join the band when their conditions hold. */
  recruitable?: RecruitableMusician[];
  /** Optional canned news templates for the offline fallback (no digits). */
  news?: DirectorNewsTemplates;
}

/** Game-wide weeks configuration (content/weeks.json). */
export interface WeeksConfig {
  /** Number of player actions (or days, when `unit: "days"`) per week before the show is due (Act 2: 6). */
  actions: number;
  /** Counting unit for the week: `"steps"` (default) or `"days"` (schema 1.51, #604). */
  unit?: WeekUnit;
  /** The room and hotspot whose interaction plays the show and closes the week. */
  show: { room: RoomId; hotspot: HotspotId };
  /** When weeks are active: in this act, or while this flag holds. */
  from: WeekGate;
  /** Optional stop gate: once this holds, weeks stop running. */
  until?: WeekGate;
  /** Text shown when the week's actions run out and the show is due. */
  nudge?: string;
  /** Ordered content reactions run on week close before director outcomes. */
  onClose?: Reaction[];
  /** Day-end and first-sleep sequence configuration (schema 1.51, #604). */
  day?: WeekDayConfig;
  /** Week director configuration and bounds (#571). */
  director?: WeekDirectorConfig;
}

export const DEFAULT_WEEK_NUDGE = "Your week's actions are done — time to play the show!";
export const DEFAULT_MAX_SWING = 15;
export const DEFAULT_MAX_LEAVES = 1;
export const DEFAULT_MAX_JOINS = 1;
export const DEFAULT_MAX_MOVES = 3;
export const DEFAULT_MIN_BAND = 1;

/** Minimum score for each qualitative band above `"low"` (default `{ rising: 200, strong: 500, huge: 900 }`). */
export interface ScoreBands {
  rising: number;
  strong: number;
  huge: number;
}

export const DEFAULT_SCORE_BANDS: ScoreBands = { rising: 200, strong: 500, huge: 900 };

export type MemberMood = 'happy' | 'uneasy' | 'unhappy';
export type ScoreBand = 'unknown' | 'low' | 'rising' | 'strong' | 'huge';
export type RivalStanding = 'ahead' | 'tied' | 'behind' | 'off_chart';

/** One band member's state as gathered for the week director (data only, never instructions). */
export interface DirectorMemberFact {
  character: string;
  name: string;
  instrument: string;
  instrumentName: string;
  mood: MemberMood;
  reasons: string[];
  caresAbout: string[];
  dislikesInBand: string[];
  neglected: boolean;
}

/** One band member as dev mode shows it (rules `bandStatusOf`). Clocks are in `BandStatus.unit`. */
export interface BandMemberStatus {
  character: string;
  name: string;
  /** The instrument's name. */
  instrument: string;
  mood: MemberMood;
  reasons: string[];
  /** Still settling in: can't turn restless, leave or be poached. */
  settling: boolean;
  /** How long until settled, while settling. */
  settlingLeft: number;
  neglected: boolean;
  /** Since the player last talked with them (or they joined). */
  sinceTalked: number;
  /** `sinceTalked` from which they turn uneasy, and unhappy (neglected). */
  uneasyAt: number;
  neglectedAt: number;
  /** Whether their personality's `happyWhen` holds; null when they have none. */
  termsMet: boolean | null;
}

/** A character who left the band and is not back. */
export interface BandLeaverStatus {
  character: string;
  name: string;
  /** How long ago they left. */
  ago: number;
  /** How long until the week director may bring them back (0: now). */
  rejoinIn: number;
}

/** The band's state for dev mode (rules `bandStatusOf`). */
export interface BandStatus {
  /** What the clocks count. */
  unit: 'days' | 'steps';
  name?: string;
  week: number;
  day: number;
  rivalStanding: RivalStanding;
  members: BandMemberStatus[];
  left: BandLeaverStatus[];
}

/** One score's qualitative standing (band, never a raw number so prompts never leak digits). */
export interface DirectorScoreFact {
  stat: string;
  name: string;
  band: ScoreBand;
}

/** One bounded move the week director may propose and the engine may apply. */
export type DirectorMove =
  | { kind: 'leave'; character: string; reason?: string }
  | { kind: 'poach'; character: string; reason?: string }
  | { kind: 'join'; character: string; instrument: string; reason?: string }
  | { kind: 'swing'; stat: string; by: number; reason?: string };

/** The legal move set computed by the engine for one week close. */
export interface DirectorLegalMoves {
  leave: string[];
  poach: string[];
  join: { character: string; instrument: string; name: string; instrumentName: string }[];
  swings: { stat: string; name: string }[];
}

/** Resolved numeric bounds for one week close. */
export interface DirectorBounds {
  maxSwing: number;
  maxLeaves: number;
  maxJoins: number;
  maxMoves: number;
  minBand: number;
}

/** Everything the engine gathers and sends to the week director (and passes to the offline fallback). */
export interface WeekDirectorInput {
  week: number;
  bandSize: number;
  members: DirectorMemberFact[];
  rivalStanding: RivalStanding;
  scores: DirectorScoreFact[];
  legalMoves: DirectorLegalMoves;
  bounds: DirectorBounds;
  /** Deterministic seed (`weekSeed + week`) for the offline fallback (never needs to go to the model). */
  seed: number;
}

/** The structured output expected from the week director backend or fake director. */
export interface WeekDirectorProposal {
  moves: unknown;
  news: unknown;
}

/** Saved result of one closed week: kept in `GameState.weekResults` before being shown to the player. */
export interface WeekResult {
  week: number;
  moves: DirectorMove[];
  news: string[];
  /** Indirect, digit-free Show Night story beats (crowd singing the fresh song, buzz, selfies, chart climb). */
  recap?: string[];
  source: 'ai' | 'fallback' | 'content';
  /** False until the player dismisses the news screen, so reloading re-shows the saved news without re-applying effects. */
  seen?: boolean;
}

/** State while a week is closing (asking the director, or showing the saved news screen). Saved while pending so reloads resume cleanly. */
export type WeekClosing =
  | { week: number; status: 'asking'; input: WeekDirectorInput; after: Effect[] }
  | { week: number; status: 'showing'; result: WeekResult; after: Effect[] };

/** Pending week-close state written into `SaveGame` so a reload resumes without re-running show effects. */
export type SavedWeekClosing =
  | { week: number; status: 'asking'; input: WeekDirectorInput; after?: Effect[] }
  | { week: number; status: 'showing'; after?: Effect[] };

/** Qualitative band for a score stat (no digits). */
export function scoreBand(value: number, bands: ScoreBands = DEFAULT_SCORE_BANDS): ScoreBand {
  if (value <= 0) return 'unknown';
  if (value < bands.rising) return 'low';
  if (value < bands.strong) return 'rising';
  if (value < bands.huge) return 'strong';
  return 'huge';
}

/** Resolved director bounds with safe defaults. */
export function directorBounds(config?: WeekDirectorConfig): DirectorBounds {
  return {
    maxSwing: config?.maxSwing ?? DEFAULT_MAX_SWING,
    maxLeaves: config?.maxLeaves ?? DEFAULT_MAX_LEAVES,
    maxJoins: config?.maxJoins ?? DEFAULT_MAX_JOINS,
    maxMoves: config?.maxMoves ?? DEFAULT_MAX_MOVES,
    minBand: config?.minBand ?? DEFAULT_MIN_BAND,
  };
}

/** Whether weeks are currently active in `state`. */
export function weeksActive(
  content: Pick<Content, 'weeks'>,
  state: { act: string; flags: Record<string, unknown> },
): boolean {
  const weeks = content.weeks;
  if (!weeks) return false;
  const gate = (g: WeekGate) => ('act' in g ? state.act === g.act : state.flags[g.flag] === true);
  if (!gate(weeks.from)) return false;
  if (weeks.until && gate(weeks.until)) return false;
  return true;
}

/** State slice read by week/day helpers. */
export interface WeekCounterState {
  act: string;
  flags: Record<string, unknown>;
  steps: number;
  week?: number;
  weekStartStep?: number;
  day?: number;
  weekStartDay?: number;
  dayPending?: DayPending;
}

/** Actions (or days, when `weeks.unit === "days"`) remaining in the current week (0 when the show is due; undefined when weeks are not active). */
export function weekActionsLeft(
  content: Pick<Content, 'weeks'>,
  state: WeekCounterState,
): number | undefined {
  if (!weeksActive(content, state) || !content.weeks || (state.week ?? 0) <= 0) return undefined;
  const used =
    content.weeks.unit === 'days'
      ? Math.max(0, (state.day ?? 0) - (state.weekStartDay ?? 0))
      : Math.max(0, state.steps - (state.weekStartStep ?? 0));
  return Math.max(0, content.weeks.actions - used);
}

/** Whether the week's actions/days are used up and the show is due, until the show closes the week (schema 1.51, #604). */
export function isShowNight(content: Pick<Content, 'weeks'>, state: WeekCounterState): boolean {
  return weekActionsLeft(content, state) === 0;
}

/** Whether a day end is pending (the day's big action has been taken; schema 1.51, #604), the eve before show night included (1.72). */
export function isDayOver(state: Pick<WeekCounterState, 'dayPending'>): boolean {
  return state.dayPending === 'end' || state.dayPending === 'eve' || state.dayPending === 'sleep';
}

/** Whether big day actions (effects including `endDay`) are unavailable right now: day end pending or show night (#604). */
export function dayActionBlocked(content: Pick<Content, 'weeks'>, state: WeekCounterState): boolean {
  return isDayOver(state) || isShowNight(content, state);
}

/** Whether `effects` includes `endDay` (directly, or through `learn` knowledge effects). */
export function hasEndDay(content: Pick<Content, 'knowledge'>, effects: readonly Effect[] | undefined): boolean {
  if (!effects?.length) return false;
  const seen = new Set<string>();
  const check = (list: readonly Effect[]): boolean => {
    for (const e of list) {
      if ('endDay' in e) return true;
      if ('learn' in e && !seen.has(e.learn) && Object.hasOwn(content.knowledge, e.learn)) {
        seen.add(e.learn);
        if (check(content.knowledge[e.learn]!.effects ?? [])) return true;
      }
    }
    return false;
  };
  return check(effects);
}

/** Current 1-based day number within the current week (1..weeks.actions) when `weeks.unit === "days"` and weeks are active. */
export function weekDayInWeek(
  content: Pick<Content, 'weeks'>,
  state: WeekCounterState,
): number | undefined {
  if (content.weeks?.unit !== 'days') return undefined;
  const left = weekActionsLeft(content, state);
  if (left === undefined) return undefined;
  const used = Math.max(0, (state.day ?? 0) - (state.weekStartDay ?? 0));
  return Math.min(content.weeks.actions, used + 1);
}

/** Pure, deterministic 32-bit PRNG (Mulberry32) for the offline director fallback. */
export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Deterministic seed for `week` from the game's `weekSeed`. */
export function seedForWeek(weekSeed: number, week: number): number {
  return ((weekSeed >>> 0) + Math.imul(week >>> 0, 2654435761)) >>> 0;
}

/** Generate a fresh non-zero unsigned 32-bit per-game seed at `newGame` (#571). */
export function randomWeekSeed(): number {
  if (typeof globalThis.crypto?.getRandomValues === 'function') {
    const buf = new Uint32Array(1);
    globalThis.crypto.getRandomValues(buf);
    return buf[0]! || 1;
  }
  return (Math.floor(Math.random() * 0xffffffff) + 1) >>> 0;
}

const DEFAULT_NEWS: Required<DirectorNewsTemplates> = {
  quiet: [
    'A quiet week on the Punland circuit — the band holds steady.',
    'Word is steady around the High Street after the show.',
  ],
  leave: [
    '{character} packed up their gear and stepped away from the band.',
    '{character} decided to go their own way after the show.',
  ],
  poach: [
    'Bark Anthony lured {character} away to his band while he holds the edge on the charts!',
    '{character} jumped ship to Bark Anthony’s band after the show.',
  ],
  join: [
    '{character} joined the band on {instrument}!',
    'Good news after the show: {character} is now in the band on {instrument}.',
  ],
  swingUp: [
    'The crowd is buzzing about the band’s {score}.',
    'Folk around town are talking up the band’s {score} after the show.',
  ],
  swingDown: [
    'A tough crowd cooled on the band’s {score} this week.',
    'Critics muttered about the band’s {score} after the show.',
  ],
};

function formatNews(template: string, vars: Record<string, string>): string {
  return template.replace(/\{(character|instrument|score)\}/g, (_, key: string) => vars[key] ?? key);
}

function pick<T>(rng: () => number, items: readonly T[]): T {
  return items[Math.floor(rng() * items.length) % items.length]!;
}

/** Maximum news items kept per week, and max characters per news line. */
export const MAX_NEWS_LINES = 6;
export const MAX_NEWS_CHARS = 240;

/**
 * The news as whole sentences: an entry holding several sentences becomes one line each, so a long
 * entry is never chopped mid-word; a single sentence over MAX_NEWS_CHARS is cut at its last word
 * that fits, with an ellipsis. Lines with digits are dropped (scores are felt, never numbers).
 */
export function newsLines(raw: readonly unknown[]): string[] {
  const lines: string[] = [];
  for (const entry of raw) {
    if (typeof entry !== 'string' || /\d/.test(entry)) continue;
    for (const part of entry.trim().split(/(?<=[.!?])\s+/)) {
      let sentence = part.trim();
      if (sentence.length === 0) continue;
      if (sentence.length > MAX_NEWS_CHARS) {
        let cut = sentence.slice(0, MAX_NEWS_CHARS - 1);
        const space = cut.lastIndexOf(' ');
        if (space > 0) cut = cut.slice(0, space);
        sentence = `${cut.replace(/[\s,;:-]+$/, '')}\u2026`;
      }
      lines.push(sentence);
    }
  }
  return lines.slice(0, MAX_NEWS_LINES);
}

const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);

/**
 * Validate a director proposal against `input.legalMoves` and `input.bounds` (#571).
 * Returns `{ valid: false }` when the proposal is null or structurally malformed (triggering the
 * seeded fallback). Otherwise drops any illegal or excess moves (returning them in `dropped`) and
 * keeps all legal moves and sanitized news lines.
 */
export function validateDirectorProposal(
  input: WeekDirectorInput,
  proposal: WeekDirectorProposal | null | undefined,
  templates?: DirectorNewsTemplates,
):
  | { valid: true; moves: DirectorMove[]; news: string[]; dropped: unknown[] }
  | { valid: false } {
  if (!isObj(proposal) || !Array.isArray(proposal.moves) || !Array.isArray(proposal.news)) {
    return { valid: false };
  }
  const { legalMoves, bounds } = input;
  const accepted: DirectorMove[] = [];
  const dropped: unknown[] = [];
  let leaves = 0;
  let joins = 0;
  let bandAfter = input.bandSize;
  const departed = new Set<string>();
  const joined = new Set<string>();
  const swung = new Set<string>();

  for (const raw of proposal.moves) {
    if (accepted.length >= bounds.maxMoves) {
      dropped.push(raw);
      continue;
    }
    if (!isObj(raw) || typeof raw.kind !== 'string') {
      dropped.push(raw);
      continue;
    }
    const reason = typeof raw.reason === 'string' && raw.reason.trim() ? raw.reason.trim().slice(0, 160) : undefined;
    if (raw.kind === 'leave') {
      const character = raw.character;
      if (
        typeof character !== 'string' ||
        !legalMoves.leave.includes(character) ||
        departed.has(character) ||
        leaves >= bounds.maxLeaves ||
        bandAfter - 1 < bounds.minBand
      ) {
        dropped.push(raw);
        continue;
      }
      departed.add(character);
      leaves += 1;
      bandAfter -= 1;
      accepted.push({ kind: 'leave', character, ...(reason !== undefined && { reason }) });
    } else if (raw.kind === 'poach') {
      const character = raw.character;
      if (
        typeof character !== 'string' ||
        !legalMoves.poach.includes(character) ||
        departed.has(character) ||
        leaves >= bounds.maxLeaves ||
        bandAfter - 1 < bounds.minBand
      ) {
        dropped.push(raw);
        continue;
      }
      departed.add(character);
      leaves += 1;
      bandAfter -= 1;
      accepted.push({ kind: 'poach', character, ...(reason !== undefined && { reason }) });
    } else if (raw.kind === 'join') {
      const character = raw.character;
      const instrument = raw.instrument;
      const legal = legalMoves.join.find((j) => j.character === character && j.instrument === instrument);
      if (!legal || joined.has(legal.character) || joins >= bounds.maxJoins) {
        dropped.push(raw);
        continue;
      }
      joined.add(legal.character);
      joins += 1;
      bandAfter += 1;
      accepted.push({
        kind: 'join',
        character: legal.character,
        instrument: legal.instrument,
        ...(reason !== undefined && { reason }),
      });
    } else if (raw.kind === 'swing') {
      const stat = raw.stat;
      const by = raw.by;
      if (
        typeof stat !== 'string' ||
        typeof by !== 'number' ||
        !Number.isInteger(by) ||
        by === 0 ||
        Math.abs(by) > bounds.maxSwing ||
        swung.has(stat) ||
        !legalMoves.swings.some((s) => s.stat === stat)
      ) {
        dropped.push(raw);
        continue;
      }
      swung.add(stat);
      accepted.push({ kind: 'swing', stat, by, ...(reason !== undefined && { reason }) });
    } else {
      dropped.push(raw);
    }
  }

  // Keep only non-empty strings without bare digits (scores are felt, never numbers).
  const news = newsLines(proposal.news);

  const finalNews = news.length > 0 ? news : buildCannedNews(input, accepted, mulberry32(input.seed), templates);
  return { valid: true, moves: accepted, news: finalNews, dropped };
}

/** Generate canned news lines for a set of validated moves (zero digits). */
export function buildCannedNews(
  input: WeekDirectorInput,
  moves: readonly DirectorMove[],
  rng: () => number,
  templates?: DirectorNewsTemplates,
): string[] {
  const pool = <K extends keyof DirectorNewsTemplates>(k: K): readonly string[] =>
    templates?.[k] && templates[k]!.length > 0 ? templates[k]! : DEFAULT_NEWS[k];
  const memberName = (id: string) => input.members.find((m) => m.character === id)?.name ?? id;
  const joinInfo = (id: string, inst: string) => input.legalMoves.join.find((j) => j.character === id && j.instrument === inst);
  const scoreName = (id: string) => input.legalMoves.swings.find((s) => s.stat === id)?.name ?? id;

  if (moves.length === 0) {
    return [pick(rng, pool('quiet'))];
  }
  return moves.map((move) => {
    if (move.kind === 'leave') {
      return formatNews(pick(rng, pool('leave')), { character: memberName(move.character) });
    }
    if (move.kind === 'poach') {
      return formatNews(pick(rng, pool('poach')), { character: memberName(move.character) });
    }
    if (move.kind === 'join') {
      const info = joinInfo(move.character, move.instrument);
      return formatNews(pick(rng, pool('join')), {
        character: info?.name ?? move.character,
        instrument: info?.instrumentName ?? move.instrument,
      });
    }
    const bucket = move.by > 0 ? 'swingUp' : 'swingDown';
    return formatNews(pick(rng, pool(bucket)), { score: scoreName(move.stat).toLowerCase() });
  });
}

/**
 * Deterministic seeded-random offline week director (#571): picks from the exact same legal move
 * set and bounds as the AI director, grounded in the gathered facts (unhappy/neglected members
 * leave or are poached far more often; happy members stay; swings stay bounded).
 */
export function fallbackDirector(
  input: WeekDirectorInput,
  templates?: DirectorNewsTemplates,
): { moves: DirectorMove[]; news: string[] } {
  const rng = mulberry32(input.seed);
  const proposed: DirectorMove[] = [];
  const { legalMoves, bounds } = input;
  let departures = 0;
  let bandAfter = input.bandSize;

  // 1. Poach: unhappy members when rival is ahead.
  if (legalMoves.poach.length > 0 && departures < bounds.maxLeaves && bandAfter - 1 >= bounds.minBand) {
    const target = pick(rng, legalMoves.poach);
    if (rng() < 0.65) {
      proposed.push({ kind: 'poach', character: target, reason: 'unhappy while rival leads' });
      departures += 1;
      bandAfter -= 1;
    }
  }

  // 2. Leave: unhappy members (55%) or uneasy members (20%); happy members stay.
  if (legalMoves.leave.length > 0 && departures < bounds.maxLeaves && bandAfter - 1 >= bounds.minBand) {
    const unhappy = input.members.filter((m) => m.mood === 'unhappy' && legalMoves.leave.includes(m.character));
    const uneasy = input.members.filter((m) => m.mood === 'uneasy' && legalMoves.leave.includes(m.character));
    if (unhappy.length > 0 && rng() < 0.55) {
      const who = pick(rng, unhappy);
      proposed.push({ kind: 'leave', character: who.character, reason: who.reasons[0] ?? 'unhappy' });
      departures += 1;
      bandAfter -= 1;
    } else if (uneasy.length > 0 && rng() < 0.2) {
      const who = pick(rng, uneasy);
      proposed.push({ kind: 'leave', character: who.character, reason: who.reasons[0] ?? 'uneasy' });
      departures += 1;
      bandAfter -= 1;
    }
  }

  // 3. Join: recruitable musicians whose conditions hold.
  if (legalMoves.join.length > 0 && bounds.maxJoins > 0 && proposed.length < bounds.maxMoves) {
    if (rng() < 0.5) {
      const recruit = pick(rng, legalMoves.join);
      proposed.push({ kind: 'join', character: recruit.character, instrument: recruit.instrument });
    }
  }

  // 4. Score swing: small bounded swing on one legal score stat.
  if (legalMoves.swings.length > 0 && bounds.maxSwing >= 1 && proposed.length < bounds.maxMoves) {
    const score = pick(rng, legalMoves.swings);
    const unhappyCount = input.members.filter((m) => m.mood === 'unhappy').length;
    const positiveChance = unhappyCount === 0 && input.rivalStanding !== 'behind' ? 0.65 : 0.45;
    const sign = rng() < positiveChance ? 1 : -1;
    const mag = Math.max(1, Math.min(bounds.maxSwing, 1 + Math.floor(rng() * bounds.maxSwing)));
    proposed.push({ kind: 'swing', stat: score.stat, by: sign * mag });
  }

  // Run through the same validator to guarantee bounds always hold.
  const checked = validateDirectorProposal(input, { moves: proposed, news: [] }, templates);
  if (!checked.valid) return { moves: [], news: buildCannedNews(input, [], rng, templates) };
  return { moves: checked.moves, news: checked.news };
}

/** Translate validated director moves into ordinary engine `Effect`s (#571). */
export function directorEffects(
  moves: readonly DirectorMove[],
  currentStats: Readonly<Record<string, number>> = {},
): Effect[] {
  const effects: Effect[] = [];
  for (const move of moves) {
    if (move.kind === 'leave') {
      effects.push({ leave: move.character as CharacterId });
      // `left-<id>` lets content keep a member from rejoining straight away (`ago` of it, #608).
      effects.push({ set: `left-${move.character}`, to: true });
    } else if (move.kind === 'poach') {
      effects.push({ leave: move.character as CharacterId });
      effects.push({ set: `poached-${move.character}`, to: true });
      effects.push({ set: `left-${move.character}`, to: true });
    } else if (move.kind === 'join') {
      effects.push({ join: move.character as CharacterId, as: move.instrument as InstrumentId });
      effects.push({ set: `poached-${move.character}`, to: false });
      effects.push({ set: `left-${move.character}`, to: false });
    } else if (move.kind === 'swing') {
      // Keep score swings recoverable: never drop a score below 0.
      const now = currentStats[move.stat] ?? 0;
      const clamped = move.by < 0 ? Math.max(-now, move.by) : move.by;
      if (clamped !== 0) effects.push({ changeStat: move.stat as StatId, by: clamped });
    }
  }
  return effects;
}
