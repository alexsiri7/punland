import { apiBase } from './api';
import { PLAYER_KEY } from './player';
import { SAVE_KEY } from './save';
import { safeLocalStorage } from './storage';

// The player's own data (accounts spec, "Your data"): GET and DELETE /account/data, for the whole
// account. `token` is the session's that the player was shown: another tab may have signed in as
// someone else since, whose data this must not touch. `player` is the anonymous id of a game from before sign-in, to include that game too.

/** The query parameter that opens "Your data" on the title screen (/?your-data). */
export const YOUR_DATA = 'your-data';

/** Why a request came to nothing: the session is over, or the server didn't do or confirm it. */
export type DataProblem = 'signed-out' | 'failed';

export interface AccountDataOptions {
  base: string;
  fetch: typeof globalThis.fetch;
}

async function request(method: 'GET' | 'DELETE', token: string, player: string | null, options: Partial<AccountDataOptions>): Promise<Response | DataProblem> {
  const fetch = options.fetch ?? globalThis.fetch.bind(globalThis);
  const query = player === null ? '' : `?${new URLSearchParams({ player })}`;
  const res = await fetch(`${options.base ?? apiBase()}/account/data${query}`, {
    method,
    headers: { Authorization: `Bearer ${token}` },
  });
  if (res.status === 401) return 'signed-out';
  return res.ok ? res : 'failed';
}

/** Everything the backend keeps of the account, as a JSON file. */
export async function downloadData(token: string, player: string | null, options: Partial<AccountDataOptions> = {}): Promise<Blob | DataProblem> {
  try {
    const res = await request('GET', token, player, options);
    // The body is read here, so a download that breaks off part-way is a failure too.
    return typeof res === 'string' ? res : await res.blob();
  } catch {
    return 'failed';
  }
}

/** Deletes it. It may take a while: the backend waits for a chat turn still being answered. */
export async function deleteData(token: string, player: string | null, options: Partial<AccountDataOptions> = {}): Promise<'deleted' | DataProblem> {
  try {
    const res = await request('DELETE', token, player, options);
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
