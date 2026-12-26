import type { DraftStart } from './draft';

/**
 * The dev site playing a game straight from Annie (bundle-loading spec, "Playing from Annie"):
 * `#annie=<project>` names an Annie GAME project; the page reads its export from Annie with a
 * game-export token the author connected it with (`&token=` once, then kept in this browser), so a
 * reload plays the latest saved edits. `&room=` with `&cutscene=` or `&talk=` says where to start,
 * and `&act=` in which act (in the game's start room unless `&room=` says).
 * Only the dev build's CSP lets the page reach Annie; production can't.
 */
export const ANNIE_ORIGIN = 'https://annie.interstellarai.net';
export const TOKEN_KEY = 'punland.annie.token.v1';
/** The Annie project the dev site was last opened from: a plain visit plays it live too. */
export const PROJECT_KEY = 'punland.annie.project.v1';

/**
 * On the dev site, a plain visit (no `#annie=`, no `?builtin`) plays the project this browser was
 * last connected to, live from Annie; null to play the built-in game.
 */
export function rememberedAnnieLink(devSite: boolean, search: string, storage: Pick<Storage, 'getItem'> | null): AnnieLink | null {
  if (!devSite || new URLSearchParams(search).has('builtin')) return null;
  const project = storage?.getItem(PROJECT_KEY) ?? null;
  const token = storage?.getItem(TOKEN_KEY) ?? null;
  if (project === null || token === null || !PROJECT.test(project)) return null;
  return { project, start: null, token: null };
}

const PROJECT = /^[a-z0-9]{1,40}$/;
/** Annie's personal tokens, as the backend checks them (annie.py TOKEN_PATTERN). */
const TOKEN = /^annie_pat_[A-Za-z0-9_-]{20,100}$/;
const ID = /^[a-z0-9][a-z0-9-]{0,63}$/;

export interface AnnieLink {
  project: string;
  /** Where to start, past the title screen; null to show the title screen as usual. */
  start: DraftStart | null;
  /** A token the link brought, to keep; null when it brought none, or one that isn't Annie's format. */
  token: string | null;
}

/** What `#annie=` asks for, or null when the fragment names no Annie project. */
export function readAnnieLink(hash: string): AnnieLink | { problem: string } | null {
  const params = new URLSearchParams(hash.replace(/^#/, ''));
  const project = params.get('annie');
  if (project === null) return null;
  if (!PROJECT.test(project)) return { problem: `annie: "${project}" is not an Annie project id` };
  const room = params.get('room');
  const cutscene = params.get('cutscene');
  const talk = params.get('talk');
  const act = params.get('act');
  if (act !== null && !ID.test(act)) return { problem: 'act: must be an act id' };
  let start: DraftStart | null = null;
  if (room !== null) {
    if (!ID.test(room)) return { problem: 'room: must be a room id' };
    if (cutscene !== null) {
      if (!/^\d{1,3}$/.test(cutscene)) return { problem: 'cutscene: must be a whole number' };
      start = { room, cutscene: Number(cutscene) };
    } else if (talk !== null) {
      if (!ID.test(talk)) return { problem: 'talk: must be a character id' };
      start = { room, talk };
    } else start = { room };
  }
  // An act alone starts in the game's start room.
  if (act !== null) start = { ...start, act };
  const token = params.get('token');
  return { project, start, token: token !== null && TOKEN.test(token) ? token : null };
}

/**
 * The Annie link in the page's address, its project and token kept in this browser. A link can
 * come from anyone, and "Save to Annie" sends edits to the project it names, so one that would
 * replace a different project or token is kept only once the person confirms it; declined, it
 * leaves the address and the page is a plain visit. The token leaves the address in every case.
 */
export function takeAnnieLink(
  page: { location: Pick<Location, 'href' | 'hash'>; history: Pick<History, 'replaceState'>; confirm: (message: string) => boolean },
  storage: Pick<Storage, 'getItem' | 'setItem'> | null,
): AnnieLink | { problem: string } | null {
  const link = readAnnieLink(page.location.hash);
  if (!link) return null;
  page.history.replaceState(null, '', withoutToken(page.location.href));
  if ('problem' in link) return link;
  const question = replacing(link, storage);
  if (question !== null && !page.confirm(question)) {
    const url = new URL(page.location.href);
    url.hash = '';
    page.history.replaceState(null, '', url.href);
    return null;
  }
  try {
    storage?.setItem(PROJECT_KEY, link.project);
    if (link.token !== null) storage?.setItem(TOKEN_KEY, link.token);
  } catch {
    // Not kept: Annie's connect page is offered again.
  }
  return link;
}

/** What to ask before `link` replaces what this browser is connected with; null when it replaces nothing. */
function replacing(link: AnnieLink, storage: Pick<Storage, 'getItem'> | null): string | null {
  const project = storage?.getItem(PROJECT_KEY) ?? null;
  const token = storage?.getItem(TOKEN_KEY) ?? null;
  if (project !== null && project !== link.project)
    return `This link switches this browser from the Annie project "${project}" to "${link.project}". Edits you save will go there. Continue only if you trust the link.`;
  if (token !== null && link.token !== null && token !== link.token)
    return 'This link replaces the token this browser is connected to Annie with. Continue only if you trust the link.';
  return null;
}

/** The address without the token, for history.replaceState: a token never stays in the address bar. */
export function withoutToken(href: string): string {
  const url = new URL(href);
  const params = new URLSearchParams(url.hash.replace(/^#/, ''));
  params.delete('token');
  url.hash = params.toString();
  return url.href;
}

/** Annie's page that connects this site to the project, bringing the start back with it. */
export function connectUrl(project: string, start: DraftStart | null): string {
  const url = new URL(`/project/${encodeURIComponent(project)}/dev-site`, ANNIE_ORIGIN);
  if (start) {
    if (start.room !== undefined) url.searchParams.set('room', start.room);
    if (start.cutscene !== undefined) url.searchParams.set('cutscene', String(start.cutscene));
    if (start.talk !== undefined) url.searchParams.set('talk', start.talk);
    if (start.act !== undefined) url.searchParams.set('act', start.act);
  }
  return url.href;
}

export type AnnieRead = { files: Record<string, unknown> } | { problems: string[]; reconnect: boolean };

/**
 * The project's export from Annie as a bundle's files, parsed. A token Annie doesn't take (401,
 * 403) means connecting again; a refused export lists Annie's reasons.
 */
export async function readAnnieGame(
  project: string,
  token: string,
  fetch: typeof globalThis.fetch = globalThis.fetch.bind(globalThis),
): Promise<AnnieRead> {
  let res: Response;
  try {
    res = await fetch(`${ANNIE_ORIGIN}/api/projects/${encodeURIComponent(project)}/game/export`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: 'no-store',
    });
  } catch {
    return { problems: ['Annie could not be reached'], reconnect: false };
  }
  if (res.status === 401 || res.status === 403)
    return { problems: ['this browser is not connected to Annie, or its token was revoked'], reconnect: true };
  const body: unknown = await res.json().catch(() => null);
  if (!res.ok) {
    const error = isObject(body) && typeof body.error === 'string' ? body.error : `Annie answered ${res.status}`;
    return { problems: error.split('\n').filter(Boolean), reconnect: false };
  }
  if (!isObject(body) || !Array.isArray(body.files)) return { problems: ["Annie's answer is not a game export"], reconnect: false };
  const files: Record<string, unknown> = {};
  for (const file of body.files) {
    if (!isObject(file) || typeof file.path !== 'string' || typeof file.content !== 'string') continue;
    try {
      files[file.path] = JSON.parse(file.content);
    } catch {
      return { problems: [`${file.path}: is not JSON`], reconnect: false };
    }
  }
  return { files };
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
