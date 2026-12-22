import { Group, Mesh, Object3D, PerspectiveCamera, PlaneGeometry } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import type { ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import { Actor } from '../../src/presentation/three3d/actor';
import type { Models } from '../../src/presentation/three3d/models';
import { Room } from '../../src/presentation/three3d/room';
import { modelFiles } from './support/files';

// Scenes spec, "Seats" (#502): a character sits on a seat of the scene, its hips at the seat's
// height and turned the way it faces, sitting down and standing up with its transition clips.

/** A scene with a floor and two seats: a low bench facing the camera, and a high stool facing +x. */
function sceneModel(): Group {
  const scene = new Group();
  const camera = new PerspectiveCamera(30);
  camera.name = 'cam_main';
  camera.position.set(0, 1.5, 8);
  camera.lookAt(0, 0.8, 0);
  const floor = new Mesh(new PlaneGeometry(20, 20));
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  const bench = new Object3D();
  bench.name = 'seat_bench';
  bench.position.set(-1, 0.45, -1);
  const stool = new Object3D();
  stool.name = 'seat_stool';
  stool.position.set(1, 0.75, -1);
  stool.rotation.y = Math.PI / 2;
  scene.add(camera, floor, bench, stool);
  return scene;
}

const fakeModels = (models: Record<string, () => Group>) =>
  ({ instance: async (id: ModelId) => models[id]?.() ?? null }) as unknown as Models;

const loader = new GLTFLoader();
async function character(id: string): Promise<Group> {
  const gltf = await loader.parseAsync(modelFiles[`models/characters/${id}.glb`]!.slice().buffer, '');
  gltf.scene.animations = gltf.animations;
  return gltf.scene;
}

async function room(entities: SceneView['entities']): Promise<{ room: Room; rival: Group; player: Group }> {
  const [rival, player] = [await character('rival'), await character('protagonist')];
  const r = await Room.build(
    { room: 'pub', model: 'scene/pub', units: 'metres', entities, player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: true } } as unknown as SceneView,
    fakeModels({ 'scene/pub': sceneModel, 'character/protagonist': () => player, 'character/rival': () => rival }),
  );
  return { room: r, rival, player };
}

describe('the 3D renderer, seats', () => {
  it("measures the seat height a model's sit clip sits it on", async () => {
    const protagonist = new Actor(await character('protagonist'));
    expect(protagonist.seatHeight()).toBeGreaterThan(0.4);
    expect(protagonist.seatHeight()).toBeLessThan(0.5);
    expect(protagonist.clip).toBe('idle');
  });

  it('draws a placement on its seat: at its front edge, turned its way, its hips lifted to a high seat', async () => {
    const { room: r, rival } = await room([
      { hotspot: 'rival', model: 'character/rival', at: { x: 1, y: -0.8 }, pose: 'sit', seat: 'stool', visible: true },
    ]);
    expect(rival.position.x).toBeCloseTo(1, 5);
    expect(rival.position.z).toBeCloseTo(-1, 5);
    expect(rival.rotation.y).toBeCloseTo(Math.PI / 2, 5);
    const lift = 0.75 - new Actor(await character('rival')).seatHeight()!;
    expect(rival.position.y).toBeCloseTo(Math.min(lift, 0.3), 5);
    expect(r.drawn().clips.rival).toBe('sit');
    expect(r.seats.get('rival')).toBe('stool');
  });

  it('sits the player down with sit_down, then sit; standing up holds them there until up, then they walk', async () => {
    const { room: r, player } = await room([]);
    r.sit('player', 'bench');
    expect(r.drawn().clips.player).toBe('sit_down');
    for (let i = 0; i < 30; i++) r.animate(50);
    expect(r.drawn().clips.player).toBe('sit');
    expect(player.position.x).toBeCloseTo(-1, 2);
    expect(player.position.z).toBeCloseTo(-1, 2);
    // Walked while seated: the rules stand him up first.
    r.sit('player', null);
    r.placePlayer({ x: 0.5, y: -0.5 });
    r.play('player', 'walk');
    expect(r.drawn().clips.player).toBe('stand_up');
    r.animate(300);
    expect(player.position.x).toBeCloseTo(-1, 2);
    for (let i = 0; i < 20; i++) r.animate(50);
    expect(r.drawn().clips.player).toBe('walk');
    for (let i = 0; i < 40; i++) r.animate(50);
    expect(player.position.x).toBeCloseTo(0.5, 2);
    expect(player.position.y).toBeCloseTo(0, 5);
  });

  it('stands a seated character up before a move takes it anywhere', async () => {
    const { room: r, rival } = await room([
      { hotspot: 'rival', model: 'character/rival', at: { x: -1, y: -0.8 }, pose: 'sit', seat: 'bench', visible: true },
    ]);
    r.moveEntity('rival', { x: -1, y: -1 }, { x: 1, y: 0 }, 1000);
    expect(r.drawn().clips.rival).toBe('stand_up');
    r.animate(300);
    expect(rival.position.x).toBeCloseTo(-1, 5);
    for (let i = 0; i < 40; i++) r.animate(50);
    expect(rival.position.x).toBeCloseTo(1, 2);
    expect(r.seats.has('rival')).toBe(false);
  });

  it('lowers a tall sitter onto a low bench using its sit foot lift, and toggles contact shadows cleanly', async () => {
    const snoop = await character('snoop-hog');
    const player = await character('protagonist');
    const lowBenchScene = (): Group => {
      const s = sceneModel();
      s.getObjectByName('seat_bench')!.position.set(-0.34, 0.38, -2.44);
      return s;
    };
    const r = await Room.build(
      {
        room: 'coach-station',
        model: 'scene/coach-station',
        units: 'metres',
        entities: [
          {
            hotspot: 'snoop-hog',
            model: 'character/snoop-hog',
            at: { x: -0.34, y: -2.44 },
            pose: 'sit',
            seat: 'bench',
            visible: true,
          },
        ],
        player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: true },
      } as unknown as SceneView,
      fakeModels({
        'scene/coach-station': lowBenchScene,
        'character/protagonist': () => player,
        'character/snoop-hog': () => snoop,
      }),
    );
    const actor = new Actor(await character('snoop-hog'));
    expect(actor.sitFootLift()).toBeGreaterThan(0.15);
    // Lowered far enough to meet the 0.38 m bench without pushing shoes below the floor (clamped by sitFootLift).
    expect(snoop.position.y).toBeCloseTo(Math.max(-actor.sitFootLift(), 0.38 - actor.seatHeight()!), 2);
    // Standing player has a visible contact shadow on the floor; seated Snoop Hog hides his standing contact shadow.
    const shadows = r.scene.getObjectByName('contact_shadows')!;
    const playerShadow = shadows.getObjectByName('contact_shadow_player')!;
    const snoopShadow = shadows.getObjectByName('contact_shadow_snoop-hog')!;
    expect(playerShadow.visible).toBe(true);
    expect(playerShadow.position.y).toBeGreaterThan(0);
    expect(playerShadow.position.y).toBeLessThan(0.01);
    expect(snoopShadow.visible).toBe(false);
    // Hiding the player for a photo also hides their contact shadow, then restores it.
    let shadowDuringPhoto = true;
    r.withoutPlayer(() => {
      shadowDuringPhoto = playerShadow.visible;
    });
    expect(shadowDuringPhoto).toBe(false);
    expect(playerShadow.visible).toBe(true);
    r.dispose();
  });
});
