// Telemetry and feedback (telemetry spec): what the player does, sent in small batches to the
// backend's POST /telemetry, and a player's feedback to POST /feedback. Both go to the game's own
// API with the signed-in session, like saves, and both are best effort: a failure is dropped,
// never shown, and never slows the game. A player who turns "Share play data" off in Settings
// sends no play events (feedback is only ever sent on purpose).
import { apiBase } from './api';
import { authHeaders } from './auth';

/** Where the "Share play data" choice is kept; 'off' turns telemetry off. */
export const SHARING_KEY = 'punland.telemetry';
/** Events wait at most this long before they go. */
export const FLUSH_MS = 20_000;
/** A batch goes as soon as it holds this many. */
export const BATCH = 40;
/** Events held at most while the backend can't be reached; the oldest go first. */
const MAX_QUEUE = 400;

export interface PlayEvent {
  kind: string;
  /** This browser's clock, in milliseconds since the epoch. */
  t: number;
  data: Record<string, unknown>;
}

export type FeedbackResult = 'sent' | 'limit' | 'failed';

export interface TelemetryOptions {
  base: string;
  headers: () => Record<string, string>;
  fetch: typeof fetch;
  now: () => number;
  storage: Pick<Storage, 'getItem' | 'setItem'> | null;
  page: Pick<Window, 'addEventListener' | 'setInterval'> | null;
  /** One page's play: a fresh id per game started. */
  session: string;
}

function safeStorage(): Storage | null {
  try {
    return globalThis.localStorage ?? null;
  } catch {
    return null;
  }
}

function newSession(): string {
  return globalThis.crypto?.randomUUID?.() ?? `s-${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
}

export class Telemetry {
  private readonly options: TelemetryOptions;
  private queue: PlayEvent[] = [];
  private sending = false;
  private readonly leaving: (() => void)[] = [];

  constructor(
    /** The game played: its id, as saves name it. */
    readonly game: string,
    options: Partial<TelemetryOptions> = {},
  ) {
    const page = options.page !== undefined ? options.page : typeof window === 'undefined' ? null : window;
    this.options = {
      base: options.base ?? apiBase(),
      headers: options.headers ?? (() => authHeaders()),
      fetch: options.fetch ?? globalThis.fetch.bind(globalThis),
      now: options.now ?? Date.now,
      storage: options.storage !== undefined ? options.storage : safeStorage(),
      page,
      session: options.session ?? newSession(),
    };
    page?.setInterval(() => void this.flush(), FLUSH_MS);
    // Leaving the page (closing the tab, a phone putting it away): what waits goes now.
    page?.addEventListener('pagehide', () => void this.flush(true));
    page?.addEventListener('visibilitychange', () => {
      if (typeof document !== 'undefined' && document.visibilityState === 'hidden') void this.flush(true);
    });
  }

  get session(): string {
    return this.options.session;
  }

  /** Whether the player shares play data (Settings, "Share play data"): on unless turned off. */
  sharing(): boolean {
    try {
      return this.options.storage?.getItem(SHARING_KEY) !== 'off';
    } catch {
      return true;
    }
  }

  setSharing(on: boolean): void {
    try {
      this.options.storage?.setItem(SHARING_KEY, on ? 'on' : 'off');
    } catch {
      // Not kept for the next visit; this page still follows it.
    }
    if (!on) this.queue = [];
  }

  /** Queues a play event, unless the player turned sharing off. */
  track(kind: string, data: Record<string, unknown> = {}): void {
    if (!this.sharing()) return;
    this.queue.push({ kind, t: this.options.now(), data });
    if (this.queue.length > MAX_QUEUE) this.queue.splice(0, this.queue.length - MAX_QUEUE);
    if (this.queue.length >= BATCH) void this.flush();
  }

  /** Called as the page goes, before what waits is sent: to queue what is still being gathered. */
  onLeave(callback: () => void): void {
    this.leaving.push(callback);
  }

  /** Sends what waits, a batch at a time; `leaving`: the page is going, so the request outlives it. */
  async flush(leaving = false): Promise<void> {
    if (leaving) for (const callback of this.leaving) callback();
    if (this.sending || this.queue.length === 0) return;
    this.sending = true;
    try {
      while (this.queue.length > 0) {
        const events = this.queue.slice(0, BATCH);
        const body = JSON.stringify({ session: this.session, game: this.game, sent: this.options.now(), events });
        const ok = await this.post('/telemetry', body, leaving);
        // A batch the backend refused as malformed would be refused again: it goes too.
        if (ok === null) break;
        this.queue.splice(0, events.length);
      }
    } finally {
      this.sending = false;
    }
  }

  /** Sends the player's feedback, with where they are in the game when they let it go along. */
  async feedback(message: string, context: Record<string, unknown>): Promise<FeedbackResult> {
    const body = JSON.stringify({ session: this.session, game: this.game, message, context });
    try {
      const res = await this.options.fetch(`${this.options.base}/feedback`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...this.options.headers() },
        body,
      });
      if (res.status === 429) return 'limit';
      return res.ok ? 'sent' : 'failed';
    } catch {
      return 'failed';
    }
  }

  /** True when sent or refused for good, null when it should be tried again later. */
  private async post(path: string, body: string, keepalive: boolean): Promise<boolean | null> {
    try {
      const res = await this.options.fetch(`${this.options.base}${path}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...this.options.headers() },
        body,
        keepalive,
      });
      if (res.ok) return true;
      return res.status === 422 || res.status === 413 ? false : null;
    } catch {
      return null;
    }
  }
}
