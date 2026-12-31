import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { discoverSpecs, SHARD_COUNT, SHARDS, shardArgs } from '../../scripts/e2e-shard.mjs';

describe('e2e shard partitioning', () => {
  it('covers every tests/e2e/*.spec.ts file with no missing specs or unintended duplicates', () => {
    const specs = discoverSpecs();
    expect(specs.length).toBeGreaterThan(0);

    const byFile = new Map<string, string[]>();
    for (let index = 1; index <= SHARD_COUNT; index++) {
      const args = shardArgs(index, specs);
      const shardFlag = args.find((arg) => arg.startsWith('--shard='));
      const files = args.filter((arg) => !arg.startsWith('--'));
      expect(files.length).toBeGreaterThan(0);
      for (const file of files) {
        const key = file.replace(/^tests\/e2e\//, '');
        const list = byFile.get(key) ?? [];
        list.push(shardFlag ?? 'full');
        byFile.set(key, list);
      }
    }

    expect([...byFile.keys()].sort()).toEqual(specs);
    for (const [file, runs] of byFile) {
      if (runs.includes('full')) {
        expect(runs, `${file} should run once`).toEqual(['full']);
      } else {
        // Sub-sharded files must cover every part 1/N .. N/N exactly once.
        const totals = new Set(runs.map((flag) => Number(flag.split('/')[1])));
        expect(totals.size, `${file} sub-shard total mismatch`).toBe(1);
        const total = [...totals][0]!;
        const expected = Array.from({ length: total }, (_, i) => `--shard=${i + 1}/${total}`);
        expect([...runs].sort(), `${file} sub-shards`).toEqual(expected);
      }
    }
  });

  it('automatically assigns newly added spec files without dropping them', () => {
    const specs = [...discoverSpecs(), 'brand-new-a.spec.ts', 'brand-new-b.spec.ts'];
    const allArgs = Array.from({ length: SHARD_COUNT }, (_, i) => shardArgs(i + 1, specs)).flat();
    expect(allArgs.filter((arg) => arg === 'tests/e2e/brand-new-a.spec.ts')).toHaveLength(1);
    expect(allArgs.filter((arg) => arg === 'tests/e2e/brand-new-b.spec.ts')).toHaveLength(1);
  });

  it('rejects out-of-range shard indices', () => {
    const specs = discoverSpecs();
    expect(() => shardArgs(0, specs)).toThrow();
    expect(() => shardArgs(SHARDS.length + 1, specs)).toThrow();
  });

  it('matches the shard matrix in .github/workflows/ci.yml', () => {
    const ciPath = resolve(dirname(fileURLToPath(import.meta.url)), '../../../.github/workflows/ci.yml');
    const ci = readFileSync(ciPath, 'utf8');
    const expected = Array.from({ length: SHARD_COUNT }, (_, i) => i + 1).join(', ');
    expect(ci).toContain(`shard: [${expected}]`);
  });
});
