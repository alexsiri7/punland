import { type BoardMiddle, gameFacts, type StringPin } from '../../domain';
import type { Session } from '../session';
import { type Cables, createCables, pinLabel } from './cables';
import type { DialogueBackend } from './dialogue';

/** How long a snapped string takes to fall before it is gone, in ms (style.css's animation). */
export const SNAP_MS = 700;
/** How long a solved board stays up, every string tied, before it closes by itself, in ms. */
export const SOLVED_MS = 1800;
/** How long the board's `onWrong` line stays up after strings snap, in ms. */
export const SAID_MS = 2600;
/** How far a press on a pin moves, in CSS px, before it is a drag rather than a click. */
export const DRAG_PX = 6;

/** A pin's head on the board, in percent of the board's width and height. */
interface Head {
  x: number;
  y: number;
}

export interface StringsView {
  readonly element: HTMLElement;
  /** Whether the board is open: the room behind it takes no input. */
  open(): boolean;
}

/**
 * Where each pin's head goes on the board, in percent: the pins in rows, in the order the content
 * lists them, each card hanging under its head. Up to four pins make one row; more, two or more.
 */
export function pinHeads(count: number): Head[] {
  const cols = count <= 4 ? Math.max(count, 1) : Math.ceil(count / 2);
  const rows = Math.ceil(count / cols);
  return Array.from({ length: count }, (_, i) => {
    const row = Math.floor(i / cols);
    // A short last row sits in the middle.
    const inRow = row === rows - 1 ? count - row * cols : cols;
    const col = i - row * cols + (cols - inRow) / 2;
    return { x: ((col + 0.5) / cols) * 100, y: (row / rows) * 100 + 6 };
  });
}

/**
 * Where a deduction board's photos go when it opens (Alex 2026-12-13): shuffled, and scattered
 * over the whole board, so the pairs the content lists next to each other aren't sitting side by
 * side. Each photo takes one of the free spots (round the `middle` photo when there is one), in a
 * random order, nudged off it a little and pinned at its own tilt. `random` gives numbers in [0, 1).
 */
export function scatterHeads(count: number, middle: boolean, random: () => number): { at: Head[]; tilts: number[] } {
  const spots: Head[] = [];
  for (const y of [3, 35]) for (const x of middle ? [8.5, 27.5, 72.5, 91.5] : [10, 30, 50, 70, 90]) spots.push({ x, y });
  for (const x of [10, 30, 50, 70, 90]) spots.push({ x, y: 67 });
  // More photos than spots: the rest go in rows, as on any board.
  const rest = pinHeads(Math.max(count - spots.length, 0));
  for (let i = spots.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [spots[i], spots[j]] = [spots[j]!, spots[i]!];
  }
  const jitter = (spread: number) => (random() * 2 - 1) * spread;
  const at = Array.from({ length: count }, (_, i) => {
    const spot = spots[i] ?? rest[i - spots.length]!;
    return { x: spot.x + jitter(1.5), y: Math.max(1, spot.y + jitter(2)) };
  });
  return { at, tilts: at.map(() => Math.round(jitter(5) * 10) / 10) };
}

/**
 * The string board (`connect`, schema 1.66): the pins' photos on a cork board over the whole
 * view. The player picks one pin and then another, and red string runs between their heads: a
 * pair the content links stays tied, any other snaps and falls (the session's `stringTied` and
 * `stringSnapped`, whose sounds app/sound.ts plays). Nothing says which go together. Once every
 * link is tied the board holds a moment and closes; Leave or Escape closes it before.
 *
 * With cards (schema 1.74) the photos are shuffled and scattered, strings run photo to photo,
 * nothing snaps, and the cards (the conclusions) are never shown: the story tells them; once every photo is strung "Tell the story" asks the board's teller
 * (`backend.tellStory`, else the board's own lines), whose story shows on the board: told right,
 * "That's it!" and Go on closes it; told wrong, Try again snaps the
 * strings that don't belong off.
 */
export function createStringsView(
  doc: Document,
  session: Session,
  schedule: (f: () => void, ms: number) => unknown = (f, ms) => setTimeout(f, ms),
  backend?: Pick<DialogueBackend, 'tellStory'>,
  random: () => number = Math.random,
): StringsView {
  const element = doc.createElement('div');
  element.className = 'strings-view';
  element.hidden = true;
  element.setAttribute('role', 'dialog');
  element.setAttribute('aria-modal', 'true');
  element.setAttribute('aria-label', 'Case board');
  const board = doc.createElement('div');
  board.className = 'strings-board';
  const svg = doc.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.classList.add('strings-lines');
  svg.setAttribute('viewBox', '0 0 100 100');
  svg.setAttribute('preserveAspectRatio', 'none');
  svg.setAttribute('aria-hidden', 'true');
  const pins = doc.createElement('div');
  pins.className = 'strings-pins';
  // Got it right: "That's it!" stamped over the board (Alex 2026-12-13).
  const cheer = doc.createElement('p');
  cheer.className = 'strings-cheer';
  cheer.textContent = "That's it!";
  cheer.hidden = true;
  board.append(pins, svg, cheer);
  const status = doc.createElement('p');
  status.className = 'strings-status';
  status.setAttribute('role', 'status');
  const leave = doc.createElement('button');
  leave.type = 'button';
  leave.className = 'strings-leave';
  leave.textContent = 'Leave';
  const tell = doc.createElement('button');
  tell.type = 'button';
  tell.className = 'strings-tell';
  tell.textContent = 'Tell the story';
  tell.hidden = true;
  // While a photo is missing (schema 1.95), what stands in for Tell the story.
  const wanting = doc.createElement('p');
  wanting.className = 'strings-wanting';
  wanting.textContent = "There are gaps on the board. The story won't hold till they're filled.";
  wanting.hidden = true;
  // The story, told on the board: its teller, the lines, and Go on or Try again.
  const story = doc.createElement('div');
  story.className = 'strings-story';
  story.hidden = true;
  story.setAttribute('aria-live', 'polite');
  const teller = doc.createElement('p');
  teller.className = 'strings-teller';
  const lines = doc.createElement('div');
  lines.className = 'strings-story-lines';
  const after = doc.createElement('button');
  after.type = 'button';
  after.className = 'strings-after';
  story.append(teller, lines, after);
  // The player's `onWrong` line (schema 1.78), said over the board as strings snap.
  const said = doc.createElement('p');
  said.className = 'strings-said';
  said.hidden = true;
  said.setAttribute('aria-live', 'polite');
  // The string (or lead) the player drags from one pin to another, drawn under the pointer.
  const dragLayer = doc.createElementNS('http://www.w3.org/2000/svg', 'svg');
  dragLayer.classList.add('strings-drag');
  dragLayer.setAttribute('aria-hidden', 'true');
  const dragLine = doc.createElementNS('http://www.w3.org/2000/svg', 'line');
  dragLayer.append(dragLine);
  element.append(board, status, tell, wanting, story, said, leave, dragLayer);

  let heads = new Map<string, Head>();
  let buttons = new Map<string, Element & { focus(): void }>();
  let picked: string | null = null;
  // A patch bay (look "cables", schema 1.78) drawn in place of the cork and string.
  let cables: Cables | null = null;
  let saying = 0;

  const shut = () => {
    if (session.state.connecting) session.dispatch({ type: 'closeStrings' });
  };
  const pick = (id: string | null) => {
    if (picked !== null) buttons.get(picked)?.setAttribute('aria-pressed', 'false');
    picked = id;
    if (id !== null) buttons.get(id)?.setAttribute('aria-pressed', 'true');
  };
  /**
   * A pin clicked: the first is picked up, the next one ties to it. On a patch bay a lead only
   * goes into a socket, so a second lead (or socket) is picked up in place of the first.
   */
  const pinClicked = (id: string) => {
    const connecting = session.state.connecting;
    if (!connecting || connecting.solved || (connecting.telling && !connecting.telling.lines)) return;
    // What the board's teller says about a photo, each time it is picked up (schema 1.80).
    const says = connecting.pins.find((pin) => pin.id === id)?.says;
    if (says !== undefined && picked !== id) say(says, connecting.story?.by);
    if (picked === null) pick(id);
    else if (picked === id) pick(null);
    else if (cables && cables.isSocket(picked) === cables.isSocket(id)) pick(id);
    else {
      const from = picked;
      pick(null);
      session.dispatch({ type: 'tieString', a: from, b: id });
    }
  };
  /** A line said over the board, up for a moment: `onWrong`, or a photo's `says` by its teller. */
  const say = (line: string, by?: string) => {
    const who = by && Object.hasOwn(session.content.characters, by) ? session.content.characters[by]!.name : by;
    if (who) {
      const name = doc.createElement('span');
      name.className = 'strings-said-by';
      name.textContent = who;
      const sep = doc.createElement('span');
      sep.className = 'strings-said-sep';
      sep.textContent = ': ';
      said.replaceChildren(name, sep, doc.createTextNode(line));
    } else said.textContent = line;
    said.hidden = false;
    const mine = ++saying;
    schedule(() => {
      if (mine === saying) said.hidden = true;
    }, SAID_MS);
  };
  /** A red string between two pins' heads, sagging a little, as a path in the board's percent. */
  const string = (a: string, b: string, className: string): SVGPathElement | null => {
    const from = heads.get(a);
    const to = heads.get(b);
    if (!from || !to) return null;
    const path = doc.createElementNS('http://www.w3.org/2000/svg', 'path');
    const sag = 4 + Math.abs(to.x - from.x) / 12;
    const mid = { x: (from.x + to.x) / 2, y: (from.y + to.y) / 2 + sag };
    path.setAttribute('d', `M ${from.x} ${from.y} Q ${mid.x} ${mid.y} ${to.x} ${to.y}`);
    path.classList.add('strings-line', className);
    path.dataset.pins = [a, b].sort().join(' ');
    svg.append(path);
    return path;
  };

  /*
   * Dragging from one pin to another ties them, as a click on each does (Alex 2026-12-13). A
   * press that moves less than DRAG_PX is a click; a drag that ends off a pin puts the first down.
   */
  let drag: { pin: string; x: number; y: number; moved: boolean } | null = null;
  let swallowClick = false;
  const pinAt = (target: EventTarget | null): string | undefined => {
    const pin = target instanceof Element ? target.closest<HTMLElement | SVGElement>('[data-pin]') : null;
    return pin && element.contains(pin) ? pin.dataset.pin : undefined;
  };
  const endDrag = () => {
    drag = null;
    dragLayer.classList.remove('dragging');
  };
  element.addEventListener('pointerdown', (event) => {
    const pin = pinAt(event.target);
    if (pin === undefined || event.button !== 0) return;
    drag = { pin, x: event.clientX, y: event.clientY, moved: false };
  });
  doc.addEventListener('pointermove', (event) => {
    if (!drag) return;
    if (!drag.moved) {
      if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < DRAG_PX) return;
      drag.moved = true;
      // Pick up the pin dragged from, whatever was in hand.
      pick(null);
      pinClicked(drag.pin);
      if (picked !== drag.pin) return endDrag();
    }
    const box = element.getBoundingClientRect();
    dragLine.setAttribute('x1', String(drag.x - box.left));
    dragLine.setAttribute('y1', String(drag.y - box.top));
    dragLine.setAttribute('x2', String(event.clientX - box.left));
    dragLine.setAttribute('y2', String(event.clientY - box.top));
    dragLayer.classList.add('dragging');
  });
  doc.addEventListener('pointerup', (event) => {
    if (!drag) return;
    const { pin, moved } = drag;
    endDrag();
    if (!moved) return;
    const end = pinAt(doc.elementFromPoint(event.clientX, event.clientY));
    // Dragged out and back onto the same pin: its click is not a second pick.
    swallowClick = end === pin;
    if (end !== undefined && end !== pin && picked === pin) pinClicked(end);
    else if (picked === pin) pick(null);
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
  // A photo is dragged as a string, never as an image.
  element.addEventListener('dragstart', (event) => event.preventDefault());

  leave.addEventListener('click', shut);
  tell.addEventListener('click', () => session.dispatch({ type: 'tellStory' }));
  after.addEventListener('click', () => {
    if (session.state.connecting?.solved) shut();
    else {
      story.hidden = true;
      session.dispatch({ type: 'retryStrings' });
      showTell();
    }
  });
  /** "Tell the story" shows once every photo of a deduction board is strung, and no story is on. */
  const showTell = () => {
    const connecting = session.state.connecting;
    const strung = connecting?.strung ?? [];
    const gaps = (connecting?.missing?.length ?? 0) > 0;
    wanting.hidden = !connecting?.cards || !gaps || connecting.solved === true || !story.hidden;
    tell.hidden =
      !connecting?.cards ||
      gaps ||
      connecting.solved === true ||
      !story.hidden ||
      !connecting.pins.every((pin) => strung.some((pair) => pair.includes(pin.id)));
  };
  // Nothing behind it takes a click or a key.
  element.addEventListener('click', (event) => event.stopPropagation());
  element.addEventListener('pointerdown', (event) => event.stopPropagation());
  doc.addEventListener(
    'keydown',
    (event) => {
      if (element.hidden || event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      // Escape puts down the pin in hand first, then closes the board.
      if (picked !== null) pick(null);
      else shut();
    },
    true,
  );

  const open = () => {
    const connecting = session.state.connecting;
    if (!connecting) return;
    const cards = connecting.cards ?? [];
    cables?.element.remove();
    cables = null;
    said.hidden = true;
    board.classList.toggle('cables', connecting.look === 'cables');
    if (connecting.look === 'cables') {
      cables = createCables(doc, connecting.pins, pinClicked, schedule, connecting.chart ? connecting.links : undefined);
      buttons = cables.targets;
      heads = new Map();
      pins.replaceChildren();
      svg.replaceChildren();
      board.append(cables.element);
      for (const [a, b] of connecting.strung ?? []) cables.plug(a, b);
      for (const i of connecting.tied) cables.plug(...connecting.links[i]!);
      picked = null;
      status.textContent = '';
      board.classList.remove('deduction', 'solved');
      story.hidden = true;
      tell.hidden = true;
      wanting.hidden = true;
      element.setAttribute('aria-label', 'Amp leads');
      element.hidden = false;
      const lead = connecting.pins.find((pin) => !pin.socket);
      queueMicrotask(() => (lead ? buttons.get(lead.id) : undefined)?.focus());
      return;
    }
    element.setAttribute('aria-label', 'Case board');
    // A deduction board's photos are shuffled and scattered afresh each time it opens.
    // Missing photos (schema 1.95) take spots of their own among the others, as empty slots.
    const missing = cards.length > 0 ? (connecting.missing ?? []) : [];
    const count = connecting.pins.length + missing.length;
    const scattered = cards.length > 0 ? scatterHeads(count, connecting.middle !== undefined, random) : undefined;
    const at = scattered?.at ?? pinHeads(count);
    heads = new Map(connecting.pins.map((pin, i) => [pin.id, at[i]!] as const));
    buttons = new Map(connecting.pins.map((pin, i) => [pin.id, card(pin, at[i]!, i, scattered?.tilts[i])] as const));
    const gaps = missing.map((pin, j) => {
      const i = connecting.pins.length + j;
      return { head: at[i]!, slot: gap(pin, at[i]!, scattered?.tilts[i]) };
    });
    // In the page (and so the order Tab takes them in), the photos run top to bottom, left to right.
    const order = [...buttons.entries()].sort(([a], [b]) => {
      const [ha, hb] = [heads.get(a)!, heads.get(b)!];
      return scattered ? Math.round(ha.y / 20) - Math.round(hb.y / 20) || ha.x - hb.x : 0;
    });
    const all: { head: Head; el: Element }[] = [
      ...order.map(([id, button]) => ({ head: heads.get(id)!, el: button })),
      ...gaps.map(({ head, slot }) => ({ head, el: slot })),
    ];
    if (scattered) all.sort((a, b) => Math.round(a.head.y / 20) - Math.round(b.head.y / 20) || a.head.x - b.head.x);
    pins.replaceChildren(
      ...all.map(({ el }) => el),
      ...(connecting.middle && cards.length > 0 ? [centre(connecting.middle)] : []),
    );
    svg.replaceChildren();
    for (const i of connecting.tied) string(...connecting.links[i]!, 'tied');
    if (!connecting.solved || cards.length > 0) for (const pair of connecting.strung ?? []) string(...pair, 'tied');
    picked = null;
    status.textContent = '';
    board.classList.toggle('deduction', cards.length > 0);
    board.classList.remove('solved');
    cheer.hidden = true;
    story.hidden = true;
    showTell();
    element.hidden = false;
    // Once the view is in the page, as it may not be yet while the UI is put together.
    const first = buttons.values().next().value;
    queueMicrotask(() => first?.focus());
  };
  /** A pin's button: picked, then another picked, string between them. */
  const pinButton = (id: string, name: string, head: Head, i: number, className: string): HTMLButtonElement => {
    const button = doc.createElement('button');
    button.type = 'button';
    button.className = className;
    button.setAttribute('aria-pressed', 'false');
    button.setAttribute('aria-label', name);
    button.dataset.pin = id;
    button.style.left = `${head.x}%`;
    button.style.top = `${head.y}%`;
    // Each pinned a little crooked, the same way every time.
    button.style.setProperty('--tilt', `${[-3, 2, -1.5, 3, -2.5, 1.5, -1, 2.5][i % 8]}deg`);
    button.addEventListener('click', () => pinClicked(id));
    return button;
  };
  /** A deduction board's photo in the middle: pinned up, but no string runs to it. */
  const centre = (middle: BoardMiddle): HTMLElement => {
    const figure = doc.createElement('figure');
    figure.className = 'strings-pin strings-middle';
    figure.style.left = '50%';
    figure.style.top = '4%';
    const photo = doc.createElement('img');
    photo.className = 'strings-photo';
    photo.src = `/${middle.picture}`;
    photo.alt = middle.name;
    photo.draggable = false;
    const label = doc.createElement('figcaption');
    label.className = 'strings-label';
    label.textContent = middle.name;
    const tack = doc.createElement('span');
    tack.className = 'strings-tack';
    figure.append(tack, photo, label);
    return figure;
  };
  /**
   * A photo not found yet (schema 1.95): an empty slot, a dashed outline with a question mark and
   * what is pencilled in it. No string runs to it.
   */
  const gap = (pin: { id: string; name: string; missing?: string }, head: Head, tilt?: number): HTMLElement => {
    const figure = doc.createElement('figure');
    figure.className = 'strings-pin strings-missing';
    figure.dataset.missing = pin.id;
    figure.style.left = `${head.x}%`;
    figure.style.top = `${head.y}%`;
    if (tilt !== undefined) figure.style.setProperty('--tilt', `${tilt}deg`);
    const mark = doc.createElement('span');
    mark.className = 'strings-missing-mark';
    mark.textContent = '?';
    mark.setAttribute('aria-hidden', 'true');
    const label = doc.createElement('figcaption');
    label.className = 'strings-label';
    label.textContent = pin.missing ?? 'Missing';
    const tack = doc.createElement('span');
    tack.className = 'strings-tack';
    figure.append(tack, mark, label);
    return figure;
  };
  const card = (pin: StringPin, head: Head, i: number, tilt?: number): HTMLButtonElement => {
    const button = pinButton(pin.id, pin.name, head, i, 'strings-pin');
    if (tilt !== undefined) button.style.setProperty('--tilt', `${tilt}deg`);
    const photo = doc.createElement('img');
    photo.className = 'strings-photo';
    photo.src = `/${pin.picture ?? ''}`;
    photo.alt = '';
    photo.draggable = false;
    const label = doc.createElement('span');
    label.className = 'strings-label';
    label.textContent = pin.name;
    const tack = doc.createElement('span');
    tack.className = 'strings-tack';
    button.append(tack, photo, label);
    return button;
  };

  session.subscribe((event) => {
    if (event.type === 'stringsShown') open();
    else if (event.type === 'stringTied') {
      if (cables) cables.plug(event.a, event.b);
      else string(event.a, event.b, 'tied');
      // On a board judged as each is tied, the player's line for a right one.
      const onRight = session.state.connecting?.onRight;
      if (onRight && !session.state.connecting?.check) say(onRight);
      // On a deduction board, the teller's answer to a right pair (schema 1.81).
      const right = event.proves && session.state.connecting?.cards?.find((card) => card.id === event.proves)?.says;
      if (right) say(right, session.state.connecting?.story?.by);
      status.textContent = `${nameOf(event.a)} and ${nameOf(event.b)}: ${cables ? 'plugged in' : 'tied'}.`;
      showTell();
    } else if (event.type === 'stringUntied') {
      if (cables) cables.unplug(event.a, event.b);
      else lineOf(event.a, event.b)?.remove();
    } else if (event.type === 'storyRequested') {
      tell.hidden = true;
      teller.textContent = event.by;
      lines.replaceChildren(paragraph('…', 'strings-thinking'));
      after.hidden = true;
      story.hidden = false;
      const { type: _type, ...ask } = event;
      void (backend?.tellStory?.(ask, gameFacts(session.content, session.state)) ?? Promise.resolve(null))
        .catch(() => null)
        .then((told) => {
          if (session.state.connecting?.telling && !session.state.connecting.telling.lines) session.dispatch({ type: 'storyTold', lines: told });
        });
    } else if (event.type === 'storyTold') {
      teller.textContent = event.by;
      lines.replaceChildren(...event.lines.map((line) => paragraph(line)));
      after.textContent = event.right ? 'Go on' : 'Try again';
      after.hidden = false;
      story.hidden = false;
      queueMicrotask(() => after.focus());
    } else if (event.type === 'stringSnapped') {
      const onWrong = session.state.connecting?.onWrong;
      // Said once for all the strings that snap together.
      if (onWrong) say(onWrong);
      if (cables) {
        cables.spark(event.a, event.b);
        status.textContent = `${nameOf(event.a)} and ${nameOf(event.b)}: it sparks and pops out.`;
        return;
      }
      // On a board judged at the end the string was tied first: it is the one that snaps.
      lineOf(event.a, event.b)?.remove();
      const path = string(event.a, event.b, 'snapped');
      status.textContent = `${nameOf(event.a)} and ${nameOf(event.b)}: the string snaps.`;
      schedule(() => path?.remove(), SNAP_MS);
    } else if (event.type === 'stringsSolved') {
      board.classList.add('solved');
      cables?.solved();
      const connecting = session.state.connecting;
      // "That's it!" stamped over the board (Alex 2026-12-13); amp leads say their own right line.
      if (!cables) {
        cheer.hidden = false;
        status.textContent = "That's it!";
      }
      // A board judged at the end says its right line once, as it is solved.
      if (connecting?.onRight && connecting.check) say(connecting.onRight);
      // A deduction board closes from its story's Go on. Its cards (the conclusions) are never
      // pinned up: the story tells them (Alex 2026-12-13).
      if (!connecting?.cards) schedule(shut, SOLVED_MS);
    } else if (event.type === 'stringsClosed') {
      element.hidden = true;
      pins.replaceChildren();
      svg.replaceChildren();
      cables?.element.remove();
      cables = null;
      said.hidden = true;
      story.hidden = true;
      tell.hidden = true;
      wanting.hidden = true;
      picked = null;
    }
  });
  const lineOf = (a: string, b: string) =>
    svg.querySelector<SVGPathElement>(`.strings-line.tied[data-pins="${[a, b].sort().join(' ')}"]`);
  const nameOf = (id: string) => {
    const pin = session.state.connecting?.pins.find((p) => p.id === id);
    return pin ? pinLabel(pin) : nameOfCard(id);
  };
  const nameOfCard = (id: string) => session.state.connecting?.cards?.find((c) => c.id === id)?.text ?? id;
  const paragraph = (text: string, className?: string) => {
    const p = doc.createElement('p');
    if (className) p.className = className;
    p.textContent = text;
    return p;
  };
  if (session.state.connecting) open();

  return { element, open: () => !element.hidden };
}
