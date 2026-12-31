import { allHold, isActCondition } from './conditions';
import { ANSWER_PREFIX, type Conditions, type Content, firedKey, type Trigger } from './content';
import type { DealFact } from './deals';
import type { GameFacts } from './dialogue';
import { unlockedHints } from './hints';
import type { GameState } from './state';

/** Names an entry of a sheet by what it waits on (`partId`). */
export type PartId = string;

/**
 * Which parts of a character's sheet and of the game-wide `says` apply now, by id (dialogue spec,
 * "The game says what applies"). The backend has no conditions of its own to work out: it turns
 * these into the prompt, with the entries that wait on nothing, which are never listed.
 */
export interface PromptPlan {
  situation: PartId[];
  knows: PartId[];
  must_not_reveal: PartId[];
  must_say: PartId[];
  briefs: PartId[];
  goals: PartId[];
  says: PartId[];
  /** The character's own triggers that may fire now. */
  triggers: string[];
  /**
   * By trigger, why it can't fire yet: the `notYet` entry to tell. Null when there is nothing to
   * tell, the trigger being another act's, though it still counts as left to do.
   */
  not_yet: Record<string, PartId | null>;
  /** By deal the character has stated, the `notYet` entry to tell. */
  deal_not_yet: Record<string, PartId>;
  /** The knowledge it can give now. */
  answers: string[];
  /** The knowledge on its sheet that the player already has. */
  known: string[];
  /** The hint to give now of each ladder: a goal's id, or a deal's `<character>/<deal>`. */
  hints: { id: string; step: number }[];
}

/** The ids a backend whose content differs from the game's refused, by plan field, and `deals`. */
export type UnknownIds = Readonly<Partial<Record<keyof PromptPlan | 'deals', readonly string[]>>>;

/** JSON with its keys sorted, so that the same conditions are the same text in both languages. */
function canonical(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`;
  if (typeof value !== 'object' || value === null) return JSON.stringify(value);
  const fields = Object.entries(value).sort(([a], [b]) => (a < b ? -1 : 1));
  return `{${fields.map(([key, field]) => `${JSON.stringify(key)}:${canonical(field)}`).join(',')}}`;
}

/**
 * The id of the entries that wait on `when`: a hash of the conditions (64-bit FNV-1a), the same as
 * the backend's `facts.part_id`. Not the entry's place in its list: the game and the backend may
 * hold different versions of a sheet, where a place would name another entry.
 */
export function partId(when: Conditions): PartId {
  let hash = 0xcbf29ce484222325n;
  for (const byte of new TextEncoder().encode(canonical(when))) {
    hash = BigInt.asUintN(64, (hash ^ BigInt(byte)) * 0x100000001b3n);
  }
  return hash.toString(16).padStart(16, '0');
}

/** The ids of those of `entries` that hold, each once. */
function inForce(content: Content, state: GameState, entries: readonly Conditions[], world: string | null): PartId[] {
  return [...new Set(entries.filter((when) => allHold(content, state, when, world)).map(partId))];
}

/** The game-wide `says` lines that hold now, but for those that always do. */
export function saysInForce(content: Content, state: GameState, world: string | null): PartId[] {
  return inForce(content, state, content.says.flatMap(({ when }) => (when?.length ? [when] : [])), world);
}

/**
 * The plan for a turn with `character`, whose `facts` the turn sends too; `answers` are the
 * triggers for the knowledge it can give now (rules `answers`). None when the game doesn't have the
 * character's sheet: a plan without its conditions would leave out what it must not reveal.
 */
export function promptPlan(
  content: Content,
  state: GameState,
  character: string,
  facts: GameFacts,
  answers: readonly Trigger[],
): PromptPlan | undefined {
  const sheet = content.sheets && Object.hasOwn(content.sheets, character) ? content.sheets[character] : undefined;
  if (!sheet) return undefined;
  const { world } = facts;
  const holds = (when: Conditions | undefined) => allHold(content, state, when, world);
  const parts = (entries: readonly Conditions[]) => inForce(content, state, entries, world);
  const dealFact = (owner: string, deal: string): DealFact | undefined => facts.deals?.[owner]?.find(({ id }) => id === deal);

  const triggers: string[] = [];
  const notYet: PromptPlan['not_yet'] = {};
  const spent = new Set([...facts.fired, ...facts.spent]);
  for (const trigger of sheet.triggers) {
    if (spent.has(firedKey(character, trigger.id))) continue;
    if (holds(trigger.when)) {
      triggers.push(trigger.id);
      continue;
    }
    const why = trigger.notYet.find(holds);
    if (why) notYet[trigger.id] = holds(trigger.when.filter(isActCondition)) ? partId(why) : null;
  }

  const dealNotYet: PromptPlan['deal_not_yet'] = {};
  for (const deal of content.characters[character]?.deals ?? []) {
    if (dealFact(character, deal.id)?.state !== 'stated') continue;
    const why = deal.notYet?.find(({ when }) => holds(when));
    if (why) dealNotYet[deal.id] = partId(why.when ?? []);
  }

  const applies = sheet.knowledge.filter(({ own, acts }) => own || !acts?.length || acts.includes(state.act));
  return {
    situation: parts(sheet.situation),
    knows: parts(sheet.knows),
    must_not_reveal: parts(sheet.mustNotReveal),
    must_say: parts(sheet.mustSay),
    briefs: parts(sheet.briefs),
    goals: parts(sheet.goals),
    says: saysInForce(content, state, world),
    triggers,
    not_yet: notYet,
    deal_not_yet: dealNotYet,
    answers: applies.map(({ id }) => id).filter((id) => answers.some((answer) => answer.id === `${ANSWER_PREFIX}${id}`)),
    known: applies.map(({ id }) => id).filter((id) => facts.known?.includes(id)),
    hints: unlockedHints(content, state, character, {
      unasked: true,
      stateOf: (owner, deal) => dealFact(owner, deal.id)?.state,
    }).map(({ ladder, stepIndex }) => ({ id: ladder, step: stepIndex })),
  };
}

/**
 * `facts` without the ids of `character` the backend refused. A trigger whose `notYet` entry is
 * gone keeps its place with nothing to tell, since the trigger is still left to do.
 */
export function dropUnknown(facts: GameFacts, unknown: UnknownIds, character?: string): GameFacts {
  const kept = (field: keyof UnknownIds) => {
    const gone = new Set(unknown[field]);
    return (id: string) => !gone.has(id);
  };
  const plan = facts.plan && knownPlan(facts.plan, kept);
  const deals = character !== undefined ? facts.deals?.[character] : undefined;
  return {
    ...facts,
    ...(plan && { plan }),
    ...(character !== undefined && deals && { deals: { ...facts.deals, [character]: deals.filter(({ id }) => kept('deals')(id)) } }),
  };
}

function knownPlan(plan: Partial<PromptPlan>, kept: (field: keyof PromptPlan) => (id: string) => boolean): Partial<PromptPlan> {
  const { not_yet, deal_not_yet, hints, ...lists } = plan;
  const known: Partial<PromptPlan> = Object.fromEntries(
    Object.entries(lists).map(([field, ids]) => [field, ids.filter(kept(field as keyof typeof lists))]),
  );
  if (not_yet) {
    const has = kept('not_yet');
    const entries = Object.entries(not_yet).filter(([trigger]) => has(trigger));
    known.not_yet = Object.fromEntries(entries.map(([trigger, part]) => [trigger, part !== null && has(part) ? part : null]));
  }
  if (deal_not_yet) {
    const has = kept('deal_not_yet');
    known.deal_not_yet = Object.fromEntries(Object.entries(deal_not_yet).filter(([deal, part]) => has(deal) && has(part)));
  }
  if (hints) known.hints = hints.filter(({ id }) => kept('hints')(id));
  return known;
}
