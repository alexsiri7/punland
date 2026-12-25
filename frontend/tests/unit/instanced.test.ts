import { BoxGeometry, Group, InstancedMesh, Matrix4, Mesh, MeshToonMaterial, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import { INSTANCED_FROM, instanced } from '../../src/presentation/three3d/models';

// A model's repeated parts (linked duplicates: one glTF mesh placed by many nodes, such as the
// Holding Pen's crowd of fans) are drawn as one InstancedMesh each, under the same hit node.

describe('a model with repeated parts', () => {
  function crowd(count: number) {
    const model = new Group();
    const hit = new Group();
    hit.name = 'hit_crowd';
    model.add(hit);
    const geometry = new BoxGeometry(0.4, 1.4, 0.3);
    const fans: Mesh[] = [];
    for (let i = 0; i < count; i++) {
      // Each fan's node holds its primitive, as GLTFLoader builds a mesh of several materials.
      const node = new Group();
      node.position.set(i * 0.5, 0, -2);
      node.rotation.y = Math.PI + i * 0.1;
      const fan = new Mesh(geometry, new MeshToonMaterial({ name: 'crowd-coat-blue' }));
      node.add(fan);
      hit.add(node);
      fans.push(fan);
    }
    const unique = new Mesh(new BoxGeometry(), new MeshToonMaterial({ name: 'stage' }));
    model.add(unique);
    return { model, hit, fans, unique };
  }

  it('draws the copies of a part as one InstancedMesh under their hit node, each where it stood', () => {
    const { model, hit, fans, unique } = crowd(6);
    model.updateMatrixWorld(true);
    const where = fans.map((fan) => fan.matrixWorld.clone());
    instanced(model);
    const many = hit.children.filter((o) => o instanceof InstancedMesh) as InstancedMesh[];
    expect(many).toHaveLength(1);
    expect(many[0]!.count).toBe(6);
    model.updateMatrixWorld(true);
    where.forEach((matrix, i) => {
      const at = new Matrix4();
      many[0]!.getMatrixAt(i, at);
      const world = new Matrix4().multiplyMatrices(many[0]!.matrixWorld, at);
      expect(new Vector3().setFromMatrixPosition(world).distanceTo(new Vector3().setFromMatrixPosition(matrix))).toBeLessThan(1e-6);
    });
    // The fans' own meshes are gone; a part drawn once is left as it is.
    expect(fans.every((fan) => fan.parent === null)).toBe(true);
    expect(unique.parent).toBe(model);
  });

  it(`leaves a part with fewer than ${INSTANCED_FROM} copies as it is`, () => {
    const { model, hit, fans } = crowd(INSTANCED_FROM - 1);
    instanced(model);
    expect(hit.children.some((o) => o instanceof InstancedMesh)).toBe(false);
    expect(fans.every((fan) => fan.parent !== null)).toBe(true);
  });

  it('leaves meshes that are hit_ or state_ nodes themselves apart from their copies', () => {
    const model = new Group();
    const geometry = new BoxGeometry();
    const named = ['hit_a', 'hit_b', 'state_full', 'state_empty'].map((name) => {
      const mesh = new Mesh(geometry, new MeshToonMaterial({ name: 'glass' }));
      mesh.name = name;
      model.add(mesh);
      return mesh;
    });
    instanced(model);
    expect(model.children).toEqual(named);
  });
});
