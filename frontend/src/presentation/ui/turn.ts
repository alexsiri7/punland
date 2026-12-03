import { holds, PHONE_PORTRAIT } from '../layout';

export interface TurnPrompt {
  readonly element: HTMLElement;
  /** Whether the prompt is up: the game waits under it. */
  showing(): boolean;
}

/**
 * Over the whole game while a phone is held upright (layout.ts): a prompt to turn it sideways,
 * which takes the taps, and the game waits under it. It goes once the phone is turned.
 */
export function createTurnPrompt(doc: Document): TurnPrompt {
  const element = doc.createElement('div');
  element.className = 'turn';
  element.setAttribute('role', 'status');
  const text = doc.createElement('p');
  text.textContent = 'Turn your phone sideways to play.';
  element.append(text);
  const query = doc.defaultView?.matchMedia?.(PHONE_PORTRAIT);
  const update = () => {
    element.hidden = !holds(doc.defaultView, PHONE_PORTRAIT);
  };
  query?.addEventListener?.('change', update);
  update();
  return {
    element,
    showing: () => !element.hidden,
  };
}
