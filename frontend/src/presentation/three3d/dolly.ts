import { Euler, MathUtils, PerspectiveCamera, Quaternion, Spherical, Vector3 } from 'three';

/**
 * The camera's moves on a face and on a singer, as pure functions of time.
 *
 * A dolly zoom (the "Vertigo" or "Jaws" shot) keeps what it frames the same size while the lens
 * changes: a thing `half` metres tall either side of the frame's middle fills the frame at
 * distance d = half / tan(fov / 2), so the camera backs away as the field of view narrows, and
 * everything nearer or further than the subject grows or shrinks around it.
 *
 * A conversation's shots follow the rule of thirds (THIRDS, `aimAt`): a face is put where the
 * lines a third of the way across and down the frame cross, not in its middle.
 */

/** The lens a dolly zoom starts with (wide, close) and ends with (narrow, far), in degrees. */
export const DOLLY_FOV = { wide: 60, narrow: 16 } as const;

/** How far from a subject the camera is when `half` metres fill half the frame's height at `fov` degrees. */
export function dollyDistance(half: number, fov: number): number {
  return half / Math.tan(MathUtils.degToRad(fov) / 2);
}

/** The field of view, in degrees, at which `half` metres fill half the frame's height from `distance`. */
export function dollyFov(half: number, distance: number): number {
  return MathUtils.radToDeg(2 * Math.atan(half / distance));
}

/** Where a camera is, which way it looks and its lens, in degrees. */
export interface CameraPose {
  position: Vector3;
  quaternion: Quaternion;
  fov: number;
}

const ease = (t: number) => t * t * (3 - 2 * t);

export interface DollyShot {
  /** The point the camera looks at: the middle of the face. */
  subject: Vector3;
  /** From the subject towards the camera, a unit vector. */
  back: Vector3;
  /** Half the frame's height at the subject, in metres: what stays the same size. */
  half: number;
  /** The lens it starts and ends with, in degrees; the end may be wider than DOLLY_FOV.narrow when the room is small. */
  from: number;
  to: number;
  ms: number;
}

/**
 * A dolly zoom on `subject`, from the side `towards` is on (the room's camera), framing `half`
 * metres either side of it, over `ms`; it never backs further than `room` metres from the subject
 * (where the room's own camera is), so it stays inside the room: the lens then ends wider.
 */
export function dollyShot(subject: Vector3, towards: Vector3, half: number, ms: number, room: number): DollyShot {
  const back = towards.clone().sub(subject).normalize();
  const to = Math.max(DOLLY_FOV.narrow, Math.min(DOLLY_FOV.wide, dollyFov(half, room)));
  return { subject: subject.clone(), back, half, from: DOLLY_FOV.wide, to, ms };
}

/** Where the camera is `elapsed` ms into a dolly zoom: eased in and out, the subject the same size throughout. */
export function dollyPose(shot: DollyShot, elapsed: number): { position: Vector3; quaternion: Quaternion; fov: number } {
  const t = ease(MathUtils.clamp(shot.ms > 0 ? elapsed / shot.ms : 1, 0, 1));
  const fov = MathUtils.lerp(shot.from, shot.to, t);
  const position = shot.subject.clone().addScaledVector(shot.back, dollyDistance(shot.half, fov));
  const camera = new PerspectiveCamera();
  camera.position.copy(position);
  camera.lookAt(shot.subject);
  return { position, quaternion: camera.quaternion.clone(), fov };
}

/**
 * A song's camera: while a zoom is held on a character, the view moves in slowly and swings a
 * little around them, so a song is filmed rather than stared at, and never fast enough to feel
 * like a boat (DRIFT_MS). PUSH is how much nearer it ends up, eased in over PUSH_MS; ORBIT is how
 * far it swings round them at most, there and back once every ORBIT_MS.
 */
export const SONG = { PUSH: 0.22, PUSH_MS: 9000, ORBIT: 9, ORBIT_MS: 26000 } as const;

/** How much of the way in the song camera has moved, and how far round it has swung (degrees), `age` ms into a zoom. */
export function songMove(age: number): { push: number; orbit: number } {
  const push = SONG.PUSH * (1 - Math.exp(-Math.max(age, 0) / SONG.PUSH_MS));
  const orbit = (SONG.ORBIT * (1 - Math.cos((2 * Math.PI * Math.max(age, 0)) / SONG.ORBIT_MS))) / 2;
  return { push, orbit };
}

/** The camera at `position` looking at `centre`, moved `push` of the way in and swung `orbit` degrees round it. */
export function songPose(
  position: Vector3,
  centre: Vector3,
  age: number,
): { position: Vector3; quaternion: Quaternion } {
  const { push, orbit } = songMove(age);
  const offset = position.clone().sub(centre).multiplyScalar(1 - push);
  offset.applyAxisAngle(new Vector3(0, 1, 0), MathUtils.degToRad(orbit));
  const moved = centre.clone().add(offset);
  const camera = new PerspectiveCamera();
  camera.position.copy(moved);
  camera.lookAt(centre);
  return { position: moved, quaternion: camera.quaternion.clone() };
}

/**
 * A camera on its way from `far` to `near` round `centre`, `t` (0 to 1) of the way there: it swings
 * round to `near`'s side first and closes in after, turned to `centre` meanwhile, so it passes
 * whoever stands between them rather than going through them.
 */
export function sweptPose(far: CameraPose, near: CameraPose, centre: Vector3, t: number): CameraPose {
  const out = new Spherical().setFromVector3(far.position.clone().sub(centre));
  const close = new Spherical().setFromVector3(near.position.clone().sub(centre));
  const swung = 1 - (1 - t) ** 3;
  const turn = MathUtils.euclideanModulo(close.theta - out.theta + Math.PI, 2 * Math.PI) - Math.PI;
  const position = new Vector3()
    .setFromSphericalCoords(
      MathUtils.lerp(out.radius, close.radius, t),
      MathUtils.lerp(out.phi, close.phi, swung),
      out.theta + turn * swung,
    )
    .add(centre);
  const camera = new PerspectiveCamera();
  camera.position.copy(position);
  camera.lookAt(centre);
  return {
    position,
    quaternion: far.quaternion.clone().slerp(camera.quaternion, swung).slerp(near.quaternion, t),
    fov: MathUtils.lerp(far.fov, near.fov, t),
  };
}

/**
 * The rule of thirds in normalised device coordinates (-1 to 1 across and up the frame): the
 * lines a third of the way in from each edge are at -1/3 and +1/3.
 */
export const THIRDS = 1 / 3;

/**
 * The way a camera at `position`, with a `fov` degree lens on a frame `aspect` wide to 1 high,
 * looks so that `target` is drawn at (`x`, `y`) in normalised device coordinates (-1 to 1, up is
 * +y), level: turned and tilted only, never rolled, so the horizon stays flat.
 */
export function aimAt(position: Vector3, target: Vector3, x: number, y: number, fov: number, aspect: number): Quaternion {
  const t = Math.tan(MathUtils.degToRad(fov) / 2);
  // The target's direction as the camera sees it, and in the world.
  const seen = new Vector3(x * aspect * t, y * t, -1);
  const v = target.clone().sub(position);
  const k = v.length() / seen.length();
  const level = Math.hypot(v.x, v.z);
  const across = MathUtils.clamp(k * seen.x, -level, level);
  // Turned about the vertical so that, once tilted, the target is `across` to the side.
  const ahead = -Math.sqrt(Math.max(level * level - across * across, 0));
  const yaw = Math.atan2(v.x, v.z) - Math.atan2(across, ahead);
  // Tilted so that the target is at its height.
  const pitch = Math.atan2(v.y, ahead) - Math.atan2(k * seen.y, -k);
  return new Quaternion().setFromEuler(new Euler(-pitch, yaw, 0, 'YXZ'));
}
