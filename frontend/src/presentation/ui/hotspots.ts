import type { Hotspot, Rect } from '../../domain';
import { SCENE_HEIGHT, SCENE_WIDTH, UI_BAR_HEIGHT } from '../theme';

export interface HotspotLayer {
  readonly element: HTMLElement;
  /** Gives a hotspot that has come into the room its button. */
  add(h: Hotspot): void;
  /** Takes one hotspot's button away, e.g. once its item is picked up. */
  remove(id: string): void;
  /** Lays a hotspot's button over where it is drawn now, e.g. while a `move` takes it somewhere. */
  place(id: string): void;
  /** Lays every button over where its hotspot is drawn now, e.g. while the camera pans. */
  placeAll(): void;
  /** Marks a song's candidate as picked or not (`aria-pressed`). */
  press(id: string, pressed: boolean): void;
  destroy(): void;
}

/**
 * A room's hotspots as invisible buttons over the canvas, at their `bounds` in scene pixels, so
 * a player with a keyboard or a screen reader can use them too, each with its hotspot's id as
 * `data-hotspot`. A hotspot without bounds isn't drawn and gets no button, and one drawn wholly
 * outside the scene (moved off-screen) has its button hidden. Clicks that miss a hotspot fall through to the canvas, and so do all
 * clicks when the renderer `picksHotspots` itself.
 */
export function createHotspotLayer(
  doc: Document,
  hotspots: readonly Hotspot[],
  bounds: (h: Hotspot) => Rect | null,
  picksHotspots: boolean,
  on: { hover(h: Hotspot | null): void; activate(h: Hotspot, run?: boolean): void },
): HotspotLayer {
  const layer = doc.createElement('div');
  layer.className = 'hotspots';
  layer.classList.toggle('pointer-through', picksHotspots);
  layer.setAttribute('role', 'group');
  layer.setAttribute('aria-label', 'Hotspots');
  const height = SCENE_HEIGHT + UI_BAR_HEIGHT;
  // Removing a focused or hovered button fires blur/pointerleave; the room is gone by then.
  const listening = new AbortController();
  const { signal } = listening;
  const buttons = new Map<string, { h: Hotspot; button: HTMLButtonElement }>();
  const lay = (button: HTMLButtonElement, rect: Rect) => {
    button.hidden = !inScene(rect);
    button.style.left = `${(100 * rect.x) / SCENE_WIDTH}%`;
    button.style.top = `${(100 * rect.y) / height}%`;
    button.style.width = `${(100 * rect.width) / SCENE_WIDTH}%`;
    button.style.height = `${(100 * rect.height) / height}%`;
  };
  const add = (h: Hotspot) => {
    const rect = bounds(h);
    if (!rect) return;
    const button = doc.createElement('button');
    button.type = 'button';
    button.setAttribute('aria-label', h.name);
    button.dataset.hotspot = h.id;
    // A song's candidate is a toggle: picked or not (worlds spec, "A song from the dream").
    if (h.memory !== undefined) button.setAttribute('aria-pressed', 'false');
    lay(button, rect);
    button.addEventListener('pointerenter', () => on.hover(h), { signal });
    button.addEventListener('focus', () => on.hover(h), { signal });
    button.addEventListener('pointerleave', () => on.hover(null), { signal });
    button.addEventListener('blur', () => on.hover(null), { signal });
    button.addEventListener('click', () => on.activate(h), { signal });
    button.addEventListener('dblclick', () => on.activate(h, true), { signal });
    layer.append(button);
    buttons.set(h.id, { h, button });
  };
  for (const h of hotspots) add(h);
  return {
    element: layer,
    add,
    remove(id) {
      buttons.get(id)?.button.remove();
      buttons.delete(id);
    },
    place(id) {
      const shown = buttons.get(id);
      const rect = shown && bounds(shown.h);
      if (shown && rect) lay(shown.button, rect);
    },
    placeAll() {
      for (const { h, button } of buttons.values()) {
        const rect = bounds(h);
        if (rect) lay(button, rect);
      }
    },
    press(id, pressed) {
      buttons.get(id)?.button.setAttribute('aria-pressed', String(pressed));
    },
    destroy() {
      listening.abort();
      layer.remove();
    },
  };
}

const inScene = (rect: Rect): boolean =>
  rect.x + rect.width > 0 && rect.x < SCENE_WIDTH && rect.y + rect.height > 0 && rect.y < SCENE_HEIGHT;
