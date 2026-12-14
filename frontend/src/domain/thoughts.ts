import type { Act, Content, Goal } from './content';
import { isGoalShown, type GameState } from './state';

/** What decides the goal to work on now: the act, its goals reached and its hidden goals added. */
type Shown = Pick<GameState, 'act' | 'goals' | 'addedGoals'>;

/**
 * The goal to work on now (progress spec, "Folding the goals panel"): the first shown goal still
 * to reach in the act's order, with none still to reach under it.
 */
export function goalToWorkOn(act: Act, shown: Shown): Goal | undefined {
  const walk = (from: readonly Goal[], above: readonly Goal[]): Goal | undefined => {
    for (const goal of from) {
      if (!isGoalShown(shown, { goal, above }) || shown.goals.includes(goal.id)) continue;
      return walk(goal.goals ?? [], [...above, goal]) ?? goal;
    }
    return undefined;
  };
  return walk(act.goals, []);
}

/** How long the cat stands about with nothing done before he thinks of what to do next, in ms (progress spec, "Thinking of what to do next"). */
export const THINK_AFTER_MS = 45_000;

/** Each thought after the first waits twice as long as the one before, up to this, in ms. */
export const THINK_MAX_MS = 180_000;

/** The ways a thought begins and ends, taken in turn: `{goal}` is the goal's name, lower case first. */
export const THOUGHTS = ['I should {goal}.', 'Right. What was next? Oh yes: {goal}.', 'Hmm. I still need to {goal}.'] as const;

/**
 * The cat's thought about the goal to work on now, the `n`th (from 0) since he last did anything:
 * one of THOUGHTS in turn, with the goal's name in it. Undefined with no goal to work on.
 */
export function thoughtOf(content: Content, state: Shown, n: number): string | undefined {
  const act = content.acts.find((a) => a.id === state.act);
  const goal = act && goalToWorkOn(act, state);
  if (!goal) return undefined;
  let name = goal.name.trim().replace(/[.!?]+$/, '');
  // "Find a new string" -> "find a new string"; one that starts with a name ("Bark's") keeps its capital.
  if (/^[A-Z][a-z]+\b/.test(name) && !/^(I|Bark|Paws)\b/.test(name)) name = name[0]!.toLowerCase() + name.slice(1);
  const pattern = THOUGHTS[((n % THOUGHTS.length) + THOUGHTS.length) % THOUGHTS.length]!;
  return pattern.replace('{goal}', name);
}
