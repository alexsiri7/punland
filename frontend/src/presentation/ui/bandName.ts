import { BAND_NAME_MAX, validateBandName } from '../../domain';
import type { Session } from '../session';

export interface BandNamePrompt {
  readonly element: HTMLElement;
  /** Whether the band-name prompt is open: the room and chat behind it take no input. */
  open(): boolean;
}

/**
 * The band-name prompt dialog (progress spec, "Naming the band", schema 1.50, #602):
 * opened by clicking the `[BAND NAME]` banner on the feed or by a `nameBand` content effect.
 * Validates trimmed text (1–24 chars, letters/digits/spaces/basic punctuation; rejects empty) and
 * allows renaming later. Escape or Cancel closes it without changing `state.bandName`.
 */
export function createBandNamePrompt(doc: Document, session: Session): BandNamePrompt {
  const element = doc.createElement('div');
  element.className = 'band-name-view';
  element.hidden = true;
  element.setAttribute('role', 'dialog');
  element.setAttribute('aria-modal', 'true');

  const sheet = doc.createElement('div');
  sheet.className = 'band-name-sheet';

  const title = doc.createElement('h2');
  title.className = 'band-name-title';
  title.id = 'band-name-title';
  element.setAttribute('aria-labelledby', title.id);

  const hint = doc.createElement('p');
  hint.className = 'band-name-hint';
  hint.textContent = `1–${BAND_NAME_MAX} characters. Letters, numbers, spaces and basic punctuation.`;

  const form = doc.createElement('form');
  form.className = 'band-name-form';
  form.noValidate = true;

  const input = doc.createElement('input');
  input.type = 'text';
  input.className = 'band-name-input';
  input.maxLength = BAND_NAME_MAX;
  input.autocomplete = 'off';
  input.spellcheck = false;
  input.placeholder = 'The Alley Cats';
  input.setAttribute('aria-label', 'Band name');

  const error = doc.createElement('p');
  error.className = 'band-name-error';
  error.setAttribute('role', 'alert');
  error.hidden = true;

  const actions = doc.createElement('div');
  actions.className = 'band-name-actions';

  const cancel = doc.createElement('button');
  cancel.type = 'button';
  cancel.className = 'band-name-cancel';
  cancel.textContent = 'Cancel';

  const save = doc.createElement('button');
  save.type = 'submit';
  save.className = 'band-name-save';
  save.textContent = 'Save';

  actions.append(cancel, save);
  form.append(input, error, actions);
  sheet.append(title, hint, form);
  element.append(sheet);

  const setError = (message: string | null) => {
    error.textContent = message ?? '';
    error.hidden = message === null;
  };

  const close = () => {
    if (session.state.namingBand) session.dispatch({ type: 'cancelBandName' });
  };

  cancel.addEventListener('click', close);
  input.addEventListener('input', () => setError(null));
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    if (!session.state.namingBand) return;
    const check = validateBandName(input.value);
    if (!check.ok) {
      setError(check.error);
      input.focus();
      return;
    }
    setError(null);
    session.dispatch({ type: 'setBandName', name: check.name });
  });

  // Nothing behind it takes a click or Escape key.
  element.addEventListener('click', (event) => event.stopPropagation());
  element.addEventListener('pointerdown', (event) => event.stopPropagation());
  doc.addEventListener(
    'keydown',
    (event) => {
      if (element.hidden || event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      close();
    },
    true,
  );

  const render = () => {
    if (!session.state.namingBand) {
      element.hidden = true;
      setError(null);
      return;
    }
    const opening = element.hidden;
    const current = session.state.bandName;
    title.textContent = current ? 'Rename your band' : 'Name your band';
    element.hidden = false;
    if (opening) {
      input.value = current ?? '';
      setError(null);
      input.focus();
      input.select();
    }
  };

  session.subscribe((event) => {
    if (event.type === 'bandNamePrompted' || event.type === 'bandNamed' || event.type === 'bandNameCancelled') {
      render();
    }
  });
  render();

  return { element, open: () => !element.hidden };
}
