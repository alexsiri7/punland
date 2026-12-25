import { apiBase } from './api';
import { authHeaders } from './auth';
import { PLAYER_KEY } from './player';
import { SAVE_KEY } from './save';
import { safeLocalStorage } from './storage';

// The player's own data (accounts spec, "Your data"): GET and DELETE /account/data, for the whole
// account. `player` is the anonymous id of a game from before sign-in, to include that game too.

/** The query parameter that opens "Your data" on the title screen (/?your-data). */
export const YOUR_DATA = 'your-data';

/** Why a request came to nothing: the session is over, or the server didn't do or confirm it. */
export type DataProblem = 'signed-out' | 'failed';

export interface AccountDataOptions {
  base: string;
  fetch: typeof globalThis.fetch;
  headers: Record<string, string>;
}

async function request(method: 'GET' | 'DELETE', player: string | null, options: Partial<AccountDataOptions>): Promise<Response | DataProblem> {
  const fetch = options.fetch ?? globalThis.fetch.bind(globalThis);
  const query = player === null ? '' : `?${new URLSearchParams({ player })}`;
  const res = await fetch(`${options.base ?? apiBase()}/account/data${query}`, {
    method,
    headers: options.headers ?? authHeaders(),
  });
  if (res.status === 401) return 'signed-out';
  return res.ok ? res : 'failed';
}

/** Everything the backend keeps of the account, as a JSON file. */
export async function downloadData(player: string | null, options: Partial<AccountDataOptions> = {}): Promise<Blob | DataProblem> {
  try {
    const res = await request('GET', player, options);
    // The body is read here, so a download that breaks off part-way is a failure too.
    return typeof res === 'string' ? res : await res.blob();
  } catch {
    return 'failed';
  }
}

/** Deletes it. It may take a while: the backend waits for a chat turn still being answered. */
export async function deleteData(player: string | null, options: Partial<AccountDataOptions> = {}): Promise<'deleted' | DataProblem> {
  try {
    const res = await request('DELETE', player, options);
    return typeof res === 'string' ? res : 'deleted';
  } catch {
    return 'failed';
  }
}

/** Forgets the game this browser played before sign-in. */
export function forgetLegacy(storage: Storage | null = safeLocalStorage()): void {
  try {
    storage?.removeItem(PLAYER_KEY);
    storage?.removeItem(SAVE_KEY);
  } catch {
    // Blocked storage: there was nothing to read from it either.
  }
}
