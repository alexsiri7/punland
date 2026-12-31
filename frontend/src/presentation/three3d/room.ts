import {
  AmbientLight,
  Box3,
  BoxGeometry,
  CircleGeometry,
  CylinderGeometry,
  DirectionalLight,
  Color,
  DoubleSide,
  Euler,
  Group,
  HemisphereLight,
  InstancedMesh,
  Line3,
  type Intersection,
  Light,
  MathUtils,
  Matrix4,
  Mesh,
  MeshBasicMaterial,
  MeshToonMaterial,
  type Object3D,
  PerspectiveCamera,
  Plane,
  Quaternion,
  Ray,
  Raycaster,
  RingGeometry,
  Scene,
  SkinnedMesh,
  Sphere,
  Triangle,
  TorusGeometry,
  Vector2,
  Vector3,
} from "three";
import {
  type Expression,
  type FloorPoint,
  type FloorUnits,
  type Lighting,
  meetingPoint,
  nearestWalkable,
  type Rect,
  type RoomCamera,
  SMOKE_CLEAR_MS,
} from "../../domain";
import type {
  AnimationName,
  PickOptions,
  RoomLight,
  ScenePoint,
  SceneView,
} from "../renderer";
import { palette, SCENE_HEIGHT, SCENE_WIDTH } from "../theme";
import { Actor } from "./actor";
import {
  aimAt,
  type CameraPose,
  type DollyShot,
  dollyPose,
  dollyShot,
  songPose,
  THIRDS,
  sweptPose,
} from "./dolly";
import { CrowdSway } from "./crowd";
import { EXPRESSION_MS, setBlink, setTalk, showFace, talkOpen } from "./face";
import { light, moodForRoom, partyLights } from "./look";
import { type Mirror, makeMirrors } from "./mirror";
import type { Models } from "./models";
import {
  isPerformanceClip,
  type PerformanceClip,
  type PerformanceSource,
  RoomParticles,
} from "./particles";
import { Smoke } from "./smoke";
import { type PageStats, SceneSigns } from "./signs";

/**
 * A mirror shot (Room.mirrorShot), in the player's heights: how far behind their face, to the side
 * and above it the camera is; how far from their reflected face toward their own it aims; its lens.
 */
const MIRROR_SHOT = {
  back: 0.85,
  side: 0.3,
  up: 0.1,
  towardHead: 0.15,
  fov: 36,
};

/** How far over the top of a model its crown is taken to be, in metres (Room.crownOf): its fur, ears and hair. */
const CROWN_OVER = 0.05;

/**
 * A close-up's over-the-shoulder shot on a desktop (Room.twoShot): how far behind and to the side
 * of the player's head the camera stands, in the player's heights (a medium shot: the owner found a
 * closer one "too zoomed in", 2026-12-09), the share of the frame's height,
 * from its top, clear of the conversation panel (all of it: the drawer lies at the scene's right,
 * not over its foot, and twoShot frames left of it), and the narrowest and widest lens, in degrees. Each head's top (Room.crownOf)
 * stays at least `headroom` under the frame's top (in normalised device coordinates, 2 is the
 * frame's height: 80 of 640 px, two lines of speech over it), and within `inside` of its middle across.
 * The player's eyes stay at least `chin` over the panel's top, so their whole head shows.
 */
const TWO_SHOT = {
  back: 1.1,
  aside: 0.8,
  clear: 1,
  fov: { min: 30, max: 60 },
  headroom: 0.25,
  inside: 0.8,
  chin: 0.35,
};

/**
 * Where else a desktop close-up's camera may stand (Room.twoShot), as shares of TWO_SHOT's distance
 * behind the player's head and to its side, each tried over both shoulders, first to last: the
 * usual shot, then nearer, then round towards the player's side, for a room too tight for it, then
 * `up` over them (in the player's heights), for someone or something that stands or sits between.
 */
const TWO_SHOT_SPOTS: readonly { back: number; aside: number; up?: number }[] = [
  { back: 1, aside: 1 },
  { back: 0.8, aside: 0.9 },
  { back: 1, aside: 0.6 },
  { back: 0.6, aside: 0.9 },
  { back: 0.6, aside: 1.3 },
  { back: 0.35, aside: 1 },
  { back: 0.35, aside: 1.5 },
  { back: 0, aside: 1.3 },
  { back: -0.3, aside: 1.7 },
  { back: 1, aside: 0.8, up: 0.4 },
  { back: 0.6, aside: 1.2, up: 0.4 },
  { back: 1, aside: 0.4, up: 0.7 },
  { back: 0, aside: 1.5, up: 0.5 },
];
/**
 * The shot of a talk with several characters (Room.groupShot): the lens, in degrees; how far round
 * from the room camera's side of them, and how far over them, the camera may stand, in degrees, and
 * what the most of each costs against a hidden face (2) or one turned right away (1); how much the
 * player's own face counts against one of theirs; how much of each one's height under the crown is
 * in the frame, and to each side of the head; how much of the clear part's width they may fill; what
 * is kept clear at its top and foot (2 is the frame's height); how near the lens may come to anyone,
 * how far one's middle is to the side of the line to another's face when it hides it and when it is
 * well clear of it, and how far one of them moves before the shot is chosen again, in metres; and what
 * it costs to have the whole frame covered by things before them.
 */
const GROUP_SHOT = {
  fov: 36,
  round: [0, 15, -15, 30, -30, 45, -45, 60, -60, 75, -75, 90, -90],
  up: [6, 14, 24, 36],
  turnCost: 0.3,
  upCost: 1.4,
  player: 0.5,
  shows: 0.6,
  wide: 0.18,
  inside: 0.94,
  margin: 0.08,
  off: 0.6,
  apart: { hides: 0.2, clear: 0.38 },
  coverCost: 4,
  moved: 0.25,
};
/** The most of a close-up's clear part that things nearer than the player's head may cover. */
const COVERED = 0.05;
/** How much of it someone who stops there later may cover before the close-up is chosen again (watchFace). */
const VIEW_LOST = 0.12;
/**
 * Where a zoom's camera may stand when the player or a character is in the way of what it is on
 * (Room.wayRound): how far round it from the room's camera, to either side, and how high over it
 * at least, in degrees. A thing that lies flat (a notepad on a table) is seen from well above, one
 * that stands (a fridge) from the room camera's own height or a little over.
 */
const ROUND = {
  turns: [30, -30, 55, -55, 80, -80, 110, -110],
  flat: [40, 60],
  standing: [0, 30],
};
/** What a quarter turn round weighs against a clearer view: a small turn keeps the view like the room's. */
const TURN_COST = 0.1;
/** How many triangles, next to each other in a model, Room.boundsOf boxes together. */
const RUN = 32;
/** How far from the middle of a character, in metres, an arm or a tail of theirs may be. */
const ARMS_REACH = 1;
/** The most of what a zoom is on that someone may hide before its camera goes round them. */
const HIDDEN = 0.15;
/** The most of a zoom's frame that someone may cover before its camera goes round them. */
const CROWDED = 0.4;
/** How far, in metres, a close-up's camera stays off a wall behind it. */
const OFF_WALL = 0.15;
/**
 * How far, in metres, a close-up's camera is best off everything round it: it sways as the two
 * breathe and gesture, and its lens cuts into what it comes up against.
 */
const OFF_SIDE = 0.25;
/** How near, in metres, a fan of the scene's crowd may stand to a character: closer, they are in each other. */
const FAN_ROOM = 0.32;
/** How often, in ms, the crowd makes room for the characters among it. */
const CROWD_LOOK_MS = 500;
/** The points of a face, across and up from between its eyes in metres, that a close-up looks for. */
const FACE_POINTS = [
  [0, 0],
  [0.08, 0],
  [-0.08, 0],
  [0, 0.07],
  [0, -0.07],
] as const;
/** How many of FACE_POINTS hidden hide the face: a cell's bar across it doesn't. */
const FACE_HIDDEN = 3;
/** How much of a close-up's clear part someone before the player may cover before he isn't drawn (clearLens), and how little before he is again. */
const LENS = { out: 0.06, back: 0.02 };
/** How big, in metres along its longest side, something off a wall is once it is in the hand (wallHungGrip). */
const IN_HAND_M = 0.35;
/**
 * The grip of a held object without an `anchor_grip`: its own origin, unless it hangs clear of the
 * floor there, as what is put up on a wall or across a door does (police tape). That is held by its
 * middle, and small, as what was torn off it is.
 */
function wallHungGrip(object: Object3D): Matrix4 {
  const box = new Box3().setFromObject(object);
  if (box.isEmpty() || box.min.y < 0.15) return new Matrix4();
  const size = box.getSize(new Vector3());
  const times = Math.max(1, Math.max(size.x, size.y, size.z) / IN_HAND_M);
  return new Matrix4().compose(box.getCenter(new Vector3()), new Quaternion(), new Vector3(times, times, times));
}
/** How near one of the two in a close-up, in metres, someone walking by isn't drawn (clearLens), and how far off they are again. */
const ELBOW = { out: 0.55, back: 0.75 };
/** From what ground speed, in m/s, someone is walking by and not shifting where they stand. */
const STROLLING_MPS = 0.15;
/** How often, in ms, a close-up looks whether someone has come between (Room.watchFace). */
const FACE_LOOK_MS = 250;
/** How long, in ms, the face may be hidden before the close-up cuts to another spot: longer than someone walking past. */
const FACE_LOST_MS = 1000;
/** The rays across and down a close-up's clear part that `Room.covered` casts. */
const COVER_RAYS = { across: 10, down: 8 };
/** How far, in metres, either of the two moves before a close-up nothing was clear for is chosen again. */
const RESTAGED = 0.05;

/** The prefix of a scene's pick-only proxies, parts of a `hit_<node>` that are picked but never drawn. */
export const PROXY = "proxy_";

/** How many rays `hotspotNear` casts round each ring about a point a finger touched. */
const RAYS = 12;

/** How far under the floor, in metres, a part must be for the floor to hide it from a click. */
const UNDER_FLOOR = 0.05;

/**
 * A close-up on a phone (Room.setBand), where the conversation panel covers the frame's foot: how
 * far the two turn from each other to the camera ("cheating out", in radians), how much of each
 * one's height under their head the band above the panel shows (face and shoulders), and the widest lens.
 */
const BAND_SHOT = { cheat: 0.8, shows: 0.62, maxFov: 50 };

/** How long the view takes to go into a close-up or back to the room's own view. */
export const CUT_MS = 1200;
/**
 * How much of the characters' idle movement a held close-up follows: it sways with them a
 * little, where following their heads fully swung it far.
 */
export const SWAY = 0.2;
/**
 * How slowly a held close-up or zoom drifts after what it frames, in ms: the time constant the view
 * eases towards its moving target with, whatever the frame rate. A character's 2 s idle breath
 * then moves the view about 5x slower than following it at once did (owner: "it feels like you're
 * in a boat"), so there is movement, but it is not dizzying.
 */
export const DRIFT_MS = 1500;
/** How fast the Doomscroll belt carries its stations towards the DOOM doors at speed 1, in m/s. */
const DOOM_BELT_MPS = 0.56;
/** How far off Paws still watches the station he is inspecting go by, in metres. */
const DOOM_WATCH_M = 1.8;
/** What Paws does with his upper body alone on the Doomscroll belt, his legs walking on. */
const DOOM_GESTURES: ReadonlySet<AnimationName> = new Set<AnimationName>([
  "look",
  "point",
  "pickup",
  "use",
  "reach_mid",
  "reach_high",
  "give",
  "take",
]);
/** How far below a holder's `anchor_back` what they hold sits, in metres: at the belly, not the chest. */
export const HOLD_DROP = 0.18;
/**
 * Legacy two-handed instruments carried across the holder's front (aligned via `anchor_back`)
 * rather than in one hand (`anchor_hand_r`). New two-handed props declare this in their glb
 * with an `anchor_grip_front` node or a `two_handed` custom property (`extras`), needing no code.
 */
const FRONT_HELD = new Set([
  "guitar",
  "broken-guitar",
  "electric-guitar",
  "bass-guitar",
  "ukulele",
  "double-bass",
  "hand-drums",
]);

/**
 * The hand a character holds a prop in: `anchor_hand_r`, unless that node says its hand is taken
 * (glTF extras `busy: true`, e.g. the Song Master's baton) and the rig has an `anchor_hand_l`.
 */
export function holdingHand(holder: Object3D): Object3D | null {
  const right = holder.getObjectByName("anchor_hand_r") ?? null;
  if (!(right?.userData as { busy?: unknown } | undefined)?.busy) return right;
  return holder.getObjectByName("anchor_hand_l") ?? right;
}

function hasTwoHanded(node: Object3D | null | undefined): boolean {
  return Boolean(
    (node?.userData as { two_handed?: unknown } | undefined)?.two_handed,
  );
}

/**
 * Whether `object` is carried in front with both hands rather than in the right hand: by an
 * `anchor_grip_front` node, a `two_handed` custom property (glTF `extras`) on its grip or root
 * nodes, or the legacy instrument set.
 */
export function isFrontHeld(object: Object3D, model?: string | null): boolean {
  if (object.getObjectByName("anchor_grip_front")) return true;
  const grip = object.getObjectByName("anchor_grip");
  if (
    hasTwoHanded(grip) ||
    hasTwoHanded(object) ||
    object.children.some(hasTwoHanded)
  )
    return true;
  const shortName = model?.split("/").pop() ?? null;
  return shortName !== null && FRONT_HELD.has(shortName);
}
/** The name of a character's node for a thing they carry: `carried_<name>`, for item and object/<name>. */
const CARRIED = "carried_";
/** The name of the player's node for an item they wear: `worn_<item>`, drawn only while it is worn. */
const WORN = "worn_";

/**
 * Whether `node` is the player's `carried_<item>` or `worn_<item>` node itself, not one of its
 * parts: a glTF node of several materials loads as a group whose meshes are named after it
 * (`worn_star-shades_1`, `worn_star-shades_2`), and those parts must stay drawn under it.
 */
function isNamedNode(node: Object3D, prefix: string): boolean {
  return node.name.startsWith(prefix) && !node.parent?.name.startsWith(prefix);
}
/** The prefix of a scene's prop placement anchors: `place_<id>` (schema 1.45, #581). */
/** How much of a photo's frame (room.photoCamera) what it is of fills, the larger way. */
export const PHOTO_FILL = 0.78;
/** How much of a group photo's frame (room.groupCamera) the group fills, the larger way. */
const GROUP_FILL = 0.88;
/** The longest lens a photo uses, in degrees of view: a small thing is not blown up past this. */
const PHOTO_MIN_FOV = 6;
/** What is flatter than this, its height over its width, lies on the floor: its photo looks down on it. */
const PHOTO_FLAT = 0.12;

/** The box round what `object` draws: its shown meshes, not its pick-only `proxy_` parts; else its whole box. */
function drawnBox(object: Object3D): Box3 {
  const box = new Box3();
  const visit = (node: Object3D) => {
    if (!node.visible || node.name.startsWith(PROXY)) return;
    if ((node as Mesh).isMesh) {
      const mesh = node as Mesh;
      if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
      if (mesh.geometry.boundingBox)
        box.union(
          mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld),
        );
    }
    for (const child of node.children) visit(child);
  };
  visit(object);
  return box.isEmpty() ? new Box3().setFromObject(object) : box;
}

/** `camera` with the vertical field of view `fov`, its projection updated. */
function withFov(camera: PerspectiveCamera, fov: number): PerspectiveCamera {
  camera.fov = fov;
  camera.updateProjectionMatrix();
  return camera;
}

const PLACE_PREFIX = "place_";
/** The prefix of an object model's state variants: `state_<name>` (schema 1.45, #581). */
const STATE_PREFIX = "state_";

/** All `state_<name>` variant nodes of an object model, in node order (excluding nested ones). */
export function stateNodesOf(
  object: Object3D,
): { name: string; node: Object3D }[] {
  const found: { name: string; node: Object3D }[] = [];
  const walk = (node: Object3D) => {
    for (const child of node.children) {
      if (
        child.name.startsWith(STATE_PREFIX) &&
        child.name.length > STATE_PREFIX.length
      ) {
        found.push({
          name: child.name.slice(STATE_PREFIX.length),
          node: child,
        });
      } else {
        walk(child);
      }
    }
  };
  walk(object);
  return found;
}

/**
 * Shows exactly one `state_<name>` variant on `object` (the named one, or the first when `state`
 * is undefined) and hides the rest. Returns the shown state name, or null if the model has no
 * `state_*` nodes (or `state` was given and not found, leaving existing visibility unchanged).
 */
export function applyPropState(
  object: Object3D,
  state?: string,
): string | null {
  const variants = stateNodesOf(object);
  if (variants.length === 0) return null;
  const target =
    state === undefined ? variants[0]! : variants.find((v) => v.name === state);
  if (!target) return null;
  for (const v of variants) v.node.visible = v === target;
  return target.name;
}
/** How quickly a following camera catches up with the player, in ms: the time constant it eases with. */
export const FOLLOW_MS = 300;
/**
 * A following camera leaves the player alone while they are in the middle of the frame: within
 * this share of the half-width each side of its centre at their distance (the middle 40%).
 */
export const DEAD_ZONE = 0.4;
/** How far, in metres, the player's distance ahead of a camera following in depth may stray before it moves. */
export const DEAD_DEPTH = 1;
/**
 * How a hovered thing's own colours lift: brighter by a factor, and a little lighter still so a
 * near-black one shows too, each keeping its hue (a navy hat stays navy). Its colours, not an
 * emissive glow, so its two tones and its own glow (a lit sign) stay as they are.
 */
const HOVER_BRIGHTER = 1.3;
const HOVER_LIGHTER = 0.06;
/** How much the lift breathes while hovered, either way of HOVER_BRIGHTER. */
const HOVER_PULSE = 0.06;
/** Duration of the floor walk-target pulse ring, in ms (shorter/snappier double-ring when running). */
export const WALK_RING_MS = 420;
export const RUN_RING_MS = 300;
/** Natural blink cadence and duration, in ms. */
export const BLINK_MS = 140;
const BLINK_MIN_MS = 2800;
const BLINK_SPAN_MS = 2600;
/** Protagonist head-tracking limits (radians) and exponential damping time constant (ms). */
export const GAZE_MAX_YAW = MathUtils.degToRad(30);
export const GAZE_MAX_PITCH = MathUtils.degToRad(14);
export const GAZE_MS = 140;
const GAZE_BEHIND_CUTOFF = Math.PI * 0.72;
/** A placed character's head turned to someone (#731, Renderer.glance): its limits (radians) and damping time constant (ms). */
export const GLANCE_MAX_YAW = MathUtils.degToRad(60);
export const GLANCE_MAX_PITCH = MathUtils.degToRad(20);
export const GLANCE_MS = 220;
/** Active light-source materials that receive a gentle warm ambient shimmer (never flat windows). */
const SHIMMER_MATERIALS = new Set([
  "bulb",
  "bulbs",
  "lamp-glow",
  "lamp-inner",
  "lamp-liner",
  "screen-glow",
  "flame",
  "flame-hot",
  "neon",
]);
const UP_AXIS = new Vector3(0, 1, 0);
/** Gentle spin rates (rad/s) for freestanding rotating display props (`hit_stories`). */
const STORIES_SPIN_RAD_S = 0.42;

/** Deterministic 0..1 seed from an id so idle breathing and blink timings stay staggered yet repeatable. */
function seedOf(id: string): number {
  let h = 2166136261;
  for (let i = 0; i < id.length; i++)
    h = Math.imul(h ^ id.charCodeAt(i), 16777619);
  return ((h >>> 0) % 1000) / 1000;
}

const pose = (camera: PerspectiveCamera): CameraPose => ({
  position: camera.getWorldPosition(new Vector3()),
  quaternion: camera.getWorldQuaternion(new Quaternion()),
  fov: camera.fov,
});

/**
 * One SceneView in 3D: the room's scene model seen by its `cam_main`, with the player and the
 * placed entities standing on its `floor`. Content's floor points are where rays from the camera
 * through those scene pixels meet the floor (docs/ARCHITECTURE.md, section 7), which the asset
 * validator checks for every room. A room whose scene model fails to load is the empty dusk sky.
 */
/** A hovered material's colour: its own, brighter by a factor and a touch lighter, hue kept. */
function lift(
  material: MeshToonMaterial,
  color: Color,
  brighter: number,
): void {
  // A merged part's colours are on its vertices, under a white material: brighter scales them all.
  if (material.vertexColors)
    return void material.color
      .copy(color)
      .multiplyScalar(brighter + HOVER_LIGHTER);
  material.color
    .copy(color)
    .multiplyScalar(brighter)
    .offsetHSL(0, 0, HOVER_LIGHTER);
}

/**
 * How fast a character turns, at most, in radians a second (#493): half a turn in about 0.35 s.
 * Nearer the way it turns to it slows, easing out (TURN_EASE: the rate per radian still to turn).
 */
const TURN_RAD_S = 9;
const TURN_EASE = 14;
/** A walker that sets off more than this far from the way it faces turns on the spot first (#493). */
const TURN_IN_PLACE = (100 * Math.PI) / 180;
/** ... until it is within this of the way it goes, then sets off. */
const TURNED = (60 * Math.PI) / 180;
/** How fast a walker that turned on the spot catches up with where it is walked to, in m/s. */
const CATCH_UP_MPS = 2.2;
/** Further than this in one step, in metres, a walker is put somewhere, not walked: it is there at once. */
const JUMP_M = 1;
/**
 * A seated character turns its chest and head to whom it talks with, not its seat (#496): the
 * most it twists either way, the chest's share of it (the head takes the rest), and how fast it
 * eases there (ms to close most of the way).
 */
const TWIST_MAX = (70 * Math.PI) / 180;
/** How far a sitter is lifted onto a seat higher than its `sit` clip sits it (a bar stool), and lowered onto one lower, in metres (#502). */
const SEAT_LIFT_MAX = 0.3;
const SEAT_LOWER_MAX = 0.06;
const SEAT_LOWER_LIMIT = 0.26;
/** Lying on a seat (lieBack): how far back from its front edge at most, by what steps, and how level it must be (m). */
const LIE_BACK_MAX = 0.24;
const LIE_BACK_STEP = 0.04;
const LIE_LEVEL = 0.07;
/** The least and the most a memory's light reaches from its middle, in metres. */
const GLOW_MIN_M = 0.35;
const GLOW_MAX_M = 0.75;
/** Height of a character's grounded contact shadow above the floor, in metres: clears floor seams without clipping shoe soles. */
const CONTACT_SHADOW_Y = 0.004;
const CONTACT_SHADOW_COLOR = 0x141218;
const CONTACT_OUTER_OPACITY = 0.22;
const CONTACT_INNER_OPACITY = 0.28;
const TWIST_CHEST = 0.4;
const TWIST_MS = 220;

/** How many times over `hurry` ends the trips under way and those they lead on to (a walk on from a door). */
const HURRY_ROUNDS = 4;

/** An entity on its way somewhere (a `move`): the points of its way, how far along it each is, and its time on it. */
interface Trip {
  points: Vector3[];
  lengths: number[];
  elapsed: number;
  ms: number;
  /** A character walks it easing in and out; an object glides at one speed. */
  eased: boolean;
  /** Through a door (schema 1.40): in from behind it, or out, out of sight at the end. */
  door?: "in" | "out";
}

/** A door of the scene (schema 1.40): its leaf, which swings open about its own up axis, and the point behind it. */
interface Door {
  leaf: Object3D | null;
  shut: Quaternion;
  spawn: Vector3 | null;
  /** How far open, 0 to 1. */
  open: number;
  /** How long it stays open yet, in ms; it closes after. */
  holdMs: number;
}

/** The length of a way through `points`, in metres. */
function groundLength(points: readonly Vector3[]): number {
  let length = 0;
  for (let i = 1; i < points.length; i++)
    length += points[i]!.distanceTo(points[i - 1]!);
  return length;
}

/** How long a door's leaf takes to swing open, and shut, in ms; and how long it stays open after someone went through. */
const DOOR_OPEN_MS = 350;
const DOOR_CLOSE_MS = 500;
const DOOR_STAYS_MS = 1000;
/** The pace of a walk on from a door to where someone goes, in m/s. */
const FROM_DOOR_MPS = 1.3;

/**
 * How far through a walk of `seconds` a character is at `t` (0 to 1) of its time, as a share of
 * the way (#494): speeding up evenly over its first quarter second, slowing evenly over its last
 * 0.4 s (each at most a third of the walk), steady between.
 */
export function easedTrip(t: number, seconds: number): number {
  if (!(seconds > 0)) return t >= 1 ? 1 : t;
  const up = Math.min(0.25, seconds / 3);
  const down = Math.min(0.4, seconds / 3);
  const at = Math.min(1, Math.max(0, t)) * seconds;
  const top = 1 / (seconds - up / 2 - down / 2);
  if (at < up) return (top * at * at) / (2 * up);
  if (at <= seconds - down) return top * (up / 2 + (at - up));
  const left = seconds - at;
  return 1 - (top * left * left) / (2 * down);
}

/** The shortest turn from yaw `from` to yaw `to`, in radians, in (-π, π]. */
export function turnBetween(from: number, to: number): number {
  const d = (to - from) % (2 * Math.PI);
  return d > Math.PI ? d - 2 * Math.PI : d <= -Math.PI ? d + 2 * Math.PI : d;
}

/** The way a character faces `dtMs` later, turning towards `target` (TURN_RAD_S at most, easing out). */
export function turnToward(yaw: number, target: number, dtMs: number): number {
  const left = turnBetween(yaw, target);
  const rate = Math.min(TURN_RAD_S, Math.abs(left) * TURN_EASE + 0.5);
  const step = (rate * dtMs) / 1000;
  return Math.abs(left) <= step ? target : yaw + Math.sign(left) * step;
}

/** Faster than this over the ground, in m/s, an actor was put somewhere, not walked there. */
const MAX_PACE = 8;
/** How long a change in an actor's pace takes to show in its walk's rate, in ms (frames' paces vary). */
const PACE_SMOOTH_MS = 45;

/** Whether the player asked their device for less motion. */
function stillness(): boolean {
  return globalThis.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
}

export class Room {
  readonly scene = new Scene();
  readonly sky = new Color(palette.duskBlue);
  /**
   * The room's own camera, `cam_main`: in a room in scene pixels, floor points are pixels as it
   * sees them. A following camera is `cam_main` moved along the ground by `follow`.
   */
  readonly camera: PerspectiveCamera;
  /** Where a following camera is from `cam_main`, along the ground; zero for a fixed one. */
  private readonly follow = new Vector3();
  /**
   * The key light, its shadows fitted to what `cam_main` sees, and where it stands: a following
   * camera moves it by `follow` too, so the shadows reach wherever the view pans.
   */
  private readonly key: DirectionalLight;
  private readonly keyHome: Vector3;
  /** Whether the room's own view moved in the last frame. */
  private moved = false;
  /**
   * What the room is drawn with: `cam_main`'s view, or a close-up of the player and the character
   * they talk to. Picking and floor points always go by `cam_main`.
   */
  readonly view = new PerspectiveCamera();
  /** How far each model's `anchor_head` floats over its crown (crownOf). */
  private readonly crowns = new WeakMap<Object3D, number>();
  /** The hotspot the close-up is on, or null for the room's own view. */
  private closeUpOn: string | null = null;
  /** The hotspots of everyone in the close-up with the player, when they are several (groupShot). */
  private closeUpGroup: readonly string[] | null = null;
  /**
   * The share of the frame's height, from its top, that the UI leaves clear in a close-up: 1, or
   * less on a phone, where the conversation panel lies over the frame's foot (setBand).
   */
  private band = 1;
  /**
   * The share of the frame's width, from its right, that the conversation drawer covers in a
   * close-up (setAside), and how much of it the view is shifted by now: the close-up's centre is
   * moved left by half of it, so the two are framed in the part left clear.
   */
  private aside = 0;
  private asideNow = 0;
  /** The hotspot a `zoom` is on: it outranks the close-up. */
  private zoomOn: string | null = null;
  /** How long, in ms, the zoom has been held: a song's camera moves with it (dolly.ts, SONG). */
  private zoomAge = 0;
  /**
   * The way from what the zoom is on to its camera when that is not the room camera's own
   * (wayRound), chosen once per zoom so the shot holds still; undefined until it is chosen.
   */
  private zoomRound: Vector3 | null | undefined;
  /** The middle of what the zoom went round someone to see: its camera moves in and out round it. */
  private swept: Vector3 | null = null;
  /** How long choosing the way round just took, in ms: held back from the next frame's time, so the move plays whole. */
  private chose = 0;
  /** The dolly zoom the view is in, if a zoom is one, and how far into it it is, in ms. */
  private dolly: { shot: DollyShot; elapsed: number } | null = null;
  /** A `pullBack` the view is in: from where the view was to a scene camera, over `ms`, then held. */
  private pull: { from: CameraPose; to: CameraPose; ms: number; elapsed: number } | null = null;
  /** The expression on each face (by 'player' or hotspot id), how much of it shows, and the one asked for. */
  private readonly faces = new Map<
    string,
    { shown: Expression; weight: number; wanted: Expression }
  >();
  /** Who is saying a line now ('player' or a hotspot), and for how long, in ms. */
  private readonly talking = new Map<string, number>();
  /** Whose mouths stopped talking, to shut on the next frame. */
  private readonly hushed = new Set<string>();
  /** Natural staggered blink timers for 'player' and placed characters. */
  private readonly blinks = new Map<
    string,
    { elapsed: number; waitMs: number; count: number }
  >();
  /** Currently hovered hotspot id, materials lit by hover, and lazily cloned materials owned by this room. */
  private hoveredOn: string | null = null;
  private hoverElapsed = 0;
  private hoveredMaterials: { material: MeshToonMaterial; color: Color }[] = [];
  private readonly hoverClones = new Set<MeshToonMaterial>();
  /** Protagonist head-tracking state: smoothly glances toward hovered interactive props and characters. */
  private gazeBone: Object3D | null = null;
  private gazeYaw = 0;
  private gazePitch = 0;
  private readonly gazeApplied = new Quaternion();
  private readonly gazeTmpQuat = new Quaternion();
  private readonly gazeTmpEuler = new Euler(0, 0, 0, "YXZ");
  /**
   * Placed characters' heads turned to someone (#731), by hotspot: whom to (null: back to straight
   * ahead, then forgotten), the head bone, how far it is turned now and the turn applied to it this frame.
   */
  private readonly glances = new Map<
    string,
    {
      toward: string | null;
      bone: Object3D;
      yaw: number;
      pitch: number;
      applied: Quaternion;
    }
  >();
  /** Cloned self-lit materials (bulbs, screens, neon) owned by this room for subtle warm ambient shimmer. */
  private readonly glowShimmers: {
    material: MeshBasicMaterial;
    base: Color;
    phase: number;
    speed: number;
  }[] = [];
  /** Freestanding rotating display prop (`hit_stories` carousel rack), pivoted cleanly on its base. */
  private storiesRack: {
    node: Object3D;
    pivot: Vector3;
    angle: number;
    baseQuat: Quaternion;
    basePos: Vector3;
    scrollX: number;
    scrollScale: number;
  } | null = null;
  /** Kinetic Doomscroll corridor travelator (`timeline.py`): belt chevrons + scrolling feed stations. */
  private doomBelt: {
    chevrons: Object3D;
    chevronBaseX: number;
    chevronPhase: number;
    stations: {
      id: string;
      node: Object3D;
      basePos: Vector3;
      pivot: Vector3;
      offsetX: number;
      scale: number;
    }[];
  } | null = null;
  private doomSpeed = 1;
  /** Scrolling Doomscroll station Paws watches go by while inspecting it (`timeline.py`). */
  private doomWatch: string | null = null;
  /** The Inbox Lounge's suspicious `SEEN` CRT pupils (`inbox.py`), tracking Paws as Paws moves. */
  private seenEyes: {
    node: Object3D;
    basePos: Vector3;
    centerWorld: Vector3;
    curX: number;
    curY: number;
    initialized: boolean;
  } | null = null;
  private playerWantedClip: AnimationName = "idle";
  private ambientTimeS = 0;
  /** Brief floor ring pulsing where the player clicked/tapped to walk (with a second outer ring when running). */
  private walkRing: Mesh<RingGeometry, MeshBasicMaterial> | null = null;
  private walkRingOuter: Mesh<RingGeometry, MeshBasicMaterial> | null = null;
  private walkPulse: { elapsed: number; ms: number; run: boolean } | null =
    null;
  /** The view's way from where it was to where it is going, over CUT_MS. */
  private shot: { from: CameraPose; elapsed: number; round?: Vector3 } | null = null;
  /** The close-up as it was first framed, which the view sways around by SWAY. */
  private held: CameraPose | null = null;
  /** Where the view is going, eased after its moving target over DRIFT_MS; from each new shot. */
  private drift: CameraPose | null = null;
  private readonly raycaster = new Raycaster();
  private readonly floorMesh: Object3D | null;
  /**
   * The scene's raised floors (`floor_<name>` nodes, such as a stage and the steps up to it): in a
   * room in metres, whoever stands over one stands on it (docs/ARCHITECTURE.md section 8). A
   * placed object's own `floor_<name>` nodes join them while it is drawn: the steps of a
   * stepladder someone climbs.
   */
  private readonly levels: Object3D[] = [];
  /** The placed object each of its raised floors in `levels` belongs to. */
  private readonly levelOwners = new Map<Object3D, Object3D>();
  /** What each holder ('player' or hotspot id) holds, and the carried thing hidden meanwhile. */
  private readonly holding = new Map<
    string,
    { object: Object3D; carried: Object3D | null }
  >();
  /** Props currently standing on `place_<id>` nodes of the scene (schema 1.45, #581), by place id. */
  private readonly placedProps = new Map<
    string,
    { object: Object3D; model: string; state: string | null }
  >();
  private player: Object3D | null = null;
  /** The items the player carries: only their `carried_<item>` nodes are drawn; null, every one. */
  private carries: ReadonlySet<string> | null = null;
  /** The items the player wears: only their `worn_<item>` nodes are drawn. */
  private wears: ReadonlySet<string> = new Set();
  /** The scene's live text signs: the feed's band page, the inbox's unread counter, the phone's Inbox badge. */
  private signs: SceneSigns | null = null;
  /** Active cartoon Taz-Devil whirlwind building the Band Page in `feed`. */
  private tazBuild: {
    group: Group;
    cones: { mesh: Mesh; speed: number; baseY: number }[];
    rings: { mesh: Mesh; speed: number; tilt: number }[];
    debris: { mesh: Mesh; radius: number; height: number; phase: number; speed: number }[];
    geometries: { dispose(): void }[];
    materials: { dispose(): void }[];
    targets: { node: Object3D; basePos: Vector3 }[];
    playerOrigin: Vector3 | null;
    playerRotY: number;
    elapsedS: number;
    durationS: number;
  } | null = null;
  /** Optional Light/Dark mode sun & sky nodes in `feed` plus baseline light intensities. */
  private dayModeNodes: {
    sun: Object3D | null;
    sky: Object3D | null;
    baseLights: { light: Light; intensity: number; color: Color }[];
  } | null = null;

  /** What each hotspot is drawn as: the model it places, or its scene model's `hit_<node>`. */
  private readonly hotspots = new Map<string, Object3D>();
  /** The models of the hotspots that place an entity, by hotspot id. */
  private readonly entities = new Map<string, Object3D>();
  /**
   * The scene's own parts that pick a placed entity's hotspot too (`hit_<hotspot-id>`), such as
   * the building a map pin marks: always drawn, picked only while the hotspot is present.
   */
  private readonly areas = new Map<string, Object3D>();
  /** The scene's mirrors (`mirror_<name>` glass), each drawing the room reflected in it. */
  private mirrors: Mirror[] = [];
  /** The hotspots that are not in the room now: they are not drawn or picked. */
  private readonly hidden = new Set<string>();
  /** The parts of the scene that are only drawn while present, never picked (a view's `scenery`). */
  private readonly scenery = new Set<string>();
  /** The player's and each placed entity's clips, by 'player' or hotspot id; each starts idle. */
  private readonly actors = new Map<string, Actor>();
  /** The hotspots of the placed characters (not props): those a zoom turns to the camera. */
  private readonly characters = new Set<string>();
  /** Grounded flat indie-dusk contact shadows beneath the player and each placed character (never raycasted). */
  private readonly contactShadows = new Map<string, Group>();
  private readonly contactShadowGroup = new Group();
  private contactShadowGeo: CircleGeometry | null = null;
  private contactOuterMat: MeshBasicMaterial | null = null;
  private contactInnerMat: MeshBasicMaterial | null = null;
  /** The light round each memory of the dream (schema 1.109), by hotspot: how it felt. */
  private readonly feelingGlows = new Map<string, Group>();
  /** Room-themed ambient particles and dynamic musical-note emitter for stage performances. */
  private readonly particles: RoomParticles;
  /** The cloud of smoke of a `smoke` effect, until it has cleared. */
  private cloud: Smoke | null = null;
  private readonly performerSources: PerformanceSource[] = [];

  /** Whether an object of the scene model is part of a hotspot's `hit_<node>`. */
  private inHotspot(object: Object3D): boolean {
    for (let o: Object3D | null = object; o && o !== this.model; o = o.parent) {
      if (o.name.startsWith("hit_")) return true;
    }
    return false;
  }

  private constructor(
    private readonly model: Object3D | null,
    private readonly units: FloorUnits = "scene",
    private readonly following?: RoomCamera,
    private readonly walkable: readonly FloorPoint[] = [],
    roomId = "",
    lit: RoomLight = "dusk",
    compact = false,
    lighting?: Lighting,
  ) {
    const camera = model?.getObjectByName("cam_main");
    this.camera =
      camera instanceof PerspectiveCamera ? camera : new PerspectiveCamera();
    this.camera.aspect = SCENE_WIDTH / SCENE_HEIGHT;
    this.camera.updateProjectionMatrix();
    this.camera.updateMatrixWorld(true);
    this.view.copy(this.camera, false);
    this.camera.getWorldPosition(this.view.position);
    this.camera.getWorldQuaternion(this.view.quaternion);
    this.view.updateMatrixWorld(true);
    this.floorMesh = model?.getObjectByName("floor") ?? null;
    model?.traverse((object) => {
      if (object.name.startsWith("floor_")) this.levels.push(object);
    });
    if (model) {
      model.traverse((object) => {
        // Ground marked `unshadowed` (asset contract) takes no shadow.
        if (object instanceof Mesh) object.receiveShadow = !object.userData["unshadowed"];
        // A pick-only proxy of a hotspot (asset contract): picked, never drawn.
        if (object.name.startsWith(PROXY)) object.visible = false;
      });
      this.scene.add(model);
      this.mirrors = makeMirrors(model, this.scene, compact);
      this.initGlowShimmers(model);
      this.initAmbientProps(model);
      this.initDoomBelt(model);
      this.initSeenEyes(model);
      this.initDayMode(model);
      this.signs = new SceneSigns(model);
    }
    this.scene.updateMatrixWorld(true);
    this.key = light(this.scene, this.camera, lit, {
      roomId,
      ...(lighting !== undefined && { lighting }),
      model,
      shadowMapSize: compact ? 1024 : 2048,
    });
    this.party = moodForRoom(roomId, lit, lighting) === "party";
    if (this.party) partyLights(0, this.view.position.x);
    this.keyHome = this.key.position.clone();
    this.particles = new RoomParticles(roomId, model);
    this.scene.add(this.particles.group);
    this.contactShadowGroup.name = "contact_shadows";
    this.scene.add(this.contactShadowGroup);
  }

  /** Loads the view's models and stands them on the floor, the player facing the camera. */
  static async build(view: SceneView, models: Models, compact = false): Promise<Room> {
    const [scene, player, ...entities] = await Promise.all([
      models.instance(view.model),
      models.instance(view.player.model),
      ...view.entities.map((e) =>
        e.model === undefined ? null : models.instance(e.model),
      ),
    ]);
    const room = new Room(
      scene,
      view.units,
      view.units === "metres" ? view.camera : undefined,
      view.walkable ?? [],
      view.room,
      view.light,
      compact,
      view.lighting,
    );
    // A scene drawn small, such as the map, says so on `cam_main` (extras `character_scale`):
    // the player and its characters are drawn that much smaller in it.
    const small = scene?.getObjectByName("cam_main")?.userData["character_scale"];
    const scale = typeof small === "number" && small > 0 ? small : 1;
    if (player) {
      player.scale.multiplyScalar(scale);
      room.player = player;
      room.gazeBone = player.getObjectByName("head") ?? null;
      room.actors.set("player", new Actor(player));
      room.blinks.set("player", {
        elapsed: 0,
        waitMs: BLINK_MIN_MS + seedOf("player") * BLINK_SPAN_MS,
        count: 0,
      });
      room.scene.add(player);
      room.stand(player, view.player.at);
      player.visible = view.player.visible;
      room.addContactShadow("player", player, scale);
      if (view.player.carries) room.setCarried(view.player.carries);
      room.setWorn(view.player.wears ?? []);
      // A following camera starts on the player, with no pan.
      room.followPlayer(Infinity);
      room.aimView(0);
    }
    // Placed objects first, with their raised floors, so a character placed on one stands on it.
    view.entities.forEach((entity, i) => {
      const object = entities[i];
      if (!object || !entity.model?.startsWith("object/")) return;
      room.stand(object, entity.at);
      object.visible = entity.visible;
      object.updateMatrixWorld(true);
      object.traverse((node) => {
        if (!node.name.startsWith("floor_")) return;
        // Stood on, never drawn: the object's own tread shows where it is.
        node.visible = false;
        room.levels.push(node);
        room.levelOwners.set(node, object);
      });
    });
    view.entities.forEach((entity, i) => {
      if (!entity.visible) room.hidden.add(entity.hotspot);
      if (entity.model === undefined) {
        const hit = scene?.getObjectByName(`hit_${entity.node}`);
        if (hit) {
          room.hotspots.set(entity.hotspot, hit);
          room.nodes.set(entity.hotspot, hit);
          if (entity.scenery) room.scenery.add(entity.hotspot);
        }
        // A door (schema 1.40): its leaf and the point behind it, if the scene has them.
        const leaf = scene?.getObjectByName(`leaf_${entity.node}`) ?? null;
        const spawn = scene?.getObjectByName(`spawn_${entity.node}`) ?? null;
        if (leaf || spawn) {
          scene?.updateMatrixWorld(true);
          room.doors.set(entity.hotspot, {
            leaf,
            shut: leaf?.quaternion.clone() ?? new Quaternion(),
            spawn: spawn ? spawn.getWorldPosition(new Vector3()) : null,
            open: 0,
            holdMs: 0,
          });
        }
        return;
      }
      const object = entities[i];
      if (!object) return;
      if (entity.fit && player) fitTo(object, player);
      if (entity.model.startsWith("character/")) object.scale.multiplyScalar(scale);
      room.stand(object, entity.at);
      object.visible = entity.visible;
      room.entities.set(entity.hotspot, object);
      const seed = seedOf(entity.hotspot);
      room.actors.set(
        entity.hotspot,
        new Actor(object, entity.pose, seed * 1.9),
      );
      if (entity.model.startsWith("character/")) {
        room.characters.add(entity.hotspot);
        room.addContactShadow(entity.hotspot, object, scale);
        // Only what it has on now (schema 1.97): a key round its neck, say.
        room.setWornBy(entity.hotspot, entity.wears ?? []);
        room.blinks.set(entity.hotspot, {
          elapsed: 0,
          waitMs: BLINK_MIN_MS + seed * BLINK_SPAN_MS,
          count: 0,
        });
      } else {
        // Object models with `state_<name>` variants show only the first by default (schema 1.45),
        // or the one the hotspot names (schema 1.71).
        if (applyPropState(object, entity.state) === null && entity.state !== undefined) applyPropState(object);
        // On a place of the scene (schema 1.71): standing on its `place_<id>`, a glass on a table.
        if (entity.place !== undefined) room.standOnPlace(object, entity.place);
      }
      if (entity.glow !== undefined) room.setGlow(entity.hotspot, entity.glow);
      // Turned to where it looks (its `faces`) first, so a pose rests that way too.
      if (entity.faces && room.characters.has(entity.hotspot))
        room.setFacing(entity.hotspot, entity.faces);
      // On a seat of the scene (schema 1.39): drawn on it, turned the way it faces, already seated.
      if (entity.seat !== undefined)
        room.onSeat(entity.hotspot, object, entity.seat, true);
      // Placed turned already, not turning there as the room is first seen.
      room.turnAll(Infinity);
      if (entity.pose) room.seated.set(entity.hotspot, object.rotation.y);
      room.hotspots.set(entity.hotspot, object);
      room.scene.add(object);
      const area = scene?.getObjectByName(`hit_${entity.hotspot}`);
      if (area) {
        room.areas.set(entity.hotspot, area);
        // The place a pin marks is drawn only while its pin is.
        area.visible = entity.visible;
      }
    });
    // A part of the scene is drawn while any hotspot on it is present.
    for (const node of new Set(room.nodes.values())) {
      node.visible = [...room.nodes].some(
        ([id, n]) => n === node && !room.hidden.has(id),
      );
    }
    room.setBandName(view.bandName ?? null);
    room.setUnreadCount(view.unreadCount ?? 0);
    room.setDoomSpeed(view.doomSpeed ?? 1);
    room.updateContactShadows();
    room.signs?.expectPage(view.page ?? { followers: 0, posts: 0 });
    return room;
  }

  /**
   * Frees what the room holds on the GPU of its own, once it is no longer drawn: its mirrors'
   * reflections, its key light's shadow map, each placed copy's skeleton (its bone texture), any
   * hover-cloned or shimmer-cloned materials, ambient particles, and the floor walk-target ring.
   * The models' geometry and materials are shared with Models' loaded copies, which keep them.
   */
  dispose(): void {
    this.signs?.dispose();
    this.disposeTazBuild();
    this.setHover(null);
    this.particles.dispose();
    this.clearSmoke();
    for (const crowd of this.crowds.values()) crowd.dispose();
    this.crowds.clear();
    for (const mat of this.hoverClones) mat.dispose();
    this.hoverClones.clear();
    for (const entry of this.glowShimmers) entry.material.dispose();
    this.glowShimmers.length = 0;
    if (this.walkRing) {
      this.walkRing.geometry.dispose();
      this.walkRing.material.dispose();
      this.walkRing = null;
    }
    if (this.walkRingOuter) {
      this.walkRingOuter.geometry.dispose();
      this.walkRingOuter.material.dispose();
      this.walkRingOuter = null;
    }
    for (const who of [...this.feelingGlows.keys()]) this.dropGlow(who);
    this.contactShadows.clear();
    this.contactShadowGroup.clear();
    this.contactShadowGeo?.dispose();
    this.contactShadowGeo = null;
    this.contactOuterMat?.dispose();
    this.contactOuterMat = null;
    this.contactInnerMat?.dispose();
    this.contactInnerMat = null;
    for (const mirror of this.mirrors) mirror.reflection.dispose();
    this.mirrors = [];
    this.placedProps.clear();
    this.scene.traverse((object) => {
      if (object instanceof SkinnedMesh) object.skeleton.dispose();
      else if (object instanceof Light) object.dispose();
    });
  }

  /** Stands the player at a floor point, turned the way they moved to get there. */
  placePlayer(at: FloorPoint): void {
    if (!this.player) return;
    // Coming in through a door, a walk cuts it short (from where they are); going out, they go.
    const trip = this.trips.get("player");
    if (trip?.door === "out") return;
    if (trip) {
      this.trips.delete("player");
      this.afterTrip.delete("player");
      this.actors.get("player")?.play(this.arriving.get("player") ?? "idle");
      this.arriving.delete("player");
    }
    const goal = this.ground(at);
    // Seated, the player stays on the seat until they stand (the rules stand them before a walk).
    if (goal && !this.sitting.has("player")) {
      this.walkTo(this.player, goal);
      this.updateContactShadows();
    }
  }

  /** Seats taken by those still on their way to them (onSeat), by 'player' or hotspot. */
  private readonly pendingSeats = new Map<string, { seat: string; lying: boolean }>();

  /** Who sits on which seat of the scene now (`sit`, a placement's `seat`), by 'player' or hotspot. */
  private readonly sitting = new Map<string, string>();

  /**
   * Walkers held where they are while they stand up (`stand_up`), by object: how long still, and
   * the height their feet come down to from the seat meanwhile; up from lying back from a seat's
   * edge (lieBack), also the way `from` there to its `edge`, so they come up in front of it.
   */
  private readonly holds = new Map<
    Object3D,
    { ms: number; total: number; fromY: number; slide?: { from: Vector3; edge: Vector3 } }
  >();

  /**
   * How far back from a seat's front edge to lie on it (m), so the body rests on it instead of half
   * over the edge: up to LIE_BACK_MAX, as far as the surface goes on level (a backrest, a cushion or
   * a bed's rim ends it).
   */
  private lieBack(place: { at: Vector3; yaw: number }): number {
    if (!this.model) return 0;
    const back = new Vector3(-Math.sin(place.yaw), 0, -Math.cos(place.yaw));
    const down = new Vector3(0, -1, 0);
    let far = 0;
    for (let d = LIE_BACK_STEP; d <= LIE_BACK_MAX + 1e-6; d += LIE_BACK_STEP) {
      const from = place.at.clone().addScaledVector(back, d);
      from.y += 0.5;
      this.raycaster.set(from, down);
      const hit = this.raycaster.intersectObject(this.model, true)[0];
      if (!hit || Math.abs(hit.point.y - place.at.y) > LIE_LEVEL) break;
      far = d;
    }
    return far;
  }

  /** The seat `seat_<id>` of the scene: its front edge on the seat, and the way a sitter on it faces. */
  private seatOf(seat: string): { at: Vector3; yaw: number } | null {
    const node = this.model?.getObjectByName(`seat_${seat}`);
    if (!node) return null;
    node.updateWorldMatrix(true, false);
    const at = node.getWorldPosition(new Vector3());
    const facing = new Vector3(0, 0, 1).applyQuaternion(
      node.getWorldQuaternion(new Quaternion()),
    );
    return { at, yaw: Math.atan2(facing.x, facing.z) };
  }

  /**
   * The player or the character of `hotspot` sits on a seat of the scene (Renderer.sit), or with
   * null stands up from it.
   */
  sit(who: string, seat: string | null, lying = false): void {
    const object = who === "player" ? this.player : this.entities.get(who);
    const actor = this.actors.get(who);
    if (!object || !actor) return;
    if (seat !== null) {
      this.onSeat(who, object, seat, lying, lying);
      return;
    }
    this.pendingSeats.delete(who);
    const seatId = this.sitting.get(who);
    if (seatId === undefined) return;
    // Getting up from lying, back from the edge, it comes up at the edge.
    const edge = actor.lies ? this.seatOf(seatId)?.at : undefined;
    this.sitting.delete(who);
    this.seated.delete(who);
    const twist = this.twists.get(who);
    if (twist) twist.target = 0;
    const ms = actor.sit(false);
    const floor =
      this.groundBelow({ x: object.position.x, y: object.position.z }) ??
      object.position.clone().setY(0);
    if (edge) floor.set(edge.x, floor.y, edge.z);
    // Up off the seat before it goes anywhere: its feet come down to the floor as it stands.
    const lag = this.lags.get(object);
    if (lag && !edge) lag.goal.setY(floor.y);
    else
      this.lags.set(object, {
        goal: edge ? floor.clone() : object.position.clone().setY(floor.y),
        turning: false,
      });
    this.holds.set(object, {
      ms,
      total: ms,
      fromY: object.position.y,
      ...(edge && { slide: { from: object.position.clone(), edge } }),
    });
  }

  /**
   * Puts `object` on the seat, sitting (at once as a room is drawn, else stepping onto it and
   * sitting down), or lying on it (`lying`, at once: the `lie` clip lies on the ground under it,
   * so it is put on the seat's surface).
   */
  private onSeat(
    who: string,
    object: Object3D,
    seat: string,
    now: boolean,
    lying = false,
  ): void {
    const place = this.seatOf(seat);
    const actor = this.actors.get(who);
    if (!place || !actor) return;
    // On its way in (an `enter`, a `move`), it sits once it is there: the trip would turn it the
    // way it walks, so it would sit with its back to the room.
    if (!now && this.trips.has(who)) {
      const before = this.afterTrip.get(who);
      this.pendingSeats.set(who, { seat, lying });
      this.afterTrip.set(who, () => {
        const pending = this.pendingSeats.get(who);
        this.pendingSeats.delete(who);
        before?.();
        if (pending) this.onSeat(who, object, pending.seat, false, pending.lying);
      });
      return;
    }
    // Its hips at the seat's height: lifted for a high stool, lowered onto a low bench/sofa as far
    // as its bent knees lifted its feet off the floor (so tall sitters never hover or sink shoes).
    const height = lying ? 0 : actor.seatHeight();
    const maxLower = Math.min(
      SEAT_LOWER_LIMIT,
      Math.max(SEAT_LOWER_MAX, actor.sitFootLift()),
    );
    const floor = this.groundBelow({ x: place.at.x, y: place.at.z })?.y ?? 0;
    const lift = lying
      ? Math.max(0, place.at.y - floor)
      : height === null
        ? 0
        : MathUtils.clamp(
            place.at.y - floor - height,
            -maxLower,
            SEAT_LIFT_MAX,
          );
    const goal = new Vector3(place.at.x, floor + lift, place.at.z);
    if (lying) {
      const back = this.lieBack(place);
      goal.x -= Math.sin(place.yaw) * back;
      goal.z -= Math.cos(place.yaw) * back;
    }
    this.sitting.set(who, seat);
    this.seated.set(who, place.yaw);
    this.holds.delete(object);
    if (now) {
      this.lags.delete(object);
      object.position.copy(goal);
      this.turn(object, place.yaw, true);
      actor.sit(true, lying);
      // Seated from the start, not sitting down as the room is first seen.
      actor.settle();
      return;
    }
    this.lags.set(object, { goal, turning: false });
    this.turn(object, place.yaw);
    actor.sit(true, lying);
  }

  /** Brings those standing up down off their seats, and lets them go once they are up. */
  private standAll(dtMs: number): void {
    for (const [object, hold] of this.holds) {
      hold.ms -= dtMs;
      const floor = this.lags.get(object)?.goal.y ?? hold.fromY;
      const t = hold.total > 0 ? Math.min(1, 1 - hold.ms / hold.total) : 1;
      if (hold.slide) {
        // To the edge over the first half, and only then down, so the legs don't go through the seat.
        const { from, edge } = hold.slide;
        const out = Math.min(1, t * 2);
        object.position.x = MathUtils.lerp(from.x, edge.x, out);
        object.position.z = MathUtils.lerp(from.z, edge.z, out);
        object.position.y = MathUtils.lerp(hold.fromY, floor, Math.max(0, t * 2 - 1));
      } else object.position.y = MathUtils.lerp(hold.fromY, floor, t);
      if (hold.ms <= 0) this.holds.delete(object);
    }
  }

  /** Who sits on which seat now, by 'player' or hotspot (for tests). */
  get seats(): ReadonlyMap<string, string> {
    return this.sitting;
  }

  /** The way each character is turning to (#493), by its object: it turns there a little each frame. */
  private readonly headings = new Map<Object3D, number>();

  /**
   * Turns `object` to face `yaw` (radians about the up axis): over the next frames along the
   * shortest way round (turnToward), or at once with `now`.
   */
  private turn(object: Object3D, yaw: number, now = false): void {
    if (now) {
      object.rotation.y = yaw;
      this.headings.delete(object);
      return;
    }
    if (Math.abs(turnBetween(object.rotation.y, yaw)) < 1e-6)
      this.headings.delete(object);
    else this.headings.set(object, yaw);
  }

  /** Seated characters' twists towards whom they talk with (#496), by hotspot: where it twists to, how far now, and the turn applied to each bone this frame. */
  private readonly twists = new Map<
    string,
    { target: number; now: number; applied: [Object3D, Quaternion][] }
  >();

  /**
   * Turns the character of `hotspot` to face `yaw`; a seated one twists its chest and head that
   * way instead, as far as TWIST_MAX, and stays in its seat (#496). One lying on a bed or a sofa
   * stays as it lies: turned, it would lie across it.
   */
  private turnCharacter(hotspot: string, object: Object3D, yaw: number): void {
    if (this.actors.get(hotspot)?.lies) return;
    if (!this.actors.get(hotspot)?.sits) {
      this.turn(object, yaw);
      return;
    }
    const target = MathUtils.clamp(
      turnBetween(object.rotation.y, yaw),
      -TWIST_MAX,
      TWIST_MAX,
    );
    const twist = this.twists.get(hotspot);
    if (twist) twist.target = target;
    else this.twists.set(hotspot, { target, now: 0, applied: [] });
  }

  /** Takes off the twists applied last frame, before the clips pose the bones afresh. */
  private untwist(): void {
    for (const twist of this.twists.values()) {
      for (const [bone, turn] of twist.applied)
        bone.quaternion.multiply(turn.invert());
      twist.applied = [];
    }
  }

  /** Eases each seated character's twist towards where it twists to, and turns its chest and head by it. */
  private twistAll(dtMs: number): void {
    const k = dtMs > 0 ? 1 - Math.exp(-dtMs / TWIST_MS) : 0;
    for (const [hotspot, twist] of this.twists) {
      twist.now = MathUtils.lerp(twist.now, twist.target, k);
      if (twist.target === 0 && Math.abs(twist.now) < 1e-4) {
        this.twists.delete(hotspot);
        continue;
      }
      const object =
        hotspot === "player" ? this.player : this.entities.get(hotspot);
      for (const [name, share] of [
        ["chest", TWIST_CHEST],
        ["head", 1 - TWIST_CHEST],
      ] as const) {
        const bone = object?.getObjectByName(name);
        if (!bone) continue;
        const turn = new Quaternion().setFromAxisAngle(
          new Vector3(0, 1, 0),
          twist.now * share,
        );
        bone.quaternion.multiply(turn);
        twist.applied.push([bone, turn]);
      }
    }
  }

  /** Turns `object` to face along `step` (ground plane), if it goes anywhere. */
  private turnAlong(object: Object3D, step: Vector3, now = false): void {
    if (step.x * step.x + step.z * step.z > 1e-8)
      this.turn(object, Math.atan2(step.x, step.z), now);
  }

  /**
   * Walkers turning on the spot before they set off (#493), by object: where they are walked to
   * meanwhile, and whether they are still turning (else catching up, at CATCH_UP_MPS).
   */
  private readonly lags = new Map<
    Object3D,
    { goal: Vector3; turning: boolean }
  >();

  /**
   * A walker's next point, from the rules' walk or its rounds, a step at a time: it faces the way
   * it goes, and setting off more than TURN_IN_PLACE from the way it faces, it turns on the spot
   * first and then catches up. A step longer than JUMP_M puts it there at once.
   */
  private walkTo(object: Object3D, goal: Vector3): void {
    const lag = this.lags.get(object);
    // Standing up, it goes once it is up.
    if (this.holds.has(object)) {
      if (lag) lag.goal.copy(goal);
      else this.lags.set(object, { goal: goal.clone(), turning: false });
      return;
    }
    const from = lag?.goal ?? object.position;
    const step = goal.clone().sub(from).setY(0);
    if (step.length() > JUMP_M) {
      this.lags.delete(object);
      object.position.copy(goal);
      this.turnAlong(object, step);
      return;
    }
    if (step.lengthSq() <= 1e-10) {
      if (lag) lag.goal.copy(goal);
      else object.position.copy(goal);
      return;
    }
    const yaw = Math.atan2(step.x, step.z);
    if (lag) lag.goal.copy(goal);
    else if (Math.abs(turnBetween(object.rotation.y, yaw)) > TURN_IN_PLACE)
      this.lags.set(object, { goal: goal.clone(), turning: true });
    else object.position.copy(goal);
    this.turn(object, yaw);
  }

  /** Puts `object` where it is `t` (0 to 1) of the way through `trip`, facing the way it goes there. */
  private alongTrip(object: Object3D, trip: Trip, t: number): void {
    const total = trip.lengths.at(-1)!;
    const s = total * (trip.eased ? easedTrip(t, trip.ms / 1000) : t);
    let i = 1;
    while (i < trip.points.length - 1 && trip.lengths[i]! < s) i++;
    const [a, b] = [trip.points[i - 1]!, trip.points[i]!];
    const span = trip.lengths[i]! - trip.lengths[i - 1]!;
    object.position.lerpVectors(
      a,
      b,
      span > 1e-9
        ? Math.min(1, Math.max(0, (s - trip.lengths[i - 1]!) / span))
        : 1,
    );
    if (t < 1) this.turnAlong(object, b.clone().sub(a));
  }

  /** Turns each character a little towards where it is turning, and moves on those that turned on the spot. */
  private turnAll(dtMs: number): void {
    for (const [object, yaw] of this.headings) {
      object.rotation.y = turnToward(object.rotation.y, yaw, dtMs);
      if (object.rotation.y === yaw) this.headings.delete(object);
    }
    for (const [object, lag] of this.lags) {
      if (this.holds.has(object)) continue;
      if (lag.turning) {
        const yaw = this.headings.get(object) ?? object.rotation.y;
        if (Math.abs(turnBetween(object.rotation.y, yaw)) > TURNED) continue;
        lag.turning = false;
      }
      const gap = lag.goal.clone().sub(object.position);
      const reach = (CATCH_UP_MPS * dtMs) / 1000;
      if (gap.length() <= reach) {
        object.position.copy(lag.goal);
        this.lags.delete(object);
      } else {
        object.position.addScaledVector(gap, reach / gap.length());
      }
    }
  }

  /** Turns the character of `hotspot` to face `yaw` (Renderer.turn); not one on its way somewhere. */
  turnTo(hotspot: string, yaw: number): void {
    const object = this.entities.get(hotspot);
    if (object && !this.trips.has(hotspot)) this.turn(object, yaw);
  }

  /** Whether the player or an entity is turning on the spot now, before it sets off (for tests). */
  turningOnTheSpot(who: string): boolean {
    const object = who === "player" ? this.player : this.entities.get(who);
    return !!object && this.lags.get(object)?.turning === true;
  }

  /**
   * The characters placed in a pose (`sit`), by hotspot, with the way they face in it: turned to
   * someone to talk, they turn back as they settle into it again.
   */
  private readonly seated = new Map<string, number>();

  /**
   * Where each character with a `faces` (or a `face` effect) looks while idle, by hotspot: a point
   * on the ground, or the camera. The others keep whichever way they last turned.
   */
  private readonly rests = new Map<string, Vector3 | "camera">();

  /**
   * Where the character of `hotspot` looks while idle (`faces`, a `face` effect): it turns there
   * now and each time it stands idle again, or with null keeps whichever way it last turned.
   */
  setFacing(hotspot: string, toward: FloorPoint | "camera" | null): void {
    if (toward === null) {
      this.rests.delete(hotspot);
      return;
    }
    const point = toward === "camera" ? "camera" : this.ground(toward);
    if (!point || !this.entities.has(hotspot)) return;
    this.rests.set(hotspot, point);
    this.rest(hotspot);
  }

  /**
   * The character of `hotspot` turns to where it looks while idle, if it has somewhere: not on its
   * way somewhere, nor while it is in a close-up with the player, turned to them.
   */
  private rest(hotspot: string): void {
    const toward = this.rests.get(hotspot);
    const object = this.entities.get(hotspot);
    if (!object || this.trips.has(hotspot) || hotspot === this.closeUpOn || this.closeUpGroup?.includes(hotspot))
      return;
    const twist = this.twists.get(hotspot);
    if (twist) twist.target = 0;
    if (toward === undefined) return;
    if (toward === "camera") {
      this.turn(object, 0);
      return;
    }
    this.turnAlong(object, toward.clone().sub(object.position));
  }

  play(who: string, clip: AnimationName): void {
    if (who === "player") this.playerWantedClip = clip;
    const facing = this.seated.get(who);
    const object = this.entities.get(who);
    if (
      clip === "idle" &&
      facing !== undefined &&
      object &&
      !this.trips.has(who)
    )
      this.turn(object, facing);
    if (clip === "idle") this.rest(who);
    // Performing (a `perform` effect), it keeps at it where it would stand idle or talk.
    const performing = this.performing.get(who);
    if (
      performing !== undefined &&
      (clip === "idle" || clip === "listen" || clip.startsWith("talk"))
    )
      clip = performing;
    // An entity on its way somewhere keeps walking; the clip asked for plays once it arrives.
    if (this.trips.has(who)) {
      this.arriving.set(who, clip);
      return;
    }
    if (who === "player" && this.treading()) {
      const actor = this.actors.get(who);
      actor?.play(this.treadClip());
      if (DOOM_GESTURES.has(clip)) actor?.gesture(clip);
      return;
    }
    this.actors.get(who)?.play(clip);
  }

  /** The parts of the scene that have sung along (a `perform` by the crowd), by hotspot. */
  private readonly crowds = new Map<string, CrowdSway>();

  /** The clip each walking entity plays once it arrives, if one was asked for meanwhile. */
  private readonly arriving = new Map<string, AnimationName>();

  /** What each character performs (a `perform` effect), by hotspot: played wherever it would stand idle or talk. */
  private readonly performing = new Map<string, AnimationName>();

  /**
   * The character of `hotspot` performs `clip` (Renderer.perform) wherever it would stand idle or
   * talk, or with null stands idle again; a `move` of it stops it.
   */
  perform(hotspot: string, clip: AnimationName | null): void {
    if (hotspot === "player") return;
    // A part of the scene that sings along, such as the stadium's crowd (schema 1.92).
    const part = this.actors.has(hotspot) ? undefined : this.nodes.get(hotspot);
    if (part) {
      let crowd = this.crowds.get(hotspot);
      if (!crowd && clip !== null) {
        // With the scene's `sway_<node>`, if it has one: the fans far off, in the stands.
        const node = part.name.replace(/^hit_/, "");
        const far = this.scene?.getObjectByName(`sway_${node}`);
        crowd = new CrowdSway(far ? [part, far] : [part]);
        this.crowds.set(hotspot, crowd);
      }
      crowd?.sing(clip !== null);
      return;
    }
    if (!this.actors.has(hotspot)) return;
    if (clip === null) this.performing.delete(hotspot);
    else this.performing.set(hotspot, clip);
    if (this.trips.has(hotspot)) return;
    this.play(hotspot, "idle");
  }

  /** The player or the character of `hotspot` plays `clip` once with its upper body (Renderer.gesture). */
  gesture(who: string, clip: AnimationName): void {
    this.actors.get(who)?.gesture(clip);
  }

  /**
   * Turns the character of `hotspot` once toward a floor point or the camera (Renderer.turnToward),
   * keeping where it looks while idle; not one on its way somewhere.
   */
  turnToward(hotspot: string, toward: FloorPoint | "camera"): void {
    const object = this.entities.get(hotspot);
    if (!object || this.trips.has(hotspot)) return;
    if (toward === "camera") {
      this.turn(object, 0);
      return;
    }
    const point = this.ground(toward);
    if (point)
      this.turnAlong(
        object,
        point.sub(this.lags.get(object)?.goal ?? object.position),
      );
  }

  /**
   * The clips each actor plays now, by 'player' or hotspot: its base clip, then "+" and its upper
   * body's when that plays something else (Renderer.drawn); and how many musical notes are in flight.
   */
  drawn(): {
    clips: Record<string, string>;
    notes: number;
    doors: string[];
    props: Record<string, string>;
  } {
    const clips: Record<string, string> = {};
    for (const [who, actor] of this.actors) {
      const base = actor.clip;
      if (base === null) continue;
      const upper = actor.upper;
      clips[who] = upper !== null && upper !== base ? `${base}+${upper}` : base;
    }
    const doors = [...this.doors]
      .filter(([, door]) => door.open > 0)
      .map(([id]) => id);
    const props: Record<string, string> = {};
    for (const [place, { model, state }] of this.placedProps) {
      const short = model.split("/").pop() ?? model;
      props[place] = state !== null ? `${short}:${state}` : short;
    }
    for (const [who, crowd] of this.crowds) if (crowd.singing) clips[who] = "sing";
    return { clips, notes: this.particles.activeNoteCount, doors, props };
  }

  /**
   * Turns the character of `hotspot` to face the character of `toward`, or the player ("player").
   * With `hotspot` "player", the player turns to the hotspot `toward`: a placed model, or a part of
   * the scene (its `hit_<node>`), at the middle of what it draws.
   */
  face(hotspot: string, toward: string): void {
    if (hotspot === "player") {
      const target = this.hotspots.get(toward);
      if (!this.player || !target || target === this.player) return;
      const at = this.entities.has(toward)
        ? target.getWorldPosition(new Vector3())
        : new Box3().setFromObject(target).getCenter(new Vector3());
      const step = at.sub(this.lags.get(this.player)?.goal ?? this.player.position);
      // Seated, the player stays facing the way the seat faces and twists to them instead (#496).
      if (this.sitting.has("player")) {
        if (step.x * step.x + step.z * step.z > 1e-8)
          this.turnCharacter("player", this.player, Math.atan2(step.x, step.z));
        return;
      }
      // On the Doomscroll belt he walks on against it, and only his head turns (updateGaze).
      if (this.doomBelt && this.closeUpOn === null && this.zoomOn === null) return;
      this.turnAlong(this.player, step);
      return;
    }
    // In a phone's close-up the two stand cheated out to the camera (bandShot), which keeps them so.
    if (
      toward === "player" &&
      hotspot === this.closeUpOn &&
      this.closeUpGroup === null &&
      this.band < 1 &&
      this.zoomOn === null
    )
      return;
    if (toward === "player" && this.lookingRound.has(hotspot)) return;
    const object = this.entities.get(hotspot);
    const other = toward === "player" ? this.player : this.entities.get(toward);
    if (!object || !other || this.trips.has(hotspot)) return;
    const step = other.position.clone().sub(object.position);
    if (step.x * step.x + step.z * step.z > 1e-8)
      this.turnCharacter(hotspot, object, Math.atan2(step.x, step.z));
  }

  /** Who each character looking round looks at, by hotspot (Renderer.lookRound). */
  private readonly lookingRound = new Map<string, string>();

  /** The character of `hotspot` looks round at the character of `toward`, or no longer (Renderer.lookRound). */
  lookRound(hotspot: string, toward: string | null): void {
    if (toward === null) this.lookingRound.delete(hotspot);
    else this.lookingRound.set(hotspot, toward);
  }

  /** The scene's own parts that are hotspots (`hit_<node>`), by hotspot id. */
  private readonly nodes = new Map<string, Object3D>();

  /** Entities on their way somewhere (a `move`), by hotspot id. */
  private readonly trips = new Map<string, Trip>();

  /**
   * Sends a placed entity from one scene point to another over `ms`: it faces the way it goes and
   * walks (an object with no walk clip just glides), then stands idle. Points may be off-screen.
   */
  moveEntity(
    hotspot: string,
    from: FloorPoint,
    to: FloorPoint,
    ms: number,
    via: readonly FloorPoint[] = [],
    run = false,
  ): void {
    // Coming in through a door, it goes on from there once it is through.
    if (this.trips.get(hotspot)?.door === "in") {
      this.afterTrip.set(hotspot, () =>
        this.moveEntity(hotspot, from, to, ms, via, run),
      );
      return;
    }
    if (this.goingOut.has(hotspot)) return;
    const object = this.entities.get(hotspot);
    const start = this.ground(from);
    const end = this.ground(to);
    if (!object || !start || !end) return;
    if (ms <= 0) {
      // A step of its rounds, or put somewhere: as the player's walk.
      if (
        start.distanceTo(this.lags.get(object)?.goal ?? object.position) > 1e-6
      ) {
        this.lags.delete(object);
        object.position.copy(start);
      }
      this.walkTo(object, end);
      return;
    }
    this.lags.delete(object);
    this.holds.delete(object);
    object.position.copy(start);
    // Sent somewhere by the story, it stops performing, and stands up from its seat first.
    this.performing.delete(hotspot);
    let standing = 0;
    if (
      this.sitting.delete(hotspot) ||
      (this.seated.has(hotspot) && this.actors.get(hotspot)?.sits)
    ) {
      this.seated.delete(hotspot);
      standing = this.actors.get(hotspot)?.sit(false) ?? 0;
    }
    // A character's way through its corners and bends (#494), eased in and out; an object glides straight.
    const corners = via
      .map((p) => this.ground(p))
      .filter((p): p is Vector3 => p !== null);
    const points = [start, ...corners, end];
    const lengths = [0];
    for (let i = 1; i < points.length; i++)
      lengths.push(lengths[i - 1]! + points[i]!.distanceTo(points[i - 1]!));
    this.turnAlong(object, points[1]!.clone().sub(start));
    this.actors.get(hotspot)?.play(run ? "run" : "walk");
    // Standing up first: the trip starts once it is up.
    this.trips.set(hotspot, {
      points,
      lengths,
      elapsed: -standing,
      ms,
      eased: this.characters.has(hotspot),
    });
  }

  /** The player ("player") or the placed entity of a hotspot. */
  private objectOf(who: string): Object3D | null {
    return who === "player" ? this.player : (this.entities.get(who) ?? null);
  }

  /** The scene's doors (schema 1.40), by hotspot. */
  private readonly doors = new Map<string, Door>();
  /** What waits for an entity's trip to end, by 'player' or hotspot. */
  private readonly afterTrip = new Map<string, () => void>();
  /** Who is on their way out through a door, by 'player' or hotspot: hidden once through. */
  private readonly goingOut = new Set<string>();

  /**
   * The player or a placed character goes through the door hotspot `door` (Renderer.through,
   * schema 1.40), its leaf swinging open as they do: `in` from behind it, along `path` (the door's
   * front, and on), DOOR_MS to the first point; `out` along `path` (once a trip it is on ends),
   * then DOOR_MS on to behind the door, a character out of sight at the end. A scene without the
   * door's leaf and the point behind it: in, from the first point; out, only hidden.
   */
  through(
    who: string,
    door: string,
    way: "in" | "out",
    path: readonly FloorPoint[],
    doorMs: number,
  ): void {
    const object = this.objectOf(who);
    if (!object) return;
    const parts = this.doors.get(door);
    const points = path
      .map((p) => this.ground(p))
      .filter((p): p is Vector3 => p !== null);
    if (way === "in") {
      if (this.trips.get(who)?.door === "in") return;
      this.goingOut.delete(who);
      this.afterTrip.delete(who);
      if (who !== "player") this.hidden.delete(who);
      object.visible = true;
      const start = parts?.spawn ?? points.shift();
      if (!start) return;
      this.lags.delete(object);
      this.holds.delete(object);
      object.position.copy(start);
      if (points.length === 0) return;
      this.openDoor(door, doorMs);
      const on = groundLength([points[0]!, ...points.slice(1)]);
      this.startTrip(
        who,
        object,
        [start, ...points],
        doorMs + (on / FROM_DOOR_MPS) * 1000,
        "in",
      );
      return;
    }
    if (this.goingOut.has(who)) return;
    this.goingOut.add(who);
    const go = () => {
      const from = object.position.clone();
      const way = [from, ...points, ...(parts?.spawn ? [parts.spawn] : [])];
      if (way.length < 2 || !parts?.spawn) {
        this.wentOut(who);
        return;
      }
      const ms =
        (groundLength(way.slice(0, -1)) / FROM_DOOR_MPS) * 1000 + doorMs;
      this.openDoor(door, ms);
      this.startTrip(who, object, way, ms, "out");
      // Pushing the door open as it goes (#500), with its arms over its walk.
      this.actors.get(who)?.gesture("open_door");
    };
    if (this.trips.has(who)) this.afterTrip.set(who, go);
    else go();
  }

  /** How long the clip of the player's or a character's model plays once, and when its hand meets what it reaches (Renderer.clipTiming). */
  clipTiming(
    who: string,
    clip: AnimationName,
  ): { ms: number; contactMs: number | null } | null {
    return this.actors.get(who)?.clipTiming(clip) ?? null;
  }

  /**
   * The clip the player reaches for the hotspot with (Renderer.reach, #500): the top of what draws
   * it (its `hit_<node>`, or its placed model), where what is on it is, as hit areas stand on the
   * floor, against the player's height above the floor under them: `pickup` below 0.35 of it,
   * `reach_mid` below 0.8, else `reach_high`.
   */
  reach(hotspot: string): "pickup" | "reach_mid" | "reach_high" | null {
    const object = this.nodes.get(hotspot) ?? this.entities.get(hotspot);
    const tall = this.actors.get("player")?.tall ?? 0;
    if (!object || !this.player || !(tall > 0)) return null;
    const box = new Box3().setFromObject(object);
    if (box.isEmpty()) return null;
    const share = (box.max.y - this.player.position.y) / tall;
    return share < 0.35 ? "pickup" : share < 0.8 ? "reach_mid" : "reach_high";
  }

  /** Someone gone out through a door: a character is out of sight (the player stays, the room changing). */
  private wentOut(who: string): void {
    if (!this.goingOut.delete(who) || who === "player") return;
    const object = this.entities.get(who);
    this.hidden.add(who);
    if (object) object.visible = false;
    if (this.hoveredOn === who) this.setHover(null);
  }

  private startTrip(
    who: string,
    object: Object3D,
    points: Vector3[],
    ms: number,
    door: "in" | "out",
  ): void {
    const lengths = [0];
    for (let i = 1; i < points.length; i++)
      lengths.push(lengths[i - 1]! + points[i]!.distanceTo(points[i - 1]!));
    this.turnAlong(object, points[1]!.clone().sub(points[0]!), true);
    this.actors.get(who)?.play("walk");
    this.trips.set(who, {
      points,
      lengths,
      elapsed: 0,
      ms: Math.max(1, ms),
      eased: true,
      door,
    });
  }

  /** The door opens now, and stays open `ms` and DOOR_STAYS_MS more before it shuts. */
  private openDoor(door: string, ms: number): void {
    const parts = this.doors.get(door);
    if (parts) parts.holdMs = Math.max(parts.holdMs, ms + DOOR_STAYS_MS);
  }

  /** Swings each door's leaf towards open while it is held open, else shut. */
  private swingDoors(dtMs: number): void {
    for (const door of this.doors.values()) {
      if (door.holdMs > 0) {
        door.holdMs = Math.max(0, door.holdMs - dtMs);
        door.open = Math.min(1, door.open + dtMs / DOOR_OPEN_MS);
      } else if (door.open > 0) {
        door.open = Math.max(0, door.open - dtMs / DOOR_CLOSE_MS);
      }
      if (!door.leaf) continue;
      const eased = 1 - (1 - door.open) * (1 - door.open);
      door.leaf.quaternion
        .copy(door.shut)
        .multiply(
          new Quaternion().setFromAxisAngle(UP_AXIS, (eased * Math.PI) / 2),
        );
    }
  }

  /**
   * Every trip `dtMs` further on (Infinity: to its end); those at their end done, and what waited
   * for them (a walk on from a door, a way out through one) started.
   */
  private advanceTrips(dtMs: number): void {
    const done: string[] = [];
    for (const [hotspot, trip] of this.trips) {
      const object = this.objectOf(hotspot);
      trip.elapsed += dtMs;
      const t = Math.min(1, Math.max(0, trip.elapsed / trip.ms));
      if (object) this.alongTrip(object, trip, t);
      if (t >= 1) {
        this.trips.delete(hotspot);
        this.actors.get(hotspot)?.play(this.arriving.get(hotspot) ?? "idle");
        this.arriving.delete(hotspot);
        if (trip.door === "out") this.wentOut(hotspot);
        done.push(hotspot);
      }
    }
    for (const hotspot of done) {
      const after = this.afterTrip.get(hotspot);
      this.afterTrip.delete(hotspot);
      after?.();
    }
  }

  /**
   * Every walk, glide and way through a door under way is over at once (Renderer.hurry: a skipped
   * cutscene wait): each is where its way ends, and what waited for it goes and is over too.
   */
  hurry(): void {
    for (let i = 0; i < HURRY_ROUNDS && this.trips.size > 0; i++)
      this.advanceTrips(Number.POSITIVE_INFINITY);
    this.clearSmoke();
  }

  private clearSmoke(): void {
    this.cloud?.dispose();
    this.cloud = null;
  }

  /** Advances every clip, trip, gaze, blink, ambient prop/light/particle motion, hover pulse, walk ring, and camera move by `dtMs`. */
  animate(dtMs: number): void {
    // Undo the previous frame's additive gaze before animation mixers update bones so unkeyed rigs never accumulate.
    if (this.gazeBone && (this.gazeYaw !== 0 || this.gazePitch !== 0)) {
      this.gazeBone.quaternion.multiply(
        this.gazeTmpQuat.copy(this.gazeApplied).invert(),
      );
      this.gazeApplied.identity();
    }
    // The glances went on over the twists, so they come off first.
    this.unglance();
    this.untwist();
    for (const actor of this.actors.values()) actor.update(dtMs / 1000);
    this.standAll(dtMs);
    for (const [hotspot, toward] of this.lookingRound) this.face(hotspot, toward);
    this.twistAll(dtMs);
    this.advanceTrips(dtMs);
    this.swingDoors(dtMs);
    this.turnAll(dtMs);
    this.updateContactShadows();
    this.pace(dtMs);
    this.changeFaces(dtMs);
    this.blinkFaces(dtMs);
    this.talkFaces(dtMs);
    this.updateGaze(dtMs);
    this.glanceAll(dtMs);
    this.pulseHover(dtMs);
    this.pulseWalkRing(dtMs);
    this.ambientTimeS += dtMs / 1000;
    this.shimmerGlows();
    this.animateDoomBelt(dtMs);
    this.animateSeenEyes(dtMs);
    this.animateTazBuild(dtMs);
    this.animateProps(dtMs);
    this.followPlayer(dtMs);
    this.partCrowd(dtMs);
    this.watchFace(dtMs);
    this.aimView(dtMs);
    this.clearLens(dtMs);
    this.updateParticles(dtMs);
    if (this.party && !stillness()) partyLights(this.ambientTimeS, this.view.position.x);
  }

  /** Whether it is lit for a party (schema 1.100): coloured lights go round the floor. */
  private readonly party: boolean;

  /** Where each actor stood when last drawn, and how fast it has been going over the ground since, in m/s (smoothed). */
  private readonly strides = new Map<string, { at: Vector3; mps: number }>();

  /**
   * Each actor's walk and run keep their feet to the floor (#492): its pace over the ground, as it
   * was moved since it was last drawn (by the rules' walk, its rounds or a cutscene's move), sets
   * how fast its clip plays. A jump (put somewhere, a room shown) is not a pace.
   */
  private pace(dtMs: number): void {
    if (dtMs <= 0) return;
    for (const [who, actor] of this.actors) {
      const at = actor.object.position;
      const last = this.strides.get(who);
      if (!last) {
        this.strides.set(who, { at: at.clone(), mps: 0 });
        continue;
      }
      const mps =
        Math.hypot(at.x - last.at.x, at.z - last.at.z) / (dtMs / 1000);
      last.at.copy(at);
      if (mps > MAX_PACE) continue;
      // Starting to walk from rest: match ground speed immediately so feet don't skate on the first steps.
      if (last.mps < 0.05 && mps > 0.2) last.mps = mps;
      else last.mps += (mps - last.mps) * Math.min(1, dtMs / PACE_SMOOTH_MS);
      if (last.mps > STROLLING_MPS) this.strollers.add(who);
      // Turning on the spot (#493), it steps round at half its walk's own rate.
      if (this.lags.get(actor.object)?.turning)
        actor.setPace((actor.clipSpeed("walk") ?? 0) * 0.5);
      else actor.setPace(last.mps);
    }
  }

  /** How fast this actor has been going over the ground lately, in m/s (for tests). */
  groundSpeed(who: string): number {
    return this.strides.get(who)?.mps ?? 0;
  }

  /** The way the player or an entity faces, and the ground speed its feet keep to (Renderer.motion). */
  motion(who: string): { yaw: number; stride: number } | null {
    const actor = this.actors.get(who);
    if (!actor) return null;
    return { yaw: actor.object.rotation.y, stride: actor.stride };
  }

  /** Room ambient particles and performance musical-note emitter (for inspection and tests). */
  get particleSystem(): RoomParticles {
    return this.particles;
  }

  /** Advances room ambient emitters and feeds active stage performers into the musical-note emitter. */
  private updateParticles(dtMs: number): void {
    this.performerSources.length = 0;
    for (const [who, actor] of this.actors) {
      // A stage loop that is all arms (`strum`, `keys`) plays over a standing idle, in the upper body (#496).
      const clip = isPerformanceClip(actor.clip) ? actor.clip : actor.upper;
      if (!isPerformanceClip(clip) || !actor.object.visible) continue;
      this.performerSources.push({
        id: who,
        clip,
        origin: this.noteOrigin(actor.object, clip),
      });
    }
    // A crowd singing along: a few of its fans at a time sing out notes, and it sways.
    for (const [who, crowd] of this.crowds) {
      crowd.update(dtMs);
      crowd.voices().forEach((origin, k) => this.performerSources.push({ id: `${who}:${k}`, clip: "sing", origin }));
    }
    this.particles.update(dtMs, this.performerSources, this.view.quaternion);
    this.cloud?.update(dtMs, this.view.quaternion);
    if (this.cloud?.over) this.clearSmoke();
  }

  /** World-space spawn anchor for a performer's musical notes (near head for singing, instrument/head for playing). */
  private noteOrigin(model: Object3D, clip: PerformanceClip): Vector3 {
    const head = this.head(model);
    if (clip === "sing") return head.add(new Vector3(0, 0.06, 0));
    const hand = model.getObjectByName("anchor_hand_r");
    if (hand) return hand.getWorldPosition(new Vector3()).lerp(head, 0.55);
    return head.add(new Vector3(0, -0.18, 0));
  }

  /** Currently hovered hotspot id, if any. */
  get hovered(): string | null {
    return this.hoveredOn;
  }

  /** Current protagonist head-tracking angles in radians (for tests). */
  get playerGaze(): { yaw: number; pitch: number } {
    return { yaw: this.gazeYaw, pitch: this.gazePitch };
  }

  /**
   * The character of `hotspot` turns its head to the player ("player") or another character, or
   * with null back to straight ahead (Renderer.glance, #731). A model without a `head` bone doesn't.
   */
  glance(hotspot: string, toward: string | null): void {
    const glance = this.glances.get(hotspot);
    if (glance) {
      glance.toward = toward === hotspot ? null : toward;
      return;
    }
    const object = this.entities.get(hotspot);
    if (
      toward === null ||
      toward === hotspot ||
      !object ||
      !this.characters.has(hotspot)
    )
      return;
    const bone = object.getObjectByName("head");
    if (bone)
      this.glances.set(hotspot, {
        toward,
        bone,
        yaw: 0,
        pitch: 0,
        applied: new Quaternion(),
      });
  }

  /** How far the head of the character of `hotspot` is turned by its glance now, in radians (for tests). */
  glanceOf(
    hotspot: string,
  ): { toward: string | null; yaw: number; pitch: number } | null {
    const glance = this.glances.get(hotspot);
    return glance
      ? { toward: glance.toward, yaw: glance.yaw, pitch: glance.pitch }
      : null;
  }

  /** Takes off the glances turned last frame, before the clips pose the bones afresh. */
  private unglance(): void {
    for (const glance of this.glances.values()) {
      glance.bone.quaternion.multiply(
        this.gazeTmpQuat.copy(glance.applied).invert(),
      );
      glance.applied.identity();
    }
  }

  /**
   * Eases each glancing character's head toward whom it glances at (#731), as `updateGaze` does
   * the player's: the turn from where its body (and a seated twist) faces to the other's head,
   * clamped to GLANCE_MAX_YAW and GLANCE_MAX_PITCH (from level, whatever the clip does); nobody behind it, hidden or on its way
   * somewhere. Back at straight ahead with no one to look at, it is forgotten.
   */
  private glanceAll(dtMs: number): void {
    const k = dtMs > 0 ? 1 - Math.exp(-dtMs / GLANCE_MS) : 0;
    for (const [hotspot, glance] of this.glances) {
      const object = this.entities.get(hotspot);
      let targetYaw = 0;
      let targetPitch = 0;
      const other =
        glance.toward === null
          ? null
          : glance.toward === "player"
            ? this.player?.visible
              ? this.player
              : null
            : this.hidden.has(glance.toward)
              ? null
              : (this.entities.get(glance.toward) ?? null);
      if (
        object &&
        other &&
        other !== object &&
        object.visible &&
        !this.hidden.has(hotspot) &&
        !this.trips.has(hotspot)
      ) {
        const focus = this.head(other);
        const from = glance.bone.getWorldPosition(new Vector3());
        const local = focus
          .sub(from)
          .applyQuaternion(
            object.getWorldQuaternion(new Quaternion()).invert(),
          );
        if (local.lengthSq() > 1e-4) {
          // A seated character's chest and head already twist toward whom it talks with (#496).
          const rawYaw = turnBetween(
            this.twists.get(hotspot)?.now ?? 0,
            Math.atan2(local.x, local.z),
          );
          if (Math.abs(rawYaw) < GAZE_BEHIND_CUTOFF) {
            targetYaw = MathUtils.clamp(
              rawYaw,
              -GLANCE_MAX_YAW,
              GLANCE_MAX_YAW,
            );
            const horiz = Math.hypot(local.x, local.z);
            const up = MathUtils.clamp(
              Math.atan2(local.y, Math.max(horiz, 0.05)),
              -GLANCE_MAX_PITCH,
              GLANCE_MAX_PITCH,
            );
            // A clip may hold the head up already (a crow's `sit`, 27 degrees): looking up at a taller
            // cat on top of that had its beak at the ceiling, so the glance makes up the difference.
            const ahead = new Vector3(0, 0, 1)
              .applyQuaternion(glance.bone.getWorldQuaternion(new Quaternion()))
              .applyQuaternion(object.getWorldQuaternion(new Quaternion()).invert());
            targetPitch = Math.asin(MathUtils.clamp(ahead.y, -1, 1)) - up;
          }
        }
      }
      glance.yaw = MathUtils.lerp(glance.yaw, targetYaw, k);
      glance.pitch = MathUtils.lerp(glance.pitch, targetPitch, k);
      if (targetYaw === 0 && Math.abs(glance.yaw) < 1e-4) glance.yaw = 0;
      if (targetPitch === 0 && Math.abs(glance.pitch) < 1e-4) glance.pitch = 0;
      if (glance.yaw === 0 && glance.pitch === 0) {
        if (glance.toward === null || !object) this.glances.delete(hotspot);
        continue;
      }
      this.gazeTmpEuler.set(glance.pitch, glance.yaw, 0, "YXZ");
      glance.applied.setFromEuler(this.gazeTmpEuler);
      glance.bone.quaternion.multiply(glance.applied);
    }
  }

  /**
   * Subtly highlights a hovered interactive prop or character by lifting its own colours, keeping
   * their hue (no outlines, matching STYLE.md), back as they were on leave. Clones shared MeshToonMaterials lazily once per mesh so
   * hovering one copy never lights up a sibling instance.
   */
  setHover(hotspot: string | null): void {
    if (hotspot === this.hoveredOn) return;
    for (const { material, color } of this.hoveredMaterials)
      material.color.copy(color);
    this.hoveredMaterials = [];
    this.hoverElapsed = 0;
    this.hoveredOn = hotspot;
    if (hotspot === null || this.hidden.has(hotspot)) return;
    const roots = [this.hotspots.get(hotspot), this.areas.get(hotspot)].filter(
      (o): o is Object3D => o !== undefined,
    );
    const seen = new Set<MeshToonMaterial>();
    for (const root of roots) {
      root.traverse((object) => {
        if (!(object instanceof Mesh)) return;
        for (
          let o: Object3D | null = object;
          o && o !== root.parent;
          o = o.parent
        ) {
          if (o.name.startsWith(PROXY) || o.name.startsWith("mirror_")) return;
        }
        const own = (mat: unknown): unknown => {
          if (!(mat instanceof MeshToonMaterial)) return mat;
          const owned = this.hoverClones.has(mat) ? mat : mat.clone();
          this.hoverClones.add(owned);
          if (!seen.has(owned)) {
            seen.add(owned);
            this.hoveredMaterials.push({
              material: owned,
              color: owned.color.clone(),
            });
            lift(owned, owned.color.clone(), HOVER_BRIGHTER);
          }
          return owned;
        };
        if (Array.isArray(object.material))
          object.material = object.material.map(own) as typeof object.material;
        else object.material = own(object.material) as typeof object.material;
      });
    }
  }

  /** Softly breathes the hovered lift so pointed props feel responsive and alive. */
  private pulseHover(dtMs: number): void {
    if (this.hoveredMaterials.length === 0 || dtMs <= 0) return;
    this.hoverElapsed += dtMs / 1000;
    const brighter =
      HOVER_BRIGHTER + HOVER_PULSE * Math.sin(this.hoverElapsed * 4.5);
    for (const { material, color } of this.hoveredMaterials)
      lift(material, color, brighter);
  }

  /**
   * Smoothly turns Paws's `head` bone toward whichever interactive prop or character the player
   * hovers over (classic point-and-click gaze tracking), or the Doomscroll station he reads, easing back to neutral when idle or in
   * close-ups/zooms.
   */
  private updateGaze(dtMs: number): void {
    if (!this.player || !this.gazeBone) return;
    let targetYaw = 0;
    let targetPitch = 0;
    // On the Doomscroll belt, the station he reads comes before the one pointed at.
    const gazedOn = this.watchedStation() ?? this.hoveredOn;
    if (
      this.player.visible &&
      gazedOn !== null &&
      !this.hidden.has(gazedOn) &&
      this.closeUpOn === null &&
      this.zoomOn === null
    ) {
      const target = this.hotspots.get(gazedOn);
      if (target && target !== this.player) {
        let focus: Vector3 | null = null;
        if (this.characters.has(gazedOn)) {
          focus = this.head(target);
        } else {
          target.updateMatrixWorld(true);
          const box = new Box3().setFromObject(target);
          if (!box.isEmpty()) focus = box.getCenter(new Vector3());
        }
        if (focus) {
          this.player.updateMatrixWorld(true);
          const headWorld = this.gazeBone.getWorldPosition(new Vector3());
          const invPlayer = this.player
            .getWorldQuaternion(new Quaternion())
            .invert();
          const local = focus.sub(headWorld).applyQuaternion(invPlayer);
          if (local.lengthSq() > 1e-4) {
            const rawYaw = Math.atan2(local.x, local.z);
            if (Math.abs(rawYaw) < GAZE_BEHIND_CUTOFF) {
              targetYaw = MathUtils.clamp(rawYaw, -GAZE_MAX_YAW, GAZE_MAX_YAW);
              const horiz = Math.hypot(local.x, local.z);
              targetPitch = MathUtils.clamp(
                -Math.atan2(local.y, Math.max(horiz, 0.05)),
                -GAZE_MAX_PITCH,
                GAZE_MAX_PITCH,
              );
            }
          }
        }
      }
    }
    const k = dtMs > 0 ? 1 - Math.exp(-dtMs / GAZE_MS) : 0;
    this.gazeYaw = MathUtils.lerp(this.gazeYaw, targetYaw, k);
    this.gazePitch = MathUtils.lerp(this.gazePitch, targetPitch, k);
    if (targetYaw === 0 && Math.abs(this.gazeYaw) < 1e-4) this.gazeYaw = 0;
    if (targetPitch === 0 && Math.abs(this.gazePitch) < 1e-4)
      this.gazePitch = 0;
    if (this.gazeYaw !== 0 || this.gazePitch !== 0) {
      this.gazeTmpEuler.set(this.gazePitch, this.gazeYaw, 0, "YXZ");
      this.gazeApplied.setFromEuler(this.gazeTmpEuler);
      this.gazeBone.quaternion.multiply(this.gazeApplied);
    } else {
      this.gazeApplied.identity();
    }
  }

  /** Clones room-owned self-lit bulb/screen/neon materials once so they can softly shimmer without mutating shared templates. */
  private initGlowShimmers(model: Object3D): void {
    const cloned = new Map<MeshBasicMaterial, MeshBasicMaterial>();
    model.traverse((object) => {
      if (!(object instanceof Mesh)) return;
      const own = (mat: unknown): unknown => {
        if (!(mat instanceof MeshBasicMaterial)) return mat;
        const baseName = mat.name.split(".")[0] ?? "";
        if (!SHIMMER_MATERIALS.has(baseName)) return mat;
        let owned = cloned.get(mat);
        if (!owned) {
          owned = mat.clone();
          cloned.set(mat, owned);
          const seed = seedOf(mat.name || baseName);
          this.glowShimmers.push({
            material: owned,
            base: owned.color.clone(),
            phase: seed * Math.PI * 2,
            speed: 1.9 + seed * 1.1,
          });
        }
        return owned;
      };
      if (Array.isArray(object.material))
        object.material = object.material.map(own) as typeof object.material;
      else object.material = own(object.material) as typeof object.material;
    });
  }

  /** Applies an ultra-subtle (±3.5%) warm hum to active bulbs, lamps, neon, and online UI screens. */
  private shimmerGlows(): void {
    for (const entry of this.glowShimmers) {
      const factor =
        1 + 0.035 * Math.sin(this.ambientTimeS * entry.speed + entry.phase);
      entry.material.color.copy(entry.base).multiplyScalar(factor);
    }
  }

  /** Finds freestanding ambient animated scene props (such as the spinning `hit_stories` carousel rack). */
  private initAmbientProps(model: Object3D): void {
    const stories = model.getObjectByName("hit_stories");
    if (!stories) return;
    stories.updateMatrixWorld(true);
    const box = new Box3().setFromObject(stories);
    if (box.isEmpty()) return;
    const center = box.getCenter(new Vector3());
    const pivot = new Vector3(center.x, box.min.y, center.z);
    if (stories.parent) stories.parent.worldToLocal(pivot);
    this.storiesRack = {
      node: stories,
      pivot,
      angle: 0,
      baseQuat: stories.quaternion.clone(),
      basePos: stories.position.clone(),
      scrollX: 0,
      scrollScale: 1,
    };
  }

  /** Whether this room runs continuous world animation (such as Doomscroll belt or Taz build whirlwind). */
  get hasContinuousMotion(): boolean {
    return this.doomBelt !== null || this.tazBuild !== null;
  }

  /** Finds optional Day/Night (`sky_day`) backdrop node in `feed` for Moon ↔ Sun toggling. */
  private initDayMode(model: Object3D): void {
    const sky = model.getObjectByName("sky_day") ?? null;
    if (!sky) return;
    sky.visible = false;
    const baseLights: { light: Light; intensity: number; color: Color }[] = [];
    this.scene.traverse((obj) => {
      if (obj instanceof DirectionalLight || obj instanceof AmbientLight || obj instanceof HemisphereLight) {
        baseLights.push({ light: obj, intensity: obj.intensity, color: obj.color.clone() });
      }
    });
    this.dayModeNodes = { sun: null, sky, baseLights };
  }

  /** Flips The Bird Place between cozy Dark Mode (dusk/night) and bright Light Mode (sun on!). */
  setDayMode(day: boolean): void {
    const dm = this.dayModeNodes;
    if (!dm) return;
    if (dm.sun) dm.sun.visible = day;
    if (dm.sky) dm.sky.visible = day;
    for (const entry of dm.baseLights) {
      if (day) {
        entry.light.intensity = entry.intensity * 1.48;
        entry.light.color.copy(entry.color).lerp(new Color(0xfff5d6), 0.55);
      } else {
        entry.light.intensity = entry.intensity;
        entry.light.color.copy(entry.color);
      }
    }
  }

  /** Spawns a cartoon Taz-Devil dust whirlwind over the Bird Place Band Page corner as Paws builds it. */
  playTazBuild(): void {
    this.disposeTazBuild();
    const group = new Group();
    group.name = "taz-build-whirlwind";
    const originX = 1.66;
    const originZ = -1.25;
    group.position.set(originX, 0, originZ);

    const geometries: { dispose(): void }[] = [];
    const materials: { dispose(): void }[] = [];
    const cones: { mesh: Mesh; speed: number; baseY: number }[] = [];
    const rings: { mesh: Mesh; speed: number; tilt: number }[] = [];
    const debris: { mesh: Mesh; radius: number; height: number; phase: number; speed: number }[] = [];

    const funnelSpecs = [
      { top: 0.42, bottom: 0.14, h: 0.65, y: 0.34, color: 0xe6dac4, opacity: 0.86, speed: 22 },
      { top: 0.72, bottom: 0.36, h: 0.85, y: 1.02, color: 0xd9cbb2, opacity: 0.78, speed: -26 },
      { top: 1.04, bottom: 0.62, h: 0.85, y: 1.76, color: 0xc9dbe3, opacity: 0.66, speed: 20 },
    ];
    for (const spec of funnelSpecs) {
      const geo = new CylinderGeometry(spec.top, spec.bottom, spec.h, 14, 1, true);
      const mat = new MeshBasicMaterial({
        color: spec.color,
        transparent: true,
        opacity: spec.opacity,
        side: DoubleSide,
        depthWrite: false,
      });
      geometries.push(geo);
      materials.push(mat);
      const mesh = new Mesh(geo, mat);
      mesh.position.y = spec.y;
      group.add(mesh);
      cones.push({ mesh, speed: spec.speed, baseY: spec.y });
    }

    for (let i = 0; i < 5; i++) {
      const r = 0.28 + i * 0.18;
      const geo = new TorusGeometry(r, 0.036, 6, 20);
      const mat = new MeshBasicMaterial({
        color: i % 2 === 0 ? 0xf5ecd9 : 0x6fd8e6,
        transparent: true,
        opacity: 0.85,
      });
      geometries.push(geo);
      materials.push(mat);
      const mesh = new Mesh(geo, mat);
      mesh.position.y = 0.26 + i * 0.42;
      const tilt = (i % 2 === 0 ? 1 : -1) * 0.24;
      mesh.rotation.x = Math.PI / 2 + tilt;
      group.add(mesh);
      rings.push({ mesh, speed: (i % 2 === 0 ? 1 : -1) * (18 + i * 3), tilt });
    }

    const plankGeo = new BoxGeometry(0.32, 0.06, 0.04);
    const sparkGeo = new BoxGeometry(0.08, 0.08, 0.08);
    const featherGeo = new BoxGeometry(0.14, 0.05, 0.02);
    geometries.push(plankGeo, sparkGeo, featherGeo);
    const plankMat = new MeshBasicMaterial({ color: 0x8d5b36 });
    const sparkMat = new MeshBasicMaterial({ color: 0xf4cf6b });
    const featherMat = new MeshBasicMaterial({ color: 0x4f91cc });
    materials.push(plankMat, sparkMat, featherMat);

    for (let i = 0; i < 14; i++) {
      const kind = i % 3;
      const geo = kind === 0 ? plankGeo : kind === 1 ? sparkGeo : featherGeo;
      const mat = kind === 0 ? plankMat : kind === 1 ? sparkMat : featherMat;
      const mesh = new Mesh(geo, mat);
      const radius = 0.48 + (i % 5) * 0.19;
      const height = 0.32 + (i / 14) * 1.85;
      const phase = (i * Math.PI * 2) / 14;
      const speed = (i % 2 === 0 ? 1 : -1) * (11 + (i % 4) * 3.5);
      group.add(mesh);
      debris.push({ mesh, radius, height, phase, speed });
    }

    const targets: { node: Object3D; basePos: Vector3 }[] = [];
    for (const id of ["page", "likes", "troll"]) {
      const node = this.hotspots.get(id);
      if (node) {
        targets.push({ node, basePos: node.position.clone() });
        node.scale.setScalar(0.001);
      }
    }

    this.scene.add(group);
    this.tazBuild = {
      group,
      cones,
      rings,
      debris,
      geometries,
      materials,
      targets,
      playerOrigin: this.player ? this.player.position.clone() : null,
      playerRotY: this.player ? this.player.rotation.y : 0,
      elapsedS: 0,
      durationS: 1.5,
    };
  }

  private disposeTazBuild(): void {
    const taz = this.tazBuild;
    if (!taz) return;
    for (const { node, basePos } of taz.targets) {
      node.scale.set(1, 1, 1);
      node.position.copy(basePos);
    }
    if (this.player && taz.playerOrigin) {
      this.player.position.copy(taz.playerOrigin);
      this.player.rotation.y = taz.playerRotY;
    }
    taz.group.removeFromParent();
    for (const g of taz.geometries) g.dispose();
    for (const m of taz.materials) m.dispose();
    this.tazBuild = null;
  }

  private animateTazBuild(dtMs: number): void {
    const taz = this.tazBuild;
    if (!taz || dtMs <= 0) return;
    const dtS = Math.min(dtMs / 1000, 0.1);
    taz.elapsedS += dtS;
    const t = Math.min(1, taz.elapsedS / taz.durationS);
    if (t >= 1) {
      this.disposeTazBuild();
      return;
    }

    const envelope = t < 0.15 ? t / 0.15 : t > 0.78 ? Math.max(0, (1 - t) / 0.22) : 1;
    const sweepX = 1.66 + Math.sin(taz.elapsedS * 14.5) * 0.62 * envelope;
    const sweepZ = -1.25 + Math.cos(taz.elapsedS * 11.0) * 0.22 * envelope;
    taz.group.position.set(sweepX, 0, sweepZ);
    const scaleXZ = Math.max(0.05, envelope * (0.94 + 0.14 * Math.sin(taz.elapsedS * 28)));
    const scaleY = Math.max(0.05, envelope * (1.02 + 0.10 * Math.cos(taz.elapsedS * 22)));
    taz.group.scale.set(scaleXZ, scaleY, scaleXZ);

    for (const c of taz.cones) {
      c.mesh.rotation.y += c.speed * dtS;
      c.mesh.position.x = Math.sin(taz.elapsedS * 20 + c.baseY * 3) * 0.08;
    }
    for (const r of taz.rings) {
      r.mesh.rotation.z += r.speed * dtS;
      r.mesh.rotation.x = Math.PI / 2 + r.tilt * Math.cos(taz.elapsedS * 16);
    }
    for (const d of taz.debris) {
      const a = d.phase + taz.elapsedS * d.speed;
      const expand = t > 0.72 ? 1 + ((t - 0.72) / 0.28) * 0.9 : 1;
      d.mesh.position.set(
        Math.cos(a) * d.radius * expand,
        d.height + Math.sin(a * 1.7) * 0.14,
        Math.sin(a) * d.radius * expand,
      );
      d.mesh.rotation.x += 12 * dtS;
      d.mesh.rotation.y += 16 * dtS;
    }

    if (this.player && taz.playerOrigin) {
      if (t < 0.76) {
        this.player.position.set(sweepX, 0, Math.min(-0.32, sweepZ + 0.35));
        this.player.rotation.y += 24 * dtS;
      } else {
        const settle = Math.min(1, (t - 0.76) / 0.20);
        this.player.position.lerpVectors(this.player.position, taz.playerOrigin, settle);
        this.player.rotation.y = MathUtils.lerp(this.player.rotation.y, taz.playerRotY, settle);
      }
    }

    if (t >= 0.42) {
      const p = Math.min(1, (t - 0.42) / 0.38);
      const bounce = p >= 1 ? 1 : 1 - Math.pow(2, -9 * p) * Math.cos(p * Math.PI * 2.4);
      const sx = Math.max(0.01, 1 + (1 - bounce) * 0.22);
      const sy = Math.max(0.01, bounce);
      for (const { node, basePos } of taz.targets) {
        node.scale.set(sx, sy, sx);
        node.position.copy(basePos);
      }
    }
  }

  /** Sets the Doomscroll travelator speed multiplier (1.0 normal, faster in Act 3 climax). */
  setDoomSpeed(speed: number): void {
    this.doomSpeed = Number.isFinite(speed) && speed > 0 ? speed : 1;
  }

  /**
   * A live floor point right beside a scrolling Doomscroll station, or where a `walker` setting off
   * now meets it; null for static hotspots.
   */
  movingHotspotAt(hotspot: string, walker?: { at: FloorPoint; pace: number }): FloorPoint | null {
    const st = this.doomBelt?.stations.find((s) => s.id === hotspot && s.node.visible);
    if (!st) return null;
    const now = { x: st.pivot.x + st.offsetX, y: -0.52 };
    const spot = walker
      ? meetingPoint(now, { x: -DOOM_BELT_MPS * this.doomSpeed, y: 0 }, walker.at, walker.pace)
      : now;
    return { x: MathUtils.clamp(spot.x, -2.65, 2.95), y: spot.y };
  }

  /** Has Paws's head follow the station `hotspot` as it goes by; he walks on, and the belt scrolls on all the same. */
  setDoomWatch(hotspot: string | null): void {
    this.doomWatch = hotspot;
  }

  /** Finds the Doomscroll corridor's moving walkway chevrons and cycling feed stations (`art/blender/timeline.py`). */
  private initDoomBelt(model: Object3D): void {
    const chevrons = model.getObjectByName("belt_chevrons");
    if (!chevrons) return;
    model.updateMatrixWorld(true);
    const stationIds = ["grazers", "thread", "hashtag", "stories", "suggested"];
    const stations: NonNullable<typeof this.doomBelt>["stations"] = [];
    for (const id of stationIds) {
      const node = model.getObjectByName(`hit_${id}`);
      if (!node) continue;
      const box = new Box3().setFromObject(node);
      if (box.isEmpty()) continue;
      const center = box.getCenter(new Vector3());
      const pivot = new Vector3(center.x, box.min.y, center.z);
      if (node.parent) node.parent.worldToLocal(pivot);
      stations.push({
        id,
        node,
        basePos: node.position.clone(),
        pivot,
        offsetX: 0,
        scale: 1,
      });
    }
    this.doomBelt = {
      chevrons,
      chevronBaseX: chevrons.position.x,
      chevronPhase: 0,
      stations,
    };
  }

  /**
   * Drives the kinetic Doomscroll corridor (`timeline`):
   * - Belt chevrons scroll leftward toward the crimson DOOM doors.
   * - Feed exhibits glide leftward along the corridor, shrink as DOOM swallows them, and loop back from the right.
   * - Nothing the player does stops or slows it: not pointing at a station, clicking it or reading it.
   * - Paws continuously walks (or runs when `doomSpeed >= 1.5`) rightward against the belt, also while he
   *   looks at a station or talks: only his head turns after it.
   */
  private animateDoomBelt(dtMs: number): void {
    const belt = this.doomBelt;
    if (!belt || dtMs <= 0) return;
    const dtS = Math.min(dtMs / 1000, 0.1);
    const speed = this.doomSpeed;
    const beltMps = DOOM_BELT_MPS * speed;
    belt.chevronPhase = (belt.chevronPhase + beltMps * dtS) % 0.5;
    belt.chevrons.position.x = belt.chevronBaseX - belt.chevronPhase;

    const minX = -3.15;
    const maxX = 4.35;
    const span = maxX - minX;
    const stationStep = beltMps * dtS;
    for (const st of belt.stations) {
      if (!st.node.visible) continue;
      st.offsetX -= stationStep;
      let curX = st.pivot.x + st.offsetX;
      while (curX < minX) {
        st.offsetX += span;
        curX += span;
      }
      // Shrink cleanly as the DOOM doorway eats the exhibit right off the conveyor, and pop smoothly back in at the far right.
      let s = 1;
      if (curX < -2.52) {
        s = MathUtils.clamp((curX - minX) / (-2.52 - minX), 0.04, 1);
      } else if (curX > 3.78) {
        s = MathUtils.clamp((maxX - curX) / (maxX - 3.78), 0.06, 1);
      }
      st.scale = s;
      this.placeStation(st, st.offsetX, s);
    }

    const playerActor = this.actors.get("player");
    if (this.player && playerActor && this.treading() && !this.lags.has(this.player)) {
      const treadClip = this.treadClip();
      if (playerActor.clip !== treadClip) playerActor.play(treadClip);
      playerActor.setPace(Math.max(0.85, beltMps * 1.45));
      this.turn(this.player, Math.PI / 2);
    }
  }

  /** Whether Paws walks on the spot against the Doomscroll belt now: wherever he would stand idle, look or talk. */
  private treading(): boolean {
    const wanted = this.playerWantedClip;
    return (
      this.doomBelt !== null &&
      this.player?.visible === true &&
      (wanted === "idle" || wanted.startsWith("talk") || DOOM_GESTURES.has(wanted)) &&
      !this.trips.has("player") &&
      !this.sitting.has("player") &&
      this.closeUpOn === null &&
      this.zoomOn === null
    );
  }

  /** How Paws keeps up with the Doomscroll belt: at a run once it is fast. */
  private treadClip(): AnimationName {
    return this.doomSpeed >= 1.5 ? "run" : "walk";
  }

  /** The Doomscroll station Paws reads, while it is near enough for his head to follow; else null. */
  private watchedStation(): string | null {
    const st = this.doomBelt?.stations.find((s) => s.id === this.doomWatch && s.node.visible);
    if (!st || !this.player) return null;
    return Math.abs(st.pivot.x + st.offsetX - this.player.position.x) <= DOOM_WATCH_M ? st.id : null;
  }

  /** Stands a Doomscroll station `offsetX` along the belt from where the model has it, at `scale`. */
  private placeStation(
    st: NonNullable<typeof this.doomBelt>["stations"][number],
    offsetX: number,
    scale: number,
  ): void {
    const rack = this.storiesRack;
    if (rack && st.node === rack.node) {
      rack.scrollX = offsetX;
      rack.scrollScale = scale;
      this.placeRack(rack);
      return;
    }
    st.node.scale.setScalar(scale);
    st.node.position.set(
      st.basePos.x + (1 - scale) * st.pivot.x + offsetX,
      st.basePos.y,
      st.basePos.z + (1 - scale) * st.pivot.z,
    );
  }

  /**
   * Runs `draw` with the Doomscroll stations full size where the model has them, for a photo: the
   * belt never waits, so the one checked may be halfway into the DOOM doors by now.
   */
  withBeltLaidOut<T>(draw: () => T): T {
    const stations = this.doomBelt?.stations ?? [];
    for (const st of stations) this.placeStation(st, 0, 1);
    try {
      return draw();
    } finally {
      for (const st of stations) this.placeStation(st, st.offsetX, st.scale);
    }
  }

  /** Finds the `SEEN` CRT's separate `seen_pupils` mesh in `inbox` so the eyes can follow Paws. */
  private initSeenEyes(model: Object3D): void {
    const node = model.getObjectByName("seen_pupils");
    if (!node) return;
    model.updateMatrixWorld(true);
    const box = new Box3().setFromObject(node);
    if (box.isEmpty()) return;
    this.seenEyes = {
      node,
      basePos: node.position.clone(),
      centerWorld: box.getCenter(new Vector3()),
      curX: 0,
      curY: 0,
      initialized: false,
    };
  }

  /** Smoothly slides the `SEEN` CRT's pupils inside the eyes to stare directly at Paws wherever Paws walks or sits. */
  private animateSeenEyes(dtMs: number): void {
    const eyes = this.seenEyes;
    if (!eyes || !this.player || !this.player.visible) return;
    const targetX = MathUtils.clamp((this.player.position.x - eyes.centerWorld.x) / 3.4, -1, 1) * 0.066;
    const targetY = MathUtils.clamp((this.player.position.y + 1.15 - eyes.centerWorld.y) / 2.8, -1, 1) * 0.020;
    if (!eyes.initialized || dtMs <= 0) {
      eyes.curX = targetX;
      eyes.curY = targetY;
      eyes.initialized = true;
    } else {
      const k = 1 - Math.exp(-Math.min(dtMs / 1000, 0.1) * 12);
      eyes.curX += (targetX - eyes.curX) * k;
      eyes.curY += (targetY - eyes.curY) * k;
    }
    eyes.node.position.set(
      eyes.basePos.x + eyes.curX,
      eyes.basePos.y + eyes.curY,
      eyes.basePos.z,
    );
  }

  /** Drives subtle continuous prop motion (the spinning story rack). */
  private animateProps(dtMs: number): void {
    const rack = this.storiesRack;
    if (!rack || !rack.node.visible || dtMs <= 0) return;
    rack.angle =
      (rack.angle + STORIES_SPIN_RAD_S * (dtMs / 1000)) % (Math.PI * 2);
    this.placeRack(rack);
  }

  /** Stands the story rack as far round, and as far along the belt, as it is now. */
  private placeRack(rack: NonNullable<typeof this.storiesRack>): void {
    const q = this.gazeTmpQuat.setFromAxisAngle(UP_AXIS, rack.angle);
    const s = rack.scrollScale;
    rack.node.scale.setScalar(s);
    rack.node.quaternion.copy(q).multiply(rack.baseQuat);
    rack.node.position
      .copy(rack.basePos)
      .sub(rack.pivot)
      .multiplyScalar(s)
      .applyQuaternion(q)
      .add(rack.pivot);
    rack.node.position.x += rack.scrollX;
  }

  /** Places and pulses a crisp Sign-Gold ring on the floor where the player clicked/tapped to walk, with a concentric double-ring pulse when running. */
  showWalkTarget(at: FloorPoint, run = false): void {
    const point = this.ground(at);
    if (!point) return;
    if (!this.walkRing) {
      const geo = new RingGeometry(0.1, 0.155, 28);
      geo.rotateX(-Math.PI / 2);
      const mat = new MeshBasicMaterial({
        color: palette.signGold,
        transparent: true,
        opacity: 0.85,
        depthWrite: false,
        side: DoubleSide,
      });
      this.walkRing = new Mesh(geo, mat);
      this.walkRing.name = "walk_target_ring";
      this.walkRing.renderOrder = 2;
      this.scene.add(this.walkRing);
    }
    this.walkRing.position.set(point.x, point.y + 0.015, point.z);
    this.walkRing.scale.setScalar(run ? 0.55 : 0.65);
    this.walkRing.material.opacity = run ? 0.92 : 0.85;
    this.walkRing.visible = true;
    if (run) {
      if (!this.walkRingOuter) {
        const outerGeo = new RingGeometry(0.145, 0.185, 28);
        outerGeo.rotateX(-Math.PI / 2);
        const outerMat = new MeshBasicMaterial({
          color: palette.bulb,
          transparent: true,
          opacity: 0.75,
          depthWrite: false,
          side: DoubleSide,
        });
        this.walkRingOuter = new Mesh(outerGeo, outerMat);
        this.walkRingOuter.name = "walk_target_ring_outer";
        this.walkRingOuter.renderOrder = 2;
        this.scene.add(this.walkRingOuter);
      }
      this.walkRingOuter.position.set(point.x, point.y + 0.016, point.z);
      this.walkRingOuter.scale.setScalar(0.85);
      this.walkRingOuter.material.opacity = 0.75;
      this.walkRingOuter.visible = true;
    } else if (this.walkRingOuter) {
      this.walkRingOuter.visible = false;
    }
    this.walkPulse = { elapsed: 0, ms: run ? RUN_RING_MS : WALK_RING_MS, run };
  }

  /** Whether the floor walk-target ring is currently animating. */
  get walkTargetActive(): boolean {
    return this.walkPulse !== null;
  }

  /** Expands and fades out the floor walk-target ring (and outer ring when running). */
  private pulseWalkRing(dtMs: number): void {
    if (!this.walkPulse || !this.walkRing) return;
    this.walkPulse.elapsed += dtMs;
    const t = Math.min(1, this.walkPulse.elapsed / this.walkPulse.ms);
    const eased = 1 - (1 - t) * (1 - t);
    if (this.walkPulse.run) {
      this.walkRing.scale.setScalar(0.55 + 0.8 * eased);
      this.walkRing.material.opacity = 0.92 * (1 - t);
      if (this.walkRingOuter) {
        this.walkRingOuter.scale.setScalar(0.85 + 0.95 * eased);
        this.walkRingOuter.material.opacity = 0.75 * (1 - t);
      }
    } else {
      this.walkRing.scale.setScalar(0.65 + 0.7 * eased);
      this.walkRing.material.opacity = 0.85 * (1 - t);
    }
    if (t >= 1) {
      this.walkRing.visible = false;
      if (this.walkRingOuter) this.walkRingOuter.visible = false;
      this.walkPulse = null;
    }
  }

  /**
   * The player ("player") or the character of `hotspot` starts or stops saying a line: their mouth
   * flaps (face.ts `talkOpen`) while they talk, and shuts after.
   */
  setTalking(who: string, talking: boolean): void {
    if (talking) {
      if (!this.talking.has(who)) this.talking.set(who, 0);
      this.hushed.delete(who);
    } else if (this.talking.delete(who)) this.hushed.add(who);
  }

  /** How open the mouth of someone talking is now, or null when they are not talking (for tests). */
  talk(who: string): number | null {
    const ms = this.talking.get(who);
    return ms === undefined ? null : talkOpen(ms, seedOf(who));
  }

  /** Flaps the talking characters' mouths, and shuts the ones who stopped. */
  private talkFaces(dtMs: number): void {
    const modelOf = (who: string) => (who === "player" ? this.player : this.entities.get(who));
    for (const who of this.hushed) {
      const model = modelOf(who);
      if (model) setTalk(model, 0);
    }
    this.hushed.clear();
    for (const [who, ms] of this.talking) {
      this.talking.set(who, ms + dtMs);
      const model = modelOf(who);
      if (model) setTalk(model, talkOpen(ms + dtMs, seedOf(who)));
    }
  }

  /** Drives staggered natural eye blinks on neutral characters without interrupting expressions. */
  private blinkFaces(dtMs: number): void {
    for (const [who, state] of this.blinks) {
      const model = who === "player" ? this.player : this.entities.get(who);
      if (!model || !model.visible) continue;
      if (this.expression(who).shown !== "neutral") {
        setBlink(model, 0);
        continue;
      }
      state.elapsed += dtMs;
      if (state.elapsed < state.waitMs) continue;
      const into = state.elapsed - state.waitMs;
      if (into < BLINK_MS) {
        const w = 1 - Math.abs((into / BLINK_MS) * 2 - 1);
        setBlink(model, w);
      } else {
        setBlink(model, 0);
        state.elapsed = 0;
        state.count++;
        state.waitMs =
          BLINK_MIN_MS + seedOf(`${who}:${state.count}`) * BLINK_SPAN_MS;
      }
    }
  }

  /** Whether the view (or scrolling hotspots on a Doomscroll belt) moved in the last frame so DOM buttons stay aligned. */
  get panned(): boolean {
    return this.moved || this.doomBelt !== null;
  }

  /** Whether a wide room with a following camera still extends off-screen to the left or right. */
  panRoom(): { left: boolean; right: boolean } {
    if (!this.following) return { left: false, right: false };
    const home = this.camera.getWorldPosition(new Vector3()).x;
    const x = home + this.follow.x;
    const bounds = this.following.bounds ?? this.floorBounds();
    const eps = 0.25;
    return {
      left: x > bounds.minX + eps,
      right: x < bounds.maxX - eps,
    };
  }

  /**
   * Moves a following camera after the player by `dtMs` (FOLLOW_MS), or straight there with
   * Infinity: across while they are outside the middle DEAD_ZONE of the frame, and in depth (only
   * with z bounds) while their distance ahead strays DEAD_DEPTH from where `cam_main` frames the
   * floor's front, its position kept within the bounds. It keeps `cam_main`'s height, tilt and lens.
   */
  private followPlayer(dtMs: number): void {
    this.moved = false;
    if (!this.following || !this.player) return;
    const home = this.camera.getWorldPosition(new Vector3());
    const at = home.clone().add(this.follow);
    const quaternion = this.camera.getWorldQuaternion(new Quaternion());
    const across = new Vector3(1, 0, 0)
      .applyQuaternion(quaternion)
      .setY(0)
      .normalize();
    const ahead = new Vector3(0, 0, -1)
      .applyQuaternion(quaternion)
      .setY(0)
      .normalize();
    const to = this.player.position.clone().sub(at).setY(0);
    const side = to.dot(across);
    const depth = to.dot(ahead);
    const halfWidth =
      Math.max(depth, 0.5) *
      Math.tan(MathUtils.degToRad(this.camera.fov) / 2) *
      this.camera.aspect;
    const slack = DEAD_ZONE * halfWidth;
    const target = at
      .clone()
      .addScaledVector(across, side - MathUtils.clamp(side, -slack, slack));
    const bounds = this.following.bounds ?? this.floorBounds();
    if (bounds.minZ !== undefined && bounds.maxZ !== undefined) {
      const front = this.frontDepth();
      target.addScaledVector(
        ahead,
        depth - MathUtils.clamp(depth, front - DEAD_DEPTH, front + DEAD_DEPTH),
      );
      target.z = MathUtils.clamp(target.z, bounds.minZ, bounds.maxZ);
    } else {
      target.z = home.z;
    }
    target.x = MathUtils.clamp(target.x, bounds.minX, bounds.maxX);
    target.y = home.y;
    const k = dtMs === Infinity ? 1 : 1 - Math.exp(-dtMs / FOLLOW_MS);
    const next = at.lerp(target, k).sub(home);
    if (next.distanceToSquared(this.follow) < 1e-10) return;
    this.follow.copy(next);
    this.key.position.copy(this.keyHome).add(this.follow);
    this.key.target.position.copy(this.follow);
    this.key.updateMatrixWorld();
    this.key.target.updateMatrixWorld();
    this.moved = true;
  }

  /** A following camera's bounds when the room gives none: across the floor's width. */
  private floorBounds(): {
    minX: number;
    maxX: number;
    minZ?: number;
    maxZ?: number;
  } {
    const xs = this.walkable.map((p) => p.x);
    const home = this.camera.getWorldPosition(new Vector3()).x;
    return xs.length > 0
      ? { minX: Math.min(...xs), maxX: Math.max(...xs) }
      : { minX: home, maxX: home };
  }

  /** How far ahead along the ground `cam_main` sees the floor in the lower middle of its frame, where the player stands. */
  private frontDepth(): number {
    this.aim({ x: SCENE_WIDTH / 2, y: SCENE_HEIGHT * 0.85 });
    const height = this.floorMesh
      ? new Box3().setFromObject(this.floorMesh).max.y
      : 0;
    const hit = this.raycaster.ray.intersectPlane(
      new Plane(new Vector3(0, 1, 0), -height),
      new Vector3(),
    );
    const home = this.camera.getWorldPosition(new Vector3());
    const ahead = new Vector3(0, 0, -1)
      .applyQuaternion(this.camera.getWorldQuaternion(new Quaternion()))
      .setY(0)
      .normalize();
    return hit ? hit.sub(home).setY(0).dot(ahead) : 0;
  }

  /** The room's own view: `cam_main`, moved by a following camera. */
  private roomPose(): CameraPose {
    const own = pose(this.camera);
    own.position.add(this.follow);
    return own;
  }

  /** Whether the room is drawn in a close-up. */
  get closeUp(): boolean {
    return this.closeUpOn !== null;
  }

  /**
   * Frames the player and a placed character from behind the player's head, the two turned to
   * face each other (dialogue spec, "Close-up"), or with null the room's own view again. The view
   * cuts there. Without the player or the character drawn, it stays on the room. With `group`, a
   * talk with several characters at once, everyone in it is framed with the player (groupShot).
   */
  setCloseUp(hotspot: string | null, group?: readonly string[]): void {
    const on =
      hotspot !== null &&
      this.player?.visible &&
      this.entities.get(hotspot)?.visible
        ? hotspot
        : null;
    const drawn = on === null ? [] : (group ?? []).filter((id) => this.entities.get(id)?.visible);
    const all = drawn.length > 1 ? drawn : null;
    if (on === this.closeUpOn && String(all) === String(this.closeUpGroup)) return;
    const were = this.closeUpGroup ?? (this.closeUpOn !== null ? [this.closeUpOn] : []);
    this.closeUpOn = on;
    this.closeUpGroup = all;
    this.cameraAt = null;
    this.groupAt = null;
    // Out of the close-up, the characters turn back to where they look while idle.
    for (const was of were) this.rest(was);
    this.held = null;
    // Turns the two to each other first, so the close-up is held as they will stand; under a
    // zoom, which outranks it, no one turns (a performer on a stage keeps facing the crowd).
    if (on !== null && this.zoomOn === null) this.closeShot(on);
    // A cut, in and out, not a move (owner 2026-12-13): the view is at once where the shot is,
    // the lens shift for the drawer with it.
    this.shot = null;
    this.drift = null;
    this.cutAside = true;
    this.aimView(0);
    // The next frame reports the cut as a pan, so the hotspots' buttons are laid out again.
    this.cut = true;
  }

  /**
   * How much of the frame's height, from its top, a close-up has clear of the UI: 1 where the
   * conversation panel lies under the scene (a desktop), less on a phone, where it covers the
   * frame's foot. A close-up then frames the two's faces in that band. A change reframes it.
   */
  setBand(band: number): void {
    const clear = MathUtils.clamp(band, 0.2, 1);
    if (Math.abs(clear - this.band) < 1e-3) return;
    this.band = clear;
    this.groupAt = null;
    if (this.closeUpOn === null) return;
    this.held = null;
    this.drift = null;
    this.shot = { from: pose(this.view), elapsed: 0 };
  }

  /**
   * Moves the camera in on a hotspot of the room or the player ("player"), or with null back out
   * to whatever the view would be without it, over CUT_MS. A hotspot the room draws as nothing
   * (or the player out of the scene) is not zoomed on.
   */
  setZoom(hotspot: string | null, dolly?: number): void {
    const target = hotspot === null ? null : this.zoomTarget(hotspot);
    const on = target ? hotspot : null;
    if (
      on === this.zoomOn &&
      dolly === undefined &&
      this.dolly === null &&
      this.pull === null
    )
      return;
    this.pull = null;
    this.zoomOn = on;
    this.zoomAge = 0;
    // Back out the way it came in, round whoever it went round.
    const swept = on === null && this.zoomRound ? this.swept : null;
    this.zoomRound = undefined;
    this.swept = null;
    this.drift = null;
    this.dolly = null;
    // A zoom on someone is a performer's moment (a song on a stage, a face filling the frame): they
    // turn to the room's camera, the crowd, whichever way their last steps left them.
    const performer =
      on === "player"
        ? this.player
        : on !== null
          ? this.entities.get(on)
          : undefined;
    if (
      performer &&
      target &&
      !this.trips.has(on!) &&
      (on === "player" || this.characters.has(on!))
    ) {
      const toward = this.roomPose()
        .position.clone()
        .sub(performer.position)
        .setY(0);
      // A dolly zoom cuts straight to the face: turned already. A song's slow push turns them as it goes.
      this.turnAlong(performer, toward, dolly !== undefined);
    }
    if (target && dolly !== undefined) {
      // A dolly zoom cuts straight to the face, so the face is the same size from its first frame.
      const { subject, half } = this.faceOf(target);
      const room = this.roomPose().position;
      this.dolly = {
        shot: dollyShot(subject, room, half, dolly, subject.distanceTo(room)),
        elapsed: 0,
      };
      this.shot = null;
    } else {
      this.shot = { from: pose(this.view), elapsed: 0, ...(swept && { round: swept }) };
    }
    this.aimView(0);
  }

  /**
   * Pulls the view back from where it is to the scene's camera `cam_<shot>` over `ms`, eased in
   * and out, and holds it there until `setZoom(null)` (a `pullBack` effect): a reveal, such as
   * a stage turning out to stand at the end of a whole stadium. A scene without that camera keeps
   * its view.
   */
  setPullBack(shot: string, ms: number): void {
    const camera = this.model?.getObjectByName(`cam_${shot}`);
    if (!(camera instanceof PerspectiveCamera)) return;
    camera.updateMatrixWorld(true);
    this.zoomOn = null;
    this.zoomRound = undefined;
    this.swept = null;
    this.dolly = null;
    this.drift = null;
    this.shot = null;
    this.pull = { from: pose(this.view), to: pose(camera), ms, elapsed: 0 };
    this.aimView(0);
  }

  /**
   * A cloud of smoke hides the hotspots within `ms`, one after the other, then clears (a `smoke`
   * effect). A hotspot not drawn now gets none.
   */
  smoke(hotspots: readonly string[], ms: number): void {
    this.cloud?.dispose();
    const boxes = hotspots.flatMap((id) => {
      const target = this.hotspots.get(id);
      if (!target?.visible) return [];
      const box = new Box3().setFromObject(target);
      return box.isEmpty() ? [] : [box];
    });
    this.cloud = boxes.length > 0 ? new Smoke(boxes, ms, SMOKE_CLEAR_MS) : null;
    if (this.cloud) this.scene.add(this.cloud.group);
  }

  /** The cloud of smoke up now, if any (for tests). */
  get smokeCloud(): Smoke | null {
    return this.cloud;
  }

  /** Whether the view is in a `pullBack`, and how far along it is, 0 to 1 (for tests). */
  get pulledBack(): number | null {
    return this.pull ? Math.min(1, this.pull.elapsed / this.pull.ms) : null;
  }

  /** The dolly zoom the view is in, if any (for tests). */
  get dollyShot(): DollyShot | null {
    return this.dolly?.shot ?? null;
  }

  /**
   * The middle of a model's face, and half the height of a frame that holds the face: from its
   * eyes (the `eyes` material) when it has them, else from its head and height.
   */
  private faceOf(model: Object3D): { subject: Vector3; half: number } {
    model.updateMatrixWorld(true);
    let eyes: Object3D | null = null;
    model.traverse((o) => {
      if (
        !eyes &&
        o instanceof Mesh &&
        (o.material as { name?: string }).name === "eyes"
      )
        eyes = o;
    });
    const box = eyes ? new Box3().setFromObject(eyes) : new Box3();
    if (!box.isEmpty()) {
      const tall = box.max.y - box.min.y;
      return { subject: box.getCenter(new Vector3()), half: 3.6 * tall };
    }
    const whole = new Box3().setFromObject(model);
    const height = whole.isEmpty() ? 1 : whole.max.y - whole.min.y;
    return {
      subject: this.head(model).add(new Vector3(0, -0.12 * height, 0)),
      half: 0.16 * height,
    };
  }

  /**
   * The face of the player ("player") or the entity of `hotspot` changes to an expression over
   * EXPRESSION_MS: the one shown fades out, then the new one in (face.ts).
   */
  setExpression(who: string, expression: Expression): void {
    const model = who === "player" ? this.player : this.entities.get(who);
    if (!model) return;
    const face = this.faces.get(who) ?? {
      shown: "neutral" as Expression,
      weight: 0,
      wanted: expression,
    };
    face.wanted = expression;
    this.faces.set(who, face);
  }

  /** The expression on a face now and how much of it shows (for tests and the mirror). */
  expression(who: string): { shown: Expression; weight: number } {
    const face = this.faces.get(who);
    return face
      ? { shown: face.shown, weight: face.weight }
      : { shown: "neutral", weight: 0 };
  }

  /** Moves each face towards the expression asked for, by `dtMs`. */
  private changeFaces(dtMs: number): void {
    for (const [who, face] of this.faces) {
      const model = who === "player" ? this.player : this.entities.get(who);
      if (!model) continue;
      const step = EXPRESSION_MS > 0 ? dtMs / EXPRESSION_MS : 1;
      // From neutral straight into the new one; from another, out of it first.
      if (
        face.shown !== face.wanted &&
        (face.shown === "neutral" || face.weight === 0)
      )
        face.shown = face.wanted;
      if (face.shown !== face.wanted) {
        face.weight = Math.max(0, face.weight - step);
        if (face.weight === 0) face.shown = face.wanted;
      } else {
        face.weight = Math.min(1, face.weight + step);
      }
      showFace(model, face.shown, face.shown === "neutral" ? 0 : face.weight);
    }
  }

  /**
   * The player ("player") or the entity of `hotspot` holds `object`, or with null puts away what
   * they hold. Handheld props align `anchor_grip` to the holder's `anchor_hand_r`, or `anchor_hand_l`
   * while the right hand is `busy` (holdingHand) (with the grip's
   * axes aligned to the holder's facing frame, riding the right-hand bone so it swings naturally).
   * Two-handed props (declared by an `anchor_grip_front` node, a `two_handed` glTF custom
   * property, or the legacy instrument set — and rigs without `anchor_hand_r`) place their grip on
   * the holder's front, HOLD_DROP below `anchor_back` and as far in front as that is behind,
   * riding the chest bone. The holder's `carried_<name>` node for the object's model
   * (`object/<name>`) is hidden meanwhile.
   */
  hold(
    who: string,
    object: Object3D | null,
    model: string | null,
    state?: string,
  ): void {
    const holder = who === "player" ? this.player : this.entities.get(who);
    const was = this.holding.get(who);
    if (was) {
      was.object.removeFromParent();
      this.holding.delete(who);
      if (was.carried)
        was.carried.visible = this.carriedShown(who, was.carried);
    }
    // Standing or walking, a holder carries what it holds with its arms up (#496, #542, #582).
    const shortName = model?.split("/").pop() ?? null;
    this.actors.get(who)?.hold(Boolean(holder && object), shortName === "tray");
    if (!holder || !object) return;
    applyPropState(object, state) ??
      (state !== undefined ? applyPropState(object) : null);
    holder.updateMatrixWorld(true);
    const frontHeld = isFrontHeld(object, model);
    const hand = frontHeld ? null : holdingHand(holder);
    const back = holder.getObjectByName("anchor_back");
    const bone = (hand ? hand.parent : back?.parent) ?? holder;
    object.position.set(0, 0, 0);
    object.quaternion.identity();
    object.scale.set(1, 1, 1);
    object.updateMatrixWorld(true);
    const grip =
      object.getObjectByName("anchor_grip_front") ??
      object.getObjectByName("anchor_grip");
    const gripMatrix = grip ? grip.matrixWorld.clone() : wallHungGrip(object);
    let target: Matrix4;
    if (hand) {
      const handWorld = hand.getWorldPosition(new Vector3());
      const holderQuat = holder.getWorldQuaternion(new Quaternion());
      const holderScale = holder.getWorldScale(new Vector3());
      target = new Matrix4().compose(handWorld, holderQuat, holderScale);
    } else {
      const behind = back
        ? holder.worldToLocal(back.getWorldPosition(new Vector3()))
        : new Vector3(0, 0.5, -0.1);
      const front = new Vector3(0, behind.y - HOLD_DROP, -behind.z);
      target = holder.matrixWorld
        .clone()
        .multiply(new Matrix4().makeTranslation(front));
    }
    const world = target.multiply(gripMatrix.invert());
    world.decompose(object.position, object.quaternion, object.scale);
    this.scene.add(object);
    bone.attach(object);
    const carried =
      shortName === null
        ? null
        : (holder.getObjectByName(`${CARRIED}${shortName}`) ?? null);
    if (carried) carried.visible = false;
    this.holding.set(who, { object, carried });
  }

  /**
   * Places `object` standing on the room scene's `place_<at>` node (schema 1.45, #581), showing
   * `state` (or its first `state_*` child when left out), or with null removes what stands there.
   */
  placeProp(
    at: string,
    object: Object3D | null,
    model: string | null,
    state?: string,
  ): void {
    const was = this.placedProps.get(at);
    if (was) {
      was.object.removeFromParent();
      this.placedProps.delete(at);
    }
    if (!object || !model) return;
    const anchor = this.model?.getObjectByName(`${PLACE_PREFIX}${at}`);
    if (!anchor) return;
    anchor.updateWorldMatrix(true, false);
    object.position.copy(anchor.getWorldPosition(new Vector3()));
    object.quaternion.copy(anchor.getWorldQuaternion(new Quaternion()));
    object.scale.set(1, 1, 1);
    const shown =
      applyPropState(object, state) ??
      (state !== undefined ? applyPropState(object) : null);
    this.scene.add(object);
    this.placedProps.set(at, { object, model, state: shown });
  }

  /**
   * Stands `object` on the scene's `place_<at>` node (schema 1.71), as a prop stands there; where
   * the scene has no such node it stays where it was.
   */
  standOnPlace(object: Object3D, at: string): void {
    const anchor = this.model?.getObjectByName(`${PLACE_PREFIX}${at}`);
    if (!anchor) return;
    anchor.updateWorldMatrix(true, false);
    object.position.copy(anchor.getWorldPosition(new Vector3()));
    object.quaternion.copy(anchor.getWorldQuaternion(new Quaternion()));
  }

  /** Sets the shown `state_<state>` child of the prop standing on `place_<at>` (schema 1.45, #581). */
  setPropState(at: string, state: string): void {
    const entry = this.placedProps.get(at);
    if (!entry) return;
    const shown = applyPropState(entry.object, state);
    if (shown !== null) entry.state = shown;
  }

  /** The floor point (in the room's `units`) under `place_<at>`, or null if the scene has no such node (#582). */
  placePoint(at: string): FloorPoint | null {
    const anchor = this.model?.getObjectByName(`${PLACE_PREFIX}${at}`);
    if (!anchor) return null;
    anchor.updateWorldMatrix(true, false);
    const pos = anchor.getWorldPosition(new Vector3());
    if (this.units === "metres") return { x: pos.x, y: pos.z };
    const ground =
      this.groundBelow({ x: pos.x, y: pos.z }) ?? new Vector3(pos.x, 0, pos.z);
    const ndc = ground.project(this.camera);
    return {
      x: ((ndc.x + 1) / 2) * SCENE_WIDTH,
      y: ((1 - ndc.y) / 2) * SCENE_HEIGHT,
    };
  }

  /** The floor point (in the room's `units`) of `seat_<seat>`, or null if the scene has no such node (#583). */
  seatPoint(seat: string): FloorPoint | null {
    const place = this.seatOf(seat);
    if (!place) return null;
    if (this.units === "metres") return { x: place.at.x, y: place.at.z };
    const ground =
      this.groundBelow({ x: place.at.x, y: place.at.z }) ??
      new Vector3(place.at.x, 0, place.at.z);
    const ndc = ground.project(this.camera);
    return {
      x: ((ndc.x + 1) / 2) * SCENE_WIDTH,
      y: ((1 - ndc.y) / 2) * SCENE_HEIGHT,
    };
  }

  /** The ordered `state_<name>` variants of the object currently held by `who`, or null if holding nothing (#583). */
  heldStates(who: string): readonly string[] | null {
    const entry = this.holding.get(who);
    if (!entry) return null;
    return stateNodesOf(entry.object).map((v) => v.name);
  }

  /** What stands on `place_<at>` now (for tests). */
  propAt(
    at: string,
  ): { object: Object3D; model: string; state: string | null } | null {
    return this.placedProps.get(at) ?? null;
  }

  /**
   * The items the player carries now: each of the player's `carried_<item>` nodes is drawn while
   * that item is carried and not held, so the guitar on his back is the one he has (the broken
   * one, `carried_broken-guitar`, then the mended `carried_guitar`), whatever he held and put away.
   */
  setCarried(items: readonly string[]): void {
    this.carries = new Set(items);
    const held = this.holding.get("player")?.carried ?? null;
    this.player?.traverse((node) => {
      if (isNamedNode(node, CARRIED))
        node.visible = node !== held && this.carriedShown("player", node);
    });
  }

  /**
   * The items the player wears now: each of the player's `worn_<item>` nodes is drawn only while
   * that item is worn, so the disguise's cap and glasses are on him only once he puts them on.
   */
  setWorn(items: readonly string[]): void {
    this.wears = new Set(items);
    this.player?.traverse((node) => {
      if (isNamedNode(node, WORN))
        node.visible = this.wears.has(node.name.slice(WORN.length));
    });
  }

  /**
   * What the character of `hotspot` has on now (a hotspot's `wears`, schema 1.97): each of its
   * `worn_<item>` nodes is drawn only while its item is one of `items`.
   */
  setWornBy(hotspot: string, items: readonly string[]): void {
    const on = new Set(items);
    this.entities.get(hotspot)?.traverse((node) => {
      if (isNamedNode(node, WORN))
        node.visible = on.has(node.name.slice(WORN.length));
    });
  }

  /** Whether `who`'s carried node is drawn when not held: the player's only while they carry its item. */
  private carriedShown(who: string, node: Object3D): boolean {
    return (
      who !== "player" ||
      this.carries === null ||
      this.carries.has(node.name.slice(CARRIED.length))
    );
  }

  /** What a zoom on `hotspot` frames: the player ("player") while drawn, else the hotspot's model or node. */
  private zoomTarget(hotspot: string): Object3D | null {
    if (hotspot === "player") return this.player?.visible ? this.player : null;
    return this.hotspots.get(hotspot) ?? null;
  }

  /** Whether the camera is zoomed in on a hotspot. */
  get zoomed(): boolean {
    return this.zoomOn !== null;
  }

  /**
   * How much of the frame's width, from its right, the conversation drawer covers: a close-up is
   * framed in the rest, its view shifted left by half of it (a lens shift, so nothing turns).
   */
  setAside(share: number): void {
    const clear = MathUtils.clamp(share, 0, 0.6);
    if (clear !== this.aside) this.groupAt = null;
    this.aside = clear;
  }

  /** Eases the lens shift towards the drawer's while in a close-up (not a zoom), or back to none. */
  private shiftView(dtMs: number): boolean {
    const target =
      this.closeUpOn !== null && this.zoomOn === null ? this.aside : 0;
    const was = this.asideNow;
    const k = this.cutAside || dtMs >= CUT_MS ? 1 : 1 - Math.exp((-4 * dtMs) / CUT_MS);
    this.cutAside = false;
    this.asideNow += (target - this.asideNow) * k;
    if (Math.abs(target - this.asideNow) < 1e-4) this.asideNow = target;
    if (this.asideNow === 0) this.view.clearViewOffset();
    else {
      const high = 1000;
      const wide = high * this.view.aspect;
      this.view.setViewOffset(
        wide,
        high,
        (this.asideNow * wide) / 2,
        0,
        wide,
        high,
      );
    }
    return Math.abs(this.asideNow - was) > 1e-6;
  }

  /**
   * Points the view where it is going and moves it there by `dtMs`: over CUT_MS into a new shot,
   * and after a held shot's moving target (a close-up's or a zoom's) slowly, over DRIFT_MS.
   */
  private aimView(dtMs: number): void {
    const prevPos = this.view.position.clone();
    const prevQuat = this.view.quaternion.clone();
    const prevFov = this.view.fov;
    const cutting = this.shot !== null || this.dolly !== null;
    if (this.shiftView(dtMs)) this.moved = true;
    if (this.cut && dtMs > 0) {
      this.moved = true;
      this.cut = false;
    }
    if (this.zoomOn !== null) this.zoomAge += dtMs;
    if (this.dolly) {
      // Its own path: the lens comes from the distance every frame, never eased on its own.
      this.dolly.elapsed += dtMs;
      const at = dollyPose(this.dolly.shot, this.dolly.elapsed);
      this.view.position.copy(at.position);
      this.view.quaternion.copy(at.quaternion);
      this.view.fov = at.fov;
      this.view.updateProjectionMatrix();
      this.view.updateMatrixWorld(true);
      this.moved = true;
      return;
    }
    if (this.pull) {
      // Its own path, eased in and out, then held where it ends.
      const pull = this.pull;
      const settled = pull.elapsed >= pull.ms;
      pull.elapsed = Math.min(pull.ms, pull.elapsed + dtMs);
      let t = pull.elapsed / pull.ms;
      t = t * t * t * (t * (t * 6 - 15) + 10);
      this.view.position.lerpVectors(pull.from.position, pull.to.position, t);
      this.view.quaternion.slerpQuaternions(
        pull.from.quaternion,
        pull.to.quaternion,
        t,
      );
      this.view.fov = MathUtils.lerp(pull.from.fov, pull.to.fov, t);
      this.view.updateProjectionMatrix();
      this.view.updateMatrixWorld(true);
      if (!settled) this.moved = true;
      return;
    }
    const own = this.zoomOn === null && this.closeUpOn === null;
    const live =
      (this.zoomOn !== null ? this.focus(this.zoomOn) : null) ??
      (this.closeUpOn === null
        ? this.roomPose()
        : this.swayed(this.closeShot(this.closeUpOn)));
    if (!live) return;
    // The room's own view is where it is (a following camera eases itself); a held shot drifts.
    const target = own ? live : this.drifted(live, dtMs);
    let t = 1;
    if (this.shot) {
      const held = Math.min(this.chose, dtMs);
      this.chose -= held;
      this.shot.elapsed += dtMs - held;
      t = Math.min(1, this.shot.elapsed / CUT_MS);
      t = t * t * (3 - 2 * t);
      if (t >= 1) this.shot = null;
    }
    if (this.shot && (this.zoomRound || this.shot.round)) {
      const { from, round } = this.shot;
      const at = round
        ? sweptPose(target, from, round, 1 - t)
        : sweptPose(from, target, this.swept!, t);
      this.view.position.copy(at.position);
      this.view.quaternion.copy(at.quaternion);
      this.view.fov = at.fov;
      this.view.updateProjectionMatrix();
      this.view.updateMatrixWorld(true);
      this.moved = true;
      return;
    }
    const from = this.shot?.from ?? target;
    this.view.position.lerpVectors(from.position, target.position, t);
    this.view.quaternion.slerpQuaternions(
      from.quaternion,
      target.quaternion,
      t,
    );
    this.view.fov = MathUtils.lerp(from.fov, target.fov, t);
    this.view.updateProjectionMatrix();
    this.view.updateMatrixWorld(true);
    if (
      (cutting && dtMs > 0) ||
      this.view.position.distanceToSquared(prevPos) > 1e-10 ||
      Math.abs(this.view.quaternion.dot(prevQuat)) < 1 - 1e-10 ||
      Math.abs(this.view.fov - prevFov) > 1e-6
    ) {
      this.moved = true;
    }
  }

  /**
   * The view's target eased towards `live` by `dtMs`, exponentially over DRIFT_MS, so the same
   * time gives the same drift at any frame rate. A new shot starts at its target.
   */
  private drifted(live: CameraPose, dtMs: number): CameraPose {
    if (!this.drift) {
      this.drift = {
        position: live.position.clone(),
        quaternion: live.quaternion.clone(),
        fov: live.fov,
      };
      return this.drift;
    }
    const k = 1 - Math.exp(-dtMs / DRIFT_MS);
    this.drift.position.lerp(live.position, k);
    this.drift.quaternion.slerp(live.quaternion, k);
    this.drift.fov = MathUtils.lerp(this.drift.fov, live.fov, k);
    return this.drift;
  }

  /** The close-up held where it was first framed, moved only SWAY of the way to `live`. */
  private swayed(live: CameraPose | null): CameraPose | null {
    if (!live) return null;
    const held = (this.held ??= live);
    return {
      position: held.position.clone().lerp(live.position, SWAY),
      quaternion: held.quaternion.clone().slerp(live.quaternion, SWAY),
      fov: MathUtils.lerp(held.fov, live.fov, SWAY),
    };
  }

  /**
   * The room's camera moved in along its line of sight to a hotspot, until what the hotspot is
   * drawn as fills about four fifths of the frame's height; never further out than the room's view.
   * On a thing that someone stands in front of, from round them instead (wayRound).
   */
  private focus(hotspot: string): CameraPose | null {
    const object = this.zoomTarget(hotspot);
    if (!object) return null;
    const mirror = this.mirrorIn(object);
    if (mirror && this.player?.visible)
      return this.mirrorShot(mirror, this.player);
    object.updateMatrixWorld(true);
    const box = new Box3().setFromObject(object);
    if (box.isEmpty()) return null;
    const centre = box.getCenter(new Vector3());
    const size = box.getSize(new Vector3());
    const eye = this.roomPose().position;
    const towards = centre.clone().sub(eye);
    const far = towards.length();
    if (far < 1e-6) return null;
    towards.divideScalar(far);
    const half = MathUtils.degToRad(this.camera.fov) / 2;
    // The larger of its height and its width as the 2:1 frame sees it.
    const reach = Math.max(size.y, size.x / 2, size.z / 2) / 0.8 / 2;
    const distance = Math.min(far, reach / Math.tan(half));
    const position = centre.clone().addScaledVector(towards, -distance);
    // Someone at the thing, their back to the camera, would be all the zoom shows.
    if (hotspot !== "player" && !this.characters.has(hotspot)) {
      if (this.zoomRound === undefined) {
        const from = performance.now();
        this.zoomRound = this.wayRound(object, box, position);
        this.chose = performance.now() - from;
      }
      if (this.zoomRound) {
        position.copy(centre).add(this.zoomRound);
        this.swept = centre;
      }
    }
    // On a character (a singer on a stage), the song's camera: slowly in, and a little way round them.
    if (hotspot === "player" || this.entities.has(hotspot)) {
      return {
        ...songPose(position, centre, this.zoomAge),
        fov: this.camera.fov,
      };
    }
    const camera = new PerspectiveCamera();
    camera.position.copy(position);
    camera.lookAt(centre);
    return {
      position,
      quaternion: camera.quaternion.clone(),
      fov: this.camera.fov,
    };
  }

  /**
   * The way from the middle of `object`, drawn within `box`, to a camera that sees it past the
   * player and the characters, when they hide it from (or fill the frame of) one at `usual`: the
   * place of ROUND most clear of them, the furniture and the walls. Null where nobody is in the
   * way, or nowhere is better. It is worked out between two frames, so it looks at as little as it can.
   */
  private wayRound(object: Object3D, box: Box3, usual: Vector3): Vector3 | null {
    const people = [
      this.player,
      ...[...this.characters].map((id) => this.entities.get(id)),
    ].filter((o): o is Object3D => !!o?.visible);
    if (people.length === 0) return null;
    this.scene.updateMatrixWorld(true);
    const centre = box.getCenter(new Vector3());
    const size = box.getSize(new Vector3());
    const half = MathUtils.degToRad(this.camera.fov) / 2;
    const flat = Math.hypot(size.x, size.z);
    const offset = usual.clone().sub(centre);
    const away = offset.length();
    // Far enough for the thing to fit whichever side it is seen from, but not out past the usual view.
    const reach = Math.min(
      away,
      (size.y + flat / 2) / 0.8 / 2 / Math.tan(half),
    );
    const radius = Math.max(away, reach) + 2 * OFF_WALL;
    const trianglesOf = (found: Object3D[]) =>
      this.nearby(found.flatMap((o) => this.solids([object], o)), centre, radius);
    // Only those by the way from the camera to the thing can be in it: mostly nobody, and it is over here.
    const line = new Line3(usual.clone().setY(0), centre.clone().setY(0));
    const wide = flat / 2 + ARMS_REACH;
    const by = people.filter((o) => {
      const at = o.getWorldPosition(new Vector3()).setY(0);
      return line.closestPointToPoint(at, true, new Vector3()).distanceTo(at) < wide;
    });
    const inWay = by.length > 0 ? trianglesOf(by) : [];
    if (inWay.length === 0) return null;
    // Its middle, and points most of the way out to its corners.
    const points = [centre];
    for (const x of [-0.35, 0.35])
      for (const y of [-0.35, 0.35])
        for (const z of [-0.35, 0.35])
          points.push(centre.clone().add(new Vector3(x, y, z).multiply(size)));
    // From either side, as the camera may be inside someone.
    const hidden = (from: Vector3, by: number[]) =>
      points.filter((to) => this.blocked(from, to, by, true)).length / points.length;
    const crowded = (position: Vector3, by: number[]) => {
      const camera = new PerspectiveCamera(this.camera.fov, this.camera.aspect);
      camera.position.copy(position);
      camera.lookAt(centre);
      camera.updateMatrixWorld(true);
      return this.covered(camera, position.distanceTo(centre), by, 1);
    };
    const usually = { hidden: hidden(usual, inWay), crowded: crowded(usual, inWay) };
    if (usually.hidden <= HIDDEN && usually.crowded <= CROWDED) return null;
    const bodies = trianglesOf(people);
    const things = this.nearby(this.solids([object, ...people]), centre, radius);
    const low = Math.asin(MathUtils.clamp(offset.y / away, -1, 1));
    const round = Math.atan2(offset.x, offset.z);
    let best: Vector3 | null = null;
    let least = usually.hidden + usually.crowded / 2;
    for (const rise of size.y < flat / 2 ? ROUND.flat : ROUND.standing)
      for (const turn of ROUND.turns) {
        const up = Math.max(low, MathUtils.degToRad(rise));
        const way = new Vector3().setFromSphericalCoords(
          reach,
          Math.PI / 2 - up,
          round + MathUtils.degToRad(turn),
        );
        const position = centre.clone().add(way);
        const behind = position.clone().addScaledVector(way, OFF_WALL / reach);
        // A place is given up as soon as it is no better than the best so far.
        let worth = (TURN_COST * Math.abs(turn)) / 90;
        if (worth >= least) continue;
        worth += hidden(position, bodies);
        if (worth >= least || this.blocked(centre, behind, things, true)) continue;
        worth += hidden(position, things);
        if (worth >= least) continue;
        worth += crowded(position, bodies) / 2;
        if (worth < least) [best, least] = [way, worth];
      }
    return best;
  }

  /**
   * A photo of a hotspot, as the online world shows what the player checks: the room's own
   * camera, where it stands, turned to the hotspot and narrowed (a long lens) until what it is
   * drawn as fills PHOTO_FILL of a frame of `aspect`. Staying where the room's camera is, it sees
   * nothing the room's view doesn't, only closer. Null for a hotspot the room draws as nothing.
   */
  photoCamera(hotspot: string, aspect: number): PerspectiveCamera | null {
    const object = this.hotspots.get(hotspot);
    if (!object) return null;
    object.updateMatrixWorld(true);
    const box = drawnBox(object);
    if (box.isEmpty()) return null;
    const eye = this.roomPose();
    const camera = new PerspectiveCamera(
      this.camera.fov,
      aspect,
      this.camera.near,
      this.camera.far,
    );
    const centre = box.getCenter(new Vector3());
    const size = box.getSize(new Vector3());
    if (size.y < PHOTO_FLAT * Math.max(size.x, size.z)) {
      // Flat on the floor (a mat, a hashtag): from straight above, filling the frame, so the photo
      // is of it and not of the floor round it; its far side up, as the room's camera sees it.
      const away = centre.clone().sub(eye.position).setY(0);
      if (away.lengthSq() < 1e-6) away.set(0, 0, -1);
      camera.up.copy(away.normalize());
      const reach = Math.max(size.x, size.z) / 2;
      const distance = reach / (Math.tan(MathUtils.degToRad(camera.fov) / 2) * PHOTO_FILL);
      camera.position.copy(centre).add(new Vector3(0, distance, 0));
      camera.lookAt(centre);
      camera.updateProjectionMatrix();
      camera.updateMatrixWorld(true);
      camera.userData.topDown = true;
      return camera;
    }
    return this.frameBox(box, aspect, PHOTO_FILL);
  }

  /**
   * A photo of everyone drawn in the room, the player and the characters: the room's own camera,
   * where it stands, turned to them and narrowed until they fill GROUP_FILL of a frame of `aspect`.
   * Null when there is no one.
   */
  groupCamera(aspect: number): PerspectiveCamera | null {
    const box = new Box3();
    for (const who of [this.player, ...[...this.characters].map((id) => this.entities.get(id))]) {
      if (!who?.visible) continue;
      who.updateMatrixWorld(true);
      box.union(drawnBox(who));
    }
    return box.isEmpty() ? null : this.frameBox(box, aspect, GROUP_FILL);
  }

  /** The room's own camera, where it stands, turned to `box` and narrowed until it fills `fill` of a frame of `aspect`. */
  private frameBox(box: Box3, aspect: number, fill: number): PerspectiveCamera {
    const camera = new PerspectiveCamera(this.camera.fov, aspect, this.camera.near, this.camera.far);
    camera.position.copy(this.roomPose().position);
    camera.lookAt(box.getCenter(new Vector3()));
    camera.updateMatrixWorld(true);
    const inverse = camera.matrixWorldInverse;
    let reach = 0;
    const corner = new Vector3();
    for (const x of [box.min.x, box.max.x]) {
      for (const y of [box.min.y, box.max.y]) {
        for (const z of [box.min.z, box.max.z]) {
          corner.set(x, y, z).applyMatrix4(inverse);
          // Behind or at the camera: it can't be framed from here; the widest lens will do.
          if (corner.z > -1e-3) return withFov(camera, this.camera.fov);
          reach = Math.max(
            reach,
            Math.abs(corner.y) / -corner.z,
            Math.abs(corner.x) / -corner.z / aspect,
          );
        }
      }
    }
    const fov = MathUtils.radToDeg(2 * Math.atan(reach / fill));
    return withFov(
      camera,
      MathUtils.clamp(fov, PHOTO_MIN_FOV, this.camera.fov),
    );
  }

  /**
   * Draws the room without the player (who stands before what they check), for a photo; with
   * `everyone`, without anyone or anything placed on the floor either (a photo looking down on a
   * mat would be of the tops of their heads).
   */
  withoutPlayer<T>(draw: () => T, everyone = false): T {
    const shadows = everyone
      ? [...this.contactShadows.values()]
      : [this.contactShadows.get("player")];
    const hidden = [
      this.player,
      ...(everyone ? this.entities.values() : []),
      ...shadows,
    ].filter((o): o is Object3D => !!o && o.visible);
    for (const o of hidden) o.visible = false;
    try {
      return draw();
    } finally {
      for (const o of hidden) o.visible = true;
    }
  }

  /** The mirror whose glass is part of `object` (a hotspot's `hit_<node>`), if any. */
  private mirrorIn(object: Object3D): Mirror | null {
    return (
      this.mirrors.find((mirror) => {
        for (let o: Object3D | null = mirror.glass; o; o = o.parent)
          if (o === object) return true;
        return false;
      }) ?? null
    );
  }

  /**
   * A zoom on a mirror while the player is drawn: over their shoulder, at the height of their head,
   * on the side of the room's own camera, aimed at their face in the glass. So the shot holds both
   * the player (the back of their head, at one side) and their reflection (in the middle).
   */
  mirrorShot(mirror: Mirror, player: Object3D): CameraPose {
    const glass = mirror.reflection;
    glass.updateMatrixWorld(true);
    const centre = glass.getWorldPosition(new Vector3());
    const normal = new Vector3(0, 0, 1).transformDirection(glass.matrixWorld);
    const head = this.faceOf(player).subject;
    const gap = head.clone().sub(centre).dot(normal);
    const reflected = head.clone().addScaledVector(normal, -2 * Math.abs(gap));
    const out = normal.clone().multiplyScalar(Math.sign(gap) || 1);
    const side = new Vector3(0, 1, 0).cross(out).normalize();
    if (side.dot(this.roomPose().position.sub(head)) < 0) side.negate();
    const tall = Math.max(this.head(player).y - player.position.y, 0.1);
    const position = head
      .clone()
      .addScaledVector(out, MIRROR_SHOT.back * tall)
      .addScaledVector(side, MIRROR_SHOT.side * tall)
      .add(new Vector3(0, MIRROR_SHOT.up * tall, 0));
    const camera = new PerspectiveCamera();
    camera.position.copy(position);
    camera.lookAt(reflected.clone().lerp(head, MIRROR_SHOT.towardHead));
    return {
      position,
      quaternion: camera.quaternion.clone(),
      fov: MIRROR_SHOT.fov,
    };
  }

  /** Over the player's shoulder at the character, both turned to face each other. */
  /** The next lens shift for the drawer is a cut, with a close-up's cut in or out (setCloseUp). */
  private cutAside = false;
  /** A close-up was cut to or from since the last frame (setCloseUp): the next frame is `panned`. */
  private cut = false;

  /**
   * Where a close-up's camera stands, chosen once per close-up (twoShot): over which shoulder, and
   * which of TWO_SHOT_SPOTS. `clear` when no wall is in its way and the face shows; `near` and `far` are where the
   * two's heads were when it was chosen.
   */
  private cameraAt: {
    hotspot: string;
    flip: boolean;
    spot: (typeof TWO_SHOT_SPOTS)[number];
    clear: boolean;
    near: Vector3;
    far: Vector3;
  } | null = null;

  /** What is drawn in the room, or in `of`, but `except`: what can stand in a close-up's way. */
  private solids(except: Object3D[], of: Object3D = this.scene): Mesh[] {
    const found: Mesh[] = [];
    const walk = (object: Object3D) => {
      if (!object.visible || object.name === "hit" || object.name.startsWith(PROXY) || except.includes(object)) return;
      const mesh = object as Mesh;
      // Not a glow or a pool of light, which is seen through.
      if (mesh.isMesh && ![mesh.material].flat().every((m) => m.transparent && !m.depthWrite))
        found.push(mesh);
      object.children.forEach(walk);
    };
    walk(of);
    return found;
  }

  /**
   * The triangles of `solids` within `radius` of `centre`, where they are now, nine numbers each:
   * what a close-up looks for its camera's spot among, which is far less than the whole room.
   */
  private nearby(solids: Mesh[], centre: Vector3, radius: number): number[] {
    const around = new Sphere(centre, radius);
    const triangles: number[] = [];
    const box = new Box3();
    const [a, b, c] = [new Vector3(), new Vector3(), new Vector3()];
    for (const mesh of solids) {
      if (!around.intersectsBox(box.setFromObject(mesh))) continue;
      const { index, attributes, groups } = mesh.geometry;
      const count = index?.count ?? attributes.position?.count ?? 0;
      const materials = [mesh.material].flat();
      // A part a model has many of is drawn once per instance, each at its own place.
      const places =
        mesh instanceof InstancedMesh
          ? Array.from({ length: mesh.count }, (_, n) => {
              const at = new Matrix4();
              mesh.getMatrixAt(n, at);
              return at.premultiply(mesh.matrixWorld);
            })
          : [mesh.matrixWorld];
      // Each vertex placed once: the triangles share them, and a character's are posed by its bones.
      const vertices = attributes.position?.count ?? 0;
      const placed = new Float64Array(3 * vertices);
      const corner = (i: number, into: Vector3) =>
        into.fromArray(placed, 3 * (index ? index.getX(i) : i));
      for (const place of places) {
        for (let v = 0; v < vertices; v++)
          mesh.getVertexPosition(v, a).applyMatrix4(place).toArray(placed, 3 * v);
        for (let i = 0; i + 2 < count; i += 3) {
          corner(i, a);
          corner(i + 1, b);
          corner(i + 2, c);
          box.makeEmpty().expandByPoint(a).expandByPoint(b).expandByPoint(c);
          if (!around.intersectsBox(box)) continue;
          triangles.push(a.x, a.y, a.z, b.x, b.y, b.z, c.x, c.y, c.z);
          const group = groups.find((g) => i >= g.start && i < g.start + g.count);
          if (materials[group?.materialIndex ?? 0]?.side === DoubleSide)
            triangles.push(a.x, a.y, a.z, c.x, c.y, c.z, b.x, b.y, b.z);
        }
      }
    }
    return triangles;
  }

  /** The box round each run of RUN `triangles`, by their list (boundsOf). */
  private readonly runs = new WeakMap<number[], Box3[]>();

  /** The box round each run of RUN `triangles`, made once: a ray that misses it misses them all. */
  private boundsOf(triangles: number[]): Box3[] {
    let boxes = this.runs.get(triangles);
    if (!boxes) {
      boxes = [];
      const corner = new Vector3();
      for (let i = 0; i < triangles.length; i += 9 * RUN) {
        const box = new Box3();
        for (let k = i; k < Math.min(i + 9 * RUN, triangles.length); k += 3)
          box.expandByPoint(corner.fromArray(triangles, k));
        boxes.push(box);
      }
      this.runs.set(triangles, boxes);
    }
    return boxes;
  }

  /** Whether any of `triangles`, seen from its front (or from `either` side), stands between `from` and `to`. */
  private blocked(from: Vector3, to: Vector3, triangles: number[], either = false): boolean {
    const way = to.clone().sub(from);
    const far = way.length() - 0.05;
    if (far <= 0) return false;
    const ray = new Ray(from, way.normalize());
    const span = new Box3().setFromPoints([from, to]);
    const [a, b, c, at] = [new Vector3(), new Vector3(), new Vector3(), new Vector3()];
    for (const [run, box] of this.boundsOf(triangles).entries()) {
      if (!span.intersectsBox(box) || !ray.intersectsBox(box)) continue;
      const start = run * 9 * RUN;
      for (let i = start; i < Math.min(start + 9 * RUN, triangles.length); i += 9) {
        a.fromArray(triangles, i);
        b.fromArray(triangles, i + 3);
        c.fromArray(triangles, i + 6);
        if (ray.intersectTriangle(a, b, c, !either, at) && at.distanceTo(from) < far) return true;
      }
    }
    return false;
  }

  /** How many of FACE_POINTS of a `face` something in `triangles` hides from `eye`. */
  private faceHidden(eye: Vector3, face: Vector3, triangles: number[]): number {
    const along = face.clone().sub(eye).setY(0).normalize();
    const across = new Vector3(-along.z, 0, along.x);
    return FACE_POINTS.filter(([x, y]) =>
      this.blocked(
        eye,
        face.clone().addScaledVector(across, x).setY(face.y + y),
        triangles,
      ),
    ).length;
  }

  /**
   * Nobody stands inside a fan: the scene's crowd is drawn without the fans where a character
   * stands (one of the band waiting in the front row, the VIP rail's cop), and with them again once
   * it has gone. A crowd's fans are the instances of its `fan-` parts (models.ts instanced).
   */
  private partCrowd(dtMs: number): void {
    this.crowdLook -= dtMs;
    if (this.crowdLook > 0) return;
    this.crowdLook = CROWD_LOOK_MS;
    if (this.fans === null) {
      this.fans = [];
      this.model?.traverse((object) => {
        if (!(object instanceof InstancedMesh) || !object.name.startsWith("fan-")) return;
        const places = Array.from({ length: object.count }, (_, n) => {
          const place = new Matrix4();
          object.getMatrixAt(n, place);
          return { place, at: new Vector3(), out: false };
        });
        this.fans!.push({ mesh: object, places });
      });
      for (const { mesh, places } of this.fans)
        for (const fan of places) fan.at.setFromMatrixPosition(fan.place).applyMatrix4(mesh.matrixWorld);
    }
    if (this.fans.length === 0) return;
    const standing = [...this.entities]
      .filter(([id, model]) => this.characters.has(id) && model.visible && !this.trips.has(id))
      .map(([, model]) => model.getWorldPosition(new Vector3()));
    for (const { mesh, places } of this.fans)
      places.forEach((fan, n) => {
        const out = standing.some((at) => Math.hypot(at.x - fan.at.x, at.z - fan.at.z) < FAN_ROOM);
        if (out === fan.out) return;
        fan.out = out;
        mesh.setMatrixAt(n, out ? fan.place.clone().scale(new Vector3(0, 0, 0)) : fan.place);
        mesh.instanceMatrix.needsUpdate = true;
      });
  }

  /** The scene's crowd, each fan's place and whether it is out of the way now (partCrowd); null until looked for. */
  private fans: { mesh: InstancedMesh; places: { place: Matrix4; at: Vector3; out: boolean }[] }[] | null = null;
  /** When the crowd is next looked at (partCrowd), in ms. */
  private crowdLook = 0;

  /**
   * A close-up's camera is where the character's face showed when it was chosen (twoShot). Someone
   * who then leans or stops in between, for more than a moment, has it chosen again: a cut to
   * where the face shows. Looked at a few times a second, and only at characters near the way.
   */
  private watchFace(dtMs: number): void {
    const stand = this.cameraAt;
    const on = this.closeUpOn;
    if (!stand || on === null || on !== stand.hotspot || this.zoomOn !== null || this.band < 1) {
      this.inTheWay = { ms: 0, next: FACE_LOOK_MS, again: false };
      return;
    }
    const way = this.inTheWay;
    way.next -= dtMs;
    if (way.next > 0) return;
    way.next = FACE_LOOK_MS;
    const other = this.entities.get(on);
    if (!other) return;
    const eye = this.view.position;
    const face = this.eyesOf(other, this.turnedHead(other));
    const line = new Line3(eye, face);
    const at = new Vector3();
    const near = [...this.entities]
      .filter(([id, model]) => {
        if (id === on || !model.visible || !this.characters.has(id) || this.inLens.has(id)) return false;
        const feet = model.getWorldPosition(new Vector3());
        const closest = line.closestPointToPoint(feet.clone().setY(face.y), true, at);
        return Math.hypot(closest.x - feet.x, closest.z - feet.z) < 0.9;
      })
      .flatMap(([, model]) => this.solids([], model));
    // Before the face, or beside it and so near the lens as to fill a good part of the frame.
    const { player } = this;
    const beside = near.length > 0 ? this.nearby(near, eye, 1.5) : [];
    const lost =
      near.length > 0 &&
      (this.faceHidden(
        eye,
        face,
        this.nearby(near, eye.clone().lerp(face, 0.5), eye.distanceTo(face) / 2),
      ) >= FACE_HIDDEN ||
        (player !== null &&
          this.covered(this.view, 0.9 * eye.distanceTo(this.head(player)), beside, VIEW_LOST) >= VIEW_LOST));
    way.ms = lost ? way.ms + FACE_LOOK_MS : 0;
    // Where nothing was clear as it was chosen (the waitress over his table), it is tried again now
    // and then, so the face shows once she has moved on (blind run 2026-12-28): soon the first time,
    // as a neighbour at the bar may just have been leaning over his glass.
    if (way.ms < (stand.clear || !way.again ? FACE_LOST_MS : 3 * FACE_LOST_MS)) return;
    way.ms = 0;
    way.again = !stand.clear;
    this.cameraAt = null;
    this.held = null;
    this.drift = null;
  }

  /**
   * Nobody stands in a close-up's lens: someone else who comes between the camera and the player (the
   * waitress on her round), and would fill part of the frame with the back of a head, isn't drawn
   * until they are out of it.
   */
  private clearLens(dtMs: number): void {
    const { player } = this;
    const stand = this.cameraAt ?? this.groupAt;
    const on = this.closeUpOn;
    if (!player || !stand || on === null || this.zoomOn !== null) {
      this.inLens.clear();
      this.lens = { stand: null, next: 0 };
      return;
    }
    this.lens.next -= dtMs;
    if (this.lens.next > 0 && this.lens.stand === stand) return;
    this.lens = { stand, next: FACE_LOOK_MS };
    const eye = this.view.position;
    const reach = 0.9 * eye.distanceTo(this.head(player));
    this.view.updateMatrixWorld(true);
    const at = new Vector3();
    const them = this.closeUpGroup ?? [on];
    const partners = them.map((id) => this.entities.get(id)).filter((one) => one !== undefined);
    const pair = [player, ...partners].map((one) => one.getWorldPosition(new Vector3()));
    const furthest = Math.max(...(partners.length > 0 ? partners : [player]).map((one) => eye.distanceTo(this.head(one))));
    for (const [id, model] of this.entities) {
      if (them.includes(id) || !this.characters.has(id) || !model.visible) {
        this.inLens.delete(id);
        continue;
      }
      model.getWorldPosition(at);
      // Someone on their way through one of the two, a waitress on her round say, isn't drawn till they are past.
      const out = this.inLens.has(id);
      const strolls = this.strollers.has(id);
      const through = strolls && pair.some((one) => Math.hypot(at.x - one.x, at.z - one.z) < (out ? ELBOW.back : ELBOW.out));
      if (through) {
        this.inLens.add(id);
        continue;
      }
      // Those on their rounds have the whole room to stop in: they aren't drawn in front of either of the two.
      // Nor is anyone else on their feet in front of a talk with several, who may stop beside the player.
      const passing = strolls || (this.closeUpGroup !== null && !this.actors.get(id)?.sits);
      const depth = passing ? Math.max(reach, 0.9 * furthest) : reach;
      const near = Math.hypot(at.x - eye.x, at.z - eye.z) < depth + ARMS_REACH;
      const most = out ? LENS.back : LENS.out;
      const covers = near && this.covered(this.view, depth, this.nearby(this.solids([], model), eye, depth), most) >= most;
      if (covers) this.inLens.add(id);
      else this.inLens.delete(id);
    }
  }

  /** Those who have walked about since the room was drawn, on their rounds or passing through. */
  private readonly strollers = new Set<string>();
  /** The characters not drawn while they are in a close-up's lens (clearLens), and when that is next looked at. */
  private readonly inLens = new Set<string>();
  private lens: { stand: object | null; next: number } = { stand: null, next: 0 };

  /** Runs `draw`, the room's own view, without those in its lens (clearLens). */
  withClearLens(draw: () => void): void {
    const out = [...this.inLens]
      .flatMap((id) => [this.entities.get(id), this.contactShadows.get(id)])
      .filter((o): o is NonNullable<typeof o> => !!o && o.visible);
    for (const o of out) o.visible = false;
    try {
      draw();
    } finally {
      for (const o of out) o.visible = true;
    }
  }

  /** How long the face a close-up is on has been hidden (watchFace), when that is next looked at, in ms, and whether a spot was looked for again where none was clear. */
  private inTheWay = { ms: 0, next: FACE_LOOK_MS, again: false };

  /** Whether any of `triangles` comes within `gap` of `point`. */
  private touches(point: Vector3, gap: number, triangles: number[]): boolean {
    const about = new Sphere(point, gap);
    const triangle = new Triangle();
    const at = new Vector3();
    for (const [run, box] of this.boundsOf(triangles).entries()) {
      if (!about.intersectsBox(box)) continue;
      const start = run * 9 * RUN;
      for (let i = start; i < Math.min(start + 9 * RUN, triangles.length); i += 9) {
        triangle.a.fromArray(triangles, i);
        triangle.b.fromArray(triangles, i + 3);
        triangle.c.fromArray(triangles, i + 6);
        if (triangle.closestPointToPoint(point, at).distanceTo(point) < gap) return true;
      }
    }
    return false;
  }

  /**
   * How much of the frame `camera` draws clear of the conversation drawer is covered by
   * `triangles` within `reach` of it: the share of COVER_RAYS that meet one, counted up to `most`.
   */
  private covered(
    camera: PerspectiveCamera,
    reach: number,
    triangles: number[],
    most: number,
  ): number {
    const { across, down } = COVER_RAYS;
    // The lens shift for the drawer (shiftView) puts the frame's middle in the clear part's.
    const open = 1 - this.aside;
    // The view itself is drawn shifted already: its clear part is the frame's left.
    const middle = camera.view?.enabled ? -this.asideNow : 0;
    const rays: Ray[] = [];
    for (let j = 0; j < down; j++)
      for (let i = 0; i < across; i++) {
        const through = new Vector3(
          middle + ((2 * (i + 0.5)) / across - 1) * open,
          (2 * (j + 0.5)) / down - 1,
          0.5,
        ).unproject(camera);
        rays.push(new Ray(camera.position, through.sub(camera.position).normalize()));
      }
    const met = new Set<number>();
    const [a, b, c, at] = [new Vector3(), new Vector3(), new Vector3(), new Vector3()];
    const enough = Math.min(most, 1) * rays.length;
    const toFrame = camera.projectionMatrix.clone().multiply(camera.matrixWorldInverse).elements;
    for (let i = 0; i < triangles.length && met.size < enough; i += 9) {
      // Only the rays through where it is drawn: all of them for one that passes the camera.
      let [left, right, low, high] = [Infinity, -Infinity, Infinity, -Infinity];
      let ahead = 0;
      for (let k = i; k < i + 9; k += 3) {
        const [x, y, z] = [triangles[k]!, triangles[k + 1]!, triangles[k + 2]!];
        const row = (n: number) =>
          toFrame[n]! * x + toFrame[n + 4]! * y + toFrame[n + 8]! * z + toFrame[n + 12]!;
        const depth = row(3);
        if (depth <= 1e-3) continue;
        ahead++;
        const column = (across * ((row(0) / depth - middle) / open + 1)) / 2 - 0.5;
        const line = (down * (row(1) / depth + 1)) / 2 - 0.5;
        left = Math.min(left, column);
        right = Math.max(right, column);
        low = Math.min(low, line);
        high = Math.max(high, line);
      }
      if (ahead === 0) continue;
      if (ahead < 3) [left, right, low, high] = [0, across - 1, 0, down - 1];
      left = Math.max(0, Math.ceil(left - 1e-6));
      right = Math.min(across - 1, Math.floor(right + 1e-6));
      low = Math.max(0, Math.ceil(low - 1e-6));
      high = Math.min(down - 1, Math.floor(high + 1e-6));
      if (left > right || low > high) continue;
      a.fromArray(triangles, i);
      b.fromArray(triangles, i + 3);
      c.fromArray(triangles, i + 6);
      for (let y = low; y <= high; y++)
        for (let x = left; x <= right; x++) {
          const n = y * across + x;
          if (met.has(n)) continue;
          if (
            rays[n]!.intersectTriangle(a, b, c, true, at) &&
            at.distanceTo(camera.position) < reach
          )
            met.add(n);
        }
    }
    return met.size / rays.length;
  }

  /** The close-up on `hotspot`: over the player's shoulder, or of everyone in a talk with several (closeUpGroup). */
  private closeShot(hotspot: string): CameraPose | null {
    return (this.closeUpGroup && this.groupShot(this.closeUpGroup)) ?? this.twoShot(hotspot);
  }

  /** The shot of a talk with several characters, chosen once (groupShot), and where everyone in it stood then. */
  private groupAt: { pose: CameraPose; stood: Vector3[] } | null = null;

  /**
   * Everyone in a talk with several characters and the player, head and shoulders at least, in the
   * part of the frame clear of the conversation drawer. The camera comes from the room camera's
   * side, or round from it (GROUP_SHOT), wherever nothing is in its way and most faces show: the
   * characters' first, then the player's. Chosen again only once one of them has moved.
   */
  private groupShot(group: readonly string[]): CameraPose | null {
    const { player } = this;
    const them = group.map((id) => this.entities.get(id)).filter((one) => one !== undefined);
    if (!player || them.length < 2) return null;
    const all = [player, ...them];
    const stood = all.map((one) => one.position.clone());
    const was = this.groupAt;
    if (was && was.stood.length === stood.length && was.stood.every((at, i) => at.distanceTo(stood[i]!) < GROUP_SHOT.moved))
      return was.pose;
    const heads = all.map((one) => this.turnedHead(one));
    // Over where each one is, not where its head sways to just now: the shot is held while they idle.
    const faces = all.map((one, i) => this.eyesOf(one, heads[i]!).setX(one.position.x).setZ(one.position.z));
    const crowns = all.map((one, i) => this.crownOf(one, heads[i]!).y);
    // What must be in the frame: over each head, and each one's shoulders and chest under it.
    const points = all.flatMap((one, i) => {
      const crown = crowns[i]!;
      const tall = Math.max(crown - one.position.y, 0.1);
      const { x, z } = one.position;
      const wide = GROUP_SHOT.wide * tall;
      return [crown, crown - GROUP_SHOT.shows * tall].flatMap((y) =>
        [[wide, 0], [-wide, 0], [0, wide], [0, -wide]].map(([dx, dz]) => new Vector3(x + dx!, y, z + dz!)),
      );
    });
    const centre = new Box3().setFromPoints(points).getCenter(new Vector3());
    const home = this.roomPose().position.sub(centre);
    const from = Math.atan2(home.x, home.z);
    const shots = GROUP_SHOT.up.flatMap((up) =>
      GROUP_SHOT.round.map((round) => ({
        up,
        round,
        pose: this.fitted(points, from + MathUtils.degToRad(round), MathUtils.degToRad(up)),
      })),
    );
    const radius = Math.max(...shots.map(({ pose }) => pose.position.distanceTo(centre))) + 2 * OFF_WALL;
    const room = this.nearby(this.solids(all), centre, radius);
    /** How far someone else in the shot is in the way of the face of the `n`th from `eye`: 0 well clear, 1 right before it. */
    const inFront = (eye: Vector3, n: number): number => {
      const face = faces[n]!;
      const way = face.clone().sub(eye);
      const along = Math.hypot(way.x, way.z);
      return Math.max(
        ...all.map((one, k) => {
          if (k === n) return 0;
          const [dx, dz] = [one.position.x - eye.x, one.position.z - eye.z];
          const share = (dx * way.x + dz * way.z) / (along * along);
          if (share <= 0 || share >= 1 || eye.y + share * way.y > crowns[k]!) return 0;
          const off = Math.abs(dx * way.z - dz * way.x) / along;
          return MathUtils.clamp((GROUP_SHOT.apart.clear - off) / (GROUP_SHOT.apart.clear - GROUP_SHOT.apart.hides), 0, 1);
        }),
      );
    };
    const looks = all.map((one, i) => {
      const twist = this.twists.get(group[i - 1] ?? "player")?.target ?? 0;
      return (this.headings.get(one) ?? one.rotation.y) + twist;
    });
    let best: { pose: CameraPose; worth: number } | null = null;
    for (const { up, round, pose } of shots) {
      const eye = pose.position;
      const behind = eye.clone().addScaledVector(eye.clone().sub(centre).normalize(), OFF_WALL + 0.05);
      let worth = GROUP_SHOT.turnCost * (Math.abs(round) / 90) + GROUP_SHOT.upCost * (up / 36) ** 2;
      if (this.blocked(centre, behind, room) || this.blocked(eye, centre, room)) worth += 8;
      if (this.touches(eye, OFF_SIDE, room)) worth += 1;
      all.forEach((_, i) => {
        const face = faces[i]!;
        const hidden = this.faceHidden(eye, face, room);
        const away = (1 - Math.cos(turnBetween(looks[i]!, Math.atan2(eye.x - face.x, eye.z - face.z)))) / 2;
        const counts = i === 0 ? GROUP_SHOT.player : 1;
        worth += counts * ((hidden >= FACE_HIDDEN ? 2 : 0.2 * hidden) + 2 * inFront(eye, i) ** 2 + away);
      });
      if (best && worth >= best.worth) continue;
      const camera = new PerspectiveCamera(pose.fov, this.camera.aspect);
      camera.position.copy(eye);
      camera.quaternion.copy(pose.quaternion);
      camera.updateMatrixWorld(true);
      // Things and other people before them.
      worth += GROUP_SHOT.coverCost * this.covered(camera, 0.95 * eye.distanceTo(centre), room, 1);
      if (!best || worth < best.worth) best = { pose, worth };
    }
    if (!best) return null;
    // Another shot than before is cut to, not drifted to from the old one.
    this.held = null;
    this.drift = null;
    this.groupAt = { pose: best.pose, stood };
    return best.pose;
  }

  /**
   * The nearest camera that has all of `points` in the clear part of the frame, over the panel on a
   * phone and left of the drawer (the lens shift puts the frame's middle in that part's), looking at
   * them from `yaw` round and `up` over them, in radians.
   */
  private fitted(points: readonly Vector3[], yaw: number, up: number): CameraPose {
    const back = new Vector3(Math.sin(yaw) * Math.cos(up), Math.sin(up), Math.cos(yaw) * Math.cos(up));
    const right = new Vector3(Math.cos(yaw), 0, -Math.sin(yaw));
    const over = back.clone().cross(right);
    const fov = GROUP_SHOT.fov;
    const half = Math.tan(MathUtils.degToRad(fov) / 2);
    // How far each side of the frame's middle they may be, as slopes: across, over it and under it.
    const across = half * this.camera.aspect * GROUP_SHOT.inside * (1 - this.aside);
    const above = half * (1 - (this.band < 1 ? GROUP_SHOT.margin : TWO_SHOT.headroom));
    const under = half * (2 * this.band - 1 - GROUP_SHOT.margin);
    const at = points.map((p) => ({ x: p.dot(right), y: p.dot(over), z: -p.dot(back) }));
    const most = (of: (p: (typeof at)[number]) => number) => Math.max(...at.map(of));
    const least = (of: (p: (typeof at)[number]) => number) => Math.min(...at.map(of));
    // Each side of the frame is a plane through the camera that every point is inside of.
    const [rightmost, leftmost] = [most((p) => p.x - across * p.z), least((p) => p.x + across * p.z)];
    const [top, foot] = [most((p) => p.y - above * p.z), least((p) => p.y + under * p.z)];
    const z = Math.min(
      (leftmost - rightmost) / (2 * across),
      (foot - top) / (above + under),
      least((p) => p.z) - GROUP_SHOT.off,
    );
    const x = (leftmost + rightmost) / 2;
    const y = (top + above * z + foot - under * z) / 2;
    const position = right.clone().multiplyScalar(x).addScaledVector(over, y).addScaledVector(back, -z);
    const quaternion = new Quaternion().setFromRotationMatrix(new Matrix4().makeBasis(right, over, back));
    return { position, quaternion, fov };
  }

  private twoShot(hotspot: string): CameraPose | null {
    const player = this.player;
    const other = this.entities.get(hotspot);
    if (!player || !other) return null;
    // Where their heads will be once they have turned to each other, so the shot is held as they will stand.
    const near = this.turnedHead(player);
    // Looking round at someone else, it keeps the shot it had: as if it still faced the player.
    const back = player.position.clone().sub(other.position);
    const far = this.turnedHead(
      other,
      this.lookingRound.has(hotspot) ? Math.atan2(back.x, back.z) : undefined,
    );
    const toward = far.clone().sub(near).setY(0);
    const apart = toward.length();
    if (apart < 1e-6) return null;
    toward.divideScalar(apart);
    const tall = Math.max(near.y - player.position.y, 0.1);
    // To the side of the line between them that the room's own camera is on.
    const side = new Vector3(toward.z, 0, -toward.x);
    if (side.dot(this.roomPose().position.sub(near)) < 0) side.negate();
    if (this.band < 1)
      return this.bandShot(
        hotspot,
        player,
        other,
        near,
        far,
        toward,
        side,
        apart,
        tall,
      );
    if (!this.actors.get("player")?.lies) this.turn(player, Math.atan2(toward.x, toward.z));
    if (!this.lookingRound.has(hotspot))
      this.turnCharacter(hotspot, other, Math.atan2(-toward.x, -toward.z));
    // The usual shot, unless something in the room is in its way: a wall behind the player, which
    // the camera would stand in or beyond, or a thing (the coach station's map stand) before the
    // character's face or over the frame. Then the first of TWO_SHOT_SPOTS that is clear, over
    // either shoulder, else the one least in the way. Chosen once per close-up, so the shot
    // doesn't jump as someone walks past; one with the face
    // hidden from every spot is chosen again as the two move (e.g. while a behind-the-bar speaker
    // finishes stepping out into the open).
    const was = this.cameraAt?.hotspot === hotspot ? this.cameraAt : null;
    if (
      was &&
      (was.clear ||
        (was.near.distanceTo(near) < RESTAGED && was.far.distanceTo(far) < RESTAGED))
    )
      return this.overShoulder(player, other, near, far, toward, side, was);
    // Told to turn just now, their heads end up elsewhere than when they stood as they were.
    near.copy(this.turnedHead(player));
    far.copy(this.turnedHead(other));
    const face = this.eyesOf(other, far);
    // As far from the player's head as any of the spots and the wall behind it, and the character.
    const around = this.nearby(
      this.solids([player, other]),
      near,
      Math.max(
        apart,
        ...TWO_SHOT_SPOTS.map((spot) =>
          Math.hypot(
            (0.35 * apart + TWO_SHOT.back * tall) * spot.back,
            TWO_SHOT.aside * tall * spot.aside,
          ),
        ),
      ) +
        2 * OFF_WALL,
    );
    let best: { stand: NonNullable<Room["cameraAt"]>; pose: CameraPose; worth: number } | null = null;
    search: for (const spot of TWO_SHOT_SPOTS)
      for (const flip of [false, true]) {
        const stand = { hotspot, flip, spot, clear: false, near, far };
        const pose = this.overShoulder(player, other, near, far, toward, side, stand);
        // How bad it is: in or beyond a wall, then the face hidden, then up against something, then how much is covered.
        // Both ways, as a wall is drawn (and met by a ray) from one side only.
        const reach = pose.position.distanceTo(near);
        const behind = pose.position
          .clone()
          .addScaledVector(pose.position.clone().sub(near).normalize(), OFF_WALL + 0.05);
        const walled =
          this.blocked(near, behind, around) ||
          this.blocked(pose.position, near, around);
        if (walled && best && best.worth < 4) continue;
        const behindIt = this.faceHidden(pose.position, face, around);
        const hidden = behindIt >= FACE_HIDDEN;
        if (hidden && best && best.worth < (walled ? 6 : 2)) continue;
        const camera = new PerspectiveCamera(pose.fov, this.camera.aspect);
        camera.position.copy(pose.position);
        camera.quaternion.copy(pose.quaternion);
        camera.updateMatrixWorld(true);
        const tight = this.touches(pose.position, OFF_SIDE, around);
        const so = (walled ? 4 : 0) + (hidden ? 2 : 0.2 * behindIt) + (tight ? 1 : 0);
        const worth: number =
          so + this.covered(camera, 0.9 * reach, around, best ? best.worth - so : Infinity);
        // Clear, or only a little covered: nothing that the two moving on would put right.
        stand.clear = worth < 2;
        if (!best || worth < best.worth) best = { stand, pose, worth };
        if (worth <= COVERED) break search;
      }
    if (!best) return null;
    // Another place than before is a new shot, cut to: not swayed or drifted to from the old one.
    if (was && (was.flip !== best.stand.flip || was.spot !== best.stand.spot)) {
      this.held = null;
      this.drift = null;
    }
    this.cameraAt = best.stand;
    return best.pose;
  }

  /** The close-up over the player's shoulder from `stand`, framed on the two's heads at `near` and `far`. */
  private overShoulder(
    player: Object3D,
    other: Object3D,
    near: Vector3,
    far: Vector3,
    toward: Vector3,
    usual: Vector3,
    stand: NonNullable<Room["cameraAt"]>,
  ): CameraPose {
    const apart = Math.hypot(far.x - near.x, far.z - near.z);
    const tall = Math.max(near.y - player.position.y, 0.1);
    const side = stand.flip ? usual.clone().negate() : usual;
    const position = near
      .clone()
      .addScaledVector(toward, -(0.35 * apart + TWO_SHOT.back * tall) * stand.spot.back)
      .addScaledVector(side, TWO_SHOT.aside * tall * stand.spot.aside)
      .add(new Vector3(0, (0.02 + (stand.spot.up ?? 0)) * tall, 0));
    // The rule of thirds: the character's eyes where the upper third line of the part of the frame
    // over the conversation panel crosses the third line away from the player, and the player's
    // head towards the other third line. The lens is as long as puts the two heads a third of the
    // frame apart, as seen from over the player's shoulder, but never narrower than
    // TWO_SHOT.fov.min: a medium shot, not a close-up of one face.
    // All of it in the part of the frame clear of the conversation drawer on the right: the lens
    // shift (shiftView) centres that part, so its thirds are the frame's, narrowed by the drawer.
    const open = 1 - this.aside;
    const right = toward.clone().cross(new Vector3(0, 1, 0));
    const across = (side.dot(right) > 0 ? THIRDS : -THIRDS) * open;
    const seen = (head: Vector3) =>
      Math.atan2(head.x - position.x, head.z - position.z);
    const between = Math.abs(turnBetween(seen(near), seen(far)));
    const lens = MathUtils.radToDeg(
      2 * Math.atan((3 * Math.tan(between / 2)) / (this.camera.aspect * open)),
    );
    // Never so long that a head, or a line said over it, leaves the frame: where a head would be
    // too near the top, the view tilts up until it is TWO_SHOT.headroom under it, so long as the
    // character's eyes stay in the upper half of the part clear of the panel; past that, and where
    // a head would be out at a side, the lens widens.
    const eyes = this.eyesOf(other, far);
    const crowns = [this.crownOf(player, near), this.crownOf(other, far)];
    const mine = this.eyesOf(player, near);
    const camera = new PerspectiveCamera();
    camera.aspect = this.camera.aspect;
    camera.position.copy(position);
    const third = 1 - (2 * TWO_SHOT.clear) / 3;
    const lowest = 1 - TWO_SHOT.clear;
    const shot = (fov: number): Quaternion | null => {
      camera.fov = fov;
      camera.updateProjectionMatrix();
      let y = third;
      for (let i = 0; i < 4; i++) {
        camera.quaternion.copy(
          aimAt(position, eyes, across, y, fov, this.camera.aspect),
        );
        camera.updateMatrixWorld(true);
        const seen = crowns.map((crown) => crown.clone().project(camera));
        if (seen.some((p) => Math.abs(p.x) > TWO_SHOT.inside * open))
          return null;
        const over =
          Math.max(...seen.map((p) => p.y)) - (1 - TWO_SHOT.headroom);
        if (over <= 1e-3) {
          // The player's whole head over the panel, not just the tips of their ears.
          const face = mine.clone().project(camera).y;
          return face >= 1 - 2 * TWO_SHOT.clear + TWO_SHOT.chin
            ? camera.quaternion.clone()
            : null;
        }
        y -= over;
        if (y < lowest) return null;
      }
      return null;
    };
    let fov = MathUtils.clamp(lens, TWO_SHOT.fov.min, TWO_SHOT.fov.max);
    let quaternion = shot(fov);
    while (!quaternion && fov < TWO_SHOT.fov.max) {
      fov = Math.min(fov + 1, TWO_SHOT.fov.max);
      quaternion = shot(fov);
    }
    return {
      position,
      quaternion:
        quaternion ??
        aimAt(position, eyes, across, third, fov, this.camera.aspect),
      fov,
    };
  }

  /**
   * The top of `model`'s head, its `anchor_head` at `head`: the anchor, or the top of the model a
   * little over it where the anchor floats higher (the bartender's is a third of a metre over her
   * ears), measured once.
   */
  private crownOf(model: Object3D, head: Vector3): Vector3 {
    let drop = this.crowns.get(model);
    if (drop === undefined) {
      const top = new Box3().setFromObject(model).max.y;
      drop = Number.isFinite(top)
        ? Math.max(this.head(model).y - (top + CROWN_OVER), 0)
        : 0;
      this.crowns.set(model, drop);
    }
    return head.clone().setY(head.y - drop);
  }

  /** Where `model`'s eyes are, its head at `head`: as far under it as its face is under its `anchor_head`. */
  private eyesOf(model: Object3D, head: Vector3): Vector3 {
    const drop = this.head(model).y - this.faceOf(model).subject.y;
    return head.clone().setY(head.y - Math.max(drop, 0));
  }

  /**
   * The close-up on a phone, its foot under the conversation panel: from the side, the two turned
   * BAND_SHOT.cheat from each other towards the camera, so both faces show, and their heads and
   * shoulders in the band at the frame's top that the panel leaves clear, their eyes on the band's
   * upper third line. The lens is as wide as the whole frame needs for that band.
   */
  private bandShot(
    hotspot: string,
    player: Object3D,
    other: Object3D,
    near: Vector3,
    far: Vector3,
    toward: Vector3,
    side: Vector3,
    apart: number,
    tall: number,
  ): CameraPose {
    const { cheat, shows, maxFov } = BAND_SHOT;
    const facing = (ahead: Vector3) =>
      ahead
        .clone()
        .multiplyScalar(Math.cos(cheat))
        .addScaledVector(side, Math.sin(cheat));
    const mine = facing(toward);
    const theirs = facing(toward.clone().negate());
    if (!this.actors.get("player")?.lies) this.turn(player, Math.atan2(mine.x, mine.z));
    if (!this.lookingRound.has(hotspot))
      this.turnCharacter(hotspot, other, Math.atan2(theirs.x, theirs.z));
    const band = this.band;
    // From over the taller head down to under the lower face (`shows` of each one's height), or
    // wide enough for both: how tall the band is where they stand, and its middle between them.
    const ownTall = (head: Vector3, model: Object3D) =>
      Math.max(head.y - model.position.y, 0.1);
    const top = Math.max(
      near.y + 0.12 * tall,
      far.y + 0.12 * ownTall(far, other),
    );
    const foot = Math.min(
      near.y - shows * tall,
      far.y - shows * ownTall(far, other),
    );
    const across = apart + 1.2 * tall;
    // The rule of thirds in the band: their eyes on its upper third line, so a third of it is over
    // their eyes (the tops of their heads) and two thirds under (faces and shoulders).
    const eyes = (this.eyesOf(player, near).y + this.eyesOf(other, far).y) / 2;
    const high = Math.max(
      top - foot,
      (band * across) / 2,
      3 * (top - eyes),
      1.5 * (eyes - foot),
    );
    const middle = near
      .clone()
      .lerp(far, 0.5)
      .setY((top + foot) / 2);
    // The whole frame is `high / band` tall there: the lens for it, at most maxFov.
    const half = MathUtils.degToRad(maxFov) / 2;
    let distance = high / band / 2 / Math.tan(half);
    // Never behind the room's own camera, out of the room.
    const room = this.roomPose().position.sub(middle).setY(0);
    distance = Math.min(distance, Math.max(room.dot(side) * 0.9, tall));
    const fov = MathUtils.radToDeg(2 * Math.atan(high / band / 2 / distance));
    const position = middle
      .clone()
      .addScaledVector(side, distance)
      .add(new Vector3(0, 0.15 * tall, 0));
    // Aimed so their eyes, between them, are on the band's upper third line, in the middle across.
    const quaternion = aimAt(
      position,
      middle.clone().setY(eyes),
      0,
      1 - (2 * band) / 3,
      fov,
      this.camera.aspect,
    );
    return { position, quaternion, fov };
  }

  /** A model's `anchor_head`, else the top middle of its bounds. */
  /** Where `model`'s head will be once it has turned the way it is turning (#493), or to `yaw`. */
  private turnedHead(
    model: Object3D,
    yaw = this.headings.get(model),
  ): Vector3 {
    const head = this.head(model);
    if (yaw === undefined) return head;
    const offset = head.clone().sub(model.position);
    return offset
      .applyAxisAngle(new Vector3(0, 1, 0), turnBetween(model.rotation.y, yaw))
      .add(model.position);
  }

  private head(model: Object3D): Vector3 {
    model.updateMatrixWorld(true);
    const anchor = model.getObjectByName("anchor_head");
    if (anchor) return anchor.getWorldPosition(new Vector3());
    const box = new Box3().setFromObject(model);
    if (box.isEmpty()) return model.position.clone();
    return new Vector3(
      (box.min.x + box.max.x) / 2,
      box.max.y,
      (box.min.z + box.max.z) / 2,
    );
  }

  /** Shows or hides a hotspot's entity, or the player ("player"). */
  setVisible(hotspot: string, visible: boolean): void {
    if (hotspot === "player") {
      if (!this.player) return;
      // Someone who appears (a `show`) stands facing the camera, whichever way they were put there.
      if (visible && !this.player.visible) {
        this.lags.delete(this.player);
        this.turn(this.player, 0, true);
      }
      this.player.visible = visible;
      this.updateContactShadows();
      return;
    }
    if (visible) this.hidden.delete(hotspot);
    else {
      this.hidden.add(hotspot);
      if (this.hoveredOn === hotspot) this.setHover(null);
      // On its way out through a door, it goes out of sight once through.
      if (this.goingOut.has(hotspot)) return;
    }
    const entity = this.entities.get(hotspot);
    if (entity) entity.visible = visible;
    this.updateContactShadows();
    const area = this.areas.get(hotspot);
    if (area) area.visible = visible;
    // A part of the scene is drawn only while its hotspot is present, as a placed entity is,
    // unless another present hotspot of the room shows the same node.
    const node = this.nodes.get(hotspot);
    if (node) {
      const shownByAnother = [...this.nodes].some(
        ([id, n]) => n === node && id !== hotspot && !this.hidden.has(id),
      );
      node.visible = visible || shownByAnother;
    }
  }

  /**
   * The floor drawn at a point of the scene, as the floor point there: in metres where it is, and
   * in scene pixels where the room's own camera sees it, which in a close-up is elsewhere than
   * where it is drawn. Null off the floor.
   */
  floorAt(screen: ScenePoint): FloorPoint | null {
    if (!this.floorMesh) return null;
    this.aim(screen, this.view);
    // In metres, a raised floor (a stage) is the floor drawn there.
    const floors =
      this.units === "metres"
        ? [this.floorMesh, ...this.raisedFloors()]
        : [this.floorMesh];
    const hit = this.raycaster.intersectObjects(floors)[0]?.point;
    if (!hit) return null;
    // In metres, the floor point is where it is, whatever the view.
    if (this.units === "metres") return { x: hit.x, y: hit.z };
    const ndc = hit.project(this.camera);
    return {
      x: ((ndc.x + 1) / 2) * SCENE_WIDTH,
      y: ((1 - ndc.y) / 2) * SCENE_HEIGHT,
    };
  }

  /**
   * The floor point to walk toward for any non-hotspot click in the scene: the floor directly
   * under the click if unobstructed, else the ground beneath a nearby scene surface (wall,
   * shopfront, furniture, kerb, or road within reach of the walkable floor), else the closest
   * visible point of the room's walkable floor on screen (so clicking sky or a distant backdrop
   * still brings the cat right below the click without shooting off down the street).
   */
  floorNear(screen: ScenePoint): FloorPoint | null {
    if (this.units !== "metres") {
      return (
        this.floorAt(screen) ??
        (this.walkable.length >= 3
          ? nearestWalkable(screen, this.walkable)
          : null)
      );
    }
    this.aim(screen, this.view);
    const floors = this.floorMesh
      ? [this.floorMesh, ...this.raisedFloors()]
      : this.raisedFloors();
    const floorHit =
      floors.length > 0
        ? (this.raycaster.intersectObjects(floors)[0] ?? null)
        : null;
    const sceneHit = this.model
      ? (this.raycaster
          .intersectObject(this.model, true)
          .find((h) => this.isVisibleInModel(h.object)) ?? null)
      : null;

    if (floorHit && (!sceneHit || floorHit.distance <= sceneHit.distance + 0.05)) {
      return { x: floorHit.point.x, y: floorHit.point.z };
    }
    if (sceneHit) {
      const pt: FloorPoint = { x: sceneHit.point.x, y: sceneHit.point.z };
      if (this.withinSceneReach(pt)) return pt;
    }
    if (this.walkable.length >= 3) {
      return (
        this.closestOnWalkableScreen(screen, true) ??
        this.closestOnWalkableScreen(screen, false)
      );
    }
    return floorHit ? { x: floorHit.point.x, y: floorHit.point.z } : null;
  }

  /** Whether a mesh and every ancestor up to the scene root is visible (excludes hidden hotspots and pick proxies). */
  private isVisibleInModel(object: Object3D): boolean {
    for (let o: Object3D | null = object; o; o = o.parent) {
      if (!o.visible) return false;
      if (o === this.model) break;
    }
    return true;
  }

  /**
   * Whether a 3D scene hit's ground projection lies near the room's walkable area (walls,
   * furniture, counters, kerbs) rather than a distant city backdrop or sky dome.
   */
  private withinSceneReach(pt: FloorPoint): boolean {
    const MAX_SCENE_REACH_M = 3.0;
    if (this.walkable.length >= 3) {
      const nearest = nearestWalkable(pt, this.walkable);
      return Math.hypot(pt.x - nearest.x, pt.y - nearest.y) <= MAX_SCENE_REACH_M;
    }
    if (this.floorMesh) {
      const box = new Box3().setFromObject(this.floorMesh);
      const dx = pt.x < box.min.x ? box.min.x - pt.x : pt.x > box.max.x ? pt.x - box.max.x : 0;
      const dz = pt.y < box.min.z ? box.min.z - pt.y : pt.y > box.max.z ? pt.y - box.max.z : 0;
      return Math.hypot(dx, dz) <= MAX_SCENE_REACH_M;
    }
    return false;
  }

  /**
   * Projects each edge of the room's walkable polygon onto the screen (clipping to the camera's
   * near plane and optionally the viewport) and recovers, with perspective-correct interpolation,
   * the walkable point closest on screen to `screen`. Horizontal offset is weighted slightly higher
   * so clicks high above a notched back wall stay directly beneath the pointer.
   */
  private closestOnWalkableScreen(
    screen: ScenePoint,
    clipToScreen: boolean,
  ): FloorPoint | null {
    const floorY = this.floorMesh
      ? new Box3().setFromObject(this.floorMesh).max.y
      : 0;
    const inv = this.view.matrixWorldInverse;
    const near = -Math.max(this.view.near, 0.1);
    let bestDist = Infinity;
    let best: FloorPoint | null = null;

    for (let i = 0; i < this.walkable.length; i++) {
      const a = this.walkable[i]!;
      const b = this.walkable[(i + 1) % this.walkable.length]!;
      const a3 = new Vector3(a.x, floorY, a.y);
      const b3 = new Vector3(b.x, floorY, b.y);
      let ca = a3.clone().applyMatrix4(inv);
      let cb = b3.clone().applyMatrix4(inv);
      if (ca.z > near && cb.z > near) continue;
      let t0 = 0;
      let t1 = 1;
      if (ca.z > near) {
        const f = (near - ca.z) / (cb.z - ca.z);
        ca = ca.clone().lerp(cb, f);
        t0 = f;
      } else if (cb.z > near) {
        const f = (near - cb.z) / (ca.z - cb.z);
        cb = cb.clone().lerp(ca, f);
        t1 = 1 - f;
      }
      const wa = a3.clone().lerp(b3, t0);
      const wb = a3.clone().lerp(b3, t1);
      const sa = this.toScene(wa.clone());
      const sb = this.toScene(wb.clone());
      let uMin = 0;
      let uMax = 1;
      if (clipToScreen) {
        const clipped = clipSegmentToRect(
          sa.x,
          sa.y,
          sb.x,
          sb.y,
          SCENE_WIDTH,
          SCENE_HEIGHT,
        );
        if (!clipped) continue;
        [uMin, uMax] = clipped;
      }
      const dx = sb.x - sa.x;
      const dy = sb.y - sa.y;
      const len2 = dx * dx + dy * dy;
      const uRaw =
        len2 < 1e-9
          ? uMin
          : ((screen.x - sa.x) * dx + (screen.y - sa.y) * dy) / len2;
      const u = Math.max(uMin, Math.min(uMax, uRaw));
      const px = sa.x + u * dx;
      const py = sa.y + u * dy;
      const dist = Math.hypot((px - screen.x) * 2, py - screen.y);
      if (dist < bestDist) {
        const waInv = (1 - u) / -ca.z;
        const wbInv = u / -cb.z;
        const alpha = wbInv / (waInv + wbInv);
        const w = wa.lerp(wb, alpha);
        bestDist = dist;
        best = { x: w.x, y: w.z };
      }
    }
    return best;
  }

  /**
   * The hotspot in the room whose hit area is drawn nearest at a point of the scene, if any.
   * When `options.moving` is given, static targets beat moving patrollers hit on the same ray so a
   * passing character never steals clicks meant for what stands behind it; `options.prefer` wins
   * ties within the winning tier when hit too.
   */
  hotspotAt(
    screen: ScenePoint,
    view: PerspectiveCamera = this.view,
    options?: PickOptions,
  ): string | null {
    this.aim(screen, view);
    const hits: { hotspot: string; distance: number }[] = [];
    for (const [hotspot, object] of this.hotspots) {
      if (this.hidden.has(hotspot) || this.scenery.has(hotspot)) continue;
      const hit = this.seenHit(hotspot, object);
      if (hit) hits.push({ hotspot, distance: hit.distance });
    }
    if (hits.length > 0) return chooseHit(hits, options);
    // Fallback for thin / L-shaped placed entity props (such as the mop and bucket) where a click
    // inside the prop's silhouette misses the narrow mesh triangles: test each visible entity's
    // tight 3D bounding box only when no triangle of any hotspot was hit directly.
    const boxHits: { hotspot: string; distance: number }[] = [];
    const box = new Box3();
    const hitPoint = new Vector3();
    for (const [hotspot, object] of this.hotspots) {
      if (
        this.hidden.has(hotspot) ||
        !this.entities.has(hotspot) ||
        object.getObjectByName("hit")
      )
        continue;
      object.updateMatrixWorld(true);
      box.setFromObject(object);
      if (box.isEmpty()) continue;
      const point = this.raycaster.ray.intersectBox(box, hitPoint);
      if (point) {
        boxHits.push({
          hotspot,
          distance: this.raycaster.ray.origin.distanceTo(point),
        });
      }
    }
    return chooseHit(boxHits, options);
  }

  /**
   * The hotspot a finger means at a point of the scene. A small hotspot (under twice `reach`
   * across or down, in scene pixels) drawn within `reach` of the point wins, the nearest first,
   * even over a wide one drawn right there: so a thin map pin is a target about 2 x `reach` wide
   * (44 CSS pixels), over the map's streets behind it. Else the hotspot drawn there, if any; a
   * click just beside a character or a wide part of the scene still walks there.
   */
  hotspotNear(
    screen: ScenePoint,
    reach: number,
    view: PerspectiveCamera = this.view,
    options?: PickOptions,
  ): string | null {
    const exact = this.hotspotAt(screen, view, options);
    if (!(reach > 0)) return exact;
    const moving = options?.moving;
    const exactIsStill = exact !== null && !moving?.has(exact);
    const small = [...this.hotspots].filter(([hotspot]) => {
      if (this.hidden.has(hotspot) || this.scenery.has(hotspot)) return false;
      // Never let a small moving patroller off to the side steal a direct hit on a static target.
      if (exactIsStill && moving?.has(hotspot)) return false;
      const rect = this.hotspotBounds(hotspot, view);
      return rect !== null && Math.min(rect.width, rect.height) < 2 * reach;
    });
    if (exact !== null && small.some(([hotspot]) => hotspot === exact))
      return exact;
    for (const ring of [reach / 3, (2 * reach) / 3, reach]) {
      const ringHits: { hotspot: string; distance: number }[] = [];
      for (let k = 0; k < RAYS; k++) {
        const angle = (2 * Math.PI * k) / RAYS;
        this.aim(
          {
            x: screen.x + ring * Math.cos(angle),
            y: screen.y + ring * Math.sin(angle),
          },
          view,
        );
        for (const [hotspot, object] of small) {
          const hit = this.seenHit(hotspot, object);
          if (hit) ringHits.push({ hotspot, distance: hit.distance });
        }
      }
      const picked = chooseHit(ringHits, options);
      if (picked !== null) return picked;
    }
    return exact;
  }

  /**
   * While the view cuts back from a close-up or a zoom to the room's own view, the hotspot a finger
   * means at a point as the room will stand once the cut is over: a click aimed at where a hotspot
   * stood before the close-up, made as the camera is still on its way back (QA 2026-12-04, item 13).
   * Null when the view is not cutting back to the room's own view.
   */
  settledHotspotNear(
    screen: ScenePoint,
    reach: number,
    options?: PickOptions,
  ): string | null {
    if (
      !this.shot ||
      this.dolly ||
      this.zoomOn !== null ||
      this.closeUpOn !== null
    )
      return null;
    const settled = this.view.clone();
    const { position, quaternion, fov } = this.roomPose();
    settled.position.copy(position);
    settled.quaternion.copy(quaternion);
    settled.fov = fov;
    settled.updateProjectionMatrix();
    settled.updateMatrixWorld(true);
    return this.hotspotNear(screen, reach, settled, options);
  }

  /** Draws the band's name on the feed's banner (schema 1.50 / 1.56, #598); null while it has none. */
  setBandName(name: string | null): void {
    this.signs?.setBandName(name);
  }

  /** Draws the live unread count (`42 UNREAD` / `0 UNREAD`) on the inbox's split-flap counter, and the bare number on the phone's Inbox badge. */
  setUnreadCount(count: number): void {
    this.signs?.setUnreadCount(count);
  }

  /** What the inbox's unread counter or the phone's Inbox badge currently displays (for tests), or null in a scene without either. */
  get unreadCount(): string | null {
    return this.signs?.unreadCount ?? null;
  }

  /** Draws the band's page on the feed (#608, #598), resolving once its faces (image URLs, the band's in order) are up. */
  async setPage(page: PageStats, faces: readonly (string | null)[]): Promise<void> {
    await this.signs?.setPage(page, faces);
  }

  /** What the feed's like counter shows (for tests), or null in a room without one. */
  get likeCount(): string | null {
    return this.signs?.likeCount ?? null;
  }

  /** What the feed scene's banner signs currently display (for tests). */
  get feedSign(): SceneSigns["feedSign"] {
    return this.signs?.feedSign ?? null;
  }

  /** Whether a ray through `screen` hits the feed's `band-name` banner (schema 1.50, #602). */
  hitsBandName(
    screen: ScenePoint,
    view: PerspectiveCamera = this.view,
  ): boolean {
    const box = this.signs?.bannerBox;
    if (!box) return false;
    this.aim(screen, view);
    return this.raycaster.ray.intersectsBox(box);
  }

  /** Projected scene-pixel bounds of the feed's `band-name` banner, or null if this room has none. */
  bandNameBounds(view: PerspectiveCamera = this.view): Rect | null {
    const box = this.signs?.bannerBox;
    return box ? this.projectBox(box, view) : null;
  }

  /** The projected bounds of what a hotspot is drawn as, or null if the room draws it as nothing. */
  hotspotBounds(
    hotspot: string,
    view: PerspectiveCamera = this.view,
  ): Rect | null {
    const object = this.hotspots.get(hotspot);
    if (!object) return null;
    object.updateMatrixWorld(true);
    const box = new Box3().setFromObject(object);
    if (box.isEmpty()) return null;
    // What goes down through the floor (a stairwell) is not seen under it.
    if (this.floorMesh && box.max.y > 0) box.min.y = Math.max(box.min.y, 0);
    return this.projectBox(box, view);
  }

  private projectBox(box: Box3, view: PerspectiveCamera = this.view): Rect {
    const xs: number[] = [];
    const ys: number[] = [];
    for (const x of [box.min.x, box.max.x]) {
      for (const y of [box.min.y, box.max.y]) {
        for (const z of [box.min.z, box.max.z]) {
          const at = this.toScene(new Vector3(x, y, z), view);
          xs.push(at.x);
          ys.push(at.y);
        }
      }
    }
    const left = Math.min(...xs);
    const top = Math.min(...ys);
    return {
      x: left,
      y: top,
      width: Math.max(...xs) - left,
      height: Math.max(...ys) - top,
    };
  }

  /** Where a model's `anchor_<name>` node is in the scene, if it has one. */
  anchor(who: string, name: "head" | "hand_r"): ScenePoint | null {
    const model = who === "player" ? this.player : this.entities.get(who);
    const node = model?.getObjectByName(`anchor_${name}`);
    if (node) {
      const at = node.getWorldPosition(new Vector3());
      // Behind the camera (it is in on something in front of them): out of the shot, below it. The
      // projection would mirror the point, maybe into the view.
      const behind = at.clone().applyMatrix4(this.view.matrixWorldInverse).z >= 0;
      return behind ? { x: SCENE_WIDTH / 2, y: 2 * SCENE_HEIGHT } : this.toScene(at);
    }
    // A part of the scene that speaks (a crowd): its head is the top middle of what it draws.
    const part = model ? undefined : this.nodes.get(who);
    if (name !== "head" || !part?.visible) return null;
    const box = new Box3().setFromObject(part);
    if (box.isEmpty()) return null;
    return this.toScene(
      new Vector3(
        (box.min.x + box.max.x) / 2,
        box.max.y,
        (box.min.z + box.max.z) / 2,
      ),
    );
  }

  /**
   * Where the ray aimed now meets a hotspot's hit area, unless the floor is in the way: a click on
   * the boards in front of a stairwell is a walk, not the stairs that go down behind them.
   */
  private seenHit(hotspot: string, object: Object3D): Intersection | null {
    const hit = this.raycaster.intersectObjects(this.hitArea(hotspot, object), true)[0];
    if (!hit) return null;
    const floor = this.floorMesh && this.raycaster.intersectObject(this.floorMesh, true)[0];
    if (floor && floor.distance < hit.distance && hit.point.y < floor.point.y - UNDER_FLOOR) return null;
    return hit;
  }

  /**
   * What a ray has to meet to pick a hotspot: a part of the scene's `hit_<node>`, or an entity's
   * `hit` proxy if its model has one (asset contract), else its visible meshes; and the scene's
   * own `hit_<hotspot-id>` for an entity's, if it has one (the building a map pin marks).
   */
  private hitArea(hotspot: string, object: Object3D): Object3D[] {
    if (!this.entities.has(hotspot)) return [object];
    const area = this.areas.get(hotspot);
    const extra = area ? [area] : [];
    const proxy = object.getObjectByName("hit");
    if (proxy) return [proxy, ...extra];
    const meshes: Object3D[] = [];
    object.traverseVisible((child) => {
      if (child instanceof Mesh) meshes.push(child);
    });
    return [...meshes, ...extra];
  }

  /**
   * Builds a crisp two-step indie-dusk contact shadow beneath a character's feet (STYLE.md: flat
   * `#141218`, combined ~44% directly under the soles with a stepped outer rim) so standing and
   * walking characters stay visually planted even inside shadows, bright interiors, or online rooms.
   */
  private addContactShadow(who: string, object: Object3D, scale: number): void {
    if (!this.contactShadowGeo) {
      this.contactShadowGeo = new CircleGeometry(1, 20);
      this.contactShadowGeo.rotateX(-Math.PI / 2);
      const makeMat = (opacity: number) =>
        new MeshBasicMaterial({
          color: CONTACT_SHADOW_COLOR,
          transparent: true,
          opacity,
          depthWrite: false,
          polygonOffset: true,
          polygonOffsetFactor: -1,
          polygonOffsetUnits: -1,
        });
      this.contactOuterMat = makeMat(CONTACT_OUTER_OPACITY);
      this.contactInnerMat = makeMat(CONTACT_INNER_OPACITY);
    }
    object.updateMatrixWorld(true);
    const footL = object.getObjectByName("foot_l");
    const footR = object.getObjectByName("foot_r");
    let rx: number;
    let rz: number;
    if (footL && footR) {
      const span = footL
        .getWorldPosition(new Vector3())
        .distanceTo(footR.getWorldPosition(new Vector3()));
      rx = MathUtils.clamp(
        span * 0.85 + 0.13 * scale,
        0.17 * scale,
        0.36 * scale,
      );
      rz = MathUtils.clamp(rx * 0.62, 0.11 * scale, 0.24 * scale);
    } else {
      const box = drawnBox(object);
      const width = box.isEmpty() ? 0.4 * scale : box.max.x - box.min.x;
      rx = MathUtils.clamp(width * 0.42, 0.18 * scale, 0.4 * scale);
      rz = MathUtils.clamp(rx * 0.68, 0.12 * scale, 0.28 * scale);
    }
    const group = new Group();
    group.name = `contact_shadow_${who}`;
    const outer = new Mesh(this.contactShadowGeo, this.contactOuterMat!);
    outer.scale.set(rx, 1, rz);
    outer.raycast = () => {};
    outer.castShadow = false;
    outer.receiveShadow = false;
    const inner = new Mesh(this.contactShadowGeo, this.contactInnerMat!);
    inner.scale.set(rx * 0.72, 1, rz * 0.68);
    inner.position.y = 0.0005;
    inner.raycast = () => {};
    inner.castShadow = false;
    inner.receiveShadow = false;
    group.add(outer, inner);
    this.contactShadows.set(who, group);
    this.contactShadowGroup.add(group);
  }

  /** Two flat rings of light on the floor round a memory (STYLE.md: two steps, no blur), in how it felt. */
  setGlow(who: string, color: string): void {
    const object = this.entities.get(who);
    if (!object) return;
    this.dropGlow(who);
    const box = drawnBox(object);
    const radius = box.isEmpty() ? GLOW_MIN_M : MathUtils.clamp(Math.max(box.max.x - box.min.x, box.max.z - box.min.z) * 0.6, GLOW_MIN_M, GLOW_MAX_M);
    const group = new Group();
    group.name = `feeling_glow_${who}`;
    for (const [size, opacity] of [[1, 0.35], [0.72, 0.6]] as const) {
      const disc = new Mesh(
        new CircleGeometry(radius * size, 32).rotateX(-Math.PI / 2),
        new MeshBasicMaterial({ color, transparent: true, opacity, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 }),
      );
      disc.raycast = () => {};
      group.add(disc);
    }
    this.feelingGlows.set(who, group);
    this.contactShadowGroup.add(group);
  }

  private dropGlow(who: string): void {
    const glow = this.feelingGlows.get(who);
    if (!glow) return;
    glow.traverse((part) => {
      if (!(part instanceof Mesh)) return;
      part.geometry.dispose();
      (part.material as MeshBasicMaterial).dispose();
    });
    glow.removeFromParent();
    this.feelingGlows.delete(who);
  }

  /** Keeps each character's grounded contact shadow under their feet and hides it when absent, seated, or lying. */
  private updateContactShadows(): void {
    for (const [who, glow] of this.feelingGlows) {
      const object = this.entities.get(who);
      glow.visible = object?.visible ?? false;
      if (object) glow.position.set(object.position.x, object.position.y + CONTACT_SHADOW_Y / 2, object.position.z);
    }
    for (const [who, shadow] of this.contactShadows) {
      const object = who === "player" ? this.player : this.entities.get(who);
      const actor = this.actors.get(who);
      if (
        !object ||
        !object.visible ||
        this.sitting.has(who) ||
        actor?.sits ||
        actor?.clip === "lie"
      ) {
        shadow.visible = false;
        continue;
      }
      shadow.visible = true;
      shadow.position.set(
        object.position.x,
        object.position.y + CONTACT_SHADOW_Y,
        object.position.z,
      );
      shadow.rotation.y = object.rotation.y;
    }
  }

  private stand(object: Object3D, at: FloorPoint): boolean {
    const world = this.ground(at);
    if (world) object.position.copy(world);
    return world !== null;
  }

  /** The raised floors stood on now: the scene's, and those of the placed objects drawn. */
  private raisedFloors(): Object3D[] {
    return this.levels.filter((level) => this.levelOwners.get(level)?.visible ?? true);
  }

  /** The ground under a floor point, which may be off-screen or past the floor's edge. */
  private ground(at: FloorPoint): Vector3 | null {
    return this.units === "metres" ? this.groundBelow(at) : this.groundSeen(at);
  }

  /**
   * The ground at a floor point in metres, (x, z) on the ground plane: the floor's top there, else
   * the scene's own ground nearest the floor's height there (a road below the kerb, not an awning
   * over it), else the floor's plane.
   */
  private groundBelow({ x, y: z }: FloorPoint): Vector3 | null {
    if (!this.floorMesh) return new Vector3(x, 0, z);
    const height = new Box3().setFromObject(this.floorMesh).max.y;
    const above =
      new Box3().setFromObject(this.model ?? this.floorMesh).max.y + 1;
    this.raycaster.set(new Vector3(x, above, z), new Vector3(0, -1, 0));
    // The topmost of the floor and the raised floors over it.
    const floor = this.raycaster.intersectObjects([
      this.floorMesh,
      ...this.raisedFloors(),
    ])[0];
    if (floor) return floor.point;
    const grounds = this.model
      ? this.raycaster
          .intersectObject(this.model, true)
          .filter(
            (hit) =>
              !!hit.face &&
              hit.face.normal.clone().transformDirection(hit.object.matrixWorld)
                .y > 0.7 &&
              !this.inHotspot(hit.object),
          )
      : [];
    const nearest = grounds.sort(
      (a, b) => Math.abs(a.point.y - height) - Math.abs(b.point.y - height),
    )[0];
    return nearest ? nearest.point : new Vector3(x, height, z);
  }

  /**
   * The ground under a point of the scene as the room's own camera sees it (a room in scene
   * pixels), even one the camera doesn't see (off-screen, past the floor's edge): the floor where
   * there is one, else the scene's own ground there (a road below the kerb, say: the nearest
   * upward-facing surface of the scene model that is no hotspot), else the floor's plane.
   */
  private groundSeen(screen: ScenePoint): Vector3 | null {
    const floor = this.floor(screen);
    if (floor) return floor;
    if (!this.floorMesh) return null;
    if (this.model) {
      this.aim(screen);
      const ground = this.raycaster
        .intersectObject(this.model, true)
        .find(
          (hit) =>
            !!hit.face &&
            hit.face.normal.clone().transformDirection(hit.object.matrixWorld)
              .y > 0.7 &&
            !this.inHotspot(hit.object),
        );
      if (ground) return ground.point;
    }
    const height = new Box3().setFromObject(this.floorMesh).max.y;
    this.aim(screen);
    return this.raycaster.ray.intersectPlane(
      new Plane(new Vector3(0, 1, 0), -height),
      new Vector3(),
    );
  }

  /** The floor under a point of the scene, or null where the camera sees no floor. */
  private floor(screen: ScenePoint): Vector3 | null {
    if (!this.floorMesh) return null;
    this.aim(screen);
    return this.raycaster.intersectObject(this.floorMesh)[0]?.point ?? null;
  }

  /** Points the raycaster through a point of the scene, from the room's own camera unless told another. */
  private aim(
    screen: ScenePoint,
    camera: PerspectiveCamera = this.camera,
  ): void {
    const ndc = new Vector2(
      (screen.x / SCENE_WIDTH) * 2 - 1,
      1 - (screen.y / SCENE_HEIGHT) * 2,
    );
    this.raycaster.setFromCamera(ndc, camera);
  }

  /** Where a point of the world is drawn, in the view the room is drawn with. */
  private toScene(
    world: Vector3,
    view: PerspectiveCamera = this.view,
  ): ScenePoint {
    const ndc = world.project(view);
    return {
      x: ((ndc.x + 1) / 2) * SCENE_WIDTH,
      y: ((1 - ndc.y) / 2) * SCENE_HEIGHT,
    };
  }
}

/**
 * Picks the winning hotspot from raycast hits: static targets (not in `options.moving`) win over
 * moving patrollers so a character walking past only wins when clicked on its own body and not over
 * a static target; within the winning tier, `options.prefer` wins when hit, else the nearest hit.
 */
function chooseHit(
  hits: readonly { hotspot: string; distance: number }[],
  options?: PickOptions,
): string | null {
  if (hits.length === 0) return null;
  const moving = options?.moving;
  const still =
    moving && moving.size > 0
      ? hits.filter((h) => !moving.has(h.hotspot))
      : hits;
  const pool = still.length > 0 ? still : hits;
  const prefer = options?.prefer;
  if (prefer && pool.some((h) => h.hotspot === prefer)) return prefer;
  let nearest = pool[0]!;
  for (let i = 1; i < pool.length; i++) {
    if (pool[i]!.distance < nearest.distance) nearest = pool[i]!;
  }
  return nearest.hotspot;
}

/** Scales `object` down, if it is taller than `than`, to its height. */
function fitTo(object: Object3D, than: Object3D): void {
  const height = (o: Object3D) => {
    o.updateMatrixWorld(true);
    const box = new Box3().setFromObject(o);
    return box.isEmpty() ? 0 : box.max.y - box.min.y;
  };
  const tall = height(object);
  const limit = height(than);
  if (tall > limit && limit > 0) object.scale.multiplyScalar(limit / tall);
}

/** Liang-Barsky clip of 2D segment `(ax, ay) -> (bx, by)` against `[0, width] x [0, height]`. */
function clipSegmentToRect(
  ax: number,
  ay: number,
  bx: number,
  by: number,
  width: number,
  height: number,
): readonly [number, number] | null {
  let u0 = 0;
  let u1 = 1;
  const dx = bx - ax;
  const dy = by - ay;
  const clip = (p: number, q: number): boolean => {
    if (Math.abs(p) < 1e-12) return q >= 0;
    const r = q / p;
    if (p < 0) {
      if (r > u1) return false;
      if (r > u0) u0 = r;
    } else {
      if (r < u0) return false;
      if (r < u1) u1 = r;
    }
    return true;
  };
  if (
    clip(-dx, ax) &&
    clip(dx, width - ax) &&
    clip(-dy, ay) &&
    clip(dy, height - ay)
  ) {
    return [u0, u1];
  }
  return null;
}
