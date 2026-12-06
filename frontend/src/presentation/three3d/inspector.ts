import {
  Box3,
  Group,
  Light,
  MathUtils,
  type Object3D,
  type PerspectiveCamera,
  Scene,
  SkinnedMesh,
  Sphere,
  Vector3,
  WebGLRenderer,
} from 'three';
import type { ModelId } from '../../domain';
import { light } from './look';
import type { Models } from './models';
import { frameModel } from './thumbnail';

/** Gentle turntable idle spin speed, in radians per second. */
export const AUTO_SPIN_RAD_S = 0.45;
/** Maximum upward/downward vertical tilt when dragging or tilting with arrow keys (radians). */
export const MAX_PITCH_RAD = MathUtils.degToRad(50);
/** Pointer drag sensitivity (radians per CSS pixel). */
const DRAG_YAW_PER_PX = 0.011;
const DRAG_PITCH_PER_PX = 0.008;
/** Keyboard arrow rotation step (radians per keypress). */
export const KEY_YAW_STEP = Math.PI / 8;
export const KEY_PITCH_STEP = Math.PI / 16;
/** Pause auto-spin briefly after manual drag or arrow input so the player can admire the angle. */
const RESUME_SPIN_MS = 1200;
/** Extra margin around the model's bounding sphere so spinning never clips the viewport edges. */
const TURNTABLE_PADDING = 1.15;
/** Cap device pixel ratio to keep turntable crisp without wasting GPU fill on high-DPI screens. */
const MAX_PIXEL_RATIO = 2;

export interface InspectorHandle {
  destroy(): void;
}

/**
 * Minimal rendering surface for the 3D turntable, injectable for unit tests in environments
 * without WebGL2 while production uses a dedicated transparent WebGL2 canvas.
 */
export interface InspectorSurface {
  readonly domElement: HTMLCanvasElement;
  setPixelRatio(ratio: number): void;
  setSize(width: number, height: number, updateStyle?: boolean): void;
  render(scene: Scene, camera: PerspectiveCamera): void;
  setAnimationLoop(callback: ((time: number) => void) | null): void;
  dispose(): void;
}

export type InspectorSurfaceFactory = (canvas: HTMLCanvasElement) => InspectorSurface | null;

function createWebGLSurface(canvas: HTMLCanvasElement): InspectorSurface | null {
  const context = canvas.getContext('webgl2', { alpha: true, antialias: true });
  if (!context) return null;
  const gl = new WebGLRenderer({ canvas, context, alpha: true, antialias: true });
  gl.shadowMap.enabled = false;
  gl.setClearColor(0x000000, 0);
  return gl;
}

/**
 * Centres `model` inside a turntable pivot group and frames it with `frameModel()`, pulling back
 * slightly if needed so spinning 360° around its centre never clips the viewport at any angle.
 */
export function frameTurntable(model: Object3D): { pivot: Group; camera: PerspectiveCamera; baseDistance: number } | null {
  model.updateMatrixWorld(true);
  const box = new Box3().setFromObject(model);
  if (box.isEmpty()) return null;
  const center = box.getCenter(new Vector3());
  const sphere = box.getBoundingSphere(new Sphere());
  if (sphere.radius === 0) return null;

  const pivot = new Group();
  pivot.rotation.order = 'YXZ';
  model.position.sub(center);
  pivot.add(model);
  pivot.updateMatrixWorld(true);

  const camera = frameModel(pivot);
  if (!camera) return null;

  const halfFov = MathUtils.degToRad(camera.fov / 2);
  const sphereDistance = (sphere.radius * TURNTABLE_PADDING) / Math.sin(halfFov);
  const direction = camera.position.clone().normalize();
  const baseDistance = Math.max(camera.position.length(), sphereDistance);
  camera.position.copy(direction.multiplyScalar(baseDistance));
  camera.near = Math.max(0.001, baseDistance - sphere.radius * 2.5);
  camera.far = baseDistance + sphere.radius * 2.5;
  camera.lookAt(0, 0, 0);
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld();

  return { pivot, camera, baseDistance };
}

/**
 * Mounts an interactive 3D turntable viewer for `model` inside `container` using the indie-dusk
 * toon lighting (`look.ts`) and three-quarter framing (`thumbnail.ts`). Supports pointer/touch
 * drag-to-spin (yaw + clamped pitch), ArrowLeft/ArrowRight/ArrowUp/ArrowDown keyboard rotation,
 * and gentle auto-rotation respecting `prefers-reduced-motion: reduce`.
 *
 * Fails silently with a no-op handle if WebGL2 is unavailable or the model cannot be loaded,
 * leaving any fallback artwork inside `container` undisturbed.
 */
export function mountModelInspector(
  container: HTMLElement,
  models: Pick<Models, 'instance'>,
  model: ModelId,
  createSurface: InspectorSurfaceFactory = createWebGLSurface,
): InspectorHandle {
  const doc = container.ownerDocument;
  const win = doc.defaultView;
  const canvas = doc.createElement('canvas');
  const surface = createSurface(canvas);
  if (!surface) return { destroy() {} };

  canvas.className = 'item-inspector-canvas';
  canvas.style.display = 'block';
  canvas.style.width = '100%';
  canvas.style.height = '100%';
  canvas.style.touchAction = 'none';
  container.append(canvas);

  const scene = new Scene();
  light(scene);

  const reducedMotion = win?.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches ?? false;
  const listeners = new AbortController();
  const { signal } = listeners;

  let destroyed = false;
  let pivot: Group | null = null;
  let loadedModel: Object3D | null = null;
  let camera: PerspectiveCamera | null = null;
  let baseDistance = 1;
  let baseDirection = new Vector3(0, 0, 1);

  let yaw = 0;
  let pitch = 0;
  let dragging = false;
  let activePointerId: number | null = null;
  let lastX = 0;
  let lastY = 0;
  let lastTime: number | undefined;
  let resumeSpinAt = 0;
  let needsRender = true;

  const resize = () => {
    if (destroyed) return;
    const width = Math.max(1, Math.round(container.clientWidth || 320));
    const height = Math.max(1, Math.round(container.clientHeight || 240));
    const ratio = Math.min(win?.devicePixelRatio ?? 1, MAX_PIXEL_RATIO);
    surface.setPixelRatio(ratio);
    surface.setSize(width, height, false);
    if (camera) {
      const aspect = width / height;
      camera.aspect = aspect;
      // Keep the whole bounding sphere inside narrow viewports too.
      const scale = aspect < 1 ? 1 / aspect : 1;
      camera.position.copy(baseDirection).multiplyScalar(baseDistance * scale);
      camera.lookAt(0, 0, 0);
      camera.updateProjectionMatrix();
      camera.updateMatrixWorld();
    }
    needsRender = true;
  };

  let observer: ResizeObserver | null = null;
  if (typeof ResizeObserver !== 'undefined') {
    observer = new ResizeObserver(() => resize());
    observer.observe(container);
  }

  const pauseAutoSpin = () => {
    resumeSpinAt = (win?.performance?.now?.() ?? Date.now()) + RESUME_SPIN_MS;
  };

  canvas.addEventListener(
    'pointerdown',
    (event: PointerEvent) => {
      dragging = true;
      activePointerId = event.pointerId;
      lastX = event.clientX;
      lastY = event.clientY;
      canvas.classList.add('dragging');
      try {
        canvas.setPointerCapture?.(event.pointerId);
      } catch {
        // Synthetic events in tests may not have an active pointer id to capture.
      }
    },
    { signal },
  );

  canvas.addEventListener(
    'pointermove',
    (event: PointerEvent) => {
      if (!dragging || (activePointerId !== null && event.pointerId !== activePointerId)) return;
      const dx = event.clientX - lastX;
      const dy = event.clientY - lastY;
      lastX = event.clientX;
      lastY = event.clientY;
      yaw += dx * DRAG_YAW_PER_PX;
      pitch = MathUtils.clamp(pitch + dy * DRAG_PITCH_PER_PX, -MAX_PITCH_RAD, MAX_PITCH_RAD);
      needsRender = true;
    },
    { signal },
  );

  const endDrag = (event: PointerEvent) => {
    if (!dragging || (activePointerId !== null && event.pointerId !== activePointerId)) return;
    dragging = false;
    activePointerId = null;
    canvas.classList.remove('dragging');
    try {
      canvas.releasePointerCapture?.(event.pointerId);
    } catch {
      // Ignore if pointer capture was not active.
    }
    pauseAutoSpin();
  };
  canvas.addEventListener('pointerup', endDrag, { signal });
  canvas.addEventListener('pointercancel', endDrag, { signal });

  doc.addEventListener(
    'keydown',
    (event: KeyboardEvent) => {
      if (destroyed) return;
      if (event.key === 'ArrowLeft') {
        yaw -= KEY_YAW_STEP;
      } else if (event.key === 'ArrowRight') {
        yaw += KEY_YAW_STEP;
      } else if (event.key === 'ArrowUp') {
        pitch = MathUtils.clamp(pitch - KEY_PITCH_STEP, -MAX_PITCH_RAD, MAX_PITCH_RAD);
      } else if (event.key === 'ArrowDown') {
        pitch = MathUtils.clamp(pitch + KEY_PITCH_STEP, -MAX_PITCH_RAD, MAX_PITCH_RAD);
      } else {
        return;
      }
      event.preventDefault();
      pauseAutoSpin();
      needsRender = true;
    },
    { signal },
  );

  const destroy = () => {
    if (destroyed) return;
    destroyed = true;
    listeners.abort();
    observer?.disconnect();
    observer = null;
    surface.setAnimationLoop(null);
    if (loadedModel && pivot) pivot.remove(loadedModel);
    loadedModel = null;
    pivot = null;
    camera = null;
    scene.traverse((object) => {
      if (object instanceof SkinnedMesh) object.skeleton.dispose();
      else if (object instanceof Light) object.dispose();
    });
    scene.clear();
    surface.dispose();
    canvas.remove();
  };

  void models.instance(model).then(
    (instance) => {
      if (destroyed) return;
      if (!instance) {
        destroy();
        return;
      }
      const framed = frameTurntable(instance);
      if (!framed) {
        destroy();
        return;
      }
      loadedModel = instance;
      pivot = framed.pivot;
      camera = framed.camera;
      baseDistance = framed.baseDistance;
      baseDirection = camera.position.clone().normalize();
      scene.add(pivot);
      resize();

      surface.setAnimationLoop((time: number) => {
        if (destroyed || !pivot || !camera) return;
        const dtS = lastTime === undefined ? 0 : Math.min(0.1, Math.max(0, (time - lastTime) / 1000));
        lastTime = time;
        const now = win?.performance?.now?.() ?? time;
        if (!reducedMotion && !dragging && now >= resumeSpinAt && dtS > 0) {
          yaw += AUTO_SPIN_RAD_S * dtS;
          needsRender = true;
        }
        if (!needsRender) return;
        pivot.rotation.y = yaw;
        pivot.rotation.x = pitch;
        surface.render(scene, camera);
        needsRender = false;
      });
    },
    () => {
      destroy();
    },
  );

  return { destroy };
}
