import { readdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

/**
 * Time-balanced Playwright E2E shard assignments for CI.
 *
 * Playwright's built-in `--shard=k/N` splits by test count in file order, which clusters the
 * slowest specs onto a handful of runners. Sub-sharding the four heaviest specs (`scenes.spec.ts`,
 * `dialogue.spec.ts`, `progress.spec.ts`, `triggers.spec.ts`) and packing the remaining specs by
 * measured CI runtime keeps every shard near ~4–7 minutes (18 shards total, within GitHub's 20
 * concurrent runner limit for public repos). Any new `*.spec.ts` file not listed here is
 * automatically distributed across the non-subsharded buckets so new tests can never be silently
 * skipped.
 */
export const SHARDS = [
  { specs: ['scenes.spec.ts'], shard: '1/3' },
  { specs: ['scenes.spec.ts'], shard: '2/3' },
  { specs: ['scenes.spec.ts'], shard: '3/3' },
  { specs: ['dialogue.spec.ts'], shard: '1/3' },
  { specs: ['dialogue.spec.ts'], shard: '2/3' },
  { specs: ['dialogue.spec.ts'], shard: '3/3' },
  { specs: ['progress.spec.ts'], shard: '1/3' },
  { specs: ['progress.spec.ts'], shard: '2/3' },
  { specs: ['progress.spec.ts'], shard: '3/3' },
  { specs: ['triggers.spec.ts'], shard: '1/2' },
  { specs: ['triggers.spec.ts'], shard: '2/2' },
  { specs: ['mobile.spec.ts', 'hangout.spec.ts', 'band-name.spec.ts', 'ui.spec.ts'] },
  { specs: ['inventory.spec.ts', 'hints.spec.ts', 'instant.spec.ts', 'band-stage.spec.ts', 'play.spec.ts'] },
  {
    specs: [
      'song.spec.ts',
      'zz-accounts.spec.ts',
      'cheese-sack.spec.ts',
      'telemetry.spec.ts',
      'sing-along.spec.ts',
      'hotspot-names.spec.ts',
    ],
  },
  {
    specs: [
      'dev.spec.ts',
      'deals.spec.ts',
      'follow.spec.ts',
      'photo-shoot.spec.ts',
      'strangers.spec.ts',
      'title.spec.ts',
      'look.spec.ts',
    ],
  },
  {
    specs: [
      'worlds.spec.ts',
      'bundle-loading.spec.ts',
      'annie.spec.ts',
      'draft.spec.ts',
      'crime-museum.spec.ts',
      'literal-village-posters.spec.ts',
    ],
  },
  {
    specs: [
      'models.spec.ts',
      'ai-toggle.spec.ts',
      'posts.spec.ts',
      'act2-playtest-fixes.spec.ts',
      'online-news.spec.ts',
      'paws-room.spec.ts',
      'facts.spec.ts',
    ],
  },
  {
    specs: [
      'online-redesign.spec.ts',
      'act2-opening.spec.ts',
      'weeks.spec.ts',
      'settled.spec.ts',
      'gutter-passage.spec.ts',
      'pictures.spec.ts',
      'ai-lab.spec.ts',
      'site.spec.ts',
    ],
  },
];

export const SHARD_COUNT = SHARDS.length;

/** 1-based shard indices that accept newly added specs (lightest full-file shards first). */
const OVERFLOW_SHARDS = [18, 13, 15, 16, 12, 14, 17];

/**
 * Returns Playwright CLI arguments for 1-based `shardIndex` given all `*.spec.ts` basenames in
 * `tests/e2e/`.
 */
export function shardArgs(shardIndex, specFiles) {
  if (!Number.isInteger(shardIndex) || shardIndex < 1 || shardIndex > SHARD_COUNT) {
    throw new Error(`shard must be an integer from 1 to ${SHARD_COUNT}, got ${shardIndex}`);
  }
  const available = new Set(specFiles);
  const assigned = new Set(SHARDS.flatMap((bucket) => bucket.specs));
  const unlisted = [...available].filter((file) => !assigned.has(file)).sort();

  const bucket = SHARDS[shardIndex - 1];
  const files = bucket.specs.filter((file) => available.has(file));

  const overflowPos = OVERFLOW_SHARDS.indexOf(shardIndex);
  if (overflowPos !== -1) {
    for (let i = 0; i < unlisted.length; i++) {
      if (i % OVERFLOW_SHARDS.length === overflowPos) files.push(unlisted[i]);
    }
  }

  const args = files.map((file) => `tests/e2e/${file}`);
  if (bucket.shard) args.push(`--shard=${bucket.shard}`);
  return args;
}

export function discoverSpecs() {
  const dir = resolve(dirname(fileURLToPath(import.meta.url)), '../tests/e2e');
  return readdirSync(dir)
    .filter((name) => name.endsWith('.spec.ts'))
    .sort();
}

const isMain = process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1];
if (isMain) {
  const index = Number(process.argv[2]);
  const args = shardArgs(index, discoverSpecs());
  process.stdout.write(`${args.join(' ')}\n`);
}
