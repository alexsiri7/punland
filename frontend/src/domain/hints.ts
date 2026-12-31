import { withBandName } from './band';
import { type Content, type Deal, firedKey, goalAsk, goalTree, type HintAfter, type HintStep } from './content';
import { type DealState, dealState } from './deals';
import { type GameState, isGoalOpen } from './state';
import { withWhereabouts } from './whereabouts';

/**
 * The highest unlocked step from a goal's or deal's hint ladder for a hint-giver (dialogue spec,
 * "Hints", schema 1.55, #553).
 */
export interface UnlockedHint {
  /** Target id: the goal's id (for a goal or a deal with `reaches`), else `<character>/<deal>`. */
  id: string;
  /** Whose ladder it is: the goal's id, or `<character>/<deal>` for a deal's, with `reaches` or not. */
  ladder: string;
  /** Human-readable goal or deal label shown to the player and model. */
  label: string;
  /** 0-based index of the highest unlocked step in the ladder. */
  stepIndex: number;
  /** The unlocked hint text. */
  text: string;
}

/** Whether a single hint step has unlocked from elapsed story steps since shown or asks to hint-givers. */
export function hintStepUnlocked(after: HintAfter, elapsedSteps: number, asks: number): boolean {
  return (
    (after.steps !== undefined && elapsedSteps >= after.steps) ||
    (after.asks !== undefined && asks >= after.asks)
  );
}

/**
 * The step of `hints` to give now, or undefined when none is unlocked yet: the highest unlocked,
 * but time alone never skips a step. Before the player asks, and on the first ask, that is the
 * first step; each further ask may go one step on. Steps unlocked by their own `asks` count as before.
 */
export function highestUnlockedHint(
  hints: readonly HintStep[],
  elapsedSteps: number,
  asks: number,
): { index: number; step: HintStep } | undefined {
  let best: { index: number; step: HintStep } | undefined;
  for (let i = 0; i < hints.length; i++) {
    const step = hints[i]!;
    const byAsks = step.after.asks !== undefined && asks >= step.after.asks;
    const inTurn = i <= Math.max(0, asks - 1);
    if (byAsks || (inTurn && hintStepUnlocked(step.after, elapsedSteps, asks))) {
      best = { index: i, step };
    }
  }
  return best;
}

/**
 * Offline button label for asking a hint-giver about a goal, by its name ("Get the guitar mended"
 * -> "Any idea how to get the guitar mended?"), or a deal, by what it asks for.
 */
export function hintAskPrompt(label: string): string {
  const name = label.trim().replace(/[.!]+$/, '');
  if (/^[A-Z][a-z]/.test(name) && !name.endsWith('?')) return `Any idea how to ${name[0]!.toLowerCase()}${name.slice(1)}?`;
  const question = label.endsWith('?') ? label : `${label}?`;
  return `Any ideas about ${question}`;
}

/** Prompt-plan line for one unlocked hint (#553). */
export function hintPlanLine(label: string, text: string, bandName?: string): string {
  return `If he seems stuck on ${withBandName(label, bandName)}, you may say: ${withBandName(text, bandName)}`;
}

/** Look up a goal's display name across all acts, if present. */
function goalNameById(content: Content, goalId: string): string | undefined {
  for (const act of content.acts) {
    const found = goalTree(act).find(({ goal }) => goal.id === goalId);
    if (found) return found.goal.name;
  }
  return undefined;
}

/** Display label for a deal's hint ladder: its `reaches` goal's name when present, else `deal.asks`. */
export function dealHintLabel(content: Content, deal: Deal): string {
  return (deal.reaches !== undefined ? goalNameById(content, deal.reaches) : undefined) ?? deal.asks;
}

/**
 * The highest unlocked hint step for each open goal or open deal visible to `character` (#553).
 * Returns empty for any character that does not have `givesHints: true`. With `unasked`, goals the
 * player isn't offered to ask about (`ask: false`) too, as the AI may bring them up; `stateOf` when
 * the deals' states are already worked out.
 */
export function unlockedHints(
  content: Content,
  state: GameState,
  character: string,
  {
    unasked = false,
    stateOf = (owner, deal) => dealState(content, state, owner, deal),
  }: { unasked?: boolean; stateOf?: (owner: string, deal: Deal) => DealState | undefined } = {},
): UnlockedHint[] {
  if (!Object.hasOwn(content.characters, character) || content.characters[character]?.givesHints !== true) {
    return [];
  }
  const out: UnlockedHint[] = [];
  const seen = new Set<string>();
  const hintAsks = state.hintAsks ?? {};
  const shownStamps = state.stamps?.shown ?? {};
  const statedStamps = state.stamps?.stated ?? {};

  // 1. Open goals of the current act that carry a hint ladder.
  const act = content.acts.find((a) => a.id === state.act);
  if (act) {
    for (const placed of goalTree(act)) {
      const { goal } = placed;
      if ((goal.ask === false && !unasked) || !goal.hints?.length) continue;
      if (!isGoalOpen(state, placed)) continue;
      const shownStep = Object.hasOwn(shownStamps, goal.id) ? shownStamps[goal.id]!.step : 0;
      const elapsed = Math.max(0, state.steps - shownStep);
      const asks = Object.hasOwn(hintAsks, goal.id) ? hintAsks[goal.id]! : 0;
      const hit = highestUnlockedHint(goal.hints, elapsed, asks);
      if (hit !== undefined) {
        seen.add(goal.id);
        out.push({ id: goal.id, ladder: goal.id, label: goal.name, stepIndex: hit.index, text: hit.step.text });
      }
    }
  }

  // 2. Open deals (`stated` or `ready`) across all characters that carry a hint ladder.
  for (const [ownerId, owner] of Object.entries(content.characters)) {
    for (const deal of owner.deals ?? []) {
      if (!deal.hints?.length) continue;
      const ds = stateOf(ownerId, deal);
      if (ds !== 'stated' && ds !== 'ready') continue;
      const dealKey = firedKey(ownerId, deal.id);
      const targetId = deal.reaches ?? dealKey;
      if (seen.has(targetId)) continue;
      const shownStep =
        deal.reaches !== undefined && Object.hasOwn(shownStamps, deal.reaches)
          ? shownStamps[deal.reaches]!.step
          : Object.hasOwn(statedStamps, dealKey)
            ? statedStamps[dealKey]!.step
            : 0;
      const elapsed = Math.max(0, state.steps - shownStep);
      const asks = Object.hasOwn(hintAsks, targetId) ? hintAsks[targetId]! : 0;
      const hit = highestUnlockedHint(deal.hints, elapsed, asks);
      if (hit !== undefined) {
        seen.add(targetId);
        out.push({
          id: targetId,
          ladder: dealKey,
          label: dealHintLabel(content, deal),
          stepIndex: hit.index,
          text: hit.step.text,
        });
      }
    }
  }

  return out;
}

/** Prompt-plan hint lines for `character` ("If he seems stuck on <goal>, you may say: <text>"). */
export function hintPlanLines(content: Content, state: GameState, character: string): string[] {
  return unlockedHints(content, state, character).map((h) =>
    hintPlanLine(h.label, withWhereabouts(content, state, h.text), state.bandName),
  );
}

function normalizeTopicText(text: string): string {
  return text
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim();
}

function mentionsPhrase(haystack: string, needle: string): boolean {
  if (!needle) return false;
  return ` ${haystack} `.includes(` ${needle} `);
}

/**
 * The open goal or open-deal target ids that a player's reply `text` asks about (#553), so
 * asking any hint-giver increments `state.hintAsks[target]`.
 */
export function matchedHintTopics(content: Content, state: GameState, text: string): string[] {
  const normalized = normalizeTopicText(text);
  if (!normalized) return [];
  const matched: string[] = [];
  const seen = new Set<string>();

  const act = content.acts.find((a) => a.id === state.act);
  if (act) {
    for (const placed of goalTree(act)) {
      const { goal } = placed;
      if (goal.ask === false || !isGoalOpen(state, placed)) continue;
      const candidates = [
        normalizeTopicText(goal.name),
        normalizeTopicText(goalAsk(goal)),
        ...(typeof goal.ask === 'string' ? [normalizeTopicText(goal.ask)] : []),
      ];
      if (candidates.some((c) => mentionsPhrase(normalized, c))) {
        if (!seen.has(goal.id)) {
          seen.add(goal.id);
          matched.push(goal.id);
        }
      }
    }
  }

  for (const [ownerId, owner] of Object.entries(content.characters)) {
    for (const deal of owner.deals ?? []) {
      if (!deal.hints?.length) continue;
      const ds = dealState(content, state, ownerId, deal);
      if (ds !== 'stated' && ds !== 'ready') continue;
      const targetId = deal.reaches ?? firedKey(ownerId, deal.id);
      if (seen.has(targetId)) continue;
      const label = dealHintLabel(content, deal);
      const candidates = [normalizeTopicText(label), normalizeTopicText(deal.asks)];
      if (candidates.some((c) => mentionsPhrase(normalized, c))) {
        seen.add(targetId);
        matched.push(targetId);
      }
    }
  }

  return matched;
}
