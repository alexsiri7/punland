import {
  BoxGeometry,
  DirectionalLight,
  FrontSide,
  Matrix4,
  Mesh,
  PerspectiveCamera,
  PlaneGeometry,
  Scene,
  Vector3,
} from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import { light, SHADOW_REACH } from '../../src/presentation/three3d/look';
import { SCENE_HEIGHT, SCENE_WIDTH } from '../../src/presentation/theme';
import { modelFiles } from './support/files';

// docs/design/STYLE.md's hard shadows without stripes (#134): the key light's shadow map covers
// what the room's camera sees, not the scene's distant sky, so its texels stay small.

function room(): { scene: Scene; view: PerspectiveCamera } {
  const scene = new Scene();
  const view = new PerspectiveCamera(25, 2);
  view.position.set(0, 2.5, 8);
  view.lookAt(0, 1.5, 0);
  const floor = new Mesh(new PlaneGeometry(10, 4));
  floor.rotation.x = -Math.PI / 2;
  floor.position.z = -2;
  const wall = new Mesh(new BoxGeometry(10, 4, 0.2));
  wall.position.set(0, 2, -4);
  const sky = new Mesh(new PlaneGeometry(500, 200));
  sky.position.z = -300;
  scene.add(floor, wall, sky);
  scene.updateMatrixWorld(true);
  return { scene, view };
}

/** A room's scene model seen from its cam_main, as the renderer draws it: front faces only. */
async function sceneModel(id: string): Promise<{ scene: Scene; view: PerspectiveCamera }> {
  const bytes = modelFiles[`models/scenes/${id}.glb`]!;
  const gltf = await new GLTFLoader().parseAsync(bytes.slice().buffer, '');
  gltf.scene.traverse((object) => {
    if (object instanceof Mesh) for (const material of [object.material].flat()) material.side = FrontSide;
  });
  const view = gltf.scene.getObjectByName('cam_main');
  if (!(view instanceof PerspectiveCamera)) throw new Error(`${id} has no cam_main`);
  view.aspect = SCENE_WIDTH / SCENE_HEIGHT;
  view.updateProjectionMatrix();
  const scene = new Scene();
  scene.add(gltf.scene);
  scene.updateMatrixWorld(true);
  view.updateMatrixWorld();
  return { scene, view };
}

function keyLight(scene: Scene): DirectionalLight {
  const key = scene.children.find((child) => child instanceof DirectionalLight);
  if (!key) throw new Error('no key light');
  return key;
}

function prepareShadowCamera(key: DirectionalLight) {
  const camera = key.shadow.camera;
  camera.position.copy(key.position);
  camera.lookAt(key.target.position);
  camera.updateMatrixWorld();
  return camera;
}

/** Where `point` falls in the key light's shadow camera: x and y across its map, and its depth. */
function inShadowCamera(key: DirectionalLight, point: Vector3): { x: number; y: number; depth: number } {
  const camera = prepareShadowCamera(key);
  const at = point.clone().applyMatrix4(camera.matrixWorldInverse);
  return { x: at.x, y: at.y, depth: -at.z };
}

function expectInShadowMap(key: DirectionalLight, point: Vector3): void {
  const { left, right, top, bottom, near, far } = key.shadow.camera;
  const at = inShadowCamera(key, point);
  expect(at.x).toBeGreaterThanOrEqual(left);
  expect(at.x).toBeLessThanOrEqual(right);
  expect(at.y).toBeGreaterThanOrEqual(bottom);
  expect(at.y).toBeLessThanOrEqual(top);
  expect(at.depth).toBeGreaterThanOrEqual(near);
  expect(at.depth).toBeLessThanOrEqual(far);
}

/**
 * Casts an `across × down` grid of front-face camera rays against every visible mesh in `scene`,
 * returning the nearest hit distance and mesh per ray (up to `maxDist`). Binning each triangle by
 * its projected NDC bounds gives the exact same nearest hits as Three's Raycaster while avoiding
 * testing every triangle against every ray.
 */
function castCameraGrid(
  scene: Scene,
  view: PerspectiveCamera,
  across: number,
  down: number,
  maxDist: number,
): { origin: Vector3; dirs: Float64Array; dists: Float64Array; meshes: (Mesh | null)[] } {
  const origin = new Vector3().setFromMatrixPosition(view.matrixWorld);
  const count = across * down;
  const dirs = new Float64Array(count * 3);
  const dists = new Float64Array(count);
  dists.fill(maxDist);
  const meshes = new Array<Mesh | null>(count).fill(null);

  const probe = new Vector3();
  for (let i = 0; i < across; i++) {
    const ndcX = (2 * i) / (across - 1) - 1;
    for (let j = 0; j < down; j++) {
      const ndcY = (2 * j) / (down - 1) - 1;
      probe.set(ndcX, ndcY, 0.5).unproject(view).sub(origin).normalize();
      const base = (i * down + j) * 3;
      dirs[base] = probe.x;
      dirs[base + 1] = probe.y;
      dirs[base + 2] = probe.z;
    }
  }

  const vp = new Matrix4().multiplyMatrices(view.projectionMatrix, view.matrixWorldInverse);
  const invView = view.matrixWorldInverse;
  const va = new Vector3();
  const vb = new Vector3();
  const vc = new Vector3();
  const pa = new Vector3();
  const pb = new Vector3();
  const pc = new Vector3();
  const halfI = (across - 1) / 2;
  const halfJ = (down - 1) / 2;

  scene.traverseVisible((object) => {
    if (!(object instanceof Mesh)) return;
    const pos = object.geometry.getAttribute('position');
    if (!pos) return;
    const index = object.geometry.getIndex();
    const triCount = index ? Math.floor(index.count / 3) : Math.floor(pos.count / 3);
    const mw = object.matrixWorld;
    const flip = mw.determinant() < 0;

    for (let t = 0; t < triCount; t++) {
      const i0 = index ? index.getX(t * 3) : t * 3;
      const i1 = index ? index.getX(t * 3 + (flip ? 2 : 1)) : t * 3 + (flip ? 2 : 1);
      const i2 = index ? index.getX(t * 3 + (flip ? 1 : 2)) : t * 3 + (flip ? 1 : 2);
      va.fromBufferAttribute(pos, i0).applyMatrix4(mw);
      vb.fromBufferAttribute(pos, i1).applyMatrix4(mw);
      vc.fromBufferAttribute(pos, i2).applyMatrix4(mw);

      const e1x = vb.x - va.x;
      const e1y = vb.y - va.y;
      const e1z = vb.z - va.z;
      const e2x = vc.x - va.x;
      const e2y = vc.y - va.y;
      const e2z = vc.z - va.z;
      const sx = origin.x - va.x;
      const sy = origin.y - va.y;
      const sz = origin.z - va.z;

      // q = s × e1; tNum = e2 · q. Front-facing hit with t > 0 requires tNum > 0.
      const qx = sy * e1z - sz * e1y;
      const qy = sz * e1x - sx * e1z;
      const qz = sx * e1y - sy * e1x;
      const tNum = e2x * qx + e2y * qy + e2z * qz;
      if (tNum <= 0) continue;

      // View-space Z determines whether NDC projection is valid for bounding-box binning.
      const za = pa.copy(va).applyMatrix4(invView).z;
      const zb = pb.copy(vb).applyMatrix4(invView).z;
      const zc = pc.copy(vc).applyMatrix4(invView).z;
      if (za >= 0 && zb >= 0 && zc >= 0) continue;

      let minI = 0;
      let maxI = across - 1;
      let minJ = 0;
      let maxJ = down - 1;
      if (za < -1e-4 && zb < -1e-4 && zc < -1e-4) {
        pa.copy(va).applyMatrix4(vp);
        pb.copy(vb).applyMatrix4(vp);
        pc.copy(vc).applyMatrix4(vp);
        const minX = Math.min(pa.x, pb.x, pc.x);
        const maxX = Math.max(pa.x, pb.x, pc.x);
        const minY = Math.min(pa.y, pb.y, pc.y);
        const maxY = Math.max(pa.y, pb.y, pc.y);
        if (maxX < -1 || minX > 1 || maxY < -1 || minY > 1) continue;
        minI = Math.max(0, Math.floor((minX + 1) * halfI) - 1);
        maxI = Math.min(across - 1, Math.ceil((maxX + 1) * halfI) + 1);
        minJ = Math.max(0, Math.floor((minY + 1) * halfJ) - 1);
        maxJ = Math.min(down - 1, Math.ceil((maxY + 1) * halfJ) + 1);
      }

      // det = d · (e2 × e1), uNum = d · (e2 × s), vNum = d · q.
      const nx = e2y * e1z - e2z * e1y;
      const ny = e2z * e1x - e2x * e1z;
      const nz = e2x * e1y - e2y * e1x;
      const ux = e2y * sz - e2z * sy;
      const uy = e2z * sx - e2x * sz;
      const uz = e2x * sy - e2y * sx;

      for (let i = minI; i <= maxI; i++) {
        const row = i * down;
        for (let j = minJ; j <= maxJ; j++) {
          const idx = row + j;
          const base = idx * 3;
          const dx = dirs[base]!;
          const dy = dirs[base + 1]!;
          const dz = dirs[base + 2]!;
          const det = dx * nx + dy * ny + dz * nz;
          if (det <= 1e-12) continue;
          const invDet = 1 / det;
          const dist = tNum * invDet;
          if (dist <= 0 || dist >= dists[idx]!) continue;
          const u = (dx * ux + dy * uy + dz * uz) * invDet;
          if (u < 0 || u > 1) continue;
          const v = (dx * qx + dy * qy + dz * qz) * invDet;
          if (v < 0 || u + v > 1) continue;
          dists[idx] = dist;
          meshes[idx] = object;
        }
      }
    }
  });

  return { origin, dirs, dists, meshes };
}

describe('the 3D look, the key light', () => {
  it('fits its shadows to what the camera sees of the room', () => {
    const { scene, view } = room();
    light(scene, view);
    const key = keyLight(scene);
    const { left, right, top, bottom } = key.shadow.camera;
    expect(key.castShadow).toBe(true);
    // Not the 500 m sky past the wall.
    expect(right - left).toBeLessThan(SHADOW_REACH);
    expect(top - bottom).toBeLessThan(SHADOW_REACH);
    // The floor's corner in front of the camera and the wall's top behind it are in its shadow map.
    for (const corner of [new Vector3(-3, 0, 0), new Vector3(3, 3.9, -3.9)]) expectInShadowMap(key, corner);
  });

  // Tight normal bias plus subtle depth bias: stops shadow acne stripes without Peter-Panning shoes off their shadows.
  it('biases its shadows tightly to prevent both stripes and detached foot shadows', () => {
    const { scene, view } = room();
    light(scene, view);
    const { shadow } = keyLight(scene);
    const { left, right, top, bottom } = shadow.camera;
    const texel = Math.max(right - left, top - bottom) / shadow.mapSize.x;
    expect(shadow.normalBias).toBeCloseTo(0.75 * texel, 6);
    expect(shadow.bias).toBeLessThan(0);
    expect(shadow.bias).toBeGreaterThan(-0.002);
  });

  it('keeps a caster above the view, out of its picture, in its shadow map', () => {
    const { scene, view } = room();
    light(scene, view);
    // An awning high over the floor, between it and the light.
    const floor = new Vector3(1, 0, -1);
    expectInShadowMap(keyLight(scene), floor.addScaledVector(new Vector3(-6, 9, 2), 0.8));
  });

  // Everything the camera sees, not just what the light's fitting rays meet: a surface between
  // two rays left out of the shadow map would be drawn lit, its shadow cut off at a straight line.
  it.each([
    'coach-station',
    'dream',
    'feed',
    'flat',
    'high-street',
    'map',
    'mayors-office',
    'music-shop',
    'opening',
  ])('covers everything the camera sees in %s', async (id) => {
    const { scene, view } = await sceneModel(id);
    light(scene, view);
    const key = keyLight(scene);
    const shadowCamera = prepareShadowCamera(key);
    const { left, right, top, bottom, near, far } = shadowCamera;
    const { origin, dirs, dists, meshes } = castCameraGrid(scene, view, 161, 81, SHADOW_REACH);
    const point = new Vector3();
    for (let idx = 0; idx < meshes.length; idx++) {
      if (!meshes[idx]) continue;
      const dist = dists[idx]!;
      const base = idx * 3;
      point
        .set(origin.x + dirs[base]! * dist, origin.y + dirs[base + 1]! * dist, origin.z + dirs[base + 2]! * dist)
        .applyMatrix4(shadowCamera.matrixWorldInverse);
      expect(point.x).toBeGreaterThanOrEqual(left);
      expect(point.x).toBeLessThanOrEqual(right);
      expect(point.y).toBeGreaterThanOrEqual(bottom);
      expect(point.y).toBeLessThanOrEqual(top);
      expect(-point.z).toBeGreaterThanOrEqual(near);
      expect(-point.z).toBeLessThanOrEqual(far);
    }
  }, 30_000);

  it("reaches the back of the dream's stage", async () => {
    const { scene, view } = await sceneModel('dream');
    light(scene, view);
    const key = keyLight(scene);
    const shadowCamera = prepareShadowCamera(key);
    const { left, right, top, bottom, near, far } = shadowCamera;
    const stage = scene.getObjectByName('stage')!;
    const { origin, dirs, dists, meshes } = castCameraGrid(scene, view, 161, 81, Infinity);
    const point = new Vector3();
    let seen = 0;
    for (let idx = 0; idx < meshes.length; idx++) {
      if (meshes[idx]?.parent !== stage) continue;
      seen++;
      const dist = dists[idx]!;
      const base = idx * 3;
      point
        .set(origin.x + dirs[base]! * dist, origin.y + dirs[base + 1]! * dist, origin.z + dirs[base + 2]! * dist)
        .applyMatrix4(shadowCamera.matrixWorldInverse);
      expect(point.x).toBeGreaterThanOrEqual(left);
      expect(point.x).toBeLessThanOrEqual(right);
      expect(point.y).toBeGreaterThanOrEqual(bottom);
      expect(point.y).toBeLessThanOrEqual(top);
      expect(-point.z).toBeGreaterThanOrEqual(near);
      expect(-point.z).toBeLessThanOrEqual(far);
    }
    expect(seen).toBeGreaterThan(0);
  }, 30_000);

  it('casts no shadow in a room with nothing to see', () => {
    const scene = new Scene();
    light(scene, new PerspectiveCamera());
    expect(keyLight(scene).castShadow).toBe(false);
  });

  it('adds an indie-dusk hemisphere fill light instead of flat ambient', async () => {
    const { HemisphereLight } = await import('three');
    const { scene, view } = room();
    light(scene, view);
    const hemi = scene.children.find((child) => child instanceof HemisphereLight);
    expect(hemi).toBeDefined();
  });

  it('recognises self-lit glow materials and returns an unlit basic material for them', async () => {
    const { MeshBasicMaterial } = await import('three');
    const { glowMaterial, isGlowMaterial } = await import('../../src/presentation/three3d/look');
    expect(isGlowMaterial('bulbs')).toBe(true);
    expect(isGlowMaterial('window-glow.001')).toBe(true);
    expect(isGlowMaterial('screen-glow')).toBe(true);
    expect(isGlowMaterial('lamp-amber')).toBe(true);
    expect(isGlowMaterial('exit-glow')).toBe(true);
    expect(isGlowMaterial('mirror-light')).toBe(true);
    expect(isGlowMaterial('brick')).toBe(false);
    expect(glowMaterial('#FFE3A0')).toBeInstanceOf(MeshBasicMaterial);
  });

  it('maps rooms to distinct lighting moods and classifies shadow/gloss materials', async () => {
    const { isGlossMaterial, isNonShadowCaster, moodForRoom } = await import('../../src/presentation/three3d/look');
    expect(moodForRoom('opening', 'dusk')).toBe('street');
    expect(moodForRoom('pub', 'dusk')).toBe('pub');
    expect(moodForRoom('co-op', 'dusk')).toBe('bright-interior');
    expect(moodForRoom('holding-pen', 'dusk')).toBe('noir');
    expect(moodForRoom('dream', 'dusk')).toBe('dream');
    expect(moodForRoom('feed', 'screen')).toBe('screen');

    expect(isNonShadowCaster('ceiling')).toBe(true);
    expect(isNonShadowCaster('joists.001')).toBe(true);
    expect(isNonShadowCaster('depth-2')).toBe(true);
    expect(isNonShadowCaster('bulbs')).toBe(true);
    expect(isNonShadowCaster('brick')).toBe(false);

    expect(isGlossMaterial('brass')).toBe(true);
    expect(isGlossMaterial('bottle-green.001')).toBe(true);
    expect(isGlossMaterial('chrome')).toBe(true);
    expect(isGlossMaterial('brick')).toBe(false);
  });

  it('supports compact shadow map sizes and exterior dusk fog per room mood', () => {
    const street = room();
    light(street.scene, street.view, 'dusk', { roomId: 'opening', shadowMapSize: 1024 });
    const streetKey = keyLight(street.scene);
    expect(streetKey.shadow.mapSize.x).toBe(1024);
    expect(street.scene.fog).not.toBeNull();

    const pub = room();
    light(pub.scene, pub.view, 'dusk', { roomId: 'pub', shadowMapSize: 1024 });
    expect(pub.scene.fog).toBeNull();
  });
});
