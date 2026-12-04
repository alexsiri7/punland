import { type Material, Mesh, MeshStandardMaterial, MeshToonMaterial, type Object3D } from 'three';
import { type GLTF, GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { model3dFile, type Registry } from '../../assets/registry';
import type { ModelId } from '../../domain';
import { addFace } from './face';
import { toonMaterial } from './look';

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
    object.castShadow = true;
  });
  // A character's face gets its expressions (face.ts); anything else has no eyes and is left as it is.
  addFace(gltf.scene);
  return gltf.scene;
}

/** The asset contract gives each part its base colour only; the toon ramp makes the shade. */
function toon(material: Material): MeshToonMaterial {
  const toonish = toonMaterial(material instanceof MeshStandardMaterial ? material.color : undefined);
  toonish.name = material.name;
  material.dispose();
  return toonish;
}
