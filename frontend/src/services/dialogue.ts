// The dialogue client: one turn of a conversation is one POST /dialogue/turn to the backend
// (#6), which holds the model key and answers with a canned line itself when the AI is
// unavailable or the player's turn limit is reached. Keyed by the signed-in account (the session
// in ./auth.ts) and the game being played; the backend reads every game's character sheets itself, so none is ever sent.

import type { DialogueTurn, GameFacts } from '../domain';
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
  isObject(value) && typeof value.text === 'string' && typeof value.reaches_goal === 'boolean';

function isDialogueTurn(value: unknown): value is DialogueTurn {
  return (
    isObject(value) &&
    typeof value.line === 'string' &&
    Array.isArray(value.options) &&
    value.options.every(isOption) &&
    typeof value.goal_reached === 'boolean' &&
    typeof value.ended === 'boolean' &&
    (value.fired === undefined || value.fired === null || typeof value.fired === 'string')
  );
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
   * `carrying`. Null when the backend can't be reached, refuses, or answers with something else.
   */
  async turn(character: string, reply: string | null, carrying: readonly string[], facts?: GameFacts): Promise<DialogueTurn | null> {
    try {
      const res = await this.options.fetch(`${this.options.base}/dialogue/turn`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...this.options.headers() },
        body: JSON.stringify({
          game: this.options.game,
          character,
          reply,
          carrying,
          ...(facts ? { state: facts } : {}),
          ...(this.options.annie ? { annie: this.options.annie } : {}),
        }),
      });
      if (!res.ok) return null;
      const turn: unknown = await res.json();
      return isDialogueTurn(turn) ? turn : null;
    } catch {
      return null;
    }
  }
}
