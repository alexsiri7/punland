import { BasicShadowMap, Box3, Color, type Object3D, PerspectiveCamera, Scene, Sphere, Vector3, WebGLRenderer } from 'three';
import type { Registry } from '../assets/registry';
import type { ModelId } from '../domain';
import { light } from '../presentation/three3d/look';
import { Models } from '../presentation/three3d/models';

/** The picture's size: the game's own. */
const WIDTH = 1280;
const HEIGHT = 800;
const BACKGROUND = '#2a2b33';

/**
 * One model on its own, drawn with the game's look (`/?model=<id>`): a scene from its own
 * `cam_main`, as in the game, and a character or prop from the front and a little to its left,
 * framed whole. The snapshot job photographs it for Annie, where the author pins notes on it.
 * The container's data-model says `ready` once it is drawn, or `missing`.
 */
export async function viewModel(container: HTMLElement, registry: Registry, id: ModelId): Promise<void> {
  // The model alone: no title screen.
  document.querySelector<HTMLElement>('#title-screen')?.setAttribute('hidden', '');
  container.hidden = false;
  container.replaceChildren();
  const canvas = document.createElement('canvas');
  container.append(canvas);
  const gl = new WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
  gl.setPixelRatio(1);
  gl.setSize(WIDTH, HEIGHT);
  gl.shadowMap.enabled = true;
  gl.shadowMap.type = BasicShadowMap;

  const model = await new Models(registry).instance(id);
  if (!model) {
    container.dataset.model = 'missing';
    return;
  }
  const scene = new Scene();
  scene.background = new Color(BACKGROUND);
  scene.add(model);
  const camera = sceneCamera(model) ?? framed(model);
  light(scene, camera);
  gl.render(scene, camera);
  container.dataset.model = 'ready';
}

/** A scene model's own camera, as the game draws the room from it. */
function sceneCamera(model: Object3D): PerspectiveCamera | null {
  let found: PerspectiveCamera | null = null;
  model.traverse((o) => {
    if (!found && o instanceof PerspectiveCamera && o.name.startsWith('cam_main')) found = o;
  });
  const camera = found as PerspectiveCamera | null;
  if (!camera) return null;
  camera.aspect = WIDTH / HEIGHT;
  camera.updateProjectionMatrix();
  camera.updateMatrixWorld();
  return camera;
}

/** Looking at the whole model from the front, a little to its left and above. */
function framed(model: Object3D): PerspectiveCamera {
  const sphere = new Box3().setFromObject(model).getBoundingSphere(new Sphere());
  const camera = new PerspectiveCamera(30, WIDTH / HEIGHT, 0.01, 1000);
  const distance = (sphere.radius / Math.sin((camera.fov * Math.PI) / 360)) * 1.1;
  const direction = new Vector3(-0.45, 0.3, 1).normalize();
  camera.position.copy(sphere.center).addScaledVector(direction, distance);
  camera.lookAt(sphere.center);
  camera.updateMatrixWorld();
  return camera;
}
