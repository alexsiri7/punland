import { vi } from 'vitest';

/** A WebGLRenderer that draws nothing: the staging check looks at the scene, not at pixels. */
vi.mock('three', async (original) => {
  const three = await original<typeof import('three')>();
  class WebGLRenderer {
    readonly domElement: HTMLCanvasElement;
    readonly shadowMap = { enabled: false, type: 0, autoUpdate: false, needsUpdate: false };
    readonly capabilities = { getMaxAnisotropy: () => 1, isWebGL2: true };
    autoClear = true;
    constructor({ canvas }: { canvas: HTMLCanvasElement }) {
      this.domElement = canvas;
    }
    setAnimationLoop(loop: ((time: number) => void) | null) {
      (globalThis as unknown as { __loop?: (f: typeof loop) => void }).__loop?.(loop);
    }
    getPixelRatio() {
      return 1;
    }
    setPixelRatio() {}
    setSize() {}
    setScissorTest() {}
    setScissor() {}
    setViewport() {}
    setClearColor() {}
    clear() {}
    render() {}
    dispose() {}
  }
  return { ...three, WebGLRenderer };
});

const context = new Proxy({}, {
  get: (_, name) => (name === 'measureText' ? () => ({ width: 10 }) : name === 'createLinearGradient' || name === 'createRadialGradient' ? () => ({ addColorStop() {} }) : name === 'getImageData' ? () => ({ data: new Uint8ClampedArray(4) }) : () => undefined),
  set: () => true,
});
HTMLCanvasElement.prototype.getContext = (() => context) as never;
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
} as never;

// Lighting a room casts rays over its whole model, for pixels nobody looks at here.
vi.mock('../../src/presentation/three3d/look', async (original) => {
  const { DirectionalLight } = await import('three');
  return {
    ...(await original<typeof import('../../src/presentation/three3d/look')>()),
    light: (scene: import('three').Scene) => {
      const key = new DirectionalLight();
      scene.add(key, key.target);
      return key;
    },
  };
});
