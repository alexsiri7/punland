import { afterEach, describe, expect, it, vi } from 'vitest';

// Vitest runs in Node, while frontend/ has no @types/node; follow support/files.ts and load
// Node built-ins via string constants typed with the functions used here.
const NODE_FS = 'node:fs';
const NODE_OS = 'node:os';
const NODE_PATH = 'node:path';

const fs: {
  existsSync(path: string): boolean;
  mkdirSync(path: string, options?: { recursive?: boolean }): void;
  mkdtempSync(prefix: string): string;
  readFileSync(path: string, encoding: 'utf8'): string;
  rmSync(path: string, options?: { recursive?: boolean; force?: boolean }): void;
  symlinkSync(target: string, path: string): void;
  writeFileSync(path: string, data: string, encoding: 'utf8'): void;
} = await import(/* @vite-ignore */ NODE_FS);
const { tmpdir }: { tmpdir(): string } = await import(/* @vite-ignore */ NODE_OS);
const { join }: { join(...parts: string[]): string } = await import(/* @vite-ignore */ NODE_PATH);

const {
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} = fs;

interface Mapping {
  prefix: string;
  dest: string;
}

interface BundleFile {
  path: string;
  content: string;
  encoding?: string;
}

interface WriteResult {
  written: string[];
  deleted: string[];
  skipped: string[];
}

interface StorySyncModule {
  parseBundleMap(text: string): Mapping[];
  matchTarget(pairs: Mapping[], bundlePath: string): { prefix: string; dest: string; rel: string } | null;
  matchTargets(pairs: Mapping[], bundlePath: string): { prefix: string; dest: string; rel: string }[];
  resolveInside(realRepo: string, relPath: string): string | null;
  extractSheetConditions(sheetsById: Record<string, unknown>): string;
  writeSheets(repoDir: string, options?: { pairs?: Mapping[]; log?: (line: string) => void }): string[];
  writeBundle(
    bundle: { files: BundleFile[] },
    repoDir: string,
    options?: { pairs?: Mapping[]; log?: (line: string) => void },
  ): WriteResult;
  fetchBundle(options: {
    annieUrl?: string;
    projectId: string;
    token: string;
    fetchImpl?: typeof fetch;
  }): Promise<{ files: BundleFile[] }>;
}

const DEFAULT_MAP = [
  '# Punland bundle mappings',
  'content/                 frontend/src/content/',
  'content/acts.json        backend/src/punland_api/content/acts.json',
  'content/characters.json  backend/src/punland_api/content/characters.json',
  'content/says.json        backend/src/punland_api/content/says.json',
  'assets/models.json       frontend/src/assets/models.json',
  'characters/              backend/src/punland_api/content/characters/',
  '',
].join('\n');

const tempDirs: string[] = [];

function makeTempRepo(mapText = DEFAULT_MAP): string {
  const dir = mkdtempSync(join(tmpdir(), 'story-sync-test-'));
  tempDirs.push(dir);
  writeFileSync(join(dir, '.annie-bundle'), mapText, 'utf8');
  return dir;
}

afterEach(() => {
  while (tempDirs.length > 0) {
    rmSync(tempDirs.pop()!, { recursive: true, force: true });
  }
});

async function loadScript(): Promise<StorySyncModule> {
  // @ts-expect-error JS script outside frontend/ has no ambient declaration file
  return (await import('../../../scripts/story-sync.mjs')) as StorySyncModule;
}

describe('story-sync bundle map parsing', () => {
  it('parses prefixes, ignores comments and blank lines', async () => {
    const { parseBundleMap } = await loadScript();
    const pairs = parseBundleMap(`
      # leading comment
      content/   frontend/src/content/   # trailing comment

      assets/models.json frontend/src/assets/models.json
    `);
    expect(pairs).toEqual([
      { prefix: 'content/', dest: 'frontend/src/content/' },
      { prefix: 'assets/models.json', dest: 'frontend/src/assets/models.json' },
    ]);
  });

  it('rejects malformed or empty .annie-bundle files', async () => {
    const { parseBundleMap } = await loadScript();
    expect(() => parseBundleMap('# only comments\n\n')).toThrow(/no mappings/);
    expect(() => parseBundleMap('content/')).toThrow(/expected '<bundle-prefix> <repo-path>'/);
    expect(() => parseBundleMap('a b c')).toThrow(/expected '<bundle-prefix> <repo-path>'/);
  });
});

describe('story-sync bundle writing', () => {
  it('maps directory and exact-file prefixes, skips unmatched files, and logs output', async () => {
    const { writeBundle } = await loadScript();
    const repo = makeTempRepo();
    const lines: string[] = [];

    const result = writeBundle(
      {
        files: [
          { path: 'manifest.json', content: '{"schemaVersion":"1.51"}' },
          { path: 'content/items.json', content: '{"items":[]}', encoding: 'utf8' },
          { path: 'content/rooms/pub.json', content: '{"id":"pub"}' },
          { path: 'assets/models.json', content: '{"models":[]}' },
          { path: 'characters/bartender.json', content: '{"name":"Bartender"}' },
          { path: 'notes/ignored.txt', content: 'skip me' },
        ],
      },
      repo,
      { log: (line) => lines.push(line) },
    );

    expect(result).toEqual({
      written: [
        'frontend/src/content/items.json',
        'frontend/src/content/rooms/pub.json',
        'frontend/src/assets/models.json',
        'backend/src/punland_api/content/characters/bartender.json',
        'frontend/src/content/sheets.json',
      ],
      deleted: [],
      skipped: ['manifest.json', 'notes/ignored.txt'],
    });
    expect(lines).toEqual(result.written);
    expect(readFileSync(join(repo, 'frontend/src/content/rooms/pub.json'), 'utf8')).toBe('{"id":"pub"}');
    expect(readFileSync(join(repo, 'frontend/src/assets/models.json'), 'utf8')).toBe('{"models":[]}');
    expect(readFileSync(join(repo, 'backend/src/punland_api/content/characters/bartender.json'), 'utf8')).toBe(
      '{"name":"Bartender"}',
    );
    expect(existsSync(join(repo, 'manifest.json'))).toBe(false);
    expect(existsSync(join(repo, 'notes/ignored.txt'))).toBe(false);
  });

  it("lays Annie's chat stages over the repo's by id, keeping the rest and their notes", async () => {
    const { writeBundle } = await loadScript();
    const repo = makeTempRepo();
    const chats = join(repo, 'frontend/src/content/chats.json');
    mkdirSync(join(repo, 'frontend/src/content'), { recursive: true });
    const stage = (id: string, more: object) => ({ id, opening: id, topics: [], ...more });
    writeFileSync(
      chats,
      JSON.stringify({ chats: { cop: [stage('base', { note: 'n' }), stage('later', {})] } }),
      'utf8',
    );
    const items = { path: 'content/items.json', content: '{}' };

    writeBundle(
      { files: [items, { path: 'content/chats.json', content: JSON.stringify({ chats: { cop: [stage('base', { opening: 'Fixed.' }), stage('new', {})] } }) }] },
      repo,
    );
    expect(JSON.parse(readFileSync(chats, 'utf8'))).toEqual({
      chats: { cop: [stage('base', { opening: 'Fixed.', note: 'n' }), stage('later', {}), stage('new', {})] },
    });

    // No chat fixed in Annie: the export has no chats, and the repo's are not pruned.
    expect(writeBundle({ files: [items] }, repo).deleted).toEqual([]);
    expect(existsSync(chats)).toBe(true);
  });

  it('writes a bundle file to every matching mapping and keeps matchTarget backwards-compatible', async () => {
    const { matchTarget, matchTargets, parseBundleMap, writeBundle } = await loadScript();
    const pairs = parseBundleMap(DEFAULT_MAP);

    expect(matchTargets(pairs, 'content/acts.json')).toEqual([
      { prefix: 'content/', dest: 'frontend/src/content/', rel: 'frontend/src/content/acts.json' },
      {
        prefix: 'content/acts.json',
        dest: 'backend/src/punland_api/content/acts.json',
        rel: 'backend/src/punland_api/content/acts.json',
      },
    ]);
    expect(matchTarget(pairs, 'content/acts.json')).toEqual({
      prefix: 'content/',
      dest: 'frontend/src/content/',
      rel: 'frontend/src/content/acts.json',
    });
    expect(matchTargets(pairs, 'manifest.json')).toEqual([]);
    expect(matchTarget(pairs, 'manifest.json')).toBeNull();

    const repo = makeTempRepo();
    const result = writeBundle(
      {
        files: [
          { path: 'content/acts.json', content: '{"acts":[]}' },
          { path: 'content/characters.json', content: '{"characters":[]}' },
          { path: 'content/says.json', content: '{"says":[]}' },
          { path: 'content/other.json', content: '{"b":2}' },
          { path: 'characters/bartender.json', content: '{"name":"Nina"}' },
        ],
      },
      repo,
    );

    expect(result.written).toEqual([
      'frontend/src/content/acts.json',
      'backend/src/punland_api/content/acts.json',
      'frontend/src/content/characters.json',
      'backend/src/punland_api/content/characters.json',
      'frontend/src/content/says.json',
      'backend/src/punland_api/content/says.json',
      'frontend/src/content/other.json',
      'backend/src/punland_api/content/characters/bartender.json',
      'frontend/src/content/sheets.json',
    ]);
    expect(readFileSync(join(repo, 'frontend/src/content/acts.json'), 'utf8')).toBe('{"acts":[]}');
    expect(readFileSync(join(repo, 'backend/src/punland_api/content/acts.json'), 'utf8')).toBe('{"acts":[]}');
    expect(readFileSync(join(repo, 'backend/src/punland_api/content/characters.json'), 'utf8')).toBe(
      '{"characters":[]}',
    );
    expect(readFileSync(join(repo, 'backend/src/punland_api/content/says.json'), 'utf8')).toBe('{"says":[]}');
  });

  it('prunes stale .json files in directory-mapped folders while keeping code, symlinks, and exact-file siblings', async () => {
    const { writeBundle } = await loadScript();
    const repo = makeTempRepo();

    const contentDir = join(repo, 'frontend/src/content');
    const roomsDir = join(contentDir, 'rooms');
    const assetsDir = join(repo, 'frontend/src/assets');
    const backendContentDir = join(repo, 'backend/src/punland_api/content');
    const charsDir = join(backendContentDir, 'characters');
    mkdirSync(roomsDir, { recursive: true });
    mkdirSync(assetsDir, { recursive: true });
    mkdirSync(charsDir, { recursive: true });

    // Files that must survive pruning:
    writeFileSync(join(contentDir, 'index.ts'), 'export {};\n', 'utf8');
    writeFileSync(join(contentDir, 'protagonist.ts'), 'export const P = "cat";\n', 'utf8');
    writeFileSync(join(assetsDir, 'sounds.json'), '{"sounds":[]}', 'utf8');
    writeFileSync(join(backendContentDir, 'acts.json'), '{"acts":[]}', 'utf8');
    writeFileSync(join(backendContentDir, 'extra-backend.json'), '{"keep":true}', 'utf8');
    writeFileSync(join(contentDir, 'keep-target.txt'), 'target', 'utf8');
    symlinkSync(join(contentDir, 'keep-target.txt'), join(contentDir, 'linked.json'));

    // Stale .json files that must be deleted:
    writeFileSync(join(contentDir, 'obsolete.json'), '{}', 'utf8');
    writeFileSync(join(roomsDir, 'removed-room.json'), '{}', 'utf8');
    writeFileSync(join(charsDir, 'old-npc.json'), '{}', 'utf8');

    const lines: string[] = [];
    const result = writeBundle(
      {
        files: [
          { path: 'content/items.json', content: '{"items":[]}' },
          { path: 'content/rooms/pub.json', content: '{"id":"pub"}' },
          { path: 'content/says.json', content: '{"says":[]}' },
          { path: 'assets/models.json', content: '{"models":[]}' },
          { path: 'characters/bartender.json', content: '{"name":"Bartender"}' },
        ],
      },
      repo,
      { log: (line) => lines.push(line) },
    );

    expect(result.deleted).toEqual([
      'backend/src/punland_api/content/characters/old-npc.json',
      'frontend/src/content/obsolete.json',
      'frontend/src/content/rooms/removed-room.json',
    ]);
    expect(lines.slice(-3)).toEqual([
      'deleted backend/src/punland_api/content/characters/old-npc.json',
      'deleted frontend/src/content/obsolete.json',
      'deleted frontend/src/content/rooms/removed-room.json',
    ]);

    expect(existsSync(join(contentDir, 'obsolete.json'))).toBe(false);
    expect(existsSync(join(roomsDir, 'removed-room.json'))).toBe(false);
    expect(existsSync(join(charsDir, 'old-npc.json'))).toBe(false);
    expect(existsSync(join(contentDir, 'index.ts'))).toBe(true);
    expect(existsSync(join(contentDir, 'protagonist.ts'))).toBe(true);
    expect(existsSync(join(contentDir, 'linked.json'))).toBe(true);
    expect(existsSync(join(assetsDir, 'sounds.json'))).toBe(true);
    expect(existsSync(join(backendContentDir, 'acts.json'))).toBe(true);
    expect(existsSync(join(backendContentDir, 'says.json'))).toBe(true);
    expect(existsSync(join(backendContentDir, 'extra-backend.json'))).toBe(true);
  });

  it('synthesizes content/sheets.json from bundle sheets and rebuilds it with writeSheets', async () => {
    const { writeBundle, writeSheets } = await loadScript();
    const repo = makeTempRepo();
    const sheet = {
      name: 'Bartender',
      situation: [{ text: 'Always.' }, { when: [{ act: '1' }], text: 'Act 1 only.' }],
      knowsText: [{ when: [], text: 'Empty when.' }],
      brief: [{ when: [{ flag: 'met' }], line: 'Met him.' }],
    };

    const res = writeBundle(
      {
        files: [
          { path: 'content/items.json', content: '{"items":[]}' },
          { path: 'characters/bartender.json', content: JSON.stringify(sheet) },
        ],
      },
      repo,
    );
    expect(res.written).toContain('frontend/src/content/sheets.json');
    expect(res.deleted).toEqual([]);
    expect(JSON.parse(readFileSync(join(repo, 'frontend/src/content/sheets.json'), 'utf8'))).toEqual({
      bartender: {
        situation: [[{ act: '1' }]],
        brief: [[{ flag: 'met' }]],
      },
    });

    // Updating a packaged sheet on disk and calling writeSheets rebuilds sheets.json.
    writeFileSync(
      join(repo, 'backend/src/punland_api/content/characters/bartender.json'),
      JSON.stringify({ ...sheet, goals: [{ when: [{ act: '2' }], line: 'Run the bar.' }] }),
      'utf8',
    );
    const rebuilt = writeSheets(repo);
    expect(rebuilt).toEqual(['frontend/src/content/sheets.json']);
    expect(JSON.parse(readFileSync(join(repo, 'frontend/src/content/sheets.json'), 'utf8'))).toEqual({
      bartender: {
        situation: [[{ act: '1' }]],
        goals: [[{ act: '2' }]],
        brief: [[{ flag: 'met' }]],
      },
    });
  });

  it('refuses paths escaping the repo, into .git, escaping the mapped dir, or through symlinks without writing anything', async () => {
    const { writeBundle } = await loadScript();
    const repo = makeTempRepo();
    const outsideDir = mkdtempSync(join(tmpdir(), 'story-sync-outside-'));
    tempDirs.push(outsideDir);

    // 1. Escaping the repository via ..
    expect(() =>
      writeBundle(
        {
          files: [
            { path: 'content/valid.json', content: '{}' },
            { path: 'content/../../../../etc/evil.json', content: '{}' },
          ],
        },
        repo,
      ),
    ).toThrow(/escapes the repo/);
    // Pre-flight validation ensures nothing was written before refusing.
    expect(existsSync(join(repo, 'frontend/src/content/valid.json'))).toBe(false);

    // 2. Writing into .git
    expect(() =>
      writeBundle(
        {
          files: [{ path: 'content/../../../.git/config', content: 'bad' }],
        },
        repo,
      ),
    ).toThrow(/escapes the repo/);

    // 3. Escaping mapped directory via ..
    expect(() =>
      writeBundle(
        {
          files: [{ path: 'content/../escaped.json', content: '{}' }],
        },
        repo,
      ),
    ).toThrow(/escapes the repo/);

    // 4. Symlinked directory pointing outside the repo
    const contentParent = join(repo, 'frontend/src');
    mkdirSync(contentParent, { recursive: true });
    symlinkSync(outsideDir, join(contentParent, 'content'));
    expect(() =>
      writeBundle(
        {
          files: [{ path: 'content/escape.json', content: '{}' }],
        },
        repo,
      ),
    ).toThrow(/outside the repo/);
    expect(existsSync(join(outsideDir, 'escape.json'))).toBe(false);

    // 5. Dangling symlink at target path
    rmSync(join(contentParent, 'content'), { force: true });
    mkdirSync(join(contentParent, 'content'), { recursive: true });
    symlinkSync(join(outsideDir, 'dangling-target.json'), join(contentParent, 'content/dangling.json'));
    expect(() =>
      writeBundle(
        {
          files: [{ path: 'content/dangling.json', content: '{}' }],
        },
        repo,
      ),
    ).toThrow(/escapes the repo|symlink/);
    expect(existsSync(join(outsideDir, 'dangling-target.json'))).toBe(false);
  });

  it('rejects unsupported encoding or empty bundles', async () => {
    const { writeBundle } = await loadScript();
    const repo = makeTempRepo();

    expect(() => writeBundle({ files: [] }, repo)).toThrow(/no files/);
    expect(() =>
      writeBundle(
        {
          files: [
            { path: 'content/items.json', content: '{}' },
            { path: 'content/bad.json', content: 'e30=', encoding: 'base64' },
          ],
        },
        repo,
      ),
    ).toThrow(/not understood/);
    expect(existsSync(join(repo, 'frontend/src/content/items.json'))).toBe(false);
  });
});

describe('story-sync Annie API fetch', () => {
  it('sends Bearer authorization without following redirects and returns the bundle on 200', async () => {
    const { fetchBundle } = await loadScript();
    const payload = { files: [{ path: 'content/items.json', content: '{}' }] };
    const fetchImpl = vi.fn<typeof fetch>().mockResolvedValue(
      new Response(JSON.stringify(payload), { status: 200, headers: { 'Content-Type': 'application/json' } }),
    );

    const bundle = await fetchBundle({
      annieUrl: 'https://annie.example.test/',
      projectId: 'proj123',
      token: 'annie_pat_test',
      fetchImpl,
    });

    expect(bundle).toEqual(payload);
    expect(fetchImpl).toHaveBeenCalledWith('https://annie.example.test/api/projects/proj123/game/export', {
      method: 'GET',
      headers: { Authorization: 'Bearer annie_pat_test' },
      redirect: 'manual',
    });
  });

  it('surfaces Annie error message on non-200 responses', async () => {
    const { fetchBundle } = await loadScript();
    const fetchImpl = vi.fn<typeof fetch>().mockResolvedValue(
      new Response(JSON.stringify({ error: 'The game cannot be exported:\nroom "pub": missing start' }), {
        status: 400,
        headers: { 'Content-Type': 'application/json' },
      }),
    );

    await expect(
      fetchBundle({
        annieUrl: 'https://annie.example.test',
        projectId: 'proj123',
        token: 'annie_pat_test',
        fetchImpl,
      }),
    ).rejects.toThrow(/HTTP 400[\s\S]*room "pub": missing start/);
  });

  it('refuses redirects and non-JSON error bodies without succeeding', async () => {
    const { fetchBundle } = await loadScript();
    const redirectFetch = vi.fn<typeof fetch>().mockResolvedValue(
      new Response('', { status: 302, headers: { location: 'https://evil.example/steal' } }),
    );
    await expect(
      fetchBundle({
        annieUrl: 'https://annie.example.test',
        projectId: 'proj123',
        token: 'annie_pat_test',
        fetchImpl: redirectFetch,
      }),
    ).rejects.toThrow(/HTTP 302/);

    const textErrorFetch = vi.fn<typeof fetch>().mockResolvedValue(
      new Response('Bad Gateway', { status: 502 }),
    );
    await expect(
      fetchBundle({
        annieUrl: 'https://annie.example.test',
        projectId: 'proj123',
        token: 'annie_pat_test',
        fetchImpl: textErrorFetch,
      }),
    ).rejects.toThrow(/HTTP 502\): Bad Gateway/);
  });
});
