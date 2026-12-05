/**
 * Which layout the game takes on the screen it is played on (openspec scenes, "Playing on a
 * phone"). The renderer sizes its canvas by it and the UI (style.css, `.ui.phone`) lays its
 * parts out by it, so both ask here.
 */

/** A phone held sideways: touch first and short. The scene fills the screen, the UI lies over its foot. */
export const PHONE_LANDSCAPE = '(pointer: coarse) and (orientation: landscape) and (max-height: 540px)';

/**
 * How tall the conversation panel is at most on a phone held sideways, in CSS pixels: a line of
 * the character's, three replies and one's own reply box (style.css, `.ui.phone .dialogue`). It
 * covers the scene's foot there, so a close-up frames the two's faces in what is left above it.
 */
export const PHONE_PANEL = 236;

/**
 * The share of the scene's height, from its top, that a phone's conversation panel leaves clear,
 * with the scene drawn `sceneHeight` CSS pixels tall; never less than a third.
 */
export function phoneBand(sceneHeight: number): number {
  if (sceneHeight <= 0) return 1;
  return Math.min(1, Math.max(1 / 3, 1 - PHONE_PANEL / sceneHeight));
}

/** A phone held upright: the game asks for it to be turned sideways, and waits. */
export const PHONE_PORTRAIT = '(pointer: coarse) and (orientation: portrait) and (max-width: 540px)';

/** Whether the media query holds in the window (never without matchMedia, as in jsdom). */
export function holds(view: Window | null | undefined, query: string): boolean {
  return view?.matchMedia?.(query).matches ?? false;
}

/** A touch screen first (a phone or a tablet): the game goes full screen on the first tap. */
export const TOUCH_FIRST = '(pointer: coarse)';
