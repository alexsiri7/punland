import { readdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

/**
 * Time-balanced Playwright E2E shard assignments for CI.
 *
 * Playwright's built-in `--shard=k/N` splits by test count in file order, which clusters the
 * slowest specs (`progress.spec.ts` and `scenes.spec.ts`) onto one runner. Splitting those two
 * files in half and grouping the remaining specs by measured CI runtime keeps every shard near
 * ~3–4 minutes. Any new `*.spec.ts` file not listed here is automatically distributed across the
 * non-subsharded buckets so new tests can never be silently skipped.
 */
export const SHARDS = [
  { specs: ['scenes.spec.ts'], shard: '1/2' },
  { specs: ['scenes.spec.ts'], shard: '2/2' },
  { specs: ['progress.spec.ts'], shard: '1/2' },
  { specs: ['progress.spec.ts'], shard: '2/2' },
  { specs: ['inventory.spec.ts', 'follow.spec.ts', 'look.spec.ts', 'play.spec.ts', 'site.spec.ts'] },
  { specs: ['dialogue.spec.ts', 'models.spec.ts', 'annie.spec.ts', 'title.spec.ts', 'ui.spec.ts'] },
  { specs: ['triggers.spec.ts', 'song.spec.ts', 'settled.spec.ts', 'zz-accounts.spec.ts'] },
  { specs: ['worlds.spec.ts', 'bundle-loading.spec.ts', 'dev.spec.ts', 'pictures.spec.ts'] },
  { specs: ['mobile.spec.ts', 'draft.spec.ts'] },
];

export const SHARD_COUNT = SHARDS.length;

/** 1-based shard indices that accept newly added specs (lightest full-file shards first). */
const OVERFLOW_SHARDS = [8, 5, 9, 6, 7];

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
