import type { Hotspot, ModelId } from '../../domain';
import type { Session } from '../session';

/**
 * How long a picture takes to pan from one corner to the other, in ms: slow, never dizzying. A
 * line is up for a few seconds (speechMs), so a picture moves about a third of the way while its
 * line shows, at an even pace.
 */
export const PAN_MS = 14_000;
/** How long a picture takes to fade in over the one before it, in ms. */
const FADE_MS = 900;
/** How far in the pan starts and ends, over the scale that just covers the view. */
const ZOOM_FROM = 1.04;
const ZOOM_TO = 1.16;
/** The size a picture is taken to be before its file has loaded: the registry's 2048 x 1536. */
const DEFAULT_SIZE = { width: 2048, height: 1536 } as const;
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
 * in order, each line as the caption, and each picture panning slowly from one corner to the
 * other (the Ken Burns way). It closes on the `zoomOut`, or when the player clicks it, presses
 * Escape or Leave: then the rest of the cutscene's lines are skipped up to its `zoomOut`. While
 * it is open, nothing behind it takes a click. `on.picture` gets the picture showing (its path),
 * and '' once the view closes, for the #game mirror.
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
  const view = doc.defaultView;
  const still = () => view?.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;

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
    stage.append(img);
    const before = Array.from(stage.querySelectorAll('img')).filter((i) => i !== img);
    const start = () => {
      if (index !== showing) return img.remove();
      setCaption(text);
      pan(img, index % 2 === 1, still());
      fade(img, before);
    };
    if (img.complete) start();
    else {
      img.addEventListener('load', start, { once: true });
      img.addEventListener('error', start, { once: true });
    }
    on.picture?.(file);
  };

  /** Pans `img` across the stage, from its top (where a band's name is) down to its bottom. */
  const pan = (img: HTMLImageElement, mirrored: boolean, reduced: boolean) => {
    const w = stage.clientWidth || 1280;
    const h = stage.clientHeight || 800;
    const iw = img.naturalWidth || DEFAULT_SIZE.width;
    const ih = img.naturalHeight || DEFAULT_SIZE.height;
    img.style.width = `${iw}px`;
    img.style.height = `${ih}px`;
    const cover = Math.max(w / iw, h / ih);
    /** The transform that shows the picture at `zoom` times cover, with (fx, fy) of its overflow off to the left and top. */
    const at = (zoom: number, fx: number, fy: number) => {
      const s = cover * zoom;
      return `translate(${(w - iw * s) * fx}px, ${(h - ih * s) * fy}px) scale(${s})`;
    };
    if (reduced || typeof img.animate !== 'function') {
      img.style.transform = at(1, 0.5, 0);
      return;
    }
    const [x0, x1] = mirrored ? [0.8, 0.2] : [0.2, 0.8];
    img.animate([{ transform: at(ZOOM_FROM, x0, 0) }, { transform: at(ZOOM_TO, x1, 1) }], {
      duration: PAN_MS,
      easing: 'linear',
      fill: 'forwards',
    });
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
