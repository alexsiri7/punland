import { playTimeout } from '../hold';
import type { Renderer } from '../renderer';
import type { Session } from '../session';

/** How long a print takes to develop, from a pale blank to the whole picture, in ms. */
export const DEVELOP_MS = 2600;
/** How long the print takes to slide up into view, in ms. */
const SLIDE_MS = 450;
/** How long the camera's flash takes to clear, in ms. */
const FLASH_MS = 260;
/** A print's picture is this much wider than it is tall. */
const PRINT_ASPECT = 4 / 3;

export interface InstantPrint {
  readonly element: HTMLElement;
  /** Shows the print of the item `id` (its `photo`), as the 3D inspector shows other items. */
  show(id: string, opener?: HTMLElement | null): void;
  /** Puts the print away. */
  close(): void;
  /** Whether a print is showing: the room behind it takes no input. */
  open(): boolean;
}

/**
 * Instant photos (schema 1.98): an item with a `photo` is an instant print of it. When one goes
 * into the bag (Starchy's camera clicks, and the print comes out), it is shown over the game as
 * the print itself, a white frame with a wide picture and the item's name written under it,
 * sliding up and developing from a pale blank. A click, Escape or "Into the bag" puts it away;
 * the lines said meanwhile show over it. Inspecting it in the bag shows it again, developed.
 *
 * A `snap` effect (schema 1.106) shows a print too, of everyone in the room as they stand then: the
 * view flashes, the print develops, and it goes by itself when the effect's time is up, since it
 * isn't kept. A click or Escape skips the rest of that time, as Skip does.
 *
 * `on.photo` gets the picture showing (its path, or 'snap' for a `snap`'s), and '' once it is put away, for the #game mirror.
 */
export function createInstantPrint(
  doc: Document,
  session: Session,
  on: { click?(): void; photo?(file: string): void } = {},
  renderer?: Pick<Renderer, 'groupPhoto'>,
): InstantPrint {
  const itemOf = (id: string) => (Object.hasOwn(session.content.items, id) ? session.content.items[id] : undefined);
  const view = doc.defaultView;
  const still = () => view?.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;

  const element = doc.createElement('div');
  element.className = 'instant-print';
  element.hidden = true;

  const card = doc.createElement('figure');
  card.className = 'instant-card';
  const frame = doc.createElement('div');
  frame.className = 'instant-photo';
  frame.style.aspectRatio = String(PRINT_ASPECT);
  const image = doc.createElement('img');
  image.alt = '';
  image.decoding = 'async';
  const veil = doc.createElement('div');
  veil.className = 'instant-veil';
  frame.append(image, veil);
  const caption = doc.createElement('figcaption');
  caption.className = 'instant-caption';
  card.append(frame, caption);

  const keep = doc.createElement('button');
  keep.type = 'button';
  keep.className = 'instant-keep';
  keep.textContent = 'Into the bag';
  const flash = doc.createElement('div');
  flash.className = 'instant-flash';
  flash.setAttribute('aria-hidden', 'true');
  element.append(card, keep, flash);

  let returnFocus: HTMLElement | null = null;
  let running: Animation[] = [];
  /** Whether the print showing is a `snap`'s, which goes by itself, and the cancel of its going. */
  let passing = false;
  let cancelGone = () => {};

  const close = () => {
    cancelGone();
    if (element.hidden) return;
    passing = false;
    running.forEach((a) => a.cancel());
    running = [];
    element.hidden = true;
    // A dialog only while it shows: it sits under the lines said, ahead of the conversation panel.
    element.removeAttribute('role');
    element.removeAttribute('aria-modal');
    image.removeAttribute('src');
    on.photo?.('');
    const back = returnFocus;
    returnFocus = null;
    if (back?.isConnected) back.focus({ preventScroll: true });
  };

  /** Slides the print up and lets it come up from blank over `ms`, as it does out of the camera. */
  const develop = (ms: number) => {
    running.push(
      card.animate(
        [
          { transform: 'translateY(60%) rotate(-6deg)', opacity: 0 },
          { transform: 'translateY(0) rotate(-2deg)', opacity: 1 },
        ],
        { duration: SLIDE_MS, easing: 'cubic-bezier(.2,.8,.3,1)', fill: 'forwards' },
      ),
      veil.animate([{ opacity: 1 }, { opacity: 1, offset: 0.15 }, { opacity: 0 }], {
        duration: ms,
        easing: 'ease-in',
        fill: 'forwards',
      }),
      image.animate(
        [
          { filter: 'saturate(0) brightness(1.6) contrast(0.4)' },
          { filter: 'saturate(1) brightness(1) contrast(1)' },
        ],
        { duration: ms, easing: 'ease-in', fill: 'forwards' },
      ),
    );
  };

  /** Puts up a print of the picture `src` with `text` under it, blank if it is still to develop. */
  const put = (src: string, text: string, blank: boolean) => {
    cancelGone();
    running.forEach((a) => a.cancel());
    running = [];
    element.setAttribute('aria-label', text);
    image.src = src;
    caption.textContent = text;
    element.hidden = false;
    element.classList.toggle('developing', blank);
    veil.style.opacity = '';
  };
  const moves = () => !still() && typeof card.animate === 'function';

  /** Shows the print of `id`; `fresh` lets it develop, as it does out of the camera. */
  const present = (id: string, fresh: boolean, opener: HTMLElement | null = null) => {
    const item = itemOf(id);
    if (!item?.photo) return;
    returnFocus = opener ?? (doc.activeElement as HTMLElement | null);
    passing = false;
    keep.hidden = false;
    put(`/${item.photo}`, item.name, fresh);
    element.setAttribute('role', 'dialog');
    element.setAttribute('aria-modal', 'true');
    on.photo?.(item.photo);
    keep.focus({ preventScroll: true });
    if (fresh && moves()) {
      develop(DEVELOP_MS);
      return;
    }
    veil.style.opacity = '0';
    if (moves()) running.push(card.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 200, fill: 'forwards' }));
  };

  /** A `snap`: the flash, and the print of everyone in the room for `ms`, developed for its last third. */
  const snap = (text: string, ms: number) => {
    const photo = renderer?.groupPhoto?.(PRINT_ASPECT);
    if (!photo) return;
    passing = true;
    keep.hidden = true;
    put(photo, text, true);
    element.setAttribute('role', 'img');
    element.removeAttribute('aria-modal');
    on.photo?.('snap');
    cancelGone = playTimeout(session, close, ms);
    if (!moves()) {
      veil.style.opacity = '0';
      return;
    }
    running.push(flash.animate([{ opacity: 1 }, { opacity: 0 }], { duration: FLASH_MS, easing: 'ease-out' }));
    develop(Math.min(DEVELOP_MS, (ms * 2) / 3));
  };

  /** Puts the print away; a `snap`'s, with the rest of the time the cutscene holds for it. */
  const dismiss = () => {
    const skips = passing && session.state.cue !== null;
    close();
    if (skips) session.dispatch({ type: 'skip' });
  };

  const putAway = (event: Event) => {
    event.stopPropagation();
    on.click?.();
    dismiss();
  };
  element.addEventListener('click', putAway);
  element.addEventListener('pointerdown', (event) => event.stopPropagation());
  doc.addEventListener(
    'keydown',
    (event) => {
      if (element.hidden || event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      dismiss();
    },
    true,
  );

  session.subscribe((event) => {
    if (event.type === 'itemAdded' && itemOf(event.item)?.photo) present(event.item, true);
    else if (event.type === 'snapped') snap(event.text, event.ms);
    else if (event.type === 'roomChanged') close();
    // The cutscene has gone on: its wait was skipped, or its clock ran a little ahead of the print's.
    else if (passing && ((event.type === 'skipped' && event.hurried) || event.type === 'said')) close();
  });

  return {
    element,
    show: (id, opener) => present(id, false, opener ?? null),
    close,
    open: () => !element.hidden,
  };
}
