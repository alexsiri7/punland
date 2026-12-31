import { readdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

/**
 * Time-balanced Playwright E2E shard assignments for CI.
 *
 * Playwright's built-in `--shard=k/N` splits by test count in file order, which clusters the
 * slowest specs onto one runner. Splitting `scenes.spec.ts` into thirds and packing the
 * remaining specs by measured CI runtime keeps every shard around ~4–7.5 minutes across 9
 * runners. Any new `*.spec.ts` file not listed here is automatically distributed across the
 * non-subsharded buckets so new tests can never be silently skipped.
 */
export const SHARDS = [
  { specs: ['scenes.spec.ts'], shard: '1/3' },
  { specs: ['scenes.spec.ts'], shard: '2/3' },
  { specs: ['scenes.spec.ts'], shard: '3/3' },
  { specs: ['mobile.spec.ts', 'triggers.spec.ts', 'pictures.spec.ts', 'ui.spec.ts'] },
  { specs: ['inventory.spec.ts', 'follow.spec.ts', 'hangout.spec.ts', 'title.spec.ts', 'play.spec.ts'] },
  { specs: ['song.spec.ts', 'dialogue.spec.ts', 'posts.spec.ts', 'cheese-sack.spec.ts', 'band-stage.spec.ts', 'look.spec.ts'] },
  { specs: ['dev.spec.ts', 'ai-toggle.spec.ts', 'bundle-loading.spec.ts', 'telemetry.spec.ts', 'sing-along.spec.ts', 'site.spec.ts'] },
  { specs: ['progress.spec.ts', 'online-redesign.spec.ts', 'annie.spec.ts', 'photo-shoot.spec.ts', 'strangers.spec.ts'] },
  { specs: ['worlds.spec.ts', 'models.spec.ts', 'zz-accounts.spec.ts', 'draft.spec.ts', 'gutter-passage.spec.ts', 'ai-lab.spec.ts'] },
];

export const SHARD_COUNT = SHARDS.length;

/** 1-based shard indices that accept newly added specs (lightest full-file shards first). */
const OVERFLOW_SHARDS = [7, 8, 9, 5, 6, 4];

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
