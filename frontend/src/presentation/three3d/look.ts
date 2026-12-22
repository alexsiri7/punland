import {
  Box3,
  Color,
  DataTexture,
  DirectionalLight,
  Fog,
  HemisphereLight,
  Mesh,
  MeshBasicMaterial,
  MeshToonMaterial,
  NearestFilter,
  type Object3D,
  type PerspectiveCamera,
  Raycaster,
  RedFormat,
  type Scene,
  Vector2,
  Vector3,
  Vector4,
} from 'three';
import type { Lighting } from '../../domain';
import { palette } from '../theme';

/**
 * docs/design/STYLE.md in 3D: two tones per material with a hard terminator, light from the
 * upper left throwing hard shadows down and to the right, violet-shifted shade/shadow tones,
 * subtle warm pools of lamp/window light, crisp character rim separation, and stylized specular
 * glints on brass, glass and lacquer — tuned to stay fast even under software rasterization.
 */
const KEY = Math.PI * 0.75;
const AMBIENT = Math.PI * 0.28;
const SHADE_STEP = 0.52;
const KEY_TINT = 0xfff6ea;
const SKY_FILL = 0x8694cc;
const GROUND_FILL = 0xd6a47c;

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

/** Materials that should not cast shadows (interior ceilings that would black out the room, far backdrops, flat floor seams, self-lit bulbs). */
const NO_SHADOW_CAST = new Set([
  'ceiling',
  'ceiling-seam',
  'joists',
  'depth-0',
  'depth-1',
  'depth-2',
  'depth-3',
  'sky',
  'horizon',
  'haze',
  'haze-warm',
  'dusk',
  'dusk-mid',
  'night',
  'board-seams',
  'paving-joints',
  'pavement-seam',
  'road-marking',
  'mortar',
]);

/** Materials that catch a crisp, hard-stepped specular glint (metals, glass, bottles, guitars, lacquered bar tops). */
const GLOSS_MATERIALS = new Set([
  'brass',
  'brass-warm',
  'brass-bright',
  'chrome',
  'copper',
  'copper-dark',
  'glazing',
  'glass-sheen',
  'dark-pane',
  'dark-window',
  'mirror-sheen',
  'bar-top',
  'tap-red',
  'tap-bar',
  'tap-black',
  'bottle-green',
  'bottle-amber',
  'bottle-purple',
  'bottle-red',
  'guitar',
  'guitar-red',
  'guitar-spruce',
  'stage-nosing',
]);

/** Kept to 3 branchless squared-distance pools so fragment cost stays tiny even on SwiftShader / mobile GPUs. */
const MAX_POOLS = 3;

/** Room-level uniforms shared across every toon material in the active room (zero extra programs, zero per-room clones). */
const ROOM_UNIFORMS = {
  uShadowTint: { value: new Color(0x9c94c0) },
  uRimColor: { value: new Color(0xd8e0f5) },
  uRimStrength: { value: 0.16 },
  uSpecColor: { value: new Color(0xfff6e6) },
  /** xyz = pool world position, w = 1 / (radius * radius) (0 when inactive). */
  uPoolPos: { value: Array.from({ length: MAX_POOLS }, () => new Vector4(0, 0, 0, 0)) },
  /** rgb = premultiplied pool color * intensity. */
  uPoolColor: { value: Array.from({ length: MAX_POOLS }, () => new Vector3(0, 0, 0)) },
};

/** A room's lighting mood: the content's `lighting` names one (schema 1.83). */
export type RoomMood = Lighting;

interface MoodConfig {
  keyPos: [number, number, number];
  keyTint: number;
  keyIntensity: number;
  skyFill: number;
  groundFill: number;
  ambientIntensity: number;
  /** Multiplicative tint on indirect (shadow/ambient) light — shifts cast shadows toward indie-dusk violet. */
  shadowTint: number;
  rimColor: number;
  rimStrength: number;
  specColor: number;
  poolRadius: number;
  poolIntensity: number;
  poolTint: number;
  fog: { color: number; near: number; far: number } | null;
}

const MOODS: Record<RoomMood, MoodConfig> = {
  street: {
    keyPos: [-6, 9, 2],
    keyTint: 0xfff6ea,
    keyIntensity: Math.PI * 0.76,
    skyFill: 0x7e90cc,
    groundFill: 0xc29e88,
    ambientIntensity: Math.PI * 0.28,
    shadowTint: 0x9c94c0,
    rimColor: 0xd4dff5,
    rimStrength: 0.15,
    specColor: 0xfff6e6,
    poolRadius: 4.0,
    poolIntensity: 0.20,
    poolTint: 0xffe8c2,
    fog: { color: 0x504a64, near: 22, far: 98 },
  },
  pub: {
    keyPos: [-4.5, 9.2, 4.5],
    keyTint: 0xffeed6,
    keyIntensity: Math.PI * 0.64,
    skyFill: 0x7d749c,
    groundFill: 0xc49574,
    ambientIntensity: Math.PI * 0.27,
    shadowTint: 0x968cb8,
    rimColor: 0xf0e4d2,
    rimStrength: 0.16,
    specColor: 0xfff2dc,
    poolRadius: 4.4,
    poolIntensity: 0.24,
    poolTint: 0xffe5bc,
    fog: null,
  },
  'bright-interior': {
    keyPos: [-4.5, 9.2, 4.5],
    keyTint: 0xfffbf4,
    keyIntensity: Math.PI * 0.72,
    skyFill: 0xa6b2cc,
    groundFill: 0xc8c0b4,
    ambientIntensity: Math.PI * 0.34,
    shadowTint: 0xb8bed4,
    rimColor: 0xe4eaf4,
    rimStrength: 0.12,
    specColor: 0xffffff,
    poolRadius: 3.6,
    poolIntensity: 0.10,
    poolTint: 0xfff4e0,
    fog: null,
  },
  noir: {
    keyPos: [-3.5, 9.5, 4.5],
    keyTint: 0xfff0da,
    keyIntensity: Math.PI * 0.62,
    skyFill: 0x5f65a0,
    groundFill: 0xa07f70,
    ambientIntensity: Math.PI * 0.24,
    shadowTint: 0x8886ba,
    rimColor: 0xe8e4f2,
    rimStrength: 0.20,
    specColor: 0xfff4e0,
    poolRadius: 4.6,
    poolIntensity: 0.28,
    poolTint: 0xffe6be,
    fog: null,
  },
  dream: {
    keyPos: [-4.0, 9.5, 3.5],
    keyTint: 0xfff2e0,
    keyIntensity: Math.PI * 0.72,
    skyFill: 0x6c6ca8,
    groundFill: 0xba867a,
    ambientIntensity: Math.PI * 0.27,
    shadowTint: 0x8e86be,
    rimColor: 0xe6dcf8,
    rimStrength: 0.22,
    specColor: 0xfff6e8,
    poolRadius: 4.8,
    poolIntensity: 0.24,
    poolTint: 0xffe8c4,
    fog: { color: 0x464060, near: 24, far: 95 },
  },
  screen: {
    keyPos: [-6, 9, 2],
    keyTint: KEY_TINT,
    keyIntensity: SCREEN.key,
    skyFill: SCREEN.sky,
    groundFill: SCREEN.ground,
    ambientIntensity: SCREEN.ambient,
    shadowTint: 0xe6e4f2,
    rimColor: 0x82cfc4,
    rimStrength: 0.14,
    specColor: 0xffffff,
    poolRadius: 3.8,
    poolIntensity: 0.16,
    poolTint: 0xffe8c8,
    fog: null,
  },
  // Low violet light, so the coloured lights going round (partyLights) show on the floor and the dancers.
  party: {
    keyPos: [-4.5, 9.2, 4.5],
    keyTint: 0xe6d4f4,
    keyIntensity: Math.PI * 0.42,
    skyFill: 0x6a5fa6,
    groundFill: 0xa06a8c,
    ambientIntensity: Math.PI * 0.25,
    shadowTint: 0x8a7cc0,
    rimColor: 0xf0c8e4,
    rimStrength: 0.24,
    specColor: 0xfff0fa,
    poolRadius: 2.3,
    poolIntensity: 1.5,
    poolTint: 0xffe5bc,
    fog: null,
  },
};

/** The party's coloured lights, from the palette: poster red, spray teal and window glow. */
const PARTY_LIGHTS = [palette.posterRed, palette.sprayTeal, palette.windowGlow].map((hex) => new Color(hex));
/** How long a party light takes to go across the floor and back, in seconds: eight beats at 120 a minute. */
const PARTY_SWEEP_S = 4;

/**
 * The party mood's lights at `timeS`: its three light pools coloured and going round the floor
 * about `x`, one after the other, smoothly (nothing flashes). Call it each frame while a `party` room
 * shows; the next room's `light` puts the pools back to its lamps.
 */
export function partyLights(timeS: number, x: number): void {
  const { poolRadius, poolIntensity } = MOODS.party;
  PARTY_LIGHTS.forEach((color, i) => {
    const turn = (2 * Math.PI * timeS) / PARTY_SWEEP_S + (i * 2 * Math.PI) / PARTY_LIGHTS.length;
    ROOM_UNIFORMS.uPoolPos.value[i]!.set(x + 3.4 * Math.sin(turn / 2 + i), 0.9 + 0.5 * Math.cos(turn), -1.6 + 1.1 * Math.cos(turn), 1 / (poolRadius * poolRadius));
    ROOM_UNIFORMS.uPoolColor.value[i]!.set(color.r * poolIntensity, color.g * poolIntensity, color.b * poolIntensity);
  });
}

const BRIGHT_INTERIORS = new Set(['co-op', 'co-op-later', 'kitchen', 'bathroom']);
const NOIR_ROOMS = new Set(['holding-pen', 'pub-closed', 'alley', 'backstage', 'detectives-office']);
const DREAM_ROOMS = new Set(['dream', 'dream-later', 'stadium']);
const PUB_INTERIORS = new Set([
  'pub',
  'music-shop',
  'flat',
  'bark-flat',
  'paws-room',
  'star-flat',
  'mayors-office',
  'rehearsal-room',
  'studio',
]);

/**
 * The mood a room is lit in: `screen` in the online world, else the room's own `lighting` from its
 * content, else the renderer's pick for the room by id (the rooms below), else the street's.
 */
export function moodForRoom(roomId: string | undefined, lit: 'dusk' | 'screen', lighting?: Lighting): RoomMood {
  if (lit === 'screen') return 'screen';
  if (lighting) return lighting;
  if (!roomId) return 'street';
  if (DREAM_ROOMS.has(roomId)) return 'dream';
  if (NOIR_ROOMS.has(roomId)) return 'noir';
  if (BRIGHT_INTERIORS.has(roomId)) return 'bright-interior';
  if (PUB_INTERIORS.has(roomId)) return 'pub';
  return 'street';
}

const ramp = new DataTexture(new Uint8Array([Math.round(SHADE_STEP * 255), 255]), 2, 1, RedFormat);
ramp.minFilter = NearestFilter;
ramp.magFilter = NearestFilter;
ramp.generateMipmaps = false;
ramp.needsUpdate = true;

/** Whether a glTF material name denotes a self-lit light source (bulb, glowing window, UI screen). */
export function isGlowMaterial(name: string): boolean {
  return GLOW_MATERIALS.has(name.split('.')[0]!);
}

/** Whether a glTF material should skip shadow casting (interior ceilings, far backdrops, flat floor seams, self-lit glows). */
export function isNonShadowCaster(name: string): boolean {
  const base = name.split('.')[0]!;
  return NO_SHADOW_CAST.has(base) || GLOW_MATERIALS.has(base);
}

/** Whether a glTF material should catch a hard-stepped specular glint (metals, glass, lacquer). */
export function isGlossMaterial(name: string): boolean {
  return GLOSS_MATERIALS.has(name.split('.')[0]!);
}

export interface ToonOptions {
  /** Whether the material catches a hard-stepped specular highlight (0..1), or reads per-vertex `aSpec`. */
  spec?: number;
  /** Per-vertex `aSpec` attribute present on merged meshes. */
  vertexSpec?: boolean;
  /** Multiplier on room rim light (higher on characters, lower on architecture). */
  rimScale?: number;
}

/**
 * A material in its base tone, shaded by the two-step toon ramp with:
 * - Violet-tinted shadow/indirect fill (1 vec3 multiply in fragment)
 * - 3 branchless squared-distance warm light pools (0 sqrt/div/normalize in fragment)
 * - Directional upper-left vertex-computed Fresnel rim with a single hard step in fragment
 * - Optional hard-stepped specular glint for brass/chrome/glass/lacquer
 */
export function toonMaterial(base: Color | string | undefined, options: ToonOptions = {}): MeshToonMaterial {
  const mat = new MeshToonMaterial({ ...(base !== undefined && { color: base }), gradientMap: ramp });
  const spec = options.spec ?? 0;
  const vertexSpec = options.vertexSpec ?? false;
  const rimScale = options.rimScale ?? 0.35;
  const cacheKey = vertexSpec ? 'punland-toon-vspec-v2' : 'punland-toon-v2';
  mat.customProgramCacheKey = () => cacheKey;
  mat.userData.punToon = { spec, vertexSpec, rimScale };
  mat.onBeforeCompile = (shader) => {
    shader.uniforms.uShadowTint = ROOM_UNIFORMS.uShadowTint;
    shader.uniforms.uRimColor = ROOM_UNIFORMS.uRimColor;
    shader.uniforms.uRimStrength = ROOM_UNIFORMS.uRimStrength;
    shader.uniforms.uSpecColor = ROOM_UNIFORMS.uSpecColor;
    shader.uniforms.uPoolPos = ROOM_UNIFORMS.uPoolPos;
    shader.uniforms.uPoolColor = ROOM_UNIFORMS.uPoolColor;
    shader.uniforms.uSpecStrength = { value: spec };
    shader.uniforms.uRimScale = { value: rimScale };

    shader.vertexShader = shader.vertexShader
      .replace(
        '#include <common>',
        `#include <common>
varying vec3 vPunWorldPos;
varying float vPunRim;
${vertexSpec ? 'attribute float aSpec;\nvarying float vPunSpec;' : ''}`,
      )
      .replace(
        '#include <worldpos_vertex>',
        `#include <worldpos_vertex>
vec4 punWp = vec4( transformed, 1.0 );
vec3 punWn = objectNormal;
#ifdef USE_INSTANCING
  punWp = instanceMatrix * punWp;
  punWn = mat3( instanceMatrix ) * punWn;
#endif
punWp = modelMatrix * punWp;
vPunWorldPos = punWp.xyz;
vec3 punWorldN = normalize( mat3( modelMatrix ) * punWn );
float punNdv = clamp( dot( normalize( transformedNormal ), normalize( vViewPosition ) ), 0.0, 1.0 );
float punSide = 1.0 - smoothstep( 0.78, 0.94, abs( punWorldN.y ) );
float punKeyBias = smoothstep( 0.05, 0.45, dot( punWorldN, vec3( -0.45, 0.72, 0.52 ) ) );
vPunRim = ( 1.0 - punNdv ) * punSide * punKeyBias;
${vertexSpec ? 'vPunSpec = aSpec;' : ''}`,
      );

    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        `#include <common>
varying vec3 vPunWorldPos;
varying float vPunRim;
${vertexSpec ? 'varying float vPunSpec;' : ''}
uniform vec3 uShadowTint;
uniform vec3 uRimColor;
uniform float uRimStrength;
uniform vec3 uSpecColor;
uniform float uSpecStrength;
uniform float uRimScale;
uniform vec4 uPoolPos[${MAX_POOLS}];
uniform vec3 uPoolColor[${MAX_POOLS}];`,
      )
      .replace(
        'reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );',
        `reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
float punSpecAmt = ${vertexSpec ? 'vPunSpec * 0.36' : 'uSpecStrength'};
if ( punSpecAmt > 0.001 ) {
  vec3 punHalf = normalize( directLight.direction + geometryViewDir );
  float punNh = max( dot( geometryNormal, punHalf ), 0.0 );
  reflectedLight.directSpecular += directLight.color * uSpecColor * ( step( 0.935, punNh ) * punSpecAmt * 0.38 );
}`,
      )
      .replace(
        'vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + totalEmissiveRadiance;',
        `vec3 punIndirect = reflectedLight.indirectDiffuse * uShadowTint;
vec3 punPool = vec3( 0.0 );
vec3 punD0 = uPoolPos[0].xyz - vPunWorldPos;
float punF0 = max( 1.0 - dot( punD0, punD0 ) * uPoolPos[0].w, 0.0 );
punPool += uPoolColor[0] * ( punF0 * ( 0.35 + 0.65 * step( 0.42, punF0 ) ) );
vec3 punD1 = uPoolPos[1].xyz - vPunWorldPos;
float punF1 = max( 1.0 - dot( punD1, punD1 ) * uPoolPos[1].w, 0.0 );
punPool += uPoolColor[1] * ( punF1 * ( 0.35 + 0.65 * step( 0.42, punF1 ) ) );
vec3 punD2 = uPoolPos[2].xyz - vPunWorldPos;
float punF2 = max( 1.0 - dot( punD2, punD2 ) * uPoolPos[2].w, 0.0 );
punPool += uPoolColor[2] * ( punF2 * ( 0.35 + 0.65 * step( 0.42, punF2 ) ) );
float punRimStep = step( 0.66, vPunRim ) * ( uRimStrength * uRimScale );
vec3 outgoingLight = reflectedLight.directDiffuse + punIndirect + reflectedLight.directSpecular + max( diffuseColor.rgb, vec3( 0.06 ) ) * punPool + uRimColor * punRimStep + totalEmissiveRadiance;`,
      );
  };
  return mat;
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
 * Scans a room's scene model for glowing lamp/window meshes near the playable area and clusters
 * them into up to MAX_POOLS analytic world-space light pools for the toon shader.
 */
function populateLightPools(model: Object3D | null, view: PerspectiveCamera | undefined, mood: MoodConfig): void {
  const posArr = ROOM_UNIFORMS.uPoolPos.value;
  const colArr = ROOM_UNIFORMS.uPoolColor.value;
  for (let i = 0; i < MAX_POOLS; i++) {
    posArr[i]!.set(0, 0, 0, 0);
    colArr[i]!.set(0, 0, 0);
  }
  if (!model || mood.poolIntensity <= 0) return;

  const camPos = view ? view.getWorldPosition(new Vector3()) : new Vector3(0, 2.5, 8);
  const candidates: { pos: Vector3; weight: number; color: Color; isWindow: boolean }[] = [];
  const box = new Box3();
  const center = new Vector3();
  const size = new Vector3();
  const defaultTint = new Color(mood.poolTint);

  model.traverse((obj) => {
    if (!(obj instanceof Mesh) || !obj.visible) return;
    for (let p: Object3D | null = obj; p && p !== model; p = p.parent) {
      if (p.name === 'city' || p.name === 'sky' || p.name === 'across' || p.name === 'opposite-street') return;
    }
    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
    const glow = mats.find((m) => isGlowMaterial(m.name));
    if (!glow) return;
    const baseName = glow.name.split('.')[0]!;
    if (baseName === 'screen-glow') return;
    box.setFromObject(obj);
    if (box.isEmpty()) return;
    box.getCenter(center);
    box.getSize(size);
    if (center.distanceTo(camPos) > 16 || center.y > 4.6) return;
    const span = Math.max(size.x, size.y, size.z);
    const isWindow = baseName === 'window-glow' || baseName === 'door-glass';
    const kindWeight = isWindow
      ? 1.8
      : baseName === 'lamp-inner' || baseName === 'lamp-amber' || baseName === 'stage-glow' || baseName === 'stair-glow'
        ? 2.2
        : 1.0;
    const matColor = (glow as MeshBasicMaterial).color;
    const tinted = matColor ? matColor.clone().lerp(defaultTint, 0.7) : defaultTint.clone();
    candidates.push({
      pos: center.clone(),
      weight: kindWeight * Math.min(2.5, 0.4 + span),
      color: tinted,
      isWindow,
    });
  });

  candidates.sort((a, b) => b.weight - a.weight);
  const clusters: { pos: Vector3; totalWeight: number; color: Color; count: number; isWindow: boolean }[] = [];
  for (const c of candidates) {
    const near = clusters.find((cl) => cl.pos.distanceTo(c.pos) < 3.0);
    if (near) {
      const nextW = near.totalWeight + c.weight;
      near.pos.multiplyScalar(near.totalWeight).addScaledVector(c.pos, c.weight).divideScalar(nextW);
      near.totalWeight = nextW;
      near.count++;
    } else if (clusters.length < MAX_POOLS) {
      clusters.push({ pos: c.pos.clone(), totalWeight: c.weight, color: c.color.clone(), count: 1, isWindow: c.isWindow });
    }
  }

  clusters.sort((a, b) => b.totalWeight - a.totalWeight);
  const towardCam = new Vector3();
  for (let i = 0; i < Math.min(clusters.length, MAX_POOLS); i++) {
    const cl = clusters[i]!;
    const p = cl.pos.clone();
    // Pull recessed glowing shop windows slightly out over the pavement so light pools kiss the street & characters
    if (cl.isWindow) {
      towardCam.subVectors(camPos, p).setY(0);
      if (towardCam.lengthSq() > 1e-4) p.addScaledVector(towardCam.normalize(), 0.9);
      p.y = Math.min(p.y, 1.4);
    } else if (p.y > 2.4) {
      // Pull overhead hanging lamps down toward table/character height
      p.y -= 0.7;
    }
    const radius = mood.poolRadius * Math.min(1.15, 0.88 + 0.06 * cl.count);
    const intensity = mood.poolIntensity * Math.min(1.15, 0.85 + 0.06 * cl.count);
    posArr[i]!.set(p.x, p.y, p.z, 1 / (radius * radius));
    colArr[i]!.set(cl.color.r * intensity, cl.color.g * intensity, cl.color.b * intensity);
  }
}

export interface LightOptions {
  roomId?: string;
  /** The room's own lighting mood from its content (schema 1.83), over the pick by room id. */
  lighting?: Lighting;
  model?: Object3D | null;
  shadowMapSize?: number;
}

/**
 * Lights `scene` with room-tailored dusk/pub/bright-interior/noir/dream/screen atmosphere, hard
 * shadows from the key light fitted tightly to what `view` sees, plus clustered analytic light
 * pools in the toon shader. Calling `light(scene, view)` with no options preserves the exact
 * default street setup (and leaves the active room's shader uniforms untouched for offscreen
 * portrait/thumbnail renders).
 */
export function light(
  scene: Scene,
  view?: PerspectiveCamera,
  lit: 'dusk' | 'screen' = 'dusk',
  options: LightOptions = {},
): DirectionalLight {
  const hasRoom = options.roomId !== undefined;
  const mood = hasRoom ? MOODS[moodForRoom(options.roomId, lit, options.lighting)] : null;
  const screen = lit === 'screen';

  const skyFill = mood ? mood.skyFill : screen ? SCREEN.sky : SKY_FILL;
  const groundFill = mood ? mood.groundFill : screen ? SCREEN.ground : GROUND_FILL;
  const ambientIntensity = mood ? mood.ambientIntensity : screen ? SCREEN.ambient : AMBIENT;
  const keyTint = mood ? mood.keyTint : KEY_TINT;
  const keyIntensity = mood ? mood.keyIntensity : screen ? SCREEN.key : KEY;
  const [kx, ky, kz] = mood ? mood.keyPos : [-6, 9, 2];

  if (mood) {
    ROOM_UNIFORMS.uShadowTint.value.setHex(mood.shadowTint);
    ROOM_UNIFORMS.uRimColor.value.setHex(mood.rimColor);
    ROOM_UNIFORMS.uRimStrength.value = mood.rimStrength;
    ROOM_UNIFORMS.uSpecColor.value.setHex(mood.specColor);
    populateLightPools(options.model ?? null, view, mood);
    scene.fog = mood.fog ? new Fog(mood.fog.color, mood.fog.near, mood.fog.far) : null;
  }

  scene.add(new HemisphereLight(skyFill, groundFill, ambientIntensity));
  const key = new DirectionalLight(keyTint, keyIntensity);
  key.position.set(kx, ky, kz);
  if (view) {
    const shadowSize = options.shadowMapSize ?? SHADOW_MAP;
    const camera = key.shadow.camera;
    camera.position.copy(key.position);
    camera.lookAt(key.target.position);
    camera.updateMatrixWorld();
    const seen = new Box3();
    for (const point of seenFrom(view, scene)) seen.expandByPoint(point.applyMatrix4(camera.matrixWorldInverse));
    key.castShadow = !seen.isEmpty();
    seen.expandByScalar(BETWEEN_RAYS);
    key.shadow.mapSize.set(shadowSize, shadowSize);
    camera.left = seen.min.x;
    camera.right = seen.max.x;
    camera.bottom = seen.min.y;
    camera.top = seen.max.y;
    // The shadow camera looks down its -z axis.
    camera.near = -seen.max.z - CASTER_REACH;
    camera.far = -seen.min.z;
    camera.updateProjectionMatrix();
    const texel = Math.max(seen.max.x - seen.min.x, seen.max.y - seen.min.y) / shadowSize;
    key.shadow.normalBias = 0.75 * texel;
    key.shadow.bias = -0.0004;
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
