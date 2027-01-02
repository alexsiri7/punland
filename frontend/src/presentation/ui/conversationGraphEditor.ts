import {
  allHold,
  type CharacterId,
  type Condition,
  type Content,
  type Conversation,
  type DialogueNode,
  type Effect,
  type GameState,
  GESTURES,
  type Gesture,
  MOODS,
  type Mood,
  type NodeNext,
  withBandName,
} from '../../domain';
import type { Picker } from './chatEditor';
import type { ChatLine } from './dialogue';
import {
  addChoiceOption,
  addLineAfter,
  addNewCard,
  type BeatCard,
  buildConversationGraph,
  cloneConversation,
  deleteCard,
  deleteChoiceOption,
  deleteNode,
  getNodeEffects,
  type GraphEdge,
  renameNodeId,
  reorderCardLine,
  setLineAnimation,
  setLineSpeaker,
  setNodeEffects,
  updateChoiceOption,
  updateLineText,
} from './conversationGraph';

export interface ConversationGraphEditorOptions {
  /** Character display name for the modal title. */
  readonly title: string;
  /** Live game content & state (used for evaluating `when` conditions and speaker names). */
  readonly content: Content;
  readonly state: GameState;
  /** The conversation tree to edit (cloned internally; live content is untouched until saved). */
  readonly conversation: Conversation;
  /** Lines spoken in the recent chat, used to highlight the played path in gold. */
  readonly playedLines?: readonly string[];
  /** Ordered transcript of the chat that just happened, shown in the clickable left sidebar. */
  readonly playedTranscript?: readonly ChatLine[];
  /** Condition picker for editing preconditions in the bottom inspector. */
  readonly conditionPicker?: Picker<Condition>;
  /** Effect picker for adding/editing goals, learned facts, flags, items, etc. */
  readonly effectPicker?: Picker<Effect>;
  /** Display name helper (`'player'` -> protagonist name, character id -> character name). */
  name(by: string): string;
  /** Saves the edited conversation to Annie (and updates in-memory content). Returns null on success or an error string. */
  save(conversation: Conversation): Promise<string | null>;
  /** Optional saver for external/room lines spoken before/around the tree (POST /game/lines). */
  saveExternalLine?(was: string, text: string): Promise<string | null>;
  /** Optional replay callback so "Replay chat" and "Save & Replay" work directly from the editor. */
  replay?(): void;
}

/** What is currently selected in the bottom inspector. */
type Selection =
  | { kind: 'card'; cardId: string }
  | { kind: 'line'; cardId: string; nodeId: string }
  | { kind: 'action'; cardId: string; nodeId: string }
  | { kind: 'option'; cardId: string; choiceNodeId: string; optionIndex: number }
  | { kind: 'branch'; cardId: string; branchNodeId: string }
  | { kind: 'external'; transcriptIndex: number };

/** Source of a drag-and-drop wire gesture. */
type WireSourceBase =
  | { kind: 'option'; cardId: string; choiceNodeId: string; optionIndex: number }
  | { kind: 'branch'; cardId: string; branchNodeId: string; arm: 'then' | 'else' }
  | { kind: 'next'; cardId: string; nodeId: string };

type WireSource = WireSourceBase & { startX: number; startY: number };

/** Live binding from a recently-spoken chat line to its editable node or option in `draft`. */
type TranscriptRef =
  | { kind: 'line'; nodeId: string }
  | { kind: 'option'; choiceNodeId: string; optionIndex: number }
  | null;

interface TranscriptItem {
  readonly fallbackBy: string;
  fallbackText: string;
  externalText?: string;
  ref: TranscriptRef;
}

/** Matches a played `ChatLine` to its `line` node or `choice` option in `conv`. */
function resolveTranscriptRef(conv: Conversation, line: ChatLine, bandName: string | undefined): TranscriptRef {
  const matches = (raw: string) => raw === line.text || withBandName(raw, bandName) === line.text;
  // 1. Exact speaker + text match on a `line` node
  if (line.by) {
    for (const node of Object.values(conv.nodes)) {
      if (node.type === 'line' && node.speaker === line.by && matches(node.text)) {
        return { kind: 'line', nodeId: node.id };
      }
    }
  }
  // 2. Choice option spoken by the player (or untyped playedLines)
  if (!line.by || line.by === 'player') {
    for (const node of Object.values(conv.nodes)) {
      if (node.type !== 'choice') continue;
      const idx = node.options.findIndex((o) => matches(o.text));
      if (idx >= 0) return { kind: 'option', choiceNodeId: node.id, optionIndex: idx };
    }
  }
  // 3. Fallback: any `line` node matching text
  for (const node of Object.values(conv.nodes)) {
    if (node.type === 'line' && matches(node.text)) {
      return { kind: 'line', nodeId: node.id };
    }
  }
  return null;
}

/** Formats a single `Condition` as a compact readable chip label. */
function describeCondition(cond: Condition): string {
  if ('not' in cond) return `¬${describeCondition(cond.not)}`;
  if ('any' in cond) return `any(${cond.any.map(describeCondition).join(' | ')})`;
  if ('flag' in cond) return cond.is === false ? `¬flag:${cond.flag}` : `flag:${cond.flag}`;
  if ('has' in cond) return `has:${cond.has}`;
  if ('known' in cond) return `known:${cond.known}`;
  if ('shown' in cond) return `shown:${cond.shown}`;
  if ('goal' in cond) return `goal:${cond.goal}`;
  if ('act' in cond) return `act:${cond.act}`;
  if ('visited' in cond) return `visited:${cond.visited}`;
  if ('inBand' in cond) return `inBand:${cond.inBand}`;
  if ('wearing' in cond) return `wearing:${cond.wearing}`;
  if ('talked' in cond) return `talked:${cond.talked}`;
  if ('named' in cond) return `named:${cond.named}`;
  const [key, val] = Object.entries(cond)[0] ?? ['cond', ''];
  return `${key}:${typeof val === 'object' ? JSON.stringify(val) : String(val)}`;
}

/** Formats an `Effect` as a compact readable chip label. */
function describeEffect(effect: Effect): string {
  if ('learn' in effect) return `learn: ${effect.learn}`;
  if ('set' in effect) return `set: ${effect.set}=${String(effect.to)}`;
  if ('give' in effect) return `give: ${effect.give}`;
  if ('take' in effect) return `take: ${effect.take}`;
  if ('reachGoal' in effect) return `reachGoal: ${effect.reachGoal}`;
  if ('addGoal' in effect) return `addGoal: ${effect.addGoal}`;
  if ('closeChat' in effect) return 'closeChat';
  if ('recruitCard' in effect) return `recruitCard: ${effect.recruitCard}`;
  if ('join' in effect) return `join: ${effect.join}`;
  if ('say' in effect) return `say: "${effect.say.slice(0, 22)}${effect.say.length > 22 ? '…' : ''}"`;
  const [key, val] = Object.entries(effect)[0] ?? ['effect', ''];
  return `${key}: ${typeof val === 'object' ? JSON.stringify(val) : String(val)}`;
}

/** Collects toggleable boolean predicates referenced by `conv` for the Simulate State popover. */
interface SimToggle {
  readonly kind: 'flag' | 'has' | 'known';
  readonly id: string;
}

function collectSimToggles(conv: Conversation): SimToggle[] {
  const seen = new Set<string>();
  const out: SimToggle[] = [];
  const walk = (conds: readonly Condition[] | undefined) => {
    for (const c of conds ?? []) {
      if ('not' in c) walk([c.not]);
      else if ('any' in c) walk(c.any);
      else if ('flag' in c && !seen.has(`flag:${c.flag}`)) {
        seen.add(`flag:${c.flag}`);
        out.push({ kind: 'flag', id: c.flag });
      } else if ('has' in c && !seen.has(`has:${c.has}`)) {
        seen.add(`has:${c.has}`);
        out.push({ kind: 'has', id: c.has });
      } else if ('known' in c && !seen.has(`known:${c.known}`)) {
        seen.add(`known:${c.known}`);
        out.push({ kind: 'known', id: c.known });
      }
    }
  };
  for (const node of Object.values(conv.nodes)) {
    if (node.type === 'branch') walk(node.if);
    else if (node.type === 'choice') for (const o of node.options) walk(o.when);
  }
  return out.slice(0, 12);
}

/**
 * Full-featured Graph + Outline Conversation Tree Editor for Punland `-dev`.
 * - Cards start collapsed (title + ports) and expand on click.
 * - Card titles (node IDs) are editable inline or in the bottom inspector.
 * - Drag from any output port dot onto another card to rewire / create loops (or drop on empty canvas to Leave).
 * - Click any card, line, option, or branch to open the spacious Bottom Inspector for text, preconditions, and target.
 */
export function openConversationGraphEditor(
  doc: Document,
  host: HTMLElement,
  options: ConversationGraphEditorOptions,
): { close(): void } {
  const draft = cloneConversation(options.conversation);
  const rawTranscript: readonly ChatLine[] =
    options.playedTranscript ?? (options.playedLines ?? []).map((text) => ({ by: '', text }));
  const transcriptItems: TranscriptItem[] = rawTranscript.map((line) => ({
    fallbackBy: line.by,
    fallbackText: line.text,
    ref: resolveTranscriptRef(draft, line, options.state.bandName),
  }));
  let sidebarOpen = transcriptItems.length > 0;
  const playedTexts = new Set(options.playedLines ?? rawTranscript.map((l) => l.text));
  let viewMode: 'graph' | 'outline' = 'graph';
  let zoom = 1;
  let panX = 0;
  let panY = 0;

  // Cards start collapsed by default (showing only their title + ports), filtered to the active stage.
  const expandedCards = new Set<string>();
  const pinnedNodes = new Set<string>();
  for (const item of transcriptItems) {
    if (item.ref?.kind === 'line') pinnedNodes.add(item.ref.nodeId);
    else if (item.ref?.kind === 'option') pinnedNodes.add(item.ref.choiceNodeId);
  }
  let reachableOnly = true;
  const customPos = new Map<string, { x: number; y: number }>();
  let selection: Selection | null = null;
  let simState: GameState = structuredClone(options.state);

  const backdrop = doc.createElement('div');
  backdrop.className = 'conv-graph-backdrop';
  backdrop.addEventListener('pointerdown', (e) => e.stopPropagation());
  backdrop.addEventListener('click', (e) => e.stopPropagation());

  const modal = doc.createElement('section');
  modal.className = 'conv-graph-modal';
  modal.setAttribute('role', 'dialog');
  modal.setAttribute('aria-label', `Edit conversation with ${options.title}`);

  // Header
  const header = doc.createElement('header');
  header.className = 'conv-graph-header';

  const headerLeft = doc.createElement('div');
  headerLeft.className = 'conv-graph-header-left';

  const titleEl = doc.createElement('h2');
  titleEl.className = 'conv-graph-title';
  titleEl.textContent = `Conversation Editor · ${options.title}`;

  const idPill = doc.createElement('span');
  idPill.className = 'conv-graph-pill';
  idPill.textContent = draft.id;

  const seg = doc.createElement('div');
  seg.className = 'conv-graph-seg';
  const graphTab = doc.createElement('button');
  graphTab.type = 'button';
  graphTab.className = 'conv-graph-seg-btn active';
  graphTab.textContent = 'Graph';
  const outlineTab = doc.createElement('button');
  outlineTab.type = 'button';
  outlineTab.className = 'conv-graph-seg-btn';
  outlineTab.textContent = 'Outline';
  seg.append(graphTab, outlineTab);

  const roomName = options.content.rooms[options.state.room]?.place.name ?? options.state.room;
  const stateBadge = doc.createElement('span');
  stateBadge.className = 'conv-graph-state-pill';
  stateBadge.textContent = `Live: Act ${options.state.act} · ${roomName}`;

  const filterSeg = doc.createElement('div');
  filterSeg.className = 'conv-graph-seg';
  const stageTab = doc.createElement('button');
  stageTab.type = 'button';
  stageTab.className = 'conv-graph-seg-btn active';
  stageTab.textContent = 'This stage';
  const allTab = doc.createElement('button');
  allTab.type = 'button';
  allTab.className = 'conv-graph-seg-btn';
  allTab.textContent = 'All';
  filterSeg.append(stageTab, allTab);

  headerLeft.append(titleEl, idPill, seg, filterSeg, stateBadge);

  const headerRight = doc.createElement('div');
  headerRight.className = 'conv-graph-header-actions';

  const statusEl = doc.createElement('span');
  statusEl.className = 'conv-graph-status';
  statusEl.setAttribute('role', 'status');

  const transcriptToggleBtn = doc.createElement('button');
  transcriptToggleBtn.type = 'button';
  transcriptToggleBtn.className = 'conv-graph-btn ghost';
  transcriptToggleBtn.textContent = `Chat (${transcriptItems.length})`;
  transcriptToggleBtn.title = 'Show or hide the recent conversation sidebar';
  transcriptToggleBtn.hidden = transcriptItems.length === 0;

  const expandAllBtn = doc.createElement('button');
  expandAllBtn.type = 'button';
  expandAllBtn.className = 'conv-graph-btn ghost';
  expandAllBtn.textContent = 'Expand all';

  const autoLayoutBtn = doc.createElement('button');
  autoLayoutBtn.type = 'button';
  autoLayoutBtn.className = 'conv-graph-btn ghost';
  autoLayoutBtn.textContent = 'Auto-layout';

  const replayBtn = doc.createElement('button');
  replayBtn.type = 'button';
  replayBtn.className = 'conv-graph-btn';
  replayBtn.textContent = '↻ Replay chat';
  replayBtn.hidden = !options.replay;

  const saveReplayBtn = doc.createElement('button');
  saveReplayBtn.type = 'button';
  saveReplayBtn.className = 'conv-graph-btn primary';
  saveReplayBtn.textContent = 'Save & Replay';
  saveReplayBtn.hidden = !options.replay;

  const saveBtn = doc.createElement('button');
  saveBtn.type = 'button';
  saveBtn.className = options.replay ? 'conv-graph-btn' : 'conv-graph-btn primary';
  saveBtn.textContent = 'Save to Annie';

  const closeBtn = doc.createElement('button');
  closeBtn.type = 'button';
  closeBtn.className = 'conv-graph-btn ghost';
  closeBtn.textContent = '✕';
  closeBtn.setAttribute('aria-label', 'Close conversation editor');

  headerRight.append(transcriptToggleBtn, expandAllBtn, autoLayoutBtn, replayBtn, saveReplayBtn, saveBtn, closeBtn, statusEl);
  header.append(headerLeft, headerRight);

  // Body: Optional recent-conversation sidebar + Graph canvas + Outline container
  const body = doc.createElement('div');
  body.className = 'conv-graph-body';

  const transcriptSidebar = doc.createElement('aside');
  transcriptSidebar.className = 'conv-transcript-sidebar';
  transcriptSidebar.setAttribute('aria-label', 'Recent conversation lines');
  transcriptSidebar.hidden = !sidebarOpen;

  const trHead = doc.createElement('div');
  trHead.className = 'conv-tr-head';
  const trTitle = doc.createElement('span');
  trTitle.className = 'conv-tr-title';
  trTitle.textContent = `Just played (${transcriptItems.length})`;
  const trClose = doc.createElement('button');
  trClose.type = 'button';
  trClose.className = 'conv-mini-btn';
  trClose.textContent = '«';
  trClose.title = 'Hide conversation sidebar';
  trClose.setAttribute('aria-label', 'Hide conversation sidebar');
  trClose.addEventListener('click', () => {
    sidebarOpen = false;
    transcriptSidebar.hidden = true;
  });
  trHead.append(trTitle, trClose);

  const trList = doc.createElement('div');
  trList.className = 'conv-tr-list';
  transcriptSidebar.append(trHead, trList);

  transcriptToggleBtn.addEventListener('click', () => {
    sidebarOpen = !sidebarOpen;
    transcriptSidebar.hidden = !sidebarOpen;
  });

  const canvasWrap = doc.createElement('div');
  canvasWrap.className = 'conv-graph-canvas-wrap';

  const stage = doc.createElement('div');
  stage.className = 'conv-graph-stage';

  const wiresSvg = doc.createElementNS('http://www.w3.org/2000/svg', 'svg');
  wiresSvg.setAttribute('class', 'conv-graph-wires');
  stage.append(wiresSvg);

  const cardsLayer = doc.createElement('div');
  cardsLayer.className = 'conv-graph-cards';
  stage.append(cardsLayer);

  canvasWrap.append(stage);

  // Floating Legend (bottom-left)
  const legend = doc.createElement('div');
  legend.className = 'conv-graph-legend';
  legend.innerHTML =
    '<span><i class="leg-gold"></i>Played path</span>' +
    '<span><i class="leg-blue"></i>Forward</span>' +
    '<span><i class="leg-loop"></i>Loop back</span>' +
    '<span><i class="leg-dim"></i>Gated (false)</span>' +
    '<span style="color:#dcb458">Drag ● to connect</span>';

  // Floating Canvas Controls (bottom-right)
  const controls = doc.createElement('div');
  controls.className = 'conv-graph-controls';

  const simWrap = doc.createElement('div');
  simWrap.className = 'conv-graph-popover-wrap';
  const simBtn = doc.createElement('button');
  simBtn.type = 'button';
  simBtn.className = 'conv-graph-btn ghost';
  simBtn.textContent = 'Simulate state ▾';
  const simPop = doc.createElement('div');
  simPop.className = 'conv-graph-popover';
  simPop.hidden = true;
  simWrap.append(simBtn, simPop);

  const newCardWrap = doc.createElement('div');
  newCardWrap.className = 'conv-graph-popover-wrap';
  const newCardBtn = doc.createElement('button');
  newCardBtn.type = 'button';
  newCardBtn.className = 'conv-graph-btn ghost';
  newCardBtn.textContent = '+ New card ▾';
  const newCardPop = doc.createElement('div');
  newCardPop.className = 'conv-graph-popover';
  newCardPop.hidden = true;
  for (const [kind, label] of [
    ['line', '+ Line card'],
    ['choice', '+ Choice hub'],
    ['branch', '+ If branch'],
    ['action', '+ Effects card'],
  ] as const) {
    const b = doc.createElement('button');
    b.type = 'button';
    b.className = 'conv-graph-menu-item';
    b.textContent = label;
    b.addEventListener('click', () => {
      newCardPop.hidden = true;
      const id = addNewCard(draft, kind);
      pinnedNodes.add(id);
      expandedCards.add(id);
      selection = { kind: 'card', cardId: id };
      render();
    });
    newCardPop.append(b);
  }
  newCardWrap.append(newCardBtn, newCardPop);

  const zoomOutBtn = doc.createElement('button');
  zoomOutBtn.type = 'button';
  zoomOutBtn.className = 'conv-graph-btn ghost';
  zoomOutBtn.textContent = '−';
  zoomOutBtn.setAttribute('aria-label', 'Zoom out');

  const zoomLabel = doc.createElement('button');
  zoomLabel.type = 'button';
  zoomLabel.className = 'conv-graph-btn ghost';
  zoomLabel.textContent = '100%';
  zoomLabel.setAttribute('aria-label', 'Reset zoom');

  const zoomInBtn = doc.createElement('button');
  zoomInBtn.type = 'button';
  zoomInBtn.className = 'conv-graph-btn ghost';
  zoomInBtn.textContent = '+';
  zoomInBtn.setAttribute('aria-label', 'Zoom in');

  controls.append(simWrap, newCardWrap, zoomOutBtn, zoomLabel, zoomInBtn);
  canvasWrap.append(legend, controls);

  // Outline view container
  const outlineWrap = doc.createElement('div');
  outlineWrap.className = 'conv-graph-outline';
  outlineWrap.hidden = true;

  body.append(transcriptSidebar, canvasWrap, outlineWrap);

  // Bottom Inspector Drawer (spacious editor for selected card/line/option/branch)
  const inspector = doc.createElement('aside');
  inspector.className = 'conv-inspector';
  inspector.setAttribute('aria-label', 'Selected entry inspector');
  inspector.hidden = true;

  modal.append(header, body, inspector);
  backdrop.append(modal);

  // Popover toggles
  simBtn.addEventListener('click', () => {
    newCardPop.hidden = true;
    simPop.hidden = !simPop.hidden;
    if (!simPop.hidden) renderSimPopover();
  });
  newCardBtn.addEventListener('click', () => {
    simPop.hidden = true;
    newCardPop.hidden = !newCardPop.hidden;
  });

  const applyTransform = () => {
    stage.style.transform = `translate(${panX}px, ${panY}px) scale(${zoom})`;
    zoomLabel.textContent = `${Math.round(zoom * 100)}%`;
  };

  zoomOutBtn.addEventListener('click', () => {
    zoom = Math.max(0.45, Math.round((zoom - 0.1) * 100) / 100);
    applyTransform();
  });
  zoomInBtn.addEventListener('click', () => {
    zoom = Math.min(1.5, Math.round((zoom + 0.1) * 100) / 100);
    applyTransform();
  });
  zoomLabel.addEventListener('click', () => {
    zoom = 1;
    panX = 0;
    panY = 0;
    applyTransform();
  });

  // Canvas drag-to-pan
  let panning = false;
  let panStartX = 0;
  let panStartY = 0;
  let panOriginX = 0;
  let panOriginY = 0;
  canvasWrap.addEventListener('pointerdown', (e) => {
    if ((e.target as HTMLElement).closest('.conv-card, .conv-graph-controls, .conv-graph-legend')) return;
    panning = true;
    panStartX = e.clientX;
    panStartY = e.clientY;
    panOriginX = panX;
    panOriginY = panY;
    canvasWrap.setPointerCapture?.(e.pointerId);
  });
  canvasWrap.addEventListener('pointermove', (e) => {
    if (!panning) return;
    panX = panOriginX + (e.clientX - panStartX);
    panY = panOriginY + (e.clientY - panStartY);
    applyTransform();
  });
  canvasWrap.addEventListener('pointerup', () => {
    panning = false;
  });
  canvasWrap.addEventListener(
    'wheel',
    (e) => {
      if (!e.ctrlKey && !e.metaKey) {
        panX -= e.deltaX;
        panY -= e.deltaY;
        applyTransform();
        e.preventDefault();
        return;
      }
      zoom = Math.min(1.5, Math.max(0.45, zoom - e.deltaY * 0.0015));
      applyTransform();
      e.preventDefault();
    },
    { passive: false },
  );

  // Target selector helper (used ONLY in the bottom inspector, never cluttering cards)
  function makeSpeakerSelect(current: CharacterId | 'player', compact = false): HTMLSelectElement {
    const sel = doc.createElement('select');
    const spClass = current === 'player' ? 'paws' : current === draft.character ? 'cop' : 'other';
    sel.className = compact ? `conv-sp-select ${spClass}` : 'conv-insp-select';
    sel.setAttribute('aria-label', 'Line speaker');

    // Speakers already participating in this conversation go first for fast picking.
    const inConv: (CharacterId | 'player')[] = ['player', draft.character];
    for (const node of Object.values(draft.nodes)) {
      if (node.type === 'line' && !inConv.includes(node.speaker)) inConv.push(node.speaker);
    }
    if (!inConv.includes(current)) inConv.push(current);

    const primaryGroup = doc.createElement('optgroup');
    primaryGroup.label = 'In this conversation';
    for (const id of inConv) {
      const o = doc.createElement('option');
      o.value = id;
      o.textContent = options.name(id);
      primaryGroup.append(o);
    }
    sel.append(primaryGroup);

    const others = Object.values(options.content.characters)
      .filter((c) => !inConv.includes(c.id))
      .sort((a, b) => a.name.localeCompare(b.name));
    if (others.length > 0) {
      const allGroup = doc.createElement('optgroup');
      allGroup.label = 'Other characters';
      for (const c of others) {
        const o = doc.createElement('option');
        o.value = c.id;
        o.textContent = options.name(c.id);
        allGroup.append(o);
      }
      sel.append(allGroup);
    }
    sel.value = current;
    return sel;
  }

  function makeTargetSelect(current: NodeNext, allowNew = false): HTMLSelectElement {
    const sel = doc.createElement('select');
    sel.className = 'conv-insp-select';
    sel.setAttribute('aria-label', 'Result target node');
    const addOpt = (value: string, label: string) => {
      const o = doc.createElement('option');
      o.value = value;
      o.textContent = label;
      sel.append(o);
    };
    addOpt('', '(Leave conversation)');
    for (const nid of Object.keys(draft.nodes)) {
      const n = draft.nodes[nid]!;
      const preview = n.type === 'line' ? ` — "${n.text.slice(0, 36)}${n.text.length > 36 ? '…' : ''}"` : '';
      const prefix = nid === draft.entry ? '↩ ' : '→ ';
      addOpt(nid, `${prefix}${nid}${preview}`);
    }
    if (allowNew) addOpt('__new__', '+ Create new reply card');
    sel.value = current ?? '';
    return sel;
  }

  function renderSimPopover() {
    simPop.replaceChildren();
    const toggles = collectSimToggles(draft);
    const head = doc.createElement('div');
    head.className = 'conv-sim-head';
    const title = doc.createElement('span');
    title.textContent = 'Simulate state';
    const reset = doc.createElement('button');
    reset.type = 'button';
    reset.className = 'conv-link-btn';
    reset.textContent = 'Reset';
    reset.addEventListener('click', () => {
      simState = structuredClone(options.state);
      renderSimPopover();
      render();
    });
    head.append(title, reset);
    simPop.append(head);

    if (toggles.length === 0) {
      const empty = doc.createElement('p');
      empty.className = 'conv-sim-empty';
      empty.textContent = 'No conditions in this conversation.';
      simPop.append(empty);
      return;
    }

    for (const t of toggles) {
      const row = doc.createElement('label');
      row.className = 'conv-sim-row';
      const cb = doc.createElement('input');
      cb.type = 'checkbox';
      if (t.kind === 'flag') cb.checked = Boolean(simState.flags[t.id]);
      else if (t.kind === 'has') cb.checked = simState.inventory.carried.includes(t.id as never);
      else if (t.kind === 'known') cb.checked = (simState.known ?? []).includes(t.id as never);

      cb.addEventListener('change', () => {
        if (t.kind === 'flag') {
          simState = { ...simState, flags: { ...simState.flags, [t.id]: cb.checked } };
        } else if (t.kind === 'has') {
          const carried = cb.checked
            ? [...new Set([...simState.inventory.carried, t.id as never])]
            : simState.inventory.carried.filter((x) => x !== t.id);
          simState = { ...simState, inventory: { ...simState.inventory, carried } };
        } else if (t.kind === 'known') {
          const prev = simState.known ?? [];
          const known = cb.checked ? [...new Set([...prev, t.id as never])] : prev.filter((x) => x !== t.id);
          simState = { ...simState, known };
        }
        render();
      });

      const code = doc.createElement('code');
      code.textContent = `${t.kind}: ${t.id}`;
      row.append(code, cb);
      simPop.append(row);
    }
  }

  let currentCards: BeatCard[] = [];
  let currentEdges: GraphEdge[] = [];
  let currentCardOfNode = new Map<string, string>();
  const cardEls = new Map<string, HTMLElement>();
  const portEls = new Map<string, HTMLElement>();

  /** Expands, selects, and pans the canvas to focus a target node (used by "Open →" next to "Result (goes to)"). */
  function jumpToNode(targetNodeId: string) {
    if (!Object.hasOwn(draft.nodes, targetNodeId)) return;
    const cardId = currentCardOfNode.get(targetNodeId) ?? targetNodeId;
    if (reachableOnly && !currentCards.some((c) => c.id === cardId)) {
      reachableOnly = false;
      stageTab.classList.remove('active');
      allTab.classList.add('active');
    }
    expandedCards.add(cardId);
    const node = draft.nodes[targetNodeId]!;
    if (node.type === 'line') selection = { kind: 'line', cardId, nodeId: targetNodeId };
    else if (node.type === 'action') selection = { kind: 'action', cardId, nodeId: targetNodeId };
    else if (node.type === 'branch') selection = { kind: 'branch', cardId, branchNodeId: targetNodeId };
    else selection = { kind: 'card', cardId };
    render();
    const targetCard = currentCards.find((c) => c.id === cardId);
    if (targetCard && viewMode === 'graph') {
      const wrapW = canvasWrap.clientWidth || 1000;
      const wrapH = canvasWrap.clientHeight || 540;
      panX = Math.round(wrapW / 2 - (targetCard.x + 195) * zoom);
      panY = Math.round(Math.min(40, wrapH / 3 - targetCard.y * zoom));
      applyTransform();
    }
  }

  /** Expands, selects, and pans the canvas to focus a choice option (used by the transcript sidebar). */
  function jumpToOption(choiceNodeId: string, optionIndex: number) {
    const node = draft.nodes[choiceNodeId];
    if (node?.type !== 'choice' || !node.options[optionIndex]) return;
    const cardId = currentCardOfNode.get(choiceNodeId) ?? choiceNodeId;
    if (reachableOnly && !currentCards.some((c) => c.id === cardId)) {
      reachableOnly = false;
      stageTab.classList.remove('active');
      allTab.classList.add('active');
    }
    expandedCards.add(cardId);
    selection = { kind: 'option', cardId, choiceNodeId, optionIndex };
    render();
    const targetCard = currentCards.find((c) => c.id === cardId);
    if (targetCard && viewMode === 'graph') {
      const wrapW = canvasWrap.clientWidth || 1000;
      const wrapH = canvasWrap.clientHeight || 540;
      panX = Math.round(wrapW / 2 - (targetCard.x + 195) * zoom);
      panY = Math.round(Math.min(40, wrapH / 3 - targetCard.y * zoom));
      applyTransform();
    }
  }

  /** Renders the clickable recent-conversation sidebar with live-synced text from `draft`. */
  function renderTranscriptSidebar() {
    if (transcriptItems.length === 0) return;
    trList.replaceChildren();
    transcriptItems.forEach((item, transcriptIndex) => {
      let speaker = item.fallbackBy;
      let text = item.externalText ?? item.fallbackText;
      let badge = '';
      let clickable = false;
      let isSelected = false;
      let dataKey = '';

      if (item.ref?.kind === 'line') {
        const node = draft.nodes[item.ref.nodeId];
        if (node?.type === 'line') {
          speaker = node.speaker;
          text = node.text;
          badge = node.id;
          clickable = true;
          dataKey = `line:${node.id}`;
          isSelected = selection?.kind === 'line' && selection.nodeId === node.id;
        }
      } else if (item.ref?.kind === 'option') {
        const node = draft.nodes[item.ref.choiceNodeId];
        const opt = node?.type === 'choice' ? node.options[item.ref.optionIndex] : undefined;
        if (node?.type === 'choice' && opt) {
          speaker = 'player';
          text = opt.text;
          badge = `opt · ${node.id}`;
          clickable = true;
          dataKey = `opt:${node.id}:${item.ref.optionIndex}`;
          isSelected =
            selection?.kind === 'option' &&
            selection.choiceNodeId === node.id &&
            selection.optionIndex === item.ref.optionIndex;
        }
      } else if (options.saveExternalLine) {
        badge = 'intro / room';
        clickable = true;
        dataKey = `ext:${transcriptIndex}`;
        isSelected = selection?.kind === 'external' && selection.transcriptIndex === transcriptIndex;
      }

      const btn = doc.createElement('button');
      btn.type = 'button';
      btn.className = `conv-tr-item${isSelected ? ' active' : ''}${clickable ? '' : ' unlinked'}`;
      if (dataKey) btn.dataset.transcriptKey = dataKey;
      btn.disabled = !clickable;

      const meta = doc.createElement('div');
      meta.className = 'conv-tr-meta';
      const spClass = speaker === 'player' ? 'paws' : speaker === draft.character ? 'cop' : 'other';
      const sp = doc.createElement('span');
      sp.className = `conv-tr-speaker ${spClass}`;
      sp.textContent = speaker ? options.name(speaker) : 'Line';
      meta.append(sp);

      if (badge) {
        const b = doc.createElement('span');
        b.className = 'conv-tr-badge';
        b.textContent = badge;
        meta.append(b);
      }

      const bodyText = doc.createElement('div');
      bodyText.className = 'conv-tr-text';
      bodyText.textContent = text || '(empty)';

      btn.append(meta, bodyText);
      if (clickable) {
        const ref = item.ref;
        btn.addEventListener('click', () => {
          if (ref?.kind === 'line') jumpToNode(ref.nodeId);
          else if (ref?.kind === 'option') jumpToOption(ref.choiceNodeId, ref.optionIndex);
          else {
            selection = { kind: 'external', transcriptIndex };
            render();
          }
        });
      }
      trList.append(btn);
    });
  }

  /** Helper to adjust transcript bindings when an option is deleted from a choice node. */
  function onOptionDeleted(choiceNodeId: string, deletedIndex: number) {
    for (const item of transcriptItems) {
      if (item.ref?.kind === 'option' && item.ref.choiceNodeId === choiceNodeId) {
        if (item.ref.optionIndex === deletedIndex) item.ref = null;
        else if (item.ref.optionIndex > deletedIndex) item.ref = { ...item.ref, optionIndex: item.ref.optionIndex - 1 };
      }
    }
  }

  /** Renders a target `<select>` paired with a one-click "Open →" button that expands & centers the target card. */
  function makeTargetRow(current: NodeNext, onChange: (val: string) => void, allowNew = false): HTMLElement {
    const row = doc.createElement('div');
    row.className = 'conv-insp-target-row';
    const sel = makeTargetSelect(current, allowNew);
    const openBtn = doc.createElement('button');
    openBtn.type = 'button';
    openBtn.className = 'conv-graph-btn primary conv-jump-btn';
    openBtn.textContent = 'Open →';
    openBtn.title = 'Expand and jump to this card';
    openBtn.disabled = !current;
    openBtn.addEventListener('click', () => {
      if (sel.value && sel.value !== '__new__') jumpToNode(sel.value);
    });
    sel.addEventListener('change', () => {
      openBtn.disabled = !sel.value || sel.value === '__new__';
      onChange(sel.value);
    });
    row.append(sel, openBtn);
    return row;
  }
  let dragWire: WireSource | null = null;
  let dragEndX = 0;
  let dragEndY = 0;
  let hoverTargetCardId: string | null = null;

  /** Converts client pointer coordinates to stage coordinates. */
  function clientToStage(clientX: number, clientY: number): { x: number; y: number } {
    const r = canvasWrap.getBoundingClientRect();
    return { x: (clientX - r.left - panX) / zoom, y: (clientY - r.top - panY) / zoom };
  }

  /** Starts a drag-and-drop wire from an output port dot. */
  function beginWireDrag(e: PointerEvent, source: WireSourceBase) {
    e.stopPropagation();
    e.preventDefault();
    const start = clientToStage(e.clientX, e.clientY);
    dragWire = { ...source, startX: start.x, startY: start.y };
    dragEndX = start.x;
    dragEndY = start.y;
    hoverTargetCardId = null;

    const findCardUnder = (clientX: number, clientY: number): string | null => {
      const under = doc.elementsFromPoint?.(clientX, clientY) ?? [];
      for (const el of under) {
        const cardEl = (el as HTMLElement).closest?.<HTMLElement>('.conv-card');
        if (cardEl?.dataset.cardId) return cardEl.dataset.cardId;
      }
      return null;
    };

    const onMove = (ev: PointerEvent) => {
      const pt = clientToStage(ev.clientX, ev.clientY);
      dragEndX = pt.x;
      dragEndY = pt.y;
      const hit = findCardUnder(ev.clientX, ev.clientY);
      if (hit !== hoverTargetCardId) {
        if (hoverTargetCardId) cardEls.get(hoverTargetCardId)?.classList.remove('drop-target');
        hoverTargetCardId = hit;
        if (hoverTargetCardId) cardEls.get(hoverTargetCardId)?.classList.add('drop-target');
      }
      drawWires();
    };

    const onUp = () => {
      doc.removeEventListener('pointermove', onMove);
      doc.removeEventListener('pointerup', onUp);
      if (hoverTargetCardId) cardEls.get(hoverTargetCardId)?.classList.remove('drop-target');
      const target: NodeNext = hoverTargetCardId;
      const src = dragWire;
      dragWire = null;
      hoverTargetCardId = null;
      if (src) {
        if (src.kind === 'option') {
          updateChoiceOption(draft, src.choiceNodeId, src.optionIndex, { next: target });
        } else if (src.kind === 'branch') {
          const b = draft.nodes[src.branchNodeId];
          if (b?.type === 'branch') b[src.arm] = target;
        } else if (src.kind === 'next') {
          const n = draft.nodes[src.nodeId];
          if (n?.type === 'line' || n?.type === 'action') n.next = target;
        }
        render();
      }
    };

    doc.addEventListener('pointermove', onMove);
    doc.addEventListener('pointerup', onUp);
    drawWires();
  }

  function drawWires() {
    const svgW = Math.max(1600, ...currentCards.map((c) => c.x + 520));
    const svgH = Math.max(960, ...currentCards.map((c) => c.y + 420));
    wiresSvg.setAttribute('width', String(svgW));
    wiresSvg.setAttribute('height', String(svgH));
    wiresSvg.setAttribute('viewBox', `0 0 ${svgW} ${svgH}`);

    wiresSvg.innerHTML =
      '<defs>' +
      '<marker id="cg-arr-gold" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#dcb458"/></marker>' +
      '<marker id="cg-arr-blue" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#6aa9f8"/></marker>' +
      '<marker id="cg-arr-dim" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="#525b70"/></marker>' +
      '</defs>';

    const cardById = new Map(currentCards.map((c) => [c.id, c]));

    for (const edge of currentEdges) {
      const fromCard = cardById.get(edge.fromCard);
      const toCard = cardById.get(edge.toCard);
      if (!fromCard || !toCard) continue;

      const fromEl = cardEls.get(edge.fromCard);
      const portEl = portEls.get(`${edge.fromCard}:${edge.fromPort}`);

      const fromW = fromEl?.offsetWidth || 280;
      const fromX = fromCard.x + fromW;
      let fromY = fromCard.y + 22;
      if (portEl && fromEl && expandedCards.has(edge.fromCard)) {
        let offY = portEl.offsetTop + portEl.offsetHeight / 2;
        let p = portEl.offsetParent as HTMLElement | null;
        while (p && p !== fromEl) {
          offY += p.offsetTop;
          p = p.offsetParent as HTMLElement | null;
        }
        fromY = fromCard.y + offY;
      }

      const toX = toCard.x;
      const toY = toCard.y + 20;

      let d: string;
      if (edge.isLoop) {
        const loopPad = 46;
        const midY = Math.min(fromY, toY) - 40;
        d = `M ${fromX} ${fromY} C ${fromX + loopPad} ${fromY}, ${fromX + loopPad} ${midY}, ${(fromX + toX) / 2} ${midY} S ${toX - loopPad} ${toY}, ${toX - 4} ${toY}`;
      } else {
        const dx = Math.max(50, Math.abs(toX - fromX) * 0.45);
        d = `M ${fromX} ${fromY} C ${fromX + dx} ${fromY}, ${toX - dx} ${toY}, ${toX - 4} ${toY}`;
      }

      const path = doc.createElementNS('http://www.w3.org/2000/svg', 'path');
      path.setAttribute('d', d);
      path.setAttribute('fill', 'none');
      if (edge.played) {
        path.setAttribute('stroke', '#dcb458');
        path.setAttribute('stroke-width', '2.5');
        path.setAttribute('marker-end', 'url(#cg-arr-gold)');
      } else if (edge.isLoop) {
        path.setAttribute('stroke', '#dcb458');
        path.setAttribute('stroke-width', '1.6');
        path.setAttribute('stroke-dasharray', '6 4');
        path.setAttribute('stroke-opacity', edge.active ? '0.8' : '0.35');
        path.setAttribute('marker-end', 'url(#cg-arr-gold)');
      } else if (edge.active) {
        path.setAttribute('stroke', '#6aa9f8');
        path.setAttribute('stroke-width', '1.8');
        path.setAttribute('stroke-opacity', '0.82');
        path.setAttribute('marker-end', 'url(#cg-arr-blue)');
      } else {
        path.setAttribute('stroke', '#525b70');
        path.setAttribute('stroke-width', '1.4');
        path.setAttribute('stroke-dasharray', '4 3');
        path.setAttribute('marker-end', 'url(#cg-arr-dim)');
      }
      wiresSvg.append(path);
    }

    // Live drag-and-drop preview wire
    if (dragWire) {
      const dx = Math.max(40, Math.abs(dragEndX - dragWire.startX) * 0.45);
      const d = `M ${dragWire.startX} ${dragWire.startY} C ${dragWire.startX + dx} ${dragWire.startY}, ${dragEndX - dx} ${dragEndY}, ${dragEndX} ${dragEndY}`;
      const live = doc.createElementNS('http://www.w3.org/2000/svg', 'path');
      live.setAttribute('d', d);
      live.setAttribute('fill', 'none');
      live.setAttribute('stroke', '#dcb458');
      live.setAttribute('stroke-width', '2.6');
      live.setAttribute('stroke-dasharray', '5 3');
      live.setAttribute('marker-end', 'url(#cg-arr-gold)');
      wiresSvg.append(live);
    }
  }

  /** Helper to rename a card's node ID cleanly, preserving expanded state, custom position, and selection. */
  function commitRename(oldId: string, rawNewId: string) {
    const newId = renameNodeId(draft, oldId, rawNewId);
    if (!newId) return false;
    if (expandedCards.has(oldId)) {
      expandedCards.delete(oldId);
      expandedCards.add(newId);
    }
    const pos = customPos.get(oldId);
    if (pos) {
      customPos.delete(oldId);
      customPos.set(newId, pos);
    }
    if (selection && selection.kind !== 'external') {
      if (selection.cardId === oldId) selection = { ...selection, cardId: newId };
      if (selection.kind === 'line' && selection.nodeId === oldId) selection = { ...selection, nodeId: newId };
      if (selection.kind === 'option' && selection.choiceNodeId === oldId) selection = { ...selection, choiceNodeId: newId };
      if (selection.kind === 'branch' && selection.branchNodeId === oldId) selection = { ...selection, branchNodeId: newId };
    }
    for (const item of transcriptItems) {
      if (item.ref?.kind === 'line' && item.ref.nodeId === oldId) item.ref = { kind: 'line', nodeId: newId };
      else if (item.ref?.kind === 'option' && item.ref.choiceNodeId === oldId) {
        item.ref = { ...item.ref, choiceNodeId: newId };
      }
    }
    render();
    return true;
  }

  /** Renders a precondition list editor inside the bottom inspector. */
  function renderConditionsEditor(
    conditions: readonly Condition[],
    onChange: (next: Condition[]) => void,
  ): HTMLElement {
    const wrap = doc.createElement('div');
    wrap.className = 'conv-insp-conds';
    const picker = options.conditionPicker;
    const list = [...conditions];

    const rebuild = () => {
      wrap.replaceChildren();
      if (list.length === 0) {
        const none = doc.createElement('span');
        none.className = 'conv-insp-empty';
        none.textContent = 'Always available (no preconditions).';
        wrap.append(none);
      }
      list.forEach((cond, idx) => {
        const row = doc.createElement('div');
        row.className = 'conv-insp-cond-row';
        const picked = picker?.read(cond) ?? null;

        if (picker && picked) {
          const kindSel = doc.createElement('select');
          kindSel.className = 'conv-insp-select';
          for (const k of picker.kinds) {
            if (k.nested || k.number) continue;
            const o = doc.createElement('option');
            o.value = k.id;
            o.textContent = k.label;
            kindSel.append(o);
          }
          kindSel.value = picked.kind;

          const thingSel = doc.createElement('select');
          thingSel.className = 'conv-insp-select';
          const fillThings = (kindId: string, selectedThing?: string) => {
            thingSel.replaceChildren();
            const kDef = picker.kinds.find((k) => k.id === kindId);
            const things = kDef?.things ?? [];
            thingSel.hidden = things.length === 0;
            for (const th of things) {
              const o = doc.createElement('option');
              o.value = th.id;
              o.textContent = th.name;
              thingSel.append(o);
            }
            if (selectedThing && things.some((t) => t.id === selectedThing)) thingSel.value = selectedThing;
            else if (things[0]) thingSel.value = things[0].id;
          };
          fillThings(picked.kind, picked.thing);

          const commitCond = () => {
            const nextCond = picker.make({ kind: kindSel.value, ...(thingSel.hidden ? {} : { thing: thingSel.value }) });
            list[idx] = nextCond;
            onChange([...list]);
          };

          kindSel.addEventListener('change', () => {
            fillThings(kindSel.value, thingSel.value);
            commitCond();
          });
          thingSel.addEventListener('change', commitCond);
          row.append(kindSel, thingSel);
        } else {
          const label = doc.createElement('span');
          label.className = 'conv-cond-chip';
          label.textContent = picker ? picker.describe(cond) : describeCondition(cond);
          row.append(label);
        }

        const holds = allHold(options.content, simState, [cond]);
        const badge = doc.createElement('span');
        badge.className = `conv-tag ${holds ? 'green' : 'muted'}`;
        badge.textContent = holds ? 'true now' : 'false now';

        const rm = doc.createElement('button');
        rm.type = 'button';
        rm.className = 'conv-mini-btn danger';
        rm.textContent = '×';
        rm.setAttribute('aria-label', 'Remove precondition');
        rm.addEventListener('click', () => {
          list.splice(idx, 1);
          onChange([...list]);
          rebuild();
        });

        row.append(badge, rm);
        wrap.append(row);
      });

      if (picker) {
        const addBtn = doc.createElement('button');
        addBtn.type = 'button';
        addBtn.className = 'conv-add-opt';
        addBtn.textContent = '+ Add precondition';
        addBtn.addEventListener('click', () => {
          const firstKind = picker.kinds.find((k) => !k.nested && !k.number && (k.things?.length ?? 0) > 0);
          if (!firstKind) return;
          const created = picker.make({ kind: firstKind.id, thing: firstKind.things![0]!.id });
          list.push(created);
          onChange([...list]);
          rebuild();
        });
        wrap.append(addBtn);
      }
    };

    rebuild();
    return wrap;
  }

  /** Renders an effects list editor (addGoal, reachGoal, learn, set, give, closeChat, ...) inside the bottom inspector. */
  function renderEffectsEditor(
    effects: readonly Effect[],
    onChange: (next: Effect[]) => void,
  ): HTMLElement {
    const wrap = doc.createElement('div');
    wrap.className = 'conv-insp-conds';
    const picker = options.effectPicker;
    const list = [...effects];

    const rebuild = () => {
      wrap.replaceChildren();
      if (list.length === 0) {
        const none = doc.createElement('span');
        none.className = 'conv-insp-empty';
        none.textContent = 'No effects (add goals, learned facts, flags, or items).';
        wrap.append(none);
      }
      list.forEach((eff, idx) => {
        const row = doc.createElement('div');
        row.className = 'conv-insp-cond-row';
        const picked = picker?.read(eff) ?? null;

        if (picker && picked) {
          const kindSel = doc.createElement('select');
          kindSel.className = 'conv-insp-select';
          kindSel.setAttribute('aria-label', 'Effect kind');
          for (const k of picker.kinds) {
            if (k.nested) continue;
            const o = doc.createElement('option');
            o.value = k.id;
            o.textContent = k.label;
            kindSel.append(o);
          }
          kindSel.value = picked.kind;

          const thingSel = doc.createElement('select');
          thingSel.className = 'conv-insp-select';
          thingSel.setAttribute('aria-label', 'Effect target');

          const numInput = doc.createElement('input');
          numInput.type = 'number';
          numInput.step = '1';
          numInput.className = 'conv-insp-input';
          numInput.style.width = '70px';
          numInput.style.flex = '0 0 auto';

          const syncControls = (kindId: string, selectedThing?: string, selectedNum?: number) => {
            const kDef = picker.kinds.find((k) => k.id === kindId);
            const things = kDef?.things ?? [];
            thingSel.replaceChildren();
            thingSel.hidden = things.length === 0;
            for (const th of things) {
              const o = doc.createElement('option');
              o.value = th.id;
              o.textContent = th.name;
              thingSel.append(o);
            }
            if (selectedThing && things.some((t) => t.id === selectedThing)) thingSel.value = selectedThing;
            else if (things[0]) thingSel.value = things[0].id;

            numInput.hidden = !kDef?.number;
            numInput.value = selectedNum !== undefined ? String(selectedNum) : '1';
          };
          syncControls(picked.kind, picked.thing, picked.number);

          const commitEff = () => {
            const kDef = picker.kinds.find((k) => k.id === kindSel.value);
            const nextEff = picker.make({
              kind: kindSel.value,
              ...(!thingSel.hidden && thingSel.value ? { thing: thingSel.value } : {}),
              ...(kDef?.number ? { number: Math.trunc(Number(numInput.value || '0')) } : {}),
            });
            list[idx] = nextEff;
            onChange([...list]);
          };

          kindSel.addEventListener('change', () => {
            syncControls(kindSel.value, thingSel.value, Number(numInput.value || '1'));
            commitEff();
          });
          thingSel.addEventListener('change', commitEff);
          numInput.addEventListener('change', commitEff);
          row.append(kindSel, thingSel, numInput);
        } else {
          const label = doc.createElement('span');
          label.className = 'conv-eff-chip';
          label.textContent = picker ? picker.describe(eff) : describeEffect(eff);
          row.append(label);
        }

        const rm = doc.createElement('button');
        rm.type = 'button';
        rm.className = 'conv-mini-btn danger';
        rm.textContent = '×';
        rm.setAttribute('aria-label', 'Remove effect');
        rm.addEventListener('click', () => {
          list.splice(idx, 1);
          onChange([...list]);
          rebuild();
        });

        row.append(rm);
        wrap.append(row);
      });

      if (picker) {
        const addBtn = doc.createElement('button');
        addBtn.type = 'button';
        addBtn.className = 'conv-add-opt';
        addBtn.textContent = '+ Add effect (goal / learned / flag / item)';
        addBtn.addEventListener('click', () => {
          const preferred =
            picker.kinds.find((k) => k.id === 'learn' && (k.things?.length ?? 0) > 0) ??
            picker.kinds.find((k) => k.id === 'reachGoal' && (k.things?.length ?? 0) > 0) ??
            picker.kinds.find((k) => !k.nested && !k.number && (k.things?.length ?? 0) > 0);
          if (!preferred) return;
          const created = picker.make({ kind: preferred.id, ...(preferred.things?.[0] ? { thing: preferred.things[0].id } : {}) });
          list.push(created);
          onChange([...list]);
          rebuild();
        });
        wrap.append(addBtn);
      }
    };

    rebuild();
    return wrap;
  }

  /** Renders the docked Bottom Inspector for the currently selected entry. */
  function renderInspector() {
    if (!selection) {
      inspector.hidden = true;
      inspector.replaceChildren();
      return;
    }

    // Validate selection still exists in draft
    if ((selection.kind === 'line' || selection.kind === 'action') && !Object.hasOwn(draft.nodes, selection.nodeId)) {
      selection = null;
      inspector.hidden = true;
      return;
    }
    if (selection.kind === 'option') {
      const ch = draft.nodes[selection.choiceNodeId];
      if (ch?.type !== 'choice' || !ch.options[selection.optionIndex]) {
        selection = null;
        inspector.hidden = true;
        return;
      }
    }
    if (selection.kind === 'branch' && draft.nodes[selection.branchNodeId]?.type !== 'branch') {
      selection = null;
      inspector.hidden = true;
      return;
    }
    if (selection.kind === 'card' && !Object.hasOwn(draft.nodes, selection.cardId)) {
      selection = null;
      inspector.hidden = true;
      return;
    }

    inspector.hidden = false;
    inspector.replaceChildren();

    const head = doc.createElement('div');
    head.className = 'conv-insp-head';
    const titleLabel = doc.createElement('span');
    titleLabel.className = 'conv-insp-title';
    const headActions = doc.createElement('div');
    headActions.className = 'conv-insp-actions';

    const closeInsp = doc.createElement('button');
    closeInsp.type = 'button';
    closeInsp.className = 'conv-mini-btn';
    closeInsp.textContent = '×';
    closeInsp.setAttribute('aria-label', 'Close inspector');
    closeInsp.addEventListener('click', () => {
      selection = null;
      render();
    });

    const grid = doc.createElement('div');
    grid.className = 'conv-insp-grid';

    if (selection.kind === 'option') {
      const { choiceNodeId, optionIndex } = selection;
      const choiceNode = draft.nodes[choiceNodeId] as Extract<DialogueNode, { type: 'choice' }>;
      const opt = choiceNode.options[optionIndex]!;
      titleLabel.textContent = `Option #${optionIndex + 1} in ${choiceNodeId}`;

      const delBtn = doc.createElement('button');
      delBtn.type = 'button';
      delBtn.className = 'conv-graph-btn ghost';
      delBtn.textContent = 'Delete option';
      delBtn.disabled = choiceNode.options.length <= 1;
      if (delBtn.disabled) {
        delBtn.title = 'A choice must keep at least one option (delete the card instead)';
      }
      delBtn.addEventListener('click', () => {
        if (deleteChoiceOption(draft, choiceNodeId, optionIndex)) {
          onOptionDeleted(choiceNodeId, optionIndex);
          selection = null;
          render();
        }
      });
      headActions.append(delBtn, closeInsp);

      // Left column: generous textarea for option text
      const textCol = doc.createElement('div');
      textCol.className = 'conv-insp-col';
      const tLbl = doc.createElement('label');
      tLbl.className = 'conv-insp-label';
      tLbl.textContent = 'Player option text';
      const ta = doc.createElement('textarea');
      ta.className = 'conv-insp-textarea';
      ta.rows = 3;
      ta.value = opt.text;
      ta.setAttribute('aria-label', 'Selected option text');
      ta.addEventListener('input', () => {
        updateChoiceOption(draft, choiceNodeId, optionIndex, { text: ta.value });
        // Update inline preview and transcript sidebar without losing textarea focus
        const rowText = modal.querySelector(`[data-opt-key="${choiceNodeId}:${optionIndex}"] .conv-opt-preview`);
        if (rowText) rowText.textContent = ta.value;
        for (const el of trList.querySelectorAll(`[data-transcript-key="opt:${choiceNodeId}:${optionIndex}"] .conv-tr-text`)) {
          el.textContent = ta.value || '(empty)';
        }
      });
      textCol.append(tLbl, ta);

      // Middle column: preconditions
      const condCol = doc.createElement('div');
      condCol.className = 'conv-insp-col';
      const cLbl = doc.createElement('label');
      cLbl.className = 'conv-insp-label';
      cLbl.textContent = 'Preconditions (when)';
      condCol.append(
        cLbl,
        renderConditionsEditor(opt.when ?? [], (nextConds) => {
          updateChoiceOption(draft, choiceNodeId, optionIndex, { when: nextConds });
          render();
        }),
      );

      // Right column: result target dropdown + Open → button + Ask once toggle
      const resCol = doc.createElement('div');
      resCol.className = 'conv-insp-col';
      const rLbl = doc.createElement('label');
      rLbl.className = 'conv-insp-label';
      rLbl.textContent = 'Result (goes to)';

      const onceLabel = doc.createElement('label');
      onceLabel.className = 'conv-insp-check';
      const onceCb = doc.createElement('input');
      onceCb.type = 'checkbox';
      onceCb.checked = opt.once === true;
      onceCb.setAttribute('aria-label', "Ask once (can't say again)");
      onceCb.addEventListener('change', () => {
        updateChoiceOption(draft, choiceNodeId, optionIndex, { once: onceCb.checked });
        render();
      });
      const onceText = doc.createElement('span');
      onceText.textContent = "Ask once (can't say again)";
      onceLabel.append(onceCb, onceText);

      resCol.append(
        rLbl,
        makeTargetRow(
          opt.next,
          (val) => {
            if (val === '__new__') {
              const created = addNewCard(draft, 'line');
              updateChoiceOption(draft, choiceNodeId, optionIndex, { next: created });
              expandedCards.add(created);
            } else {
              updateChoiceOption(draft, choiceNodeId, optionIndex, { next: val === '' ? null : val });
            }
            render();
          },
          true,
        ),
        onceLabel,
      );

      grid.append(textCol, condCol, resCol);
    } else if (selection.kind === 'line') {
      const { nodeId } = selection;
      const lineNode = draft.nodes[nodeId] as Extract<DialogueNode, { type: 'line' }>;
      titleLabel.textContent = `Line · ${nodeId}`;

      const delBtn = doc.createElement('button');
      delBtn.type = 'button';
      delBtn.className = 'conv-graph-btn ghost';
      delBtn.textContent = 'Delete line';
      delBtn.addEventListener('click', () => {
        if (deleteNode(draft, nodeId)) {
          selection = null;
          render();
        }
      });
      headActions.append(delBtn, closeInsp);

      // Left: full-width textarea + speaker toggle
      const textCol = doc.createElement('div');
      textCol.className = 'conv-insp-col conv-insp-wide';
      const tHead = doc.createElement('div');
      tHead.className = 'conv-insp-row-head';
      const tLbl = doc.createElement('label');
      tLbl.className = 'conv-insp-label';
      tLbl.textContent = 'Spoken line';
      const spSel = makeSpeakerSelect(lineNode.speaker, false);
      spSel.style.width = 'auto';
      spSel.style.maxWidth = '220px';
      spSel.addEventListener('change', () => {
        setLineSpeaker(draft, nodeId, spSel.value as CharacterId | 'player');
        render();
      });
      tHead.append(tLbl, spSel);

      const ta = doc.createElement('textarea');
      ta.className = 'conv-insp-textarea';
      ta.rows = 3;
      ta.value = lineNode.text;
      ta.setAttribute('aria-label', 'Selected line text');
      ta.addEventListener('input', () => {
        updateLineText(draft, nodeId, ta.value);
        const preview = modal.querySelector(`[data-line-id="${nodeId}"] .conv-line-preview`);
        if (preview) preview.textContent = ta.value;
        for (const el of trList.querySelectorAll(`[data-transcript-key="line:${nodeId}"] .conv-tr-text`)) {
          el.textContent = ta.value || '(empty)';
        }
      });

      const animRow = doc.createElement('div');
      animRow.className = 'conv-insp-anim-row';

      const gestureField = doc.createElement('div');
      gestureField.className = 'conv-insp-anim-field';
      const gLbl = doc.createElement('label');
      gLbl.className = 'conv-insp-label';
      gLbl.textContent = 'Gesture (animation)';
      const gSel = doc.createElement('select');
      gSel.className = 'conv-insp-select';
      gSel.setAttribute('aria-label', 'Line gesture');
      const gNone = doc.createElement('option');
      gNone.value = '';
      gNone.textContent = '(none)';
      gSel.append(gNone);
      for (const g of GESTURES) {
        const o = doc.createElement('option');
        o.value = g;
        o.textContent = g;
        gSel.append(o);
      }
      gSel.value = lineNode.gesture ?? '';
      gSel.addEventListener('change', () => {
        setLineAnimation(draft, nodeId, { gesture: gSel.value ? (gSel.value as Gesture) : null });
        render();
      });
      gestureField.append(gLbl, gSel);

      const moodField = doc.createElement('div');
      moodField.className = 'conv-insp-anim-field';
      const mLbl = doc.createElement('label');
      mLbl.className = 'conv-insp-label';
      mLbl.textContent = 'Mood (expression)';
      const mSel = doc.createElement('select');
      mSel.className = 'conv-insp-select';
      mSel.setAttribute('aria-label', 'Line mood');
      const mNone = doc.createElement('option');
      mNone.value = '';
      mNone.textContent = '(none)';
      mSel.append(mNone);
      for (const m of MOODS) {
        const o = doc.createElement('option');
        o.value = m;
        o.textContent = m;
        mSel.append(o);
      }
      mSel.value = lineNode.mood ?? '';
      mSel.addEventListener('change', () => {
        setLineAnimation(draft, nodeId, { mood: mSel.value ? (mSel.value as Mood) : null });
        render();
      });
      moodField.append(mLbl, mSel);

      animRow.append(gestureField, moodField);
      textCol.append(tHead, ta, animRow);

      // Middle column: effects attached right after this line (goals, learned facts, flags, items)
      const fxCol = doc.createElement('div');
      fxCol.className = 'conv-insp-col';
      const fxLbl = doc.createElement('label');
      fxLbl.className = 'conv-insp-label';
      fxLbl.textContent = 'Effects (goals / learned / flags)';
      fxCol.append(
        fxLbl,
        renderEffectsEditor(getNodeEffects(draft, nodeId), (nextEffects) => {
          setNodeEffects(draft, nodeId, nextEffects);
          render();
        }),
      );

      // Right: Node ID rename + next target dropdown
      const metaCol = doc.createElement('div');
      metaCol.className = 'conv-insp-col';
      const idLbl = doc.createElement('label');
      idLbl.className = 'conv-insp-label';
      idLbl.textContent = 'Card / Node title (id)';
      const idInput = doc.createElement('input');
      idInput.type = 'text';
      idInput.className = 'conv-insp-input';
      idInput.value = nodeId;
      idInput.addEventListener('change', () => {
        if (!commitRename(nodeId, idInput.value)) idInput.value = nodeId;
      });

      const nLbl = doc.createElement('label');
      nLbl.className = 'conv-insp-label';
      nLbl.textContent = 'Result (goes to)';
      metaCol.append(
        idLbl,
        idInput,
        nLbl,
        makeTargetRow(
          lineNode.next,
          (val) => {
            if (val === '__new__') {
              const created = addNewCard(draft, 'line');
              lineNode.next = created;
              expandedCards.add(created);
            } else {
              lineNode.next = val === '' ? null : val;
            }
            render();
          },
          true,
        ),
      );

      textCol.className = 'conv-insp-col';
      grid.append(textCol, fxCol, metaCol);
    } else if (selection.kind === 'action') {
      const { nodeId } = selection;
      const actNode = draft.nodes[nodeId] as Extract<DialogueNode, { type: 'action' }>;
      titleLabel.textContent = `Effects · ${nodeId}`;
      const delBtn = doc.createElement('button');
      delBtn.type = 'button';
      delBtn.className = 'conv-graph-btn ghost';
      delBtn.textContent = 'Delete effects node';
      delBtn.addEventListener('click', () => {
        if (deleteNode(draft, nodeId)) {
          selection = null;
          render();
        }
      });
      headActions.append(delBtn, closeInsp);

      const fxCol = doc.createElement('div');
      fxCol.className = 'conv-insp-col conv-insp-wide';
      const fxLbl = doc.createElement('label');
      fxLbl.className = 'conv-insp-label';
      fxLbl.textContent = 'Effects (add/complete goals, learn facts, set flags, give items)';
      fxCol.append(
        fxLbl,
        renderEffectsEditor(actNode.effects, (nextEffects) => {
          setNodeEffects(draft, nodeId, nextEffects);
          render();
        }),
      );

      const metaCol = doc.createElement('div');
      metaCol.className = 'conv-insp-col';
      const nLbl = doc.createElement('label');
      nLbl.className = 'conv-insp-label';
      nLbl.textContent = 'Result (goes to)';
      metaCol.append(
        nLbl,
        makeTargetRow(
          actNode.next,
          (val) => {
            if (val === '__new__') {
              const created = addNewCard(draft, 'line');
              actNode.next = created;
              expandedCards.add(created);
            } else {
              actNode.next = val === '' ? null : val;
            }
            render();
          },
          true,
        ),
      );

      grid.append(fxCol, metaCol);
    } else if (selection.kind === 'branch') {
      const { branchNodeId } = selection;
      const bNode = draft.nodes[branchNodeId] as Extract<DialogueNode, { type: 'branch' }>;
      titleLabel.textContent = `If Branch · ${branchNodeId}`;
      headActions.append(closeInsp);

      const condCol = doc.createElement('div');
      condCol.className = 'conv-insp-col conv-insp-wide';
      const cLbl = doc.createElement('label');
      cLbl.className = 'conv-insp-label';
      cLbl.textContent = 'Branch preconditions (if all hold → THEN, else → ELSE)';
      condCol.append(
        cLbl,
        renderConditionsEditor(bNode.if, (nextConds) => {
          bNode.if = nextConds;
          render();
        }),
      );

      const armsCol = doc.createElement('div');
      armsCol.className = 'conv-insp-col';
      for (const arm of ['then', 'else'] as const) {
        const lbl = doc.createElement('label');
        lbl.className = 'conv-insp-label';
        lbl.textContent = `${arm.toUpperCase()} goes to`;
        armsCol.append(
          lbl,
          makeTargetRow(bNode[arm], (val) => {
            bNode[arm] = val === '' ? null : val;
            render();
          }),
        );
      }
      grid.append(condCol, armsCol);
    } else if (selection.kind === 'external') {
      const { transcriptIndex } = selection;
      const item = transcriptItems[transcriptIndex];
      if (!item) {
        selection = null;
        inspector.hidden = true;
        return;
      }
      titleLabel.textContent = `Intro / Room line · ${item.fallbackBy ? options.name(item.fallbackBy) : 'Line'}`;
      headActions.append(closeInsp);

      const textCol = doc.createElement('div');
      textCol.className = 'conv-insp-col conv-insp-wide';
      const tLbl = doc.createElement('label');
      tLbl.className = 'conv-insp-label';
      tLbl.textContent = 'Spoken line (from room interaction before this chat)';
      const ta = doc.createElement('textarea');
      ta.className = 'conv-insp-textarea';
      ta.rows = 3;
      ta.value = item.externalText ?? item.fallbackText;
      ta.setAttribute('aria-label', 'Selected external line text');
      ta.addEventListener('input', () => {
        item.externalText = ta.value;
        for (const el of trList.querySelectorAll(`[data-transcript-key="ext:${transcriptIndex}"] .conv-tr-text`)) {
          el.textContent = ta.value || '(empty)';
        }
      });
      textCol.append(tLbl, ta);

      const noteCol = doc.createElement('div');
      noteCol.className = 'conv-insp-col';
      const noteP = doc.createElement('p');
      noteP.className = 'conv-insp-empty';
      noteP.textContent = 'This line is spoken by a room interaction right before the conversation tree starts. Edits are saved directly to Annie when you click Save.';
      noteCol.append(noteP);

      grid.append(textCol, noteCol);
    } else {
      // Card-level selection (rename card title & delete card)
      const { cardId } = selection;
      const cardObj = currentCards.find((c) => c.id === cardId);
      titleLabel.textContent = `Card · ${cardId}`;
      const delCardBtn = doc.createElement('button');
      delCardBtn.type = 'button';
      delCardBtn.className = 'conv-graph-btn ghost';
      delCardBtn.textContent = 'Delete card';
      delCardBtn.disabled = !cardObj || currentCards.length <= 1;
      delCardBtn.addEventListener('click', () => {
        if (cardObj && deleteCard(draft, cardObj.nodeIds)) {
          expandedCards.delete(cardId);
          customPos.delete(cardId);
          selection = null;
          render();
        }
      });
      headActions.append(delCardBtn, closeInsp);

      const idCol = doc.createElement('div');
      idCol.className = 'conv-insp-col';
      const idLbl = doc.createElement('label');
      idLbl.className = 'conv-insp-label';
      idLbl.textContent = 'Card title (node id)';
      const idInput = doc.createElement('input');
      idInput.type = 'text';
      idInput.className = 'conv-insp-input';
      idInput.value = cardId;
      idInput.setAttribute('aria-label', 'Card title');
      idInput.addEventListener('change', () => {
        if (!commitRename(cardId, idInput.value)) idInput.value = cardId;
      });
      idCol.append(idLbl, idInput);

      const hintCol = doc.createElement('div');
      hintCol.className = 'conv-insp-col conv-insp-wide';
      const h = doc.createElement('p');
      h.className = 'conv-insp-empty';
      h.textContent = 'Expand the card (▸) to see its lines and options, click any line or option to edit its text & preconditions here, or drag ● from a port to connect arrows.';
      hintCol.append(h);

      grid.append(idCol, hintCol);
    }

    head.append(titleLabel, headActions);
    inspector.append(head, grid);
  }

  function buildCardElement(card: BeatCard, inOutline: boolean): HTMLElement {
    const isExpanded = inOutline || expandedCards.has(card.id);
    const el = doc.createElement('article');
    el.dataset.cardId = card.id;

    const cardPlayed = card.nodeIds.some((nid) => {
      const n = draft.nodes[nid];
      return (n?.type === 'line' && playedTexts.has(n.text)) || (n?.type === 'choice' && n.options.some((o) => playedTexts.has(o.text)));
    });
    const isSelected = selection !== null && selection.kind !== 'external' && selection.cardId === card.id;
    el.className =
      `conv-card${isExpanded ? ' expanded' : ' collapsed'}` +
      `${cardPlayed ? ' active-card' : ''}` +
      `${card.kind === 'branch' ? ' branch-card' : ''}` +
      `${isSelected ? ' selected-card' : ''}`;
    if (!inOutline) {
      el.style.left = `${card.x}px`;
      el.style.top = `${card.y}px`;
    }

    if (!inOutline && card.inCount > 0) {
      const inPort = doc.createElement('span');
      inPort.className = `conv-port-in${card.id === draft.entry ? ' gold' : ''}`;
      el.append(inPort);
    }

    // Card header: chevron + editable title + compact badges + drag handle
    const head = doc.createElement('div');
    head.className = 'conv-card-head';

    const leftGroup = doc.createElement('div');
    leftGroup.className = 'conv-card-head-left';

    if (!inOutline) {
      const chev = doc.createElement('button');
      chev.type = 'button';
      chev.className = 'conv-chev-btn';
      chev.textContent = isExpanded ? '▾' : '▸';
      chev.setAttribute('aria-label', `${isExpanded ? 'Collapse' : 'Expand'} ${card.id}`);
      chev.addEventListener('click', (e) => {
        e.stopPropagation();
        if (expandedCards.has(card.id)) expandedCards.delete(card.id);
        else expandedCards.add(card.id);
        render();
      });
      leftGroup.append(chev);
    }

    const titleInput = doc.createElement('input');
    titleInput.type = 'text';
    titleInput.className = 'conv-card-title-input';
    titleInput.value = card.id;
    titleInput.setAttribute('aria-label', `Card title: ${card.id}`);
    titleInput.addEventListener('pointerdown', (e) => e.stopPropagation());
    titleInput.addEventListener('focus', () => {
      if (!selection || selection.kind === 'external' || selection.cardId !== card.id) {
        selection = { kind: 'card', cardId: card.id };
        renderInspector();
      }
    });
    titleInput.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') titleInput.blur();
    });
    titleInput.addEventListener('change', () => {
      if (!commitRename(card.id, titleInput.value)) titleInput.value = card.id;
    });
    leftGroup.append(titleInput);

    const badges = doc.createElement('span');
    badges.className = 'conv-card-badges';
    if (card.id === draft.entry) {
      const b = doc.createElement('span');
      b.className = 'conv-tag gold';
      b.textContent = 'entry';
      badges.append(b);
    }
    if (cardPlayed) {
      const b = doc.createElement('span');
      b.className = 'conv-tag green';
      b.textContent = 'played';
      badges.append(b);
    }
    if (!isExpanded) {
      const summary = doc.createElement('span');
      summary.className = 'conv-tag muted';
      const last = draft.nodes[card.nodeIds.at(-1)!];
      summary.textContent =
        last?.type === 'choice'
          ? `${last.options.length} opts`
          : last?.type === 'branch'
            ? 'if'
            : `${card.nodeIds.length} ${card.nodeIds.length === 1 ? 'line' : 'lines'}`;
      badges.append(summary);
    }
    if (currentCards.length > 1) {
      const delCard = doc.createElement('button');
      delCard.type = 'button';
      delCard.className = 'conv-mini-btn danger';
      delCard.textContent = '×';
      delCard.title = `Delete card ${card.id}`;
      delCard.setAttribute('aria-label', `Delete card ${card.id}`);
      delCard.addEventListener('pointerdown', (e) => e.stopPropagation());
      delCard.addEventListener('click', (e) => {
        e.stopPropagation();
        if (deleteCard(draft, card.nodeIds)) {
          expandedCards.delete(card.id);
          customPos.delete(card.id);
          if (selection && selection.kind !== 'external' && selection.cardId === card.id) selection = null;
          render();
        }
      });
      badges.append(delCard);
    }
    head.append(leftGroup, badges);

    // Collapsed linear card: expose draggable output port right on the header
    const lastNode = draft.nodes[card.nodeIds.at(-1)!];
    if (!inOutline && !isExpanded && lastNode && (lastNode.type === 'line' || lastNode.type === 'action')) {
      const outPort = doc.createElement('span');
      outPort.className = 'conv-port-out loop';
      outPort.title = 'Drag to connect to another card (or drop on canvas to Leave)';
      outPort.addEventListener('pointerdown', (e) =>
        beginWireDrag(e, { kind: 'next', cardId: card.id, nodeId: lastNode.id }),
      );
      head.append(outPort);
      portEls.set(`${card.id}:next`, head);
    }

    // Drag card by header (or click to select)
    if (!inOutline) {
      head.addEventListener('pointerdown', (e) => {
        if ((e.target as HTMLElement).closest('button, input, .conv-port-out')) return;
        e.stopPropagation();
        const startX = e.clientX;
        const startY = e.clientY;
        const origX = card.x;
        const origY = card.y;
        let moved = false;
        const onMove = (ev: PointerEvent) => {
          const dx = ev.clientX - startX;
          const dy = ev.clientY - startY;
          if (Math.abs(dx) > 3 || Math.abs(dy) > 3) moved = true;
          card.x = Math.round(origX + dx / zoom);
          card.y = Math.round(origY + dy / zoom);
          customPos.set(card.id, { x: card.x, y: card.y });
          el.style.left = `${card.x}px`;
          el.style.top = `${card.y}px`;
          drawWires();
        };
        const onUp = () => {
          doc.removeEventListener('pointermove', onMove);
          doc.removeEventListener('pointerup', onUp);
          if (!moved) {
            selection = { kind: 'card', cardId: card.id };
            render();
          }
        };
        doc.addEventListener('pointermove', onMove);
        doc.addEventListener('pointerup', onUp);
      });
    }

    el.append(head);
    if (!isExpanded) return el;

    // Expanded body: clean spacious rows, NO target <select> boxes inside cards (drag ● ports instead!)
    const bodyEl = doc.createElement('div');
    bodyEl.className = 'conv-card-body';

    const linearCount = card.nodeIds.filter((id) => {
      const n = draft.nodes[id];
      return n?.type === 'line' || n?.type === 'action';
    }).length;

    /** Starts pointer-based drag-to-reorder for a chat line inside this card. */
    const beginLineReorder = (e: PointerEvent, fromNodeId: string, sourceRow: HTMLElement) => {
      e.stopPropagation();
      e.preventDefault();
      sourceRow.classList.add('dragging');
      let targetRow: HTMLElement | null = null;
      let targetPos: 'before' | 'after' = 'before';

      const clearTarget = () => {
        targetRow?.classList.remove('drag-over-above', 'drag-over-below');
        targetRow = null;
      };

      const onMove = (ev: PointerEvent) => {
        const rows = [...bodyEl.querySelectorAll<HTMLElement>('.conv-line-row[data-line-id]')];
        let hit: HTMLElement | null = null;
        let pos: 'before' | 'after' = 'before';
        for (const r of rows) {
          const rect = r.getBoundingClientRect();
          if (ev.clientY >= rect.top - 4 && ev.clientY <= rect.bottom + 4) {
            hit = r;
            pos = ev.clientY < rect.top + rect.height / 2 ? 'before' : 'after';
            break;
          }
        }
        clearTarget();
        if (hit && hit.dataset.lineId !== fromNodeId) {
          targetRow = hit;
          targetPos = pos;
          targetRow.classList.add(pos === 'before' ? 'drag-over-above' : 'drag-over-below');
        }
      };

      const onUp = () => {
        doc.removeEventListener('pointermove', onMove);
        doc.removeEventListener('pointerup', onUp);
        sourceRow.classList.remove('dragging');
        const toId = targetRow?.dataset.lineId;
        const pos = targetPos;
        clearTarget();
        if (!toId || toId === fromNodeId) return;
        const oldHead = card.id;
        const newHead = reorderCardLine(draft, card.nodeIds, fromNodeId, toId, pos);
        if (!newHead) return;
        if (newHead !== oldHead) {
          if (expandedCards.has(oldHead)) {
            expandedCards.delete(oldHead);
            expandedCards.add(newHead);
          }
          const savedPos = customPos.get(oldHead);
          if (savedPos) {
            customPos.delete(oldHead);
            customPos.set(newHead, savedPos);
          }
          if (pinnedNodes.has(oldHead)) {
            pinnedNodes.delete(oldHead);
            pinnedNodes.add(newHead);
          }
          if (selection && selection.kind !== 'external' && selection.cardId === oldHead) {
            selection = { ...selection, cardId: newHead };
          }
        }
        render();
      };

      doc.addEventListener('pointermove', onMove);
      doc.addEventListener('pointerup', onUp);
    };

    for (const nid of card.nodeIds) {
      const node = draft.nodes[nid];
      if (!node) continue;

      if (node.type === 'line') {
        const row = doc.createElement('div');
        row.dataset.lineId = nid;
        const rowSelected = selection?.kind === 'line' && selection.nodeId === nid;
        row.className = `conv-line-row${rowSelected ? ' selected-row' : ''}`;
        row.addEventListener('click', () => {
          selection = { kind: 'line', cardId: card.id, nodeId: nid };
          render();
        });

        if (linearCount > 1) {
          const dragHandle = doc.createElement('span');
          dragHandle.className = 'conv-line-drag';
          dragHandle.textContent = '⋮⋮';
          dragHandle.title = 'Drag to reorder line';
          dragHandle.setAttribute('aria-label', `Reorder line ${nid}`);
          dragHandle.addEventListener('pointerdown', (e) => beginLineReorder(e, nid, row));
          row.append(dragHandle);
        }

        const spSel = makeSpeakerSelect(node.speaker, true);
        spSel.title = 'Choose who speaks this line';
        spSel.addEventListener('pointerdown', (e) => e.stopPropagation());
        spSel.addEventListener('click', (e) => e.stopPropagation());
        spSel.addEventListener('change', (e) => {
          e.stopPropagation();
          setLineSpeaker(draft, nid, spSel.value as CharacterId | 'player');
          render();
        });

        const textSpan = doc.createElement('span');
        textSpan.className = 'conv-line-preview';
        textSpan.textContent = node.text || '(empty line)';

        const addBelow = doc.createElement('button');
        addBelow.type = 'button';
        addBelow.className = 'conv-mini-btn';
        addBelow.textContent = '+';
        addBelow.title = 'Insert line below';
        addBelow.setAttribute('aria-label', `Insert line after ${nid}`);
        addBelow.addEventListener('click', (e) => {
          e.stopPropagation();
          const nextSpeaker = node.speaker === 'player' ? draft.character : 'player';
          const created = addLineAfter(draft, nid, nextSpeaker, '');
          if (created) selection = { kind: 'line', cardId: card.id, nodeId: created };
          render();
        });

        const delLine = doc.createElement('button');
        delLine.type = 'button';
        delLine.className = 'conv-mini-btn danger';
        delLine.textContent = '×';
        delLine.title = 'Delete line';
        delLine.setAttribute('aria-label', `Delete line ${nid}`);
        delLine.addEventListener('click', (e) => {
          e.stopPropagation();
          if (deleteNode(draft, nid)) render();
        });

        row.append(spSel, textSpan);
        if (node.gesture) {
          const gTag = doc.createElement('span');
          gTag.className = 'conv-tag muted';
          gTag.textContent = node.gesture;
          gTag.title = `Gesture: ${node.gesture}`;
          row.append(gTag);
        }
        if (node.mood) {
          const mTag = doc.createElement('span');
          mTag.className = 'conv-tag muted';
          mTag.textContent = node.mood;
          mTag.title = `Mood: ${node.mood}`;
          row.append(mTag);
        }
        row.append(addBelow, delLine);
        bodyEl.append(row);
      } else if (node.type === 'action') {
        const fxRow = doc.createElement('div');
        const actSelected = selection?.kind === 'action' && selection.nodeId === nid;
        fxRow.className = `conv-effects-row${actSelected ? ' selected-row' : ''}`;
        fxRow.style.cursor = 'pointer';
        fxRow.title = 'Click to edit effects (goals, learned facts, flags, items)';
        fxRow.addEventListener('click', () => {
          selection = { kind: 'action', cardId: card.id, nodeId: nid };
          render();
        });
        for (const eff of node.effects) {
          const chip = doc.createElement('span');
          chip.className = 'conv-eff-chip';
          chip.textContent = describeEffect(eff);
          fxRow.append(chip);
        }
        if (node.effects.length === 0) {
          const empty = doc.createElement('span');
          empty.className = 'conv-tag muted';
          empty.textContent = '+ Click to add effects';
          fxRow.append(empty);
        }
        bodyEl.append(fxRow);
      } else if (node.type === 'branch') {
        const condsRow = doc.createElement('div');
        condsRow.className = 'conv-effects-row';
        condsRow.style.cursor = 'pointer';
        condsRow.addEventListener('click', () => {
          selection = { kind: 'branch', cardId: card.id, branchNodeId: nid };
          render();
        });
        for (const c of node.if) {
          const chip = doc.createElement('span');
          chip.className = 'conv-cond-chip';
          chip.textContent = describeCondition(c);
          condsRow.append(chip);
        }
        if (node.if.length === 0) {
          const chip = doc.createElement('span');
          chip.className = 'conv-tag muted';
          chip.textContent = 'Click to add conditions';
          condsRow.append(chip);
        }
        bodyEl.append(condsRow);

        const arms = doc.createElement('div');
        arms.className = 'conv-choices';
        for (const arm of ['then', 'else'] as const) {
          const armRow = doc.createElement('div');
          armRow.className = 'conv-opt-row';
          armRow.addEventListener('click', () => {
            selection = { kind: 'branch', cardId: card.id, branchNodeId: nid };
            render();
          });
          const badge = doc.createElement('span');
          badge.className = `conv-tag ${arm === 'then' ? 'green' : 'muted'}`;
          badge.textContent = arm.toUpperCase();
          const destText = doc.createElement('span');
          destText.className = 'conv-opt-preview';
          destText.textContent = node[arm] ? `→ ${node[arm]}` : '(Leave)';
          armRow.append(badge, destText);
          if (!inOutline) {
            const outPort = doc.createElement('span');
            outPort.className = 'conv-port-out blue';
            outPort.title = 'Drag to connect to another card';
            outPort.addEventListener('pointerdown', (e) =>
              beginWireDrag(e, { kind: 'branch', cardId: card.id, branchNodeId: nid, arm }),
            );
            armRow.append(outPort);
            portEls.set(`${card.id}:${arm}`, armRow);
          }
          arms.append(armRow);
        }
        bodyEl.append(arms);
      } else if (node.type === 'choice') {
        const choicesWrap = doc.createElement('div');
        choicesWrap.className = 'conv-choices';

        node.options.forEach((opt, idx) => {
          const holds = allHold(options.content, simState, opt.when);
          const optPlayed = playedTexts.has(opt.text);
          const optSelected = selection?.kind === 'option' && selection.choiceNodeId === nid && selection.optionIndex === idx;
          const optRow = doc.createElement('div');
          optRow.dataset.optKey = `${nid}:${idx}`;
          optRow.className =
            `conv-opt-row${optPlayed ? ' opt-active' : ''}${!holds ? ' opt-dim' : ''}${optSelected ? ' selected-row' : ''}`;
          optRow.addEventListener('click', () => {
            selection = { kind: 'option', cardId: card.id, choiceNodeId: nid, optionIndex: idx };
            render();
          });

          const num = doc.createElement('span');
          num.className = 'conv-opt-num';
          num.textContent = String(idx + 1);

          const textWrap = doc.createElement('div');
          textWrap.className = 'conv-opt-content';
          const optPreview = doc.createElement('span');
          optPreview.className = 'conv-opt-preview';
          optPreview.textContent = opt.text || '(empty option)';
          textWrap.append(optPreview);

          if (opt.when && opt.when.length > 0) {
            const cond = doc.createElement('span');
            cond.className = `conv-cond-chip${holds ? '' : ' false'}`;
            cond.textContent = opt.when.map(describeCondition).join(' · ');
            textWrap.append(cond);
          }

          const delOpt = doc.createElement('button');
          delOpt.type = 'button';
          delOpt.className = 'conv-mini-btn danger';
          delOpt.textContent = '×';
          delOpt.disabled = node.options.length <= 1;
          delOpt.title = delOpt.disabled
            ? 'A choice must keep at least one option (delete the card instead)'
            : 'Delete option';
          delOpt.setAttribute('aria-label', `Delete option "${opt.text}"`);
          delOpt.addEventListener('click', (e) => {
            e.stopPropagation();
            if (deleteChoiceOption(draft, nid, idx)) {
              onOptionDeleted(nid, idx);
              if (selection?.kind === 'option' && selection.choiceNodeId === nid && selection.optionIndex === idx) {
                selection = null;
              }
              render();
            }
          });

          optRow.append(num, textWrap);
          if (opt.once) {
            const onceTag = doc.createElement('span');
            onceTag.className = 'conv-tag gold';
            onceTag.textContent = 'once';
            onceTag.title = "Ask once (can't say again)";
            optRow.append(onceTag);
          }
          if (opt.next === null) {
            const lv = doc.createElement('span');
            lv.className = 'conv-tag muted';
            lv.textContent = 'Leave';
            optRow.append(lv);
          }
          optRow.append(delOpt);

          if (!inOutline) {
            const outPort = doc.createElement('span');
            outPort.className = `conv-port-out${optPlayed ? ' gold' : opt.next === null ? '' : ' blue'}`;
            outPort.title = 'Drag to connect to another card (or drop on canvas to Leave)';
            outPort.addEventListener('pointerdown', (e) =>
              beginWireDrag(e, { kind: 'option', cardId: card.id, choiceNodeId: nid, optionIndex: idx }),
            );
            optRow.append(outPort);
            portEls.set(`${card.id}:opt-${idx}`, optRow);
          }
          choicesWrap.append(optRow);
        });

        const addOptBtn = doc.createElement('button');
        addOptBtn.type = 'button';
        addOptBtn.className = 'conv-add-opt';
        addOptBtn.textContent = '+ Add option';
        addOptBtn.addEventListener('click', () => {
          const added = addChoiceOption(draft, nid, 'New option...', '__new__');
          if (added) {
            if (added.createdNodeId) expandedCards.add(added.createdNodeId);
            selection = { kind: 'option', cardId: card.id, choiceNodeId: nid, optionIndex: added.optionIndex };
          }
          render();
        });
        choicesWrap.append(addOptBtn);
        bodyEl.append(choicesWrap);
      }
    }

    el.append(bodyEl);

    // Footer for linear beat cards: clean drag port instead of a dropdown
    if (lastNode && (lastNode.type === 'line' || lastNode.type === 'action')) {
      const foot = doc.createElement('div');
      foot.className = 'conv-card-foot';
      const label = doc.createElement('span');
      label.textContent = lastNode.next ? `→ ${lastNode.next}` : '(Ends chat)';
      foot.append(label);
      if (!inOutline) {
        const outPort = doc.createElement('span');
        outPort.className = 'conv-port-out loop';
        outPort.title = 'Drag to connect to another card (or drop on canvas to end chat)';
        outPort.addEventListener('pointerdown', (e) =>
          beginWireDrag(e, { kind: 'next', cardId: card.id, nodeId: lastNode.id }),
        );
        foot.append(outPort);
        portEls.set(`${card.id}:next`, foot);
      }
      el.append(foot);
    }

    return el;
  }

  function render() {
    const graph = buildConversationGraph(draft, options.content, simState, playedTexts, expandedCards, {
      reachableOnly,
      pinnedNodes,
    });
    currentCardOfNode = graph.cardOfNode;
    currentCards = graph.cards.map((c) => {
      const saved = customPos.get(c.id);
      return saved ? { ...c, x: saved.x, y: saved.y } : c;
    });
    currentEdges = graph.edges;
    cardEls.clear();
    portEls.clear();

    stageTab.textContent = reachableOnly ? `This stage (${currentCards.length})` : 'This stage';
    allTab.textContent = `All (${graph.totalCards})`;

    const allExpanded = currentCards.length > 0 && currentCards.every((c) => expandedCards.has(c.id));
    expandAllBtn.textContent = allExpanded ? 'Collapse all' : 'Expand all';

    if (viewMode === 'graph') {
      canvasWrap.hidden = false;
      outlineWrap.hidden = true;
      cardsLayer.replaceChildren();
      for (const card of currentCards) {
        const el = buildCardElement(card, false);
        cardEls.set(card.id, el);
        cardsLayer.append(el);
      }
      applyTransform();
      const raf = doc.defaultView?.requestAnimationFrame ?? ((fn: () => void) => setTimeout(fn, 0));
      raf(() => drawWires());
    } else {
      canvasWrap.hidden = true;
      outlineWrap.hidden = false;
      outlineWrap.replaceChildren();
      for (const card of currentCards) {
        outlineWrap.append(buildCardElement(card, true));
      }
    }

    renderTranscriptSidebar();
    renderInspector();
  }

  // Header button handlers
  expandAllBtn.addEventListener('click', () => {
    const allExpanded = currentCards.length > 0 && currentCards.every((c) => expandedCards.has(c.id));
    if (allExpanded) expandedCards.clear();
    else for (const c of currentCards) expandedCards.add(c.id);
    render();
  });

  graphTab.addEventListener('click', () => {
    viewMode = 'graph';
    graphTab.classList.add('active');
    outlineTab.classList.remove('active');
    render();
  });
  outlineTab.addEventListener('click', () => {
    viewMode = 'outline';
    outlineTab.classList.add('active');
    graphTab.classList.remove('active');
    render();
  });

  stageTab.addEventListener('click', () => {
    reachableOnly = true;
    stageTab.classList.add('active');
    allTab.classList.remove('active');
    render();
  });
  allTab.addEventListener('click', () => {
    reachableOnly = false;
    allTab.classList.add('active');
    stageTab.classList.remove('active');
    render();
  });

  autoLayoutBtn.addEventListener('click', () => {
    customPos.clear();
    panX = 0;
    panY = 0;
    zoom = 1;
    render();
  });

  const close = () => {
    doc.removeEventListener('keydown', onKey, true);
    backdrop.remove();
  };

  const onKey = (event: KeyboardEvent) => {
    if (event.key !== 'Escape') return;
    event.stopPropagation();
    close();
  };
  doc.addEventListener('keydown', onKey, true);
  modal.addEventListener('keydown', (event) => event.stopPropagation());

  closeBtn.addEventListener('click', close);
  replayBtn.addEventListener('click', () => {
    close();
    options.replay?.();
  });

  /** Checks that `draft` will pass Punland's conversation validator before saving to Annie. */
  function validateDraft(): string | null {
    for (const node of Object.values(draft.nodes)) {
      if (node.type === 'choice') {
        if (node.options.length === 0) {
          return `Can't save: choice "${node.id}" must have at least one option.`;
        }
        const emptyIdx = node.options.findIndex((o) => o.text.trim() === '');
        if (emptyIdx >= 0) {
          return `Can't save: option #${emptyIdx + 1} in "${node.id}" is empty.`;
        }
      } else if (node.type === 'line' && node.text.trim() === '') {
        return `Can't save: line "${node.id}" is empty.`;
      }
    }
    return null;
  }

  const doSave = async (andReplay: boolean) => {
    const invalid = validateDraft();
    if (invalid) {
      statusEl.textContent = invalid;
      return;
    }
    saveBtn.disabled = true;
    saveReplayBtn.disabled = true;
    statusEl.textContent = 'Saving…';
    try {
      let problem = await options.save(cloneConversation(draft));
      if (problem === null && options.saveExternalLine) {
        for (const item of transcriptItems) {
          if (item.ref !== null) continue;
          const nextText = item.externalText?.trim();
          if (!nextText || nextText === item.fallbackText.trim()) continue;
          const extProblem = await options.saveExternalLine(item.fallbackText, nextText);
          if (extProblem !== null) {
            problem = extProblem;
            break;
          }
          item.fallbackText = nextText;
          item.externalText = nextText;
        }
      }
      saveBtn.disabled = false;
      saveReplayBtn.disabled = false;
      if (problem === null) {
        statusEl.textContent = 'Saved to Annie.';
        if (andReplay && options.replay) {
          close();
          options.replay();
        }
      } else {
        statusEl.textContent = problem;
      }
    } catch {
      saveBtn.disabled = false;
      saveReplayBtn.disabled = false;
      statusEl.textContent = 'Not saved: something went wrong.';
    }
  };

  saveBtn.addEventListener('click', () => void doSave(false));
  saveReplayBtn.addEventListener('click', () => void doSave(true));

  host.append(backdrop);
  render();
  return { close };
}
