import type { Hotspot, ModelId } from '../../domain';
import type { Session } from '../session';

/** How long a picture takes to fade in over the one before it, in ms. */
const FADE_MS = 900;
/** At most this many lines are skipped to close the view, in case a cutscene never zooms out. */
const MAX_SKIPS = 64;

export interface PictureView {
  readonly element: HTMLElement;
  /** Whether the view is open: the room behind it takes no input. */
  open(): boolean;
}

/**
 * The picture view: a `zoom` on a hotspot whose scene node has pictures in the picture registry
 * (assets/pictures.ts) opens them over the whole game, one for each line said while it is open,
 * in order, each line as the caption, and each picture whole and still. It closes on the
 * `zoomOut`, or when the player clicks it, presses Escape or Leave: then the rest of the
 * cutscene's lines are skipped up to its `zoomOut`. While it is open, nothing behind it takes a
 * click. `on.picture` gets the picture showing (its path), and '' once the view closes, for the
 * #game mirror.
 */
export function createPictureView(
  doc: Document,
  session: Session,
  picturesOf: (scene: ModelId, node: string) => readonly string[],
  on: { picture?(file: string): void } = {},
): PictureView {
  const element = doc.createElement('div');
  element.className = 'picture-view';
  element.hidden = true;
  element.setAttribute('role', 'dialog');
  element.setAttribute('aria-modal', 'true');
  const stage = doc.createElement('div');
  stage.className = 'picture-stage';
  const caption = doc.createElement('p');
  caption.className = 'picture-caption';
  caption.setAttribute('aria-live', 'polite');
  const leave = doc.createElement('button');
  leave.type = 'button';
  leave.className = 'picture-leave';
  leave.textContent = 'Leave';
  element.append(stage, caption, leave);

  let files: readonly string[] = [];
  /** The line said since the view opened, from 0; -1 before the first. */
  let line = -1;
  let showing = -1;

  /** The caption goes up with its picture, once that has loaded, so the two always match. */
  const setCaption = (text: string | null) => {
    if (text === null) return;
    caption.textContent = text;
    caption.hidden = false;
  };

  const show = (index: number, text: string | null = null) => {
    if (index === showing) return setCaption(text);
    showing = index;
    const file = files[index]!;
    const img = doc.createElement('img');
    img.className = 'picture-image';
    img.alt = '';
    img.decoding = 'async';
    img.src = `/${file}`;
    // Out of sight until it has loaded: the picture before it stays up meanwhile.
    img.style.visibility = 'hidden';
    stage.append(img);
    const before = Array.from(stage.querySelectorAll('img')).filter((i) => i !== img);
    const start = () => {
      if (index !== showing) return img.remove();
      setCaption(text);
      img.style.visibility = '';
      fade(img, before);
    };
    if (img.complete) start();
    else {
      img.addEventListener('load', start, { once: true });
      img.addEventListener('error', start, { once: true });
    }
    on.picture?.(file);
  };

  /** Fades `img` in over the pictures `before` it, which go once it is in. */
  const fade = (img: HTMLImageElement, before: Element[]) => {
    const drop = () => before.forEach((b) => b.remove());
    if (before.length === 0 || typeof img.animate !== 'function') return drop();
    const fading = img.animate([{ opacity: 0 }, { opacity: 1 }], { duration: FADE_MS, easing: 'ease-out' });
    fading.addEventListener('finish', drop);
  };

  const open = (pictures: readonly string[], name: string) => {
    element.setAttribute('aria-label', name);
    files = pictures;
    line = -1;
    showing = -1;
    caption.textContent = '';
    caption.hidden = true;
    element.hidden = false;
    show(0);
    // The rest load now, so each is ready when its line comes.
    for (const file of pictures.slice(1)) {
      const next = doc.createElement('img');
      next.decoding = 'async';
      next.src = `/${file}`;
    }
    leave.focus({ preventScroll: true });
  };

  const close = () => {
    if (element.hidden) return;
    element.hidden = true;
    stage.replaceChildren();
    files = [];
    showing = -1;
    on.picture?.('');
  };

  /** The player closes the view: the cutscene's lines are skipped up to its `zoomOut`. */
  const leaveView = () => {
    if (element.hidden) return;
    close();
    for (let i = 0; i < MAX_SKIPS && session.state.cue?.line; i++) session.dispatch({ type: 'skip' });
  };

  /** The hotspot a zoom is on, with the pictures it opens if its target is a node of the room's scene with some. */
  const picturesOn = (id: string): { name: string; pictures: readonly string[] } => {
    const room = session.content.rooms[session.state.room];
    const hotspot: Hotspot | undefined = room?.hotspots.find((h) => h.id === id);
    if (!room || !hotspot || !('node' in hotspot.target)) return { name: '', pictures: [] };
    return { name: hotspot.name, pictures: picturesOf(room.model, hotspot.target.node) };
  };

  session.subscribe((event) => {
    if (event.type === 'zoomed') {
      const { name, pictures } = event.hotspot === null ? { name: '', pictures: [] } : picturesOn(event.hotspot);
      if (pictures.length > 0) open(pictures, name);
      else close();
    } else if (event.type === 'roomChanged') {
      close();
    } else if (event.type === 'said' && !element.hidden) {
      line += 1;
      show(Math.min(line, files.length - 1), event.line);
    }
  });
  element.addEventListener('click', (event) => {
    event.stopPropagation();
    leaveView();
  });
  element.addEventListener('pointerdown', (event) => event.stopPropagation());
  doc.addEventListener(
    'keydown',
    (event) => {
      if (element.hidden || event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      leaveView();
    },
    true,
  );

  return { element, open: () => !element.hidden };
}
