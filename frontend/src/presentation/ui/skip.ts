import type { Session } from '../session';

/**
 * At most this many waits are skipped by one press of Skip, in case a cutscene never ends (one
 * that goes on to another room's cutscene and back, say).
 */
export const MAX_SKIPS = 256;

export interface SkipButton {
  readonly element: HTMLButtonElement;
  /** Shown while a cutscene plays (a wait under way), beside the conversation drawer when it is open. */
  update(): void;
}

/**
 * The Skip button (scenes spec, "Skipping a cutscene"): in the scene's bottom right corner while a
 * cutscene plays, left of the conversation drawer when that is open. A press skips every line and
 * every wait of the cutscene, one after another, as "." does one of them, until the cutscene is
 * over or hands over to the player: a conversation, a choice, a song to pick, a panel.
 */
export function createSkipButton(
  doc: Document,
  session: Session,
  /** Whether the drawer is up: also once its chat is over, with what it set off still playing. */
  drawerUp: () => boolean = () => false,
): SkipButton {
  const element = doc.createElement('button');
  element.type = 'button';
  element.className = 'skip-cutscene';
  element.textContent = 'Skip';
  element.title = 'Skip the cutscene';
  element.setAttribute('aria-label', 'Skip the cutscene');
  element.hidden = true;
  element.addEventListener('click', (event) => {
    event.stopPropagation();
    for (let i = 0; i < MAX_SKIPS && session.state.cue !== null; i++) session.dispatch({ type: 'skip' });
    update();
  });
  const update = () => {
    // Held to look at (dev mode's step back), the scene shows without it.
    const playing = session.state.cue !== null && !session.paused;
    if (element.hidden === playing) element.hidden = !playing;
    const beside = drawerUp() || session.state.talking !== undefined || session.state.chat !== undefined;
    if (beside) element.dataset.beside = 'drawer';
    else delete element.dataset.beside;
  };
  return { element, update };
}
