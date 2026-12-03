import { holds, PHONE_LANDSCAPE } from '../layout';
import type { Renderer } from '../renderer';
import { SCENE_HEIGHT, SCENE_WIDTH, UI_BAR_HEIGHT } from '../theme';

export interface Overlay {
  /** Where every UI part goes: it covers the canvas and the 160 px UI bar it draws under the scene. */
  readonly root: HTMLElement;
  /** Lines the overlay up with the renderer's canvas, now and whenever it is resized. */
  follow(renderer: Pick<Renderer, 'canvas' | 'onResize'>): void;
}

/**
 * The UI's root, lined up with the canvas wherever the scale manager puts it. Its --s is
 * the canvas scale, so style.css sizes the UI in scene pixels with calc(<px> * var(--s)).
 * Hidden until there is a canvas to line up with. It is always the whole 1280 x 800 frame high,
 * so the UI's parts are placed in it by scene pixels. On a phone held sideways (layout.ts) the
 * canvas can be shorter than that frame: the root has the class `phone` and --canvas-height, the
 * canvas's height, and style.css lays the UI bar and the rest over the scene's foot.
 */
export function createOverlay(container: HTMLElement): Overlay {
  const root = container.ownerDocument.createElement('div');
  root.className = 'ui';
  root.hidden = true;
  root.style.setProperty('--scene-height', `${SCENE_HEIGHT}px`);
  root.style.setProperty('--ui-bar-height', `${UI_BAR_HEIGHT}px`);
  container.append(root);
  let unfollow = () => {};
  return {
    root,
    follow(renderer) {
      const layout = () => {
        const canvas = renderer.canvas();
        root.style.left = `${canvas.offsetLeft}px`;
        root.style.top = `${canvas.offsetTop}px`;
        root.style.width = `${canvas.clientWidth}px`;
        root.style.height = `${(canvas.clientWidth * (SCENE_HEIGHT + UI_BAR_HEIGHT)) / SCENE_WIDTH}px`;
        root.style.setProperty('--s', String(canvas.clientWidth / SCENE_WIDTH));
        root.style.setProperty('--canvas-height', `${canvas.clientHeight}px`);
        root.classList.toggle('phone', holds(container.ownerDocument.defaultView, PHONE_LANDSCAPE));
      };
      unfollow();
      unfollow = renderer.onResize(layout);
      layout();
      root.hidden = false;
    },
  };
}
