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
  private readonly loader = new GLTFLoader();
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
