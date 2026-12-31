// @vitest-environment node
import { readFileSync } from 'node:fs';
import { expect, it } from 'vitest';
import type { PromptPlan } from '../../../src/domain';
import { type Facts, planFrom, storyFrom } from '../support/plan-facts';

// What applies in each dialogue eval (backend/evals), worked out by the engine from the facts
// `punland-evals --write-states` copies from the cases. After a sheet's conditions, triggers,
// knowledge or hints change: `npx vitest run tests/unit/content/eval-plans.test.ts -u`.

const PLANS = '../backend/evals/plans.json';

it('has the plan of every dialogue eval', async () => {
  const cases = JSON.parse(readFileSync(PLANS, 'utf8')) as Record<string, { character: string; facts: Facts; plan?: PromptPlan }>;
  const story = storyFrom('src/content');
  const planned = Object.fromEntries(
    Object.entries(cases).map(([id, { character, facts }]) => [id, { character, facts, plan: planFrom(story, character, facts) }]),
  );
  await expect(`${JSON.stringify(planned, null, 1)}\n`).toMatchFileSnapshot(`../../../${PLANS}`);
});
