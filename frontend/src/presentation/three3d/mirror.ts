import { type BufferGeometry, Color, Matrix4, Mesh, type Object3D, PlaneGeometry, Quaternion, Vector3 } from 'three';
import { Reflector } from 'three/examples/jsm/objects/Reflector.js';

/** The prefix of a scene's mirror glass nodes (asset contract, docs/ARCHITECTURE.md section 8). */
export const MIRROR = 'mirror_';

/**
 * The reflection's texture, in pixels: the shape of the scene (2:1), since a reflector draws its
 * reflection as the view sees it. Small, as CI draws WebGL in software.
 */
const TEXTURE = { width: 1024, height: 512 };

/** How much of the glass's own colour tints its reflection: a little, so it still reads as old glass. */
const TINT = 0.35;

/** A mirror of the scene: its glass mesh (hidden) and the reflector drawn in its place. */
export interface Mirror {
  readonly glass: Mesh;
  readonly reflection: Reflector;
}

/**
 * Turns every flat mesh of a scene under a `mirror_<name>` node into a real mirror: a three.js
 * Reflector the size and place of its glass, which draws the scene seen in it (the player too)
 * each frame, tinted a little by the glass's colour. The glass's own mesh is hidden. A mesh that
 * isn't flat is left as it is. Returns the mirrors, to dispose of with the room.
 */
export function makeMirrors(model: Object3D, into: Object3D, compact = false): Mirror[] {
  model.updateMatrixWorld(true);
  const glasses: Mesh[] = [];
  model.traverse((node) => {
    if (!node.name.startsWith(MIRROR)) return;
    node.traverse((part) => {
      if (part instanceof Mesh && !glasses.includes(part)) glasses.push(part);
    });
  });
  const mirrors: Mirror[] = [];
  for (const glass of glasses) {
    const plane = flat(glass);
    if (!plane) continue;
    const own = (glass.material as { color?: Color }).color;
    const color = new Color(0.5, 0.5, 0.5).lerp(own ?? new Color(0.5, 0.5, 0.5), TINT);
    const scale = compact ? 0.5 : 1;
    const mirror = new Reflector(new PlaneGeometry(plane.width, plane.height), {
      color,
      textureWidth: Math.round(TEXTURE.width * scale),
      textureHeight: Math.round(TEXTURE.height * scale),
      clipBias: 0.003,
      multisample: 0,
    });
    mirror.name = `${glass.name || 'mirror'}-reflection`;
    mirror.position.copy(plane.centre);
    mirror.quaternion.copy(plane.facing);
    glass.visible = false;
    // In world space, outside the hotspot's node, so picking and framing still go by the glass.
    into.add(mirror);
    mirror.updateMatrixWorld(true);
    mirrors.push({ glass, reflection: mirror });
  }
  return mirrors;
}

/**
 * A flat mesh as a rectangle in the model's space: its middle, its size along the plane, and the
 * turn from +Z to the way it faces. Null if the mesh is not flat.
 */
function flat(mesh: Mesh): { centre: Vector3; width: number; height: number; facing: Quaternion } | null {
  const geometry = mesh.geometry as BufferGeometry;
  const positions = geometry.getAttribute('position');
  if (!positions || positions.count < 3) return null;
  const points: Vector3[] = [];
  for (let i = 0; i < positions.count; i++) points.push(new Vector3().fromBufferAttribute(positions, i).applyMatrix4(mesh.matrixWorld));
  const a = points[0]!;
  // The face's normal, from the first two edges that aren't in a line, turned toward the mesh's normals.
  let normal: Vector3 | null = null;
  for (let i = 1; i < points.length - 1 && !normal; i++) {
    const n = points[i]!.clone().sub(a).cross(points[i + 1]!.clone().sub(a));
    if (n.lengthSq() > 1e-10) normal = n.normalize();
  }
  if (!normal) return null;
  const normals = geometry.getAttribute('normal');
  if (normals) {
    const given = new Vector3().fromBufferAttribute(normals, 0).transformDirection(mesh.matrixWorld);
    if (given.dot(normal) < 0) normal.negate();
  }
  if (points.some((p) => Math.abs(p.clone().sub(a).dot(normal)) > 1e-3)) return null;
  const up = Math.abs(normal.y) > 0.99 ? new Vector3(0, 0, -1) : new Vector3(0, 1, 0);
  const across = up.clone().cross(normal).normalize();
  const along = normal.clone().cross(across).normalize();
  const xs = points.map((p) => p.dot(across));
  const ys = points.map((p) => p.dot(along));
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  const depth = a.dot(normal);
  const centre = across
    .clone()
    .multiplyScalar((x0 + x1) / 2)
    .addScaledVector(along, (y0 + y1) / 2)
    .addScaledVector(normal, depth);
  const facing = new Quaternion().setFromRotationMatrix(new Matrix4().makeBasis(across, along, normal));
  return { centre, width: x1 - x0, height: y1 - y0, facing };
}
