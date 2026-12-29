import { allHold, conditionId, holds } from './conditions';
import { actsOver, type Brief, type Condition, type Content, type Deal, firedKey, goalTree } from './content';
import { isGoalShown, type GameState } from './state';
import { dayActionBlocked, hasEndDay } from './weeks';

/** Tool id prefixes for model-fired deal actions (#546). */
export const DEAL_REVEAL_PREFIX = 'reveal:';
export const DEAL_GIVE_PREFIX = 'give:';

/**
 * The derived state of one deal (dialogue spec, "Deals", schema 1.47).
 * Persuasion is always recoverable: there is no failed state.
 */
export type DealState = 'hidden' | 'unrevealed' | 'stated' | 'ready' | 'done';

/** What a dialogue turn tells the backend about one deal (ids and derived state only, never prose). */
export interface DealFact {
  id: string;
  state: DealState;
  /** Whether the model may fire `give:<id>` while `state === 'ready'`. */
  can_give?: boolean;
  /** `done` only because its act is over: it never gave, the character is not in the band, and its goal was not reached. */
  lapsed?: boolean;
  /** Condition id of the first holding `notYet` entry while `state === 'stated'` (#547). */
  not_yet?: string;
}

/** Whether `deal` recruits a character into the band (via `choose: plays` or a fixed `join` effect). */
export function isJoinDeal(deal: Deal): boolean {
  return deal.choose?.from === 'plays' || deal.gives.effects.some((e) => 'join' in e);
}

/**
 * Pure state machine for a character's deal (dialogue spec, "Deals"):
 * - `done`: its `when` act is over, or its `reaches` goal is reached, or it already gave (unless
 *   `repeat`), or a `{ not: { inBand: character } }` gate on itself fails because it is in the band.
 * - `hidden`: its `when` fails (for a reason other than being in the band), or its `reveal.when`
 *   fails while unrevealed.
 * - `unrevealed`: it has a `reveal` step and has not been stated (nor its hidden `reaches` goal shown).
 * - `ready`: `requires` hold (and for a `show` deal, at least one `show` item is carried).
 * - `stated`: otherwise (revealed / no reveal step, not ready yet).
 */
export function dealState(content: Content, state: GameState, character: string, deal: Deal): DealState {
  const key = firedKey(character, deal.id);
  const over = actsOver(content, state.act);

  // 1. A deal gated to an act that is over is done.
  const gatedActs = (deal.when ?? []).flatMap((c) => ('act' in c ? [c.act] : []));
  if (gatedActs.some((act) => over.has(act))) return 'done';

  // 2. Its `reaches` goal is reached (in this act, a past act, or an act that is over).
  if (deal.reaches !== undefined && isGoalDone(content, state, over, deal.reaches)) return 'done';

  // 3. It already gave (unless repeatable).
  if (!deal.repeat && state.fired.includes(key)) return 'done';

  // 4. `when` gate: `{ not: { inBand: character } }` failing means already in the band -> done until they leave (#552).
  const isNotSelfInBand = (c: Condition): boolean => 'not' in c && 'inBand' in c.not && c.not.inBand === character;
  const otherWhen = (deal.when ?? []).filter((c) => !isNotSelfInBand(c));
  if (!allHold(content, state, otherWhen)) return 'hidden';
  if ((deal.when ?? []).some(isNotSelfInBand) && state.band.some((m) => m.character === character)) return 'done';

  // 5. `requires` with `{ not: { inBand: character } }` also treats already-in-band as done until they leave (#552).
  if ((deal.requires ?? []).some(isNotSelfInBand) && state.band.some((m) => m.character === character)) return 'done';

  const hasShow = !deal.show?.length || deal.show.some((item) => state.inventory.carried.includes(item));
  const blocked = dayActionBlocked(content, state) && hasEndDay(content, deal.gives.effects);
  const readyNow = !blocked && allHold(content, state, deal.requires) && hasShow;

  // 6. Unrevealed when `reveal` is present and neither stated nor its hidden `reaches` goal shown.
  // A non-show band-joining deal whose requirements ALREADY hold skips the outdated refusal/reveal
  // step and goes straight to `ready` so the player isn't forced to ask twice.
  if (deal.reveal !== undefined) {
    const revealed =
      (state.stated ?? []).includes(key) ||
      (deal.reaches !== undefined && isHiddenGoalShown(content, state, deal.reaches));
    if (!revealed) {
      if (isJoinDeal(deal) && !deal.show?.length && readyNow) return 'ready';
      if (!allHold(content, state, deal.reveal.when)) return 'hidden';
      if (dayActionBlocked(content, state) && hasEndDay(content, deal.reveal.effects)) return 'hidden';
      return 'unrevealed';
    }
  }

  // 7. Ready when `requires` hold, (if `show` is listed) at least one `show` item is carried,
  // and `gives` is not blocked as a day action while a day end is pending or on show night.
  return readyNow ? 'ready' : 'stated';
}

/** Whether the model may call `give:<deal>` once the deal is `ready`. Engine `show` deals are given only by showing. */
export function dealCanGive(deal: Deal): boolean {
  return deal.judge === 'model' || !deal.show?.length;
}

function dealNotYetEntry(content: Content, state: GameState, deal: Deal, world: string | null): Brief | undefined {
  for (const entry of deal.notYet ?? []) {
    if (allHold(content, state, entry.when, world)) return entry;
  }
  return undefined;
}

/** The first `notYet` entry of `deal` whose `when` holds, if any. */
export function dealNotYet(content: Content, state: GameState, deal: Deal): string | undefined {
  const world = Object.hasOwn(content.rooms, state.room) ? content.rooms[state.room]!.world : null;
  return dealNotYetEntry(content, state, deal, world)?.text;
}

/** The first holding `notYet` text among `character`'s deals currently in state `stated`, for the no-AI path. */
export function characterDealNotYet(content: Content, state: GameState, character: string): string | undefined {
  const deals = Object.hasOwn(content.characters, character) ? content.characters[character]?.deals : undefined;
  if (!deals?.length) return undefined;
  for (const deal of deals) {
    if (dealState(content, state, character, deal) !== 'stated') continue;
    const text = dealNotYet(content, state, deal);
    if (text !== undefined) return text;
  }
  return undefined;
}

/**
 * Engine-derived deal states for every character that has deals, to send in `GameFacts.deals`.
 * Sends only ids and derived state: all deal wording and `notYet` entries live in content.
 */
export function dealFacts(content: Content, state: GameState): Record<string, DealFact[]> {
  const world = Object.hasOwn(content.rooms, state.room) ? content.rooms[state.room]!.world : null;
  const out: Record<string, DealFact[]> = {};
  for (const [id, character] of Object.entries(content.characters)) {
    if (!character.deals?.length) continue;
    out[id] = character.deals.map((deal): DealFact => {
      const ds = dealState(content, state, id, deal);
      const notYet = ds === 'stated' ? dealNotYetEntry(content, state, deal, world) : undefined;
      return {
        id: deal.id,
        state: ds,
        ...(ds === 'ready' && dealCanGive(deal) && { can_give: true }),
        ...(ds === 'done' && dealLapsed(state, id, deal) && { lapsed: true }),
        ...(notYet !== undefined && { not_yet: conditionId(notYet.when ?? []) }),
      };
    });
  }
  return out;
}

/** Whether a done deal never happened: it never gave, `character` is not in the band, and its goal was not reached. */
function dealLapsed(state: GameState, character: string, deal: Deal): boolean {
  if (state.fired.includes(firedKey(character, deal.id))) return false;
  if (state.band.some((m) => m.character === character)) return false;
  const reached = [...state.goals, ...(state.pastGoals ?? [])];
  return deal.reaches === undefined || !reached.includes(deal.reaches);
}

/** Whether `goal` is reached now, in `pastGoals`, or belongs to an act that is over. */
function isGoalDone(content: Content, state: GameState, over: ReadonlySet<string>, goalId: string): boolean {
  if (state.goals.includes(goalId) || (state.pastGoals ?? []).includes(goalId)) return true;
  for (const act of content.acts) {
    if (over.has(act.id) && goalTree(act).some(({ goal }) => goal.id === goalId)) return true;
  }
  return false;
}

/** Whether `goalId` is a hidden goal (itself or an ancestor hidden) of the current act that is already shown. */
function isHiddenGoalShown(content: Content, state: GameState, goalId: string): boolean {
  const act = content.acts.find((a) => a.id === state.act);
  if (!act) return false;
  const placed = goalTree(act).find(({ goal }) => goal.id === goalId);
  if (!placed) return false;
  const wasHidden = placed.goal.hidden === true || placed.above.some((g) => g.hidden === true);
  return wasHidden && isGoalShown(state, placed) && holds(content, state, { shown: placed.goal.id });
}
