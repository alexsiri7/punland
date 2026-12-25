import { BoxGeometry, Group, Mesh, MeshToonMaterial, Object3D, PerspectiveCamera, PlaneGeometry } from 'three';
import { describe, expect, it } from 'vitest';
import { models, type Registry } from '../../src/assets/registry';
import type { ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import { instanced, type Models } from '../../src/presentation/three3d/models';
import { Three3dRenderer } from '../../src/presentation/three3d/renderer';
import { applyPropState, Room, stateNodesOf } from '../../src/presentation/three3d/room';

// Scenes spec, "Props on places and states" (#581, schema 1.45): 3D placement on `place_<id>`
// nodes and toggling `state_<name>` variants.

function sceneModel(): Group {
  const scene = new Group();
  const camera = new PerspectiveCamera(30);
  camera.name = 'cam_main';
  camera.position.set(0, 1.8, 6);
  camera.lookAt(0, 0.8, 0);
  const floor = new Mesh(new PlaneGeometry(20, 20));
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  const hatch = new Object3D();
  hatch.name = 'place_hatch';
  hatch.position.set(-1.5, 0.9, -2);
  const table = new Object3D();
  table.name = 'place_table-1';
  table.position.set(1.2, 0.78, -1.5);
  table.rotation.y = Math.PI / 4;
  scene.add(camera, floor, hatch, table);
  return scene;
}

function plateModel(states: readonly string[] = ['full', 'half', 'empty']): Group {
  const root = new Group();
  const base = new Mesh(new BoxGeometry(0.25, 0.02, 0.25), new MeshToonMaterial({ color: 0xf2e3c6 }));
  base.name = 'plate_rim';
  root.add(base);
  const sharedGeo = new BoxGeometry(0.18, 0.04, 0.18);
  const sharedMat = new MeshToonMaterial({ color: 0xc8553d });
  sharedMat.name = 'food';
  for (const name of states) {
    const variant = new Group();
    variant.name = `state_${name}`;
    const mesh = new Mesh(sharedGeo, sharedMat);
    mesh.name = `mesh_${name}`;
    variant.add(mesh);
    root.add(variant);
  }
  const grip = new Object3D();
  grip.name = 'anchor_grip';
  grip.position.set(0, 0.05, 0);
  root.add(grip);
  return root;
}

function simpleCharacter(): Group {
  const body = new Group();
  body.add(new Mesh(new BoxGeometry(0.4, 1.4, 0.3)));
  const hand = new Object3D();
  hand.name = 'anchor_hand_r';
  hand.position.set(-0.25, 0.8, 0.1);
  body.add(hand);
  return body;
}

describe('the 3D renderer, props on places and states', () => {
  it('places a prop at place_<id>, shows only the first state by default, switches states, and removes cleanly', async () => {
    const models = {
      instance: async (id: ModelId) =>
        id === 'scene/cafe' ? sceneModel() : id === 'character/protagonist' ? simpleCharacter() : null,
    } as unknown as Models;
    const view: SceneView = {
      room: 'cafe',
      model: 'scene/cafe',
      units: 'metres',
      entities: [],
      player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: true },
    };
    const room = await Room.build(view, models);

    const plate = plateModel(['full', 'half', 'empty']);
    room.placeProp('table-1', plate, 'object/plate');

    expect(plate.position.x).toBeCloseTo(1.2, 5);
    expect(plate.position.y).toBeCloseTo(0.78, 5);
    expect(plate.position.z).toBeCloseTo(-1.5, 5);
    expect(plate.rotation.y).toBeCloseTo(Math.PI / 4, 5);
    expect(plate.getObjectByName('state_full')!.visible).toBe(true);
    expect(plate.getObjectByName('state_half')!.visible).toBe(false);
    expect(plate.getObjectByName('state_empty')!.visible).toBe(false);
    expect(plate.getObjectByName('plate_rim')!.visible).toBe(true);
    expect(room.drawn().props).toEqual({ 'table-1': 'plate:full' });

    // Switch to half, then empty.
    room.setPropState('table-1', 'half');
    expect(plate.getObjectByName('state_full')!.visible).toBe(false);
    expect(plate.getObjectByName('state_half')!.visible).toBe(true);
    expect(plate.getObjectByName('state_empty')!.visible).toBe(false);
    expect(room.drawn().props).toEqual({ 'table-1': 'plate:half' });

    room.setPropState('table-1', 'empty');
    expect(plate.getObjectByName('state_empty')!.visible).toBe(true);
    expect(plate.getObjectByName('state_half')!.visible).toBe(false);
    expect(room.drawn().props).toEqual({ 'table-1': 'plate:empty' });

    // Unknown state leaves existing visibility intact.
    room.setPropState('table-1', 'nonexistent');
    expect(plate.getObjectByName('state_empty')!.visible).toBe(true);
    expect(room.drawn().props).toEqual({ 'table-1': 'plate:empty' });

    // Removing it detaches it from the scene and clears drawn props.
    room.placeProp('table-1', null, null);
    expect(plate.parent).toBeNull();
    expect(room.propAt('table-1')).toBeNull();
    expect(room.drawn().props).toEqual({});
  });

  it('applies requested state when holding a prop in hand', async () => {
    const models = {
      instance: async (id: ModelId) =>
        id === 'scene/cafe' ? sceneModel() : id === 'character/protagonist' ? simpleCharacter() : null,
    } as unknown as Models;
    const room = await Room.build(
      {
        room: 'cafe',
        model: 'scene/cafe',
        units: 'metres',
        entities: [],
        player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: true },
      },
      models,
    );
    const plate = plateModel(['full', 'empty']);
    room.hold('player', plate, 'object/plate', 'empty');
    expect(plate.getObjectByName('state_full')!.visible).toBe(false);
    expect(plate.getObjectByName('state_empty')!.visible).toBe(true);
  });

  it('keeps state_<name> variants separate during instanced() optimization', () => {
    const plate = plateModel(['full', 'half', 'empty']);
    instanced(plate);
    expect(stateNodesOf(plate).map((v) => v.name)).toEqual(['full', 'half', 'empty']);
    applyPropState(plate, 'half');
    expect(plate.getObjectByName('state_full')!.visible).toBe(false);
    expect(plate.getObjectByName('state_half')!.visible).toBe(true);
    expect(plate.getObjectByName('state_empty')!.visible).toBe(false);
  });

  it("knows a model's states before anything is mounted or loaded", () => {
    const renderer = new Three3dRenderer(models);
    expect(renderer.propStates('object/pint')).toContain('half');
    expect(renderer.propStates('object/wine-bottle')).not.toContain('half');
    expect(renderer.propStates('character/protagonist')).toEqual([]);
  });

  it('applies setPropState arriving while placeProp model is loading, and drops stale loads after removal', async () => {
    const renderer = new Three3dRenderer({} as unknown as Registry);
    const placed = new Map<string, { model: string | null; state: string | undefined }>();
    const loads = new Map<ModelId, (object: Object3D) => void>();
    const internals = renderer as unknown as { room: unknown; models: unknown };
    internals.room = {
      placeProp: (at: string, _obj: Object3D | null, model: string | null, state?: string) =>
        placed.set(at, { model, state }),
      setPropState: (at: string, state: string) => {
        const cur = placed.get(at);
        if (cur) cur.state = state;
      },
    };
    internals.models = { instance: (id: ModelId) => new Promise<Object3D>((resolve) => loads.set(id, resolve)) };

    // State changed while loading: applied once the model resolves.
    renderer.placeProp('table-1', 'object/plate', 'full');
    renderer.setPropState('table-1', 'empty');
    loads.get('object/plate')!(new Object3D());
    await Promise.resolve();
    expect(placed.get('table-1')).toEqual({ model: 'object/plate', state: 'empty' });

    // Removed while loading: resolved model is ignored.
    renderer.placeProp('hatch', 'object/plate', 'full');
    renderer.placeProp('hatch', null);
    loads.get('object/plate')!(new Object3D());
    await Promise.resolve();
    expect(placed.get('hatch')).toEqual({ model: null, state: undefined });
  });
  it('stands an object hotspot on its place_<id> in the state it names (schema 1.71)', async () => {
    const models = {
      instance: async (id: ModelId) =>
        id === 'scene/cafe' ? sceneModel() : id === 'object/plate' ? plateModel() : id === 'character/protagonist' ? simpleCharacter() : null,
    } as unknown as Models;
    const view: SceneView = {
      room: 'cafe',
      model: 'scene/cafe',
      units: 'metres',
      entities: [{ hotspot: 'plate', visible: true, model: 'object/plate' as ModelId, at: { x: 0, y: 0 }, place: 'table-1', state: 'empty' }],
      player: { model: 'character/protagonist', at: { x: 0, y: 0 }, visible: true },
    };
    const room = await Room.build(view, models);
    const plate = room.scene.children.find((c) => c.getObjectByName('plate_rim'))!;
    expect(plate.position.x).toBeCloseTo(1.2);
    expect(plate.position.y).toBeCloseTo(0.78);
    expect(plate.position.z).toBeCloseTo(-1.5);
    expect(stateNodesOf(plate).filter((v) => v.node.visible).map((v) => v.name)).toEqual(['empty']);
  });
});
