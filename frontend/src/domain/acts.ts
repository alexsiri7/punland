import type { Act, Condition, Content, Goal } from './content';

/** Acts taken as one, for a filter: every act up to and with the same number ("Act 4: The Star" and its like). */
export interface ActGroup {
  id: string;
  name: string;
  /** Its acts' ids. */
  acts: readonly string[];
}

/**
 * The game's acts as a player counts them: an act's number is the one its id begins with ("4-star"
 * is of Act 4), and acts without one lead up to the numbered act after them. An act with no
 * numbered act after it stands on its own, by its name.
 */
export function actGroups(acts: readonly Act[]): ActGroup[] {
  const groups: { id: string; name: string; acts: string[] }[] = [];
  let before: Act[] = [];
  for (const act of acts) {
    const number = /^\d+/.exec(act.id)?.[0];
    if (number === undefined) {
      before.push(act);
      continue;
    }
    const ids = [...before.map((a) => a.id), act.id];
    before = [];
    const group = groups.find((g) => g.id === number);
    if (group) group.acts.push(...ids);
    else groups.push({ id: number, name: `Act ${number}`, acts: ids });
  }
  return [...groups, ...before.map((a) => ({ id: a.id, name: a.name, acts: [a.id] }))];
}

/** Where the content names an item: what it does to the item, or asks of it. */
const ITEM_KEYS = new Set(['has', 'pickedUp', 'wearing', 'pickUp', 'give', 'take', 'wear', 'takeOff', 'item', 'useItem', 'useItems', 'show']);
/** Those of them that put it in the bag. */
const GETS = new Set(['pickUp', 'give']);

/** The acts in which conditions can hold, as far as the acts and goals they name tell. */
function actsWhen(content: Content): (when: readonly Condition[], within: ReadonlySet<string>) => ReadonlySet<string> {
  const every = new Set<string>(content.acts.map((a) => a.id));
  const actOf = new Map<string, string>();
  const place = (goals: readonly Goal[], act: string) => {
    for (const goal of goals) {
      actOf.set(goal.id, act);
      place(goal.goals ?? [], act);
    }
  };
  for (const act of content.acts) place(act.goals, act.id);
  const ofGoal = (goal: string) => {
    const act = actOf.get(goal);
    return act === undefined ? every : new Set([act]);
  };
  const holds = (c: Condition): ReadonlySet<string> => {
    if ('act' in c) return new Set([c.act]);
    if ('goal' in c) return ofGoal(c.goal);
    if ('shown' in c) return ofGoal(c.shown);
    if ('any' in c) return new Set(c.any.flatMap((any) => [...holds(any)]));
    if ('not' in c && 'act' in c.not) {
      const { act } = c.not;
      return new Set([...every].filter((id) => id !== act));
    }
    return every;
  };
  return (when, within) => when.reduce((acts, c) => {
    const holding = holds(c);
    return holding === every ? acts : new Set([...acts].filter((id) => holding.has(id)));
  }, within);
}

/** The acts in which conditions can hold, by the acts and goals they name: every act when they name none. */
export function actsHolding(content: Content, when: readonly Condition[]): ReadonlySet<string> {
  return actsWhen(content)(when, new Set(content.acts.map((a) => a.id)));
}

/**
 * The acts each item is of, worked out from the content, since no item says: those in which
 * something that names it can happen. One that can be had whatever the act, or that only things
 * of no particular act name, is of every act.
 */
export function itemActs(content: Content): ReadonlyMap<string, ReadonlySet<string>> {
  const every = new Set<string>(content.acts.map((a) => a.id));
  const narrow = actsWhen(content);
  const found = new Map<string, Set<string>>();
  const anytime = new Set<string>();
  const named = (item: unknown, key: string, acts: ReadonlySet<string>) => {
    if (typeof item !== 'string' || !Object.hasOwn(content.items, item)) return;
    if (acts.size === every.size) {
      if (GETS.has(key)) anytime.add(item);
      return;
    }
    const of = found.get(item) ?? new Set();
    for (const act of acts) of.add(act);
    found.set(item, of);
  };
  const walk = (node: unknown, within: ReadonlySet<string>) => {
    if (Array.isArray(node)) {
      for (const child of node) walk(child, within);
      return;
    }
    if (typeof node !== 'object' || node === null) return;
    let acts = within;
    for (const key of ['when', 'presentWhen'] as const) {
      const when = (node as Record<string, unknown>)[key];
      if (Array.isArray(when)) acts = narrow(when as Condition[], acts);
    }
    for (const [key, value] of Object.entries(node)) {
      if (ITEM_KEYS.has(key)) for (const item of Array.isArray(value) ? value : [value]) named(item, key, acts);
      walk(value, acts);
    }
  };
  // The presets are ways into the game, not part of its story.
  const { acts, presets: _presets, ...rest } = content;
  for (const act of acts) walk(act, new Set([act.id]));
  walk(rest, every);
  return new Map(Object.keys(content.items).map((id) => [id, anytime.has(id) ? every : (found.get(id) ?? every)]));
}
