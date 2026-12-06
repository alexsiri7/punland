import type { Session } from '../session';

/** How long a fade takes at most with reduced motion asked for, in ms: a short cut. */
export const STILL_FADE_MS = 120;

/**
 * The view faded to a colour (a `fade` effect): over the scene and the UI bar, under the lines
 * said and the conversation panel, so a line can be read over it. It takes no clicks. It fades in
 * over the effect's `ms`, stays, and fades out again; with reduced motion asked for, over
 * STILL_FADE_MS at most. Hidden while the view is clear.
 */
export function createFade(doc: Document, session: Session): HTMLElement {
  const element = doc.createElement('div');
  element.className = 'fade';
  element.hidden = true;
  element.setAttribute('aria-hidden', 'true');
  element.style.opacity = '0';
  const view = doc.defaultView;
  const still = () => view?.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;
  let clearing: ReturnType<typeof setTimeout> | undefined;
  session.subscribe((event) => {
    if (event.type !== 'faded') return;
    const ms = still() ? Math.min(event.ms, STILL_FADE_MS) : event.ms;
    clearTimeout(clearing);
    element.dataset.colour = event.colour;
    element.style.transitionDuration = `${ms}ms`;
    if (event.fade === 'out') {
      element.hidden = false;
      // Laid out at its opacity so far first, so the change to 1 is a transition.
      element.getBoundingClientRect();
      element.style.opacity = '1';
    } else {
      element.style.opacity = '0';
      clearing = setTimeout(() => {
        element.hidden = true;
      }, ms);
    }
  });
  return element;
}
