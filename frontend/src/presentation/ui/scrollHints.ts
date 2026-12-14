import type { Renderer } from '../renderer';
import type { Session } from '../session';

const SVG = 'http://www.w3.org/2000/svg';

export interface ScrollHints {
  /** Non-blocking overlay holding left/right edge chevrons for wide scrolling rooms. */
  readonly element: HTMLElement;
  /** Locks and hides chevrons while conversations, cutscenes or overlays are open. */
  lock(locked: boolean): void;
  /** Blinks the chevron on `side` when the active hint target lies off-screen in that direction. */
  blink(side: 'left' | 'right' | null): void;
  /** Syncs chevron visibility with the renderer's current pan room each frame. */
  frame(): void;
  destroy(): void;
}

/**
 * Quiet directional edge chevrons (`‹` / `›`) shown on wide rooms whose camera follows the player
 * (`camera.follow: true`) whenever more of the room lies off-screen to the left or right.
 * Clicking a chevron walks Paws in that direction so players can effortlessly explore wide sets.
 */
export function createScrollHints(
  doc: Document,
  session: Session,
  renderer: Pick<Renderer, 'panRoom'>,
): ScrollHints {
  const layer = doc.createElement('div');
  layer.className = 'scroll-hints';

  const makeChevron = (dir: 'left' | 'right') => {
    const button = doc.createElement('button');
    button.type = 'button';
    button.className = `scroll-hint scroll-hint-${dir}`;
    button.setAttribute('aria-label', dir === 'left' ? 'More room to the left' : 'More room to the right');
    button.title = dir === 'left' ? 'Walk left' : 'Walk right';
    button.hidden = true;

    const svg = doc.createElementNS(SVG, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    const path = doc.createElementNS(SVG, 'path');
    path.setAttribute('d', dir === 'left' ? 'M15 5l-7 7 7 7' : 'M9 5l7 7-7 7');
    svg.append(path);
    button.append(svg);

    button.addEventListener('click', () => {
      const room = session.content.rooms[session.state.room];
      if (!room) return;
      const step = room.units === 'metres' ? 4.5 : 320;
      const dx = dir === 'left' ? -step : step;
      session.dispatch({ type: 'walk', to: { x: session.state.at.x + dx, y: session.state.at.y } });
    });

    return button;
  };

  const left = makeChevron('left');
  const right = makeChevron('right');
  layer.append(left, right);

  let locked = false;
  let blinking: 'left' | 'right' | null = null;

  const blocked = (): boolean =>
    locked ||
    session.state.cue !== null ||
    session.state.hidden ||
    session.state.talking !== undefined ||
    session.state.chat !== undefined;

  const update = () => {
    if (blocked()) {
      left.hidden = true;
      right.hidden = true;
      left.classList.remove('hint-blink');
      right.classList.remove('hint-blink');
      return;
    }
    const pan = renderer.panRoom?.() ?? { left: false, right: false };
    left.hidden = !pan.left;
    right.hidden = !pan.right;
    left.classList.toggle('hint-blink', pan.left && blinking === 'left');
    right.classList.toggle('hint-blink', pan.right && blinking === 'right');
  };

  return {
    element: layer,
    lock(isLocked) {
      locked = isLocked;
      if (isLocked) update();
    },
    blink(side) {
      blinking = side;
      update();
    },
    frame: update,
    destroy() {
      layer.remove();
    },
  };
}
