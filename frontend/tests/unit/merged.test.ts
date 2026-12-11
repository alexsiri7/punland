import { BoxGeometry, Color, Group, type Material, Mesh, MeshBasicMaterial, MeshToonMaterial, Raycaster, Vector3 } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { describe, expect, it } from 'vitest';
import { coloured, instanced, MergedMesh, merged } from '../../src/presentation/three3d/models';
import { modelFiles } from './support/files';

// A model's flat toon colours are drawn together: the parts under one named node (or the model)
// become one mesh with its colours on its vertices, so a room is a few dozen draws, not hundreds
// Rays still meet the parts themselves.

/** The meshes the renderer draws. */
const drawn = (model: Group) => {
  const meshes: Mesh[] = [];
  model.traverse((o) => {
    if (o instanceof Mesh && !(Array.isArray(o.material) ? o.material : [o.material]).every((m) => !m.visible)) meshes.push(o);
  });
  return meshes;
};

function part(name: string, colour: string, x: number) {
  const material = new MeshToonMaterial({ color: colour });
  material.name = name;
  const mesh = new Mesh(new BoxGeometry(0.5, 0.5, 0.5), material);
  mesh.position.set(x, 0.25, 0);
  return mesh;
}

describe('merging a model’s flat colours', () => {
  function room() {
    const model = new Group();
    const door = new Group();
    door.name = 'hit_door';
    model.add(door);
    const wall = part('brick', '#884422', 0);
    const skirting = part('wood', '#553311', 0.5);
    const frame = part('wood', '#553311', 1);
    frame.name = 'frame';
    const handle = part('brass', '#ccaa33', 1.2);
    model.add(wall, skirting);
    door.add(frame, handle);
    return { model, door, wall, skirting, frame, handle };
  }

  it('draws the parts under one node as one mesh, each part in its own colour', () => {
    const { model, door, wall, frame } = room();
    merged(model);
    const meshes = drawn(model);
    expect(meshes).toHaveLength(2);
    expect(meshes.every((m) => m instanceof MergedMesh && (m.material as MeshToonMaterial).vertexColors)).toBe(true);
    // The door's parts stay under the door, so hiding or picking it works as before.
    const onDoor = meshes.find((m) => m.parent === door)!;
    expect(onDoor).toBeDefined();
    const colours = new Set<string>();
    const c = onDoor.geometry.getAttribute('color');
    for (let i = 0; i < c.count; i++) colours.add(new Color(c.getX(i), c.getY(i), c.getZ(i)).getHexString());
    expect(colours).toEqual(new Set(['553311', 'ccaa33']));
    // The parts stay, undrawn, where rays meet them.
    expect(wall.parent).toBe(model);
    expect(frame.parent).toBe(door);
    expect((wall.material as Material).visible).toBe(false);
  });

  it('leaves the placeholder lettering the room writes over unmerged, so hiding it hides it', () => {
    // The feed's `[BAND NAME]` banner and follower line sit under `hit_page` with the frame round
    // them: merged with it, the placeholder letters stayed drawn under the band's real name.
    const model = new Group();
    const page = new Group();
    page.name = 'hit_page';
    model.add(page);
    const board = part('fascia', '#222222', 0);
    const letters = part('gold', '#ccaa33', 0.2);
    letters.name = 'band-name';
    const sub = part('gold', '#ccaa33', 0.4);
    sub.name = 'follower-sub';
    page.add(board, letters, sub);
    merged(model);
    expect(letters.material).not.toHaveProperty('visible', false);
    letters.visible = false;
    sub.visible = false;
    const shown: Mesh[] = [];
    model.traverseVisible((o) => {
      if (o instanceof Mesh && (o.material as Material).visible) shown.push(o);
    });
    expect(shown).toEqual([board]);
  });

  it('keeps each merged part where it stood', () => {
    const { model, door } = room();
    door.position.set(2, 0, 0);
    model.updateMatrixWorld(true);
    merged(model);
    const onDoor = drawn(model).find((m) => m.parent === door)!;
    onDoor.geometry.computeBoundingBox();
    const box = onDoor.geometry.boundingBox!;
    // The frame at x 1 and the handle at x 1.2, in the door's own space.
    expect(box.min.x).toBeCloseTo(0.75);
    expect(box.max.x).toBeCloseTo(1.45);
  });

  it('lets rays meet the parts, in the model and in its copies, and never the merged mesh', () => {
    const { model, frame } = room();
    merged(model);
    for (const m of [model, clone(model) as Group]) {
      m.updateMatrixWorld(true);
      const ray = new Raycaster(new Vector3(1, 0.25, 5), new Vector3(0, 0, -1));
      const hits = ray.intersectObject(m, true);
      expect(hits.length).toBeGreaterThan(0);
      expect(hits.every((h) => !(h.object instanceof MergedMesh))).toBe(true);
      expect(hits[0]!.object.name).toBe(frame.name);
    }
  });

  it('leaves glowing, see-through and face parts, and named nodes, as they are', () => {
    const model = new Group();
    const glow = new Mesh(new BoxGeometry(), new MeshBasicMaterial());
    const glass = part('glass', '#88aaff', 1);
    (glass.material as MeshToonMaterial).transparent = true;
    const eyes = part('eyes', '#ffffff', 2);
    const worn = part('hat', '#222222', 3);
    worn.name = 'worn_hat';
    const plain = part('floorboards', '#664422', 4);
    model.add(glow, glass, eyes, worn, plain);
    merged(model);
    for (const kept of [glow, glass, eyes, worn, plain]) expect(kept.material).not.toHaveProperty('visible', false);
  });

  it('draws a real room in far fewer meshes, all toon parts in vertex colours', async () => {
    const gltf = await new GLTFLoader().parseAsync(modelFiles['models/scenes/pub.glb']!.slice().buffer, '');
    const model = gltf.scene;
    model.traverse((o) => {
      if (o instanceof Mesh && !Array.isArray(o.material)) {
        const m = new MeshToonMaterial({ color: o.material.color });
        m.name = o.material.name;
        o.material = m;
      }
    });
    const before = drawn(model).length;
    instanced(model);
    merged(model);
    coloured(model);
    const after = drawn(model);
    expect(after.length).toBeLessThan(before / 2);
    for (const m of after) {
      const material = m.material as MeshToonMaterial;
      if (material instanceof MeshToonMaterial) expect(material.vertexColors).toBe(true);
    }
  });
});
