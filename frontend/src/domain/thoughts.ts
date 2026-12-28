import { allHold } from './conditions';
import {
  type Act,
  type ActId,
  asksOneQuestion,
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
import { eachEffect } from './effects';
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

/** Result of picking the next hint: the closest unblocked goal and what to blink for it. */
export interface NextHint {
  readonly goal: Goal;
  readonly target?: HintTarget;
  /** True when an unblocked actionable step exists for this goal right now. */
  readonly actionable: boolean;
}

/**
 * The goal to work on now (progress spec, "Folding the goals panel"): the first shown goal still
 * to reach in the act's order, with none still to reach under it.
 */
export function goalToWorkOn(act: Act, shown: Shown): Goal | undefined {
  return openLeafGoals(act, shown)[0];
}

/** Every shown, unreached leaf goal of `act`, in the act's order; one question put to several characters counts as one goal. */
export function openLeafGoals(act: Act, shown: Shown): Goal[] {
  const out: Goal[] = [];
  const walk = (from: readonly Goal[], above: readonly Goal[]): void => {
    for (const goal of from) {
      if (!isGoalShown(shown, { goal, above }) || shown.goals.includes(goal.id)) continue;
      const before = out.length;
      if (!asksOneQuestion(goal)) walk(goal.goals ?? [], [...above, goal]);
      if (out.length === before) out.push(goal);
    }
  };
  walk(act.goals, []);
  return out;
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
  eachEffect(effects, '', (effect) => out.push(effect));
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
 * The cat's thought about the closest unblocked goal to work on now, the `n`th (from 0) since he
 * last did anything: one of THOUGHTS in turn, with the goal's name in it. Undefined with no goal
 * to work on.
 */
export function thoughtOf(
  content: Content,
  state: Shown &
    Partial<
      Pick<
        GameState,
        'room' | 'at' | 'inventory' | 'flags' | 'stats' | 'known' | 'met' | 'band' | 'visited' | 'pastGoals' | 'worn' | 'journey' | 'weekSeed'
      >
    >,
  n: number,
): string | undefined {
  const act = content.acts.find((a) => a.id === state.act);
  if (!act) return undefined;
  const full = state.room !== undefined && state.inventory !== undefined && state.flags !== undefined;
  const hint = full ? nextHintOf(content, state as GameState) : undefined;
  const goal = hint?.goal ?? goalToWorkOn(act, state);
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

/**
 * First matching interaction per `(verb, item)` for `h` — mirrors the engine's dispatch rules so
 * shadowed interactions (e.g., stove cooking while an ingredient is missing) count as blocked.
 */
function firstEnabledInteractions(content: Content, state: GameState, h: Hotspot): Interaction[] {
  const seen = new Set<string>();
  const out: Interaction[] = [];
  for (const inter of h.interactions) {
    if (inter.verb === 'use') {
      if (!inter.item || !state.inventory.carried.includes(inter.item)) continue;
    }
    const key = inter.verb === 'use' ? `use:${inter.item}` : inter.verb;
    if (seen.has(key)) continue;
    if (!allHold(content, state, inter.when)) continue;
    seen.add(key);
    out.push(inter);
  }
  return out;
}

function isExitHotspot(h: Hotspot): boolean {
  return h.verb === 'go' || Boolean(h.door);
}

function effectsSetFlag(effects: readonly Effect[], flag: string): boolean {
  const flat: Effect[] = [];
  collectEffects(effects, flat);
  return flat.some((e) => 'set' in e && e.set === flag && e.to === true);
}

/**
 * What starting `conversation` can come to as things stand: the effects of its action nodes, and the
 * improvisations it opens as `talk`s, down every option and branch whose conditions hold now.
 */
function conversationEffects(content: Content, state: GameState, conversation: string, at?: string): Effect[] {
  const out: Effect[] = [];
  const seen = new Set<string>();
  const visit = (id: string, from: string | undefined): void => {
    const graph = Object.hasOwn(content.conversations, id) ? content.conversations[id] : undefined;
    if (!graph) return;
    const queue: (string | null)[] = [from ?? graph.entry];
    while (queue.length > 0) {
      const nodeId = queue.shift();
      if (nodeId == null || seen.has(`${id}/${nodeId}`) || !Object.hasOwn(graph.nodes, nodeId)) continue;
      seen.add(`${id}/${nodeId}`);
      const node = graph.nodes[nodeId]!;
      if (node.type === 'choice') queue.push(...node.options.filter((o) => allHold(content, state, o.when)).map((o) => o.next));
      else if (node.type === 'branch') queue.push(allHold(content, state, node.if) ? node.then : node.else);
      else if (node.type === 'improv') out.push({ talk: graph.character });
      else {
        if (node.type === 'action') {
          for (const effect of node.effects) {
            out.push(effect);
            if ('converse' in effect) visit(effect.converse, effect.at);
          }
        }
        queue.push(node.next);
      }
    }
  };
  visit(conversation, at);
  return out;
}

/** Whether `effects` give what one of `knowledgeIds` would tell, not known yet: the item itself, or a flag it sets that isn't set. */
function effectsTellAny(content: Content, state: GameState, effects: readonly Effect[], knowledgeIds: ReadonlySet<string>): boolean {
  return [...knowledgeIds].some((id) => {
    if ((state.known ?? []).includes(id)) return false;
    const told: Effect[] = [];
    collectEffects(content.knowledge[id]?.effects ?? [], told);
    return (
      effects.some((e) => 'learn' in e && e.learn === id) ||
      told.some((e) => 'set' in e && e.to === true && !state.flags[e.set] && effectsSetFlag(effects, e.set))
    );
  });
}

function hotspotMatches(
  content: Content,
  state: GameState,
  h: Hotspot,
  goalIds: ReadonlySet<string>,
  wantedItems: ReadonlySet<string>,
  knowledgeIds: ReadonlySet<string>,
  includePickups: boolean,
  unlockFlags?: ReadonlySet<string>,
): boolean {
  if (!isPresentIn(content, state, h) || isExitHotspot(h)) return false;
  for (const inter of firstEnabledInteractions(content, state, h)) {
    // A written conversation counts by what it can come to now, not only by the interaction's own effects.
    const chat = inter.effects.flatMap((e) => ('converse' in e ? conversationEffects(content, state, e.converse, e.at) : []));
    const effects = [...inter.effects, ...chat];
    if (effectsAdvanceGoal(effects, goalIds)) return true;
    if (includePickups && effectsGiveAny(effects, wantedItems)) return true;
    if (!includePickups && effectsTellAny(content, state, chat, knowledgeIds)) return true;
    if (unlockFlags && unlockFlags.size > 0) {
      for (const flag of unlockFlags) {
        if (effectsSetFlag(effects, flag)) return true;
      }
    }
    for (const ef of effects) {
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

/**
 * Flags currently false that hide a hotspot in `room` whose first enabled interaction would
 * advance `goalIds` or yield `wantedItems` once revealed (e.g., `pantry-open`, `stall-door-open`).
 */
function roomUnlockFlags(
  content: Content,
  state: GameState,
  room: Room,
  goalIds: ReadonlySet<string>,
  wantedItems: ReadonlySet<string>,
  knowledgeIds: ReadonlySet<string>,
  includePickups: boolean,
): Set<string> {
  const flags = new Set<string>();
  for (const h of room.hotspots) {
    if (isPresentIn(content, state, h) || isExitHotspot(h) || !h.presentWhen) continue;
    const missingFlags: string[] = [];
    for (const c of h.presentWhen) {
      if ('flag' in c && !state.flags[c.flag]) missingFlags.push(c.flag);
    }
    if (missingFlags.length !== 1) continue;
    const flag = missingFlags[0]!;
    const sim: GameState = { ...state, flags: { ...state.flags, [flag]: true } };
    if (hotspotMatches(content, sim, h, goalIds, wantedItems, knowledgeIds, includePickups)) {
      flags.add(flag);
    }
  }
  return flags;
}

function hotspotPoint(h: Hotspot): { x: number; y: number } | undefined {
  if (h.walkTo) return h.walkTo;
  if (typeof h.target === 'object' && 'at' in h.target && h.target.at) return h.target.at;
  return undefined;
}

function distanceToHotspot(state: GameState, h: Hotspot): number {
  const pt = hotspotPoint(h);
  if (!pt || !state.at) return 100;
  return Math.hypot(pt.x - state.at.x, pt.y - state.at.y);
}

function closestMatchingHotspot(
  content: Content,
  state: GameState,
  room: Room,
  goalIds: ReadonlySet<string>,
  wantedItems: ReadonlySet<string>,
  knowledgeIds: ReadonlySet<string>,
  includePickups: boolean,
): { hotspot: Hotspot; dist: number } | undefined {
  const unlockFlags = roomUnlockFlags(content, state, room, goalIds, wantedItems, knowledgeIds, includePickups);
  let best: { hotspot: Hotspot; dist: number } | undefined;
  for (const h of room.hotspots) {
    if (!hotspotMatches(content, state, h, goalIds, wantedItems, knowledgeIds, includePickups, unlockFlags)) continue;
    const dist = distanceToHotspot(state, h);
    if (!best || dist < best.dist - 0.01) best = { hotspot: h, dist };
  }
  return best;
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
    closestMatchingHotspot(content, state, room, goalIds, wantedItems, knowledgeIds, false) !== undefined ||
    closestMatchingHotspot(content, state, room, goalIds, wantedItems, knowledgeIds, true) !== undefined
  );
}

function doorTargetRoom(content: Content, state: GameState, h: Hotspot): string | undefined {
  for (const inter of firstEnabledInteractions(content, state, h)) {
    if (inter.verb !== 'go') continue;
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
 * BFS shortest room hops from `state.room` across enabled exits (plus Town Map destinations whose
 * map hotspots are currently present when the player carries `map`). Tracks the first exit taken.
 */
function reachableInWorld(
  content: Content,
  state: GameState,
  startRoom: string,
): Map<string, { hops: number; viaMap: boolean; firstDoor?: string }> {
  const result = new Map<string, { hops: number; viaMap: boolean; firstDoor?: string }>();
  const world = content.rooms[startRoom]?.world;
  if (!world) return result;
  result.set(startRoom, { hops: 0, viaMap: false });
  const queue: string[] = [startRoom];
  const hasMap = state.inventory.carried.includes('map');

  // Direct door BFS first.
  while (queue.length > 0) {
    const id = queue.shift()!;
    const cur = result.get(id)!;
    const room = content.rooms[id];
    if (!room) continue;
    for (const h of room.hotspots) {
      if (!isPresentIn(content, state, h) || !isExitHotspot(h)) continue;
      const destId = doorTargetRoom(content, state, h);
      if (!destId || destId === 'map' || result.has(destId)) continue;
      if (content.rooms[destId]?.world !== world) continue;
      result.set(destId, {
        hops: cur.hops + 1,
        viaMap: false,
        firstDoor: cur.firstDoor ?? h.id,
      });
      queue.push(destId);
    }
  }

  // Rooms reachable via the Town Map (only destinations whose map hotspot is currently present).
  if (hasMap && content.rooms.map) {
    const mapSeeds: string[] = [];
    for (const h of content.rooms.map.hotspots) {
      if (!isPresentIn(content, state, h)) continue;
      const destId = doorTargetRoom(content, state, h);
      if (!destId || content.rooms[destId]?.world !== world) continue;
      if (!result.has(destId)) {
        result.set(destId, { hops: 2, viaMap: true });
        mapSeeds.push(destId);
      }
    }
    while (mapSeeds.length > 0) {
      const id = mapSeeds.shift()!;
      const cur = result.get(id)!;
      const room = content.rooms[id];
      if (!room) continue;
      for (const h of room.hotspots) {
        if (!isPresentIn(content, state, h) || !isExitHotspot(h)) continue;
        const destId = doorTargetRoom(content, state, h);
        if (!destId || destId === 'map' || result.has(destId)) continue;
        if (content.rooms[destId]?.world !== world) continue;
        result.set(destId, { hops: cur.hops + 1, viaMap: true });
        mapSeeds.push(destId);
      }
    }
  }
  return result;
}

interface Candidate {
  goal: Goal;
  tier: number;
  dist: number;
  order: number;
  target: HintTarget;
}

function evaluateGoalCandidate(
  content: Content,
  state: GameState,
  room: Room,
  goal: Goal,
  order: number,
  reachable: Map<string, { hops: number; viaMap: boolean; firstDoor?: string }>,
): Candidate | null {
  // Opening coach-station beat: right after learning about The Three Crows, get the free map.
  if (goal.id === 'reach-crows' && !state.inventory.carried.includes('map')) {
    const stand = mapPickupHotspot(content, state, room);
    if (stand) return { goal, tier: 0, dist: 0, order, target: { kind: 'hotspot', id: stand.id } };
  }

  const goalIds = new Set<string>();
  const askable = asksOneQuestion(goal)
    ? (goal.goals ?? []).filter((child) => state.addedGoals.includes(child.id) && !state.goals.includes(child.id))
    : [];
  if (askable.length > 0) {
    // One question put to several characters: only those the player has been told to ask, and hasn't yet.
    goalIds.add(goal.id);
    for (const child of askable) goalIds.add(child.id);
  } else collectGoalIds(goal, goalIds);
  const { ids: knowledgeIds, questionIds } = knowledgeAnswersGoal(content, goalIds);
  const wantedItems = wantedItemsForGoal(content, state, goalIds, questionIds);

  // Tier 0: Direct actionable hotspot in the current room advancing the goal.
  const directHere = closestMatchingHotspot(content, state, room, goalIds, wantedItems, knowledgeIds, false);
  if (directHere) {
    return { goal, tier: 0, dist: directHere.dist, order, target: { kind: 'hotspot', id: directHere.hotspot.id } };
  }

  // Tier 0 (bag): Carried bag item whose onUse or combine directly advances the goal or yields a wanted item.
  for (const itemId of state.inventory.carried) {
    const def = content.items[itemId];
    if (!def) continue;
    const onUseHelps = (def.onUse ?? []).some(
      (r) =>
        allHold(content, state, r.when, room.world) &&
        (effectsAdvanceGoal(r.effects, goalIds) || effectsGiveAny(r.effects, wantedItems)),
    );
    if (onUseHelps) return { goal, tier: 0, dist: 0.5, order, target: { kind: 'bag', item: itemId } };
    const combineHelps = (def.uses ?? []).some(
      (u) =>
        state.inventory.carried.includes(u.item) &&
        allHold(content, state, u.when, room.world) &&
        (effectsAdvanceGoal(u.effects, goalIds) || effectsGiveAny(u.effects, wantedItems)),
    );
    if (combineHelps) return { goal, tier: 0, dist: 0.5, order, target: { kind: 'bag', item: itemId } };
  }

  // Tier 1: Enabled item pickup in the current room needed for the goal.
  const pickupHere = closestMatchingHotspot(content, state, room, goalIds, wantedItems, knowledgeIds, true);
  if (pickupHere) {
    return { goal, tier: 1, dist: pickupHere.dist, order, target: { kind: 'hotspot', id: pickupHere.hotspot.id } };
  }

  // Tier 2: Direct exit in this room leading into an adjacent room with an unblocked action.
  let bestDoor: { id: string; dist: number } | undefined;
  for (const h of room.hotspots) {
    if (!isPresentIn(content, state, h) || !isExitHotspot(h)) continue;
    const destId = doorTargetRoom(content, state, h);
    if (!destId || destId === state.room || destId === 'map') continue;
    const dest = content.rooms[destId];
    if (dest && roomHasMatch(content, state, dest, goalIds, wantedItems, knowledgeIds)) {
      const dist = distanceToHotspot(state, h);
      if (!bestDoor || dist < bestDoor.dist - 0.01) bestDoor = { id: h.id, dist };
    }
  }
  if (bestDoor) {
    return { goal, tier: 2, dist: bestDoor.dist, order, target: { kind: 'hotspot', id: bestDoor.id } };
  }

  // Tier 3: Reachable room in the same world (via Town Map or multi-hop doors), closest hops first.
  const hasMap = state.inventory.carried.includes('map');
  let bestRemote: { hops: number; target: HintTarget } | undefined;
  for (const [id, info] of reachable) {
    if (id === state.room) continue;
    const dest = content.rooms[id];
    if (!dest || !roomHasMatch(content, state, dest, goalIds, wantedItems, knowledgeIds)) continue;
    const target: HintTarget = hasMap
      ? { kind: 'map' }
      : info.firstDoor
        ? { kind: 'hotspot', id: info.firstDoor }
        : { kind: 'map' };
    if (!bestRemote || info.hops < bestRemote.hops) bestRemote = { hops: info.hops, target };
  }
  if (bestRemote) {
    return { goal, tier: 3, dist: bestRemote.hops, order, target: bestRemote.target };
  }

  // Tier 4: Another unlocked world (Dream / Online) whose rooms hold an unblocked action.
  for (const world of content.worlds) {
    if (world.id === room.world || !isWorldUnlocked(content, state, world.id)) continue;
    const worldHasTarget = Object.values(content.rooms).some(
      (r) => r.world === world.id && roomHasMatch(content, state, r, goalIds, wantedItems, knowledgeIds),
    );
    if (worldHasTarget) {
      return { goal, tier: 4, dist: 0, order, target: { kind: 'world', id: world.id } };
    }
  }

  return null;
}

/**
 * Picks the closest unblocked next hint across all currently open leaf goals:
 * prefers an unblocked step in the current room (closest physically) → 1 door away →
 * reachable room in this world (fewest hops / Town Map) → another unlocked world,
 * skipping any goal currently blocked by missing prerequisites.
 */
export function nextHintOf(content: Content, state: GameState): NextHint | undefined {
  const act = content.acts.find((a) => a.id === state.act);
  if (!act) return undefined;
  const open = openLeafGoals(act, state);
  if (open.length === 0) return undefined;

  const room = content.rooms[state.room];
  if (!room) return { goal: open[0]!, actionable: false };

  const reachable = reachableInWorld(content, state, state.room);
  const candidates: Candidate[] = [];
  for (let i = 0; i < open.length; i++) {
    const c = evaluateGoalCandidate(content, state, room, open[i]!, i, reachable);
    if (c) candidates.push(c);
  }

  // Also check if any NPC in the current room answers a currently open question (e.g. Beet Cop
  // marking The Three Crows on the map after picking it up in coach-station).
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
    const answererHere = closestMatchingHotspot(content, state, room, new Set(), new Set(), openKnowledgeIds, false);
    if (answererHere) {
      candidates.push({
        goal: open[0]!,
        tier: 1.5,
        dist: answererHere.dist,
        order: open.length,
        target: { kind: 'hotspot', id: answererHere.hotspot.id },
      });
    }
  }

  if (candidates.length > 0) {
    candidates.sort((a, b) => a.tier - b.tier || a.dist - b.dist || a.order - b.order);
    const best = candidates[0]!;
    return { goal: best.goal, target: best.target, actionable: true };
  }

  // Fallback when every open leaf goal appears blocked: gentle nudge to Town Map or room exit.
  const hasMap = state.inventory.carried.includes('map');
  if (hasMap) return { goal: open[0]!, target: { kind: 'map' }, actionable: false };
  const exit = room.hotspots.find((h) => isPresentIn(content, state, h) && isExitHotspot(h));
  if (exit) return { goal: open[0]!, target: { kind: 'hotspot', id: exit.id }, actionable: false };
  return { goal: open[0]!, actionable: false };
}

/**
 * Picks the single most helpful thing to blink for the closest unblocked open goal:
 * an actionable hotspot in the current room, a bag item, a door into the target room,
 * another unlocked world (e.g. Dream / Online), or the Town Map.
 */
export function hintTargetOf(content: Content, state: GameState): HintTarget | undefined {
  return nextHintOf(content, state)?.target;
}
