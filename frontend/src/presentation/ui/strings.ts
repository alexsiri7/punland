import type { StringPin } from '../../domain';
import type { Session } from '../session';

/** How long a snapped string takes to fall before it is gone, in ms (style.css's animation). */
export const SNAP_MS = 700;
/** How long a solved board stays up, every string tied, before it closes by itself, in ms. */
export const SOLVED_MS = 1800;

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
 * The string board (`connect`, schema 1.66): the pins' photos on a cork board over the whole
 * view. The player picks one pin and then another, and red string runs between their heads: a
 * pair the content links stays tied, any other snaps and falls (the session's `stringTied` and
 * `stringSnapped`, whose sounds app/sound.ts plays). Nothing says which go together. Once every
 * link is tied the board holds a moment and closes; Leave or Escape closes it before.
 */
export function createStringsView(doc: Document, session: Session, schedule: (f: () => void, ms: number) => unknown = (f, ms) => setTimeout(f, ms)): StringsView {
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
  board.append(pins, svg);
  const status = doc.createElement('p');
  status.className = 'strings-status';
  status.setAttribute('role', 'status');
  const leave = doc.createElement('button');
  leave.type = 'button';
  leave.className = 'strings-leave';
  leave.textContent = 'Leave';
  element.append(board, status, leave);

  let heads = new Map<string, Head>();
  let buttons = new Map<string, HTMLButtonElement>();
  let picked: string | null = null;

  const shut = () => {
    if (session.state.connecting) session.dispatch({ type: 'closeStrings' });
  };
  const pick = (id: string | null) => {
    if (picked !== null) buttons.get(picked)?.setAttribute('aria-pressed', 'false');
    picked = id;
    if (id !== null) buttons.get(id)?.setAttribute('aria-pressed', 'true');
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

  leave.addEventListener('click', shut);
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
    const at = pinHeads(connecting.pins.length);
    heads = new Map(connecting.pins.map((pin, i) => [pin.id, at[i]!]));
    buttons = new Map(connecting.pins.map((pin, i) => [pin.id, card(pin, at[i]!, i)]));
    pins.replaceChildren(...buttons.values());
    svg.replaceChildren();
    for (const i of connecting.tied) string(...connecting.links[i]!, 'tied');
    if (!connecting.solved) for (const pair of connecting.strung ?? []) string(...pair, 'tied');
    picked = null;
    status.textContent = '';
    board.classList.remove('solved');
    element.hidden = false;
    // Once the view is in the page, as it may not be yet while the UI is put together.
    const first = buttons.values().next().value;
    queueMicrotask(() => first?.focus());
  };
  const card = (pin: StringPin, head: Head, i: number): HTMLButtonElement => {
    const button = doc.createElement('button');
    button.type = 'button';
    button.className = 'strings-pin';
    button.setAttribute('aria-pressed', 'false');
    button.setAttribute('aria-label', pin.name);
    button.dataset.pin = pin.id;
    button.style.left = `${head.x}%`;
    button.style.top = `${head.y}%`;
    // Each photo pinned a little crooked, the same way every time.
    button.style.setProperty('--tilt', `${[-3, 2, -1.5, 3, -2.5, 1.5, -1, 2.5][i % 8]}deg`);
    const photo = doc.createElement('img');
    photo.className = 'strings-photo';
    photo.src = `/${pin.picture}`;
    photo.alt = '';
    photo.draggable = false;
    const label = doc.createElement('span');
    label.className = 'strings-label';
    label.textContent = pin.name;
    const tack = doc.createElement('span');
    tack.className = 'strings-tack';
    button.append(tack, photo, label);
    button.addEventListener('click', () => {
      if (!session.state.connecting || session.state.connecting.solved) return;
      if (picked === null) pick(pin.id);
      else if (picked === pin.id) pick(null);
      else {
        const from = picked;
        pick(null);
        session.dispatch({ type: 'tieString', a: from, b: pin.id });
      }
    });
    return button;
  };

  session.subscribe((event) => {
    if (event.type === 'stringsShown') open();
    else if (event.type === 'stringTied') {
      string(event.a, event.b, 'tied');
      status.textContent = `${nameOf(event.a)} and ${nameOf(event.b)}: tied.`;
    } else if (event.type === 'stringUntied') {
      lineOf(event.a, event.b)?.remove();
    } else if (event.type === 'stringSnapped') {
      // On a board judged at the end the string was tied first: it is the one that snaps.
      lineOf(event.a, event.b)?.remove();
      const path = string(event.a, event.b, 'snapped');
      status.textContent = `${nameOf(event.a)} and ${nameOf(event.b)}: the string snaps.`;
      schedule(() => path?.remove(), SNAP_MS);
    } else if (event.type === 'stringsSolved') {
      board.classList.add('solved');
      schedule(shut, SOLVED_MS);
    } else if (event.type === 'stringsClosed') {
      element.hidden = true;
      pins.replaceChildren();
      svg.replaceChildren();
      picked = null;
    }
  });
  const lineOf = (a: string, b: string) =>
    svg.querySelector<SVGPathElement>(`.strings-line.tied[data-pins="${[a, b].sort().join(' ')}"]`);
  const nameOf = (id: string) => session.state.connecting?.pins.find((p) => p.id === id)?.name ?? id;
  if (session.state.connecting) open();

  return { element, open: () => !element.hidden };
}
