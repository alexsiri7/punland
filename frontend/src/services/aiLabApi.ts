/**
 * Backend HTTP client for the dev-only AI lab routes (`POST /dialogue/prompt` and
 * `POST /dialogue/evaluate`) plus timed `POST /dialogue/turn` calls for the server column.
 */

import type { DialogueTurn, GameFacts } from '../domain';
import { apiBase } from './api';
import { authHeaders } from './auth';
import { BackendDialogue, postWithUnknownRetry } from './dialogue';
import type { ChatMessage, RawToolCall, ToolDefinition } from './aiProvider';

export interface HistoryEntry {
  speaker: 'cat' | 'character' | 'engine';
  text: string;
  past?: boolean;
}

export interface LabPromptRequest {
  game?: string | null;
  character: string;
  reply: string | null;
  carrying: readonly string[];
  state?: GameFacts;
  showing?: string;
  fired?: string;
  /** On an opening, the line the character has just said leading into the talk. */
  said?: string;
  /** The character ends the conversation, not the cat: no option leaves. */
  stay?: boolean;
  annie?: { project: string; token: string };
  history: readonly HistoryEntry[];
  settled?: readonly string[] | null;
  /** When true, read the conversation from the backend DialogueStore instead of `history`/`settled`. */
  use_store?: boolean;
}

export interface LabPromptResponse {
  messages: ChatMessage[];
  tools: ToolDefinition[];
  offered: string[];
  opening: boolean;
  done: boolean;
  settled?: string[];
}

export interface LabEvaluateRequest extends LabPromptRequest {
  raw_text: string;
  tool_calls: readonly RawToolCall[];
  /** When true, read from and (on clean parse) persist the concluded turn in the backend DialogueStore. */
  record?: boolean;
}

export interface LabEvaluateResponse {
  parsed: boolean;
  outcome: DialogueTurn;
  fired: string[];
  choices?: Record<string, string>;
  rejected_tool_calls: string[];
  offered: string[];
  opening: boolean;
  history: HistoryEntry[];
  settled?: string[];
}

export interface AiLabApiOptions {
  base?: string;
  headers?: () => Record<string, string>;
  fetch?: typeof globalThis.fetch;
  now?: () => number;
}

export class AiLabApi {
  private readonly base: string;
  private readonly headers: () => Record<string, string>;
  private readonly fetchFn: typeof globalThis.fetch;
  private readonly now: () => number;
  private readonly dialogue: BackendDialogue;

  constructor(options: AiLabApiOptions = {}) {
    this.base = options.base ?? apiBase();
    this.headers = options.headers ?? (() => authHeaders());
    this.fetchFn = options.fetch ?? globalThis.fetch.bind(globalThis);
    this.now = options.now ?? (() => performance.now());
    this.dialogue = new BackendDialogue({
      game: null,
      base: this.base,
      headers: this.headers,
      fetch: this.fetchFn,
    });
  }

  async prompt(req: LabPromptRequest): Promise<LabPromptResponse> {
    const res = await postWithUnknownRetry({
      fetch: this.fetchFn,
      url: `${this.base}/dialogue/prompt`,
      headers: { 'Content-Type': 'application/json', ...this.headers() },
      makeBody: (current) => (current ? { ...req, state: current } : req),
      facts: req.state,
      character: req.character,
    });
    if (!res.ok) {
      throw new Error(await readErrorDetail(res, 'Failed to build prompt'));
    }
    return (await res.json()) as LabPromptResponse;
  }

  async evaluate(req: LabEvaluateRequest): Promise<LabEvaluateResponse> {
    const res = await postWithUnknownRetry({
      fetch: this.fetchFn,
      url: `${this.base}/dialogue/evaluate`,
      headers: { 'Content-Type': 'application/json', ...this.headers() },
      makeBody: (current) => (current ? { ...req, state: current } : req),
      facts: req.state,
      character: req.character,
    });
    if (!res.ok) {
      throw new Error(await readErrorDetail(res, 'Failed to evaluate device reply'));
    }
    return (await res.json()) as LabEvaluateResponse;
  }

  async serverTurn(
    character: string,
    reply: string | null,
    carrying: readonly string[],
    facts?: GameFacts,
  ): Promise<{ turn: DialogueTurn; totalMs: number }> {
    const start = this.now();
    const turn = await this.dialogue.turn(character, reply, carrying, facts);
    const totalMs = Math.max(0, Math.round(this.now() - start));
    return { turn, totalMs };
  }
}

async function readErrorDetail(res: Response, fallback: string): Promise<string> {
  try {
    const body = (await res.json()) as { detail?: unknown };
    if (typeof body.detail === 'string' && body.detail) return `${res.status}: ${body.detail}`;
  } catch {
    // Not JSON; fall back to status code.
  }
  return `${fallback} (${res.status})`;
}
