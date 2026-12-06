import type { Condition, Content, GameState } from '../domain';
import { goalTree, highestOf, statAmount, statValue } from '../domain';

/**
 * `state` changed as little as it takes for every condition of `when` to hold, as if the player had
 * played that far: items in the bag, flags set, stats raised, goals reached or shown in their act,
 * rooms visited, knowledge given, and the opposite for each `not`. Conditions that contradict each
 * other leave some unmet, which the caller checks.
 */
export function meeting(content: Content, state: GameState, when: readonly Condition[]): GameState {
  const s: GameState = {
    ...state,
    inventory: { carried: [...state.inventory.carried], pickedUp: [...state.inventory.pickedUp] },
    journey: { ...state.journey, gathered: [...state.journey.gathered] },
    flags: { ...state.flags },
    stats: { ...state.stats },
    goals: [...state.goals],
    addedGoals: [...state.addedGoals],
    visited: [...state.visited],
    known: [...(state.known ?? [])],
    met: { ...state.met },
  };
  const wanted: { condition: Condition; holds: boolean }[] = [];
  const flatten = (condition: Condition, holds: boolean): void => {
    if ('not' in condition) flatten(condition.not, !holds);
    else wanted.push({ condition, holds });
  };
  when.forEach((c) => flatten(c, true));

  // The act first: goal conditions name goals of the act being played.
  const actOfGoal = (goal: string) => content.acts.find((a) => goalTree(a).some((p) => p.goal.id === goal));
  const playing = (act: string) => {
    if (s.act !== act) Object.assign(s, { act, goals: [], addedGoals: [] });
  };
  for (const { condition, holds } of wanted) {
    if ('act' in condition) {
      if (holds) playing(condition.act);
      else if (s.act === condition.act) {
        const other = content.acts.find((a) => a.id !== condition.act);
        if (other) playing(other.id);
      }
    }
  }
  const actNamed = wanted.some(({ condition, holds }) => holds && 'act' in condition);
  for (const { condition, holds } of wanted) {
    if (!actNamed && holds && ('goal' in condition || 'shown' in condition)) {
      const act = actOfGoal('goal' in condition ? condition.goal : condition.shown);
      if (act) playing(act.id);
    }
  }

  /** The stat made `to`: a sum of others through its first stat of its own, however deep. */
  const setStat = (id: string, to: number) => {
    let own = id;
    for (let stat = content.stats.find((x) => x.id === own); stat?.sumOf; stat = content.stats.find((x) => x.id === own)) own = stat.sumOf[0]!;
    s.stats[own] = (s.stats[own] ?? 0) + to - statValue(content, s, id);
  };
  const add = (list: string[], id: string) => {
    if (!list.includes(id)) list.push(id);
  };
  const drop = (list: string[], id: string) => {
    const i = list.indexOf(id);
    if (i >= 0) list.splice(i, 1);
  };
  const playedAct = content.acts.find((a) => a.id === s.act);
  const placed = (goal: string) => (playedAct ? goalTree(playedAct).find((p) => p.goal.id === goal) : undefined);

  for (const { condition, holds } of wanted) {
    if ('has' in condition) {
      if (holds) {
        add(s.inventory.carried, condition.has);
        add(s.inventory.pickedUp, condition.has);
        s.met[condition.has] ??= { how: 'held', room: s.room };
      } else drop(s.inventory.carried, condition.has);
    } else if ('pickedUp' in condition) {
      if (holds) add(s.inventory.pickedUp, condition.pickedUp);
      else {
        drop(s.inventory.pickedUp, condition.pickedUp);
        drop(s.inventory.carried, condition.pickedUp);
      }
    } else if ('gathered' in condition) {
      (holds ? add : drop)(s.journey.gathered, condition.gathered);
    } else if ('flag' in condition) {
      const is = condition.is ?? true;
      if (holds) s.flags[condition.flag] = is;
      else if (s.flags[condition.flag] === is) {
        if (typeof is === 'boolean') s.flags[condition.flag] = !is;
        else delete s.flags[condition.flag];
      }
    } else if ('stat' in condition) {
      const now = statValue(content, s, condition.stat);
      const atLeast = statAmount(content, s, condition.atLeast);
      if (holds && now < atLeast) setStat(condition.stat, atLeast);
      else if (!holds && now >= atLeast) setStat(condition.stat, atLeast - 1);
    } else if ('highest' in condition) {
      // On a tie the stat listed first is highest: one listed before another beats it by drawing level.
      const { among } = condition;
      const at = among.indexOf(condition.highest);
      const value = (id: string) => statValue(content, s, id);
      if (holds) {
        const top = Math.max(...among.map((id, i) => (id === condition.highest ? -Infinity : value(id) + (i < at ? 1 : 0))));
        if (value(condition.highest) < top) setStat(condition.highest, top);
      } else if (highestOf(content, s, among) === condition.highest) {
        const rival = among.find((id) => id !== condition.highest)!;
        setStat(rival, value(condition.highest) + (among.indexOf(rival) < at ? 0 : 1));
      }
    } else if ('goal' in condition) {
      (holds ? add : drop)(s.goals, condition.goal);
    } else if ('shown' in condition) {
      const goal = placed(condition.shown);
      if (holds) {
        // Shown: it and every hidden goal above it added, as an addGoal adds them.
        for (const g of goal ? [...goal.above, goal.goal] : []) if (g.hidden) add(s.addedGoals, g.id);
      } else {
        drop(s.goals, condition.shown);
        drop(s.addedGoals, condition.shown);
      }
    } else if ('visited' in condition) {
      (holds ? add : drop)(s.visited, condition.visited);
    } else if ('known' in condition) {
      (holds ? add : drop)(s.known!, condition.known);
    }
    // `act` is met above; `world` holds only in an item's onUse, never in a cutscene's `when`.
  }
  return s;
}
