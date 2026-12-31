// @vitest-environment node
import { readFileSync } from 'node:fs';
import { expect, it } from 'vitest';
import type { PromptPlan } from '../../../src/domain';
import { type Facts, planFrom, storyFrom } from '../support/plan-facts';

// What applies before and after a character's objective (backend/tests/test_settled.py), worked
// out by the engine. After a sheet's conditions change:
// `npx vitest run tests/unit/content/settled-plans.test.ts -u`.

const CASES = '../backend/tests/settled_cases.json';

type State = { facts: Facts; plan?: PromptPlan };

it('has the plans before and after each objective', async () => {
  const cases = JSON.parse(readFileSync(CASES, 'utf8')) as ({ character: string } & Record<'before' | 'after', State>)[];
  const story = storyFrom('src/content');
  const planned = cases.map((each) => {
    const withPlan = ({ facts }: State): State => ({ facts, plan: planFrom(story, each.character, facts) });
    return { ...each, before: withPlan(each.before), after: withPlan(each.after) };
  });
  await expect(`${JSON.stringify(planned, null, 1)}\n`).toMatchFileSnapshot(`../../../${CASES}`);
});
