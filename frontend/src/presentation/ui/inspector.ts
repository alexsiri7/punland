import type { ModelId } from '../../domain';
import type { Renderer } from '../renderer';
import type { Session } from '../session';

/** Size of the fallback 3D thumbnail image when live WebGL turntable inspection is unavailable. */
const FALLBACK_THUMBNAIL_SIZE = 256;

export interface ItemInspector {
  readonly element: HTMLElement;
  /** Opens the 3D inspector modal for inventory item `id`, restoring focus to `opener` on close. */
  show(id: string, opener?: HTMLElement | null): void;
  /** Closes the modal, tears down the turntable, and restores focus. */
  close(): void;
  /** Whether the inspector modal is currently open. */
  open(): boolean;
}

/**
 * Indie-dusk modal overlay for admiring an inventory item's 3D prop model up close on an
 * interactive turntable (`renderer.inspect`). Falls back cleanly to a 3D thumbnail or the item's
 * SVG icon whenever `renderer.inspect` is absent or WebGL2 is unavailable.
 */
export function createItemInspector(
  doc: Document,
  session: Session,
  renderer: Pick<Renderer, 'inspect' | 'thumbnail'>,
  on: { click?(): void } = {},
): ItemInspector {
  const itemOf = (id: string) => (Object.hasOwn(session.content.items, id) ? session.content.items[id] : undefined);
  const itemName = (id: string) => itemOf(id)?.name ?? id;
  const itemModel = (id: string): ModelId => itemOf(id)?.model ?? `object/${id}`;

  const element = doc.createElement('div');
  element.className = 'item-inspector';
  element.hidden = true;
  element.setAttribute('role', 'dialog');
  element.setAttribute('aria-modal', 'true');

  const card = doc.createElement('div');
  card.className = 'item-inspector-card';

  const head = doc.createElement('div');
  head.className = 'item-inspector-head';
  const kicker = doc.createElement('p');
  kicker.className = 'item-inspector-kicker';
  kicker.textContent = 'Inspect';
  const title = doc.createElement('h2');
  title.className = 'item-inspector-title';
  title.id = 'item-inspector-title';
  element.setAttribute('aria-labelledby', title.id);
  head.append(kicker, title);

  const stage = doc.createElement('div');
  stage.className = 'item-inspector-stage';
  const fallback = doc.createElement('img');
  fallback.className = 'item-inspector-fallback';
  fallback.alt = '';
  stage.append(fallback);

  const foot = doc.createElement('div');
  foot.className = 'item-inspector-foot';
  const hint = doc.createElement('p');
  hint.className = 'item-inspector-hint';
  hint.textContent = 'Drag to rotate';
  const closeButton = doc.createElement('button');
  closeButton.type = 'button';
  closeButton.className = 'item-inspector-close';
  closeButton.textContent = 'Close';
  foot.append(hint, closeButton);

  card.append(head, stage, foot);
  element.append(card);

  let active: { destroy(): void } | null = null;
  let returnFocus: HTMLElement | null = null;
  let openToken = 0;

  const tearDown = () => {
    active?.destroy();
    active = null;
  };

  function close() {
    if (element.hidden) return;
    openToken += 1;
    tearDown();
    element.hidden = true;
    const target = returnFocus;
    returnFocus = null;
    if (target?.isConnected) target.focus();
  }

  function show(id: string, opener?: HTMLElement | null) {
    const token = ++openToken;
    tearDown();
    returnFocus = opener ?? (doc.activeElement instanceof HTMLElement ? doc.activeElement : null);

    const model = itemModel(id);
    title.textContent = itemName(id);
    fallback.src = `items/${id}.svg`;
    fallback.classList.remove('item-inspector-fallback-3d');

    element.hidden = false;
    active = renderer.inspect?.(stage, model) ?? null;

    if (!active && renderer.thumbnail) {
      void renderer.thumbnail(model, FALLBACK_THUMBNAIL_SIZE).then(
        (url) => {
          if (token !== openToken || !url) return;
          fallback.src = url;
          fallback.classList.add('item-inspector-fallback-3d');
        },
        () => {},
      );
    }

    closeButton.focus();
  }

  closeButton.addEventListener('click', () => {
    on.click?.();
    close();
  });

  // Clicking the backdrop dismisses; clicking inside the card does not.
  element.addEventListener('pointerdown', (event) => event.stopPropagation());
  element.addEventListener('click', (event) => {
    event.stopPropagation();
    if (event.target === element) {
      on.click?.();
      close();
    }
  });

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
    if (event.type === 'roomChanged') close();
  });

  return {
    element,
    show,
    close,
    open: () => !element.hidden,
  };
}
