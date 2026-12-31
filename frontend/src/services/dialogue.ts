// The dialogue client: one turn of a conversation is one POST /dialogue/turn to the backend
// (#6), which holds the model key and answers with a canned line itself when the AI is
// unavailable or the player's turn limit is reached. Keyed by the signed-in account (the session
// in ./auth.ts) and the game being played; the backend reads every game's character sheets itself,
// so a turn sends only the ids of what applies in them (`GameFacts.plan`), never their words.

import {
  ATTITUDES,
  type Attitude,
  type DialogueLinePreview,
  type DialogueTurn,
  dropUnknown,
  FALLBACK_REASONS,
  type FallbackReason,
  type GameFacts,
  GESTURES,
  isValidSongScore,
  type MemorySongPick,
  type StoryAsk,
  type UnknownIds,
  MOODS,
  type SongPick,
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
   * Annie's export with this token, so a conversation plays the author's latest saved sheet.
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

/** The ids a 400 names as unknown to the backend's version of the content, if that is what it is for. */
async function unknownIds(res: Response): Promise<UnknownIds | null> {
  if (res.status !== 400) return null;
  const body: unknown = await res.clone().json().catch(() => null);
  const unknown = isObject(body) && isObject(body.detail) ? body.detail.unknown : null;
  const isIds = (value: unknown) => Array.isArray(value) && value.every((id) => typeof id === 'string');
  return isObject(unknown) && Object.values(unknown).every(isIds) ? (unknown as UnknownIds) : null;
}

/**
 * Posts `facts` with their prompt plan. A backend with another version of the content (a deploy, or
 * the author's edit in Annie, since the game was loaded) refuses the ids it doesn't have: it is
 * asked once more without them.
 */
export async function postFacts<F extends GameFacts | undefined>(
  facts: F,
  post: (facts: F) => Promise<Response>,
  character?: string,
): Promise<Response> {
  const res = await post(facts);
  const unknown = facts && (await unknownIds(res));
  return unknown ? post(dropUnknown(facts, unknown, character) as F) : res;
}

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
      const post = (state?: GameFacts) => this.options.fetch(`${this.options.base}/dialogue/turn`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          game: this.options.game,
          character,
          reply,
          carrying,
          ...(state ? { state } : {}),
          ...(showing ? { showing } : {}),
          ...(fired ? { fired } : {}),
          ...(said ? { said } : {}),
          ...(stay ? { stay } : {}),
          ...(this.options.annie ? { annie: this.options.annie } : {}),
        }),
      });
      const res = await postFacts(facts, post, character);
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
      const signal = AbortSignal.timeout(DIRECTOR_WAIT_MS);
      const post = (state: GameFacts) => this.options.fetch(`${this.options.base}/week/direct`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...this.options.headers() },
        body: JSON.stringify({
          game: this.options.game,
          week: input.week,
          band_size: input.bandSize,
          members: input.members,
          rival_standing: input.rivalStanding,
          scores: input.scores,
          legal_moves: input.legalMoves,
          bounds: input.bounds,
          state,
          ...(this.options.annie ? { annie: this.options.annie } : {}),
        }),
        signal,
      });
      const res = await postFacts(facts, post);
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
