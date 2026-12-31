import {
  allHold,
  type Condition,
  type Content,
  type Conversation,
  type DialogueNode,
  type Effect,
  type GameState,
  type NodeNext,
} from '../../domain';
import {
  addChoiceOption,
  addLineAfter,
  addNewCard,
  type BeatCard,
  buildConversationGraph,
  cloneConversation,
  deleteChoiceOption,
  deleteNode,
  type GraphEdge,
  toggleLineSpeaker,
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
  /** Display name helper (`'player'` -> protagonist name, character id -> character name). */
  name(by: string): string;
  /** Saves the edited conversation to Annie (and updates in-memory content). Returns null on success or an error string. */
  save(conversation: Conversation): Promise<string | null>;
  /** Optional replay callback so "Replay chat" and "Save & Replay" work directly from the editor. */
  replay?(): void;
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
 * Edits `Conversation` objects directly (lines, speakers, choice options, targets/loops, new cards)
 * and saves them back to Annie with optional instant hot-replay.
 */
export function openConversationGraphEditor(
  doc: Document,
  host: HTMLElement,
  options: ConversationGraphEditorOptions,
): { close(): void } {
  const draft = cloneConversation(options.conversation);
  const playedTexts = new Set(options.playedLines ?? []);
  let viewMode: 'graph' | 'outline' = 'graph';
  let zoom = 1;
  let panX = 0;
  let panY = 0;

  // Custom dragged card positions (cleared on Auto-layout)
  const customPos = new Map<string, { x: number; y: number }>();

  // Simulated state overrides for previewing gated branches live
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

  headerLeft.append(titleEl, idPill, seg, stateBadge);

  const headerRight = doc.createElement('div');
  headerRight.className = 'conv-graph-header-actions';

  const statusEl = doc.createElement('span');
  statusEl.className = 'conv-graph-status';
  statusEl.setAttribute('role', 'status');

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

  headerRight.append(statusEl, autoLayoutBtn, replayBtn, saveReplayBtn, saveBtn, closeBtn);
  header.append(headerLeft, headerRight);

  // Body: Graph canvas + Outline container
  const body = doc.createElement('div');
  body.className = 'conv-graph-body';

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
    '<span><i class="leg-blue"></i>Forward branch</span>' +
    '<span><i class="leg-loop"></i>Loop back</span>' +
    '<span><i class="leg-dim"></i>Gated (false)</span>';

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
  ] as const) {
    const b = doc.createElement('button');
    b.type = 'button';
    b.className = 'conv-graph-menu-item';
    b.textContent = label;
    b.addEventListener('click', () => {
      newCardPop.hidden = true;
      addNewCard(draft, kind);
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

  body.append(canvasWrap, outlineWrap);
  modal.append(header, body);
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

  // Target selector helper for options and branch arms
  function makeTargetSelect(current: NodeNext, choiceIdForNew?: string): HTMLSelectElement {
    const sel = doc.createElement('select');
    sel.className = 'conv-target-select';
    sel.setAttribute('aria-label', 'Target node');
    const addOpt = (value: string, label: string) => {
      const o = doc.createElement('option');
      o.value = value;
      o.textContent = label;
      sel.append(o);
    };
    addOpt('', '(Leave)');
    for (const nid of Object.keys(draft.nodes)) {
      const n = draft.nodes[nid]!;
      const preview = n.type === 'line' ? ` "${n.text.slice(0, 20)}${n.text.length > 20 ? '…' : ''}"` : '';
      const prefix = nid === draft.entry ? '↩ ' : '→ ';
      addOpt(nid, `${prefix}${nid}${preview}`);
    }
    if (choiceIdForNew) addOpt('__new__', '+ New reply card');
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
  const cardEls = new Map<string, HTMLElement>();
  const portEls = new Map<string, HTMLElement>();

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

      const fromW = fromEl?.offsetWidth || 365;
      const fromX = fromCard.x + fromW;
      let fromY = fromCard.y + 24;
      if (portEl && fromEl) {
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
        // Curve cleanly above/around loop-back targets so wires never slice straight across text.
        const loopPad = 46;
        const midY = Math.min(fromY, toY) - 42;
        d = `M ${fromX} ${fromY} C ${fromX + loopPad} ${fromY}, ${fromX + loopPad} ${midY}, ${(fromX + toX) / 2} ${midY} S ${toX - loopPad} ${toY}, ${toX - 4} ${toY}`;
      } else {
        const dx = Math.max(55, Math.abs(toX - fromX) * 0.45);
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
  }

  function buildCardElement(card: BeatCard, inOutline: boolean): HTMLElement {
    const el = doc.createElement('article');
    const cardPlayed = card.nodeIds.some((nid) => {
      const n = draft.nodes[nid];
      return (n?.type === 'line' && playedTexts.has(n.text)) || (n?.type === 'choice' && n.options.some((o) => playedTexts.has(o.text)));
    });
    el.className = `conv-card${cardPlayed ? ' active-card' : ''}${card.kind === 'branch' ? ' branch-card' : ''}`;
    if (!inOutline) {
      el.style.left = `${card.x}px`;
      el.style.top = `${card.y}px`;
    }

    if (!inOutline && card.inCount > 0) {
      const inPort = doc.createElement('span');
      inPort.className = `conv-port-in${card.id === draft.entry ? ' gold' : ''}`;
      el.append(inPort);
    }

    // Card header (drag handle in graph view)
    const head = doc.createElement('div');
    head.className = 'conv-card-head';
    const titleWrap = doc.createElement('span');
    titleWrap.className = 'conv-card-title';
    titleWrap.textContent = card.id;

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
    if (card.inCount > 1) {
      const b = doc.createElement('span');
      b.className = 'conv-tag muted';
      b.textContent = `${card.inCount} in`;
      badges.append(b);
    }
    if (card.nodeIds.length > 1) {
      const b = doc.createElement('span');
      b.className = 'conv-tag teal';
      b.textContent = `${card.nodeIds.length} nodes`;
      badges.append(b);
    }
    head.append(titleWrap, badges);

    // Drag card by header in graph view
    if (!inOutline) {
      head.addEventListener('pointerdown', (e) => {
        if ((e.target as HTMLElement).closest('button')) return;
        e.stopPropagation();
        const startX = e.clientX;
        const startY = e.clientY;
        const origX = card.x;
        const origY = card.y;
        const onMove = (ev: PointerEvent) => {
          card.x = Math.round(origX + (ev.clientX - startX) / zoom);
          card.y = Math.round(origY + (ev.clientY - startY) / zoom);
          customPos.set(card.id, { x: card.x, y: card.y });
          el.style.left = `${card.x}px`;
          el.style.top = `${card.y}px`;
          drawWires();
        };
        const onUp = () => {
          doc.removeEventListener('pointermove', onMove);
          doc.removeEventListener('pointerup', onUp);
        };
        doc.addEventListener('pointermove', onMove);
        doc.addEventListener('pointerup', onUp);
      });
    }

    const bodyEl = doc.createElement('div');
    bodyEl.className = 'conv-card-body';

    for (const nid of card.nodeIds) {
      const node = draft.nodes[nid];
      if (!node) continue;

      if (node.type === 'line') {
        const row = doc.createElement('div');
        row.className = 'conv-line-row';

        const spBtn = doc.createElement('button');
        spBtn.type = 'button';
        spBtn.className = `conv-sp ${node.speaker === 'player' ? 'paws' : 'cop'}`;
        spBtn.textContent = options.name(node.speaker);
        spBtn.title = 'Click to toggle speaker';
        spBtn.addEventListener('click', () => {
          toggleLineSpeaker(draft, nid);
          render();
        });

        const input = doc.createElement('input');
        input.type = 'text';
        input.className = 'conv-line-input';
        input.value = node.text;
        input.setAttribute('aria-label', `${options.name(node.speaker)} line (${nid})`);
        input.addEventListener('input', () => {
          updateLineText(draft, nid, input.value);
        });

        const addBelow = doc.createElement('button');
        addBelow.type = 'button';
        addBelow.className = 'conv-mini-btn';
        addBelow.textContent = '+';
        addBelow.title = 'Insert line below';
        addBelow.setAttribute('aria-label', `Insert line after ${nid}`);
        addBelow.addEventListener('click', () => {
          const nextSpeaker = node.speaker === 'player' ? draft.character : 'player';
          addLineAfter(draft, nid, nextSpeaker, '');
          render();
        });

        const delLine = doc.createElement('button');
        delLine.type = 'button';
        delLine.className = 'conv-mini-btn danger';
        delLine.textContent = '×';
        delLine.title = 'Delete line';
        delLine.setAttribute('aria-label', `Delete line ${nid}`);
        delLine.addEventListener('click', () => {
          if (deleteNode(draft, nid)) {
            render();
          }
        });

        row.append(spBtn, input, addBelow, delLine);
        bodyEl.append(row);
      } else if (node.type === 'action') {
        const fxRow = doc.createElement('div');
        fxRow.className = 'conv-effects-row';
        for (const eff of node.effects) {
          const chip = doc.createElement('span');
          chip.className = 'conv-eff-chip';
          chip.textContent = describeEffect(eff);
          fxRow.append(chip);
        }
        if (node.effects.length === 0) {
          const empty = doc.createElement('span');
          empty.className = 'conv-tag muted';
          empty.textContent = 'action (no effects)';
          fxRow.append(empty);
        }
        bodyEl.append(fxRow);
      } else if (node.type === 'branch') {
        const condsRow = doc.createElement('div');
        condsRow.className = 'conv-effects-row';
        for (const c of node.if) {
          const chip = doc.createElement('span');
          chip.className = 'conv-cond-chip';
          chip.textContent = describeCondition(c);
          condsRow.append(chip);
        }
        bodyEl.append(condsRow);

        const arms = doc.createElement('div');
        arms.className = 'conv-choices';
        for (const arm of ['then', 'else'] as const) {
          const armRow = doc.createElement('div');
          armRow.className = 'conv-opt-row';
          const badge = doc.createElement('span');
          badge.className = `conv-tag ${arm === 'then' ? 'green' : 'muted'}`;
          badge.textContent = arm.toUpperCase();
          const sel = makeTargetSelect(node[arm]);
          sel.addEventListener('change', () => {
            node[arm] = sel.value === '' ? null : sel.value;
            render();
          });
          armRow.append(badge, sel);
          if (!inOutline) {
            const outPort = doc.createElement('span');
            outPort.className = 'conv-port-out blue';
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
          const optRow = doc.createElement('div');
          optRow.className = `conv-opt-row${optPlayed ? ' opt-active' : ''}${!holds ? ' opt-dim' : ''}`;

          const num = doc.createElement('span');
          num.className = 'conv-opt-num';
          num.textContent = String(idx + 1);

          const optInput = doc.createElement('input');
          optInput.type = 'text';
          optInput.className = 'conv-opt-input';
          optInput.value = opt.text;
          optInput.setAttribute('aria-label', `Option ${idx + 1} in ${nid}`);
          optInput.addEventListener('input', () => {
            updateChoiceOption(draft, nid, idx, { text: optInput.value });
          });

          const sel = makeTargetSelect(opt.next, nid);
          sel.addEventListener('change', () => {
            if (sel.value === '__new__') {
              const created = addNewCard(draft, 'line');
              updateChoiceOption(draft, nid, idx, { next: created });
            } else {
              updateChoiceOption(draft, nid, idx, { next: sel.value === '' ? null : sel.value });
            }
            render();
          });

          const delOpt = doc.createElement('button');
          delOpt.type = 'button';
          delOpt.className = 'conv-mini-btn danger';
          delOpt.textContent = '×';
          delOpt.title = 'Delete option';
          delOpt.setAttribute('aria-label', `Delete option "${opt.text}"`);
          delOpt.addEventListener('click', () => {
            deleteChoiceOption(draft, nid, idx);
            render();
          });

          optRow.append(num, optInput);
          if (opt.when && opt.when.length > 0) {
            const cond = doc.createElement('span');
            cond.className = `conv-cond-chip${holds ? '' : ' false'}`;
            cond.textContent = opt.when.map(describeCondition).join(' · ');
            optRow.append(cond);
          }
          optRow.append(sel, delOpt);

          if (!inOutline && opt.next !== null) {
            const outPort = doc.createElement('span');
            outPort.className = `conv-port-out${optPlayed ? ' gold' : ' blue'}`;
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
          addChoiceOption(draft, nid, 'New option...', '__new__');
          render();
        });
        choicesWrap.append(addOptBtn);
        bodyEl.append(choicesWrap);
      }
    }

    // Footer for linear beat cards showing their outgoing `next` target
    const lastNode = draft.nodes[card.nodeIds.at(-1)!];
    if (lastNode && (lastNode.type === 'line' || lastNode.type === 'action')) {
      const foot = doc.createElement('div');
      foot.className = 'conv-card-foot';
      const label = doc.createElement('span');
      label.textContent = 'Next';
      const sel = makeTargetSelect(lastNode.next);
      sel.addEventListener('change', () => {
        (lastNode as Extract<DialogueNode, { type: 'line' | 'action' }>).next = sel.value === '' ? null : sel.value;
        render();
      });
      foot.append(label, sel);
      if (!inOutline && lastNode.next !== null) {
        const outPort = doc.createElement('span');
        outPort.className = 'conv-port-out loop';
        foot.append(outPort);
        portEls.set(`${card.id}:next`, foot);
      }
      el.append(head, bodyEl, foot);
    } else {
      el.append(head, bodyEl);
    }

    return el;
  }

  function render() {
    const graph = buildConversationGraph(draft, options.content, simState, playedTexts);
    currentCards = graph.cards.map((c) => {
      const saved = customPos.get(c.id);
      return saved ? { ...c, x: saved.x, y: saved.y } : c;
    });
    currentEdges = graph.edges;
    cardEls.clear();
    portEls.clear();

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
      // Draw wires after layout settles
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
  }

  // View toggle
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

  const doSave = async (andReplay: boolean) => {
    saveBtn.disabled = true;
    saveReplayBtn.disabled = true;
    statusEl.textContent = 'Saving…';
    try {
      const problem = await options.save(cloneConversation(draft));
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
