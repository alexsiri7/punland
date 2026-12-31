// @vitest-environment node
import { readdirSync, readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { type Facts, planFrom, storyFrom } from '../support/plan-facts';

// The backend's prompt snapshots (backend/tests/prompt_snapshots.py) are told from recorded facts;
// what applies in each is worked out here, by the engine, into <state>.plan.json beside it. A plan
// that changed: `npx vitest run tests/unit/content/prompt-snapshots.test.ts -u`, then write the
// prompts again and review both diffs.

const SNAPSHOTS = '../backend/tests/snapshots';
const story = storyFrom(`${SNAPSHOTS}/story/content`);
const states = readdirSync(SNAPSHOTS, { recursive: true, encoding: 'utf8' }).filter(
  (path) => /^[^/]+\/[^/]+\.json$/.test(path) && !path.endsWith('.plan.json') && !path.startsWith('deal-fixture/'),
);

describe('the plans of the prompt snapshots', () => {
  it.each(states.sort())('%s', async (path) => {
    const { facts } = JSON.parse(readFileSync(`${SNAPSHOTS}/${path}`, 'utf8')) as { facts: Facts };
    const plan = planFrom(story, path.split('/')[0]!, facts);
    await expect(`${JSON.stringify(plan, null, 2)}\n`).toMatchFileSnapshot(
      `../../../${SNAPSHOTS}/${path.replace(/\.json$/, '.plan.json')}`,
    );
  });
});
