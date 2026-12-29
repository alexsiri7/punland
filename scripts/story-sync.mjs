#!/usr/bin/env node
// Fetches a Punland game bundle from Annie (GET /api/projects/<id>/game/export) and writes
// its files into the repository according to `.annie-bundle`, pruning stale files of bundle
// extensions (e.g. `.json`) from directory-mapped folders.
//
// Usage:
//   ANNIE_API_TOKEN=... ANNIE_PROJECT_ID=... node scripts/story-sync.mjs [--repo <dir>]
//   node scripts/story-sync.mjs --sheets [--repo <dir>]
//
// Optional environment variables:
//   ANNIE_URL   Base URL for Annie (default: https://annie.interstellarai.net)

import {
  existsSync,
  lstatSync,
  mkdirSync,
  readdirSync,
  readFileSync,
  realpathSync,
  unlinkSync,
  writeFileSync,
} from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

export const DEFAULT_ANNIE_URL = 'https://annie.interstellarai.net';

function toPosix(relPath) {
  return relPath.split(path.sep).join('/');
}

/**
 * Parses `.annie-bundle` text into ordered `{ prefix, dest }` mappings.
 * Lines starting with `#` and trailing `#` comments are ignored.
 */
export function parseBundleMap(text) {
  const pairs = [];
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.split('#')[0].trim();
    if (!line) continue;
    const parts = line.split(/\s+/);
    if (parts.length !== 2) {
      throw new Error(`.annie-bundle: expected '<bundle-prefix> <repo-path>', got: ${raw.trimEnd()}`);
    }
    pairs.push({ prefix: parts[0], dest: parts[1] });
  }
  if (pairs.length === 0) {
    throw new Error('.annie-bundle: no mappings');
  }
  return pairs;
}

/** Reads and parses `<repoDir>/.annie-bundle`. */
export function loadBundleMap(repoDir) {
  const mapPath = path.join(repoDir, '.annie-bundle');
  return parseBundleMap(readFileSync(mapPath, 'utf8'));
}

/**
 * Returns every matching mapping `{ prefix, dest, rel }` for `bundlePath`, in `.annie-bundle`
 * order, or `[]` if no prefix matches (e.g. `manifest.json`).
 */
export function matchTargets(pairs, bundlePath) {
  const matches = [];
  for (const pair of pairs) {
    const { prefix, dest } = pair;
    if (bundlePath === prefix || (prefix.endsWith('/') && bundlePath.startsWith(prefix))) {
      matches.push({ prefix, dest, rel: dest + bundlePath.slice(prefix.length) });
    }
  }
  return matches;
}

/**
 * Returns the first matching mapping `{ prefix, dest, rel }` for `bundlePath`,
 * or `null` if no prefix matches (e.g. `manifest.json`).
 */
export function matchTarget(pairs, bundlePath) {
  return matchTargets(pairs, bundlePath)[0] ?? null;
}

/** Resolves symlinks on the deepest existing ancestor of `absPath`, or returns `null` on a dangling symlink. */
function resolveCanonical(absPath) {
  const tail = [];
  let current = path.resolve(absPath);
  while (true) {
    try {
      const real = realpathSync(current);
      return tail.length === 0 ? real : path.resolve(real, ...tail.reverse());
    } catch (err) {
      if (err?.code !== 'ENOENT') throw err;
      try {
        if (lstatSync(current).isSymbolicLink()) return null;
      } catch (lstatErr) {
        if (lstatErr?.code !== 'ENOENT') throw lstatErr;
      }
      const parent = path.dirname(current);
      if (parent === current) return path.resolve(current, ...tail.reverse());
      tail.push(path.basename(current));
      current = parent;
    }
  }
}

function isStrictlyInside(parentDir, candidatePath) {
  const rel = path.relative(parentDir, candidatePath);
  return Boolean(rel) && rel !== '.' && !rel.startsWith('..') && !path.isAbsolute(rel);
}

/**
 * Resolves repo-relative `relPath` inside `realRepo`, refusing any path that escapes
 * the repository, points to the repository root, enters `.git`, or traverses a dangling symlink.
 */
export function resolveInside(realRepo, relPath) {
  if (
    typeof relPath !== 'string' ||
    relPath === '' ||
    relPath.includes('\0') ||
    relPath.includes('\\') ||
    path.isAbsolute(relPath)
  ) {
    return null;
  }
  const realDest = resolveCanonical(path.resolve(realRepo, relPath));
  if (realDest === null) return null;
  if (!isStrictlyInside(realRepo, realDest)) return null;
  const segments = path.relative(realRepo, realDest).split(path.sep);
  if (segments[0] === '.git' || segments.includes('.git')) return null;
  return realDest;
}

function isExistingSymlink(absPath) {
  try {
    return lstatSync(absPath).isSymbolicLink();
  } catch (err) {
    if (err?.code === 'ENOENT') return false;
    throw err;
  }
}

/** The written chats: Annie holds only the stages fixed there, the repo all of them. */
const CHATS_BUNDLE_PATH = 'content/chats.json';
/** Derived sheet conditions projection for the engine (`frontend/src/content/sheets.json`, #547). */
const SHEETS_BUNDLE_PATH = 'content/sheets.json';
const SHEET_BUNDLE_FILE = /^characters\/([^/]+)\.json$/;
const SHEET_CONDITION_LISTS = [
  'situation',
  'knowsText',
  'mustNotReveal',
  'must_say',
  'goals',
  'brief',
];

/**
 * Projects each character sheet down to its conditional `when` clauses (no prose),
 * omitting unconditional entries, empty lists, and characters with no conditional entries.
 */
export function extractSheetConditions(sheetsById) {
  const out = {};
  for (const id of Object.keys(sheetsById).sort()) {
    const sheet = sheetsById[id];
    if (!sheet || typeof sheet !== 'object') continue;
    const conds = {};
    for (const list of SHEET_CONDITION_LISTS) {
      const entries = sheet[list];
      if (!Array.isArray(entries)) continue;
      const whens = entries
        .map((entry) => (entry && Array.isArray(entry.when) ? entry.when : []))
        .filter((when) => when.length > 0);
      if (whens.length > 0) conds[list] = whens;
    }
    if (Object.keys(conds).length > 0) out[id] = conds;
  }
  return `${JSON.stringify(out, null, 2)}\n`;
}

/**
 * Rebuilds `frontend/src/content/sheets.json` from the repository's packaged character sheets
 * (`backend/src/punland_api/content/characters/*.json`) without contacting Annie.
 */
export function writeSheets(repoDir, options = {}) {
  const log = options.log ?? (() => {});
  const realRepo = realpathSync(repoDir);
  const pairs = options.pairs ?? loadBundleMap(realRepo);
  const charsMapping = pairs.find((p) => p.prefix === 'characters/');
  if (!charsMapping) throw new Error('.annie-bundle: missing characters/ mapping');
  const charsDir = resolveInside(realRepo, charsMapping.dest);
  if (charsDir === null || !existsSync(charsDir)) {
    throw new Error(`packaged sheets directory not found: ${charsMapping.dest}`);
  }
  const sheetsById = {};
  for (const entry of readdirSync(charsDir, { withFileTypes: true })) {
    if (!entry.isFile() || !entry.name.endsWith('.json')) continue;
    const id = entry.name.slice(0, -5);
    sheetsById[id] = JSON.parse(readFileSync(path.join(charsDir, entry.name), 'utf8'));
  }
  const content = extractSheetConditions(sheetsById);
  const targets = matchTargets(pairs, SHEETS_BUNDLE_PATH);
  if (targets.length === 0) throw new Error('.annie-bundle: no mapping for content/sheets.json');
  const written = [];
  for (const matched of targets) {
    const destAbs = resolveInside(realRepo, matched.rel);
    if (destAbs === null) throw new Error(`bundle path escapes the repo: ${SHEETS_BUNDLE_PATH}`);
    if (isExistingSymlink(path.resolve(realRepo, matched.rel)) || isExistingSymlink(destAbs)) {
      throw new Error(`bundle path targets a symlink: ${SHEETS_BUNDLE_PATH}`);
    }
    mkdirSync(path.dirname(destAbs), { recursive: true });
    writeFileSync(destAbs, content, 'utf8');
    const rel = toPosix(path.relative(realRepo, destAbs));
    written.push(rel);
    log(rel);
  }
  return written;
}

/**
 * Annie's chat stages laid over the repo's by character and stage id, so a sync keeps every stage
 * Annie doesn't hold. A stage Annie holds takes the repo stage's place, keeping the repo's `note`
 * where Annie's has none.
 */
export function mergeChats(repoText, bundleText) {
  const merged = JSON.parse(repoText);
  for (const [character, stages] of Object.entries(JSON.parse(bundleText).chats ?? {})) {
    const own = (merged.chats[character] ??= []);
    for (const stage of stages) {
      const at = own.findIndex((s) => s.id === stage.id);
      if (at < 0) {
        own.push(stage);
        continue;
      }
      const { note, topics, ...rest } = stage;
      const kept = own[at];
      own[at] = {
        ...rest,
        ...((note ?? kept.note) !== undefined && { note: note ?? kept.note }),
        topics,
      };
    }
  }
  return `${JSON.stringify(merged, null, 2)}\n`;
}

function walkPrune(realRepo, dir, writtenAbs, extensions, deleted) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (entry.isSymbolicLink()) continue;
    const fullPath = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      if (entry.name === '.git') continue;
      walkPrune(realRepo, fullPath, writtenAbs, extensions, deleted);
    } else if (entry.isFile()) {
      const ext = path.extname(entry.name);
      if (!extensions.has(ext)) continue;
      if (writtenAbs.has(realpathSync(fullPath))) continue;
      unlinkSync(fullPath);
      deleted.push(toPosix(path.relative(realRepo, fullPath)));
    }
  }
}

/**
 * Writes `bundle` (`{ files: [{ path, content, encoding? }] }`) into `repoDir` according
 * to `<repoDir>/.annie-bundle`, then prunes stale files of bundle extensions from
 * directory-mapped folders. Validates all entries and paths before writing anything.
 */
export function writeBundle(bundle, repoDir, options = {}) {
  const log = options.log ?? (() => {});
  if (!bundle || typeof bundle !== 'object' || !Array.isArray(bundle.files) || bundle.files.length === 0) {
    throw new Error('bundle has no files');
  }

  const realRepo = realpathSync(repoDir);
  const pairs = options.pairs ?? loadBundleMap(realRepo);

  // Validate directory mapping roots upfront.
  const dirRoots = new Map();
  for (const { prefix, dest } of pairs) {
    if (!prefix.endsWith('/')) continue;
    const root = resolveInside(realRepo, dest);
    if (root === null) {
      throw new Error(`.annie-bundle: ${dest} is outside the repo`);
    }
    dirRoots.set(`${prefix}\0${dest}`, root);
  }

  // Validate every entry and resolve destinations before touching the filesystem.
  const entries = [...bundle.files];
  for (const entry of entries) {
    if (
      !entry ||
      typeof entry !== 'object' ||
      typeof entry.path !== 'string' ||
      typeof entry.content !== 'string' ||
      (entry.encoding !== undefined && entry.encoding !== 'utf8')
    ) {
      throw new Error(`bundle file not understood: ${String(entry?.path).slice(0, 80)}`);
    }
  }

  // Synthesize `content/sheets.json` from any `characters/*.json` sheets when the bundle doesn't
  // include it, so the existing `content/` mapping writes it and keeps pruning from deleting it.
  if (!entries.some((e) => e.path === SHEETS_BUNDLE_PATH)) {
    const sheetsById = {};
    for (const entry of entries) {
      const match = SHEET_BUNDLE_FILE.exec(entry.path);
      if (match) sheetsById[match[1]] = JSON.parse(entry.content);
    }
    if (Object.keys(sheetsById).length > 0) {
      entries.push({ path: SHEETS_BUNDLE_PATH, content: extractSheetConditions(sheetsById) });
    }
  }

  const planned = [];
  const skipped = [];
  for (const entry of entries) {
    const matches = matchTargets(pairs, entry.path);
    if (matches.length === 0) {
      skipped.push(entry.path);
      continue;
    }
    for (const matched of matches) {
      const destAbs = resolveInside(realRepo, matched.rel);
      if (destAbs === null) {
        throw new Error(`bundle path escapes the repo: ${entry.path}`);
      }
      if (matched.prefix.endsWith('/')) {
        const dirRoot = dirRoots.get(`${matched.prefix}\0${matched.dest}`);
        if (!isStrictlyInside(dirRoot, destAbs)) {
          throw new Error(`bundle path escapes the repo: ${entry.path}`);
        }
      }
      if (isExistingSymlink(path.resolve(realRepo, matched.rel)) || isExistingSymlink(destAbs)) {
        throw new Error(`bundle path targets a symlink: ${entry.path}`);
      }
      planned.push({
        rel: toPosix(path.relative(realRepo, destAbs)),
        destAbs,
        content:
          entry.path === CHATS_BUNDLE_PATH && existsSync(destAbs)
            ? mergeChats(readFileSync(destAbs, 'utf8'), entry.content)
            : entry.content,
      });
    }
  }

  const writtenAbs = new Set();
  const extensions = new Set();
  const written = [];
  for (const item of planned) {
    mkdirSync(path.dirname(item.destAbs), { recursive: true });
    writeFileSync(item.destAbs, item.content, 'utf8');
    const canonical = realpathSync(item.destAbs);
    writtenAbs.add(canonical);
    const ext = path.extname(canonical);
    if (ext) extensions.add(ext);
    written.push(item.rel);
    log(item.rel);
  }

  // A game with no chat fixed exports no chats at all: the repo's stay.
  for (const { rel } of matchTargets(pairs, CHATS_BUNDLE_PATH)) {
    const kept = resolveInside(realRepo, rel);
    if (kept !== null && existsSync(kept)) writtenAbs.add(realpathSync(kept));
  }

  const deleted = [];
  const prunedRoots = new Set();
  for (const { prefix, dest } of pairs) {
    if (!prefix.endsWith('/')) continue;
    const root = dirRoots.get(`${prefix}\0${dest}`);
    if (prunedRoots.has(root)) continue;
    prunedRoots.add(root);
    if (!existsSync(root) || !lstatSync(root).isDirectory()) continue;
    walkPrune(realRepo, root, writtenAbs, extensions, deleted);
  }
  deleted.sort();
  for (const rel of deleted) {
    log(`deleted ${rel}`);
  }

  return { written, deleted, skipped };
}

/**
 * Fetches the exported game bundle from Annie without following redirects.
 * Throws on non-200 responses with Annie's error message.
 */
export async function fetchBundle({
  annieUrl = DEFAULT_ANNIE_URL,
  projectId,
  token,
  fetchImpl = globalThis.fetch,
}) {
  if (!projectId) throw new Error('ANNIE_PROJECT_ID is required');
  if (!token) throw new Error('ANNIE_API_TOKEN is required');

  const base = annieUrl.replace(/\/+$/, '');
  const url = `${base}/api/projects/${encodeURIComponent(projectId)}/game/export`;
  const response = await fetchImpl(url, {
    method: 'GET',
    headers: { Authorization: `Bearer ${token}` },
    redirect: 'manual',
  });

  if (response.status !== 200) {
    const raw = await response.text().catch(() => '');
    let reason = '';
    try {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed.error === 'string' && parsed.error.trim()) {
        reason = parsed.error.trim();
      }
    } catch {
      // Response body was not JSON; fall back to raw text.
    }
    if (!reason) {
      reason = raw.trim().slice(0, 1500) || `HTTP ${response.status}`;
    }
    throw new Error(`Annie refused game export (HTTP ${response.status}): ${reason}`);
  }

  let bundle;
  try {
    bundle = await response.json();
  } catch {
    throw new Error('Annie returned invalid JSON for game export');
  }
  if (!bundle || typeof bundle !== 'object' || !Array.isArray(bundle.files)) {
    throw new Error('Annie game export response has no files list');
  }
  return bundle;
}

function parseCliArgs(argv) {
  let repoDir = process.cwd();
  let sheets = false;
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--repo') {
      const next = argv[i + 1];
      if (!next) throw new Error('--repo requires a directory path');
      repoDir = next;
      i++;
    } else if (argv[i] === '--sheets') {
      sheets = true;
    } else {
      throw new Error(`Unknown argument: ${argv[i]}`);
    }
  }
  return { repoDir, sheets };
}

async function main() {
  const { repoDir, sheets } = parseCliArgs(process.argv.slice(2));
  if (sheets) {
    writeSheets(repoDir, { log: (line) => console.log(line) });
    return;
  }
  const annieUrl = process.env.ANNIE_URL || DEFAULT_ANNIE_URL;
  const projectId = process.env.ANNIE_PROJECT_ID;
  const token = process.env.ANNIE_API_TOKEN;

  const bundle = await fetchBundle({ annieUrl, projectId, token });
  writeBundle(bundle, repoDir, { log: (line) => console.log(line) });
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  main().catch((err) => {
    console.error(err instanceof Error ? err.message : String(err));
    process.exit(1);
  });
}
