import type { Content, GameState } from '../domain';
import { goalsBefore, newGame } from '../domain';
import { allHold, meeting, seenBefore } from '../rules';

/**
 * A Play from Annie (scenes spec, "Playing a draft"): the author's draft and where to start,
 * carried in the page's fragment as `#draft=<base64url of deflate-raw JSON>`. The fragment never
 * reaches a server or a Referer, and nothing is fetched from Annie: the game checks the draft's
 * files as it checks any bundle, and draws it with this site's models.
 */
export const DRAFT_KEY = 'draft';

/**
 * Where a draft starts: a new game in `room` (the game's start room when left out), beginning with
 * its onStart reaction `cutscene`, or in a conversation with the character `talk`, when given; in
 * the act `act` when given, with what that act's `startWith` says it begins with (schema 1.30), and
 * in that act's own `start` room when the draft names none (schema 1.34), with every goal of the
 * acts before it on its path reached (schema 1.35), and its `onStart` first when the draft names
 * no cutscene or conversation.
 */
export interface DraftStart {
  room?: string;
  cutscene?: number;
  talk?: string;
  act?: string;
}

export interface Draft {
  files: Record<string, unknown>;
  start: DraftStart;
}

export type DraftResult = { draft: Draft } | { problems: string[] };

/** The draft in a page's fragment (`location.hash`), or null when it carries none. */
export async function readDraft(hash: string): Promise<DraftResult | null> {
  const encoded = new URLSearchParams(hash.replace(/^#/, '')).get(DRAFT_KEY);
  if (encoded === null) return null;
  let json: unknown;
  try {
    json = JSON.parse(await inflate(fromBase64Url(encoded)));
  } catch {
    return { problems: ['the draft in this link is damaged: play it from Annie again'] };
  }
  return readDraftJson(json);
}

/** The fragment that carries `draft`, as Annie writes it. */
export async function draftFragment(draft: Draft): Promise<string> {
  return `#${DRAFT_KEY}=${toBase64Url(await deflate(JSON.stringify(draft)))}`;
}

function readDraftJson(json: unknown): DraftResult {
  if (!isObject(json) || !isObject(json.files)) return { problems: ['draft: has no files'] };
  const start = json.start;
  if (!isObject(start) || typeof start.room !== 'string') return { problems: ['draft start.room: must be a room id'] };
  const { cutscene } = start;
  if (cutscene !== undefined && !(Number.isInteger(cutscene) && (cutscene as number) >= 0))
    return { problems: ['draft start.cutscene: must be a whole number'] };
  const { talk } = start;
  if (talk !== undefined && typeof talk !== 'string') return { problems: ['draft start.talk: must be a character id'] };
  if (talk !== undefined && cutscene !== undefined) return { problems: ['draft start: a cutscene or a conversation, not both'] };
  return {
    draft: {
      files: json.files,
      start: {
        room: start.room,
        ...(cutscene === undefined ? {} : { cutscene: cutscene as number }),
        ...(talk === undefined ? {} : { talk }),
      },
    },
  };
}

/**
 * A new game of `content` placed where `start` says, or the problem with it: a room the content
 * hasn't, or a cutscene it hasn't in that room. A cutscene's start makes every condition of that
 * cutscene hold (scenes spec, "Playing a draft"), so it plays as it would in the game; one whose
 * conditions contradict each other is a problem.
 */
export function startState(content: Content, start: DraftStart): { state: GameState } | { problem: string } {
  const act = start.act === undefined ? undefined : content.acts.find((a) => a.id === start.act);
  // The act's own start counts only when the draft names no room.
  const actStart = start.room === undefined ? act?.start : undefined;
  const id = start.room ?? actStart?.room ?? content.start.room;
  const room = Object.hasOwn(content.rooms, id) ? content.rooms[id] : undefined;
  if (!room) return { problem: `draft start.room: "${id}" is not a room of this game` };
  if (start.cutscene !== undefined && room.onStart?.[start.cutscene] === undefined)
    return { problem: `draft start.cutscene: ${id} has no cutscene ${start.cutscene}` };
  if (start.talk !== undefined && content.characters[start.talk] === undefined)
    return { problem: `draft start.talk: "${start.talk}" is not a character of this game` };
  if (start.act !== undefined && !act)
    return { problem: `act: "${start.act}" is not an act of this game` };
  const game = newGame(content);
  // Every goal of the acts before it on its path is reached already (#479).
  const past = start.act === undefined ? [] : goalsBefore(content, start.act);
  const state: GameState = {
    ...game,
    room: id,
    at: { ...(actStart?.at ?? room.start) },
    visited: [id],
    ...(start.act !== undefined && { act: start.act }),
    ...(past.length > 0 && { pastGoals: past }),
  };
  const startWith = act?.startWith ?? [];
  const begun = meeting(content, state, startWith);
  if (!allHold(content, begun, startWith)) return { problem: `act: the startWith of "${start.act}" can't all hold at once` };
  if (start.cutscene === undefined) return { state: seenBefore(content, startWith.length === 0 ? state : begun) };
  const when = room.onStart![start.cutscene]!.when;
  const met = meeting(content, begun, when ?? []);
  if (!allHold(content, met, when))
    return { problem: `draft start.cutscene: the conditions of ${id}'s cutscene ${start.cutscene} can't all hold at once` };
  return { state: seenBefore(content, met) };
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

async function inflate(bytes: Uint8Array<ArrayBuffer>): Promise<string> {
  const stream = new Response(bytes).body!.pipeThrough(new DecompressionStream('deflate-raw'));
  return new Response(stream).text();
}

async function deflate(text: string): Promise<Uint8Array> {
  const stream = new Response(text).body!.pipeThrough(new CompressionStream('deflate-raw'));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

function fromBase64Url(text: string): Uint8Array<ArrayBuffer> {
  const binary = atob(text.replace(/-/g, '+').replace(/_/g, '/'));
  return Uint8Array.from(binary, (c) => c.charCodeAt(0));
}

function toBase64Url(bytes: Uint8Array): string {
  let binary = '';
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
