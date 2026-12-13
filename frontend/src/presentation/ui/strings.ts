import { type BoardMiddle, gameFacts, type StringCard, type StringPin } from '../../domain';
import type { Session } from '../session';
import { type Cables, createCables, pinLabel } from './cables';
import type { DialogueBackend } from './dialogue';

/** How long a snapped string takes to fall before it is gone, in ms (style.css's animation). */
export const SNAP_MS = 700;
/** How long a solved board stays up, every string tied, before it closes by itself, in ms. */
export const SOLVED_MS = 1800;
/** How long the board's `onWrong` line stays up after strings snap, in ms. */
export const SAID_MS = 2600;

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
 * Where a deduction board's (schema 1.74) photos' and cards' heads go, in percent: the photos in
 * rows over the top of the board, the cards in one row along the bottom. With a `middle` photo the
 * photos move out to either side of it, leaving the middle of the top free.
 */
export function deductionHeads(photos: number, cards: number, middle = false): { photos: Head[]; cards: Head[] } {
  const side = (x: number) => (!middle ? x : x < 50 ? x * 0.72 : 100 - (100 - x) * 0.72);
  return {
    photos: pinHeads(photos).map((head) => ({ x: side(head.x), y: head.y * 0.62 })),
    cards: Array.from({ length: cards }, (_, i) => ({ x: ((i + 0.5) / cards) * 100, y: 74 })),
  };
}

/**
 * The string board (`connect`, schema 1.66): the pins' photos on a cork board over the whole
 * view. The player picks one pin and then another, and red string runs between their heads: a
 * pair the content links stays tied, any other snaps and falls (the session's `stringTied` and
 * `stringSnapped`, whose sounds app/sound.ts plays). Nothing says which go together. Once every
 * link is tied the board holds a moment and closes; Leave or Escape closes it before.
 *
 * With cards (schema 1.74) strings run photo to photo, nothing snaps, and the cards (the
 * conclusions) stay hidden; once every photo is strung "Tell the story" asks the board's teller
 * (`backend.tellStory`, else the board's own lines), whose story shows on the board: told right,
 * the cards come up and Go on closes it; told wrong, Try again snaps every
 * string off to start again.
 */
export function createStringsView(
  doc: Document,
  session: Session,
  schedule: (f: () => void, ms: number) => unknown = (f, ms) => setTimeout(f, ms),
  backend?: Pick<DialogueBackend, 'tellStory'>,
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
  board.append(pins, svg);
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
  element.append(board, status, tell, story, said, leave);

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
    if (picked === null) pick(id);
    else if (picked === id) pick(null);
    else if (cables && cables.isSocket(picked) === cables.isSocket(id)) pick(id);
    else {
      const from = picked;
      pick(null);
      session.dispatch({ type: 'tieString', a: from, b: id });
    }
  };
  /** The board's `onWrong` line, up for a moment. */
  const say = (line: string) => {
    said.textContent = line;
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
    tell.hidden =
      !connecting?.cards ||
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
      cables = createCables(doc, connecting.pins, pinClicked, schedule);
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
      element.setAttribute('aria-label', 'Amp leads');
      element.hidden = false;
      const lead = connecting.pins.find((pin) => !pin.socket);
      queueMicrotask(() => (lead ? buttons.get(lead.id) : undefined)?.focus());
      return;
    }
    element.setAttribute('aria-label', 'Case board');
    const at =
      cards.length > 0
        ? deductionHeads(connecting.pins.length, cards.length, connecting.middle !== undefined)
        : { photos: pinHeads(connecting.pins.length), cards: [] };
    heads = new Map([...connecting.pins.map((pin, i) => [pin.id, at.photos[i]!] as const), ...cards.map((c, i) => [c.id, at.cards[i]!] as const)]);
    buttons = new Map(connecting.pins.map((pin, i) => [pin.id, card(pin, at.photos[i]!, i)] as const));
    const solved = connecting.solved === true;
    pins.replaceChildren(
      ...buttons.values(),
      ...cards.map((c, i) => conclusion(c, at.cards[i]!, i, solved)),
      ...(connecting.middle && cards.length > 0 ? [centre(connecting.middle)] : []),
    );
    svg.replaceChildren();
    for (const i of connecting.tied) string(...connecting.links[i]!, 'tied');
    if (!connecting.solved || cards.length > 0) for (const pair of connecting.strung ?? []) string(...pair, 'tied');
    picked = null;
    status.textContent = '';
    board.classList.toggle('deduction', cards.length > 0);
    board.classList.remove('solved');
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
  /**
   * A deduction board's card (schema 1.74): a conclusion, written on a card, which no string is tied
   * to. It stays hidden until the story is told right: the player works the conclusions out.
   */
  const conclusion = (c: StringCard, head: Head, i: number, shown: boolean): HTMLElement => {
    const button = doc.createElement('div');
    button.className = 'strings-pin strings-card';
    button.dataset.pin = c.id;
    button.hidden = !shown;
    button.style.left = `${head.x}%`;
    button.style.top = `${head.y}%`;
    button.style.setProperty('--tilt', `${[-3, 2, -1.5, 3][(i + 3) % 4]}deg`);
    const tack = doc.createElement('span');
    tack.className = 'strings-tack';
    const text = doc.createElement('span');
    text.className = 'strings-card-text';
    text.textContent = c.text;
    button.append(tack, text);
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
  const card = (pin: StringPin, head: Head, i: number): HTMLButtonElement => {
    const button = pinButton(pin.id, pin.name, head, i, 'strings-pin');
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
      // A board judged at the end says its right line once, as it is solved.
      const connecting = session.state.connecting;
      if (connecting?.onRight && connecting.check) say(connecting.onRight);
      // A deduction board closes from its story's Go on. Told right, its conclusions come up.
      if (!connecting?.cards) schedule(shut, SOLVED_MS);
      else for (const card of pins.querySelectorAll<HTMLElement>('.strings-card')) card.hidden = false;
    } else if (event.type === 'stringsClosed') {
      element.hidden = true;
      pins.replaceChildren();
      svg.replaceChildren();
      cables?.element.remove();
      cables = null;
      said.hidden = true;
      story.hidden = true;
      tell.hidden = true;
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
