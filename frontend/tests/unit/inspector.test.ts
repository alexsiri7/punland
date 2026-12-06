import {
  BoxGeometry,
  DirectionalLight,
  Group,
  HemisphereLight,
  Mesh,
  MeshToonMaterial,
  type Object3D,
  type PerspectiveCamera,
  type Scene,
} from 'three';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../src/app/session';
import { type Content, type GameState, type ModelId, newGame } from '../../src/domain';
import {
  AUTO_SPIN_RAD_S,
  frameTurntable,
  type InspectorSurface,
  KEY_YAW_STEP,
  MAX_PITCH_RAD,
  mountModelInspector,
} from '../../src/presentation/three3d/inspector';
import { mountUi } from '../../src/presentation/ui';
import { bounds, content, edited } from './fixtures/content';

function prop(width: number, height: number, depth: number): Object3D {
  const mesh = new Mesh(new BoxGeometry(width, height, depth), new MeshToonMaterial());
  mesh.position.y = height / 2;
  const root = new Group();
  root.add(mesh);
  return root;
}

describe('the 3D item inspector UI', () => {
  let container: HTMLElement;

  beforeEach(() => {
    container = document.createElement('div');
    document.body.append(container);
  });

  afterEach(() => {
    container.remove();
  });

  function mount({
    given = content,
    state = newGame(given),
    inspect,
    thumbnail,
  }: {
    given?: Content;
    state?: GameState;
    inspect?: (stage: HTMLElement, model: ModelId) => { destroy(): void };
    thumbnail?: (model: ModelId, size: number) => Promise<string | null>;
  } = {}) {
    const game = new GameSession(given, state, { save: async () => {} });
    const canvas = document.createElement('canvas');
    const frames: Array<(dtMs: number) => void> = [];
    const renderer = {
      picksHotspots: false,
      canvas: () => canvas,
      onResize: () => () => {},
      frame: (callback: (dtMs: number) => void) => {
        frames.push(callback);
        return () => {};
      },
      hotspotBounds: (id: string) => bounds[given.rooms[game.state.room]!.model]?.[id] ?? null,
      anchor: () => ({ x: 560, y: 300 }),
      panned: () => false,
      ...(inspect ? { inspect } : {}),
      ...(thumbnail ? { thumbnail } : {}),
    };
    const ui = mountUi(container, game, renderer, { hover: () => {}, left: () => {} }, { turn: async () => null });
    ui.shown();
    const frame = () => frames.forEach((cb) => cb(16));
    return { game, ui, frame };
  }

  it('opens from the inventory Inspect button, resolves explicit item.model and default object/<id>, locks room controls, and closes cleanly', () => {
    const given = edited({
      items: (file) => {
        file.items['lesson-flyer'] = {
          name: "Song Master's flyer",
          noUse: "Won't help.",
          model: 'object/flyer',
        };
      },
    });
    const inspected: Array<{ stage: HTMLElement; model: ModelId; destroyed: number }> = [];
    const inspect = vi.fn((stage: HTMLElement, model: ModelId) => {
      const entry = { stage, model, destroyed: 0 };
      inspected.push(entry);
      return {
        destroy() {
          entry.destroyed += 1;
        },
      };
    });

    const { frame } = mount({
      given,
      state: { ...newGame(given), inventory: { carried: ['guitar', 'lesson-flyer'], pickedUp: [] } },
      inspect,
    });

    const bag = container.querySelector<HTMLButtonElement>('.inventory-bag')!;
    const panel = container.querySelector<HTMLElement>('.inventory-panel')!;
    const modal = container.querySelector<HTMLElement>('.item-inspector')!;
    const stage = container.querySelector<HTMLElement>('.item-inspector-stage')!;
    const hotspots = container.querySelector<HTMLElement>('.hotspots')!;

    expect(modal.hidden).toBe(true);
    expect(modal.getAttribute('role')).toBe('dialog');
    expect(modal.getAttribute('aria-modal')).toBe('true');

    // Open inventory and inspect the item with explicit item.model (`lesson-flyer` -> `object/flyer`).
    bag.click();
    expect(panel.hidden).toBe(false);
    const inspectFlyer = container.querySelector<HTMLButtonElement>('button[aria-label="Inspect Song Master\'s flyer"]')!;
    inspectFlyer.click();

    expect(panel.hidden).toBe(true);
    expect(modal.hidden).toBe(false);
    expect(modal.querySelector('.item-inspector-title')?.textContent).toBe("Song Master's flyer");
    expect(modal.querySelector('.item-inspector-hint')?.textContent).toBe('Drag to rotate');
    expect(inspected).toHaveLength(1);
    expect(inspected[0]!.stage).toBe(stage);
    expect(inspected[0]!.model).toBe('object/flyer');
    expect(document.activeElement).toBe(modal.querySelector('.item-inspector-close'));

    // Background controls are locked (inert) while inspecting.
    frame();
    expect(hotspots.hasAttribute('inert')).toBe(true);
    expect(container.querySelector('.inventory')!.hasAttribute('inert')).toBe(true);

    // Clicking inside the card does NOT close the modal.
    modal.querySelector<HTMLElement>('.item-inspector-card')!.click();
    expect(modal.hidden).toBe(false);
    expect(inspected[0]!.destroyed).toBe(0);

    // Closing via the Close button destroys the turntable, unlocks background controls, and restores focus.
    modal.querySelector<HTMLButtonElement>('.item-inspector-close')!.click();
    expect(modal.hidden).toBe(true);
    expect(inspected[0]!.destroyed).toBe(1);
    expect(document.activeElement).toBe(bag);
    frame();
    expect(hotspots.hasAttribute('inert')).toBe(false);

    // Inspecting an item without explicit `model` defaults to `object/<id>` (`guitar` -> `object/guitar`), closed via Escape.
    bag.click();
    container.querySelector<HTMLButtonElement>('button[aria-label="Inspect Guitar"]')!.click();
    expect(modal.hidden).toBe(false);
    expect(inspected).toHaveLength(2);
    expect(inspected[1]!.model).toBe('object/guitar');
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    expect(modal.hidden).toBe(true);
    expect(inspected[1]!.destroyed).toBe(1);
    expect(document.activeElement).toBe(bag);

    // Closing via backdrop click calls destroy() and dismisses cleanly.
    bag.click();
    container.querySelector<HTMLButtonElement>('button[aria-label="Inspect Guitar"]')!.click();
    expect(modal.hidden).toBe(false);
    modal.click();
    expect(modal.hidden).toBe(true);
    expect(inspected[2]!.destroyed).toBe(1);
  });

  it('falls back gracefully to the item SVG (and optional thumbnail) when renderer.inspect is absent', async () => {
    const thumbnail = vi.fn(async (model: ModelId) =>
      model === 'object/guitar' ? 'data:image/png;base64,GUITAR_THUMB' : null,
    );
    mount({
      state: { ...newGame(content), inventory: { carried: ['guitar', 'flyer'], pickedUp: [] } },
      thumbnail,
    });

    const bag = container.querySelector<HTMLButtonElement>('.inventory-bag')!;
    const modal = container.querySelector<HTMLElement>('.item-inspector')!;
    const fallback = modal.querySelector<HTMLImageElement>('.item-inspector-fallback')!;

    bag.click();
    container.querySelector<HTMLButtonElement>('button[aria-label="Inspect Flyer"]')!.click();
    expect(modal.hidden).toBe(false);
    expect(fallback.getAttribute('src')).toBe('items/flyer.svg');
    expect(modal.querySelector('canvas')).toBeNull();

    // When a 3D thumbnail is available without live inspect, it upgrades cleanly.
    modal.querySelector<HTMLButtonElement>('.item-inspector-close')!.click();
    bag.click();
    container.querySelector<HTMLButtonElement>('button[aria-label="Inspect Guitar"]')!.click();
    expect(fallback.getAttribute('src')).toBe('items/guitar.svg');
    await Promise.resolve();
    expect(fallback.getAttribute('src')).toBe('data:image/png;base64,GUITAR_THUMB');
    expect(fallback.classList.contains('item-inspector-fallback-3d')).toBe(true);
  });

  it('closes cleanly and calls destroy() when the room changes', () => {
    const destroy = vi.fn();
    const { game } = mount({
      state: { ...newGame(content), inventory: { carried: ['guitar'], pickedUp: [] } },
      inspect: () => ({ destroy }),
    });

    const bag = container.querySelector<HTMLButtonElement>('.inventory-bag')!;
    const modal = container.querySelector<HTMLElement>('.item-inspector')!;
    bag.click();
    container.querySelector<HTMLButtonElement>('button[aria-label="Inspect Guitar"]')!.click();
    expect(modal.hidden).toBe(false);

    game.dispatch({ type: 'activate', hotspot: 'door' });
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
    expect(modal.hidden).toBe(true);
    expect(destroy).toHaveBeenCalledTimes(1);
  });
});

describe('the 3D turntable renderer (presentation/three3d/inspector)', () => {
  let stage: HTMLElement;

  beforeEach(() => {
    stage = document.createElement('div');
    document.body.append(stage);
  });

  afterEach(() => {
    stage.remove();
    vi.restoreAllMocks();
  });

  it('fails gracefully without throwing when WebGL2 is unavailable (jsdom)', () => {
    const instance = vi.fn(async () => prop(0.25, 0.8, 0.08));
    const handle = mountModelInspector(stage, { instance }, 'object/guitar');
    expect(stage.querySelector('canvas')).toBeNull();
    expect(() => handle.destroy()).not.toThrow();
  });

  it('auto-rotates gently, spins on pointer drag with clamped pitch, rotates on ArrowLeft/ArrowRight, and disposes cleanly', async () => {
    let loop: ((time: number) => void) | null = null;
    let lastScene: Scene | null = null;
    let lastCamera: PerspectiveCamera | null = null;
    let renders = 0;
    let disposed = false;

    const surfaceFactory = (canvas: HTMLCanvasElement): InspectorSurface => ({
      domElement: canvas,
      setPixelRatio: vi.fn(),
      setSize: vi.fn(),
      render(scene, camera) {
        lastScene = scene;
        lastCamera = camera;
        renders += 1;
      },
      setAnimationLoop(cb) {
        loop = cb;
      },
      dispose() {
        disposed = true;
      },
    });

    const handle = mountModelInspector(
      stage,
      { instance: async () => prop(0.26, 0.85, 0.08) },
      'object/guitar',
      surfaceFactory,
    );
    await Promise.resolve();
    await Promise.resolve();

    const canvas = stage.querySelector<HTMLCanvasElement>('canvas.item-inspector-canvas')!;
    expect(canvas).not.toBeNull();
    expect(loop).not.toBeNull();

    // First frame renders the lit scene.
    loop!(0);
    expect(renders).toBe(1);
    expect(lastScene!.children.some((c) => c instanceof HemisphereLight)).toBe(true);
    expect(lastScene!.children.some((c) => c instanceof DirectionalLight)).toBe(true);
    expect(lastCamera).not.toBeNull();

    const pivot = lastScene!.children.find((c) => c instanceof Group)!;
    expect(pivot.rotation.y).toBeCloseTo(0, 5);

    // Auto-rotates gently (~0.45 rad/s) when reduced motion is off.
    loop!(100);
    expect(pivot.rotation.y).toBeCloseTo(AUTO_SPIN_RAD_S * 0.1, 4);

    // Dragging spins yaw and clamps extreme vertical pitch.
    canvas.dispatchEvent(new MouseEvent('pointerdown', { clientX: 100, clientY: 100 }));
    canvas.dispatchEvent(new MouseEvent('pointermove', { clientX: 200, clientY: 5000 }));
    loop!(150);
    expect(pivot.rotation.y).toBeGreaterThan(1.0);
    expect(pivot.rotation.x).toBeCloseTo(MAX_PITCH_RAD, 5);
    canvas.dispatchEvent(new MouseEvent('pointerup', { clientX: 200, clientY: 5000 }));

    // Keyboard ArrowRight / ArrowLeft steps yaw by KEY_YAW_STEP.
    const yawBefore = pivot.rotation.y;
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight' }));
    loop!(200);
    expect(pivot.rotation.y).toBeCloseTo(yawBefore + KEY_YAW_STEP, 5);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft' }));
    loop!(250);
    expect(pivot.rotation.y).toBeCloseTo(yawBefore, 5);

    // destroy() stops loop, disposes surface, removes canvas, and stops handling key events.
    handle.destroy();
    expect(disposed).toBe(true);
    expect(loop).toBeNull();
    expect(stage.querySelector('canvas')).toBeNull();
  });

  it('respects prefers-reduced-motion: reduce by disabling auto-spin while keeping keyboard rotation', async () => {
    const originalMatchMedia = window.matchMedia;
    window.matchMedia = vi.fn().mockReturnValue({ matches: true }) as unknown as typeof window.matchMedia;
    try {
      let loop: ((time: number) => void) | null = null;
      let lastScene: Scene | null = null;
      const surfaceFactory = (canvas: HTMLCanvasElement): InspectorSurface => ({
        domElement: canvas,
        setPixelRatio: vi.fn(),
        setSize: vi.fn(),
        render(scene) {
          lastScene = scene;
        },
        setAnimationLoop(cb) {
          loop = cb;
        },
        dispose: vi.fn(),
      });
      const handle = mountModelInspector(
        stage,
        { instance: async () => prop(0.2, 0.2, 0.2) },
        'object/map',
        surfaceFactory,
      );
      await Promise.resolve();
      await Promise.resolve();

      loop!(0);
      loop!(100);
      const pivot = lastScene!.children.find((c) => c instanceof Group)!;
      expect(pivot.rotation.y).toBe(0);

      // Keyboard arrows still rotate even with reduced motion enabled.
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight' }));
      loop!(200);
      expect(pivot.rotation.y).toBeCloseTo(KEY_YAW_STEP, 5);
      handle.destroy();
    } finally {
      window.matchMedia = originalMatchMedia;
    }
  });

  it('returns null from frameTurntable for an empty group', () => {
    expect(frameTurntable(new Group())).toBeNull();
  });
});
