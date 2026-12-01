import type { Content, GameState } from '../domain';
import { newGame } from '../domain';

/**
 * A Play from Annie (scenes spec, "Playing a draft"): the author's draft and where to start,
 * carried in the page's fragment as `#draft=<base64url of deflate-raw JSON>`. The fragment never
 * reaches a server or a Referer, and nothing is fetched from Annie: the game checks the draft's
 * files as it checks any bundle, and draws it with this site's models.
 */
export const DRAFT_KEY = 'draft';

/**
 * Where a draft starts: a new game in `room`, beginning with its onStart reaction `cutscene`, or
 * in a conversation with the character `talk`, when given.
 */
export interface DraftStart {
  room: string;
  cutscene?: number;
  talk?: string;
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
 * hasn't, or a cutscene it hasn't in that room.
 */
export function startState(content: Content, start: DraftStart): { state: GameState } | { problem: string } {
  const room = content.rooms[start.room];
  if (!room) return { problem: `draft start.room: "${start.room}" is not a room of this game` };
  if (start.cutscene !== undefined && room.onStart?.[start.cutscene] === undefined)
    return { problem: `draft start.cutscene: ${start.room} has no cutscene ${start.cutscene}` };
  if (start.talk !== undefined && content.characters[start.talk] === undefined)
    return { problem: `draft start.talk: "${start.talk}" is not a character of this game` };
  const game = newGame(content);
  return { state: { ...game, room: start.room, at: { ...room.start }, visited: [start.room] } };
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
