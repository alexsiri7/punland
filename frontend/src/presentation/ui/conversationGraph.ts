import {
  allHold,
  type CharacterId,
  type ChoiceOption,
  type Condition,
  type Content,
  type Conversation,
  type DialogueNode,
  type Effect,
  type GameState,
  type Gesture,
  type Mood,
  type NodeNext,
} from '../../domain';

/** A visual card in the graph editor, grouping consecutive linear `line`/`action` nodes (and an optional trailing `choice`). */
export interface BeatCard {
  readonly id: string;
  readonly nodeIds: readonly string[];
  readonly kind: 'beat' | 'choice' | 'branch';
  readonly inCount: number;
  readonly isEntry: boolean;
  readonly col: number;
  x: number;
  y: number;
}

export interface GraphEdge {
  readonly id: string;
  readonly fromCard: string;
  readonly fromPort: string;
  readonly toCard: string;
  readonly isLoop: boolean;
  readonly active: boolean;
  readonly played: boolean;
}

/** Deep-clones a `Conversation` so edits in the graph editor never mutate live content until saved. */
export function cloneConversation(conv: Conversation): Conversation {
  return structuredClone(conv);
}

/** Serializes a `Conversation` into Annie's `PUT /game/objects/conversation/{id}` shape (nodes as an array). */
export function serializeConversationForAnnie(conv: Conversation): Record<string, unknown> {
  return {
    id: conv.id,
    character: conv.character,
    entry: conv.entry,
    ...(conv.play !== undefined && { play: conv.play }),
    nodes: Object.values(conv.nodes),
  };
}

/** Generates a unique node id in `conv` starting from `prefix`. */
export function nextNodeId(conv: Conversation, prefix: string): string {
  const base = prefix.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'node';
  if (!Object.hasOwn(conv.nodes, base)) return base;
  let i = 2;
  while (Object.hasOwn(conv.nodes, `${base}-${i}`)) i += 1;
  return `${base}-${i}`;
}

function mutableNodes(conv: Conversation): Record<string, DialogueNode> {
  return conv.nodes as Record<string, DialogueNode>;
}

/** Updates the text of a `line` node. */
export function updateLineText(conv: Conversation, nodeId: string, text: string): void {
  const node = mutableNodes(conv)[nodeId];
  if (node?.type === 'line') node.text = text;
}

/** Reads the `Effect[]` attached to an `action` node, or to a `line` node's immediately-following `action` node. */
export function getNodeEffects(conv: Conversation, nodeId: string): Effect[] {
  const nodes = mutableNodes(conv);
  const node = nodes[nodeId];
  if (!node) return [];
  if (node.type === 'action') return [...node.effects];
  if (node.type === 'line' && node.next !== null) {
    const next = nodes[node.next];
    if (next?.type === 'action') return [...next.effects];
  }
  return [];
}

/**
 * Sets the `Effect[]` for an `action` node or for a `line` node (splicing in a following `action` node
 * if needed, or removing an emptied following `action` node).
 */
export function setNodeEffects(conv: Conversation, nodeId: string, effects: Effect[]): void {
  const nodes = mutableNodes(conv);
  const node = nodes[nodeId];
  if (!node) return;
  if (node.type === 'action') {
    node.effects = [...effects];
    return;
  }
  if (node.type === 'line') {
    const next = node.next !== null ? nodes[node.next] : undefined;
    if (next?.type === 'action') {
      if (effects.length === 0) {
        deleteNode(conv, next.id);
      } else {
        next.effects = [...effects];
      }
    } else if (effects.length > 0) {
      const actId = nextNodeId(conv, `${nodeId}-fx`);
      nodes[actId] = { id: actId, type: 'action', effects: [...effects], next: node.next };
      node.next = actId;
    }
  }
}

/**
 * Renames a node's id throughout `conv` (its own `id`, `conv.entry`, and every `next`/`then`/`else`/option target).
 * Returns the sanitized new id on success, or null if empty, unchanged, or already taken.
 */
export function renameNodeId(conv: Conversation, oldId: string, rawNewId: string): string | null {
  const nodes = mutableNodes(conv);
  const existing = nodes[oldId];
  if (!existing) return null;
  const newId = rawNewId.trim().toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-+|-+$/g, '');
  if (!newId || newId === oldId || Object.hasOwn(nodes, newId)) return null;

  // Rebuild nodes preserving insertion order so the card stays in place.
  const rebuilt: Record<string, DialogueNode> = {};
  for (const [key, node] of Object.entries(nodes)) {
    if (key === oldId) {
      rebuilt[newId] = { ...node, id: newId };
    } else {
      rebuilt[key] = node;
    }
  }
  for (const key of Object.keys(nodes)) delete nodes[key];
  Object.assign(nodes, rebuilt);

  if (conv.entry === oldId) conv.entry = newId;
  for (const node of Object.values(nodes)) {
    if (node.type === 'line' || node.type === 'action') {
      if (node.next === oldId) node.next = newId;
    } else if (node.type === 'branch') {
      if (node.then === oldId) node.then = newId;
      if (node.else === oldId) node.else = newId;
    } else if (node.type === 'choice') {
      for (const opt of node.options) {
        if (opt.next === oldId) opt.next = newId;
      }
    }
  }
  return newId;
}

/** Toggles a `line` node's speaker between `'player'` and `conv.character`. */
export function toggleLineSpeaker(conv: Conversation, nodeId: string): void {
  const node = mutableNodes(conv)[nodeId];
  if (node?.type === 'line') {
    node.speaker = node.speaker === 'player' ? conv.character : 'player';
  }
}

/** Sets a `line` node's speaker to `'player'` or any character id (for multi-character conversations). */
export function setLineSpeaker(conv: Conversation, nodeId: string, speaker: CharacterId | 'player'): void {
  const node = mutableNodes(conv)[nodeId];
  if (node?.type === 'line') node.speaker = speaker;
}

/** Sets or clears a `line` node's `gesture` and/or `mood` animation. */
export function setLineAnimation(
  conv: Conversation,
  nodeId: string,
  patch: { gesture?: Gesture | null; mood?: Mood | null },
): void {
  const node = mutableNodes(conv)[nodeId];
  if (node?.type !== 'line') return;
  if (patch.gesture !== undefined) {
    if (patch.gesture === null) delete node.gesture;
    else node.gesture = patch.gesture;
  }
  if (patch.mood !== undefined) {
    if (patch.mood === null) delete node.mood;
    else node.mood = patch.mood;
  }
}

/** Inserts a new `line` node immediately after `afterNodeId`, preserving its outgoing `next`. */
export function addLineAfter(
  conv: Conversation,
  afterNodeId: string,
  speaker: CharacterId | 'player',
  text = '',
): string | null {
  const nodes = mutableNodes(conv);
  const prev = nodes[afterNodeId];
  if (!prev || (prev.type !== 'line' && prev.type !== 'action')) return null;
  const id = nextNodeId(conv, `${afterNodeId}-line`);
  nodes[id] = { id, type: 'line', speaker, text, next: prev.next };
  prev.next = id;
  return id;
}

/**
 * Reorders a linear `line`/`action` node within a Beat-Card by moving `fromNodeId` before or after `toNodeId`.
 * Re-links `next` pointers cleanly and updates `conv.entry` + incoming references if the card's head node changes.
 * Returns the card's (possibly new) head node ID, or null if no change was made.
 */
export function reorderCardLine(
  conv: Conversation,
  cardNodeIds: readonly string[],
  fromNodeId: string,
  toNodeId: string,
  position: 'before' | 'after' = 'before',
): string | null {
  if (fromNodeId === toNodeId) return null;
  const nodes = mutableNodes(conv);
  const chain: string[] = [];
  for (const nid of cardNodeIds) {
    const n = nodes[nid];
    if (!n || (n.type !== 'line' && n.type !== 'action')) break;
    chain.push(nid);
  }
  const fromIdx = chain.indexOf(fromNodeId);
  const toIdx = chain.indexOf(toNodeId);
  if (fromIdx < 0 || toIdx < 0) return null;

  const oldHead = chain[0]!;
  const tailNode = nodes[chain.at(-1)!] as Extract<DialogueNode, { type: 'line' | 'action' }>;
  const tailNext = tailNode.next;

  const reordered = [...chain];
  const [moved] = reordered.splice(fromIdx, 1);
  let insertAt = reordered.indexOf(toNodeId);
  if (position === 'after') insertAt += 1;
  reordered.splice(insertAt, 0, moved!);

  if (reordered.every((id, i) => id === chain[i])) return null;

  const newHead = reordered[0]!;
  const inChain = new Set(reordered);

  for (let i = 0; i < reordered.length; i++) {
    const n = nodes[reordered[i]!] as Extract<DialogueNode, { type: 'line' | 'action' }>;
    n.next = i + 1 < reordered.length ? reordered[i + 1]! : tailNext === oldHead ? newHead : tailNext;
  }

  if (newHead !== oldHead) {
    if (conv.entry === oldHead) conv.entry = newHead;
    for (const node of Object.values(nodes)) {
      if (inChain.has(node.id)) continue;
      if (node.type === 'line' || node.type === 'action') {
        if (node.next === oldHead) node.next = newHead;
      } else if (node.type === 'branch') {
        if (node.then === oldHead) node.then = newHead;
        if (node.else === oldHead) node.else = newHead;
      } else if (node.type === 'choice') {
        for (const opt of node.options) {
          if (opt.next === oldHead) opt.next = newHead;
        }
      }
    }
  }
  return newHead;
}

/** Deletes a node and re-links references to its `next` (or `null` for `choice`/`branch`). */
export function deleteNode(conv: Conversation, nodeId: string): boolean {
  const nodes = mutableNodes(conv);
  const target = nodes[nodeId];
  if (!target || Object.keys(nodes).length <= 1) return false;
  const replacement: NodeNext = target.type === 'line' || target.type === 'action' ? target.next : null;
  if (conv.entry === nodeId) {
    if (replacement === null) return false;
    conv.entry = replacement;
  }
  delete nodes[nodeId];
  for (const node of Object.values(nodes)) {
    if (node.type === 'line' || node.type === 'action') {
      if (node.next === nodeId) node.next = replacement;
    } else if (node.type === 'branch') {
      if (node.then === nodeId) node.then = replacement;
      if (node.else === nodeId) node.else = replacement;
    } else if (node.type === 'choice') {
      for (const opt of node.options) {
        if (opt.next === nodeId) opt.next = replacement;
      }
    }
  }
  return true;
}

/** Deletes all nodes belonging to a Beat-Card, re-linking incoming edges to the card's outgoing `next` (or `null`). */
export function deleteCard(conv: Conversation, nodeIds: readonly string[]): boolean {
  const nodes = mutableNodes(conv);
  const toDelete = new Set(nodeIds.filter((id) => Object.hasOwn(nodes, id)));
  if (toDelete.size === 0 || toDelete.size >= Object.keys(nodes).length) return false;
  const last = nodes[nodeIds.at(-1)!];
  const rawNext: NodeNext = last && (last.type === 'line' || last.type === 'action') ? last.next : null;
  const replacement: NodeNext = rawNext !== null && !toDelete.has(rawNext) ? rawNext : null;
  if (toDelete.has(conv.entry)) {
    const fallback = replacement ?? Object.keys(nodes).find((id) => !toDelete.has(id)) ?? null;
    if (fallback === null) return false;
    conv.entry = fallback;
  }
  for (const id of toDelete) delete nodes[id];
  for (const node of Object.values(nodes)) {
    if (node.type === 'line' || node.type === 'action') {
      if (node.next !== null && toDelete.has(node.next)) node.next = replacement;
    } else if (node.type === 'branch') {
      if (node.then !== null && toDelete.has(node.then)) node.then = replacement;
      if (node.else !== null && toDelete.has(node.else)) node.else = replacement;
    } else if (node.type === 'choice') {
      for (const opt of node.options) {
        if (opt.next !== null && toDelete.has(opt.next)) opt.next = replacement;
      }
    }
  }
  return true;
}

/** Adds a new choice option to `choiceNodeId`. When `target === '__new__'`, creates a new reply `line` node looping back to `choiceNodeId`. */
export function addChoiceOption(
  conv: Conversation,
  choiceNodeId: string,
  text: string,
  target: NodeNext | '__new__' = '__new__',
): { optionIndex: number; createdNodeId?: string } | null {
  const nodes = mutableNodes(conv);
  const node = nodes[choiceNodeId];
  if (node?.type !== 'choice') return null;
  let next: NodeNext = target === '__new__' ? null : target;
  let createdNodeId: string | undefined;
  if (target === '__new__') {
    createdNodeId = nextNodeId(conv, `${choiceNodeId}-reply`);
    nodes[createdNodeId] = {
      id: createdNodeId,
      type: 'line',
      speaker: conv.character,
      text: '...',
      next: choiceNodeId,
    };
    next = createdNodeId;
  }
  const option: ChoiceOption = { text, next };
  // Insert before a trailing Leave (`next: null`) option when present so Leave stays last.
  const leaveAt = node.options.findIndex((o, i) => i === node.options.length - 1 && o.next === null);
  const insertAt = leaveAt >= 0 ? leaveAt : node.options.length;
  node.options.splice(insertAt, 0, option);
  return { optionIndex: insertAt, ...(createdNodeId ? { createdNodeId } : {}) };
}

/** Deletes an option from a `choice` node (refuses to delete the last remaining option to keep the conversation valid). */
export function deleteChoiceOption(conv: Conversation, choiceNodeId: string, optionIndex: number): boolean {
  const node = mutableNodes(conv)[choiceNodeId];
  if (node?.type !== 'choice' || node.options.length <= 1 || optionIndex < 0 || optionIndex >= node.options.length) {
    return false;
  }
  node.options.splice(optionIndex, 1);
  return true;
}

/** Updates a choice option's text, target, conditions, or ask-once flag. */
export function updateChoiceOption(
  conv: Conversation,
  choiceNodeId: string,
  optionIndex: number,
  patch: { text?: string; next?: NodeNext; when?: Condition[]; once?: boolean },
): boolean {
  const node = mutableNodes(conv)[choiceNodeId];
  if (node?.type !== 'choice') return false;
  const opt = node.options[optionIndex];
  if (!opt) return false;
  if (patch.text !== undefined) opt.text = patch.text;
  if (patch.next !== undefined) opt.next = patch.next;
  if (patch.when !== undefined) {
    if (patch.when.length === 0) delete opt.when;
    else opt.when = patch.when;
  }
  if (patch.once !== undefined) {
    if (patch.once) opt.once = true;
    else delete opt.once;
  }
  return true;
}

/** Adds a standalone new card node (`line`, `choice`, `branch`, or `action`) to `conv`. */
export function addNewCard(conv: Conversation, kind: 'line' | 'choice' | 'branch' | 'action'): string {
  const nodes = mutableNodes(conv);
  const id = nextNodeId(conv, kind);
  switch (kind) {
    case 'line':
      nodes[id] = { id, type: 'line', speaker: conv.character, text: 'New line...', next: conv.entry };
      break;
    case 'choice':
      nodes[id] = {
        id,
        type: 'choice',
        options: [
          { text: 'New option...', next: conv.entry },
          { text: "I'll leave you to it.", next: null },
        ],
      };
      break;
    case 'branch':
      nodes[id] = { id, type: 'branch', if: [], then: conv.entry, else: null };
      break;
    case 'action':
      nodes[id] = { id, type: 'action', effects: [] as Effect[], next: conv.entry };
      break;
  }
  return id;
}

/** Computes incoming edge counts for every node id in `conv`. */
function incomingCounts(conv: Conversation): Map<string, number> {
  const counts = new Map<string, number>();
  for (const id of Object.keys(conv.nodes)) counts.set(id, 0);
  const bump = (to: NodeNext) => {
    if (to !== null && counts.has(to)) counts.set(to, counts.get(to)! + 1);
  };
  for (const node of Object.values(conv.nodes)) {
    if (node.type === 'line' || node.type === 'action') bump(node.next);
    else if (node.type === 'branch') {
      bump(node.then);
      bump(node.else);
    } else if (node.type === 'choice') {
      for (const opt of node.options) bump(opt.next);
    }
  }
  return counts;
}

export interface GraphBuildOptions {
  /** When true, only show cards reachable from the current/simulated state (plus played & pinned nodes). */
  readonly reachableOnly?: boolean;
  /** Node IDs explicitly kept visible even if not yet wired from the entry (e.g. freshly created cards). */
  readonly pinnedNodes?: ReadonlySet<string>;
}

/**
 * Computes the set of node IDs reachable in `conv` under `state`:
 * - Resolves leading stage-routing `branch` chains directly to the active stage entry (hiding inactive stages).
 * - Follows only the true/false arm of `branch` nodes and only `choice` options whose `when` holds.
 * - Always keeps nodes matching `playedTexts` (e.g. cutscene entry points like `star-are-you-sure`) and `pinnedNodes`.
 */
export function reachableNodeIds(
  conv: Conversation,
  content: Content,
  state: GameState,
  playedTexts: ReadonlySet<string> = new Set(),
  pinnedNodes: ReadonlySet<string> = new Set(),
): Set<string> {
  const reachable = new Set<string>();
  const queue: string[] = [];
  const enqueue = (id: NodeNext) => {
    if (id !== null && Object.hasOwn(conv.nodes, id) && !reachable.has(id)) {
      reachable.add(id);
      queue.push(id);
    }
  };

  // Resolve leading branch chain from `conv.entry` straight to the active stage's first real node.
  let entryNode: NodeNext = conv.entry;
  const seenBranches = new Set<string>();
  while (entryNode !== null && Object.hasOwn(conv.nodes, entryNode) && !seenBranches.has(entryNode)) {
    const n: DialogueNode = conv.nodes[entryNode]!;
    if (n.type !== 'branch') break;
    seenBranches.add(entryNode);
    entryNode = allHold(content, state, n.if) ? n.then : n.else;
  }
  enqueue(entryNode);

  // Also seed any node that just played (e.g. `star-are-you-sure` entered via `converse: { at }`) and pinned nodes.
  for (const node of Object.values(conv.nodes)) {
    if (node.type === 'line' && playedTexts.has(node.text)) enqueue(node.id);
    else if (node.type === 'choice' && node.options.some((o) => playedTexts.has(o.text))) enqueue(node.id);
  }
  for (const pid of pinnedNodes) enqueue(pid);

  while (queue.length > 0) {
    const cur = queue.shift()!;
    const node = conv.nodes[cur];
    if (!node) continue;
    if (node.type === 'line' || node.type === 'action') {
      enqueue(node.next);
    } else if (node.type === 'branch') {
      enqueue(allHold(content, state, node.if) ? node.then : node.else);
    } else if (node.type === 'choice') {
      for (const opt of node.options) {
        if (allHold(content, state, opt.when) || playedTexts.has(opt.text)) {
          enqueue(opt.next);
        }
      }
    }
  }
  return reachable;
}

/**
 * Groups consecutive linear `line`/`action` nodes (and an optional single-entry trailing `choice`)
 * into Beat-Cards, then computes a clean left-to-right column layout and typed edges.
 */
export function buildConversationGraph(
  conv: Conversation,
  content: Content,
  state: GameState,
  playedTexts: ReadonlySet<string> = new Set(),
  expandedCards: ReadonlySet<string> = new Set(),
  buildOptions: GraphBuildOptions = {},
): { cards: BeatCard[]; edges: GraphEdge[]; cardOfNode: Map<string, string>; totalCards: number } {
  const inCounts = incomingCounts(conv);
  const allIds = Object.keys(conv.nodes);
  // Secondary entries: nodes with 0 incoming edges (like `star-are-you-sure` entered via `converse: { at }`).
  const roots = [conv.entry, ...allIds.filter((id) => id !== conv.entry && (inCounts.get(id) ?? 0) === 0)];

  // Determine which nodes start a new card: roots, nodes with >1 incoming edge, branches, or ungrouped nodes.
  const startsCard = new Set<string>(roots);
  for (const id of allIds) {
    const node = conv.nodes[id]!;
    if ((inCounts.get(id) ?? 0) > 1 || node.type === 'branch' || node.type === 'improv') {
      startsCard.add(id);
    }
    if (node.type === 'choice') {
      // Choice starts its own card unless it has exactly 1 incoming edge from a line/action.
      if ((inCounts.get(id) ?? 0) !== 1) startsCard.add(id);
    }
  }
  // Any target of a choice option or branch arm starts its own card.
  for (const node of Object.values(conv.nodes)) {
    if (node.type === 'choice') {
      for (const opt of node.options) if (opt.next !== null) startsCard.add(opt.next);
    } else if (node.type === 'branch') {
      if (node.then !== null) startsCard.add(node.then);
      if (node.else !== null) startsCard.add(node.else);
    }
  }

  const cardOfNode = new Map<string, string>();
  const rawCards: { id: string; nodeIds: string[]; kind: BeatCard['kind'] }[] = [];

  const visitCard = (startId: string) => {
    if (cardOfNode.has(startId) || !Object.hasOwn(conv.nodes, startId)) return;
    const nodeIds: string[] = [];
    let cur: NodeNext = startId;
    while (cur !== null && Object.hasOwn(conv.nodes, cur) && !cardOfNode.has(cur)) {
      if (cur !== startId && startsCard.has(cur)) break;
      const node: DialogueNode = conv.nodes[cur]!;
      nodeIds.push(cur);
      cardOfNode.set(cur, startId);
      if (node.type === 'line' || node.type === 'action') {
        cur = node.next;
      } else {
        // choice / branch / improv ends the card
        break;
      }
    }
    const last = conv.nodes[nodeIds.at(-1)!]!;
    const kind: BeatCard['kind'] = last.type === 'branch' ? 'branch' : last.type === 'choice' ? 'choice' : 'beat';
    rawCards.push({ id: startId, nodeIds, kind });
  };

  // BFS order from roots so layout columns follow natural conversation flow.
  for (const r of roots) visitCard(r);
  for (const id of allIds) {
    if (!cardOfNode.has(id)) visitCard(id);
  }

  const totalCards = rawCards.length;
  const reachable = buildOptions.reachableOnly
    ? reachableNodeIds(conv, content, state, playedTexts, buildOptions.pinnedNodes)
    : null;
  const visibleCards = reachable
    ? rawCards.filter((card) => card.nodeIds.some((nid) => reachable.has(nid)))
    : rawCards;
  const visibleIds = new Set(visibleCards.map((c) => c.id));

  // Compute outgoing links between visible cards.
  const outgoing = new Map<string, { port: string; toCard: string; active: boolean; played: boolean }[]>();
  for (const card of visibleCards) {
    const links: { port: string; toCard: string; active: boolean; played: boolean }[] = [];
    const last = conv.nodes[card.nodeIds.at(-1)!]!;
    const cardPlayed = card.nodeIds.some((nid) => {
      const n = conv.nodes[nid];
      return n?.type === 'line' && playedTexts.has(n.text);
    });
    if (last.type === 'line' || last.type === 'action') {
      if (last.next !== null) {
        const toCard = cardOfNode.get(last.next);
        if (toCard && visibleIds.has(toCard)) links.push({ port: 'next', toCard, active: true, played: cardPlayed });
      }
    } else if (last.type === 'branch') {
      const holds = allHold(content, state, last.if);
      if (last.then !== null) {
        const toCard = cardOfNode.get(last.then);
        if (toCard && visibleIds.has(toCard)) links.push({ port: 'then', toCard, active: holds, played: false });
      }
      if (last.else !== null) {
        const toCard = cardOfNode.get(last.else);
        if (toCard && visibleIds.has(toCard)) links.push({ port: 'else', toCard, active: !holds, played: false });
      }
    } else if (last.type === 'choice') {
      last.options.forEach((opt, idx) => {
        if (opt.next === null) return;
        const toCard = cardOfNode.get(opt.next);
        if (!toCard || !visibleIds.has(toCard)) return;
        const active = allHold(content, state, opt.when);
        const played = playedTexts.has(opt.text);
        links.push({ port: `opt-${idx}`, toCard, active, played });
      });
    }
    outgoing.set(card.id, links);
  }

  // Assign columns via BFS from visible roots.
  const colOf = new Map<string, number>();
  const queue: string[] = [];
  const seedCard = (cId: string | undefined) => {
    if (cId && visibleIds.has(cId) && !colOf.has(cId)) {
      colOf.set(cId, 0);
      queue.push(cId);
    }
  };
  for (const r of roots) seedCard(cardOfNode.get(r));
  // If `conv.entry` was a branch skipped by reachableOnly, seed the first visible card(s) with no visible incoming edges.
  if (queue.length === 0 && visibleCards.length > 0) {
    const hasVisIn = new Set<string>();
    for (const links of outgoing.values()) for (const l of links) hasVisIn.add(l.toCard);
    for (const c of visibleCards) if (!hasVisIn.has(c.id)) seedCard(c.id);
    if (queue.length === 0) seedCard(visibleCards[0]!.id);
  }
  while (queue.length > 0) {
    const cur = queue.shift()!;
    const col = colOf.get(cur)!;
    for (const link of outgoing.get(cur) ?? []) {
      if (!colOf.has(link.toCard)) {
        colOf.set(link.toCard, col + 1);
        queue.push(link.toCard);
      }
    }
  }
  for (const card of visibleCards) {
    if (!colOf.has(card.id)) colOf.set(card.id, 0);
  }

  // Dynamic reflow layout: collapsed cards pack tightly; expanded cards push cards below and columns to the right cleanly.
  const PAD_X = 36;
  const PAD_Y = 48;
  const GAP_Y = 26;
  const COLLAPSED_H = 48;
  const COLLAPSED_COL_W = 330;
  const EXPANDED_COL_W = 460;

  const estimateHeight = (card: { id: string; nodeIds: string[] }) => {
    if (!expandedCards.has(card.id)) return COLLAPSED_H;
    let h = 58;
    for (const nid of card.nodeIds) {
      const n = conv.nodes[nid]!;
      if (n.type === 'line') {
        const lines = Math.max(1, Math.ceil(n.text.length / 36));
        h += lines * 18 + 26;
      } else if (n.type === 'action') {
        h += Math.max(34, Math.ceil(n.effects.length / 2) * 26 + 12);
      } else if (n.type === 'branch') {
        h += 112;
      } else if (n.type === 'choice') {
        h += 42; // "+ Add option" button + spacing
        for (const opt of n.options) {
          const lines = Math.max(1, Math.ceil(opt.text.length / 34));
          h += lines * 18 + (opt.when?.length ? 22 : 0) + 22;
        }
      }
    }
    const last = conv.nodes[card.nodeIds.at(-1)!];
    if (last && (last.type === 'line' || last.type === 'action')) h += 36;
    return h;
  };

  const byCol = new Map<number, typeof visibleCards>();
  for (const card of visibleCards) {
    const c = colOf.get(card.id) ?? 0;
    if (!byCol.has(c)) byCol.set(c, []);
    byCol.get(c)!.push(card);
  }

  const cards: BeatCard[] = [];
  let colX = PAD_X;
  for (const [col, colCards] of [...byCol.entries()].sort((a, b) => a[0] - b[0])) {
    const hasExpanded = colCards.some((c) => expandedCards.has(c.id));
    let y = PAD_Y;
    for (const card of colCards) {
      cards.push({
        id: card.id,
        nodeIds: card.nodeIds,
        kind: card.kind,
        inCount: inCounts.get(card.id) ?? 0,
        isEntry: card.id === conv.entry || roots.includes(card.id),
        col,
        x: colX,
        y,
      });
      y += estimateHeight(card) + GAP_Y;
    }
    colX += hasExpanded ? EXPANDED_COL_W : COLLAPSED_COL_W;
  }

  const cardCol = new Map(cards.map((c) => [c.id, c.col]));
  const edges: GraphEdge[] = [];
  for (const card of cards) {
    for (const link of outgoing.get(card.id) ?? []) {
      const toCol = cardCol.get(link.toCard) ?? 0;
      edges.push({
        id: `${card.id}:${link.port}->${link.toCard}`,
        fromCard: card.id,
        fromPort: link.port,
        toCard: link.toCard,
        isLoop: toCol <= card.col,
        active: link.active,
        played: link.played,
      });
    }
  }

  return { cards, edges, cardOfNode, totalCards };
}
