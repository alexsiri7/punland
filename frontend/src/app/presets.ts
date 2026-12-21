import type { Condition, Content, GameState, Preset } from '../domain';
import { allHold, meeting } from '../rules';
import { startState } from './draft';
import type { Begin } from './game';

export type { Preset } from '../domain';

/**
 * Dev mode's playtest presets (scenes spec, "Playtest presets"): the game's own, from
 * content/presets.json, which Annie exports (schema 1.99). A game without the file has none.
 */
export function presetsOf(content: Content): readonly Preset[] {
  return content.presets ?? [];
}

/**
 * The game `preset` starts, and how it begins, or why this game can't start it: an act, room or
 * id it names that this game hasn't (Annie's story moved on), or conditions that can't all hold.
 */
export function presetState(content: Content, preset: Preset): { state: GameState; begin: Begin } | { problem: string } {
  const start = startState(content, { act: preset.act, ...(preset.room === undefined ? {} : { room: preset.room }) });
  if ('problem' in start) return start;
  let state = start.state;
  for (const id of preset.after ?? []) {
    const act = content.acts.find((a) => a.id === id);
    if (!act) return { problem: `act "${id}" is not in this game` };
    state = meeting(content, state, act.startWith ?? []);
  }
  const missing = missingIds(content, preset.when);
  if (missing.length > 0) return { problem: `not in this game: ${missing.join(', ')}` };
  state = meeting(content, state, preset.when);
  if (!allHold(content, state, preset.when)) return { problem: "its conditions can't all hold at once" };
  return { state, begin: preset.opening ? { opening: true } : {} };
}

/** The items, characters, goals and stats `when` names that `content` hasn't. */
function missingIds(content: Content, when: readonly Condition[]): string[] {
  const goals = new Set<string>();
  const walk = (list: readonly { id: string; goals?: readonly unknown[] }[]) => {
    for (const g of list) {
      goals.add(g.id);
      walk((g.goals ?? []) as { id: string; goals?: readonly unknown[] }[]);
    }
  };
  for (const act of content.acts) walk(act.goals);
  const missing: string[] = [];
  const check = (condition: Condition): void => {
    if ('not' in condition) return check(condition.not);
    if ('any' in condition) return condition.any.forEach(check);
    const named = (kind: string, id: string, known: boolean) => {
      if (!known) missing.push(`${kind} "${id}"`);
    };
    if ('has' in condition) named('item', condition.has, Object.hasOwn(content.items, condition.has));
    else if ('wearing' in condition) named('item', condition.wearing, Object.hasOwn(content.items, condition.wearing));
    else if ('goal' in condition) named('goal', condition.goal, goals.has(condition.goal));
    else if ('shown' in condition) named('goal', condition.shown, goals.has(condition.shown));
    else if ('stat' in condition) named('stat', condition.stat, content.stats.some((s) => s.id === condition.stat));
    else if ('inBand' in condition) named('character', condition.inBand, Object.hasOwn(content.characters, condition.inBand));
    else if ('talked' in condition) named('character', condition.talked, Object.hasOwn(content.characters, condition.talked));
    else if ('named' in condition) named('character', condition.named, Object.hasOwn(content.characters, condition.named));
    else if ('known' in condition) named('knowledge', condition.known, Object.hasOwn(content.knowledge, condition.known));
    else if ('visited' in condition) named('room', condition.visited, Object.hasOwn(content.rooms, condition.visited));
  };
  when.forEach(check);
  return missing;
}
