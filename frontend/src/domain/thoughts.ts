import { allHold } from './conditions';
import {
  type Act,
  type ActId,
  type CharacterId,
  type Condition,
  type Content,
  type Effect,
  type Goal,
  type Hotspot,
  type Interaction,
  type KnowledgeId,
  type Room,
} from './content';
import { dealState } from './deals';
import { spreadOf } from './spread';
import { isGoalShown, type GameState } from './state';

/** What decides the goal to work on now: the act, its goals reached and its hidden goals added. */
type Shown = Pick<GameState, 'act' | 'goals' | 'addedGoals'>;

/** What a hint blinks to point the player toward their next step. */
export type HintTarget =
  | { kind: 'hotspot'; id: string }
  | { kind: 'map' }
  | { kind: 'world'; id: string }
  | { kind: 'bag'; item?: string };

/**
 * The goal to work on now (progress spec, "Folding the goals panel"): the first shown goal still
 * to reach in the act's order, with none still to reach under it.
 */
export function goalToWorkOn(act: Act, shown: Shown): Goal | undefined {
  const walk = (from: readonly Goal[], above: readonly Goal[]): Goal | undefined => {
    for (const goal of from) {
      if (!isGoalShown(shown, { goal, above }) || shown.goals.includes(goal.id)) continue;
      return walk(goal.goals ?? [], [...above, goal]) ?? goal;
    }
    return undefined;
  };
  return walk(act.goals, []);
}

/** How long the cat stands about with nothing done before he thinks of what to do next, in ms (progress spec, "Thinking of what to do next"). */
export const THINK_AFTER_MS = 45_000;

/** Each thought after the first waits twice as long as the one before, up to this, in ms. */
export const THINK_MAX_MS = 180_000;

/** Delay after finishing the opening chat with the beet cop before blinking the Eye button, in ms. */
export const COP_EYE_BLINK_MS = 1_000;

/** The ways a thought begins and ends, taken in turn: `{goal}` is the goal's name, lower case first. */
export const THOUGHTS = ['I should {goal}.', 'Right. What was next? Oh yes: {goal}.', 'Hmm. I still need to {goal}.'] as const;

function isPresentIn(content: Content, state: GameState, hotspot: Hotspot): boolean {
  return !hotspot.presentWhen || allHold(content, state, hotspot.presentWhen);
}

function collectEffects(effects: readonly Effect[], out: Effect[]): void {
  for (const effect of effects) {
    out.push(effect);
    if ('connect' in effect && effect.onSolved) collectEffects(effect.onSolved, out);
    if ('compose' in effect && effect.onWritten) collectEffects(effect.onWritten, out);
    if ('prompt' in effect) {
      for (const option of effect.options) collectEffects(option.effects, out);
    }
  }
}

function collectGoalIds(goal: Goal, out: Set<string>): void {
  out.add(goal.id);
  for (const child of goal.goals ?? []) collectGoalIds(child, out);
}

function effectsPickUp(effects: readonly Effect[], item: string): boolean {
  const flat: Effect[] = [];
  collectEffects(effects, flat);
  return flat.some((e) => ('pickUp' in e && e.pickUp === item) || ('give' in e && e.give === item));
}

function mapPickupHotspot(content: Content, state: GameState, room: Room): Hotspot | undefined {
  return room.hotspots.find(
    (h) =>
      isPresentIn(content, state, h) &&
      h.interactions.some(
        (inter) => allHold(content, state, inter.when) && effectsPickUp(inter.effects, 'map'),
      ),
  );
}

/**
 * The cat's thought about the goal to work on now, the `n`th (from 0) since he last did anything:
 * one of THOUGHTS in turn, with the goal's name in it. Undefined with no goal to work on.
 */
export function thoughtOf(content: Content, state: Shown & Partial<Pick<GameState, 'room' | 'inventory' | 'flags' | 'stats' | 'known' | 'met' | 'band' | 'visited' | 'pastGoals' | 'worn' | 'journey'>>, n: number): string | undefined {
  const act = content.acts.find((a) => a.id === state.act);
  const goal = act && goalToWorkOn(act, state);
  if (!goal) return undefined;
  if (
    goal.id === 'reach-crows' &&
    state.room &&
    state.inventory &&
    !state.inventory.carried.includes('map')
  ) {
    const room = content.rooms[state.room];
    if (room && mapPickupHotspot(content, state as GameState, room)) {
      return "Let's get the map.";
    }
  }
  let name = goal.name.trim().replace(/[.!?]+$/, '');
  // "Find a new string" -> "find a new string"; one that starts with a name ("Bark's") keeps its capital.
  if (/^[A-Z][a-z]+\b/.test(name) && !/^(I|Bark|Paws)\b/.test(name)) name = name[0]!.toLowerCase() + name.slice(1);
  const pattern = THOUGHTS[((n % THOUGHTS.length) + THOUGHTS.length) % THOUGHTS.length]!;
  return pattern.replace('{goal}', name);
}

function conditionItems(conditions: readonly Condition[] | undefined, out: Set<string>): void {
  if (!conditions) return;
  for (const c of conditions) {
    if ('has' in c) out.add(c.has);
    if ('any' in c) conditionItems(c.any, out);
  }
}

function effectsAdvanceGoal(effects: readonly Effect[], goalIds: ReadonlySet<string>): boolean {
  const flat: Effect[] = [];
  collectEffects(effects, flat);
  for (const e of flat) {
    if ('reachGoal' in e && goalIds.has(e.reachGoal)) return true;
    if ('addGoal' in e && goalIds.has(e.addGoal)) return true;
    if ('compose' in e && (goalIds.has('first-show') || goalIds.has('write-song'))) return true;
  }
  return false;
}

function effectsGiveAny(effects: readonly Effect[], items: ReadonlySet<string>): boolean {
  if (items.size === 0) return false;
  const flat: Effect[] = [];
  collectEffects(effects, flat);
  for (const e of flat) {
    if ('pickUp' in e && items.has(e.pickUp)) return true;
    if ('give' in e && items.has(e.give)) return true;
  }
  return false;
}

function questionById(content: Content, id: string) {
  return content.questions.find((q) => q.id === id);
}

function knowledgeAnswersGoal(
  content: Content,
  goalIds: ReadonlySet<string>,
): { ids: Set<string>; questionIds: Set<string> } {
  const ids = new Set<string>();
  const questionIds = new Set<string>();
  for (const k of Object.values(content.knowledge)) {
    const answers = k.answers ?? [];
    const directGoal = answers.some((a) => goalIds.has(a));
    const viaEffects = k.effects ? effectsAdvanceGoal(k.effects, goalIds) : false;
    if (directGoal || viaEffects) {
      ids.add(k.id);
      for (const a of answers) {
        if (questionById(content, a)) questionIds.add(a);
      }
    }
  }
  return { ids, questionIds };
}

function wantedItemsForGoal(
  content: Content,
  state: GameState,
  goalIds: ReadonlySet<string>,
  goalQuestions: ReadonlySet<string>,
): Set<string> {
  const needed = new Set<string>();
  // Items required by questions that help answer this goal (e.g., where-musicians requires map).
  for (const qid of goalQuestions) {
    const q = questionById(content, qid);
    if (q) conditionItems(q.opensWhen, needed);
  }
  // Items required by room interactions that directly advance this goal.
  for (const room of Object.values(content.rooms)) {
    for (const h of room.hotspots) {
      for (const inter of h.interactions) {
        if (!effectsAdvanceGoal(inter.effects, goalIds)) continue;
        if (inter.item) needed.add(inter.item);
        conditionItems(inter.when, needed);
      }
    }
  }
  // Items required by character triggers/deals that directly advance this goal.
  for (const ch of Object.values(content.characters)) {
    for (const tr of ch.triggers ?? []) {
      const advances = tr.onFire.some((r) => effectsAdvanceGoal(r.effects, goalIds));
      if (!advances) continue;
      if (tr.useItem) needed.add(tr.useItem);
      conditionItems(tr.when, needed);
    }
    for (const deal of ch.deals ?? []) {
      const advances =
        (deal.reaches !== undefined && goalIds.has(deal.reaches)) ||
        effectsAdvanceGoal(deal.gives.effects, goalIds);
      if (!advances) continue;
      for (const item of deal.show ?? []) needed.add(item);
      conditionItems(deal.requires, needed);
    }
  }
  // Keep only items the player does not currently carry.
  for (const carried of state.inventory.carried) needed.delete(carried);
  return needed;
}

function characterKnowsAny(
  content: Content,
  state: GameState,
  charId: string,
  knowledgeIds: ReadonlySet<string>,
): boolean {
  const ch = content.characters[charId];
  if (!ch) return false;
  for (const kid of knowledgeIds) {
    if ((state.known ?? []).includes(kid)) continue;
    const k = content.knowledge[kid];
    if (!k) continue;
    // Check question gating if this knowledge only answers questions.
    const qAnswers = (k.answers ?? []).filter((a) => Boolean(questionById(content, a)));
    if (qAnswers.length > 0 && !qAnswers.some((qid) => {
      const q = questionById(content, qid);
      if (!q) return false;
      if (q.closesWhen && allHold(content, state, q.closesWhen)) return false;
      return !q.opensWhen || allHold(content, state, q.opensWhen);
    })) {
      continue;
    }
    if (ch.knows?.includes(kid as KnowledgeId)) return true;
    if (
      k.common &&
      !(ch.doesNotKnow ?? []).includes(kid as KnowledgeId) &&
      (!k.acts || k.acts.includes(state.act as ActId))
    ) {
      return true;
    }
    if (k.spread && spreadOf(k, state.weekSeed ?? 1).holders.includes(charId as CharacterId)) return true;
  }
  return false;
}

function characterHelps(
  content: Content,
  state: GameState,
  charId: string,
  goalIds: ReadonlySet<string>,
  wantedItems: ReadonlySet<string>,
  knowledgeIds: ReadonlySet<string>,
  includePickups: boolean,
): boolean {
  const ch = content.characters[charId];
  if (!ch) return false;
  for (const tr of ch.triggers ?? []) {
    if (!allHold(content, state, tr.when)) continue;
    if (tr.useItem && !state.inventory.carried.includes(tr.useItem)) continue;
    const direct = tr.onFire.some((r) => allHold(content, state, r.when) && effectsAdvanceGoal(r.effects, goalIds));
    if (direct) return true;
    if (
      includePickups &&
      tr.onFire.some((r) => allHold(content, state, r.when) && effectsGiveAny(r.effects, wantedItems))
    ) {
      return true;
    }
  }
  for (const deal of ch.deals ?? []) {
    const ds = dealState(content, state, charId, deal);
    if (ds === 'hidden' || ds === 'done') continue;
    const direct =
      (deal.reaches !== undefined && goalIds.has(deal.reaches)) ||
      effectsAdvanceGoal(deal.gives.effects, goalIds);
    const givesWanted = includePickups && effectsGiveAny(deal.gives.effects, wantedItems);
    if ((direct || givesWanted) && (ds === 'ready' || ds === 'unrevealed')) return true;
  }
  if (!includePickups && characterKnowsAny(content, state, charId, knowledgeIds)) return true;
  return false;
}

function interactionEnabled(content: Content, state: GameState, inter: Interaction): boolean {
  if (!allHold(content, state, inter.when)) return false;
  if (inter.verb === 'use' && inter.item && !state.inventory.carried.includes(inter.item)) return false;
  return true;
}

function isExitHotspot(h: Hotspot): boolean {
  return h.verb === 'go' || Boolean(h.door);
}

function hotspotMatches(
  content: Content,
  state: GameState,
  h: Hotspot,
  goalIds: ReadonlySet<string>,
  wantedItems: ReadonlySet<string>,
  knowledgeIds: ReadonlySet<string>,
  includePickups: boolean,
): boolean {
  if (!isPresentIn(content, state, h) || isExitHotspot(h)) return false;
  for (const inter of h.interactions) {
    if (!interactionEnabled(content, state, inter)) continue;
    if (effectsAdvanceGoal(inter.effects, goalIds)) return true;
    if (includePickups && effectsGiveAny(inter.effects, wantedItems)) return true;
    for (const ef of inter.effects) {
      if (
        'talk' in ef &&
        characterHelps(content, state, ef.talk, goalIds, wantedItems, knowledgeIds, includePickups)
      ) {
        return true;
      }
    }
  }
  return false;
}

function roomHasMatch(
  content: Content,
  state: GameState,
  room: Room,
  goalIds: ReadonlySet<string>,
  wantedItems: ReadonlySet<string>,
  knowledgeIds: ReadonlySet<string>,
): boolean {
  return (
    room.hotspots.some((h) =>
      hotspotMatches(content, state, h, goalIds, wantedItems, knowledgeIds, false),
    ) ||
    room.hotspots.some((h) =>
      hotspotMatches(content, state, h, goalIds, wantedItems, knowledgeIds, true),
    )
  );
}

function doorTargetRoom(content: Content, state: GameState, h: Hotspot): string | undefined {
  for (const inter of h.interactions) {
    if (inter.verb !== 'go' || !allHold(content, state, inter.when)) continue;
    for (const ef of inter.effects) {
      if ('goTo' in ef) return ef.goTo;
    }
  }
  return undefined;
}

function isWorldUnlocked(content: Content, state: GameState, worldId: string): boolean {
  const world = content.worlds.find((w) => w.id === worldId);
  if (!world) return false;
  return !world.locked || (Boolean(world.unlockWhen) && allHold(content, state, world.unlockWhen));
}

/**
 * Picks the single most helpful thing to blink for the current active goal:
 * an actionable hotspot in the current room, a bag item, a door into the target room,
 * another unlocked world (e.g. Dream / Online), or the Town Map.
 */
export function hintTargetOf(content: Content, state: GameState): HintTarget | undefined {
  const act = content.acts.find((a) => a.id === state.act);
  const goal = act && goalToWorkOn(act, state);
  if (!goal) return undefined;

  const room = content.rooms[state.room];
  if (!room) return undefined;

  // Opening coach-station beat: right after learning about The Three Crows, get the free map.
  if (goal.id === 'reach-crows' && !state.inventory.carried.includes('map')) {
    const stand = mapPickupHotspot(content, state, room);
    if (stand) return { kind: 'hotspot', id: stand.id };
  }

  const goalIds = new Set<string>();
  collectGoalIds(goal, goalIds);
  // shop-mend depends on new-string once the shopkeeper tells the player strings are sold out.
  if (
    goal.id === 'shop-mend' &&
    state.addedGoals.includes('new-string') &&
    !state.goals.includes('new-string')
  ) {
    goalIds.add('new-string');
  }
  const { ids: knowledgeIds, questionIds } = knowledgeAnswersGoal(content, goalIds);
  const wantedItems = wantedItemsForGoal(content, state, goalIds, questionIds);

  // 1. Direct action hotspot in the current room advancing the goal.
  const directHere = room.hotspots.find((h) =>
    hotspotMatches(content, state, h, goalIds, wantedItems, knowledgeIds, false),
  );
  if (directHere) return { kind: 'hotspot', id: directHere.id };

  // 2. Hotspot in the current room giving/picking up a missing item needed for the goal.
  const pickupHere = room.hotspots.find((h) =>
    hotspotMatches(content, state, h, goalIds, wantedItems, knowledgeIds, true),
  );
  if (pickupHere) return { kind: 'hotspot', id: pickupHere.id };

  // 2b. Character in the current room who can answer a currently open question (e.g. Beet Cop marking the map).
  const openKnowledgeIds = new Set<string>();
  for (const k of Object.values(content.knowledge)) {
    if ((state.known ?? []).includes(k.id)) continue;
    const answersOpenQ = (k.answers ?? []).some((a) => {
      const q = questionById(content, a);
      if (!q) return false;
      if (q.closesWhen && allHold(content, state, q.closesWhen)) return false;
      return !q.opensWhen || allHold(content, state, q.opensWhen);
    });
    if (answersOpenQ) openKnowledgeIds.add(k.id);
  }
  if (openKnowledgeIds.size > 0) {
    const answererHere = room.hotspots.find((h) =>
      hotspotMatches(content, state, h, new Set(), new Set(), openKnowledgeIds, false),
    );
    if (answererHere) return { kind: 'hotspot', id: answererHere.id };
  }

  // 3. Carried bag item whose onUse or combine directly advances the goal or yields a wanted item.
  for (const itemId of state.inventory.carried) {
    const def = content.items[itemId];
    if (!def) continue;
    const onUseHelps = (def.onUse ?? []).some(
      (r) =>
        allHold(content, state, r.when, room.world) &&
        (effectsAdvanceGoal(r.effects, goalIds) || effectsGiveAny(r.effects, wantedItems)),
    );
    if (onUseHelps) return { kind: 'bag', item: itemId };
    const combineHelps = (def.uses ?? []).some(
      (u) =>
        state.inventory.carried.includes(u.item) &&
        allHold(content, state, u.when, room.world) &&
        (effectsAdvanceGoal(u.effects, goalIds) || effectsGiveAny(u.effects, wantedItems)),
    );
    if (combineHelps) return { kind: 'bag', item: itemId };
  }

  // 4. Direct exit in this room leading into a room with a matching hotspot.
  for (const h of room.hotspots) {
    if (!isPresentIn(content, state, h) || !isExitHotspot(h)) continue;
    const destId = doorTargetRoom(content, state, h);
    if (!destId || destId === state.room) continue;
    const dest = content.rooms[destId];
    if (dest && roomHasMatch(content, state, dest, goalIds, wantedItems, knowledgeIds)) {
      return { kind: 'hotspot', id: h.id };
    }
  }

  // 5. Another unlocked world (Dream / Online) whose rooms hold a matching hotspot.
  for (const world of content.worlds) {
    if (world.id === room.world || !isWorldUnlocked(content, state, world.id)) continue;
    const worldHasTarget = Object.values(content.rooms).some(
      (r) => r.world === world.id && roomHasMatch(content, state, r, goalIds, wantedItems, knowledgeIds),
    );
    if (worldHasTarget) return { kind: 'world', id: world.id };
  }

  // 6. Another room in the same world reachable via the Town Map.
  const hasMap = state.inventory.carried.includes('map');
  if (hasMap) {
    const elsewhereInWorld = Object.entries(content.rooms).some(
      ([id, r]) =>
        id !== state.room &&
        r.world === room.world &&
        roomHasMatch(content, state, r, goalIds, wantedItems, knowledgeIds),
    );
    if (elsewhereInWorld) return { kind: 'map' };
  }

  // 7. Gentle fallback: Town Map if carried, else a present exit out of the room.
  if (hasMap) return { kind: 'map' };
  const exit = room.hotspots.find((h) => isPresentIn(content, state, h) && isExitHotspot(h));
  if (exit) return { kind: 'hotspot', id: exit.id };
  return undefined;
}
