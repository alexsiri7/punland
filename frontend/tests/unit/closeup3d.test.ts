import {
  BoxGeometry,
  Group,
  InstancedMesh,
  MathUtils,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  Object3D,
  PerspectiveCamera,
  PlaneGeometry,
  Quaternion,
  Raycaster,
  Vector2,
  Vector3,
} from "three";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ModelId } from "../../src/domain";
import type { SceneView } from "../../src/presentation/renderer";
import type { Models } from "../../src/presentation/three3d/models";
import {
  CUT_MS,
  DRIFT_MS,
  Room,
  SWAY,
} from "../../src/presentation/three3d/room";
import { SCENE_HEIGHT, SCENE_WIDTH } from "../../src/presentation/theme";

// Close-up in 3D (dialogue spec): the view goes behind the player's head, at the character's face,
// the two turned to each other; floor points still go by the room's own camera.

function sceneModel(): Group {
  const scene = new Group();
  const camera = new PerspectiveCamera(30);
  camera.name = "cam_main";
  camera.position.set(0, 1.5, 8);
  camera.lookAt(0, 0.8, 0);
  const floor = new Mesh(new PlaneGeometry(20, 20));
  floor.name = "floor";
  floor.rotation.x = -Math.PI / 2;
  scene.add(camera, floor);
  return scene;
}

function character(): Group {
  const body = new Group();
  const mesh = new Mesh(new BoxGeometry(0.4, 1, 0.3));
  mesh.position.y = 0.5;
  const head = new Object3D();
  head.name = "anchor_head";
  head.position.y = 1;
  body.add(mesh, head);
  return body;
}

/** A character with eyes: a mesh in the `eyes` material, under the top of its head. */
function eyed(): Group {
  const body = character();
  const eyes = new Mesh(
    new BoxGeometry(0.2, 0.05, 0.05),
    new MeshBasicMaterial({ name: "eyes" }),
  );
  eyes.name = "eyes";
  eyes.position.set(0, 0.85, 0.15);
  body.add(eyes);
  return body;
}

const fakeModels = (models: Record<string, () => Group>) =>
  ({
    instance: async (id: ModelId) => models[id]?.() ?? null,
  }) as unknown as Models;

function room(): Promise<Room> {
  return Room.build(
    {
      room: "street",
      model: "scene/street",
      units: "scene",
      entities: [
        {
          hotspot: "cop",
          model: "character/cop",
          at: { x: 900, y: 560 },
          visible: true,
        },
      ],
      player: {
        model: "character/protagonist",
        at: { x: 400, y: 560 },
        visible: true,
      },
    } as SceneView,
    fakeModels({
      "scene/street": sceneModel,
      "character/protagonist": character,
      "character/cop": character,
    }),
  );
}

describe("the 3D renderer, close-up", () => {
  it("frames the character from behind the player, the two face to face", async () => {
    const r = await room();
    const playerAt = r.anchor("player", "head")!;
    r.setCloseUp("cop");
    r.animate(CUT_MS);
    const cop = r.anchor("cop", "head")!;
    expect(cop.x).toBeGreaterThan(0);
    expect(cop.x).toBeLessThan(SCENE_WIDTH);
    // The faces are in the upper part of the scene, over the conversation panel.
    expect(cop.y).toBeGreaterThan(0);
    expect(cop.y).toBeLessThan(SCENE_HEIGHT * 0.6);
    // The view is behind the player: their head is nearer the camera than the cop's.
    const camera = r.view.getWorldPosition(new Vector3());
    const heads = r.scene.children.filter((o) =>
      o.getObjectByName("anchor_head"),
    );
    const [near, far] = heads.map((o) =>
      o
        .getObjectByName("anchor_head")!
        .getWorldPosition(new Vector3())
        .distanceTo(camera),
    );
    expect(near).toBeLessThan(far!);
    // Turned to each other: the player towards +x, the cop towards -x.
    expect(heads[0]!.rotation.y).toBeCloseTo(Math.PI / 2, 1);
    expect(heads[1]!.rotation.y).toBeCloseTo(-Math.PI / 2, 1);
    expect(r.anchor("player", "head")).not.toEqual(playerAt);
  });

  it("frames the two on the rule of thirds, the character on the upper third line clear of the panel", async () => {
    // Owner (2026-12-08): the camera angles in chats use the rule of thirds.
    for (const [player, cop] of [
      [400, 900],
      [900, 400],
    ] as const) {
      const r = await Room.build(
        {
          room: "street",
          model: "scene/street",
          units: "scene",
          entities: [
            {
              hotspot: "cop",
              model: "character/cop",
              at: { x: cop, y: 560 },
              visible: true,
            },
          ],
          player: {
            model: "character/protagonist",
            at: { x: player, y: 560 },
            visible: true,
          },
        } as SceneView,
        fakeModels({
          "scene/street": sceneModel,
          "character/protagonist": character,
          "character/cop": eyed,
        }),
      );
      r.setCloseUp("cop");
      r.animate(CUT_MS);
      const third = SCENE_WIDTH / 3;
      const them = r.anchor("cop", "head")!.x;
      const me = r.anchor("player", "head")!.x;
      // The character on the third line on its own side, the player's head on the other side,
      // towards the other third line but never out of the frame.
      expect(Math.abs(them - (cop > player ? 2 * third : third))).toBeLessThan(
        SCENE_WIDTH * 0.02,
      );
      if (cop > player) expect(me).toBeLessThan(SCENE_WIDTH / 2);
      else expect(me).toBeGreaterThan(SCENE_WIDTH / 2);
      // Both heads in the frame, with room over each for a line of speech (owner, 2026-12-09:
      // "too zoomed in, so you can't see both heads and the chat messages").
      for (const who of ["player", "cop"]) {
        const head = r.anchor(who, "head")!;
        expect(head.x).toBeGreaterThan(0.1 * SCENE_WIDTH);
        expect(head.x).toBeLessThan(0.9 * SCENE_WIDTH);
        expect(head.y).toBeGreaterThanOrEqual(0.16 * SCENE_HEIGHT - 1);
      }
      // Its eyes on the upper third line: the conversation drawer is at the side, so the whole
      // height of the scene is clear.
      const eyes = r.scene
        .getObjectByName("eyes")!
        .getWorldPosition(new Vector3())
        .project(r.view);
      const y = ((1 - eyes.y) / 2) * SCENE_HEIGHT;
      expect(Math.abs(y - SCENE_HEIGHT / 3)).toBeLessThan(SCENE_HEIGHT * 0.02);
    }
  });

  it("sways only a little with the characters as they move about, and slowly", async () => {
    /** The view once the cop has moved 0.5 m, before the close-up or `after` ms into it, in `steps` frames. */
    const moved = async (before: boolean, after = 0, steps = 1) => {
      const r = await room();
      const cop = r.scene.children.filter((o) =>
        o.getObjectByName("anchor_head"),
      )[1]!;
      if (before) cop.position.x += 0.5;
      r.setCloseUp("cop");
      r.animate(CUT_MS);
      if (!before) {
        cop.position.x += 0.5;
        for (let i = 0; i < steps; i++) r.animate(after / steps);
      }
      return r.view.getWorldPosition(new Vector3());
    };
    const still = await (async () => {
      const r = await room();
      r.setCloseUp("cop");
      r.animate(CUT_MS);
      return r.view.getWorldPosition(new Vector3());
    })();
    const framedThere = (await moved(true)).distanceTo(still);
    expect(framedThere).toBeGreaterThan(0.01);
    // Settled, it has swayed SWAY of the way.
    expect(
      (await moved(false, 20 * DRIFT_MS, 200)).distanceTo(still),
    ).toBeCloseTo(SWAY * framedThere, 2);
    // A frame later it has hardly moved: it drifts there over DRIFT_MS, not at once.
    const aFrame = (await moved(false, 16)).distanceTo(still);
    expect(aFrame).toBeGreaterThan(0);
    expect(aFrame).toBeLessThan(0.02 * SWAY * framedThere);
    // The same drift in a second whatever the frame rate.
    const at60 = (await moved(false, 1000, 60)).distanceTo(still);
    const at15 = (await moved(false, 1000, 15)).distanceTo(still);
    expect(at60).toBeCloseTo(
      (1 - Math.exp(-1000 / DRIFT_MS)) * SWAY * framedThere,
      2,
    );
    expect(at15).toBeCloseTo(at60, 3);
  });

  it("holds the shot while the character looks round at another, and turns it back after", async () => {
    const r = await Room.build(
      {
        room: "street",
        model: "scene/street",
        units: "scene",
        entities: [
          { hotspot: "cop", model: "character/cop", at: { x: 900, y: 560 }, visible: true },
          { hotspot: "husk", model: "character/cop", at: { x: 1150, y: 540 }, visible: true },
        ],
        player: { model: "character/protagonist", at: { x: 400, y: 560 }, visible: true },
      } as SceneView,
      fakeModels({ "scene/street": sceneModel, "character/protagonist": character, "character/cop": character }),
    );
    const [, cop, husk] = r.scene.children.filter((o) => o.getObjectByName("anchor_head"));
    /** How far the cop is turned from facing straight at `other`, in radians. */
    const off = (other: Object3D) => {
      const way = Math.atan2(other.position.x - cop!.position.x, other.position.z - cop!.position.z) - cop!.rotation.y;
      return Math.abs(Math.atan2(Math.sin(way), Math.cos(way)));
    };
    const player = r.scene.children.filter((o) => o.getObjectByName("anchor_head"))[0]!;
    r.setCloseUp("cop");
    r.animate(CUT_MS);
    r.animate(1000);
    expect(off(player)).toBeLessThan(0.1);
    const camera = r.view.getWorldPosition(new Vector3());
    r.lookRound("cop", "husk");
    for (let i = 0; i < 20; i++) r.animate(50);
    expect(off(husk!)).toBeLessThan(0.1);
    expect(r.view.getWorldPosition(new Vector3()).distanceTo(camera)).toBeLessThan(0.05);
    r.lookRound("cop", null);
    r.face("cop", "player");
    for (let i = 0; i < 20; i++) r.animate(50);
    expect(off(player)).toBeLessThan(0.1);
  });

  it("zooms in on a hotspot, centred and larger, over the close-up, and back out", async () => {
    const r = await room();
    const before = r.hotspotBounds("cop")!;
    r.setCloseUp("cop");
    r.setZoom("cop");
    r.animate(CUT_MS);
    expect(r.zoomed).toBe(true);
    const near = r.hotspotBounds("cop")!;
    expect(near.height).toBeGreaterThan(before.height * 1.5);
    expect(near.height).toBeLessThan(SCENE_HEIGHT);
    expect(Math.abs(near.x + near.width / 2 - SCENE_WIDTH / 2)).toBeLessThan(
      SCENE_WIDTH * 0.1,
    );
    r.setCloseUp(null);
    r.setZoom(null);
    r.animate(CUT_MS);
    expect(r.zoomed).toBe(false);
    // Back in the room's view: as large as before (the close-up has turned him, so within 5%).
    const after = r.hotspotBounds("cop")!;
    expect(Math.abs(after.height / before.height - 1)).toBeLessThan(0.05);
  });

  describe("on a thing someone may stand in front of", () => {
    // Playtest report 2026-12-26: rubbing the notepad in Bark's flat with the pencil zoomed in on the cat's back.
    const NOTEPAD = new Vector3(0, 0.75, 0);
    // The time that choosing the way round takes is held back from the move: none here, however slow the machine.
    let choosing = 0;
    beforeEach(() => {
      let now = (choosing = 0);
      vi.spyOn(performance, "now").mockImplementation(() => (now += choosing));
    });
    afterEach(() => vi.restoreAllMocks());
    /** A notepad on a table, the player at `player` on the floor, with a wall `wall` metres to the right and the cop, of `shape`, at `cop` if given. */
    async function table(
      player: { x: number; z: number },
      wall?: number,
      cop?: { x: number; z: number },
      shape = character,
    ) {
      const r = await Room.build(
        {
          room: "flat",
          model: "scene/flat",
          units: "metres",
          entities: [
            { hotspot: "notepad", node: "notepad", visible: true },
            ...(cop
              ? [{ hotspot: "cop", model: "character/cop", at: { x: cop.x, y: cop.z }, visible: true }]
              : []),
          ],
          player: { model: "character/protagonist", at: { x: player.x, y: player.z }, visible: true },
        } as unknown as SceneView,
        fakeModels({
          "scene/flat": () => {
            const scene = sceneModel();
            const top = new Mesh(new BoxGeometry(1.2, 0.04, 0.6));
            top.position.set(0, 0.72, 0);
            const hit = new Group();
            hit.name = "hit_notepad";
            const pad = new Mesh(new BoxGeometry(0.2, 0.02, 0.25));
            pad.position.copy(NOTEPAD);
            hit.add(pad);
            scene.add(top, hit);
            if (wall !== undefined) {
              const side = new Mesh(new BoxGeometry(0.1, 3, 6));
              side.position.set(wall, 1.5, 0);
              scene.add(side);
            }
            return scene;
          },
          "character/protagonist": character,
          "character/cop": shape,
        }),
      );
      r.setZoom("notepad");
      r.animate(CUT_MS);
      return r;
    }
    /** What the middle of the view meets first. */
    const seen = (r: Room) => {
      r.scene.updateMatrixWorld(true);
      const ray = new Raycaster();
      ray.setFromCamera(new Vector2(0, 0), r.view);
      return ray.intersectObjects(r.scene.children, true)[0]!.object.parent!.name;
    };

    it("looks the way the room's camera does when nobody is in the way", async () => {
      const r = await table({ x: 2, z: 1 });
      expect(seen(r)).toBe("hit_notepad");
      expect(r.view.position.x).toBeCloseTo(NOTEPAD.x, 2);
    });

    it("goes round the player when they are in the way, and holds still there", async () => {
      const r = await table({ x: 0, z: 0.3 });
      expect(seen(r)).toBe("hit_notepad");
      expect(Math.abs(r.view.position.x)).toBeGreaterThan(0.05);
      const at = r.view.position.clone();
      r.animate(CUT_MS);
      expect(r.view.position.distanceTo(at)).toBeLessThan(1e-3);
    });

    it("swings round him on the way in, and back the same way", async () => {
      const r = await table({ x: 0, z: 0.3 });
      /** How far round the notepad the view is from the room's camera, in degrees. */
      const round = () =>
        MathUtils.radToDeg(Math.atan2(Math.abs(r.view.position.x), r.view.position.z));
      const there = round();
      r.setZoom(null);
      r.animate(CUT_MS / 2);
      const out = r.view.position.clone();
      expect(round()).toBeGreaterThan(there * 0.6);
      r.animate(CUT_MS);
      expect(round()).toBeLessThan(1);
      r.setZoom("notepad");
      r.animate(CUT_MS / 2);
      expect(round()).toBeGreaterThan(there * 0.6);
      expect(r.view.position.distanceTo(out)).toBeLessThan(0.3);
    });

    it("plays the whole move, however long choosing the way took", async () => {
      const r = await table({ x: 0, z: 0.3 });
      r.setZoom(null);
      r.animate(CUT_MS);
      const from = r.view.position.clone();
      choosing = 500;
      r.setZoom("notepad");
      // The first frame after comes that much later.
      r.animate(500);
      expect(r.view.position.distanceTo(from)).toBeLessThan(1e-3);
    });

    it("holds still as he moves", async () => {
      const r = await table({ x: 0, z: 0.3 });
      r.animate(CUT_MS);
      const at = r.view.position.clone();
      r.placePlayer({ x: 2, y: 1 });
      r.animate(10 * DRIFT_MS);
      expect(r.view.position.distanceTo(at)).toBeLessThan(1e-2);
    });

    it("goes round a character too", async () => {
      const r = await table({ x: 3, z: 1 }, undefined, { x: 0, z: 0.3 });
      expect(seen(r)).toBe("hit_notepad");
      expect(Math.abs(r.view.position.x)).toBeGreaterThan(0.05);
    });

    it("sees a thing that lies flat from well above", async () => {
      const r = await table({ x: 0, z: 0.3 });
      const way = r.view.position.clone().sub(NOTEPAD);
      expect(MathUtils.radToDeg(Math.asin(way.y / way.length()))).toBeGreaterThan(35);
    });

    it("goes round someone who stands beside the way but reaches into it", async () => {
      const wide = () => {
        const body = character();
        const arm = new Mesh(new BoxGeometry(0.7, 1, 0.1));
        arm.position.set(-0.4, 0.5, 0);
        body.add(arm);
        return body;
      };
      const r = await table({ x: 3, z: 1 }, undefined, { x: 0.55, z: 0.3 }, wide);
      expect(seen(r)).toBe("hit_notepad");
      expect(Math.abs(r.view.position.x)).toBeGreaterThan(0.05);
    });

    it("goes round a character of many triangles, whichever of them are in the way", async () => {
      const detailed = () => {
        const body = new Group();
        // A finely made thing at his side comes first, then the body that hides the notepad.
        const flower = new Mesh(new BoxGeometry(0.1, 0.1, 0.1, 4, 4, 4));
        flower.position.set(0.35, 0.8, 0);
        body.add(flower, ...character().children);
        return body;
      };
      const r = await table({ x: 3, z: 1 }, undefined, { x: 0, z: 0.3 }, detailed);
      expect(seen(r)).toBe("hit_notepad");
      expect(Math.abs(r.view.position.x)).toBeGreaterThan(0.05);
    });

    it("leaves a zoom on a character as it is, whoever stands in front", async () => {
      const looks = async (player: { x: number; z: number }) => {
        const r = await table(player, undefined, { x: 0, z: -1 });
        r.setZoom("cop");
        r.animate(CUT_MS);
        return r.view.position.clone();
      };
      const clear = await looks({ x: 3, z: 1 });
      expect((await looks({ x: 0, z: 0 })).distanceTo(clear)).toBeLessThan(1e-2);
    });

    it("goes round the side with no wall", async () => {
      const open = await table({ x: 0, z: 0.3 });
      expect(open.view.position.x).toBeGreaterThan(0);
      const walled = await table({ x: 0, z: 0.3 }, 0.12);
      expect(seen(walled)).toBe("hit_notepad");
      expect(walled.view.position.x).toBeLessThan(0);
    });
  });

  it("keeps floor points where the room camera puts them, and goes back to it", async () => {
    const r = await room();
    const before = r.anchor("player", "head")!;
    r.setCloseUp("cop");
    r.animate(CUT_MS);
    r.placePlayer({ x: 500, y: 560 });
    r.setCloseUp(null);
    r.animate(CUT_MS);
    const after = r.anchor("player", "head")!;
    expect(after.x).toBeGreaterThan(before.x);
    expect(after.y).toBeCloseTo(before.y, 0);
    expect(r.closeUp).toBe(false);
  });

  it("picks what the close-up draws: the character, and floor points as the room camera sees them", async () => {
    const r = await room();
    r.setCloseUp("cop");
    r.animate(CUT_MS);
    const cop = r.hotspotBounds("cop")!;
    expect(
      r.hotspotAt({ x: cop.x + cop.width / 2, y: cop.y + cop.height / 2 }),
    ).toBe("cop");
    // The floor drawn at the frame's foot under the player's head, a close-up framed from the
    // chest up, is between the player and the cop, where the view looks.
    const head = r.anchor("player", "head")!;
    const below = r.floorAt({ x: head.x, y: SCENE_HEIGHT - 2 });
    expect(below).not.toBeNull();
    expect(below!.x).toBeGreaterThan(400);
    expect(below!.x).toBeLessThan(900);
  });
});

describe("the 3D renderer, close-up beside the conversation drawer", () => {
  it("frames both faces in the part of the frame the drawer leaves clear on the right", async () => {
    const r = await room();
    const aside = 0.42;
    r.setAside(aside);
    r.setCloseUp("cop");
    r.animate(CUT_MS);
    for (const who of ["player", "cop"]) {
      const head = r.anchor(who, "head")!;
      expect(head.x).toBeGreaterThan(0);
      expect(head.x).toBeLessThan((1 - aside) * SCENE_WIDTH);
      expect(head.y).toBeGreaterThan(0);
      expect(head.y).toBeLessThan(SCENE_HEIGHT);
    }
  });

  it("stands the camera where it would without the drawer, and aims it for the part left clear", async () => {
    const shot = async (aside: number) => {
      const r = await room();
      r.setAside(aside);
      r.setCloseUp("cop");
      r.animate(CUT_MS);
      return {
        at: r.view.getWorldPosition(new Vector3()),
        facing: r.view.getWorldQuaternion(new Quaternion()),
      };
    };
    const [clear, beside] = [await shot(0), await shot(0.42)];
    expect(beside.at.distanceTo(clear.at)).toBeLessThan(1e-9);
  });

  it("goes back to the full frame out of the close-up", async () => {
    const r = await room();
    r.setAside(0.42);
    r.setCloseUp("cop");
    r.animate(CUT_MS);
    r.setCloseUp(null);
    r.animate(CUT_MS);
    expect(r.view.view === null || r.view.view.enabled === false).toBe(true);
  });
});

describe("the 3D renderer, close-up on a phone", () => {
  it("frames both faces in the band the phone's conversation panel leaves clear at the top", async () => {
    const r = await room();
    const band = 0.4;
    r.setBand(band);
    r.setCloseUp("cop");
    r.animate(CUT_MS);
    for (const who of ["player", "cop"]) {
      const head = r.anchor(who, "head")!;
      expect(head.x).toBeGreaterThan(0);
      expect(head.x).toBeLessThan(SCENE_WIDTH);
      expect(head.y).toBeGreaterThan(0);
      // Above the panel, with room for the face under the head's top.
      expect(head.y).toBeLessThan(band * SCENE_HEIGHT * 0.7);
    }
    // From the side, not from behind the player: the two are about as far from the camera.
    const camera = r.view.getWorldPosition(new Vector3());
    const heads = r.scene.children.filter((o) =>
      o.getObjectByName("anchor_head"),
    );
    const [near, far] = heads.map((o) =>
      o
        .getObjectByName("anchor_head")!
        .getWorldPosition(new Vector3())
        .distanceTo(camera),
    );
    expect(Math.abs(near! - far!) / far!).toBeLessThan(0.15);
    // Each turned from the other part way to the camera, so both faces show (the camera is on +z).
    const forward = (o: Object3D) =>
      new Vector3(Math.sin(o.rotation.y), 0, Math.cos(o.rotation.y));
    expect(forward(heads[0]!).x).toBeGreaterThan(0);
    expect(forward(heads[0]!).z).toBeGreaterThan(0.3);
    expect(forward(heads[1]!).x).toBeLessThan(0);
    expect(forward(heads[1]!).z).toBeGreaterThan(0.3);
  });

  it("keeps the desktop close-up as it was with the whole frame clear", async () => {
    const shotWith = async (band?: number) => {
      const r = await room();
      if (band !== undefined) r.setBand(band);
      r.setCloseUp("cop");
      r.animate(CUT_MS);
      return r.view.getWorldPosition(new Vector3());
    };
    expect((await shotWith(1)).distanceTo(await shotWith())).toBeLessThan(1e-9);
  });
});

describe("the 3D renderer, close-up in a tight room", () => {
  /** The street with things standing in it, the player and the cop face to face along x; the camera's spot. */
  const among = async (...things: (() => Mesh)[]) => {
    const r = await Room.build(
      {
        room: "street",
        model: "scene/street",
        units: "metres",
        entities: [
          { hotspot: "cop", model: "character/cop", at: { x: 1, y: 0 }, visible: true },
        ],
        player: { model: "character/protagonist", at: { x: 0, y: 0 }, visible: true },
      } as SceneView,
      fakeModels({
        "scene/street": () => {
          const scene = sceneModel();
          for (const thing of things) scene.add(thing());
          return scene;
        },
        "character/protagonist": character,
        "character/cop": eyed,
      }),
    );
    r.setCloseUp("cop");
    r.animate(CUT_MS);
    return { r, camera: r.view.getWorldPosition(new Vector3()) };
  };
  const box = (size: [number, number, number], at: [number, number, number]) => () => {
    const mesh = new Mesh(new BoxGeometry(...size));
    mesh.position.set(...at);
    return mesh;
  };
  /** A wall behind the player, drawn from the room's side only, as a room's walls are. */
  const wall = (x: number) => () => {
    const mesh = new Mesh(new PlaneGeometry(20, 6));
    mesh.position.set(x, 1, 0);
    mesh.rotation.y = Math.PI / 2;
    return mesh;
  };
  const inFrame = (r: Room) => {
    for (const who of ["player", "cop"]) {
      const head = r.anchor(who, "head")!;
      expect(head.x).toBeGreaterThan(0);
      expect(head.x).toBeLessThan(SCENE_WIDTH);
      expect(head.y).toBeGreaterThan(0);
      expect(head.y).toBeLessThan(SCENE_HEIGHT);
    }
  };

  it("stays on the room's side of a wall behind the player", async () => {
    // Playtest (2026-12-22): "sometimes the camera goes through walls".
    const open = await among();
    expect(open.camera.x).toBeLessThan(-1);
    for (const x of [-1, -0.6, -0.4]) {
      const { r, camera } = await among(wall(x));
      expect(camera.x).toBeGreaterThan(x);
      inFrame(r);
    }
  });

  it("keeps the usual shot where nothing is in its way", async () => {
    const open = await among();
    const roomy = await among(wall(-4));
    expect(roomy.camera.distanceTo(open.camera)).toBeLessThan(1e-9);
  });

  it("stands elsewhere where a thing beside the camera would cover part of the frame", async () => {
    const open = await among();
    // Between the camera and the two, off the line to either face: over the frame's side.
    const side = Math.sign(open.camera.z);
    const { r, camera } = await among(box([0.4, 3, 0.3], [-0.7, 1, side * 0.05]));
    expect(camera.distanceTo(open.camera)).toBeGreaterThan(0.1);
    inFrame(r);
  });

  it("keeps the camera off what is beside it, as it sways with the two", async () => {
    // Playtest (2026-12-27): "sometimes the camera goes through characters or walls".
    const open = await among();
    const side = Math.sign(open.camera.z);
    // A post just past the usual spot, out of the frame.
    const post = open.camera.z + side * 0.25;
    const { r, camera } = await among(box([0.2, 4, 0.2], [open.camera.x, 1, post]));
    expect(Math.hypot(Math.abs(camera.x - open.camera.x), Math.abs(camera.z - post))).toBeGreaterThan(0.3);
    inFrame(r);
  });

  it("looks over what stands between the two everywhere at eye height", async () => {
    // Something wide just before the character's face, no higher than the eyes need.
    const { r, camera } = await among(box([0.1, 1.1, 6], [0.5, 0.55, 0]));
    expect(camera.y).toBeGreaterThan(1.2);
    inFrame(r);
  });

  it("cuts to where the face shows once somebody has stopped in front of it, not as they pass", async () => {
    const r = await Room.build(
      {
        room: "street",
        model: "scene/street",
        units: "metres",
        entities: [
          { hotspot: "cop", model: "character/cop", at: { x: 1, y: 0 }, visible: true },
          { hotspot: "goat", model: "character/goat", at: { x: 5, y: 5 }, visible: true },
        ],
        player: { model: "character/protagonist", at: { x: 0, y: 0 }, visible: true },
      } as SceneView,
      fakeModels({
        "scene/street": sceneModel,
        "character/protagonist": character,
        "character/cop": eyed,
        "character/goat": character,
      }),
    );
    r.setCloseUp("cop");
    r.animate(100);
    const eye = r.view.getWorldPosition(new Vector3());
    const goat = (r as unknown as { entities: Map<string, Object3D> }).entities.get("goat")!;
    const between = new Vector3(1, 0, 0).lerp(eye.clone().setY(0), 0.35);
    goat.position.copy(between);
    for (let t = 0; t < 600; t += 100) r.animate(100);
    expect(r.view.getWorldPosition(new Vector3()).distanceTo(eye)).toBeLessThan(0.05);
    for (let t = 0; t < 2000; t += 100) r.animate(100);
    expect(r.view.getWorldPosition(new Vector3()).distanceTo(eye)).toBeGreaterThan(0.2);
  });

  it("doesn't draw whoever comes between the camera and the player, until they have gone by", async () => {
    // Blind run (2026-12-28): the waitress on her round filled a third of the frame of a chat.
    const r = await Room.build(
      {
        room: "street",
        model: "scene/street",
        units: "metres",
        entities: [
          { hotspot: "cop", model: "character/cop", at: { x: 1, y: 0 }, visible: true },
          { hotspot: "goat", model: "character/goat", at: { x: 5, y: 5 }, visible: true },
        ],
        player: { model: "character/protagonist", at: { x: 0, y: 0 }, visible: true },
      } as SceneView,
      fakeModels({
        "scene/street": sceneModel,
        "character/protagonist": character,
        "character/cop": eyed,
        "character/goat": character,
      }),
    );
    const entities = (r as unknown as { entities: Map<string, Object3D> }).entities;
    const goat = entities.get("goat")!;
    const drawn = () => {
      let seen = { goat: false, cop: false };
      r.withClearLens(() => (seen = { goat: goat.visible, cop: entities.get("cop")!.visible }));
      return seen;
    };
    r.setCloseUp("cop");
    r.animate(100);
    expect(drawn()).toEqual({ goat: true, cop: true });
    const eye = r.view.getWorldPosition(new Vector3());
    goat.position.copy(eye.clone().setY(0).lerp(new Vector3(0, 0, 0), 0.4));
    r.animate(300);
    expect(drawn()).toEqual({ goat: false, cop: true });
    // Only the drawing leaves them out: they are in the room all along.
    expect(goat.visible).toBe(true);
    goat.position.set(5, 0, 5);
    r.animate(300);
    expect(drawn()).toEqual({ goat: true, cop: true });
    goat.position.copy(eye.clone().setY(0).lerp(new Vector3(0, 0, 0), 0.4));
    r.animate(300);
    r.setCloseUp(null);
    r.animate(100);
    expect(drawn()).toEqual({ goat: true, cop: true });
    // Walking through the two themselves, off to the camera's side of neither: out until they are past.
    r.setCloseUp("cop");
    goat.position.set(3, 0, 0);
    for (let k = 0; k < 6; k++) r.animate(100);
    expect(drawn()).toEqual({ goat: true, cop: true });
    for (let x = 3; x > 1.2; x -= 0.1) {
      goat.position.set(x, 0, 0);
      r.animate(100);
    }
    expect(drawn()).toEqual({ goat: false, cop: true });
    for (let x = 1.2; x < 3; x += 0.1) {
      goat.position.set(x, 0, 0);
      r.animate(100);
    }
    expect(drawn()).toEqual({ goat: true, cop: true });
  });
});

describe("the 3D renderer, a crowd", () => {
  it("draws no fan where a character stands", async () => {
    const r = await Room.build(
      {
        room: "street",
        model: "scene/street",
        units: "metres",
        entities: [{ hotspot: "cop", model: "character/cop", at: { x: 1, y: 0 }, visible: true }],
        player: { model: "character/protagonist", at: { x: 0, y: 0 }, visible: true },
      } as SceneView,
      fakeModels({
        "scene/street": () => {
          const scene = sceneModel();
          const fans = new InstancedMesh(new BoxGeometry(0.3, 1, 0.3), new MeshBasicMaterial(), 2);
          fans.name = "fan-kind-0";
          fans.setMatrixAt(0, new Matrix4().makeTranslation(1.1, 0.5, 0));
          fans.setMatrixAt(1, new Matrix4().makeTranslation(2.5, 0.5, 0));
          scene.add(fans);
          return scene;
        },
        "character/protagonist": character,
        "character/cop": eyed,
      }),
    );
    const size = (n: number) => {
      let fans: InstancedMesh | null = null;
      r.scene.traverse((o) => {
        if (o instanceof InstancedMesh && o.name === "fan-kind-0") fans = o;
      });
      const place = new Matrix4();
      fans!.getMatrixAt(n, place);
      return new Vector3().setFromMatrixScale(place).x;
    };
    r.animate(100);
    expect(size(0)).toBe(0);
    expect(size(1)).toBe(1);
    r.setVisible("cop", false);
    r.animate(1000);
    expect(size(0)).toBe(1);
  });
});

describe("the 3D renderer, a talk with several characters", () => {
  const trio = async () =>
    Room.build(
      {
        room: "street",
        model: "scene/street",
        units: "metres",
        entities: [
          { hotspot: "one", model: "character/one", at: { x: -0.8, z: -1 }, visible: true },
          { hotspot: "two", model: "character/two", at: { x: 0, z: -1 }, visible: true },
          { hotspot: "three", model: "character/three", at: { x: -0.7, z: -0.3 }, visible: true },
        ],
        player: { model: "character/protagonist", at: { x: -0.3, z: 0.5 }, visible: true },
      } as unknown as SceneView,
      fakeModels({
        "scene/street": sceneModel,
        "character/protagonist": character,
        "character/one": character,
        "character/two": character,
        "character/three": character,
      }),
    );
  const everyone = ["player", "one", "two", "three"];

  it("has all of them and the player in the frame, left of the drawer", async () => {
    const r = await trio();
    r.setAside(0.3);
    r.setCloseUp("one", ["one", "two", "three"]);
    r.animate(0);
    for (const who of everyone) {
      const head = r.anchor(who, "head")!;
      expect(head.x, who).toBeGreaterThan(0);
      expect(head.x, who).toBeLessThan(SCENE_WIDTH * 0.7);
      expect(head.y, who).toBeGreaterThan(0);
      expect(head.y, who).toBeLessThan(SCENE_HEIGHT);
    }
  });

  it("has nobody before another's face", async () => {
    const r = await trio();
    r.setCloseUp("one", ["one", "two", "three"]);
    r.animate(0);
    const eye = r.view.getWorldPosition(new Vector3());
    const people = r.scene.children.filter((o) => o.getObjectByName("anchor_head"));
    expect(people).toHaveLength(4);
    for (const one of people) {
      const face = one.getObjectByName("anchor_head")!.getWorldPosition(new Vector3());
      face.y -= 0.1;
      const ray = new Raycaster(eye, face.clone().sub(eye).normalize(), 0, eye.distanceTo(face) - 0.4);
      expect(ray.intersectObjects(people.filter((o) => o !== one), true)).toEqual([]);
    }
  });

  it("holds the shot, and gives the room's own view back after it", async () => {
    const r = await trio();
    r.animate(0);
    const home = r.view.position.clone();
    r.setCloseUp("one", ["one", "two", "three"]);
    r.animate(0);
    const shot = r.view.position.clone();
    expect(shot.distanceTo(home)).toBeGreaterThan(0.5);
    r.animate(1000);
    expect(r.view.position.distanceTo(shot)).toBeLessThan(1e-6);
    r.setCloseUp(null);
    r.animate(0);
    expect(r.view.position.distanceTo(home)).toBeLessThan(1e-6);
  });
});
