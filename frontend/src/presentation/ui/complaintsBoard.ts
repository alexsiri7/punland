import {
  COMPLAINT_SLIPS,
  COMPLAINTS_PUNCHLINE,
  COMPLAINTS_SLOT_COUNT,
  type ComplaintRhymeHighlight,
  type ComplaintSlip,
  type ComplaintSlipId,
  complaintSlipById,
  evaluateComplaintVerse,
} from '../../domain';
import type { Session } from '../session';

/** How far a pointer press moves in CSS px before it becomes a drag rather than a click. */
export const COMPLAINTS_DRAG_PX = 6;

export interface ComplaintsBoardView {
  readonly element: HTMLElement;
  /** Whether the corkboard lyric-arranger is open: the room behind it takes no input. */
  open(): boolean;
}

type Selection =
  | { kind: 'board'; id: ComplaintSlipId }
  | { kind: 'slot'; index: number };

interface ActiveDrag {
  slipId: ComplaintSlipId;
  fromSlot: number | null;
  startX: number;
  startY: number;
  moved: boolean;
}

/**
 * Tactile indie-dusk Corkboard Lyric-Arranger for the Gutter Lane Complaints Wall.
 * Supports mouse & touch drag-and-drop plus click/keyboard placement, swapping, and removal,
 * with a live song-quality meter, rhyme highlights, and in-character Paws critique.
 */
export function createComplaintsBoardView(
  doc: Document,
  session: Session,
  on?: { click?: () => void },
): ComplaintsBoardView {
  const element = doc.createElement('div');
  element.className = 'complaints-view';
  element.hidden = true;
  element.setAttribute('role', 'dialog');
  element.setAttribute('aria-modal', 'true');
  element.setAttribute('aria-labelledby', 'complaints-title');

  const frame = doc.createElement('section');
  frame.className = 'complaints-frame';

  const header = doc.createElement('header');
  header.className = 'complaints-header';

  const headingWrap = doc.createElement('div');
  headingWrap.className = 'complaints-heading-wrap';

  const title = doc.createElement('h2');
  title.id = 'complaints-title';
  title.className = 'complaints-title';
  title.textContent = 'Gutter Lane Complaints Wall';

  const subtitle = doc.createElement('p');
  subtitle.className = 'complaints-subtitle';
  subtitle.textContent = 'Drag or click three notes onto the lyric strip to build a verse.';

  headingWrap.append(title, subtitle);

  const closeBtn = doc.createElement('button');
  closeBtn.type = 'button';
  closeBtn.className = 'complaints-close';
  closeBtn.textContent = 'Leave';
  closeBtn.setAttribute('aria-label', 'Close complaints wall');

  header.append(headingWrap, closeBtn);

  const body = doc.createElement('div');
  body.className = 'complaints-body';

  // Left / top: warm damp tenement corkboard with 6 jaunty pinned paper slips.
  const cork = doc.createElement('div');
  cork.className = 'complaints-cork';
  cork.dataset.dropZone = 'board';
  cork.setAttribute('aria-label', 'Pinned complaint notes');

  // Right / bottom: Lyric Strip with live quality meter, 3 slots, fixed punchline, critique & actions.
  const strip = doc.createElement('div');
  strip.className = 'complaints-strip';

  const stripHead = doc.createElement('div');
  stripHead.className = 'complaints-strip-head';

  const stripLabel = doc.createElement('span');
  stripLabel.className = 'complaints-strip-label';
  stripLabel.textContent = 'Lyric strip';

  const meter = doc.createElement('div');
  meter.className = 'complaints-meter';

  const meterBars = doc.createElement('div');
  meterBars.className = 'complaints-meter-bars';
  meterBars.setAttribute('aria-hidden', 'true');
  const bars: HTMLSpanElement[] = [];
  for (let i = 0; i < 4; i++) {
    const bar = doc.createElement('span');
    bar.className = 'complaints-meter-bar';
    bars.push(bar);
    meterBars.append(bar);
  }

  const vibePill = doc.createElement('span');
  vibePill.className = 'complaints-vibe-pill';
  vibePill.setAttribute('role', 'status');
  vibePill.setAttribute('aria-live', 'polite');

  meter.append(meterBars, vibePill);
  stripHead.append(stripLabel, meter);

  const slotsList = doc.createElement('ol');
  slotsList.className = 'complaints-slots';

  const punchline = doc.createElement('div');
  punchline.className = 'complaints-punchline';
  const punchTag = doc.createElement('span');
  punchTag.className = 'complaints-slot-num';
  punchTag.textContent = 'Line 4';
  const punchText = doc.createElement('span');
  punchText.className = 'complaints-punchline-text';
  punchText.textContent = `“…${COMPLAINTS_PUNCHLINE}”`;
  punchline.append(punchTag, punchText);

  const critique = doc.createElement('p');
  critique.className = 'complaints-critique';
  critique.setAttribute('aria-live', 'polite');

  const actions = doc.createElement('div');
  actions.className = 'complaints-actions';

  const clearBtn = doc.createElement('button');
  clearBtn.type = 'button';
  clearBtn.className = 'complaints-clear';
  clearBtn.textContent = 'Clear strip';

  const singBtn = doc.createElement('button');
  singBtn.type = 'button';
  singBtn.className = 'complaints-sing';
  singBtn.textContent = 'Try singing it';

  actions.append(clearBtn, singBtn);
  strip.append(stripHead, slotsList, punchline, critique, actions);

  body.append(cork, strip);
  frame.append(header, body);

  // Floating drag ghost card that tracks the pointer during drags.
  const dragGhost = doc.createElement('div');
  dragGhost.className = 'complaints-drag-ghost';
  dragGhost.hidden = true;
  dragGhost.setAttribute('aria-hidden', 'true');

  element.append(frame, dragGhost);

  let slots: (ComplaintSlipId | null)[] = Array.from({ length: COMPLAINTS_SLOT_COUNT }, () => null);
  let selected: Selection | null = null;
  let triedSinging = false;
  let drag: ActiveDrag | null = null;
  let swallowClick = false;
  let highlightedDrop: HTMLElement | null = null;

  const shut = () => {
    if (!session.state.complaintsBoard) return;
    on?.click?.();
    session.dispatch({ type: 'closeComplaintsBoard' });
  };

  const clearDropHighlight = () => {
    highlightedDrop?.classList.remove('is-drop-target');
    highlightedDrop = null;
  };

  const endDrag = () => {
    drag = null;
    dragGhost.hidden = true;
    element.classList.remove('is-dragging');
    clearDropHighlight();
  };

  const placeInSlot = (slipId: ComplaintSlipId, targetIndex: number) => {
    const existingIndex = slots.indexOf(slipId);
    if (existingIndex === targetIndex) {
      selected = null;
      render();
      return;
    }
    if (existingIndex !== -1) {
      // Swap between slots.
      const prev = slots[targetIndex] ?? null;
      slots[targetIndex] = slipId;
      slots[existingIndex] = prev;
    } else {
      slots[targetIndex] = slipId;
    }
    selected = null;
    triedSinging = false;
    on?.click?.();
    render();
  };

  const removeFromSlot = (index: number) => {
    if (slots[index] === null) return;
    slots[index] = null;
    if (selected?.kind === 'slot' && selected.index === index) selected = null;
    triedSinging = false;
    on?.click?.();
    render();
  };

  const clickBoardSlip = (slipId: ComplaintSlipId) => {
    if (slots.includes(slipId)) return;
    if (selected?.kind === 'slot') {
      placeInSlot(slipId, selected.index);
      return;
    }
    const emptyIdx = slots.indexOf(null);
    if (emptyIdx !== -1) {
      placeInSlot(slipId, emptyIdx);
      return;
    }
    // All 3 slots are full: toggle selection of this board slip so clicking a slot replaces it.
    selected = selected?.kind === 'board' && selected.id === slipId ? null : { kind: 'board', id: slipId };
    on?.click?.();
    render();
  };

  const clickSlot = (index: number) => {
    const occupant = slots[index] ?? null;
    if (selected?.kind === 'board') {
      placeInSlot(selected.id, index);
      return;
    }
    if (selected?.kind === 'slot') {
      if (selected.index === index) {
        selected = null;
        on?.click?.();
        render();
        return;
      }
      const from = selected.index;
      const moved = slots[from] ?? null;
      slots[from] = occupant;
      slots[index] = moved;
      selected = null;
      triedSinging = false;
      on?.click?.();
      render();
      return;
    }
    if (occupant !== null) {
      selected = { kind: 'slot', index };
      on?.click?.();
      render();
    }
  };

  const dropTargetAt = (x: number, y: number): HTMLElement | null => {
    const hit = doc.elementFromPoint(x, y);
    if (!(hit instanceof Element)) return null;
    const slotEl = hit.closest<HTMLElement>('[data-slot]');
    if (slotEl && element.contains(slotEl)) return slotEl;
    const boardEl = hit.closest<HTMLElement>('[data-drop-zone="board"]');
    if (boardEl && element.contains(boardEl)) return boardEl;
    return null;
  };

  element.addEventListener('pointerdown', (event) => {
    event.stopPropagation();
    if (event.button !== 0 || !session.state.complaintsBoard) return;
    const target = event.target;
    if (!(target instanceof Element)) return;
    if (target.closest('[data-remove-slot]')) return;

    const boardSlip = target.closest<HTMLElement>('[data-board-slip]');
    if (boardSlip && element.contains(boardSlip) && !boardSlip.hasAttribute('disabled')) {
      const id = boardSlip.dataset.boardSlip as ComplaintSlipId | undefined;
      if (id && complaintSlipById(id)) {
        drag = { slipId: id, fromSlot: null, startX: event.clientX, startY: event.clientY, moved: false };
      }
      return;
    }

    const slotSlip = target.closest<HTMLElement>('[data-slot-slip]');
    if (slotSlip && element.contains(slotSlip)) {
      const id = slotSlip.dataset.slotSlip as ComplaintSlipId | undefined;
      const fromSlot = Number(slotSlip.dataset.fromSlot);
      if (id && Number.isInteger(fromSlot) && complaintSlipById(id)) {
        drag = { slipId: id, fromSlot, startX: event.clientX, startY: event.clientY, moved: false };
      }
    }
  });

  doc.addEventListener('pointermove', (event) => {
    if (!drag) return;
    if (!drag.moved) {
      if (Math.hypot(event.clientX - drag.startX, event.clientY - drag.startY) < COMPLAINTS_DRAG_PX) return;
      drag.moved = true;
      const slip = complaintSlipById(drag.slipId);
      if (slip) {
        dragGhost.replaceChildren(makeGhostContent(doc, slip));
        dragGhost.hidden = false;
      }
      element.classList.add('is-dragging');
    }

    const box = element.getBoundingClientRect();
    dragGhost.style.left = `${event.clientX - box.left}px`;
    dragGhost.style.top = `${event.clientY - box.top}px`;

    const over = dropTargetAt(event.clientX, event.clientY);
    if (over !== highlightedDrop) {
      clearDropHighlight();
      if (over) {
        over.classList.add('is-drop-target');
        highlightedDrop = over;
      }
    }
  });

  doc.addEventListener('pointerup', (event) => {
    if (!drag) return;
    const { slipId, fromSlot, moved } = drag;
    endDrag();
    if (!moved) return;

    swallowClick = true;
    queueMicrotask(() => {
      swallowClick = false;
    });

    const over = dropTargetAt(event.clientX, event.clientY);
    if (over?.dataset.slot !== undefined) {
      const targetIndex = Number(over.dataset.slot);
      if (Number.isInteger(targetIndex) && targetIndex >= 0 && targetIndex < COMPLAINTS_SLOT_COUNT) {
        placeInSlot(slipId, targetIndex);
        return;
      }
    }
    if (fromSlot !== null) {
      // Dropped on corkboard or outside slots -> return to board.
      removeFromSlot(fromSlot);
    }
  });

  doc.addEventListener('pointercancel', endDrag);

  element.addEventListener(
    'click',
    (event) => {
      if (!swallowClick) return;
      swallowClick = false;
      event.stopPropagation();
      event.preventDefault();
    },
    true,
  );

  element.addEventListener('click', (event) => {
    event.stopPropagation();
    if (event.target === element) shut();
  });

  element.addEventListener('dragstart', (event) => event.preventDefault());

  closeBtn.addEventListener('click', shut);

  clearBtn.addEventListener('click', () => {
    if (slots.every((s) => s === null)) return;
    slots = Array.from({ length: COMPLAINTS_SLOT_COUNT }, () => null);
    selected = null;
    triedSinging = false;
    on?.click?.();
    render();
  });

  singBtn.addEventListener('click', () => {
    if (!session.state.complaintsBoard) return;
    const evaluation = evaluateComplaintVerse(slots);
    on?.click?.();
    if (evaluation.solved) {
      session.dispatch({ type: 'solveComplaintsBoard', slots: [...slots] });
      return;
    }
    // Keep the board open and never reset slips; highlight Paws' critique so the player knows what to tweak.
    triedSinging = true;
    render();
    critique.classList.remove('is-nudged');
    // Force reflow so repeat clicks replay the gentle nudge animation.
    void critique.offsetWidth;
    critique.classList.add('is-nudged');
  });

  doc.addEventListener(
    'keydown',
    (event) => {
      if (element.hidden || event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      if (selected !== null) {
        selected = null;
        render();
      } else {
        shut();
      }
    },
    true,
  );

  const render = () => {
    if (!session.state.complaintsBoard) {
      element.hidden = true;
      endDrag();
      return;
    }

    const evaluation = evaluateComplaintVerse(slots);

    // Update live song-quality meter.
    meter.dataset.status = evaluation.status;
    vibePill.textContent = evaluation.vibeLabel;
    bars.forEach((bar, i) => {
      bar.classList.toggle('is-lit', i < evaluation.qualityLevel);
    });

    // Render 6 complaint slips on the corkboard.
    cork.replaceChildren(
      ...COMPLAINT_SLIPS.map((slip) => {
        const pinnedSlot = slots.indexOf(slip.id);
        const isPinned = pinnedSlot !== -1;
        const isSelected = selected?.kind === 'board' && selected.id === slip.id;

        const btn = doc.createElement('button');
        btn.type = 'button';
        btn.className = 'complaints-slip';
        btn.dataset.boardSlip = slip.id;
        btn.style.setProperty('--tilt', `${slip.tilt}deg`);
        btn.disabled = isPinned;
        btn.classList.toggle('is-pinned', isPinned);
        btn.setAttribute('aria-pressed', String(isSelected));
        btn.setAttribute(
          'aria-label',
          isPinned
            ? `${slip.flat}: ${slip.line} (pinned in Line ${pinnedSlot + 1})`
            : `${slip.flat}: ${slip.line}`,
        );

        const tack = doc.createElement('span');
        tack.className = 'complaints-tack';
        tack.dataset.tack = slip.tack;
        tack.setAttribute('aria-hidden', 'true');

        const flat = doc.createElement('span');
        flat.className = 'complaints-flat';
        flat.textContent = slip.flat;

        const text = doc.createElement('span');
        text.className = 'complaints-line';
        text.textContent = `“${slip.line}”`;

        btn.append(tack, flat, text);

        if (isPinned) {
          const pinNote = doc.createElement('span');
          pinNote.className = 'complaints-pinned-tag';
          pinNote.textContent = `Line ${pinnedSlot + 1}`;
          btn.append(pinNote);
        }

        btn.addEventListener('click', () => clickBoardSlip(slip.id));
        return btn;
      }),
    );

    // Render 3 Lyric Strip slots.
    const showRhymeBadges = evaluation.filledCount >= 2;
    slotsList.replaceChildren(
      ...slots.map((slipId, index) => {
        const li = doc.createElement('li');
        li.className = 'complaints-slot';
        li.dataset.slot = String(index);
        li.dataset.dropZone = 'slot';

        const slip = complaintSlipById(slipId);
        const highlight: ComplaintRhymeHighlight = evaluation.rhymeMatch[index] ?? 'none';
        const isSelected = selected?.kind === 'slot' && selected.index === index;

        li.dataset.rhyme = highlight;
        li.classList.toggle('is-filled', slip !== undefined);
        li.classList.toggle('is-selected', isSelected);

        const slotBtn = doc.createElement('button');
        slotBtn.type = 'button';
        slotBtn.className = 'complaints-slot-btn';
        slotBtn.setAttribute('aria-pressed', String(isSelected));

        const num = doc.createElement('span');
        num.className = 'complaints-slot-num';
        num.textContent = `Line ${index + 1}`;

        if (!slip) {
          slotBtn.setAttribute('aria-label', `Line ${index + 1}, empty. Drop or click a complaint note here.`);
          const placeholder = doc.createElement('span');
          placeholder.className = 'complaints-slot-empty';
          placeholder.textContent =
            selected?.kind === 'board'
              ? 'Click to place note here'
              : selected?.kind === 'slot'
                ? 'Click to move note here'
                : 'Drop or click a note here';
          slotBtn.append(num, placeholder);
          slotBtn.addEventListener('click', () => clickSlot(index));
          li.append(slotBtn);
          return li;
        }

        slotBtn.dataset.slotSlip = slip.id;
        slotBtn.dataset.fromSlot = String(index);
        slotBtn.setAttribute(
          'aria-label',
          `Line ${index + 1}: ${slip.flat}, ${slip.line}. Click to select for swapping.`,
        );

        const flat = doc.createElement('span');
        flat.className = 'complaints-slot-flat';
        flat.textContent = slip.flat;

        const lineEl = doc.createElement('span');
        lineEl.className = 'complaints-slot-line';
        appendHighlightedLine(doc, lineEl, slip, showRhymeBadges ? highlight : 'none');

        slotBtn.append(num, flat, lineEl);

        if (showRhymeBadges) {
          const badge = doc.createElement('span');
          badge.className = 'complaints-rhyme-badge';
          badge.dataset.rhyme = highlight;
          badge.textContent = highlight === 'match' ? '-ee ✓' : 'clunks ✕';
          slotBtn.append(badge);
        }

        slotBtn.addEventListener('click', () => clickSlot(index));

        const removeBtn = doc.createElement('button');
        removeBtn.type = 'button';
        removeBtn.className = 'complaints-slot-remove';
        removeBtn.dataset.removeSlot = String(index);
        removeBtn.textContent = '×';
        removeBtn.setAttribute('aria-label', `Remove ${slip.flat} from Line ${index + 1}`);
        removeBtn.addEventListener('click', (event) => {
          event.stopPropagation();
          removeFromSlot(index);
        });

        li.append(slotBtn, removeBtn);
        return li;
      }),
    );

    // Paws' live / tried-singing critique bubble.
    critique.dataset.status = evaluation.status;
    critique.classList.toggle('is-emphasized', triedSinging);
    critique.textContent = evaluation.feedback;
    // A verse that is right gets no box of words: the meter says so.
    critique.hidden = evaluation.feedback === '';

    clearBtn.disabled = evaluation.filledCount === 0;
    singBtn.classList.toggle('is-ready', evaluation.solved);
    singBtn.dataset.status = evaluation.status;

    const wasHidden = element.hidden;
    element.hidden = false;
    if (wasHidden) {
      const firstSlip = cork.querySelector<HTMLButtonElement>('.complaints-slip:not(:disabled)');
      queueMicrotask(() => (firstSlip ?? closeBtn).focus());
    }
  };

  const resetAndOpen = () => {
    slots = Array.from({ length: COMPLAINTS_SLOT_COUNT }, () => null);
    selected = null;
    triedSinging = false;
    render();
  };

  session.subscribe((event) => {
    if (event.type === 'complaintsBoardShown') resetAndOpen();
    else if (event.type === 'complaintsBoardClosed') render();
  });

  if (session.state.complaintsBoard) resetAndOpen();

  return { element, open: () => !element.hidden };
}

/**
 * Appends `slip.line` to `container`, wrapping its final `endWord` in a `<mark>` element
 * when rhyme highlighting is active so the player immediately sees `-ee` matches vs. clashes.
 */
function appendHighlightedLine(
  doc: Document,
  container: HTMLElement,
  slip: ComplaintSlip,
  highlight: ComplaintRhymeHighlight,
): void {
  const text = slip.line;
  const idx = text.toLowerCase().lastIndexOf(slip.endWord.toLowerCase());
  if (idx === -1) {
    container.textContent = `“${text}”`;
    return;
  }
  const before = text.slice(0, idx);
  const word = text.slice(idx, idx + slip.endWord.length);
  const after = text.slice(idx + slip.endWord.length);

  const mark = doc.createElement('mark');
  mark.className = 'complaints-rhyme-word';
  mark.dataset.rhyme = highlight;
  mark.textContent = word;

  container.append(doc.createTextNode(`“${before}`), mark, doc.createTextNode(`${after}”`));
}

function makeGhostContent(doc: Document, slip: ComplaintSlip): DocumentFragment {
  const frag = doc.createDocumentFragment();
  const flat = doc.createElement('span');
  flat.className = 'complaints-flat';
  flat.textContent = slip.flat;
  const line = doc.createElement('span');
  line.className = 'complaints-line';
  line.textContent = `“${slip.line}”`;
  frag.append(flat, line);
  return frag;
}
