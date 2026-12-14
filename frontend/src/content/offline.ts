import {
  type Condition,
  type Content,
  type Deal,
  type Effect,
  type Goal,
  type Reaction,
  type Trigger,
  goalTree,
} from '../domain/content';
import type { ContentIssue } from './validate';

const PROGRESSION_EFFECT_KEYS = [
  'reachGoal',
  'addGoal',
  'set',
  'learn',
  'startDay',
  'endDay',
  'goTo',
  'join',
  'leave',
  'changeStat',
  'give',
] as const;

function flatEffects(effects: readonly Effect[]): Effect[] {
  const out: Effect[] = [];
  const visit = (list: readonly Effect[] | undefined) => {
    if (!list) return;
    for (const e of list) {
      out.push(e);
      if ('onWritten' in e && e.onWritten) visit(e.onWritten);
      if ('onSolved' in e && e.onSolved) visit(e.onSolved);
      if ('options' in e && Array.isArray(e.options)) {
        for (const opt of e.options) {
          if (opt && typeof opt === 'object' && 'effects' in opt && Array.isArray(opt.effects)) {
            visit(opt.effects);
          }
        }
      }
    }
  };
  visit(effects);
  return out;
}

function reactionEffects(reactions: readonly Reaction[] | undefined): Effect[] {
  return (reactions ?? []).flatMap((r) => flatEffects(r.effects));
}

function isProgressionEffect(effect: Effect): boolean {
  return PROGRESSION_EFFECT_KEYS.some((key) => key in effect);
}

function isJoinDeal(deal: Deal): boolean {
  return deal.choose?.from === 'plays' || flatEffects(deal.gives.effects).some((e) => 'join' in e);
}

function dealHasOfflineFace(deal: Deal): boolean {
  if (deal.show && deal.show.length > 0) return true;
  if (isJoinDeal(deal)) return true;
  if (deal.judge === 'engine') return true;
  return deal.judge === 'model' && typeof deal.say === 'string' && /\S/.test(deal.say);
}

/** Whether `when` explicitly requires carrying `item` at the top level (not optional inside `any`). */
function requiresCarrying(when: readonly Condition[] | undefined, item: string): boolean {
  return (when ?? []).some((cond) => 'has' in cond && cond.has === item);
}

function collectTakenItems(content: Content): Set<string> {
  const taken = new Set<string>();
  const scan = (effects: readonly Effect[]) => {
    for (const e of flatEffects(effects)) {
      if ('take' in e) taken.add(e.take);
    }
  };
  for (const room of Object.values(content.rooms)) {
    scan(reactionEffects(room.onStart));
    for (const h of room.hotspots) {
      for (const i of h.interactions) scan(i.effects);
    }
  }
  for (const item of Object.values(content.items)) {
    scan(reactionEffects(item.onUse));
    for (const u of item.uses ?? []) scan(u.effects);
  }
  for (const char of Object.values(content.characters)) {
    for (const t of char.triggers ?? []) scan(reactionEffects(t.onFire));
    for (const d of char.deals ?? []) {
      scan(d.reveal?.effects ?? []);
      scan(d.gives.effects);
    }
    scan(char.onQuit ?? []);
  }
  for (const k of Object.values(content.knowledge)) scan(k.effects ?? []);
  for (const w of Object.values(content.watches)) scan(w.effects);
  for (const act of content.acts) {
    scan(act.onStart ?? []);
    for (const { goal } of goalTree(act)) scan(reactionEffects(goal.onReach));
  }
  for (const conv of Object.values(content.conversations)) {
    for (const node of Object.values(conv.nodes)) {
      if (node.type === 'action') scan(node.effects);
      else if (node.type === 'improv') {
        for (const o of node.outcomes ?? []) scan(o.effects);
      }
    }
  }
  if (content.weeks) {
    scan(reactionEffects(content.weeks.onClose));
    scan(reactionEffects(content.weeks.day?.onEnd));
    scan(reactionEffects(content.weeks.day?.onMorning));
    scan(reactionEffects(content.weeks.day?.startWith));
    scan(reactionEffects(content.weeks.day?.eve?.onArrive));
  }
  return taken;
}

function triggerOfflineProblem(
  charId: string,
  trigger: Trigger,
  takenItems: ReadonlySet<string>,
): string | null {
  const effects = reactionEffects(trigger.onFire);
  if (!effects.some(isProgressionEffect)) return null;

  const hasAsk = typeof trigger.ask === 'string' && /\S/.test(trigger.ask);
  const hasGive = effects.some((e) => 'give' in e);
  const hasUseItem = trigger.useItem !== undefined;

  if (!hasAsk && !hasGive && !hasUseItem) {
    return `progression trigger "${charId}/${trigger.id}" has no offline path (add "ask", "useItem", or a "give" effect)`;
  }

  if (!hasAsk && !hasGive && hasUseItem && takenItems.has(trigger.useItem!)) {
    if (!requiresCarrying(trigger.when, trigger.useItem!)) {
      return `trigger "${charId}/${trigger.id}" relies on consumable useItem "${trigger.useItem}" without requiring it in "when" or providing an offline "ask" fallback`;
    }
  }

  return null;
}

function isLeafGoal(goal: Goal): boolean {
  return !goal.goals || goal.goals.length === 0;
}

/**
 * Verifies that the entire game can be navigated using offline options (without the AI):
 * 1. Every progression character trigger has an offline offer path (`ask`, `useItem`, or `give`).
 * 2. No progression trigger relies solely on a consumable (`take`n) `useItem` when the trigger can
 *    still be needed after losing that item (requires `ask` fallback or `{ has: useItem }` in `when`).
 * 3. Every character deal has an offline face.
 * 4. Every conversation improv outcome with progression effects has an offline path (`useItem` or `give`).
 * 5. Every leaf goal across every act is reachable from at least one offline-navigable source.
 */
export function validateOfflineNavigability(content: Content): ContentIssue[] {
  const issues: ContentIssue[] = [];
  const takenItems = collectTakenItems(content);
  const offlineReachedGoals = new Set<string>();

  const recordGoals = (effects: readonly Effect[]) => {
    for (const e of flatEffects(effects)) {
      if ('reachGoal' in e) offlineReachedGoals.add(e.reachGoal);
    }
  };

  // Rooms, items, watches, acts, knowledge (all offline-navigable).
  for (const room of Object.values(content.rooms)) {
    recordGoals(reactionEffects(room.onStart));
    for (const h of room.hotspots) {
      for (const i of h.interactions) recordGoals(i.effects);
    }
  }
  for (const item of Object.values(content.items)) {
    recordGoals(reactionEffects(item.onUse));
    for (const u of item.uses ?? []) recordGoals(u.effects);
  }
  for (const w of Object.values(content.watches)) recordGoals(w.effects);
  for (const act of content.acts) {
    recordGoals(act.onStart ?? []);
    for (const { goal } of goalTree(act)) recordGoals(reactionEffects(goal.onReach));
  }
  for (const k of Object.values(content.knowledge)) {
    recordGoals(k.effects ?? []);
  }
  for (const world of content.worlds) {
    recordGoals(reactionEffects(world.press));
  }
  if (content.weeks) {
    recordGoals(reactionEffects(content.weeks.onClose));
    recordGoals(reactionEffects(content.weeks.day?.onEnd));
    recordGoals(reactionEffects(content.weeks.day?.onMorning));
    recordGoals(reactionEffects(content.weeks.day?.startWith));
    recordGoals(reactionEffects(content.weeks.day?.eve?.onArrive));
  }

  // Characters: triggers & deals.
  for (const [charId, char] of Object.entries(content.characters)) {
    for (const [tIdx, trigger] of (char.triggers ?? []).entries()) {
      const problem = triggerOfflineProblem(charId, trigger, takenItems);
      if (problem) {
        issues.push({
          file: 'content/characters.json',
          field: `characters.${charId}.triggers[${tIdx}]`,
          message: problem,
        });
      } else {
        recordGoals(reactionEffects(trigger.onFire));
      }
    }
    for (const [dIdx, deal] of (char.deals ?? []).entries()) {
      if (!dealHasOfflineFace(deal)) {
        issues.push({
          file: 'content/characters.json',
          field: `characters.${charId}.deals[${dIdx}]`,
          message: `deal "${charId}/${deal.id}" has no offline face`,
        });
      } else {
        if (deal.reaches) offlineReachedGoals.add(deal.reaches);
        recordGoals(deal.reveal?.effects ?? []);
        recordGoals(deal.gives.effects);
      }
    }
    recordGoals(char.onQuit ?? []);
  }

  // Conversations: action & choice nodes are always offline; improv outcomes need useItem/give.
  for (const [convId, conv] of Object.entries(content.conversations)) {
    for (const node of Object.values(conv.nodes)) {
      if (node.type === 'action') {
        recordGoals(node.effects);
      } else if (node.type === 'improv') {
        for (const [oIdx, outcome] of (node.outcomes ?? []).entries()) {
          const effects = flatEffects(outcome.effects);
          const hasProg = effects.some(isProgressionEffect);
          const hasOffline = outcome.useItem !== undefined || effects.some((e) => 'give' in e);
          if (hasProg && !hasOffline) {
            issues.push({
              file: `content/conversations/${convId}.json`,
              field: `nodes.${node.id}.outcomes[${oIdx}]`,
              message: `improv outcome "${convId}/${node.id}/${outcome.id}" has no offline path (add "useItem" or a "give" effect)`,
            });
          } else {
            recordGoals(effects);
          }
        }
      }
    }
  }

  // Every leaf goal across every act must be reachable offline.
  for (const act of content.acts) {
    for (const { goal } of goalTree(act)) {
      if (isLeafGoal(goal) && !offlineReachedGoals.has(goal.id)) {
        issues.push({
          file: 'content/acts.json',
          field: `acts.${act.id}.goals.${goal.id}`,
          message: `leaf goal "${goal.id}" in act "${act.id}" has no offline path to reach it`,
        });
      }
    }
  }

  return issues;
}
