// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { planForFacts, type RawFacts } from '../support/plan-facts';

// Compiled prompt plans for every dialogue eval state in backend/evals/plans.json (#547).
// Regenerate with:
//   cd backend && .venv/bin/punland-evals --write-states
//   cd ../frontend && npx vitest run tests/unit/content/eval-plans.test.ts -u

const NODE_FS = 'node:fs';
const NODE_PATH = 'node:path';

const fs: {
  readFileSync(path: string, encoding: 'utf8'): string;
} = await import(/* @vite-ignore */ NODE_FS);
const path: {
  join(...parts: string[]): string;
  resolve(...parts: string[]): string;
} = await import(/* @vite-ignore */ NODE_PATH);

const REPO_ROOT = path.resolve(
  decodeURIComponent(new URL(import.meta.url).pathname),
  '../../../../..',
);
const PLANS_PATH = path.join(REPO_ROOT, 'backend', 'evals', 'plans.json');
const LIVE_STORY = path.join(REPO_ROOT, 'backend', 'src', 'punland_api', 'content');

interface PlanEntry {
  character?: string;
  state: RawFacts;
  plan?: unknown;
  not_yet?: Record<string, string>;
}

describe('eval prompt plans', () => {
  it('matches backend/evals/plans.json for every dialogue eval case', async () => {
    const existing = JSON.parse(fs.readFileSync(PLANS_PATH, 'utf8')) as Record<string, PlanEntry>;
    const updated: Record<string, PlanEntry> = {};
    for (const caseId of Object.keys(existing).sort()) {
      const entry = existing[caseId]!;
      const character = entry.character ?? caseId.split('/')[0]!;
      const { plan, not_yet } = planForFacts(LIVE_STORY, character, entry.state);
      updated[caseId] = {
        character,
        state: entry.state,
        plan,
        not_yet,
      };
    }
    const rendered = `${JSON.stringify(updated, null, 2)}\n`;
    await expect(rendered).toMatchFileSnapshot(PLANS_PATH);
  });
});
