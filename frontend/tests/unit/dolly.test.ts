import { BoxGeometry, Group, MathUtils, Mesh, MeshToonMaterial, Object3D, PerspectiveCamera, PlaneGeometry, Quaternion, Vector3 } from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { describe, expect, it } from 'vitest';
import type { FloorPoint, ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import { DOLLY_FOV, dollyDistance, dollyFov, dollyPose, dollyShot, SONG, songMove, sweptPose } from '../../src/presentation/three3d/dolly';
import { addFace, JAW, JAW_OPEN, OPEN_MOUTH, setTalk, showFace, TALK_SIZE, talkOpen } from '../../src/presentation/three3d/face';
import type { Models } from '../../src/presentation/three3d/models';
import { CUT_MS, Room } from '../../src/presentation/three3d/room';

// The camera on a stage (scenes spec, "Zooming the camera" and "A dolly zoom", and "Faces"): a
// song's slow push and swing round the singer, the dolly zoom on a face that keeps the face the
// same size while the room behind it stretches, and a surprised face.

/**
 * A part of a face, one mesh of the material `name` as a glb's body has it (vertices in the
 * model's own space): a small box at (x, y, z), and with `pair` its mirror image at (-x, y, z).
 */
function part(name: string, x: number, y: number, z: number, size: [number, number, number], pair = true): Mesh {
  const material = new MeshToonMaterial();
  material.name = name;
  const boxes = (pair ? [x, -x] : [x]).map((at) => new BoxGeometry(...size).translate(at, y, z));
  return new Mesh(mergeGeometries(boxes), material);
}

/** A 1 m character facing +z with a face: two eyes, pupils, lids, brows and a smile, and a head anchor on a head bone. */
function character(): Group {
  const body = new Group();
  const torso = new Mesh(new BoxGeometry(0.4, 0.8, 0.3), new MeshToonMaterial());
  torso.position.y = 0.4;
  const bone = new Object3D();
  bone.name = 'head';
  bone.position.y = 0.8;
  const anchor = new Object3D();
  anchor.name = 'anchor_head';
  anchor.position.y = 0.2;
  bone.add(anchor);
  const face = [
    part('eyes', 0.05, 0.9, 0.15, [0.04, 0.05, 0.01]),
    part('pupils', 0.05, 0.9, 0.156, [0.02, 0.025, 0.005]),
    part('eyelids', 0.05, 0.92, 0.156, [0.042, 0.008, 0.005]),
    part('brows', 0.05, 0.94, 0.15, [0.04, 0.006, 0.006]),
    // The smile, and the line up from it to the nose.
    part('mouth', 0, 0.84, 0.15, [0.04, 0.006, 0.006], false),
    part('mouth-line', 0, 0.86, 0.15, [0.004, 0.02, 0.004], false),
  ];
  // One mouth mesh, as in a glb: the smile and the line.
  const [smile, line] = face.splice(4, 2) as [Mesh, Mesh];
  face.push(new Mesh(mergeGeometries([smile.geometry, line.geometry]), smile.material));
  body.add(torso, bone, ...face);
  return body;
}

/** A room in metres: a floor, a back wall 6 m behind the stage, and cam_main 8 m in front. */
function sceneModel(): Group {
  const scene = new Group();
  const camera = new PerspectiveCamera(25);
  camera.name = 'cam_main';
  camera.position.set(0, 2.5, 8);
  camera.lookAt(0, 1, 0);
  const floor = new Mesh(new PlaneGeometry(10, 4));
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  floor.position.z = -2;
  scene.add(camera, floor);
  return scene;
}

const builders: Record<string, () => Group> = { 'scene/pen': sceneModel, 'character/protagonist': character, 'character/rival': character };
const models = {
  instance: async (id: ModelId) => {
    const model = builders[id]?.();
    if (model && id.startsWith('character/')) addFace(model);
    return model ?? null;
  },
} as unknown as Models;

function pen(at: FloorPoint): Promise<Room> {
  const view: SceneView = {
    room: 'pen',
    model: 'scene/pen' as ModelId,
    units: 'metres',
    walkable: [
      { x: -4, y: -3 },
      { x: 4, y: -3 },
      { x: 4, y: 0 },
      { x: -4, y: 0 },
    ],
    entities: [{ hotspot: 'rival', model: 'character/rival' as ModelId, at: { x: 2, y: -1 }, visible: true }],
    player: { model: 'character/protagonist' as ModelId, at, visible: true },
  };
  return Room.build(view, models);
}

/**
 * How tall, in normalised device coordinates, `camera` draws a thing `tall` metres high at `at`,
 * upright as the camera sees it (along the camera's own up, square to its line of sight).
 */
function drawnHeight(camera: PerspectiveCamera, at: Vector3, tall: number): number {
  camera.updateMatrixWorld(true);
  const up = new Vector3(0, 1, 0).applyQuaternion(camera.getWorldQuaternion(new Quaternion()));
  const top = at.clone().addScaledVector(up, tall / 2).project(camera);
  const bottom = at.clone().addScaledVector(up, -tall / 2).project(camera);
  return Math.hypot(top.x - bottom.x, top.y - bottom.y);
}

describe('the dolly zoom, as camera maths', () => {
  it('keeps the subject the same size: its distance goes with the lens', () => {
    for (const fov of [60, 40, 25, 16]) {
      const d = dollyDistance(0.12, fov);
      expect(dollyFov(0.12, d)).toBeCloseTo(fov, 9);
      const camera = new PerspectiveCamera(fov, 2);
      camera.position.set(0, 0, d);
      camera.lookAt(0, 0, 0);
      camera.updateMatrixWorld(true);
      // The 0.24 m frame-high subject fills the frame's height (2 in NDC) at every lens.
      expect(drawnHeight(camera, new Vector3(), 0.24)).toBeCloseTo(2, 6);
    }
  });

  it('backs away as the lens narrows, from wide to narrow, and stops short of the room camera', () => {
    const subject = new Vector3(0, 1, -2);
    const shot = dollyShot(subject, new Vector3(0, 2, 8), 0.12, 3000, 10.05);
    const start = dollyPose(shot, 0);
    const end = dollyPose(shot, 3000);
    expect(start.fov).toBeCloseTo(DOLLY_FOV.wide);
    expect(end.fov).toBeCloseTo(DOLLY_FOV.narrow);
    expect(end.position.distanceTo(subject)).toBeGreaterThan(3 * start.position.distanceTo(subject));
    // A small room: it backs only as far as the room's camera, with a wider lens at the end.
    const small = dollyShot(subject, new Vector3(0, 2, 8), 0.12, 3000, 0.6);
    expect(dollyPose(small, 3000).position.distanceTo(subject)).toBeCloseTo(0.6, 6);
    expect(dollyPose(small, 3000).fov).toBeGreaterThan(DOLLY_FOV.narrow);
  });
});

describe('the dolly zoom in a room', () => {
  it("keeps the player's face the same size on screen while the room behind it stretches, then zooms back out", async () => {
    const r = await pen({ x: 0, y: -2 });
    r.animate(CUT_MS);
    r.setZoom('player', 3000);
    const shot = r.dollyShot!;
    expect(shot).not.toBeNull();
    // The face, framed on its eyes (0.9 m up), above the smile.
    expect(shot.subject.y).toBeGreaterThan(0.84);
    expect(shot.subject.y).toBeLessThan(0.92);
    const face = drawnHeight(r.view, shot.subject, 0.1);
    // The back wall: a metre-high post 4 m behind the player.
    const wall = shot.subject.clone().addScaledVector(shot.back, -4);
    const first = { fov: r.view.fov, distance: r.view.position.distanceTo(shot.subject), wall: drawnHeight(r.view, wall, 1) };
    let last = first;
    for (let t = 0; t < 3000; t += 250) {
      r.animate(250);
      expect(drawnHeight(r.view, shot.subject, 0.1)).toBeCloseTo(face, 6);
      const now = { fov: r.view.fov, distance: r.view.position.distanceTo(shot.subject), wall: drawnHeight(r.view, wall, 1) };
      expect(now.fov).toBeLessThanOrEqual(last.fov);
      expect(now.distance).toBeGreaterThanOrEqual(last.distance);
      last = now;
    }
    expect(last.fov).toBeLessThan(first.fov / 2);
    // The room behind grows around the face: the vertigo.
    expect(last.wall).toBeGreaterThan(1.5 * first.wall);
    // The face looks straight at the camera's middle.
    const centre = shot.subject.clone().project(r.view);
    expect(Math.abs(centre.x)).toBeLessThan(1e-6);
    expect(Math.abs(centre.y)).toBeLessThan(1e-6);
    r.setZoom(null);
    expect(r.dollyShot).toBeNull();
    expect(r.zoomed).toBe(false);
    r.animate(CUT_MS);
    const room = r.camera.getWorldPosition(new Vector3());
    expect(r.view.position.distanceTo(room)).toBeLessThan(1e-6);
  });
});

describe('the way round someone', () => {
  // Playtest report 2026-12-26: a zoom goes round the cat, not through him.
  const centre = new Vector3(0, 0.5, 0);
  const looking = (position: Vector3) => {
    const camera = new PerspectiveCamera(30);
    camera.position.copy(position);
    camera.lookAt(centre);
    return { position, quaternion: camera.quaternion.clone(), fov: 30 };
  };
  const far = looking(new Vector3(0, 1.5, 5));
  const near = looking(new Vector3(-0.6, 0.9, 0));

  it('starts at one shot and ends at the other', () => {
    for (const [t, end] of [[0, far], [1, near]] as const) {
      const at = sweptPose(far, near, centre, t);
      expect(at.position.distanceTo(end.position)).toBeLessThan(1e-6);
      expect(at.quaternion.angleTo(end.quaternion)).toBeLessThan(1e-3);
    }
  });

  it('swings round before it closes in', () => {
    // Halfway, a straight line there would still be within 10 degrees of the front.
    const { position } = sweptPose(far, near, centre, 0.5);
    const round = MathUtils.radToDeg(Math.atan2(-position.x, position.z));
    expect(round).toBeGreaterThan(70);
    expect(position.distanceTo(centre)).toBeGreaterThan(2);
  });
});

describe("a song's camera", () => {
  it('moves in slowly and swings a little round the singer, never fast', () => {
    const at = (age: number) => songMove(age);
    expect(at(0)).toEqual({ push: 0, orbit: 0 });
    // Most of the push in a long song, a swing there and back.
    expect(at(30000).push).toBeGreaterThan(0.9 * SONG.PUSH);
    expect(at(SONG.ORBIT_MS / 2).orbit).toBeCloseTo(SONG.ORBIT);
    expect(at(SONG.ORBIT_MS).orbit).toBeCloseTo(0);
  });

  it('frames the singer with a slow push in and swing, at most a few centimetres and degrees a second', async () => {
    const r = await pen({ x: 0, y: -2 });
    r.animate(CUT_MS);
    r.setZoom('player');
    r.animate(CUT_MS);
    const centre = new Vector3(0, 0.5, -2);
    const start = r.view.position.distanceTo(centre);
    let position = r.view.position.clone();
    let looking = r.view.getWorldDirection(new Vector3());
    let fastest = { metres: 0, degrees: 0 };
    for (let t = 0; t < 20000; t += 100) {
      r.animate(100);
      const now = r.view.position.clone();
      const direction = r.view.getWorldDirection(new Vector3());
      fastest = {
        metres: Math.max(fastest.metres, now.distanceTo(position) * 10),
        degrees: Math.max(fastest.degrees, (direction.angleTo(looking) * 180) / Math.PI * 10),
      };
      position = now;
      looking = direction;
    }
    // In by a sixth or more of the way, and round the singer.
    expect(r.view.position.distanceTo(centre)).toBeLessThan(0.85 * start);
    // Per second: under 10 cm and 3 degrees (the "boat" was far faster).
    expect(fastest.metres).toBeLessThan(0.1);
    expect(fastest.degrees).toBeLessThan(3);
  });
});

describe('faces', () => {
  it('opens a surprised face: eyes wider, pupils smaller, lids and brows up, the mouth open; and back to neutral', () => {
    const model = character();
    expect(addFace(model)).toBe(true);
    const mesh = (name: string) => {
      let found: Mesh | null = null;
      model.traverse((o) => {
        if (!found && o instanceof Mesh && (o.material as { name: string }).name === name) found = o;
      });
      return found as unknown as Mesh;
    };
    /** The part's bounds' size and middle once morphed by `weight` of its first morph target. */
    const morphed = (name: string, weight: number) => {
      const m = mesh(name);
      const position = m.geometry.getAttribute('position');
      const delta = m.geometry.morphAttributes.position![0]!;
      const ys: number[] = [];
      const xs: number[] = [];
      for (let i = 0; i < position.count; i++) {
        ys.push(position.getY(i) + weight * delta.getY(i));
        xs.push(position.getX(i) + weight * delta.getX(i));
      }
      return { height: Math.max(...ys) - Math.min(...ys), width: Math.max(...xs) - Math.min(...xs), top: Math.max(...ys) };
    };
    expect(morphed('eyes', 1).height).toBeGreaterThan(morphed('eyes', 0).height * 1.1);
    expect(morphed('pupils', 1).height).toBeLessThan(morphed('pupils', 0).height * 0.9);
    expect(morphed('eyelids', 1).top).toBeGreaterThan(morphed('eyelids', 0).top);
    expect(morphed('brows', 1).top).toBeGreaterThan(morphed('brows', 0).top + 0.005);
    expect(morphed('mouth', 1).width).toBeLessThan(morphed('mouth', 0).width);
    const mouth = model.getObjectByName(OPEN_MOUTH)!;
    expect(mouth.visible).toBe(false);
    // On the head bone, where the smile is.
    expect(mouth.parent!.name).toBe('head');
    expect(mouth.getWorldPosition(new Vector3()).y).toBeCloseTo(0.84, 2);
    showFace(model, 'surprised', 1);
    expect(mesh('brows').morphTargetInfluences![0]).toBe(1);
    expect(mouth.visible).toBe(true);
    showFace(model, 'neutral', 0);
    expect(mesh('brows').morphTargetInfluences![0]).toBe(0);
    expect(mouth.visible).toBe(false);
  });

  it('flaps the open mouth while talking, keeps a surprised one open, and swings a jaw', () => {
    const model = character();
    addFace(model);
    const mouth = model.getObjectByName(OPEN_MOUTH)!;
    setTalk(model, 0.5);
    expect(mouth.visible).toBe(true);
    expect(mouth.userData.weight).toBeCloseTo(0.5 * TALK_SIZE);
    // Surprised and talking: the wider of the two.
    showFace(model, 'surprised', 1);
    expect(mouth.userData.weight).toBeCloseTo(Math.max(1, 0.5 * TALK_SIZE));
    showFace(model, 'neutral', 0);
    expect(mouth.userData.weight).toBeCloseTo(0.5 * TALK_SIZE);
    setTalk(model, 0);
    expect(mouth.visible).toBe(false);
    // A beak's lower half, hinged as `jaw`, opens about its x and shuts back where it was.
    const jaw = new Group();
    jaw.name = JAW;
    jaw.rotation.x = 0.1;
    model.add(jaw);
    setTalk(model, 1);
    expect(jaw.rotation.x).toBeCloseTo(0.1 + JAW_OPEN);
    setTalk(model, 0);
    expect(jaw.rotation.x).toBeCloseTo(0.1);
  });

  it('opens and shuts a talking mouth a few times a second, never quite shut', () => {
    const samples = Array.from({ length: 100 }, (_, i) => talkOpen(i * 10, 0.3));
    expect(Math.min(...samples)).toBeGreaterThan(0.1);
    expect(Math.max(...samples)).toBeGreaterThan(0.6);
    // Opens and shuts at least 4 times in the second.
    let peaks = 0;
    for (let i = 1; i < samples.length - 1; i++) if (samples[i]! > samples[i - 1]! && samples[i]! >= samples[i + 1]!) peaks++;
    expect(peaks).toBeGreaterThanOrEqual(4);
  });

  it("flaps the player's mouth in a room while they talk, and shuts it after", async () => {
    const r = await pen({ x: 0, y: -2 });
    r.setTalking('player', true);
    r.animate(60);
    expect(r.talk('player')).toBeGreaterThan(0.1);
    r.setTalking('player', false);
    r.animate(16);
    expect(r.talk('player')).toBeNull();
  });

  it('flaps a mouth the model made itself, shut until it talks', () => {
    const model = character();
    const own = new Mesh(new BoxGeometry(0.05, 0.03, 0.01), new MeshToonMaterial());
    own.name = OPEN_MOUTH;
    model.add(own);
    addFace(model);
    expect(own.visible).toBe(false);
    expect(model.getObjectsByProperty('name', OPEN_MOUTH)).toHaveLength(1);
    setTalk(model, 1);
    expect(own.visible).toBe(true);
    setTalk(model, 0);
    expect(own.visible).toBe(false);
  });

  it('leaves a model with no eyes as it is', () => {
    const prop = new Group();
    prop.add(new Mesh(new BoxGeometry(1, 1, 1), new MeshToonMaterial()));
    expect(addFace(prop)).toBe(false);
    expect(prop.getObjectByName(OPEN_MOUTH)).toBeUndefined();
  });

  it("changes the player's face in a room over a moment, and back", async () => {
    const r = await pen({ x: 0, y: -2 });
    r.setExpression('player', 'surprised');
    r.animate(50);
    expect(r.expression('player').shown).toBe('surprised');
    expect(r.expression('player').weight).toBeGreaterThan(0);
    expect(r.expression('player').weight).toBeLessThan(1);
    r.animate(1000);
    expect(r.expression('player')).toEqual({ shown: 'surprised', weight: 1 });
    r.setExpression('player', 'neutral');
    r.animate(1000);
    expect(r.expression('player').shown).toBe('neutral');
    // Someone not in the room has no face to change.
    r.setExpression('nobody', 'surprised');
    expect(r.expression('nobody')).toEqual({ shown: 'neutral', weight: 0 });
  });
});
