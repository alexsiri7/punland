import type { SoundPlayer } from '../audio';
import { remember, remembered } from './remember';

const SVG = 'http://www.w3.org/2000/svg';
/** A speaker, on a 24 unit grid, with sound waves (on) or a cross (muted). */
const SPEAKER = 'M4 9h4l5-4v14l-5-4H4z';
const WAVES = 'M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12';
const CROSS = 'M16 9l6 6M22 9l-6 6';
/** Where the player's mute is kept (the browser's localStorage). */
export const MUTED_KEY = 'punland.muted';

export interface MuteToggle {
  readonly element: HTMLButtonElement;
}

/**
 * A button that turns the game's sound off and on again, beside the full-screen button. The
 * choice is kept for the next visit.
 */
export function createMuteToggle(doc: Document, player: Pick<SoundPlayer, 'muted' | 'setMuted'>): MuteToggle {
  const element = doc.createElement('button');
  element.type = 'button';
  element.className = 'mute-toggle';
  const icon = doc.createElementNS(SVG, 'svg');
  icon.setAttribute('viewBox', '0 0 24 24');
  icon.setAttribute('aria-hidden', 'true');
  const speaker = doc.createElementNS(SVG, 'path');
  speaker.setAttribute('d', SPEAKER);
  const mark = doc.createElementNS(SVG, 'path');
  icon.append(speaker, mark);
  element.append(icon);
  const update = () => {
    const muted = player.muted();
    // A toggle button: its name stays, aria-pressed says whether the sound is off.
    element.setAttribute('aria-label', 'Mute');
    element.title = muted ? 'Sound off' : 'Sound on';
    element.setAttribute('aria-pressed', String(muted));
    mark.setAttribute('d', muted ? CROSS : WAVES);
  };
  if (remembered(doc, MUTED_KEY) === 'true') player.setMuted(true);
  element.addEventListener('click', () => {
    player.setMuted(!player.muted());
    remember(doc, MUTED_KEY, String(player.muted()));
    update();
  });
  update();
  return { element };
}
