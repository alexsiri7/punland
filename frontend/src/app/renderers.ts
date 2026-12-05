import type { Registry } from '../assets/registry';
import type { Renderer } from '../presentation/renderer';

/**
 * The renderer that draws the game, with its model registry: the only place the app names one (docs/ARCHITECTURE.md).
 * It is its own chunk, so the title screen loads no engine.
 */
export async function createRenderer(registry: Registry): Promise<Renderer> {
  const { Three3dRenderer } = await engine();
  return new Three3dRenderer(registry);
}

const engine = () => import('../presentation/three3d/renderer');

/**
 * Fetches the renderer's chunk once the title screen is up and the page is idle, so New game and
 * Continue don't wait for it, while the title screen itself is drawn without it.
 */
export function preloadRenderer(window: Window): void {
  const fetch = () => void engine().catch(() => {});
  if ('requestIdleCallback' in window) window.requestIdleCallback(fetch, { timeout: 2000 });
  else setTimeout(fetch, 500);
}
