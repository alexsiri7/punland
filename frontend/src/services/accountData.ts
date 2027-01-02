import type { SaveGame } from '../domain/save';
import { apiBase } from './api';

// The player's own data (accounts spec, "Your data"): GET and DELETE /account/data, for the whole
// account. `token` is the session's that the player was shown: another tab may have signed in as
// someone else since, whose data this must not touch.

/** The query parameter that opens "Your data" on the title screen (/?your-data). */
export const YOUR_DATA = 'your-data';

/** Why a request came to nothing: the session is over, or the server didn't do or confirm it. */
export type DataProblem = 'signed-out' | 'failed';

export interface AccountDataOptions {
  base: string;
  fetch: typeof globalThis.fetch;
}

async function request(method: 'GET' | 'DELETE', token: string, options: Partial<AccountDataOptions>): Promise<Response | DataProblem> {
  const fetch = options.fetch ?? globalThis.fetch.bind(globalThis);
  const res = await fetch(`${options.base ?? apiBase()}/account/data`, {
    method,
    headers: { Authorization: `Bearer ${token}` },
  });
  if (res.status === 401) return 'signed-out';
  return res.ok ? res : 'failed';
}

/**
 * Everything the backend keeps of the account, as a JSON file. `old`, a game from before sign-in
 * that only this browser has, goes in among the saves.
 */
export async function downloadData(token: string, old: SaveGame | null, options: Partial<AccountDataOptions> = {}): Promise<Blob | DataProblem> {
  try {
    const res = await request('GET', token, options);
    if (typeof res === 'string') return res;
    // The body is read here, so a download that breaks off part-way is a failure too.
    if (!old) return await res.blob();
    const data = (await res.json()) as { saves: unknown[] };
    const saves = [...data.saves, { site: null, slot: null, game: old, updated_at: old.savedAt }];
    return new Blob([JSON.stringify({ ...data, saves })], { type: 'application/json' });
  } catch {
    return 'failed';
  }
}

/** Deletes it. It may take a while: the backend waits for a chat turn still being answered. */
export async function deleteData(token: string, options: Partial<AccountDataOptions> = {}): Promise<'deleted' | DataProblem> {
  try {
    const res = await request('DELETE', token, options);
    return typeof res === 'string' ? res : 'deleted';
  } catch {
    return 'failed';
  }
}
