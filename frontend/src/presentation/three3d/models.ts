import {
  InstancedMesh,
  type Material,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  MeshToonMaterial,
  type Object3D,
  SkinnedMesh,
} from 'three';
import { type GLTF, GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { model3dFile, type Registry } from '../../assets/registry';
import type { ModelId } from '../../domain';
import { addFace } from './face';
import { glowMaterial, isGlowMaterial, toonMaterial } from './look';

/**
 * A registry's glb files (model3d.file), each loaded once and drawn with the toon look: every
 * material's base colour on a MeshToonMaterial (docs/ARCHITECTURE.md, section 7). Each copy
 * carries the file's clips as its `animations`.
 */
export class Models {
  private readonly loader = new GzipGLTFLoader();
  private readonly loaded = new Map<ModelId, Promise<Object3D>>();

  constructor(private readonly registry: Registry) {}

  /**
   * A new copy of the model to place, or null when it has no 3D variant or its file failed to
   * load: one missing model leaves the rest of the room standing, and the next room tries again.
   */
  async instance(model: ModelId): Promise<Object3D | null> {
    const file = model3dFile(this.registry, model);
    if (file === null) return null;
    let template = this.loaded.get(model);
    if (!template) {
      template = this.loader.loadAsync(file).then(toonScene);
      this.loaded.set(model, template);
    }
    try {
      return clone(await template);
    } catch (error) {
      if (this.loaded.get(model) === template) this.loaded.delete(model);
      console.warn(`Couldn't load ${file}:`, error);
      return null;
    }
  }
}

/**
 * GLTFLoader for the site's gzipped model files: the build gzips them (vite.config.ts,
 * gzipModels), since Cloudflare doesn't compress model/gltf-binary. A file that starts with
 * gzip's magic bytes is unzipped before it is parsed; a plain one, as public/ and the dev server
 * have it, is parsed as it is.
 */
class GzipGLTFLoader extends GLTFLoader {
  override parse(
    data: ArrayBuffer | string,
    path: string,
    onLoad: (gltf: GLTF) => void,
    onError?: (error: ErrorEvent) => void,
  ): void {
    const bytes = typeof data === 'string' ? null : new Uint8Array(data);
    if (!bytes || bytes[0] !== 0x1f || bytes[1] !== 0x8b) return super.parse(data, path, onLoad, onError);
    gunzip(bytes).then(
      (glb) => super.parse(glb.slice().buffer, path, onLoad, onError),
      (error: unknown) => onError?.(error as ErrorEvent),
    );
  }
}

/** Unzips with the browser's own DecompressionStream, or Three's fflate where there is none (iOS before 16.4). */
async function gunzip(bytes: Uint8Array<ArrayBuffer>): Promise<Uint8Array> {
  if (typeof DecompressionStream === 'undefined') {
    const { gunzipSync } = await import('three/examples/jsm/libs/fflate.module.js');
    return gunzipSync(bytes);
  }
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

/** The scene, toon-shaded, carrying the file's clips, which its copies share. */
function toonScene(gltf: GLTF): Object3D {
  gltf.scene.animations = gltf.animations;
  gltf.scene.traverse((object) => {
    if (!(object instanceof Mesh)) return;
    const materials: Material | Material[] = object.material;
    object.material = Array.isArray(materials) ? materials.map(toon) : toon(materials);
    const list = Array.isArray(object.material) ? object.material : [object.material];
    object.castShadow = !list.every((m) => m.transparent);
  });
  // A character's face gets its expressions (face.ts); anything else has no eyes and is left as it is.
  addFace(gltf.scene);
  instanced(gltf.scene);
  return gltf.scene;
}

/** How many copies of one part a model needs before they are drawn as one InstancedMesh. */
export const INSTANCED_FROM = 2;

/**
 * Draws a model's repeated parts each in one draw: the meshes of linked duplicates (one glTF mesh
 * placed by many nodes, such as a scene's crowd of fans, a few kinds each placed many times) share
 * a geometry, and those with the same material under the same `hit_<node>` (or the model itself)
 * become one InstancedMesh there, with each copy's place as an instance. Picking and showing the
 * node work as before, since the instances stay under it. Skinned, morphed and multi-material
 * meshes, a pick-only proxy and a mirror's glass are left as they are.
 */
export function instanced(model: Object3D): void {
  model.updateMatrixWorld(true);
  const groups = new Map<string, { holder: Object3D; meshes: Mesh[] }>();
  model.traverse((object) => {
    if (!(object instanceof Mesh) || object instanceof SkinnedMesh || object instanceof InstancedMesh) return;
    if (Array.isArray(object.material) || Object.keys(object.geometry.morphAttributes).length > 0) return;
    let holder: Object3D = model;
    for (let o: Object3D | null = object; o && o !== model; o = o.parent) {
      if (o.name.startsWith('hit_') || o.name.startsWith('state_')) {
        holder = o;
        break;
      }
    }
    for (let o: Object3D | null = object; o && o !== model; o = o.parent) {
      if (o.name.startsWith('proxy_') || o.name.startsWith('mirror_') || o.name === 'floor' || o.name.startsWith('floor_')) return;
    }
    const key = `${holder.uuid}|${object.geometry.uuid}|${(object.material as Material).name}`;
    const group = groups.get(key) ?? { holder, meshes: [] };
    group.meshes.push(object);
    groups.set(key, group);
  });
  for (const { holder, meshes } of groups.values()) {
    if (meshes.length < INSTANCED_FROM) continue;
    const first = meshes[0]!;
    const many = new InstancedMesh(first.geometry, first.material, meshes.length);
    many.name = first.name;
    many.castShadow = true;
    many.receiveShadow = first.receiveShadow;
    const into = new Matrix4().copy(holder.matrixWorld).invert();
    meshes.forEach((mesh, i) => {
      many.setMatrixAt(i, new Matrix4().multiplyMatrices(into, mesh.matrixWorld));
      mesh.removeFromParent();
      if (mesh.material !== first.material) (mesh.material as Material).dispose();
    });
    many.instanceMatrix.needsUpdate = true;
    many.computeBoundingBox();
    many.computeBoundingSphere();
    holder.add(many);
  }
}

/** The asset contract gives each part its base colour only; the toon ramp makes the shade,
 * while self-lit light-source materials (bulbs, glowing windows, screens) stay unlit. Alpha-blended
 * glTF materials (e.g. glass domes) keep their transparency in the toon look. */
function toon(material: Material): MeshToonMaterial | MeshBasicMaterial {
  const base = material instanceof MeshStandardMaterial ? material.color : undefined;
  const toonish = isGlowMaterial(material.name) ? glowMaterial(base) : toonMaterial(base);
  toonish.name = material.name;
  if (material.transparent || material.opacity < 1) {
    toonish.transparent = true;
    toonish.opacity = material.opacity;
    toonish.depthWrite = false;
  }
  material.dispose();
  return toonish;
}
