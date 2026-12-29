// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { planForFacts, type RawFacts } from './support/plan-facts';

// Plan snapshots for every frozen character state under backend/tests/snapshots/ (#547).
// Update with: `cd frontend && npx vitest run tests/unit/prompt-snapshots.test.ts -u`

const NODE_FS = 'node:fs';
const NODE_PATH = 'node:path';

const fs: {
  existsSync(path: string): boolean;
  readdirSync(path: string, options: { withFileTypes: true }): { name: string; isDirectory(): boolean; isFile(): boolean }[];
  readFileSync(path: string, encoding: 'utf8'): string;
} = await import(/* @vite-ignore */ NODE_FS);
const path: {
  join(...parts: string[]): string;
  resolve(...parts: string[]): string;
} = await import(/* @vite-ignore */ NODE_PATH);

const REPO_ROOT = path.resolve(
  decodeURIComponent(new URL(import.meta.url).pathname),
  '../../../..',
);
const SNAPSHOTS = path.join(REPO_ROOT, 'backend', 'tests', 'snapshots');
const SHARED_STORY = path.join(SNAPSHOTS, 'story', 'content');

interface SnapshotCase {
  state: string;
  character: string;
  jsonPath: string;
  planPath: string;
  storyDir: string;
}

function discoverSnapshots(): SnapshotCase[] {
  const out: SnapshotCase[] = [];
  for (const dir of fs.readdirSync(SNAPSHOTS, { withFileTypes: true })) {
    if (!dir.isDirectory() || dir.name === 'story') continue;
    const charDir = path.join(SNAPSHOTS, dir.name);
    const ownStory = path.join(charDir, 'story', 'content');
    const storyDir = fs.existsSync(ownStory) ? ownStory : SHARED_STORY;
    for (const file of fs.readdirSync(charDir, { withFileTypes: true })) {
      if (!file.isFile() || !file.name.endsWith('.json') || file.name.endsWith('.plan.json')) {
        continue;
      }
      const stem = file.name.slice(0, -5);
      out.push({
        state: `${dir.name}/${stem}`,
        character: dir.name,
        jsonPath: path.join(charDir, file.name),
        planPath: path.join(charDir, `${stem}.plan.json`),
        storyDir,
      });
    }
  }
  return out.sort((a, b) => a.state.localeCompare(b.state));
}

const CASES = discoverSnapshots();

describe('prompt plan snapshots', () => {
  it('covers all frozen snapshots including the deal fixture', () => {
    expect(CASES.length).toBeGreaterThan(20);
    expect(CASES.filter((c) => c.character === 'deal-fixture')).toHaveLength(7);
  });

  it.each(CASES.map((c) => [c.state, c] as const))(
    '%s matches its committed .plan.json',
    async (_label, c) => {
      const turn = JSON.parse(fs.readFileSync(c.jsonPath, 'utf8')) as { facts: RawFacts };
      const { plan, not_yet } = planForFacts(c.storyDir, c.character, turn.facts);
      const rendered = `${JSON.stringify({ plan, not_yet }, null, 2)}\n`;
      await expect(rendered).toMatchFileSnapshot(c.planPath);
    },
  );
});
