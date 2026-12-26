import {
  type Bone,
  BufferAttribute,
  BufferGeometry,
  InstancedMesh,
  type Material,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  MeshStandardMaterial,
  MeshToonMaterial,
  type Object3D,
  SkinnedMesh,
  Vector3,
} from 'three';
import { type GLTF, GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { model3dFile, type Registry } from '../../assets/registry';
import type { ModelId } from '../../domain';
import { addFace } from './face';
import { glowMaterial, isGlossMaterial, isGlowMaterial, isNonShadowCaster, toonMaterial } from './look';
import { SIGN_NODES } from './signs';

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
      const isActor = model.startsWith('character/') || model.startsWith('object/');
      template = this.loader.loadAsync(file).then((gltf) => toonScene(gltf, isActor));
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
function toonScene(gltf: GLTF, isActor = false): Object3D {
  gltf.scene.animations = gltf.animations;
  gltf.scene.traverse((object) => {
    if (!(object instanceof Mesh)) return;
    // Ground marked `unshadowed` (asset contract): a node of several materials loads as a group of meshes.
    if (object.parent?.userData['unshadowed']) object.userData['unshadowed'] = true;
    const materials: Material | Material[] = object.material;
    object.material = Array.isArray(materials)
      ? materials.map((m) => toon(m, isActor))
      : toon(materials, isActor);
    const list = Array.isArray(object.material) ? object.material : [object.material];
    object.castShadow =
      object.name !== 'floor' && !list.every((m) => m.transparent || isNonShadowCaster(m.name));
  });
  // A character's face gets its expressions (face.ts); anything else has no eyes and is left as it is.
  addFace(gltf.scene);
  instanced(gltf.scene);
  merged(gltf.scene);
  coloured(gltf.scene);
  return gltf.scene;
}

/** How many copies of one part a model needs before they are drawn as one InstancedMesh. */
export const INSTANCED_FROM = 2;

/**
 * Draws a model's repeated parts each in one draw: the meshes of linked duplicates (one glTF mesh
 * placed by many nodes, such as a scene's crowd of fans, a few kinds each placed many times) share
 * a geometry, and those with the same material under the same `hit_<node>` or `state_<name>` (or
 * the model itself) become one InstancedMesh there, with each copy's place as an instance. Picking
 * and showing the node work as before, since the instances stay under it. A mesh that is itself
 * named `hit_` or `state_` is its own holder, so it is never merged with its copies. Skinned, morphed and multi-material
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
    many.castShadow = first.castShadow;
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

/**
 * The named nodes the game finds, shows, hides or picks by name (asset contract, ARCHITECTURE.md
 * section 8): a mesh under one is merged only with the meshes under the same one, and a mesh named
 * so is left as it is.
 */
const KEPT = ['hit_', 'state_', 'worn_', 'carried_', 'leaf_', 'spawn_', 'seat_', 'place_', 'anchor_', 'face_', 'sway_'];
/** Nodes the game draws or picks apart from the rest: never merged. */
const APART = ['proxy_', 'mirror_', 'floor_'];
/** A character's face parts, which face.ts and the gaze find by material. */
const FACE = new Set(['eyes', 'pupils', 'eye-shine', 'eyelids', 'brows', 'mouth']);
/**
 * Placeholder lettering or animated meshes the room hides, writes over, or translates at run time
 * (the feed's band banner, follower line, like counter, inbox unread counter, and doomscroll belt
 * chevrons): merged, hiding or moving the node would break them.
 */
const REDRAWN = new Set<string>([...Object.values(SIGN_NODES), 'belt_chevrons', 'sky_day', 'seen_pupils']);

/**
 * Draws each part of a model that is in one flat toon colour together with its neighbours, in
 * one draw: the asset contract gives a material its base colour only, so the meshes under the
 * same named node (or the model itself) and, for a character's body, on the same skeleton become
 * one mesh whose vertices carry their colours. A character of twenty-five materials is a handful of
 * draws, a room of three hundred a few dozen, each drawn twice with the shadow map. Glowing,
 * see-through, morphed and instanced parts, a face's parts and named nodes are left as they are.
 */
export function merged(model: Object3D): void {
  model.updateMatrixWorld(true);
  const groups = new Map<string, { holder: Object3D; meshes: Mesh[] }>();
  model.traverse((object) => {
    if (!(object instanceof Mesh) || object instanceof InstancedMesh || object.children.length > 0) return;
    const material = object.material as Material | Material[];
    if (Array.isArray(material) || !(material instanceof MeshToonMaterial) || material.transparent) return;
    if (material.vertexColors || FACE.has(material.name.split('.')[0]!)) return;
    const geometry: BufferGeometry = object.geometry;
    if (Object.keys(geometry.morphAttributes).length > 0 || geometry.getAttribute('color')) return;
    if (!geometry.getAttribute('position') || !geometry.getAttribute('normal')) return;
    if ([...KEPT, ...APART].some((p) => object.name.startsWith(p)) && !primitive(object)) return;
    if (object.name === 'floor') return;
    if (REDRAWN.has(object.name)) return;
    let holder: Object3D = model;
    for (let o: Object3D | null = object.parent; o && o !== model; o = o.parent) {
      if (APART.some((p) => o!.name.startsWith(p)) || o.name === 'floor' || REDRAWN.has(o.name)) return;
      // A bone moves what hangs from it, such as a hat on the head: those merge only with each other.
      if (holder === model && ((o as Bone).isBone || KEPT.some((p) => o!.name.startsWith(p)))) holder = o;
    }
    const skinned = object instanceof SkinnedMesh;
    // A skinned body's parts merge only where they share a node, a skeleton and a bind.
    const key = skinned
      ? `skin|${object.parent!.uuid}|${object.skeleton.uuid}|${object.bindMatrix.elements.join(',')}|${object.bindMode}`
      : `${holder.uuid}|${object.castShadow}|${object.receiveShadow}|${Boolean(object.userData['unshadowed'])}|${cell(object)}`;
    const group = groups.get(key) ?? { holder: skinned ? object.parent! : holder, meshes: [] };
    group.meshes.push(object);
    groups.set(key, group);
  });
  for (const { holder, meshes } of groups.values()) {
    if (meshes.length < 2) continue;
    const first = meshes[0]!;
    const skinned = first instanceof SkinnedMesh;
    const into = new Matrix4().copy(holder.matrixWorld).invert();
    const parts = meshes.map((mesh) => part(mesh, skinned ? null : new Matrix4().multiplyMatrices(into, mesh.matrixWorld)));
    const geometry = mergeGeometries(parts);
    for (const p of parts) p.dispose();
    if (!geometry) continue;
    const rimScale = ((first.material as MeshToonMaterial).userData?.punToon?.rimScale as number | undefined) ?? 0.35;
    const material = toonMaterial(undefined, { vertexSpec: true, rimScale });
    material.vertexColors = true;
    material.name = 'merged';
    let mesh: Mesh;
    if (skinned) {
      const skin = new MergedSkin(geometry, material);
      skin.bind(first.skeleton, first.bindMatrix);
      skin.bindMode = first.bindMode;
      skin.position.copy(first.position);
      skin.quaternion.copy(first.quaternion);
      skin.scale.copy(first.scale);
      mesh = skin;
    } else {
      mesh = new MergedMesh(geometry, material);
    }
    mesh.name = `${holder === model ? 'model' : holder.name}-merged`;
    mesh.castShadow = first.castShadow;
    mesh.receiveShadow = first.receiveShadow;
    if (first.userData['unshadowed']) mesh.userData['unshadowed'] = true;
    mesh.frustumCulled = first.frustumCulled;
    // Rays still meet the parts themselves, as before (picking, the ground under a foot): they stay,
    // undrawn, and the merged mesh is drawn and never picked.
    for (const m of meshes) {
      (m.material as Material).dispose();
      m.material = UNDRAWN;
    }
    holder.add(mesh);
  }
}

/**
 * Whether `mesh` is one primitive of a named node of several materials: glTF loads such a node as a
 * group of that name whose meshes are named after it (`state_full_1`, `carried_guitar_3`). The game
 * finds, shows and hides the group, never its parts, so the parts merge under it like any other.
 */
function primitive(mesh: Object3D): boolean {
  const parent = mesh.parent;
  if (!parent || parent instanceof Mesh || !parent.name) return false;
  return mesh.name.startsWith(`${parent.name}_`) && /^\d+$/.test(mesh.name.slice(parent.name.length + 1));
}

/**
 * Every other toon part of a model in its colours on its vertices too, under a white material:
 * merged and unmerged parts then share their shader programs, and a room compiles no more of them
 * than it did before merging, which a slow GPU feels as it opens a room.
 */
export function coloured(model: Object3D): void {
  const done = new Map<BufferGeometry, string>();
  model.traverse((object) => {
    if (!(object instanceof Mesh) || Array.isArray(object.material)) return;
    const material = object.material as Material;
    if (!(material instanceof MeshToonMaterial) || material.vertexColors) return;
    for (let o: Object3D | null = object; o && o !== model; o = o.parent) {
      if (APART.some((p) => o!.name.startsWith(p))) return;
    }
    const colour = `${material.color.getHexString()}|${isGlossMaterial(material.name) ? 1 : 0}`;
    let geometry: BufferGeometry = object.geometry;
    const was = done.get(geometry);
    if (was !== colour) {
      // A geometry another colour already holds, or with colours of its own, gets a copy of its own.
      if (was !== undefined || geometry.getAttribute('color')) geometry = geometry.clone();
      const count = geometry.getAttribute('position').count;
      const { r, g, b } = material.color;
      const colors = new Float32Array(count * 3);
      for (let i = 0; i < count * 3; i += 3) {
        colors[i] = r;
        colors[i + 1] = g;
        colors[i + 2] = b;
      }
      geometry.setAttribute('color', new BufferAttribute(colors, 3));
      const specVal = isGlossMaterial(material.name) ? 1.0 : 0.0;
      const specs = new Float32Array(count);
      if (specVal > 0) specs.fill(specVal);
      geometry.setAttribute('aSpec', new BufferAttribute(specs, 1));
      done.set(geometry, colour);
      object.geometry = geometry;
    }
    material.color.setRGB(1, 1, 1);
    material.vertexColors = true;
  });
}

/** A merged mesh: drawn, never met by a ray, since its parts are. A class, so a model's copies keep it. */
export class MergedMesh extends Mesh {
  override raycast(): void {}
}

/** A merged character's body: drawn, never met by a ray, since its parts are. */
export class MergedSkin extends SkinnedMesh {
  override raycast(): void {}
}

/** A merged part's own material: still there for rays to meet, never drawn. */
const UNDRAWN = new MeshBasicMaterial({ visible: false });

/**
 * How wide, in metres, the cube of a room that one merged mesh holds is: the camera's culling,
 * and the shadow map's, skip a mesh whose bounds it doesn't see, as a following camera pans along a
 * wide street.
 */
export const MERGE_CELL = 3;

/** The cube of MERGE_CELL a mesh's middle is in. */
function cell(mesh: Mesh): string {
  if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
  const middle = mesh.geometry.boundingBox!.getCenter(new Vector3()).applyMatrix4(mesh.matrixWorld);
  return [middle.x, middle.y, middle.z].map((v) => Math.floor(v / MERGE_CELL)).join(',');
}

/** One mesh's geometry for merging: its place (null to keep it), its colour on each vertex, and only the attributes a toon mesh draws. */
function part(mesh: Mesh, place: Matrix4 | null): BufferGeometry {
  const source: BufferGeometry = mesh.geometry;
  const skinned = mesh instanceof SkinnedMesh;
  const geometry = new BufferGeometry();
  // Each attribute as plain floats or shorts, so parts stored differently (quantized, interleaved) still merge.
  for (const name of skinned ? ['position', 'normal', 'skinIndex', 'skinWeight'] : ['position', 'normal']) {
    const attribute = source.getAttribute(name);
    if (!attribute) continue;
    const { count, itemSize } = attribute;
    const Kind = name === 'skinIndex' ? Uint16Array : Float32Array;
    let values: Float32Array | Uint16Array;
    if (attribute instanceof BufferAttribute && !attribute.normalized && attribute.array instanceof Kind) {
      values = attribute.array.slice(0, count * itemSize);
    } else {
      values = new Kind(count * itemSize);
      for (let i = 0; i < count; i++) for (let k = 0; k < itemSize; k++) values[i * itemSize + k] = attribute.getComponent(i, k);
    }
    geometry.setAttribute(name, new BufferAttribute(values, itemSize));
  }
  const count = geometry.getAttribute('position').count;
  if (source.index) geometry.setIndex(new BufferAttribute(source.index.array.slice(), 1));
  else {
    const index = new Uint32Array(count);
    for (let i = 0; i < count; i++) index[i] = i;
    geometry.setIndex(new BufferAttribute(index, 1));
  }
  if (place) geometry.applyMatrix4(place);
  const { r, g, b } = (mesh.material as MeshToonMaterial).color;
  const colors = new Float32Array(count * 3);
  for (let i = 0; i < count * 3; i += 3) {
    colors[i] = r;
    colors[i + 1] = g;
    colors[i + 2] = b;
  }
  geometry.setAttribute('color', new BufferAttribute(colors, 3));
  const specs = new Float32Array(count);
  if (isGlossMaterial((mesh.material as Material).name)) specs.fill(1.0);
  geometry.setAttribute('aSpec', new BufferAttribute(specs, 1));
  return geometry;
}

/** The asset contract gives each part its base colour only; the toon ramp makes the shade,
 * while self-lit light-source materials (bulbs, glowing windows, screens) stay unlit. Alpha-blended
 * glTF materials (e.g. glass domes) keep their transparency in the toon look. */
function toon(material: Material, isActor = false): MeshToonMaterial | MeshBasicMaterial {
  const base = material instanceof MeshStandardMaterial ? material.color : undefined;
  const toonish = isGlowMaterial(material.name)
    ? glowMaterial(base)
    : toonMaterial(base, {
        vertexSpec: true,
        spec: isGlossMaterial(material.name) ? 0.34 : 0,
        rimScale: isActor ? 1.0 : 0.25,
      });
  toonish.name = material.name;
  if (material.transparent || material.opacity < 1) {
    toonish.transparent = true;
    toonish.opacity = material.opacity;
    toonish.depthWrite = false;
  }
  material.dispose();
  return toonish;
}
