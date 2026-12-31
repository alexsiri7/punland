import { MODELS_FILE, models, readRegistry, type Registry } from '../assets/registry';
import { type ModelFiles, validateAssets } from '../assets/validate';
import { type ContentIssue, MANIFEST_FILE, readBuiltIn, readContent, readManifest, type ReadOptions, SHEET_FILE } from '../content';
import type { Content } from '../domain';
import { type Fetched, fetchBytes, fetchJson } from '../services/bundle';

/** A game to play: its content and the models it is drawn with. */
export interface Game {
  /** What its saves are stamped with. */
  id: string;
  name: string;
  content: Content;
  registry: Registry;
  /** What the validator warns the story's author of, though the game plays; dev mode lists it. */
  warnings: readonly string[];
}

const TUNE_STORY = 'tune-story';

/**
 * The game the backend is told a conversation belongs to: none for Tune Story, whose character
 * sheets it keeps itself, and another game's id, whose sheets it reads from that game's bundle.
 */
export function dialogueGame({ id }: Game): string | null {
  return id === TUNE_STORY ? null : id;
}

/** The game built into this engine: Tune Story's content in this repository, checked as it loads. */
export function builtInGame(): Game {
  const { content, warnings } = readBuiltIn();
  return { id: TUNE_STORY, name: 'Tune Story', content, registry: models, warnings: warnings.map(describe) };
}

export type Loaded = { game: Game } | { problems: string[] };

/**
 * The game in the bundle whose manifest is at `manifestUrl` (bundle-loading spec), checked with
 * the validators the built-in game is: its content as it loads, and its registry against its
 * content and its model files. Models are named by their path on this site (`site`), not in the
 * bundle. A bundle on another origin, outside bundles/<its game>/, with a schema version this
 * engine doesn't play, or with any problem is refused, its problems listed by file and field.
 */
export async function loadBundle(
  manifestUrl: URL,
  site: URL,
  fetch: typeof globalThis.fetch = globalThis.fetch.bind(globalThis),
): Promise<Loaded> {
  if (manifestUrl.origin !== site.origin) return { problems: [`${manifestUrl.href}: is not on this site`] };

  const manifestJson = await fetchJson(manifestUrl, fetch);
  if (!manifestJson.ok) return { problems: [`${MANIFEST_FILE}: ${manifestJson.error}`] };
  const { manifest, issues } = readManifest(manifestJson.value);
  if (!manifest) return { problems: issues.map(describe) };
  const folder = `/bundles/${manifest.game}/${MANIFEST_FILE}`;
  if (manifestUrl.pathname !== folder)
    return { problems: [`${manifestUrl.href}: the bundle of ${manifest.game} must be at ${folder}`] };

  const wanted = manifest.files.filter(
    (file) => file.startsWith('content/') || SHEET_FILE.test(file) || file === MODELS_FILE,
  );
  const fetched = await Promise.all(
    wanted.map(async (file) => [file, await fetchOnSite(file, manifestUrl, site, fetchJson, fetch)] as const),
  );
  const files: Record<string, unknown> = {};
  const problems: string[] = [];
  for (const [file, result] of fetched) {
    if (result.ok) files[file] = result.value;
    else problems.push(`${file}: ${result.error}`);
  }
  if (problems.length > 0) return { problems };
  return checkGame(manifest, files, { withSheets: true }, site, fetch);
}

/**
 * The game in a bundle's files already in hand, not fetched from this site (Annie's export, or a
 * draft that rides in the link), checked as loadBundle checks a bundle: its manifest, its content
 * and its registry against models on this site. `withSheets` says whether the files are to carry
 * the character sheets: Annie's export does, a link's draft doesn't.
 */
export async function gameFromFiles(
  files: Record<string, unknown>,
  options: ReadOptions,
  site: URL,
  fetch: typeof globalThis.fetch = globalThis.fetch.bind(globalThis),
): Promise<Loaded> {
  const { manifest, issues } = readManifest(files[MANIFEST_FILE]);
  if (!manifest) return { problems: issues.map(describe) };
  return checkGame(manifest, files, options, site, fetch);
}

/**
 * A `#draft=` link's game with the sheets and `says` lines its characters talk from: the link
 * carries no sheets, and the backend plays a draft of Tune Story with its own copy of both, so
 * what applies in a chat is worked out on the same copy. A draft of any other game has none.
 */
export function withBackendSheets(draft: Game): Game {
  if (draft.id !== TUNE_STORY) return draft;
  const { sheets, says } = builtInGame().content;
  return { ...draft, content: { ...draft.content, says, ...(sheets && { sheets }) } };
}

async function checkGame(
  manifest: { game: string; name: string },
  files: Record<string, unknown>,
  options: ReadOptions,
  site: URL,
  fetch: typeof globalThis.fetch,
): Promise<Loaded> {
  const { content, issues: contentIssues, warnings } = readContent(files, options);
  if (!content) return { problems: contentIssues.map(describe) };

  const registryJson = files[MODELS_FILE];
  const { registry } = readRegistry(registryJson);
  const assetIssues = validateAssets(registryJson, content, await modelFiles(registry, site, fetch));
  if (assetIssues.length > 0) return { problems: assetIssues.map(describe) };

  return { game: { id: manifest.game, name: manifest.name, content, registry, warnings: warnings.map(describe) } };
}

/** The registry's model files that can be had; validateAssets reports the rest as missing. */
async function modelFiles(registry: Registry, site: URL, fetch: typeof globalThis.fetch): Promise<ModelFiles> {
  const paths = [...new Set(Object.values(registry).map(({ model3d }) => model3d.file))];
  const root = new URL('/', site);
  const fetched = await Promise.all(
    paths.map(async (path) => [path, await fetchOnSite(path, root, site, fetchBytes, fetch)] as const),
  );
  return Object.fromEntries(fetched.flatMap(([path, result]) => (result.ok ? [[path, result.value]] : [])));
}

/** The file a bundle names by `path` from `base`, fetched only when that is an address on this site. */
async function fetchOnSite<T>(
  path: string,
  base: URL,
  site: URL,
  get: (url: URL, fetch: typeof globalThis.fetch) => Promise<Fetched<T>>,
  fetch: typeof globalThis.fetch,
): Promise<Fetched<T>> {
  const url = URL.parse(path, base);
  if (!url) return { ok: false, error: 'is not a valid address' };
  if (url.origin !== site.origin) return { ok: false, error: 'is not on this site' };
  return get(url, fetch);
}

function describe({ file, field, message }: ContentIssue): string {
  return `${file}${field ? ` ${field}` : ''}: ${message}`;
}
