import { holds } from '../layout';
import type { Session } from '../session';

/** How long a title card takes to come up and to go, in ms; with reduced motion, it cuts. */
export const CAPTION_EASE_MS = 400;

/**
 * A title card (a `caption` effect, schema 1.62), such as "Three months later.": large letters in
 * the middle of the view, over a `fade` and under the lines said. It comes up, stays, and is gone
 * by the effect's `ms`, when the effects after it run. Dark letters over a fade to white, light
 * ones otherwise. It takes no clicks, and is hidden while there is none, or once a cutscene's wait
 * is skipped. A caption that is an
 * online post's label (`elsewhere`) is shown on the post instead.
 */
export function createCaption(doc: Document, session: Session, elsewhere: () => boolean = () => false): HTMLElement {
  const element = doc.createElement('div');
  element.className = 'caption';
  element.hidden = true;
  element.setAttribute('role', 'status');
  element.style.opacity = '0';
  let going: ReturnType<typeof setTimeout> | undefined;
  let gone: ReturnType<typeof setTimeout> | undefined;
  session.subscribe((event) => {
    if (event.type === 'faded') {
      element.dataset.over = event.fade === 'out' ? event.colour : 'scene';
      return;
    }
    if (event.type === 'skipped' && event.hurried) {
      // A cutscene's wait skipped: the card is gone at once.
      clearTimeout(going);
      clearTimeout(gone);
      element.style.transitionDuration = '0ms';
      element.style.opacity = '0';
      element.hidden = true;
      element.textContent = '';
      return;
    }
    // An online post's label (ui/post.ts) is not a card over the view.
    if (event.type !== 'captioned' || elsewhere()) return;
    clearTimeout(going);
    clearTimeout(gone);
    const ease = holds(doc.defaultView, '(prefers-reduced-motion: reduce)') ? 0 : Math.min(CAPTION_EASE_MS, event.ms / 3);
    element.textContent = event.text;
    element.style.transitionDuration = `${ease}ms`;
    element.hidden = false;
    // Laid out at its opacity so far first, so the change to 1 is a transition.
    element.getBoundingClientRect();
    element.style.opacity = '1';
    going = setTimeout(() => {
      element.style.opacity = '0';
    }, event.ms - ease);
    gone = setTimeout(() => {
      element.hidden = true;
      element.textContent = '';
    }, event.ms);
  });
  return element;
}
