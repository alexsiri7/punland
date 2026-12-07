import { actsOver, type Content, firedKey, goalTree } from './content';
import { dealState } from './deals';
import type { GameState } from './state';

/**
 * What a character's triggers and deals have settled, for its conversation (dialogue spec, "What
 * is settled stays settled"): the backend stops offering a spent trigger or done deal, tells the
 * character it is done, and, once nothing is left for the cat to win from it, drops its objective.
 *
 * A trigger is spent once it has fired, once every goal its reactions reach is reached (another
 * way, such as the item used on the character, may reach it without the trigger firing), or once
 * the act it is gated to (an `act` condition) is over. A trigger that is not spent is pending
 * while a goal it reaches is still to be reached: what the character holds for the cat.
 * A deal is spent once its derived `dealState` is `done`, and pending while it is active
 * (`unrevealed`, `stated`, `ready`) and reaches a goal.
 */
export interface Settled {
  /** The spent triggers and done deals, as `<character>/<id>`. */
  spent: string[];
  /** The triggers and active deals not spent that still reach a goal, as `<character>/<id>`. */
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
    for (const deal of character.deals ?? []) {
      const key = firedKey(id, deal.id);
      const ds = dealState(content, state, id, deal);
      if (ds === 'done') {
        spent.push(key);
      } else if (ds !== 'hidden' && deal.reaches !== undefined) {
        pending.push(key);
      }
    }
  }
  return { spent, pending };
}
