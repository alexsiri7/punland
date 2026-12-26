import type { Session } from '../session';

export interface PromptView {
  readonly element: HTMLElement;
  /** Whether a prompt is open: the room behind it takes no input. */
  open(): boolean;
}

/**
 * A `prompt` effect's question (schema 1.73), such as the camera's "Should we do a photo shoot?":
 * a card over the scene with a button for each option. Picking one closes it and plays what it
 * does; Escape picks the last option, which content writes as the "not now" one. A `spoken` prompt
 * (its only option) has no card: the cat says it (ui/speech.ts), and a click anywhere picks it.
 */
export function createPromptView(doc: Document, session: Session): PromptView {
  const element = doc.createElement('div');
  element.className = 'prompt-view';
  element.hidden = true;
  element.setAttribute('role', 'dialog');
  element.setAttribute('aria-modal', 'true');
  const sheet = doc.createElement('div');
  sheet.className = 'prompt-sheet';
  const title = doc.createElement('h2');
  title.className = 'prompt-title';
  title.id = 'prompt-title';
  element.setAttribute('aria-labelledby', title.id);
  const actions = doc.createElement('div');
  actions.className = 'prompt-actions';
  sheet.append(title, actions);
  /** The whole view as one unseen button, for a `spoken` prompt. */
  const anywhere = doc.createElement('button');
  anywhere.type = 'button';
  anywhere.className = 'prompt-anywhere';
  anywhere.hidden = true;
  element.append(sheet, anywhere);

  const answer = (option: number) => {
    if (session.state.prompting) session.dispatch({ type: 'answer', option });
  };
  anywhere.addEventListener('click', () => answer(0));
  // Nothing behind it takes a click or a key.
  element.addEventListener('click', (event) => event.stopPropagation());
  element.addEventListener('pointerdown', (event) => event.stopPropagation());
  doc.addEventListener(
    'keydown',
    (event) => {
      const prompting = session.state.prompting;
      if (element.hidden || event.key !== 'Escape' || !prompting) return;
      event.preventDefault();
      event.stopPropagation();
      answer(prompting.options.length - 1);
    },
    true,
  );

  const render = () => {
    const prompting = session.state.prompting;
    if (!prompting) {
      element.hidden = true;
      actions.replaceChildren();
      return;
    }
    title.textContent = prompting.text;
    const spoken = prompting.spoken === true;
    sheet.hidden = spoken;
    anywhere.hidden = !spoken;
    element.classList.toggle('prompt-spoken', spoken);
    if (spoken) {
      actions.replaceChildren();
      anywhere.setAttribute('aria-label', prompting.options[0]?.text ?? prompting.text);
      element.hidden = false;
      anywhere.focus();
      return;
    }
    actions.replaceChildren(
      ...prompting.options.map(({ text }, i) => {
        const button = doc.createElement('button');
        button.type = 'button';
        button.className = 'prompt-option';
        button.textContent = text;
        button.addEventListener('click', () => answer(i));
        return button;
      }),
    );
    element.hidden = false;
    actions.querySelector('button')?.focus();
  };
  session.subscribe((event) => {
    if (event.type === 'prompted' || event.type === 'answered' || event.type === 'roomChanged') render();
  });
  render();

  return { element, open: () => !element.hidden };
}
