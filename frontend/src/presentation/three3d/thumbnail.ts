import {
  Box3,
  InstancedMesh,
  Mesh,
  type Object3D,
  PerspectiveCamera,
  Scene,
  SkinnedMesh,
  Sphere,
  Vector3,
  WebGLRenderer,
} from 'three';
import type { ModelId } from '../../domain';
import { light } from './look';
import type { Models } from './models';

/**
 * Three-quarter angle from the front, slightly left and above so both upright props (guitars,
 * flyers) and flat ones (song sheets, hair) read clearly in their inventory tile.
 */
const VIEW_DIRECTION = new Vector3(-0.45, 0.55, 1).normalize();
/** A face, as on the band page's photos (#608): from the front, a little to the side and above. */
const FACE_DIRECTION = new Vector3(-0.2, 0.12, 1).normalize();
/** The top of a character that is its face and head: its big toon head, with the shoulders' tops. */
const FACE_SHARE = 0.36;

/** How a thumbnail frames its model: whole, as the bag shows items, or just the face of a character. */
export type Framing = 'whole' | 'face';

/**
 * How a character is dressed in its photo: the items it wears, whose `worn_<item>` nodes are drawn
 * and no others, and nothing it carries (its `carried_<item>` nodes are hidden). Left out, a
 * model is drawn as its file has it.
 */
export interface Dress {
  wears: readonly string[];
}
const WORN = 'worn_';
const CARRIED = 'carried_';
const UP = new Vector3(0, 1, 0);
const FOV = 30;
/** Margin around the framed prop so it breathes inside the square slot tile. */
const PADDING = 1.12;

export interface ThumbnailFactory {
  /** Draws `scene` from `camera` into a `size` × `size` transparent PNG data URL, or null without WebGL. */
  render(scene: Scene, camera: PerspectiveCamera, size: number): string | null;
  dispose(): void;
}

/**
 * Renders object models off-screen as square transparent PNG data URLs in the game's toon look,
 * reusing a single small off-screen WebGLRenderer across every thumbnail and caching the resulting
 * promises by `${model}@${size}`.
 */
export class Thumbnails {
  private readonly cache = new Map<string, Promise<string | null>>();
  private readonly factory: ThumbnailFactory;
  private disposed = false;

  constructor(
    private readonly models: Pick<Models, 'instance'>,
    getDocument: () => Document | null,
    factory?: ThumbnailFactory,
  ) {
    this.factory = factory ?? new OffscreenRenderer(getDocument);
  }

  render(model: ModelId, size: number, framing: Framing = 'whole', dress?: Dress): Promise<string | null> {
    if (this.disposed) return Promise.resolve(null);
    const px = Math.max(1, Math.round(size));
    let key = framing === 'whole' ? `${model}@${px}` : `${model}@${px}/${framing}`;
    if (dress) key += `/wears:${[...new Set(dress.wears)].sort().join(',')}`;
    const cached = this.cache.get(key);
    if (cached) return cached;
    const pending = this.build(model, px, framing, dress);
    this.cache.set(key, pending);
    return pending;
  }

  dispose(): void {
    this.disposed = true;
    this.cache.clear();
    this.factory.dispose();
  }

  private async build(model: ModelId, size: number, framing: Framing, dress?: Dress): Promise<string | null> {
    const instance = await this.models.instance(model);
    if (this.disposed || !instance) return null;
    if (dress) dressUp(instance, dress);
    const camera = framing === 'face' ? frameFace(instance) : frameModel(instance);
    if (!camera) return null;
    const scene = new Scene();
    scene.add(instance);
    light(scene);
    try {
      return this.factory.render(scene, camera, size);
    } finally {
      scene.remove(instance);
    }
  }
}

/**
 * Shows of `model`'s `worn_<item>` nodes only those `dress` wears, and hides its `carried_<item>`
 * nodes. A node of several materials loads as a group whose meshes are named after it
 * (`worn_star-shades_1`), so only the named node itself is switched, never its parts.
 */
export function dressUp(model: Object3D, dress: Dress): void {
  const wears = new Set(dress.wears);
  model.traverse((node) => {
    const own = (prefix: string) => node.name.startsWith(prefix) && !node.parent?.name.startsWith(prefix);
    if (own(WORN)) node.visible = wears.has(node.name.slice(WORN.length));
    else if (own(CARRIED)) node.visible = false;
  });
}

/** The box round the meshes of `model` that are drawn: a hidden worn or carried node takes no room. */
function visibleBox(model: Object3D): Box3 {
  const box = new Box3();
  const part = new Box3();
  model.traverseVisible((node) => {
    if (node instanceof SkinnedMesh || node instanceof InstancedMesh) {
      node.computeBoundingBox();
      if (node.boundingBox) box.union(part.copy(node.boundingBox).applyMatrix4(node.matrixWorld));
    } else if (node instanceof Mesh) {
      const geometry = node.geometry;
      if (!geometry.boundingBox) geometry.computeBoundingBox();
      if (geometry.boundingBox) box.union(part.copy(geometry.boundingBox).applyMatrix4(node.matrixWorld));
    }
  });
  return box;
}

/** Frames the face of a character, the top of `model`, inside a square camera from the front (#608). */
export function frameFace(model: Object3D): PerspectiveCamera | null {
  model.updateMatrixWorld(true);
  const whole = visibleBox(model);
  if (whole.isEmpty()) return null;
  const top = whole.max.y - (whole.max.y - whole.min.y) * FACE_SHARE;
  const box = new Box3(new Vector3(whole.min.x, top, whole.min.z), whole.max.clone());
  return frameBox(box, FACE_DIRECTION, 1.02);
}

/** Frames `model` whole inside a square camera from the fixed three-quarter angle. */
export function frameModel(model: Object3D): PerspectiveCamera | null {
  model.updateMatrixWorld(true);
  const box = new Box3().setFromObject(model);
  if (box.isEmpty()) return null;
  return frameBox(box, VIEW_DIRECTION, PADDING);
}

/** A square camera from `direction` (towards it) that holds `box` whole, `padding` round it. */
function frameBox(box: Box3, direction: Vector3, padding: number): PerspectiveCamera | null {
  const center = box.getCenter(new Vector3());
  const sphere = box.getBoundingSphere(new Sphere());
  if (sphere.radius === 0) return null;
  const forward = direction.clone().negate();
  const right = new Vector3().crossVectors(forward, UP).normalize();
  const up = new Vector3().crossVectors(right, forward).normalize();
  const tanHalfFov = Math.tan((FOV * Math.PI) / 360);
  const corner = new Vector3();
  let distance = 0;
  for (const x of [box.min.x, box.max.x]) {
    for (const y of [box.min.y, box.max.y]) {
      for (const z of [box.min.z, box.max.z]) {
        corner.set(x, y, z).sub(center);
        const span = Math.max(Math.abs(corner.dot(right)), Math.abs(corner.dot(up)));
        const closer = corner.dot(direction);
        distance = Math.max(distance, closer + (span * padding) / tanHalfFov);
      }
    }
  }
  const near = Math.max(0.001, distance - sphere.radius * 2);
  const far = distance + sphere.radius * 2;
  const camera = new PerspectiveCamera(FOV, 1, near, far);
  camera.position.copy(center).addScaledVector(direction, distance);
  camera.lookAt(center);
  camera.updateMatrixWorld();
  return camera;
}

/** One lazily created off-screen WebGLRenderer reused for every inventory thumbnail. */
class OffscreenRenderer implements ThumbnailFactory {
  private gl: WebGLRenderer | null = null;
  private failed = false;

  constructor(private readonly getDocument: () => Document | null) {}

  render(scene: Scene, camera: PerspectiveCamera, size: number): string | null {
    const gl = this.engine();
    if (!gl) return null;
    gl.setSize(size, size, false);
    gl.setViewport(0, 0, size, size);
    gl.setScissorTest(false);
    gl.setClearColor(0x000000, 0);
    gl.clear();
    gl.render(scene, camera);
    return gl.domElement.toDataURL('image/png');
  }

  dispose(): void {
    this.gl?.dispose();
    this.gl = null;
    this.failed = false;
  }

  private engine(): WebGLRenderer | null {
    if (this.gl) return this.gl;
    if (this.failed) return null;
    const doc = this.getDocument();
    if (!doc) {
      this.failed = true;
      return null;
    }
    const canvas = doc.createElement('canvas');
    const context = canvas.getContext('webgl2', { alpha: true, antialias: true, preserveDrawingBuffer: true });
    if (!context) {
      this.failed = true;
      return null;
    }
    const gl = new WebGLRenderer({ canvas, context, alpha: true, antialias: true, preserveDrawingBuffer: true });
    gl.setPixelRatio(1);
    gl.shadowMap.enabled = false;
    gl.setClearColor(0x000000, 0);
    this.gl = gl;
    return gl;
  }
}
