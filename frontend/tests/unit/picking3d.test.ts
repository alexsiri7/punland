import { Box3, BoxGeometry, Group, Mesh, PerspectiveCamera, PlaneGeometry, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import type { ModelId } from '../../src/domain';
import type { SceneView } from '../../src/presentation/renderer';
import type { Models } from '../../src/presentation/three3d/models';
import { Room } from '../../src/presentation/three3d/room';

// Picking in 3D (models spec): the pointer hits what is drawn, nearest first, and a hotspot that
// is not in the room is not picked.

function sceneModel(): Group {
  const scene = new Group();
  const camera = new PerspectiveCamera(30);
  camera.name = 'cam_main';
  camera.position.set(0, 1.5, 6);
  camera.lookAt(0, 0.8, 0);
  const floor = new Mesh(new PlaneGeometry(20, 20));
  floor.name = 'floor';
  floor.rotation.x = -Math.PI / 2;
  const door = new Mesh(new BoxGeometry(1, 2, 0.1));
  door.name = 'hit_door';
  door.position.set(0, 1, -1);
  scene.add(camera, floor, door);
  return scene;
}

function flyerModel(): Group {
  const flyer = new Group();
  const sheet = new Mesh(new BoxGeometry(0.4, 1.2, 0.05));
  sheet.position.y = 0.6;
  flyer.add(sheet);
  return flyer;
}

const fakeModels = (models: Record<string, () => Group>) =>
  ({ instance: async (id: ModelId) => models[id]?.() ?? null }) as unknown as Models;

function room(): Promise<Room> {
  return Room.build(
    {
      room: 'opening',
      model: 'scene/opening',
      units: 'scene',
      entities: [
        { hotspot: 'door', node: 'door', visible: true },
        // On the floor in front of the door, at the bottom middle of the scene.
        { hotspot: 'flyer', model: 'object/flyer', at: { x: 640, y: 560 }, visible: true },
      ],
      player: { model: 'character/protagonist', at: { x: 640, y: 600 } },
    } as SceneView,
    fakeModels({ 'scene/opening': sceneModel, 'object/flyer': flyerModel }),
  );
}

const centre = (r: { x: number; y: number; width: number; height: number }) => ({
  x: r.x + r.width / 2,
  y: r.y + r.height / 2,
});

describe('the 3D renderer, picking', () => {
  it('picks the hotspot drawn nearest the camera, and nothing off the hotspots', async () => {
    const r = await room();
    const flyer = centre(r.hotspotBounds('flyer')!);
    const door = r.hotspotBounds('door')!;
    expect(r.hotspotAt(flyer)).toBe('flyer');
    expect(r.hotspotAt({ x: door.x + 4, y: door.y + 4 })).toBe('door');
    expect(r.hotspotAt({ x: 20, y: 620 })).toBeNull();
    const floor = r.floorAt({ x: 20, y: 620 })!;
    expect(floor.x).toBeCloseTo(20, 3);
    expect(floor.y).toBeCloseTo(620, 3);
  });

  it('does not pick a hotspot that is not in the room', async () => {
    const r = await room();
    const flyer = centre(r.hotspotBounds('flyer')!);
    r.setVisible('flyer', false);
    expect(r.hotspotAt(flyer)).toBe('door');
    r.setVisible('door', false);
    expect(r.hotspotAt(flyer)).toBeNull();
    r.setVisible('flyer', true);
    expect(r.hotspotAt(flyer)).toBe('flyer');
  });

  it('draws a part of the scene only while a hotspot on it is present', async () => {
    const build = (taken: boolean) =>
      Room.build(
        {
          room: 'opening',
          model: 'scene/opening',
        units: 'scene',
          entities: [
            { hotspot: 'door', node: 'door', visible: !taken },
            { hotspot: 'door-open', node: 'door', visible: taken },
          ],
          player: { model: 'character/protagonist', at: { x: 640, y: 600 }, visible: true },
        } as SceneView,
        fakeModels({ 'scene/opening': sceneModel }),
      );
    const node = (r: Room) => (r as unknown as { scene: Group }).scene.getObjectByName('hit_door')!;
    const r = await build(true);
    expect(node(r).visible).toBe(true);
    r.setVisible('door-open', false);
    expect(node(r).visible).toBe(false);
    r.setVisible('door', true);
    expect(node(r).visible).toBe(true);
  });

  it('turns the player to face the camera when they appear', async () => {
    const r = await Room.build(
      {
        room: 'opening',
        model: 'scene/opening',
        units: 'scene',
        entities: [],
        player: { model: 'character/protagonist', at: { x: 640, y: 600 }, visible: false },
      } as SceneView,
      fakeModels({ 'scene/opening': sceneModel, 'character/protagonist': flyerModel }),
    );
    const player = (r as unknown as { player: Group }).player;
    r.placePlayer({ x: 300, y: 600 });
    r.animate(1000); // turning the way he went takes a few frames (#493)
    expect(player.rotation.y).not.toBe(0);
    r.setVisible('player', true);
    expect(player.visible).toBe(true);
    expect(player.rotation.y).toBe(0);
  });

  it("picks an entity by its model's hit proxy when it has one", async () => {
    const withProxy = () => {
      const flyer = flyerModel();
      const hit = new Mesh(new BoxGeometry(2, 0.2, 0.05));
      hit.name = 'hit';
      hit.visible = false;
      hit.position.y = 0.1;
      flyer.add(hit);
      return flyer;
    };
    const r = await Room.build(
      {
        room: 'opening',
        model: 'scene/opening',
        units: 'scene',
        entities: [{ hotspot: 'flyer', model: 'object/flyer', at: { x: 640, y: 560 }, visible: true }],
        player: { model: 'character/protagonist', at: { x: 640, y: 600 } },
      } as SceneView,
      fakeModels({ 'scene/opening': sceneModel, 'object/flyer': withProxy }),
    );
    const bounds = r.hotspotBounds('flyer')!;
    // The proxy's ends reach past the sheet; the top of the sheet is above the proxy.
    expect(r.hotspotAt({ x: bounds.x + 0.1 * bounds.width, y: bounds.y + bounds.height - 10 })).toBe('flyer');
    expect(r.hotspotAt({ x: bounds.x + bounds.width / 2, y: bounds.y + 0.1 * bounds.height })).toBeNull();
  });

  // Scenes spec, "A finger-sized target" and "Clicking a place's building".
  describe('A finger-sized target, and clicking a place’s building: a map pin', () => {
    /** A thin pin on a map, and the building it marks off to its left, `hit_pin` in the scene. */
    const mapScene = () => {
      const scene = sceneModel();
      const building = new Mesh(new BoxGeometry(0.6, 0.5, 0.6));
      building.position.set(-1.5, 0.25, -1);
      const area = new Group();
      area.name = 'hit_pin';
      area.add(building);
      // The streets painted on the map's ground: a wide part of the scene that is a hotspot too.
      const streets = new Mesh(new PlaneGeometry(10, 10));
      streets.name = 'hit_streets';
      streets.rotation.x = -Math.PI / 2;
      streets.position.y = 0.002;
      scene.add(area, streets);
      return scene;
    };
    const pinModel = () => {
      const pin = new Group();
      const post = new Mesh(new BoxGeometry(0.02, 0.6, 0.02));
      post.position.y = 0.3;
      pin.add(post);
      return pin;
    };
    const mapRoom = (pinShown = true, streets = false) =>
      Room.build(
        {
          room: 'map',
          model: 'scene/map',
          units: 'scene',
          entities: [
            { hotspot: 'pin', model: 'object/pin', at: { x: 640, y: 500 }, visible: pinShown },
            // A wide part of the scene behind the pin, as the map's blank streets are.
            ...(streets ? [{ hotspot: 'streets', node: 'streets', visible: true }] : []),
          ],
          player: { model: 'character/protagonist', at: { x: 200, y: 600 } },
        } as SceneView,
        fakeModels({ 'scene/map': mapScene, 'object/pin': pinModel }),
      );
    const REACH = 30;

    it('picks the pin from a touch beside it, within reach, but not further off', async () => {
      const r = await mapRoom();
      const pin = r.hotspotBounds('pin')!;
      expect(pin.width).toBeLessThan(2 * REACH);
      const beside = { x: pin.x + pin.width + REACH * 0.8, y: pin.y + pin.height / 2 };
      expect(r.hotspotAt(beside)).toBeNull();
      expect(r.hotspotNear(beside, REACH)).toBe('pin');
      expect(r.hotspotNear({ x: pin.x + pin.width + REACH * 1.5, y: beside.y }, REACH)).toBeNull();
      // Without a reach (no canvas drawn yet), only what is drawn there.
      expect(r.hotspotNear(beside, 0)).toBeNull();
    });

    it('picks the pin from beside it even over a wide hotspot drawn there, such as the streets behind', async () => {
      const r = await mapRoom(true, true);
      const pin = r.hotspotBounds('pin')!;
      const beside = { x: pin.x + pin.width + REACH * 0.6, y: pin.y + pin.height / 2 };
      expect(r.hotspotAt(beside)).toBe('streets');
      expect(r.hotspotNear(beside, REACH)).toBe('pin');
      expect(r.hotspotNear(beside, 0)).toBe('streets');
      // Further off, the streets.
      expect(r.hotspotNear({ x: beside.x + REACH, y: beside.y }, REACH)).toBe('streets');
    });

    it('does not grow a wide hotspot: a click just off the door walks', async () => {
      const r = await room();
      const door = r.hotspotBounds('door')!;
      expect(r.hotspotNear({ x: door.x - REACH / 2, y: door.y + 10 }, REACH)).toBeNull();
    });

    it("picks the pin from the building it marks, the scene's hit_<hotspot>", async () => {
      const r = await mapRoom();
      const area = (r as unknown as { scene: Group }).scene.getObjectByName('hit_pin')!;
      const building = new Box3().setFromObject(area).getCenter(new Vector3());
      const at = toScene(r, building);
      expect(r.hotspotAt(at)).toBe('pin');
      expect(area.visible).toBe(true);
    });

    it("neither draws nor picks a place's building while its pin is not on the map", async () => {
      const r = await mapRoom(false);
      const area = (r as unknown as { scene: Group }).scene.getObjectByName('hit_pin')!;
      const at = toScene(r, new Box3().setFromObject(area).getCenter(new Vector3()));
      expect(r.hotspotNear(at, REACH)).toBeNull();
      expect(area.visible).toBe(false);
      r.setVisible('pin', true);
      expect(area.visible).toBe(true);
      expect(r.hotspotNear(at, REACH)).toBe('pin');
    });
  });

  // Issue #596: passing patrollers must not steal clicks aimed at static targets behind them.
  describe('passing patrollers and ambiguous picks (#596)', () => {
    it('picks the static target behind a moving patroller, and picks the patroller only on its own body', async () => {
      const r = await room();
      // `flyer` stands in front of `door` (closer to the camera); treat `flyer` as a moving patroller.
      const overlap = centre(r.hotspotBounds('flyer')!);
      const moving = new Set(['flyer']);
      expect(r.hotspotAt(overlap)).toBe('flyer');
      expect(r.hotspotAt(overlap, undefined, { moving })).toBe('door');
      expect(r.hotspotNear(overlap, 20, undefined, { moving })).toBe('door');

      // When no static target lies behind the moving patroller, clicking its own body picks it.
      r.setVisible('door', false);
      expect(r.hotspotAt(overlap, undefined, { moving })).toBe('flyer');
      expect(r.hotspotNear(overlap, 20, undefined, { moving })).toBe('flyer');
    });

    it('prefers the intended hotspot when two static targets overlap under the pointer', async () => {
      const r = await room();
      const overlap = centre(r.hotspotBounds('flyer')!);
      // Without prefer, the nearer static hotspot (`flyer`) wins.
      expect(r.hotspotAt(overlap)).toBe('flyer');
      // With prefer naming the target behind it (`door`), `door` wins because the ray still hits it.
      expect(r.hotspotAt(overlap, undefined, { prefer: 'door' })).toBe('door');
      // If prefer is NOT hit at the clicked point, it does not hijack the click.
      const doorOnly = { x: r.hotspotBounds('door')!.x + 4, y: r.hotspotBounds('door')!.y + 4 };
      expect(r.hotspotAt(doorOnly, undefined, { prefer: 'flyer' })).toBe('door');
    });
  });

  // Scenes spec, "Clicking off the path": clicking a wall, furniture, kerb, or sky brings Paws close to it.
  describe('clicking off the walkable path (floorNear)', () => {
    function streetScene(): Group {
      const scene = new Group();
      const camera = new PerspectiveCamera(30);
      camera.name = 'cam_main';
      camera.position.set(0, 2.5, 8);
      camera.lookAt(0, 1.0, -2);
      // Narrow pavement strip: z in [-2, 0], x in [-15, 15].
      const floor = new Mesh(new PlaneGeometry(30, 2));
      floor.name = 'floor';
      floor.rotation.x = -Math.PI / 2;
      floor.position.set(0, 0, -1);
      // Shopfront wall behind the pavement at z = -2.2 (left half only, x in [-8, 0]).
      const wall = new Mesh(new BoxGeometry(8, 3, 0.2));
      wall.name = 'shopfront';
      wall.position.set(-4, 1.5, -2.2);
      // Foreground table sitting near the front edge of the pavement at (-0.5, 0.4, -0.3).
      const table = new Mesh(new BoxGeometry(0.8, 0.8, 0.6));
      table.name = 'table';
      table.position.set(-0.5, 0.4, -0.3);
      // Kerb/road strip just in front of the pavement (z in [0, 1.5]).
      const road = new Mesh(new PlaneGeometry(30, 1.5));
      road.name = 'road';
      road.rotation.x = -Math.PI / 2;
      road.position.set(0, -0.1, 0.75);
      // Distant city backdrop 45m behind the street (right side).
      const city = new Mesh(new BoxGeometry(80, 20, 1));
      city.name = 'city_backdrop';
      city.position.set(20, 8, -45);
      scene.add(camera, floor, wall, table, road, city);
      return scene;
    }

    function streetRoom(): Promise<Room> {
      return Room.build(
        {
          room: 'high-street',
          model: 'scene/high-street',
          units: 'metres',
          walkable: [
            { x: -14, y: -1.8 },
            { x: 14, y: -1.8 },
            { x: 14, y: 0 },
            { x: -14, y: 0 },
          ],
          entities: [],
          player: { model: 'character/protagonist', at: { x: 0, y: -1 }, visible: true },
        } as SceneView,
        fakeModels({ 'scene/high-street': streetScene }),
      );
    }

    it('returns the exact point when clicking directly on the floor', async () => {
      const r = await streetRoom();
      const click = toScene(r, new Vector3(1.5, 0, -1.0));
      const picked = r.floorNear(click)!;
      expect(picked.x).toBeCloseTo(1.5, 1);
      expect(picked.y).toBeCloseTo(-1.0, 1);
    });

    it('projects a click on a shopfront wall down to the ground in front of it', async () => {
      const r = await streetRoom();
      const click = toScene(r, new Vector3(-2.5, 1.6, -2.1));
      expect(r.floorAt(click)).toBeNull();
      const picked = r.floorNear(click)!;
      expect(picked.x).toBeCloseTo(-2.5, 1);
      expect(picked.y).toBeCloseTo(-2.1, 1);
    });

    it('resolves a click on foreground furniture to the furniture instead of the floor behind it', async () => {
      const r = await streetRoom();
      const click = toScene(r, new Vector3(-0.5, 0.65, 0.0));
      const picked = r.floorNear(click)!;
      expect(picked.x).toBeCloseTo(-0.5, 1);
      expect(picked.y).toBeGreaterThan(-0.7);
    });

    it('resolves a click on the road in front of the pavement to the ground right below it', async () => {
      const r = await streetRoom();
      const click = toScene(r, new Vector3(1.2, -0.1, 0.5));
      expect(r.floorAt(click)).toBeNull();
      const picked = r.floorNear(click)!;
      expect(picked.x).toBeCloseTo(1.2, 1);
      expect(picked.y).toBeCloseTo(0.5, 1);
    });

    it('falls back to the closest visible walkable point when clicking sky or a distant backdrop', async () => {
      const r = await streetRoom();
      // Right-hand upper sky / distant city_backdrop at z = -45m.
      const skyClick = { x: 1000, y: 120 };
      expect(r.floorAt(skyClick)).toBeNull();
      const picked = r.floorNear(skyClick)!;
      // Directly underneath sx = 1000 on the visible back edge of the sidewalk (not x = +14m at the far end!).
      expect(picked.y).toBeCloseTo(-1.8, 1);
      expect(picked.x).toBeGreaterThan(1.5);
      expect(picked.x).toBeLessThan(4.5);
      const projected = toScene(r, new Vector3(picked.x, 0, picked.y));
      expect(projected.x).toBeCloseTo(skyClick.x, -1);
    });
  });
});

/** Where a point of the world is drawn in the room's view, in scene pixels. */
function toScene(r: Room, world: Vector3): { x: number; y: number } {
  const view = (r as unknown as { view: PerspectiveCamera }).view;
  const ndc = world.clone().project(view);
  return { x: ((ndc.x + 1) / 2) * 1280, y: ((1 - ndc.y) / 2) * 640 };
}
