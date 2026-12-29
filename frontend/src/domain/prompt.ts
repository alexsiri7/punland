import { allHold, conditionId, isActCondition } from './conditions';
import { type Condition, type Content, firedKey, SHEET_CONDITION_LISTS } from './content';
import { unlockedHints } from './hints';
import { settled } from './settled';
import type { GameState } from './state';

export { conditionId };

export type TriggerPlanState = 'open' | 'notYet' | 'later';

export interface TriggerPlan {
  id: string;
  state: TriggerPlanState;
  not_yet?: string;
}

export interface HintPlan {
  id: string;
  step: number;
  deal?: string;
}

/**
 * The engine's evaluated conditions for a dialogue or week-director request (#547).
 * Holds only ids and derived states, never prose; the backend renders lines from the
 * character's sheet and refuses ids the sheet doesn't have.
 */
export interface PromptPlan {
  /** Condition ids of `content/says.json` entries whose `when` holds. */
  says: string[];
  situation?: string[];
  knowsText?: string[];
  mustNotReveal?: string[];
  must_say?: string[];
  goals?: string[];
  brief?: string[];
  triggers?: TriggerPlan[];
  /** Knowledge ids the character can give now (`rules.answers` without `answer-`). */
  answers?: string[];
  /** Known knowledge ids on the character's sheet in this act (`rules.toldKnowledge`). */
  told?: string[];
  /** Unlocked hint steps for a hint-giver (`domain/hints.ts` `unlockedHints`). */
  hints?: HintPlan[];
}

export interface PromptPlanOptions {
  /** Knowledge ids the character can give now (`rules.answers` ids without `answer-`). */
  answers?: readonly string[];
  /** Known knowledge ids on the character's sheet in this act (`rules.toldKnowledge`). */
  told?: readonly string[];
}

function holdingIds(
  content: Content,
  state: GameState,
  world: string | null,
  lists: readonly (readonly Condition[] | undefined)[],
): string[] {
  const out: string[] = [];
  const seen = new Set<string>();
  for (const when of lists) {
    if (!when?.length) continue;
    if (!allHold(content, state, when, world)) continue;
    const id = conditionId(when);
    if (!seen.has(id)) {
      seen.add(id);
      out.push(id);
    }
  }
  return out;
}

/**
 * Compiles the condition-evaluated prompt plan for `state`, optionally for `character` (#547).
 * Pure domain function so Annie's state preview can import it directly.
 */
export function promptPlan(
  content: Content,
  state: GameState,
  character?: string,
  options: PromptPlanOptions = {},
): PromptPlan {
  const world = Object.hasOwn(content.rooms, state.room) ? content.rooms[state.room]!.world : null;
  const says = holdingIds(
    content,
    state,
    world,
    content.says.map((entry) => entry.when),
  );
  if (character === undefined) return { says };

  const sheet =
    content.sheets !== undefined && Object.hasOwn(content.sheets, character)
      ? content.sheets[character]
      : undefined;
  const char = Object.hasOwn(content.characters, character) ? content.characters[character] : undefined;
  const plan: PromptPlan = { says };

  for (const list of SHEET_CONDITION_LISTS) {
    const raw =
      sheet?.[list] ??
      (list === 'brief' && content.sheets === undefined
        ? char?.briefs?.map((entry) => entry.when)
        : undefined);
    if (!raw?.length) continue;
    const ids = holdingIds(content, state, world, raw);
    if (ids.length > 0) plan[list] = ids;
  }

  const spent = new Set([...state.fired, ...settled(content, state).spent]);
  const triggers: TriggerPlan[] = [];
  for (const trigger of char?.triggers ?? []) {
    const key = firedKey(character, trigger.id);
    if (spent.has(key)) continue;
    if (allHold(content, state, trigger.when, world)) {
      triggers.push({ id: trigger.id, state: 'open' });
      continue;
    }
    const ny = (trigger.notYet ?? []).find((entry) => allHold(content, state, entry.when, world));
    if (!ny) continue;
    const actConditions = (trigger.when ?? []).filter(isActCondition);
    if (allHold(content, state, actConditions, world)) {
      triggers.push({ id: trigger.id, state: 'notYet', not_yet: conditionId(ny.when ?? []) });
    } else {
      triggers.push({ id: trigger.id, state: 'later' });
    }
  }
  if (triggers.length > 0) plan.triggers = triggers;

  if (options.answers && options.answers.length > 0) {
    plan.answers = [...options.answers];
  }
  if (options.told && options.told.length > 0) {
    plan.told = [...options.told];
  }

  const hints: HintPlan[] = unlockedHints(content, state, character).map((h) => ({
    id: h.id,
    step: h.stepIndex,
    ...(h.deal !== undefined && { deal: h.deal }),
  }));
  if (hints.length > 0) plan.hints = hints;

  return plan;
}
