import { type Content, firedKey, goalTree } from './content';
import type { GameState } from './state';

/**
 * What a character's triggers have settled, for its conversation (dialogue spec, "What is
 * settled stays settled"): the backend stops offering a spent trigger, tells the character it is
 * done, and, once nothing is left for the cat to win from it, drops its objective.
 *
 * A trigger is spent once it has fired, once every goal its reactions reach is reached (another
 * way, such as the item used on the character, may reach it without the trigger firing), or once
 * the act it is gated to (an `act` condition) is over. A trigger that is not spent is pending
 * while a goal it reaches is still to be reached: what the character holds for the cat.
 */
export interface Settled {
  /** The spent triggers, as `<character>/<trigger>`. */
  spent: string[];
  /** The triggers not spent that still reach a goal, as `<character>/<trigger>`. */
  pending: string[];
}

export function settled(content: Content, state: GameState): Settled {
  const over = actsOver(content, state.act);
  const done = new Set<string>([...(state.pastGoals ?? []), ...state.goals]);
  for (const act of content.acts) {
    if (over.has(act.id)) for (const { goal } of goalTree(act)) done.add(goal.id);
  }
  const spent: string[] = [];
  const pending: string[] = [];
  for (const [id, character] of Object.entries(content.characters)) {
    for (const trigger of character.triggers ?? []) {
      const key = firedKey(id, trigger.id);
      const reaches = trigger.onFire.flatMap((r) => r.effects.flatMap((e) => ('reachGoal' in e ? [e.reachGoal] : [])));
      const gated = (trigger.when ?? []).flatMap((c) => ('act' in c ? [c.act] : []));
      if (
        state.fired.includes(key) ||
        (reaches.length > 0 && reaches.every((goal) => done.has(goal))) ||
        gated.some((act) => over.has(act))
      ) {
        spent.push(key);
      } else if (reaches.length > 0) {
        pending.push(key);
      }
    }
  }
  return { spent, pending };
}

/** The acts that are over: those the current act can be reached from by `next`, and not the other way. */
function actsOver(content: Content, current: string): Set<string> {
  const after = (from: string): Set<string> => {
    const seen = new Set<string>();
    const queue = [from];
    while (queue.length > 0) {
      const id = queue.shift();
      const act = content.acts.find((a) => a.id === id);
      for (const { act: next } of act?.next ?? []) {
        if (!seen.has(next)) {
          seen.add(next);
          queue.push(next);
        }
      }
    }
    return seen;
  };
  const ahead = after(current);
  return new Set(content.acts.filter((a) => a.id !== current && !ahead.has(a.id) && after(a.id).has(current)).map((a) => a.id));
}
