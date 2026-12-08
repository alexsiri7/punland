import { BoxGeometry, Group, Mesh, Object3D, PerspectiveCamera, PlaneGeometry } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import registryFile from '../../src/assets/models.json';
import { validateAssets } from '../../src/assets/validate';
import { type ContentFiles, loadContent, validateContent } from '../../src/content';
import type { ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { Room } from '../../src/presentation/three3d/room';
import { modelFiles } from './support/files';

// Scenes spec, "Doors" (#503): going through a door, its leaf swings open; coming in, a
// character appears behind it and walks to its front; going out, it walks through and is gone.

const DOOR_MS = 1500;

/** A scene with a floor and a door in its back wall at x -2: its hit area, its leaf, and the point behind it. */
function sceneModel(): Group {
  const scene = new Group();
  const camera = new PerspectiveCamera(30);
  camera.name = 'cam_main';
  camera.position.set(0, 1.5, 8);
  camera.lookAt(0, 0.8, 0);
  const floor = new Mesh(new PlaneGeometry(20, 20));
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  const frame = new Object3D();
  frame.name = 'door';
  const hit = new Mesh(new BoxGeometry(1, 2, 0.1));
  hit.name = 'hit_door';
  hit.position.set(-2, 1, -3);
  const leaf = new Object3D();
  leaf.name = 'leaf_door';
  leaf.position.set(-2.45, 0, -3);
  frame.add(leaf);
  const spawn = new Object3D();
  spawn.name = 'spawn_door';
  spawn.position.set(-2, 0, -3.6);
  scene.add(camera, floor, frame, hit, spawn);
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

async function room(): Promise<{ room: Room; rival: Group; player: Group; leaf: Object3D }> {
  const [rival, player] = [await character('rival'), await character('protagonist')];
  const scene = sceneModel();
  const r = await Room.build(
    {
      room: 'shop',
      model: 'scene/shop',
      units: 'metres',
      entities: [
        { hotspot: 'door', node: 'door', visible: true },
        { hotspot: 'rival', model: 'character/rival', at: { x: 1, y: -1 }, visible: false },
      ],
      player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: true },
    } as unknown as SceneView,
    fakeModels({ 'scene/shop': () => scene, 'character/protagonist': () => player, 'character/rival': () => rival }),
  );
  return { room: r, rival, player, leaf: scene.getObjectByName('leaf_door')! };
}

describe('the 3D renderer, doors', () => {
  it('brings a character in from behind the door as it swings open, then on where it was sent; the door shuts after', async () => {
    const { room: r, rival, leaf } = await room();
    expect(r.drawn().doors).toEqual([]);
    r.through('rival', 'door', 'in', [{ x: -2, y: -1.5 }], DOOR_MS);
    expect(rival.visible).toBe(true);
    expect(rival.position.z).toBeCloseTo(-3.6, 5);
    r.moveEntity('rival', { x: -2, y: -1.5 }, { x: 1, y: -1 }, 2000);
    r.animate(400);
    expect(r.drawn().doors).toEqual(['door']);
    expect(Math.abs(leaf.rotation.y)).toBeGreaterThan(1.4);
    expect(r.drawn().clips.rival).toBe('walk');
    for (let i = 0; i < 22; i++) r.animate(50);
    // Through: at the door's front, setting off where the move sends it.
    expect(rival.position.z).toBeGreaterThan(-1.8);
    for (let i = 0; i < 60; i++) r.animate(50);
    expect(rival.position.x).toBeCloseTo(1, 2);
    expect(r.drawn().doors).toEqual([]);
    expect(leaf.rotation.y).toBeCloseTo(0, 5);
  });

  it('takes a character out through the door once its walk there ends, and out of sight, though hidden meanwhile', async () => {
    const { room: r, rival } = await room();
    r.setVisible('rival', true);
    r.moveEntity('rival', { x: 1, y: -1 }, { x: -2, y: -1.5 }, 1000);
    r.through('rival', 'door', 'out', [], DOOR_MS);
    r.setVisible('rival', false);
    expect(rival.visible).toBe(true);
    for (let i = 0; i < 20; i++) r.animate(50);
    expect(rival.position.x).toBeCloseTo(-2, 2);
    expect(r.drawn().doors).toEqual(['door']);
    for (let i = 0; i < 31; i++) r.animate(50);
    expect(rival.visible).toBe(false);
    expect(rival.position.z).toBeCloseTo(-3.6, 2);
  });

  it('brings the player in through the door and on to where they arrive; a walk cuts it short', async () => {
    const { room: r, player } = await room();
    r.through('player', 'door', 'in', [{ x: -2, y: -1.5 }, { x: 0, y: 0 }], DOOR_MS);
    expect(player.position.z).toBeCloseTo(-3.6, 5);
    r.animate(500);
    expect(r.drawn().clips.player).toBe('walk');
    r.placePlayer({ x: -1, y: -1 });
    for (let i = 0; i < 40; i++) r.animate(50);
    expect(player.position.x).toBeCloseTo(-1, 2);
    expect(player.position.z).toBeCloseTo(-1, 2);
  });
});

describe('High Street Co-op door (high-street.glb, #683)', () => {
  it('passes validateAssets and opens leaf_co-op from spawn_co-op in 3D', async () => {
    const contentFiles: ContentFiles = {
      'content/worlds.json': { worlds: [{ id: 'street', name: 'Street', start: 'high-street' }] },
      'content/items.json': { start: [], items: {} },
      'content/characters.json': {
        protagonist: { model: 'character/protagonist' },
        characters: [{ id: 'shopper', name: 'Shopper', model: 'character/extra-badger' }],
      },
      'content/objects.json': { objects: [] },
      'content/stats.json': { stats: [] },
      'content/acts.json': { acts: [{ id: '1', name: 'Act 1', goals: [{ id: 'g', name: 'Goal' }] }] },
      'content/rooms/high-street.json': {
        world: 'street',
        model: 'scene/high-street',
        label: 'PUNLAND · HIGH STREET',
        place: { verb: 'On', name: 'The High Street' },
        hint: 'The Co-op is down the street.',
        start: { x: 6.5, z: -0.5 },
        walkable: [
          { x: -12, z: -1.56 },
          { x: 12, z: -1.56 },
          { x: 12, z: 0 },
          { x: -12, z: 0 },
        ],
        hotspots: [
          {
            id: 'co-op',
            name: 'The Co-op',
            verb: 'Go in',
            target: { node: 'co-op' },
            walkTo: { x: 8.15, z: -1.05 },
            door: true,
            interactions: [{ verb: 'go', effects: [{ say: 'Into the Co-op.' }] }],
          },
          {
            id: 'shopper',
            name: 'Shopper',
            verb: 'Look at',
            target: {
              entity: 'shopper',
              at: { x: 9.2, z: -0.8 },
              visit: { via: 'co-op', stayMs: 10_000, awayMs: 5_000 },
            },
            walkTo: { x: 8.8, z: -0.6 },
            interactions: [{ verb: 'look', effects: [{ say: 'Just came out of the Co-op.' }] }],
          },
        ],
      },
    };
    expect(validateContent(contentFiles)).toEqual([]);
    const content = loadContent(contentFiles);
    expect(validateAssets(registryFile, content, modelFiles)).toEqual([]);

    const highStreetGltf = await loader.parseAsync(modelFiles['models/scenes/high-street.glb']!.slice().buffer, '');
    const highStreetScene = highStreetGltf.scene;
    const hit = highStreetScene.getObjectByName('hit_co-op')!;
    const leaf = highStreetScene.getObjectByName('leaf_co-op')!;
    const spawn = highStreetScene.getObjectByName('spawn_co-op')!;
    expect(hit).toBeTruthy();
    expect(leaf).toBeTruthy();
    expect(spawn).toBeTruthy();
    expect(hit.getObjectByName('leaf_co-op')).toBe(leaf);

    const [shopper, player] = [await character('extra-badger'), await character('protagonist')];
    const r = await Room.build(
      {
        room: 'high-street',
        model: 'scene/high-street',
        units: 'metres',
        entities: [
          { hotspot: 'co-op', node: 'co-op', visible: true },
          { hotspot: 'shopper', model: 'character/extra-badger', at: { x: 9.2, y: -0.8 }, visible: false },
        ],
        player: { model: 'character/protagonist', at: { x: 6.5, y: -0.5 }, visible: true },
      } as unknown as SceneView,
      fakeModels({
        'scene/high-street': () => highStreetScene,
        'character/extra-badger': () => shopper,
        'character/protagonist': () => player,
      }),
    );

    expect(r.drawn().doors).toEqual([]);
    r.through('shopper', 'co-op', 'in', [{ x: 8.15, y: -1.05 }], DOOR_MS);
    expect(shopper.visible).toBe(true);
    expect(shopper.position.x).toBeCloseTo(spawn.position.x, 3);
    expect(shopper.position.z).toBeCloseTo(spawn.position.z, 3);
    r.animate(400);
    expect(r.drawn().doors).toEqual(['co-op']);
    expect(Math.abs(leaf.rotation.y)).toBeGreaterThan(1.4);

    // After the shopper finishes walking out and the hold expires, the door swings shut again.
    for (let i = 0; i < 60; i++) r.animate(50);
    expect(r.drawn().doors).toEqual([]);
    expect(leaf.rotation.y).toBeCloseTo(0, 5);
  });
});
