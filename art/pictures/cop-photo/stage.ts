// The beet cop's photo, staged in the coach station with the game's own models and look: he poses,
// and behind him Husk has just lifted the keys off his belt. render.mjs draws it.
import { AnimationMixer, BasicShadowMap, type Object3D, PerspectiveCamera, Quaternion, Scene, Vector3, WebGLRenderer } from 'three';
import { models as registry } from '../../../frontend/src/assets/registry';
import { showFace } from '../../../frontend/src/presentation/three3d/face';
import { light } from '../../../frontend/src/presentation/three3d/look';
import { Models } from '../../../frontend/src/presentation/three3d/models';

const WIDTH = 2048;
const HEIGHT = 1536;

export async function stage(): Promise<string> {
  const gl = new WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  gl.setPixelRatio(1);
  gl.setSize(WIDTH, HEIGHT);
  gl.shadowMap.enabled = true;
  gl.shadowMap.type = BasicShadowMap;
  const models = new Models(registry);
  const load = async (id: string) => {
    const model = await models.instance(id);
    if (!model) throw new Error(`${id} did not load`);
    return model;
  };
  const scene = new Scene();
  const [room, cop, husk, keys] = await Promise.all(
    ['scene/coach-station', 'character/cop', 'character/husk', 'object/cop-keys'].map(load),
  );
  scene.add(room!, cop!, husk!);

  /** Stands `who` at a floor point, turned `turn` radians from facing the camera, `at` seconds into `clip`. */
  const pose = (who: Object3D, x: number, z: number, turn: number, clip: string, at: number) => {
    who.position.set(x, 0, z);
    who.rotation.y = turn;
    const mixer = new AnimationMixer(who);
    mixer.clipAction(who.animations.find((c) => c.name === clip)!).play();
    mixer.setTime(at);
  };
  const camera = new PerspectiveCamera(24, WIDTH / HEIGHT, 0.05, 60);
  camera.position.set(0, 1.05, 2.3);
  camera.lookAt(-0.1, 0.87, -1.2);

  const head = husk!.getObjectByName('head')!;
  husk!.updateMatrixWorld(true);
  const ahead = head.getWorldQuaternion(new Quaternion());
  pose(cop!, 0.12, -1.05, 0.1, 'smug', 1);
  pose(husk!, -0.5, -1.4, 0.75, 'idle', 0.4);
  scene.updateMatrixWorld(true);

  // Husk leans in and reaches down until his paw is at the cop's belt, just clear of it.
  const paw = husk!.getObjectByName('anchor_hand_l')!;
  const bone = (name: string) => husk!.getObjectByName(name)!;
  for (const [name, by] of [['spine', 0.5], ['chest', 0.35]] as const) lean(bone(name), new Vector3(0.55, 0, 1), -by);
  reach(paw, [bone('forearm_l'), bone('upper_arm_l')], new Vector3(-0.17, 0.66, -0.95));
  // Caught by the flash: he looks straight into the camera, eyes wide.
  const eyes = head.getWorldPosition(new Vector3());
  const yaw = Math.atan2(camera.position.x - eyes.x, camera.position.z - eyes.z);
  const facing = new Quaternion().setFromAxisAngle(new Vector3(0, 1, 0), yaw).multiply(ahead);
  head.quaternion.copy(head.parent!.getWorldQuaternion(new Quaternion()).invert().multiply(facing));
  showFace(husk!, 'surprised', 1);

  // The keys hang from his paw by their ring.
  scene.add(keys!);
  keys!.position.copy(paw.getWorldPosition(new Vector3())).add(new Vector3(0, -0.16, 0.05));

  scene.updateMatrixWorld(true);
  camera.updateMatrixWorld(true);
  light(scene, camera, 'dusk', { roomId: 'coach-station' });
  gl.render(scene, camera);
  return gl.domElement.toDataURL('image/png');
}

/** Turns `joint` by `angle` about the world's `axis`. */
function lean(joint: Object3D, axis: Vector3, angle: number): void {
  const world = joint.getWorldQuaternion(new Quaternion());
  world.premultiply(new Quaternion().setFromAxisAngle(axis.clone().normalize(), angle));
  joint.quaternion.copy(joint.parent!.getWorldQuaternion(new Quaternion()).invert().multiply(world));
  joint.updateMatrixWorld(true);
}

/** Turns `joints` (the nearest to `tip` first) a little at a time until `tip` is at `target`. */
function reach(tip: Object3D, joints: readonly Object3D[], target: Vector3): void {
  for (let round = 0; round < 40; round++) {
    for (const joint of joints) {
      const from = joint.getWorldPosition(new Vector3());
      const to = target.clone().sub(from).normalize();
      const at = tip.getWorldPosition(new Vector3()).sub(from).normalize();
      const turn = new Quaternion().slerp(new Quaternion().setFromUnitVectors(at, to), 0.15);
      const world = joint.getWorldQuaternion(new Quaternion()).premultiply(turn);
      joint.quaternion.copy(joint.parent!.getWorldQuaternion(new Quaternion()).invert().multiply(world));
      joint.updateMatrixWorld(true);
    }
  }
}
