import { enterFullscreen, fullscreenSupported, homeScreenOnly, isFullscreen, leaveFullscreen, onIos } from '../fullscreen';

const SVG = 'http://www.w3.org/2000/svg';
/** Four corners pointing out (go full screen) or in (leave it), on a 24 unit grid. */
const ENTER = 'M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5';
const LEAVE = 'M9 4v5H4M20 9h-5V4M15 20v-5h5M4 15h5v5';

let nextHowId = 0;

export interface FullscreenToggle {
  /** The button, and on a phone that goes full screen only from the home screen, the note it opens. */
  readonly element: HTMLElement;
}

/**
 * A button that puts the game full screen, or takes it out, and shows which it will do. Where the
 * browser has no Fullscreen API for the page and only the home screen plays it full screen
 * (Safari on iPhone), the button opens a note on adding the game to the home screen instead. It
 * is hidden where there is no full screen to have: opened from the home screen already, or a
 * computer's browser without the API.
 */
export function createFullscreenToggle(doc: Document): FullscreenToggle {
  const button = doc.createElement('button');
  button.type = 'button';
  button.className = 'fullscreen-toggle';
  const icon = doc.createElementNS(SVG, 'svg');
  icon.setAttribute('viewBox', '0 0 24 24');
  icon.setAttribute('aria-hidden', 'true');
  const path = doc.createElementNS(SVG, 'path');
  icon.append(path);
  button.append(icon);

  if (homeScreenOnly(doc)) return homeScreenHow(doc, button, path);

  const update = () => {
    const full = isFullscreen(doc);
    const label = full ? 'Leave full screen' : 'Full screen';
    button.setAttribute('aria-label', label);
    button.title = label;
    button.setAttribute('aria-pressed', String(full));
    path.setAttribute('d', full ? LEAVE : ENTER);
  };
  button.hidden = !fullscreenSupported(doc);
  button.addEventListener('click', () => {
    void (isFullscreen(doc) ? leaveFullscreen(doc) : enterFullscreen(doc));
  });
  doc.addEventListener('fullscreenchange', update);
  update();
  return { element: button };
}

/** The button with the note it opens and closes: how to add the game to the home screen, and play it from there. */
function homeScreenHow(doc: Document, button: HTMLButtonElement, path: SVGPathElement): FullscreenToggle {
  const wrap = doc.createElement('div');
  wrap.className = 'fullscreen-how-wrap';
  const id = `fullscreen-how-${++nextHowId}`;
  button.setAttribute('aria-label', 'Full screen');
  button.title = 'Full screen';
  button.setAttribute('aria-expanded', 'false');
  button.setAttribute('aria-controls', id);
  path.setAttribute('d', ENTER);

  const note = doc.createElement('section');
  note.id = id;
  note.className = 'fullscreen-how';
  note.setAttribute('role', 'region');
  note.setAttribute('aria-label', 'Play full screen');
  note.hidden = true;
  const title = doc.createElement('p');
  title.className = 'fullscreen-how-title';
  title.textContent = 'Play full screen';
  const steps = doc.createElement('ol');
  const lines = onIos(doc)
    ? ['Tap Share (the square with an arrow; on newer iPhones, under ···).', 'Choose Add to Home Screen.', 'Open Tune Story from your home screen.']
    : ['Open your browser’s menu.', 'Choose Add to Home Screen, or Install.', 'Open Tune Story from your home screen.'];
  for (const line of lines) {
    const step = doc.createElement('li');
    step.textContent = line;
    steps.append(step);
  }
  const after = doc.createElement('p');
  after.className = 'fullscreen-how-note';
  after.textContent = 'It plays with no browser bars. Sign in there once; your game is saved to your account.';
  const close = doc.createElement('button');
  close.type = 'button';
  close.className = 'fullscreen-how-close';
  close.textContent = 'Got it';
  note.append(title, steps, after, close);

  const show = (open: boolean) => {
    note.hidden = !open;
    button.setAttribute('aria-expanded', String(open));
  };
  button.addEventListener('click', () => show(note.hidden === true));
  close.addEventListener('click', () => show(false));
  wrap.append(button, note);
  return { element: wrap };
}
