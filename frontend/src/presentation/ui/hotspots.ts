import type { Hotspot, Rect } from '../../domain';
import { SCENE_HEIGHT, SCENE_WIDTH, UI_BAR_HEIGHT } from '../theme';

export interface HotspotLayer {
  readonly element: HTMLElement;
  /** Gives a hotspot that has come into the room its button, or remembers it until its bounds are known. Returns true once placed. */
  add(h: Hotspot): boolean;
  /** Takes one hotspot's button away, e.g. once its item is picked up. */
  remove(id: string): void;
  /** Lays a hotspot's button over where it is drawn now, creating it if its bounds just became known. Returns true if placed. */
  place(id: string): boolean;
  /** Lays every button over where its hotspot is drawn now, creating buttons for any whose bounds are now known. */
  placeAll(): void;
  /** Whether any added hotspot is still waiting for its bounds to be known. */
  hasPending(): boolean;
  /** Tries to place any added hotspots still waiting for their bounds. */
  placePending(): void;
  /** Flashes the hotspots that are news (`data-new`), and stops flashing the rest. */
  mark(ids: ReadonlySet<string>): void;
  /** Names every button again, as `label` names its hotspot now (a stranger whose name was just heard). */
  relabel(): void;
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
  /** A hotspot's accessible name now: its name, or a stranger's description (domain/names.ts). */
  label: (h: Hotspot) => string = (h) => h.name,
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
  const pending = new Map<string, { h: Hotspot; pressed?: boolean }>();
  let news: ReadonlySet<string> = new Set();
  const lay = (button: HTMLButtonElement, rect: Rect) => {
    button.hidden = !inScene(rect);
    button.style.left = `${(100 * rect.x) / SCENE_WIDTH}%`;
    button.style.top = `${(100 * rect.y) / height}%`;
    button.style.width = `${(100 * rect.width) / SCENE_WIDTH}%`;
    button.style.height = `${(100 * rect.height) / height}%`;
  };
  const createButton = (h: Hotspot, rect: Rect, pressed?: boolean) => {
    const button = doc.createElement('button');
    button.type = 'button';
    button.setAttribute('aria-label', label(h));
    button.dataset.hotspot = h.id;
    // A song's candidate is a toggle: picked or not (worlds spec, "A song from the dream").
    if (h.memory !== undefined) button.setAttribute('aria-pressed', String(pressed ?? false));
    button.toggleAttribute('data-new', news.has(h.id));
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
  const place = (id: string): boolean => {
    const waiting = pending.get(id);
    if (waiting) {
      const rect = bounds(waiting.h);
      if (!rect) return false;
      pending.delete(id);
      createButton(waiting.h, rect, waiting.pressed);
      return true;
    }
    const shown = buttons.get(id);
    const rect = shown && bounds(shown.h);
    if (!shown || !rect) return false;
    lay(shown.button, rect);
    return true;
  };
  const add = (h: Hotspot): boolean => {
    const existing = buttons.get(h.id);
    if (existing) {
      const rect = bounds(existing.h);
      if (rect) lay(existing.button, rect);
      return true;
    }
    const rect = bounds(h);
    if (!rect) {
      pending.set(h.id, { h });
      return false;
    }
    pending.delete(h.id);
    createButton(h, rect);
    return true;
  };
  for (const h of hotspots) add(h);
  return {
    element: layer,
    add,
    remove(id) {
      pending.delete(id);
      buttons.get(id)?.button.remove();
      buttons.delete(id);
    },
    place,
    placeAll() {
      for (const id of [...pending.keys()]) place(id);
      for (const { h, button } of buttons.values()) {
        const rect = bounds(h);
        if (rect) lay(button, rect);
      }
    },
    hasPending() {
      return pending.size > 0;
    },
    placePending() {
      for (const id of [...pending.keys()]) place(id);
    },
    mark(ids) {
      news = ids;
      for (const { h, button } of buttons.values()) button.toggleAttribute('data-new', ids.has(h.id));
    },
    relabel() {
      for (const { h, button } of buttons.values()) button.setAttribute('aria-label', label(h));
    },
    press(id, pressed) {
      const shown = buttons.get(id);
      if (shown) shown.button.setAttribute('aria-pressed', String(pressed));
      else {
        const waiting = pending.get(id);
        if (waiting) waiting.pressed = pressed;
      }
    },
    destroy() {
      listening.abort();
      layer.remove();
    },
  };
}

const inScene = (rect: Rect): boolean =>
  rect.x + rect.width > 0 && rect.x < SCENE_WIDTH && rect.y + rect.height > 0 && rect.y < SCENE_HEIGHT;
