import { enterFullscreen, fullscreenSupported, isFullscreen, leaveFullscreen } from '../fullscreen';

const SVG = 'http://www.w3.org/2000/svg';
/** Four corners pointing out (go full screen) or in (leave it), on a 24 unit grid. */
const ENTER = 'M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5';
const LEAVE = 'M9 4v5H4M20 9h-5V4M15 20v-5h5M4 15h5v5';

export interface FullscreenToggle {
  readonly element: HTMLButtonElement;
}

/**
 * A button that puts the game full screen, or takes it out, and shows which it will do. It is
 * hidden where the browser has no Fullscreen API for the page (iOS Safari, where the game goes
 * full screen from the home screen instead).
 */
export function createFullscreenToggle(doc: Document): FullscreenToggle {
  const element = doc.createElement('button');
  element.type = 'button';
  element.className = 'fullscreen-toggle';
  const icon = doc.createElementNS(SVG, 'svg');
  icon.setAttribute('viewBox', '0 0 24 24');
  icon.setAttribute('aria-hidden', 'true');
  const path = doc.createElementNS(SVG, 'path');
  icon.append(path);
  element.append(icon);
  const update = () => {
    const full = isFullscreen(doc);
    const label = full ? 'Leave full screen' : 'Full screen';
    element.setAttribute('aria-label', label);
    element.title = label;
    element.setAttribute('aria-pressed', String(full));
    path.setAttribute('d', full ? LEAVE : ENTER);
  };
  element.hidden = !fullscreenSupported(doc);
  element.addEventListener('click', () => {
    void (isFullscreen(doc) ? leaveFullscreen(doc) : enterFullscreen(doc));
  });
  doc.addEventListener('fullscreenchange', update);
  update();
  return { element };
}
