// The dialogue client: one turn of a conversation is one POST /dialogue/turn to the backend
// (#6), which holds the model key and answers with a canned line itself when the AI is
// unavailable or the player's turn limit is reached. Keyed by the signed-in account (the session
// in ./auth.ts) and the game being played; the backend reads every game's character sheets itself, so none is ever sent.

import {
  ATTITUDES,
  type Attitude,
  type DealFact,
  type DialogueLinePreview,
  type DialogueTurn,
  FALLBACK_REASONS,
  type FallbackReason,
  type GameFacts,
  GESTURES,
  isValidSongScore,
  type MemorySongPick,
  type PromptPlan,
  SHEET_CONDITION_LISTS,
  type StoryAsk,
  MOODS,
  type SongPick,
  type TriggerPlan,
  type WeekDirectorInput,
  type WeekDirectorProposal,
} from '../domain';
import { apiBase } from './api';
import { authHeaders } from './auth';

export interface DialogueOptions {
  /** The game being played; null for the one whose sheets the backend keeps itself, Tune Story. */
  game: string | null;
  /**
   * A game played straight from Annie (the dev site): the backend reads its character sheets from
   * Annie's export with this token, so a conversation plays the author's latest saved sheet text
   * (changed, added or removed conditions need a reload).
   */
  annie?: { project: string; token: string };
  base: string;
  /** Who is talking: the session's Authorization header. */
  headers: () => Record<string, string>;
  fetch: typeof globalThis.fetch;
}

const isObject = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null;

const isOption = (value: unknown): boolean =>
  isObject(value) &&
  typeof value.text === 'string' &&
  (value.reaches_goal === undefined || typeof value.reaches_goal === 'boolean') &&
  (value.leave === undefined || typeof value.leave === 'boolean') &&
  (value.show === undefined || value.show === null || typeof value.show === 'string');

const isFired = (value: unknown): boolean =>
  value === undefined ||
  value === null ||
  typeof value === 'string' ||
  (Array.isArray(value) && value.every((v) => typeof v === 'string'));

const isChoices = (value: unknown): boolean =>
  value === undefined ||
  value === null ||
  (isObject(value) && !Array.isArray(value) && Object.values(value).every((v) => typeof v === 'string'));

function isDialogueTurn(value: unknown): value is DialogueTurn {
  return (
    isObject(value) &&
    typeof value.line === 'string' &&
    Array.isArray(value.options) &&
    value.options.every(isOption) &&
    (value.goal_reached === undefined || typeof value.goal_reached === 'boolean') &&
    typeof value.ended === 'boolean' &&
    isFired(value.fired) &&
    isChoices(value.choices) &&
    (value.reason === undefined || value.reason === null || (FALLBACK_REASONS as readonly unknown[]).includes(value.reason))
  );
}

function normalizeTurn(turn: DialogueTurn): DialogueTurn {
  // A mood, gesture, or attitude the game doesn't play is left out (the backend drops them too).
  // Legacy `goal_reached` / `reaches_goal` compatibility shims are optional on the wire and dropped here.
  const {
    mood,
    gesture,
    attitude,
    attitude_changed,
    goal_reached: _,
    options,
    ...rest
  } = turn as DialogueTurn & { goal_reached?: boolean };
  const validAttitude =
    typeof attitude === 'string' && (ATTITUDES as readonly string[]).includes(attitude) ? (attitude as Attitude) : undefined;
  return {
    ...rest,
    options: options.map(({ text, leave, show }) => ({
      text,
      ...(leave === true && { leave }),
      ...(typeof show === 'string' && show !== '' && { show }),
    })),
    ...(typeof mood === 'string' && (MOODS as readonly string[]).includes(mood) && { mood }),
    ...(typeof gesture === 'string' && (GESTURES as readonly string[]).includes(gesture) && { gesture }),
    ...(validAttitude !== undefined && { attitude: validAttitude }),
    ...(attitude_changed === true && validAttitude !== undefined && { attitude_changed: true }),
  };
}

function parseLinePreview(value: unknown): DialogueLinePreview | null {
  if (!isObject(value) || typeof value.line !== 'string' || !value.line) return null;
  const mood = typeof value.mood === 'string' && (MOODS as readonly string[]).includes(value.mood)
    ? (value.mood as DialogueLinePreview['mood'])
    : undefined;
  const gesture = typeof value.gesture === 'string' && (GESTURES as readonly string[]).includes(value.gesture)
    ? (value.gesture as DialogueLinePreview['gesture'])
    : undefined;
  const attitude =
    typeof value.attitude === 'string' && (ATTITUDES as readonly string[]).includes(value.attitude)
      ? (value.attitude as Attitude)
      : undefined;
  const attitudeChanged = value.attitude_changed === true && attitude !== undefined;
  return {
    line: value.line,
    ...(mood !== undefined && { mood }),
    ...(gesture !== undefined && { gesture }),
    ...(attitude !== undefined && { attitude }),
    ...(attitudeChanged && { attitude_changed: true }),
  };
}

async function readSseTurn(
  body: ReadableStream<Uint8Array>,
  onPartial?: (preview: DialogueLinePreview) => void,
): Promise<DialogueTurn> {
  const reader = body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';
  let streamedText = '';
  let finalTurn: DialogueTurn | null = null;

  const handleFrame = (frame: string) => {
    let eventName = 'message';
    const dataLines: string[] = [];
    for (const rawLine of frame.split(/\r?\n/)) {
      if (rawLine.startsWith('event:')) eventName = rawLine.slice(6).trim();
      else if (rawLine.startsWith('data:')) dataLines.push(rawLine.slice(5).trimStart());
    }
    if (dataLines.length === 0) return;
    let payload: unknown;
    try {
      payload = JSON.parse(dataLines.join('\n'));
    } catch {
      return;
    }
    if (eventName === 'delta') {
      if (isObject(payload) && typeof payload.text === 'string' && payload.text) {
        streamedText += payload.text;
        onPartial?.({ line: streamedText, streaming: true });
      }
    } else if (eventName === 'line') {
      const preview = parseLinePreview(payload);
      if (preview) {
        streamedText = preview.line;
        onPartial?.(preview);
      }
    } else if (eventName === 'done' && isDialogueTurn(payload)) {
      finalTurn = normalizeTurn(payload);
    }
  };

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (value) buffer += decoder.decode(value, { stream: !done });
      let sep = buffer.search(/\r?\n\r?\n/);
      while (sep !== -1) {
        const frame = buffer.slice(0, sep);
        const matchLen = buffer.slice(sep).startsWith('\r\n\r\n') ? 4 : 2;
        buffer = buffer.slice(sep + matchLen);
        if (frame.trim()) handleFrame(frame);
        sep = buffer.search(/\r?\n\r?\n/);
      }
      if (done) {
        if (buffer.trim()) handleFrame(buffer);
        break;
      }
    }
  } finally {
    reader.releaseLock();
  }
  return finalTurn ?? noTurn('offline');
}

/** A turn for when the backend gave none: no line (the panel says one), ended, and why. */
function noTurn(reason: FallbackReason): DialogueTurn {
  return { line: '', options: [], ended: true, reason };
}

const PLAN_STRING_LISTS = ['says', ...SHEET_CONDITION_LISTS, 'answers', 'told'] as const;

/** Wire keys returned in HTTP 400 `detail.unknown` (shared with `punland_api.dialogue.UNKNOWN_ID_KEYS`). */
export const UNKNOWN_ID_KEYS = [
  ...PLAN_STRING_LISTS,
  'triggers',
  'trigger_not_yet',
  'hints',
  'deals',
  'deal_not_yet',
] as const;

type UnknownIdKey = (typeof UNKNOWN_ID_KEYS)[number];
const UNKNOWN_ID_KEY_SET: ReadonlySet<string> = new Set(UNKNOWN_ID_KEYS);
type UnknownMap = Partial<Record<UnknownIdKey, readonly string[]>>;

async function readUnknownIds(res: Response): Promise<UnknownMap | null> {
  try {
    const payload: unknown = await res.json();
    if (!isObject(payload) || !isObject(payload.detail) || !isObject(payload.detail.unknown)) return null;
    const raw = payload.detail.unknown;
    if (Array.isArray(raw)) return null;
    const out: Partial<Record<UnknownIdKey, string[]>> = {};
    let any = false;
    for (const [key, value] of Object.entries(raw)) {
      if (
        UNKNOWN_ID_KEY_SET.has(key) &&
        Array.isArray(value) &&
        value.length > 0 &&
        value.every((v) => typeof v === 'string')
      ) {
        out[key as UnknownIdKey] = value;
        any = true;
      }
    }
    return any ? out : null;
  } catch {
    return null;
  }
}

/** Returns a copy of `facts` with `unknown` ids removed from `plan` and `deals[character]`, or null if unchanged. */
function stripUnknownIds(facts: GameFacts, unknown: UnknownMap, character?: string): GameFacts | null {
  let changed = false;
  let nextPlan: PromptPlan | undefined = facts.plan;

  if (facts.plan) {
    const copy: PromptPlan = { ...facts.plan };
    for (const key of PLAN_STRING_LISTS) {
      const bad = unknown[key];
      const current = copy[key];
      if (!bad?.length || !current?.length) continue;
      const badSet = new Set(bad);
      const filtered = current.filter((id) => !badSet.has(id));
      if (filtered.length !== current.length) {
        copy[key] = filtered;
        changed = true;
      }
    }
    if (copy.triggers?.length && (unknown.triggers?.length || unknown.trigger_not_yet?.length)) {
      const badTriggers = new Set(unknown.triggers ?? []);
      const badNotYet = new Set(unknown.trigger_not_yet ?? []);
      const updated: TriggerPlan[] = [];
      let triggersChanged = false;
      for (const trigger of copy.triggers) {
        if (badTriggers.has(trigger.id)) {
          triggersChanged = true;
          continue;
        }
        if (trigger.not_yet !== undefined && badNotYet.has(`${trigger.id}:${trigger.not_yet}`)) {
          const { not_yet: _, ...rest } = trigger;
          updated.push(rest);
          triggersChanged = true;
          continue;
        }
        updated.push(trigger);
      }
      if (triggersChanged) {
        copy.triggers = updated;
        changed = true;
      }
    }
    if (copy.hints?.length && unknown.hints?.length) {
      const badHints = new Set(unknown.hints);
      const filtered = copy.hints.filter((h) => !badHints.has(`${h.deal ?? h.id}:${h.step}`));
      if (filtered.length !== copy.hints.length) {
        copy.hints = filtered;
        changed = true;
      }
    }
    nextPlan = copy;
  }

  let nextDeals = facts.deals;
  if (
    character !== undefined &&
    facts.deals &&
    Object.hasOwn(facts.deals, character) &&
    (unknown.deals?.length || unknown.deal_not_yet?.length)
  ) {
    const badDeals = new Set(unknown.deals ?? []);
    const badDealNotYet = new Set(unknown.deal_not_yet ?? []);
    const current = facts.deals[character]!;
    const updated: DealFact[] = [];
    let dealsChanged = false;
    for (const deal of current) {
      if (badDeals.has(deal.id)) {
        dealsChanged = true;
        continue;
      }
      if (deal.not_yet !== undefined && badDealNotYet.has(`${deal.id}:${deal.not_yet}`)) {
        const { not_yet: _, ...rest } = deal;
        updated.push(rest);
        dealsChanged = true;
        continue;
      }
      updated.push(deal);
    }
    if (dealsChanged) {
      nextDeals = { ...facts.deals, [character]: updated };
      changed = true;
    }
  }

  if (!changed) return null;
  return {
    ...facts,
    ...(nextPlan !== undefined && { plan: nextPlan }),
    ...(nextDeals !== undefined && { deals: nextDeals }),
  };
}

/**
 * Posts a JSON request carrying `facts` and retries once after stripping any ids reported in an
 * HTTP 400 `detail.unknown` response, so a deploy or live-sheet skew degrades gracefully.
 */
export async function postWithUnknownRetry(options: {
  fetch: typeof globalThis.fetch;
  url: string;
  headers: Record<string, string>;
  makeBody: (facts: GameFacts | undefined) => unknown;
  facts: GameFacts | undefined;
  character?: string;
  signal?: AbortSignal;
}): Promise<Response> {
  const send = (current: GameFacts | undefined) =>
    options.fetch(options.url, {
      method: 'POST',
      headers: options.headers,
      body: JSON.stringify(options.makeBody(current)),
      ...(options.signal !== undefined && { signal: options.signal }),
    });
  const res = await send(options.facts);
  if (res.status !== 400 || !options.facts) return res;
  const unknown = await readUnknownIds(res);
  if (!unknown) return res;
  const stripped = stripUnknownIds(options.facts, unknown, options.character);
  if (!stripped) return res;
  console.warn('Retrying request after stripping unknown prompt plan ids:', unknown);
  return send(stripped);
}

export class BackendDialogue {
  private readonly options: DialogueOptions;

  constructor(options: Pick<DialogueOptions, 'game' | 'annie'> & Partial<DialogueOptions>) {
    this.options = {
      game: options.game,
      ...(options.annie ? { annie: options.annie } : {}),
      base: options.base ?? apiBase(),
      headers: options.headers ?? (() => authHeaders()),
      fetch: options.fetch ?? globalThis.fetch.bind(globalThis),
    };
  }

  private postWithUnknownRetry(
    url: string,
    headers: Record<string, string>,
    makeBody: (facts: GameFacts | undefined) => Record<string, unknown>,
    facts: GameFacts | undefined,
    character?: string,
    signal?: AbortSignal,
  ): Promise<Response> {
    return postWithUnknownRetry({
      fetch: this.options.fetch,
      url,
      headers,
      makeBody,
      facts,
      ...(character !== undefined && { character }),
      ...(signal !== undefined && { signal }),
    });
  }

  /**
   * The character's answer to `reply`, or its opening line when `reply` is null, to a cat carrying
   * `carrying`; `showing`, the name of the item the cat shows it on this turn; `fired`, the id of
   * the trigger the engine already fired deterministically for the shown item; `said`, on an
   * opening, the line the character has just said leading into the talk. When the backend
   * can't be reached, refuses, or answers with something else, an ended turn with no line and the
   * reason: `busy` (429), `signedOut` (401) or `offline`.
   */
  async turn(
    character: string,
    reply: string | null,
    carrying: readonly string[],
    facts?: GameFacts,
    showing?: string,
    fired?: string,
    said?: string,
    stay?: boolean,
    onPartial?: (preview: DialogueLinePreview) => void,
  ): Promise<DialogueTurn> {
    try {
      const headers: Record<string, string> = {
        'Content-Type': 'application/json',
        ...(onPartial ? { Accept: 'text/event-stream, application/json' } : {}),
        ...this.options.headers(),
      };
      const res = await this.postWithUnknownRetry(
        `${this.options.base}/dialogue/turn`,
        headers,
        (current) => ({
          game: this.options.game,
          character,
          reply,
          carrying,
          ...(current ? { state: current } : {}),
          ...(showing ? { showing } : {}),
          ...(fired ? { fired } : {}),
          ...(said ? { said } : {}),
          ...(stay ? { stay } : {}),
          ...(this.options.annie ? { annie: this.options.annie } : {}),
        }),
        facts,
        character,
      );
      if (res.status === 429) return noTurn('busy');
      if (res.status === 401) return noTurn('signedOut');
      if (!res.ok) return noTurn('offline');
      const contentType = res.headers.get('content-type') ?? '';
      if (contentType.includes('text/event-stream') && res.body) {
        return await readSseTurn(res.body, onPartial);
      }
      const turn: unknown = await res.json();
      if (!isDialogueTurn(turn)) return noTurn('offline');
      return normalizeTurn(turn);
    } catch {
      return noTurn('offline');
    }
  }

  /**
   * Puts the conversation with `character` back to `before`, a turn's `debug.before` (POST
   * /dialogue/restore, on the dev site only); false when the backend didn't.
   */
  async restore(character: string, before: unknown): Promise<boolean> {
    try {
      const res = await this.options.fetch(`${this.options.base}/dialogue/restore`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...this.options.headers() },
        body: JSON.stringify({
          game: this.options.game,
          character,
          conversation: before,
          ...(this.options.annie ? { annie: this.options.annie } : {}),
        }),
      });
      return res.ok;
    } catch {
      return false;
    }
  }

  /**
   * A song the backend's AI composed from the picks (POST /song/compose; worlds spec, "A song from
   * the dream"): its lines, or null when it composed none, can't be reached, refuses, or takes
   * longer than SONG_WAIT_MS, and the game composes one itself.
   */
  async compose(picks: readonly SongPick[], facts: GameFacts): Promise<string[] | null> {
    try {
      const res = await this.options.fetch(`${this.options.base}/song/compose`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...this.options.headers() },
        body: JSON.stringify({
          game: this.options.game,
          picks,
          state: facts,
          ...(this.options.annie ? { annie: this.options.annie } : {}),
        }),
        signal: AbortSignal.timeout(SONG_WAIT_MS),
      });
      if (!res.ok) return null;
      const song: unknown = await res.json();
      const lines = isObject(song) ? song.lines : null;
      return Array.isArray(lines) && lines.length > 0 && lines.every((l) => typeof l === 'string') ? lines : null;
    } catch {
      return null;
    }
  }

  /**
   * A deduction board's story told from the player's strings (POST /board/story, schema 1.74): its
   * lines, or null when the AI told none, can't be reached or takes longer than STORY_WAIT_MS.
   */
  async tellStory(ask: StoryAsk, facts: GameFacts): Promise<string[] | null> {
    try {
      const res = await this.options.fetch(`${this.options.base}/board/story`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...this.options.headers() },
        body: JSON.stringify({
          game: this.options.game,
          by: ask.by,
          groups: ask.groups,
          right: ask.right,
          state: facts,
          ...(this.options.annie ? { annie: this.options.annie } : {}),
        }),
        signal: AbortSignal.timeout(STORY_WAIT_MS),
      });
      if (!res.ok) return null;
      const story: unknown = await res.json();
      const lines = isObject(story) ? story.lines : null;
      return Array.isArray(lines) && lines.length > 0 && lines.every((l) => typeof l === 'string') ? lines : null;
    } catch {
      return null;
    }
  }

  /**
   * The week director's bounded outcomes and news (POST /week/direct; progress spec, "The week
   * director", #571): returns the proposal or null when unavailable, refused, or timed out, so the
   * engine runs the deterministic seeded fallback.
   */
  async directWeek(input: WeekDirectorInput, facts: GameFacts): Promise<WeekDirectorProposal | null> {
    try {
      const res = await this.postWithUnknownRetry(
        `${this.options.base}/week/direct`,
        { 'Content-Type': 'application/json', ...this.options.headers() },
        (current) => ({
          game: this.options.game,
          week: input.week,
          band_size: input.bandSize,
          members: input.members,
          rival_standing: input.rivalStanding,
          scores: input.scores,
          legal_moves: input.legalMoves,
          bounds: input.bounds,
          state: current,
          ...(this.options.annie ? { annie: this.options.annie } : {}),
        }),
        facts,
        undefined,
        AbortSignal.timeout(DIRECTOR_WAIT_MS),
      );
      if (!res.ok) return null;
      const body: unknown = await res.json();
      if (!isObject(body) || !Array.isArray(body.moves) || !Array.isArray(body.news)) return null;
      return { moves: body.moves, news: body.news };
    } catch {
      return null;
    }
  }

  /**
   * A memories song composed and scored (1–5) by the backend's AI (POST /song/compose, schema 1.48,
   * #543, #544): returns `{ lines, score }`, or null on error, timeout, or an invalid/out-of-range
   * score so the game falls back cleanly to authored lines and affinity-tag scoring.
   */
  async composeMemories(
    memories: readonly MemorySongPick[],
    facts: GameFacts,
  ): Promise<{ lines: string[]; score: number; reason?: string } | null> {
    try {
      const res = await this.options.fetch(`${this.options.base}/song/compose`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...this.options.headers() },
        body: JSON.stringify({
          game: this.options.game,
          memories,
          state: facts,
          ...(this.options.annie ? { annie: this.options.annie } : {}),
        }),
        signal: AbortSignal.timeout(SONG_WAIT_MS),
      });
      if (!res.ok) return null;
      const song: unknown = await res.json();
      if (!isObject(song)) return null;
      const { lines, score, reason } = song;
      if (!Array.isArray(lines) || lines.length === 0 || !lines.every((l) => typeof l === 'string')) return null;
      if (!isValidSongScore(score)) return null;
      return {
        lines,
        score,
        ...(typeof reason === 'string' && reason.trim().length > 0 && { reason: reason.trim() }),
      };
    } catch {
      return null;
    }
  }
}

/** How long the game waits for the AI's telling of a deduction board's story before its own lines. */
export const STORY_WAIT_MS = 20_000;

/** How long the game waits for the AI's song before composing one itself. */
export const SONG_WAIT_MS = 30_000;
/** How long the game waits for the week director before running the seeded fallback. */
export const DIRECTOR_WAIT_MS = 20_000;
