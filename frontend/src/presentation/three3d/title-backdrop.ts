import {
  BasicShadowMap,
  Color,
  Light,
  MathUtils,
  Mesh,
  MeshBasicMaterial,
  type Material,
  type Object3D,
  PerspectiveCamera,
  Quaternion,
  Scene,
  SkinnedMesh,
  Vector3,
  WebGLRenderer,
} from 'three';
import type { Registry } from '../../assets/registry';
import { palette, SCENE_HEIGHT, SCENE_WIDTH } from '../theme';
import { light } from './look';
import { Models } from './models';

/** The opening scene: outside The Three Crows at dusk. */
export const TITLE_SCENE_MODEL = 'scene/opening';

/** Target frame interval for the ambient title backdrop: 30 fps. */
const FRAME_MS = 1000 / 30;
const SLACK_MS = 2;
const MAX_PIXEL_RATIO = 2;

/** Subtle sinusoidal camera drift (total horizontal sweep ~0.08 rad) and gentle vertical breathe. */
const SWAY_YAW_RAD = 0.04;
const SWAY_PITCH_RAD = 0.008;
const BREATHE_Y = 0.025;
const YAW_SPEED = 0.22;
const PITCH_SPEED = 0.16;
const BREATHE_SPEED = 0.32;

/** Warm light-source materials that receive a gentle ambient shimmer on the title screen. */
const SHIMMER_MATERIALS = new Set(['bulb', 'bulbs', 'lamp-glow', 'lamp-inner', 'lamp-liner']);

const UP_AXIS = new Vector3(0, 1, 0);
const RIGHT_AXIS = new Vector3(1, 0, 0);

export interface TitleBackdrop {
  /** Stops the animation loop, frees WebGL/Three.js resources, and removes the backdrop DOM. */
  destroy(): void;
}

/**
 * Mounts a live, gently drifting 3D dusk render of The Three Crows (`scene/opening`) behind
 * `#title-screen`, with the game's toon look, warm glowing windows/string lights (`look.ts`), and
 * fine grain overlay. Fails gracefully with no error (leaving the `#1C1D22` dusk fallback) when
 * WebGL2 is unavailable.
 */
export function mountTitleBackdrop(container: HTMLElement, registry: Registry): TitleBackdrop {
  const doc = container.ownerDocument;
  const view = doc.defaultView;
  const canvas = doc.createElement('canvas');
  canvas.className = 'title-backdrop-canvas';

  let context: WebGL2RenderingContext | null = null;
  try {
    context = canvas.getContext('webgl2', { antialias: true });
  } catch {
    context = null;
  }
  if (!context) return { destroy() {} };

  const gl = new WebGLRenderer({ canvas, context });
  gl.shadowMap.enabled = true;
  gl.shadowMap.type = BasicShadowMap;

  const wrapper = doc.createElement('div');
  wrapper.className = 'title-backdrop';
  wrapper.setAttribute('aria-hidden', 'true');
  const grain = doc.createElement('div');
  grain.className = 'grain title-backdrop-grain';
  grain.setAttribute('aria-hidden', 'true');
  wrapper.append(canvas, grain);
  container.prepend(wrapper);

  const scene = new Scene();
  scene.background = new Color(palette.duskBlue);

  const viewCamera = new PerspectiveCamera(35, SCENE_WIDTH / SCENE_HEIGHT, 0.05, 500);
  const basePos = new Vector3();
  const baseQuat = new Quaternion();
  const yawQuat = new Quaternion();
  const pitchQuat = new Quaternion();
  let baseFov = viewCamera.fov;
  let ready = false;
  let destroyed = false;

  const shimmers: { material: MeshBasicMaterial; base: Color; phase: number; speed: number }[] = [];
  const reducedMotion = () => view?.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false;

  const updateViewport = () => {
    if (destroyed) return;
    const width = Math.max(1, container.clientWidth || view?.innerWidth || SCENE_WIDTH);
    const height = Math.max(1, container.clientHeight || view?.innerHeight || SCENE_HEIGHT);
    const ratio = view?.devicePixelRatio ?? 1;
    gl.setPixelRatio(Math.min(ratio, MAX_PIXEL_RATIO));
    gl.setSize(width, height, false);

    // Cover framing: preserve vertical composition on standard screens and tighten FOV on ultrawide
    // viewports so the 2:1 street set fills the viewport without revealing edges.
    const baseAspect = SCENE_WIDTH / SCENE_HEIGHT;
    const aspect = width / height;
    if (aspect > baseAspect) {
      const halfTan = Math.tan(MathUtils.degToRad(baseFov / 2));
      viewCamera.fov = MathUtils.radToDeg(2 * Math.atan((halfTan * baseAspect) / aspect));
    } else {
      viewCamera.fov = baseFov;
    }
    viewCamera.aspect = aspect;
    viewCamera.updateProjectionMatrix();
    if (ready) gl.render(scene, viewCamera);
  };

  let observer: ResizeObserver | null = null;
  if (typeof ResizeObserver !== 'undefined') {
    observer = new ResizeObserver(updateViewport);
    observer.observe(container);
  }
  updateViewport();

  const models = new Models(registry);
  void models.instance(TITLE_SCENE_MODEL).then((model) => {
    if (!model) {
      cleanup();
      return;
    }
    if (destroyed) {
      disposeObject(model);
      return;
    }

    const clonedShimmers = new Map<MeshBasicMaterial, MeshBasicMaterial>();
    model.traverse((object) => {
      if (object.name.startsWith('proxy_')) object.visible = false;
      if (!(object instanceof Mesh)) return;
      object.receiveShadow = true;
      const own = (mat: Material): Material => {
        if (!(mat instanceof MeshBasicMaterial)) return mat;
        const baseName = mat.name.split('.')[0] ?? '';
        if (!SHIMMER_MATERIALS.has(baseName)) return mat;
        let owned = clonedShimmers.get(mat);
        if (!owned) {
          owned = mat.clone();
          clonedShimmers.set(mat, owned);
          const seed = seedOf(mat.name || baseName);
          shimmers.push({
            material: owned,
            base: owned.color.clone(),
            phase: seed * Math.PI * 2,
            speed: 1.9 + seed * 1.1,
          });
        }
        return owned;
      };
      if (Array.isArray(object.material)) object.material = object.material.map(own);
      else object.material = own(object.material);
    });

    scene.add(model);
    scene.updateMatrixWorld(true);

    const found = model.getObjectByName('cam_main');
    const baseCamera = found instanceof PerspectiveCamera ? found : new PerspectiveCamera(35, SCENE_WIDTH / SCENE_HEIGHT, 0.05, 500);
    baseCamera.aspect = SCENE_WIDTH / SCENE_HEIGHT;
    baseCamera.updateProjectionMatrix();
    baseCamera.updateMatrixWorld(true);

    light(scene, baseCamera);

    viewCamera.copy(baseCamera, false);
    baseCamera.getWorldPosition(basePos);
    baseCamera.getWorldQuaternion(baseQuat);
    baseFov = baseCamera.fov;
    viewCamera.position.copy(basePos);
    viewCamera.quaternion.copy(baseQuat);
    ready = true;
    updateViewport();
    wrapper.classList.add('title-backdrop-ready');

    if (reducedMotion()) return;

    let startAt: number | null = null;
    let drawnAt = -Infinity;
    gl.setAnimationLoop((time) => {
      if (destroyed) return;
      if (time - drawnAt < FRAME_MS - SLACK_MS) return;
      drawnAt = time;
      if (startAt === null) startAt = time;
      const t = (time - startAt) / 1000;

      const yaw = Math.sin(t * YAW_SPEED) * SWAY_YAW_RAD;
      const pitch = Math.sin(t * PITCH_SPEED + 0.8) * SWAY_PITCH_RAD;
      const breathe = Math.sin(t * BREATHE_SPEED) * BREATHE_Y;

      yawQuat.setFromAxisAngle(UP_AXIS, yaw);
      pitchQuat.setFromAxisAngle(RIGHT_AXIS, pitch);
      viewCamera.position.set(basePos.x, basePos.y + breathe, basePos.z);
      viewCamera.quaternion.copy(yawQuat).multiply(baseQuat).multiply(pitchQuat);

      for (const entry of shimmers) {
        const factor = 1 + 0.035 * Math.sin(t * entry.speed + entry.phase);
        entry.material.color.copy(entry.base).multiplyScalar(factor);
      }

      gl.render(scene, viewCamera);
    });
  });

  const cleanup = () => {
    if (destroyed) return;
    destroyed = true;
    observer?.disconnect();
    observer = null;
    gl.setAnimationLoop(null);
    for (const entry of shimmers) entry.material.dispose();
    shimmers.length = 0;
    disposeObject(scene);
    gl.dispose();
    wrapper.remove();
  };

  return { destroy: cleanup };
}

/**
 * Disposes geometries, materials, skeletons, and light shadow maps owned by this backdrop.
 * Note: shared toon ramp textures from `look.ts` are intentionally left intact for the main renderer.
 */
function disposeObject(root: Object3D): void {
  const geometries = new Set<{ dispose(): void }>();
  const materials = new Set<Material>();
  root.traverse((object) => {
    if (object instanceof Mesh) {
      geometries.add(object.geometry);
      if (Array.isArray(object.material)) {
        for (const mat of object.material) materials.add(mat);
      } else {
        materials.add(object.material);
      }
    }
    if (object instanceof SkinnedMesh) object.skeleton.dispose();
    else if (object instanceof Light) object.dispose();
  });
  for (const geometry of geometries) geometry.dispose();
  for (const material of materials) material.dispose();
}

function seedOf(id: string): number {
  let h = 2166136261;
  for (let i = 0; i < id.length; i++) h = Math.imul(h ^ id.charCodeAt(i), 16777619);
  return ((h >>> 0) % 1000) / 1000;
}
