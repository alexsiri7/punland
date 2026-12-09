import {
  Box3,
  type Color,
  DataTexture,
  DirectionalLight,
  HemisphereLight,
  MeshBasicMaterial,
  MeshToonMaterial,
  NearestFilter,
  type PerspectiveCamera,
  Raycaster,
  RedFormat,
  type Scene,
  Vector2,
  Vector3,
} from 'three';

/**
 * docs/design/STYLE.md in 3D: two tones per material with a hard terminator, light from the
 * upper left throwing hard shadows down and to the right, and no outlines. The grain is a CSS
 * overlay (style.css, `.grain`).
 *
 * Light is in Three's physical units, where a diffuse surface lit with intensity π shows its own
 * colour: the key and hemisphere fill add up to that on the lit side. The shade is the key
 * light's ramp step plus the indie-dusk hemisphere fill (cool dusk sky from above, warm brick/wood
 * bounce from below), and a cast shadow leaves the hemisphere fill alone. Emissive light-source
 * materials (`bulb`, `bulbs`, `window-glow`, `door-glass`, `lamp-inner`, `screen-glow`, etc.) stay
 * unlit so lamps, windows, and online UI glow cleanly without catching shadow stripes.
 */
const KEY = Math.PI * 0.75;
const AMBIENT = Math.PI * 0.28;
const SHADE_STEP = 0.52;
const KEY_TINT = 0xfff6ea;
const SKY_FILL = 0x8694cc;
const GROUND_FILL = 0xd6a47c;
/**
 * The online world's bright screen (the owner, 2026-12-08: the dusk light read as too dark there):
 * a stronger, near-white fill from above (UI text cream) and a softer cast shadow, so the light
 * screen reads as lit by itself. Two tones and hard shadows still hold.
 */
const SCREEN = { key: Math.PI * 0.8, ambient: Math.PI * 0.62, sky: 0xe8e4dc, ground: 0xd9cdb4 };

const GLOW_MATERIALS = new Set([
  'bulb',
  'bulbs',
  'window-glow',
  'door-glass',
  'lamp-inner',
  'lamp-liner',
  'lamp-glow',
  'lamp-amber',
  'stair-glow',
  'exit-glow',
  'glass-warm',
  'stage-glow',
  'stage-glow-bright',
  'mirror-light',
  'screen-glow',
  'flame',
  'flame-hot',
  'neon',
]);

const ramp = new DataTexture(new Uint8Array([Math.round(SHADE_STEP * 255), 255]), 2, 1, RedFormat);
ramp.minFilter = NearestFilter;
ramp.magFilter = NearestFilter;
ramp.generateMipmaps = false;
ramp.needsUpdate = true;

/** Whether a glTF material name denotes a self-lit light source (bulb, glowing window, UI screen). */
export function isGlowMaterial(name: string): boolean {
  return GLOW_MATERIALS.has(name.split('.')[0]!);
}

/** A material in its base tone, shaded by the two-step toon ramp. */
export function toonMaterial(base: Color | string | undefined): MeshToonMaterial {
  return new MeshToonMaterial({ ...(base !== undefined && { color: base }), gradientMap: ramp });
}

/** An unlit self-glowing material for bulbs, lit windows, and glowing online UI accents. */
export function glowMaterial(base: Color | string | undefined): MeshBasicMaterial {
  return new MeshBasicMaterial({ ...(base !== undefined && { color: base }) });
}

/**
 * How far from the camera, in metres, the key light's shadows reach: past every room's back wall,
 * the dream's stage and the feed's far blocks, short of the sky and the city backdrops.
 */
export const SHADOW_REACH = 20;
/** How far past what the camera sees, towards the light, a shadow's caster can be: an awning above the view. */
const CASTER_REACH = 10;
const SHADOW_MAP = 2048;
/** How many rays across and down the view find what it sees, to fit the shadows to. */
const SAMPLES = { across: 33, down: 17 };
/** How far, in metres, what the view sees between its rays can reach past their points. */
const BETWEEN_RAYS = 0.5;

/**
 * Lights `scene` from the upper left, with hard shadows from the key light over what `view` sees
 * of it, up to SHADOW_REACH, with BETWEEN_RAYS to spare, plus an indie-dusk hemisphere fill (cool
 * dusk sky above, warm ground bounce below). Fitting the shadow map to that, and not to the whole
 * scene with its distant sky or a span that fits every room, keeps its texels small, and the normal
 * bias of a couple of texels keeps lit surfaces from shadowing themselves in stripes, most on the
 * walls the light only grazes. Gives the key light, which a following camera moves along with it
 * (Room.followPlayer), so the shadows cover what it sees wherever it pans.
 */
export function light(scene: Scene, view?: PerspectiveCamera, lit: 'dusk' | 'screen' = 'dusk'): DirectionalLight {
  const screen = lit === 'screen';
  scene.add(
    screen
      ? new HemisphereLight(SCREEN.sky, SCREEN.ground, SCREEN.ambient)
      : new HemisphereLight(SKY_FILL, GROUND_FILL, AMBIENT),
  );
  const key = new DirectionalLight(KEY_TINT, screen ? SCREEN.key : KEY);
  key.position.set(-6, 9, 2);
  if (view) {
    const camera = key.shadow.camera;
    camera.position.copy(key.position);
    camera.lookAt(key.target.position);
    camera.updateMatrixWorld();
    const seen = new Box3();
    for (const point of seenFrom(view, scene)) seen.expandByPoint(point.applyMatrix4(camera.matrixWorldInverse));
    key.castShadow = !seen.isEmpty();
    seen.expandByScalar(BETWEEN_RAYS);
    key.shadow.mapSize.set(SHADOW_MAP, SHADOW_MAP);
    camera.left = seen.min.x;
    camera.right = seen.max.x;
    camera.bottom = seen.min.y;
    camera.top = seen.max.y;
    // The shadow camera looks down its -z axis.
    camera.near = -seen.max.z - CASTER_REACH;
    camera.far = -seen.min.z;
    camera.updateProjectionMatrix();
    key.shadow.normalBias = (2 * Math.max(seen.max.x - seen.min.x, seen.max.y - seen.min.y)) / SHADOW_MAP;
  }
  scene.add(key);
  return key;
}

/**
 * The nearest points of `scene` that rays from `view` across its picture meet, up to SHADOW_REACH,
 * or, for a ray that meets nothing that near, its point at SHADOW_REACH: what is seen between a ray
 * that meets the room and one that passes it lies between their points. None when no ray meets it.
 */
function seenFrom(view: PerspectiveCamera, scene: Scene): Vector3[] {
  view.updateMatrixWorld();
  const raycaster = new Raycaster();
  raycaster.far = SHADOW_REACH;
  const seen: Vector3[] = [];
  let met = false;
  for (let i = 0; i < SAMPLES.across; i++) {
    for (let j = 0; j < SAMPLES.down; j++) {
      const at = new Vector2((2 * i) / (SAMPLES.across - 1) - 1, (2 * j) / (SAMPLES.down - 1) - 1);
      raycaster.setFromCamera(at, view);
      const hit = raycaster.intersectObject(scene)[0];
      met ||= hit !== undefined;
      seen.push(hit ? hit.point : raycaster.ray.at(SHADOW_REACH, new Vector3()));
    }
  }
  return met ? seen : [];
}
