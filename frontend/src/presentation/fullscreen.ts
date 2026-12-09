import { holds, TOUCH_FIRST } from './layout';

/**
 * The game full screen (openspec scenes, "Full screen"): with the Fullscreen API where the
 * browser has it for the page, and turned sideways where the browser can lock that. iOS Safari
 * has no Fullscreen API for a page; there the game goes full screen added to the home screen
 * (index.html's manifest and apple-* tags), and none of this does anything.
 */

/** Whether the browser can put the page full screen (the native app is immersive already). */
export function fullscreenSupported(doc: Document): boolean {
  return !__APP__ && doc.fullscreenEnabled === true && typeof doc.documentElement.requestFullscreen === 'function';
}

/** Whether the page is full screen now. */
export function isFullscreen(doc: Document): boolean {
  return (doc.fullscreenElement ?? null) !== null;
}

/**
 * Puts the page full screen with the browser's bars hidden, then locks it sideways where the
 * browser can. Call it from a tap or click: the request is made before its first await, while
 * the gesture still counts. Resolves whether the page is full screen; a refusal is not an error.
 */
export async function enterFullscreen(doc: Document): Promise<boolean> {
  if (isFullscreen(doc)) return true;
  if (!fullscreenSupported(doc)) return false;
  try {
    await doc.documentElement.requestFullscreen({ navigationUI: 'hide' });
  } catch {
    return false;
  }
  await lockLandscape(doc.defaultView);
  return true;
}

/** Leaves full screen; the browser lets go of the orientation lock with it. */
export async function leaveFullscreen(doc: Document): Promise<void> {
  if (!isFullscreen(doc)) return;
  try {
    await doc.exitFullscreen();
  } catch {
    // Already left, by the browser's own back gesture.
  }
}

/** Not every browser has lock (desktop ones, and lib.dom no longer types it): only full screen, and never fatal. */
async function lockLandscape(view: Window | null): Promise<void> {
  const orientation = view?.screen?.orientation as (ScreenOrientation & { lock?: (to: string) => Promise<void> }) | undefined;
  try {
    await orientation?.lock?.('landscape');
  } catch {
    // The browser can't lock it here: the game asks for the phone to be turned instead.
  }
}

/**
 * On a touch screen, the first tap anywhere (New game, Continue, or the room when play starts
 * straight away) puts the game full screen, once: after the player leaves full screen, only the
 * full-screen button brings it back. A mouse and keyboard leave the page as it is.
 */
export function fullscreenOnFirstTap(doc: Document): void {
  if (!holds(doc.defaultView, TOUCH_FIRST) || !fullscreenSupported(doc)) return;
  const tapped = (event: Event) => {
    if (event instanceof PointerEvent && event.type === 'pointerup' && event.pointerType === 'mouse') return;
    doc.removeEventListener('pointerup', tapped, true);
    doc.removeEventListener('click', tapped, true);
    void enterFullscreen(doc);
  };
  doc.addEventListener('pointerup', tapped, true);
  doc.addEventListener('click', tapped, true);
}
