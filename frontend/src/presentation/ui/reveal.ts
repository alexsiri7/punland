import { hotspotName, isScenery, type Rect } from '../../domain';
import type { Renderer } from '../renderer';
import type { Session } from '../session';
import { SCENE_HEIGHT, SCENE_WIDTH, UI_BAR_HEIGHT } from '../theme';

const SVG = 'http://www.w3.org/2000/svg';
/** An eye with a subtle pupil, on a 24 unit grid, matching fullscreen.ts and mute.ts. */
const EYE = 'M2 12s3.5-6 10-6 10 6 10 6-3.5 6-10 6-10-6-10-6z';

/** How long a tap/click or H toggle reveals hotspot badges before auto-hiding, in ms. */
export const REVEAL_MS = 2500;

/** Scene-pixel margin kept from the 1280 x 640 edges so centred pill badges never clip off-screen. */
const PAD_X = 80;
const PAD_Y = 28;
/** Minimum separation between badge centres before nudging vertically so labels stay readable. */
const MIN_DX = 110;
const MIN_DY = 30;

export interface HotspotReveal {
  /** Subtle HUD toggle button beside mute/fullscreen. */
  readonly button: HTMLButtonElement;
  /** Non-pointer-blocking overlay holding revealed hotspot pill badges. */
  readonly element: HTMLElement;
  /** Non-pointer-blocking overlay holding the persistent blinking beacon for a hinted hotspot. */
  readonly beacon: HTMLElement;
  /** Blinks the Eye button to signal that a hint is ready. */
  blinkEye(on: boolean): void;
  /** Persistently blinks a single hotspot in the current room until cleared (or null to clear). */
  blinkHotspot(id: string | null): void;
  /** If the persistently blinking hotspot lies off-screen in a wide room, returns which side. */
  offscreenHintSide(): 'left' | 'right' | null;
  /** Locks the control and hides any active reveal (conversations, picture view). */
  lock(locked: boolean): void;
  /** Keeps badge and beacon positions aligned while visible (camera pan, patrolling characters). */
  frame(): void;
  /** Removes listeners and DOM nodes. */
  destroy(): void;
}

/**
 * Classic point-and-click hotspot reveal + Eye hint trigger: holding Space, pressing H, or tapping
 * the HUD eye button shows crisp indie-dusk pill badges over every currently present clickable
 * hotspot in the room AND triggers a contextual hint (with one target remaining blinking).
 * Tab is intentionally left untouched for standard keyboard focus traversal.
 */
export function createHotspotReveal(
  doc: Document,
  session: Session,
  renderer: Pick<Renderer, 'hotspotBounds'>,
  onHint?: () => void,
): HotspotReveal {
  const button = doc.createElement('button');
  button.type = 'button';
  button.className = 'reveal-toggle';
  button.setAttribute('aria-label', 'Show interactive hotspots');
  button.title = 'Show hotspots & hint (Space / H)';
  button.setAttribute('aria-pressed', 'false');

  const icon = doc.createElementNS(SVG, 'svg');
  icon.setAttribute('viewBox', '0 0 24 24');
  icon.setAttribute('aria-hidden', 'true');
  const eye = doc.createElementNS(SVG, 'path');
  eye.setAttribute('d', EYE);
  const pupil = doc.createElementNS(SVG, 'circle');
  pupil.setAttribute('cx', '12');
  pupil.setAttribute('cy', '12');
  pupil.setAttribute('r', '2.5');
  icon.append(eye, pupil);
  button.append(icon);

  const layer = doc.createElement('div');
  layer.className = 'hotspot-reveal';
  layer.setAttribute('aria-hidden', 'true');
  layer.hidden = true;

  const beaconLayer = doc.createElement('div');
  beaconLayer.className = 'hint-beacon-layer';
  beaconLayer.setAttribute('aria-hidden', 'true');
  beaconLayer.hidden = true;

  const beaconEl = doc.createElement('span');
  beaconEl.className = 'hint-beacon hint-blink';
  beaconLayer.append(beaconEl);

  const totalHeight = SCENE_HEIGHT + UI_BAR_HEIGHT;
  const listening = new AbortController();
  const { signal } = listening;
  const badges = new Map<string, HTMLSpanElement>();
  let locked = false;
  let showing = false;
  let held = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let everConnected = false;
  let hintedHotspot: string | null = null;
  let offscreenSide: 'left' | 'right' | null = null;

  const blocked = (): boolean =>
    locked ||
    session.state.cue !== null ||
    session.state.hidden ||
    session.state.talking !== undefined ||
    session.state.chat !== undefined;

  const renderBeacon = () => {
    offscreenSide = null;
    if (!hintedHotspot || blocked()) {
      beaconLayer.hidden = true;
      return;
    }
    const room = session.content.rooms[session.state.room];
    const h = room?.hotspots.find((item) => item.id === hintedHotspot);
    if (!h || !session.isPresent(h)) {
      hintedHotspot = null;
      beaconLayer.hidden = true;
      return;
    }
    const rect = renderer.hotspotBounds(h.id);
    if (!rect) {
      beaconLayer.hidden = true;
      return;
    }
    if (rect.x + rect.width <= 0) {
      offscreenSide = 'left';
      beaconLayer.hidden = true;
      return;
    }
    if (rect.x >= SCENE_WIDTH) {
      offscreenSide = 'right';
      beaconLayer.hidden = true;
      return;
    }
    if (!inScene(rect)) {
      beaconLayer.hidden = true;
      return;
    }
    // While the full reveal overlay is already up, highlight the matching badge instead of doubling pills.
    if (showing) {
      beaconLayer.hidden = true;
      return;
    }
    const cx = clamp(rect.x + rect.width / 2, PAD_X, SCENE_WIDTH - PAD_X);
    const cy = clamp(rect.y + rect.height / 2, PAD_Y, SCENE_HEIGHT - PAD_Y);
    beaconEl.dataset.hotspot = h.id;
    beaconEl.textContent = hotspotName(session.content, session.state, h);
    beaconEl.style.left = `${(100 * cx) / SCENE_WIDTH}%`;
    beaconEl.style.top = `${(100 * cy) / totalHeight}%`;
    beaconLayer.hidden = false;
  };

  const hide = () => {
    clearTimeout(timer);
    timer = undefined;
    held = false;
    if (!showing) return;
    showing = false;
    layer.hidden = true;
    layer.replaceChildren();
    badges.clear();
    button.setAttribute('aria-pressed', 'false');
    renderBeacon();
  };

  const renderBadges = () => {
    const room = session.content.rooms[session.state.room];
    if (!room) {
      hide();
      return;
    }
    const entries: { id: string; name: string; x: number; y: number }[] = [];
    for (const h of room.hotspots) {
      if (!session.isPresent(h) || isScenery(h)) continue;
      const rect = renderer.hotspotBounds(h.id);
      if (!rect || !inScene(rect)) continue;
      entries.push({
        id: h.id,
        name: hotspotName(session.content, session.state, h),
        x: clamp(rect.x + rect.width / 2, PAD_X, SCENE_WIDTH - PAD_X),
        y: clamp(rect.y + rect.height / 2, PAD_Y, SCENE_HEIGHT - PAD_Y),
      });
    }
    // Gently separate badges whose centres would otherwise stack on top of one another.
    const placed: { x: number; y: number }[] = [];
    for (const entry of entries) {
      for (const other of placed) {
        if (Math.abs(entry.x - other.x) < MIN_DX && Math.abs(entry.y - other.y) < MIN_DY) {
          const down = other.y + MIN_DY;
          entry.y = down <= SCENE_HEIGHT - PAD_Y ? down : clamp(other.y - MIN_DY, PAD_Y, SCENE_HEIGHT - PAD_Y);
        }
      }
      placed.push({ x: entry.x, y: entry.y });
    }

    const activeIds = new Set(entries.map((e) => e.id));
    for (const [id, el] of badges) {
      if (!activeIds.has(id)) {
        el.remove();
        badges.delete(id);
      }
    }
    for (const entry of entries) {
      let badge = badges.get(entry.id);
      if (!badge) {
        badge = doc.createElement('span');
        badge.className = 'hotspot-reveal-badge';
        badge.dataset.hotspot = entry.id;
        badge.textContent = entry.name;
        badges.set(entry.id, badge);
        layer.append(badge);
      } else if (badge.textContent !== entry.name) {
        badge.textContent = entry.name;
      }
      badge.classList.toggle('hint-blink', hintedHotspot === entry.id);
      badge.style.left = `${(100 * entry.x) / SCENE_WIDTH}%`;
      badge.style.top = `${(100 * entry.y) / totalHeight}%`;
    }
  };

  const show = (triggerHint: boolean) => {
    if (blocked()) {
      hide();
      return;
    }
    button.classList.remove('hint-blink');
    if (triggerHint) onHint?.();
    showing = true;
    layer.hidden = false;
    button.setAttribute('aria-pressed', 'true');
    renderBadges();
    renderBeacon();
  };

  const revealBriefly = () => {
    if (blocked()) return;
    clearTimeout(timer);
    held = false;
    show(true);
    timer = setTimeout(() => {
      timer = undefined;
      if (!held) hide();
    }, REVEAL_MS);
  };

  const checkConnected = (): boolean => {
    if (button.isConnected || layer.isConnected) {
      everConnected = true;
      return true;
    }
    if (everConnected) {
      destroy();
      return false;
    }
    return true;
  };

  button.addEventListener(
    'click',
    () => {
      if (blocked()) return;
      if (showing && !held) hide();
      else revealBriefly();
    },
    { signal },
  );

  doc.addEventListener(
    'keydown',
    (event) => {
      if (!checkConnected()) return;
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      const isSpace = event.code === 'Space' || event.key === ' ';
      if (isSpace) {
        if (isInteractiveElement(event.target) || isInteractiveElement(doc.activeElement)) return;
        if (blocked()) return;
        event.preventDefault();
        if (!held) {
          clearTimeout(timer);
          timer = undefined;
          held = true;
          show(true);
        }
        return;
      }
      if (event.key === 'h' || event.key === 'H') {
        if (event.repeat) return;
        if (isTextInput(event.target) || isTextInput(doc.activeElement)) return;
        if (blocked()) return;
        if (showing && !held) hide();
        else revealBriefly();
        return;
      }
      if (event.key === 'Escape' && showing && !held) {
        hide();
      }
    },
    { signal },
  );

  doc.addEventListener(
    'keyup',
    (event) => {
      if (!checkConnected()) return;
      if ((event.code === 'Space' || event.key === ' ') && held) {
        hide();
      }
    },
    { signal },
  );

  doc.defaultView?.addEventListener(
    'blur',
    () => {
      if (held) hide();
    },
    { signal },
  );

  const unsubscribe = session.subscribe((event) => {
    if (
      event.type === 'roomChanged' ||
      event.type === 'conversationStarted' ||
      event.type === 'chatStarted' ||
      event.type === 'playerHidden'
    ) {
      if (event.type === 'roomChanged') hintedHotspot = null;
      hide();
      renderBeacon();
    } else if (event.type === 'hotspotShown' || event.type === 'hotspotHidden') {
      if (event.type === 'hotspotHidden' && event.hotspot === hintedHotspot) {
        hintedHotspot = null;
      }
      if (showing) renderBadges();
      renderBeacon();
    }
  });

  function destroy() {
    hide();
    hintedHotspot = null;
    beaconLayer.hidden = true;
    listening.abort();
    unsubscribe();
    button.remove();
    layer.remove();
    beaconLayer.remove();
  }

  return {
    button,
    element: layer,
    beacon: beaconLayer,
    blinkEye(on) {
      button.classList.toggle('hint-blink', on);
    },
    blinkHotspot(id) {
      hintedHotspot = id;
      if (showing) renderBadges();
      renderBeacon();
    },
    offscreenHintSide() {
      return offscreenSide;
    },
    lock(isLocked) {
      locked = isLocked;
      button.toggleAttribute('inert', isLocked);
      if (isLocked && showing) hide();
      renderBeacon();
    },
    frame() {
      if (showing) {
        if (blocked()) hide();
        else renderBadges();
      }
      renderBeacon();
    },
    destroy,
  };
}

function clamp(value: number, min: number, max: number): number {
  return Math.max(min, Math.min(max, value));
}

function inScene(rect: Rect): boolean {
  return rect.x + rect.width > 0 && rect.x < SCENE_WIDTH && rect.y + rect.height > 0 && rect.y < SCENE_HEIGHT;
}

function isTextInput(el: EventTarget | null): boolean {
  if (!el || typeof (el as HTMLElement).tagName !== 'string') return false;
  const node = el as HTMLElement;
  const tag = node.tagName;
  return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || node.isContentEditable;
}

function isInteractiveElement(el: EventTarget | null): boolean {
  if (isTextInput(el)) return true;
  if (!el || typeof (el as HTMLElement).tagName !== 'string') return false;
  const node = el as HTMLElement;
  const tag = node.tagName;
  if (tag === 'BUTTON' || tag === 'A' || tag === 'SUMMARY') return true;
  const role = node.getAttribute?.('role');
  return role === 'button' || role === 'link' || role === 'checkbox' || role === 'switch' || role === 'menuitem';
}
