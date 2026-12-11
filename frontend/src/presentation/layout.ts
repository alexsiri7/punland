/**
 * Which layout the game takes on the screen it is played on (openspec scenes, "Playing on a
 * phone"). The renderer sizes its canvas by it and the UI (style.css, `.ui.phone`) lays its
 * parts out by it, so both ask here.
 */

/** A phone held sideways: touch first and short. The scene fills the screen, the UI lies over its foot. */
export const PHONE_LANDSCAPE = '(pointer: coarse) and (orientation: landscape) and (max-height: 540px)';

/**
 * How much of the scene's width, from its right edge, the conversation drawer covers (style.css,
 * `.dialogue`): 430 of the scene's 1280 pixels on a desktop, 42% of the screen on a phone held
 * sideways. A close-up frames the two's faces in what is left of it.
 */
export const DRAWER = 430 / 1280;
export const PHONE_DRAWER = 0.42;

/** A phone held upright: the game asks for it to be turned sideways, and waits. */
export const PHONE_PORTRAIT = '(pointer: coarse) and (orientation: portrait) and (max-width: 540px)';

/** Whether the media query holds in the window (never without matchMedia, as in jsdom). */
export function holds(view: Window | null | undefined, query: string): boolean {
  return view?.matchMedia?.(query).matches ?? false;
}

/** A touch screen first (a phone or a tablet): the game goes full screen on the first tap. */
export const TOUCH_FIRST = '(pointer: coarse)';
