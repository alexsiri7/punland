import type { Session } from '../session';

/** How long a print takes to develop, from a pale blank to the whole picture, in ms. */
export const DEVELOP_MS = 2600;
/** How long the print takes to slide up into view, in ms. */
const SLIDE_MS = 450;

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
 * `on.photo` gets the picture showing (its path), and '' once it is put away, for the #game mirror.
 */
export function createInstantPrint(
  doc: Document,
  session: Session,
  on: { click?(): void; photo?(file: string): void } = {},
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
  element.append(card, keep);

  let returnFocus: HTMLElement | null = null;
  let running: Animation[] = [];

  const close = () => {
    if (element.hidden) return;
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

  /** Shows the print of `id`; `develop` lets it come up from blank, as it does out of the camera. */
  const present = (id: string, develop: boolean, opener: HTMLElement | null = null) => {
    const item = itemOf(id);
    if (!item?.photo) return;
    running.forEach((a) => a.cancel());
    running = [];
    returnFocus = opener ?? (doc.activeElement as HTMLElement | null);
    element.setAttribute('aria-label', item.name);
    image.src = `/${item.photo}`;
    caption.textContent = item.name;
    element.hidden = false;
    element.setAttribute('role', 'dialog');
    element.setAttribute('aria-modal', 'true');
    element.classList.toggle('developing', develop);
    on.photo?.(item.photo);
    keep.focus({ preventScroll: true });
    if (still() || typeof card.animate !== 'function') {
      veil.style.opacity = '0';
      return;
    }
    if (develop) {
      running.push(
        card.animate(
          [
            { transform: 'translateY(60%) rotate(-6deg)', opacity: 0 },
            { transform: 'translateY(0) rotate(-2deg)', opacity: 1 },
          ],
          { duration: SLIDE_MS, easing: 'cubic-bezier(.2,.8,.3,1)', fill: 'forwards' },
        ),
        veil.animate([{ opacity: 1 }, { opacity: 1, offset: 0.15 }, { opacity: 0 }], {
          duration: DEVELOP_MS,
          easing: 'ease-in',
          fill: 'forwards',
        }),
        image.animate(
          [
            { filter: 'saturate(0) brightness(1.6) contrast(0.4)' },
            { filter: 'saturate(1) brightness(1) contrast(1)' },
          ],
          { duration: DEVELOP_MS, easing: 'ease-in', fill: 'forwards' },
        ),
      );
    } else {
      veil.style.opacity = '0';
      running.push(card.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 200, fill: 'forwards' }));
    }
  };

  const putAway = (event: Event) => {
    event.stopPropagation();
    on.click?.();
    close();
  };
  element.addEventListener('click', putAway);
  element.addEventListener('pointerdown', (event) => event.stopPropagation());
  doc.addEventListener(
    'keydown',
    (event) => {
      if (element.hidden || event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      close();
    },
    true,
  );

  session.subscribe((event) => {
    if (event.type === 'itemAdded' && itemOf(event.item)?.photo) present(event.item, true);
    else if (event.type === 'roomChanged') close();
  });

  return {
    element,
    show: (id, opener) => present(id, false, opener ?? null),
    close,
    open: () => !element.hidden,
  };
}
