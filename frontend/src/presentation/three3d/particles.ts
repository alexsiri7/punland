import {
  Box3,
  BufferGeometry,
  CircleGeometry,
  Color,
  DoubleSide,
  Euler,
  Float32BufferAttribute,
  Group,
  InstancedMesh,
  Material,
  Mesh,
  MeshBasicMaterial,
  Object3D,
  Quaternion,
  Vector3,
} from 'three';
import { palette } from '../theme';

/** Room ambient particle themes matching docs/design/STYLE.md. */
export type AmbientTheme = 'online' | 'holding-pen' | 'kitchen' | 'dream' | null;

/** Stage performance animation clips that emit floating musical notes. */
export type PerformanceClip = 'strum' | 'sing' | 'drum' | 'keys' | 'trumpet' | 'bass' | 'tambourine' | 'bongos';

export const PERFORMANCE_CLIPS: ReadonlySet<string> = new Set<PerformanceClip>([
  'strum',
  'sing',
  'drum',
  'keys',
  'trumpet',
  'bass',
  'tambourine',
  'bongos',
]);

const ONLINE_ROOMS: ReadonlySet<string> = new Set([
  'phone-map',
  'cookie-bridge',
  'feed',
  'feed-later',
  'timeline',
  'inbox',
  'photo-booth',
  'photo-booth-later',
  'trending',
]);

/** Maximum simulation step in seconds per sub-tick to keep motion smooth and finite. */
const MAX_STEP_S = 0.1;
/** Maximum total time simulated in a single update call (guards huge tab-switch deltas). */
const MAX_UPDATE_S = 5;
/** Maximum simultaneous in-flight musical notes pooled per room. */
const MAX_NOTES = 28;

const NOOP_RAYCAST = (): void => {};

/** Type guard for stage performance animation clip names. */
export function isPerformanceClip(clip: string | null | undefined): clip is PerformanceClip {
  return typeof clip === 'string' && PERFORMANCE_CLIPS.has(clip);
}

/** Resolves which ambient particle theme (if any) belongs to a room id. */
export function ambientThemeForRoom(roomId: string): AmbientTheme {
  if (ONLINE_ROOMS.has(roomId)) return 'online';
  if (roomId === 'holding-pen') return 'holding-pen';
  if (roomId === 'kitchen') return 'kitchen';
  if (roomId === 'dream') return 'dream';
  return null;
}

/** Deterministic PRNG (Mulberry32) so particle layouts stay balanced and reproducible. */
function makeRng(seedStr: string): () => number {
  let h = 2166136261;
  for (let i = 0; i < seedStr.length; i++) h = Math.imul(h ^ seedStr.charCodeAt(i), 16777619);
  let state = h >>> 0 || 1;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * Builds a flat z=0 BufferGeometry from convex 2D polygons (triangle-fanned from vertex 0).
 * Keeps indie-dusk cutout shapes crisp, low-poly, and guaranteed finite with zero textures.
 */
function flatPolygons(polygons: readonly (readonly [number, number][])[]): BufferGeometry {
  const positions: number[] = [];
  const normals: number[] = [];
  for (const poly of polygons) {
    if (poly.length < 3) continue;
    const p0 = poly[0]!;
    for (let i = 1; i < poly.length - 1; i++) {
      const p1 = poly[i]!;
      const p2 = poly[i + 1]!;
      positions.push(p0[0], p0[1], 0, p1[0], p1[1], 0, p2[0], p2[1], 0);
      normals.push(0, 0, 1, 0, 0, 1, 0, 0, 1);
    }
  }
  const geo = new BufferGeometry();
  geo.setAttribute('position', new Float32BufferAttribute(positions, 3));
  geo.setAttribute('normal', new Float32BufferAttribute(normals, 3));
  geo.computeBoundingSphere();
  return geo;
}

/** Angular indie-dusk heart cutout (~0.18 m tall, 5 triangles). */
function makeHeartGeometry(): BufferGeometry {
  return flatPolygons([
    // Left upper lobe
    [
      [-0.085, 0.015],
      [-0.075, 0.07],
      [-0.032, 0.085],
      [0, 0.045],
      [0, 0.015],
    ],
    // Right upper lobe
    [
      [0, 0.015],
      [0, 0.045],
      [0.032, 0.085],
      [0.075, 0.07],
      [0.085, 0.015],
    ],
    // Lower V point
    [
      [-0.085, 0.015],
      [0.085, 0.015],
      [0, -0.09],
    ],
  ]);
}

/** Crisp 4-point notification diamond (~0.16 m tall, 2 triangles). */
function makeDiamondGeometry(): BufferGeometry {
  return flatPolygons([
    [
      [0, 0.08],
      [0.062, 0],
      [0, -0.08],
      [-0.062, 0],
    ],
  ]);
}

/** Crisp 4-point starlight sparkle (~0.14 m across, 6 triangles). */
function makeStarlightGeometry(): BufferGeometry {
  const c = 0.016;
  const r = 0.072;
  return flatPolygons([
    [
      [-c, -c],
      [c, -c],
      [c, c],
      [-c, c],
    ],
    [
      [-c, c],
      [c, c],
      [0, r],
    ],
    [
      [c, -c],
      [r, 0],
      [c, c],
    ],
    [
      [-c, -c],
      [0, -r],
      [c, -c],
    ],
    [
      [-c, c],
      [-r, 0],
      [-c, -c],
    ],
  ]);
}

/** Flat tapered light-pool shaft matching STYLE.md's flat light polygons. */
function makeSpotlightShaftGeometry(): BufferGeometry {
  return flatPolygons([
    [
      [-0.28, 1.3],
      [0.28, 1.3],
      [0.92, -1.3],
      [-0.92, -1.3],
    ],
  ]);
}

/** Builds a tilted 6-sided flat notehead polygon centred at (cx, cy). */
function noteheadPolygon(cx: number, cy: number): [number, number][] {
  const rx = 0.048;
  const ry = 0.033;
  const tilt = 0.35;
  const cos = Math.cos(tilt);
  const sin = Math.sin(tilt);
  const pts: [number, number][] = [];
  for (let i = 0; i < 6; i++) {
    const a = (i / 6) * Math.PI * 2;
    const lx = Math.cos(a) * rx;
    const ly = Math.sin(a) * ry;
    pts.push([cx + lx * cos - ly * sin, cy + lx * sin + ly * cos]);
  }
  return pts;
}

/** Stylized flat single eighth note (♪). */
function makeSingleNoteGeometry(): BufferGeometry {
  return flatPolygons([
    noteheadPolygon(-0.02, -0.065),
    // Stem
    [
      [0.012, -0.055],
      [0.028, -0.055],
      [0.028, 0.095],
      [0.012, 0.095],
    ],
    // Crisp angular flag
    [
      [0.028, 0.095],
      [0.09, 0.052],
      [0.082, 0.024],
      [0.028, 0.064],
    ],
  ]);
}

/** Stylized flat beamed eighth notes (♫). */
function makeBeamedNoteGeometry(): BufferGeometry {
  return flatPolygons([
    noteheadPolygon(-0.068, -0.068),
    noteheadPolygon(0.042, -0.045),
    // Left stem
    [
      [-0.036, -0.058],
      [-0.02, -0.058],
      [-0.02, 0.072],
      [-0.036, 0.072],
    ],
    // Right stem
    [
      [0.074, -0.035],
      [0.09, -0.035],
      [0.09, 0.096],
      [0.074, 0.096],
    ],
    // Top beam
    [
      [-0.036, 0.052],
      [0.09, 0.076],
      [0.09, 0.098],
      [-0.036, 0.074],
    ],
  ]);
}

/** Marks a particle mesh as non-raycastable and non-shadow-casting so picking and lighting ignore it. */
function configureParticleMesh<T extends Mesh>(mesh: T, name: string, renderOrder = 1): T {
  mesh.name = name;
  mesh.castShadow = false;
  mesh.receiveShadow = false;
  mesh.frustumCulled = false;
  mesh.renderOrder = renderOrder;
  mesh.raycast = NOOP_RAYCAST;
  return mesh;
}

/** Smooth 0..1..0 envelope along normalized life progress t in [0, 1]. */
function fadeEnvelope(t: number, fadeIn = 0.16, fadeOut = 0.24): number {
  if (t <= 0 || t >= 1) return 0;
  const up = fadeIn > 0 ? Math.min(1, t / fadeIn) : 1;
  const down = fadeOut > 0 ? Math.min(1, (1 - t) / fadeOut) : 1;
  return Math.min(up, down);
}

/** Active character emitting musical notes this frame. */
export interface PerformanceSource {
  id: string;
  clip: PerformanceClip;
  origin: Vector3;
}

interface DriftParticle {
  x: number;
  y: number;
  z: number;
  minY: number;
  maxY: number;
  vy: number;
  swayAmp: number;
  swayFreq: number;
  phase: number;
  spinSpeed: number;
  baseScale: number;
  twinkleAmp: number;
  twinkleFreq: number;
  /** For rising plumes (kitchen steam): resets to anchorX/anchorZ when wrapping. */
  anchorX?: number;
  anchorZ?: number;
  grow?: number;
}

interface InstancedLayer {
  mesh: InstancedMesh;
  particles: DriftParticle[];
  billboard: boolean;
  /** When set, restricts z-rotation to a gentle oscillation within [-maxTilt, +maxTilt]. */
  maxTilt?: number;
}

interface HazeShaft {
  mesh: Mesh<BufferGeometry, MeshBasicMaterial>;
  baseOpacity: number;
  phase: number;
}

interface NoteSlot {
  mesh: Mesh<BufferGeometry, MeshBasicMaterial>;
  active: boolean;
  age: number;
  life: number;
  baseX: number;
  baseY: number;
  baseZ: number;
  vx: number;
  vy: number;
  vz: number;
  swayAmp: number;
  swayFreq: number;
  phase: number;
  tiltBase: number;
  tiltAmp: number;
  baseScale: number;
}

/** Resolves a scene node's bounding box centre and surface height, or returns a fallback point. */
function resolveAnchor(
  model: Object3D | null,
  names: readonly string[],
  heightFraction: number,
  fallback: Vector3,
): { x: number; y: number; z: number; spreadX: number; spreadZ: number } {
  if (model) {
    for (const name of names) {
      const node = model.getObjectByName(name);
      if (!node) continue;
      node.updateMatrixWorld(true);
      const box = new Box3().setFromObject(node);
      if (!box.isEmpty()) {
        const sizeX = Math.max(0.25, (box.max.x - box.min.x) * 0.4);
        const sizeZ = Math.max(0.18, (box.max.z - box.min.z) * 0.3);
        return {
          x: (box.min.x + box.max.x) / 2,
          y: box.min.y + (box.max.y - box.min.y) * heightFraction,
          z: (box.min.z + box.max.z) / 2,
          spreadX: Math.min(sizeX, 0.7),
          spreadZ: Math.min(sizeZ, 0.35),
        };
      }
    }
  }
  return { x: fallback.x, y: fallback.y, z: fallback.z, spreadX: 0.45, spreadZ: 0.2 };
}

/**
 * Lightweight, stylized indie-dusk particle system for a Room:
 * - Room-themed ambient emitters (InstancedMesh, 1–3 draw calls, zero textures)
 * - Dynamic musical note emitter for characters playing `strum`, `sing`, `drum`, or `keys`
 * All particle meshes disable shadows and raycasting so they never interfere with picking or lighting.
 */
export class RoomParticles {
  readonly group = new Group();
  readonly theme: AmbientTheme;

  private readonly geometries: BufferGeometry[] = [];
  private readonly materials: Material[] = [];
  private readonly layers: InstancedLayer[] = [];
  private readonly hazeShafts: HazeShaft[] = [];

  private notePool: NoteSlot[] = [];
  private notePoolReady = false;
  private singleNoteGeo: BufferGeometry | null = null;
  private beamedNoteGeo: BufferGeometry | null = null;
  private readonly spawnTimers = new Map<string, number>();
  private noteSerial = 0;

  private elapsedS = 0;
  private isDisposed = false;

  private readonly dummy = new Object3D();
  private readonly tmpEuler = new Euler(0, 0, 0, 'YXZ');
  private readonly tmpQuat = new Quaternion();

  constructor(roomId: string, model: Object3D | null = null) {
    this.group.name = 'ambient_particles';
    this.theme = ambientThemeForRoom(roomId);
    const rng = makeRng(`particles:${roomId}`);
    if (this.theme === 'online') this.buildOnline(rng);
    else if (this.theme === 'holding-pen') this.buildHoldingPen(rng, model);
    else if (this.theme === 'kitchen') this.buildKitchen(rng, model);
    else if (this.theme === 'dream') this.buildDream(rng);
    // Write initial instance transforms immediately so frame 0 is valid and finite.
    this.syncLayers();
  }

  /** Total ambient particles active in this room (0 for rooms without ambient themes). */
  get ambientCount(): number {
    let total = 0;
    for (const layer of this.layers) total += layer.particles.length;
    return total;
  }

  /** Count of currently visible, in-flight musical note particles. */
  get activeNoteCount(): number {
    let count = 0;
    for (const slot of this.notePool) if (slot.active) count++;
    return count;
  }

  /** Whether this particle system has already been disposed. */
  get disposed(): boolean {
    return this.isDisposed;
  }

  /** Advances ambient emitters and musical notes by `dtMs` milliseconds. */
  update(dtMs: number, performers: readonly PerformanceSource[] = [], viewQuaternion?: Quaternion): void {
    if (this.isDisposed || !Number.isFinite(dtMs) || dtMs <= 0) return;
    let remainingS = Math.min(dtMs / 1000, MAX_UPDATE_S);
    while (remainingS > 1e-6) {
      const stepS = Math.min(remainingS, MAX_STEP_S);
      remainingS -= stepS;
      this.step(stepS, performers, viewQuaternion);
    }
  }

  /** Disposes every geometry and material owned by this system and detaches its group. */
  dispose(): void {
    if (this.isDisposed) return;
    this.isDisposed = true;
    for (const geo of this.geometries) geo.dispose();
    this.geometries.length = 0;
    for (const mat of this.materials) mat.dispose();
    this.materials.length = 0;
    this.layers.length = 0;
    this.hazeShafts.length = 0;
    this.notePool.length = 0;
    this.notePoolReady = false;
    this.singleNoteGeo = null;
    this.beamedNoteGeo = null;
    this.spawnTimers.clear();
    this.group.clear();
    this.group.removeFromParent();
  }

  private trackGeometry<T extends BufferGeometry>(geo: T): T {
    this.geometries.push(geo);
    return geo;
  }

  private trackMaterial<T extends Material>(mat: T): T {
    this.materials.push(mat);
    return mat;
  }

  private createInstancedLayer(
    name: string,
    geometry: BufferGeometry,
    opacity: number,
    particles: DriftParticle[],
    colors: readonly Color[],
    billboard = true,
    maxTilt?: number,
  ): void {
    this.trackGeometry(geometry);
    const material = this.trackMaterial(
      new MeshBasicMaterial({
        color: 0xffffff,
        transparent: true,
        opacity,
        depthWrite: false,
        side: DoubleSide,
      }),
    );
    const mesh = configureParticleMesh(new InstancedMesh(geometry, material, particles.length), name, 1);
    for (let i = 0; i < particles.length; i++) {
      mesh.setColorAt(i, colors[i % colors.length]!);
    }
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    this.group.add(mesh);
    this.layers.push({ mesh, particles, billboard, ...(maxTilt !== undefined && { maxTilt }) });
  }

  /** Online World rooms: flat hearts, notification diamonds, and dots drifting in the screen void. */
  private buildOnline(rng: () => number): void {
    const colors = [new Color(palette.sprayTeal), new Color(palette.posterViolet), new Color(palette.signGold)];
    const makeVoidBatch = (count: number, scaleMin: number, scaleMax: number, speedMin: number, speedMax: number): DriftParticle[] => {
      const list: DriftParticle[] = [];
      for (let i = 0; i < count; i++) {
        const minY = 0.05;
        const maxY = 4.9;
        list.push({
          x: -7.2 + rng() * 14.4,
          y: minY + rng() * (maxY - minY),
          z: -10.2 + rng() * 5.6,
          minY,
          maxY,
          vy: speedMin + rng() * (speedMax - speedMin),
          swayAmp: 0.12 + rng() * 0.16,
          swayFreq: 0.45 + rng() * 0.45,
          phase: rng() * Math.PI * 2,
          spinSpeed: (rng() - 0.5) * 0.4,
          baseScale: scaleMin + rng() * (scaleMax - scaleMin),
          twinkleAmp: 0.08,
          twinkleFreq: 1.1 + rng() * 0.9,
        });
      }
      return list;
    };

    this.createInstancedLayer('online_hearts', makeHeartGeometry(), 0.5, makeVoidBatch(10, 0.85, 1.35, 0.16, 0.28), colors, true, 0.24);
    this.createInstancedLayer('online_diamonds', makeDiamondGeometry(), 0.48, makeVoidBatch(10, 0.8, 1.3, 0.18, 0.32), colors, true, 0.35);
    this.createInstancedLayer('online_dots', new CircleGeometry(0.055, 8), 0.44, makeVoidBatch(14, 0.7, 1.35, 0.14, 0.26), colors, true);
  }

  /** The Holding Pen: warm golden dust motes and subtle flat stage spotlight haze. */
  private buildHoldingPen(rng: () => number, model: Object3D | null): void {
    const colors = [new Color(palette.bulb), new Color(palette.windowGlow)];
    const stage = resolveAnchor(model, ['stage', 'floor_stage', 'hit_stage'], 0.25, new Vector3(0, 0.5, -2.8));

    const dust: DriftParticle[] = [];
    for (let i = 0; i < 28; i++) {
      // Half clustered near the warm stage air, half drifting across the basement room.
      const onStage = i < 15;
      const minY = onStage ? 0.55 : 0.45;
      const maxY = onStage ? 3.25 : 3.0;
      dust.push({
        x: onStage ? stage.x + (rng() - 0.5) * 3.8 : (rng() - 0.5) * 7.2,
        y: minY + rng() * (maxY - minY),
        z: onStage ? stage.z + (rng() - 0.5) * 1.4 : -3.2 + rng() * 2.7,
        minY,
        maxY,
        vy: 0.045 + rng() * 0.07,
        swayAmp: 0.09 + rng() * 0.14,
        swayFreq: 0.35 + rng() * 0.4,
        phase: rng() * Math.PI * 2,
        spinSpeed: (rng() - 0.5) * 0.5,
        baseScale: 0.65 + rng() * 0.9,
        twinkleAmp: 0.22,
        twinkleFreq: 0.9 + rng() * 1.2,
      });
    }
    this.createInstancedLayer('holding_pen_dust', new CircleGeometry(0.024, 6), 0.46, dust, colors, true);

    // Two subtle flat indie-dusk stage light pools behind the stage front (STYLE.md: 7-25% flat polygons).
    const shaftGeo = this.trackGeometry(makeSpotlightShaftGeometry());
    const shaftSpecs = [
      { name: 'holding_pen_haze_l', x: stage.x - 0.85, rotZ: 0.22, color: palette.bulb, opacity: 0.075, phase: 0.4 },
      { name: 'holding_pen_haze_r', x: stage.x + 0.85, rotZ: -0.22, color: palette.windowGlow, opacity: 0.07, phase: 2.3 },
    ];
    for (const spec of shaftSpecs) {
      const mat = this.trackMaterial(
        new MeshBasicMaterial({
          color: spec.color,
          transparent: true,
          opacity: spec.opacity,
          depthWrite: false,
          side: DoubleSide,
        }),
      );
      const mesh = configureParticleMesh(new Mesh(shaftGeo, mat), spec.name, 0);
      mesh.position.set(spec.x, 1.85, stage.z - 0.28);
      mesh.rotation.z = spec.rotZ;
      this.group.add(mesh);
      this.hazeShafts.push({ mesh, baseOpacity: spec.opacity, phase: spec.phase });
    }
  }

  /** Pub Kitchen: soft rising pale steam puffs drifting up from the stove and sink areas. */
  private buildKitchen(rng: () => number, model: Object3D | null): void {
    const colors = [new Color(palette.uiText), new Color(palette.mutedText)];
    const stove = resolveAnchor(model, ['stove', 'hit_stove'], 0.58, new Vector3(-1.0, 1.05, -2.42));
    const sink = resolveAnchor(model, ['sink', 'hit_sink'], 0.55, new Vector3(2.2, 1.0, -2.45));

    const puffs: DriftParticle[] = [];
    const addPlume = (anchor: typeof stove, count: number, riseHeight: number) => {
      for (let i = 0; i < count; i++) {
        const minY = anchor.y;
        const maxY = anchor.y + riseHeight;
        const ax = anchor.x + (rng() - 0.5) * anchor.spreadX * 2;
        const az = anchor.z + (rng() - 0.5) * anchor.spreadZ * 2;
        puffs.push({
          x: ax,
          y: minY + (i / count + rng() * (1 / count)) * (maxY - minY),
          z: az,
          anchorX: ax,
          anchorZ: az,
          minY,
          maxY,
          vy: 0.24 + rng() * 0.14,
          swayAmp: 0.08 + rng() * 0.07,
          swayFreq: 1.1 + rng() * 0.7,
          phase: rng() * Math.PI * 2,
          spinSpeed: (rng() - 0.5) * 0.35,
          baseScale: 0.65 + rng() * 0.45,
          twinkleAmp: 0,
          twinkleFreq: 0,
          grow: 0.85,
        });
      }
    };
    addPlume(stove, 11, 1.35);
    addPlume(sink, 7, 1.05);

    this.createInstancedLayer('kitchen_steam', new CircleGeometry(0.088, 7), 0.26, puffs, colors, true);
  }

  /** Dream world: slow-drifting warm gold & violet starlight sparkles. */
  private buildDream(rng: () => number): void {
    const colors = [new Color(palette.bulb), new Color(palette.posterViolet)];
    const sparkles: DriftParticle[] = [];
    for (let i = 0; i < 32; i++) {
      const minY = 0.35;
      const maxY = 4.35;
      sparkles.push({
        x: -5.4 + rng() * 11.4,
        y: minY + rng() * (maxY - minY),
        z: -11.0 + rng() * 10.1,
        minY,
        maxY,
        vy: 0.055 + rng() * 0.085,
        swayAmp: 0.12 + rng() * 0.18,
        swayFreq: 0.4 + rng() * 0.45,
        phase: rng() * Math.PI * 2,
        spinSpeed: (rng() - 0.5) * 0.65,
        baseScale: 0.6 + rng() * 0.9,
        twinkleAmp: 0.32,
        twinkleFreq: 1.4 + rng() * 1.4,
      });
    }
    this.createInstancedLayer('dream_starlight', makeStarlightGeometry(), 0.65, sparkles, colors, true);
  }

  private ensureNotePool(): void {
    if (this.notePoolReady) return;
    this.notePoolReady = true;
    this.singleNoteGeo = this.trackGeometry(makeSingleNoteGeometry());
    this.beamedNoteGeo = this.trackGeometry(makeBeamedNoteGeometry());
    const noteColors = [palette.signGold, palette.windowGlow];
    for (let i = 0; i < MAX_NOTES; i++) {
      const geo = i % 2 === 0 ? this.singleNoteGeo : this.beamedNoteGeo;
      const mat = this.trackMaterial(
        new MeshBasicMaterial({
          color: noteColors[i % noteColors.length]!,
          transparent: true,
          opacity: 0,
          depthWrite: false,
          side: DoubleSide,
        }),
      );
      const mesh = configureParticleMesh(new Mesh(geo, mat), `musical_note_${i}`, 3);
      mesh.visible = false;
      this.group.add(mesh);
      this.notePool.push({
        mesh,
        active: false,
        age: 0,
        life: 1.5,
        baseX: 0,
        baseY: 0,
        baseZ: 0,
        vx: 0,
        vy: 0.65,
        vz: 0,
        swayAmp: 0.1,
        swayFreq: 2.8,
        phase: 0,
        tiltBase: 0,
        tiltAmp: 0.12,
        baseScale: 1,
      });
    }
  }

  private spawnNote(source: PerformanceSource): void {
    this.ensureNotePool();
    // Prefer an inactive slot; otherwise recycle the oldest active note so active music never stalls.
    let slot = this.notePool.find((s) => !s.active);
    if (!slot) {
      let oldest = this.notePool[0];
      for (const candidate of this.notePool) {
        if (oldest && candidate.age > oldest.age) oldest = candidate;
      }
      slot = oldest;
    }
    if (!slot) return;

    const seq = this.noteSerial++;
    const r1 = ((Math.sin(seq * 12.9898 + 1.23) * 43758.5453) % 1 + 1) % 1;
    const r2 = ((Math.sin(seq * 78.233 + 4.56) * 43758.5453) % 1 + 1) % 1;
    const r3 = ((Math.sin(seq * 39.425 + 7.89) * 43758.5453) % 1 + 1) % 1;

    const spreadX = source.clip === 'drum' ? 0.34 : 0.24;
    const liftY = source.clip === 'sing' ? 0.08 : 0.02;

    slot.active = true;
    slot.age = 0;
    slot.life = 1.35 + r1 * 0.4;
    slot.baseX = source.origin.x + (r1 - 0.5) * spreadX;
    slot.baseY = source.origin.y + liftY + r2 * 0.1;
    slot.baseZ = source.origin.z + (r3 - 0.5) * 0.16;
    slot.vx = (r2 - 0.5) * 0.22;
    slot.vy = source.clip === 'drum' ? 0.68 + r3 * 0.22 : 0.52 + r3 * 0.2;
    slot.vz = (r1 - 0.5) * 0.08;
    slot.swayAmp = 0.08 + r2 * 0.07;
    slot.swayFreq = 2.4 + r1 * 1.3;
    slot.phase = r3 * Math.PI * 2;
    slot.tiltBase = (r1 - 0.5) * 0.24;
    slot.tiltAmp = 0.12 + r2 * 0.08;
    slot.baseScale = 0.85 + r3 * 0.35;

    slot.mesh.position.set(slot.baseX, slot.baseY, slot.baseZ);
    slot.mesh.scale.setScalar(0.01);
    slot.mesh.material.opacity = 0;
    slot.mesh.visible = true;
  }

  private step(dtS: number, performers: readonly PerformanceSource[], viewQuaternion?: Quaternion): void {
    this.elapsedS += dtS;

    // 1. Advance ambient InstancedMesh layers.
    for (const layer of this.layers) {
      for (const p of layer.particles) {
        p.y += p.vy * dtS;
        if (p.y > p.maxY) {
          p.y = p.minY + ((p.y - p.maxY) % Math.max(0.01, p.maxY - p.minY));
          if (p.anchorX !== undefined) p.x = p.anchorX;
          if (p.anchorZ !== undefined) p.z = p.anchorZ;
        }
      }
    }
    this.syncLayers(viewQuaternion);

    // 2. Breathe subtle stage spotlight haze shafts (Holding Pen).
    for (const shaft of this.hazeShafts) {
      shaft.mesh.material.opacity = shaft.baseOpacity * (1 + 0.14 * Math.sin(this.elapsedS * 0.75 + shaft.phase));
    }

    // 3. Track musical note spawning for active performers.
    const activeIds = new Set<string>();
    for (const source of performers) {
      if (!Number.isFinite(source.origin.x) || !Number.isFinite(source.origin.y) || !Number.isFinite(source.origin.z)) continue;
      activeIds.add(source.id);
      const prev = this.spawnTimers.get(source.id);
      // Prompt first note shortly after starting a performance clip, then steady rhythmic cadence.
      const cadence = source.clip === 'drum' ? 0.34 : 0.42;
      let timer = (prev ?? cadence - 0.08) + dtS;
      if (timer >= cadence) {
        timer -= cadence;
        this.spawnNote(source);
      }
      this.spawnTimers.set(source.id, timer);
    }
    for (const id of [...this.spawnTimers.keys()]) {
      if (!activeIds.has(id)) this.spawnTimers.delete(id);
    }

    // 4. Advance all active musical notes.
    for (const slot of this.notePool) {
      if (!slot.active) continue;
      slot.age += dtS;
      if (slot.age >= slot.life) {
        slot.active = false;
        slot.mesh.visible = false;
        slot.mesh.material.opacity = 0;
        continue;
      }
      const t = slot.age / slot.life;
      const sway = Math.sin(slot.age * slot.swayFreq + slot.phase) * slot.swayAmp;
      slot.mesh.position.set(
        slot.baseX + slot.vx * slot.age + sway,
        slot.baseY + slot.vy * slot.age,
        slot.baseZ + slot.vz * slot.age,
      );

      const scaleIn = Math.min(1, t / 0.16);
      const scaleOut = t > 0.72 ? 1 - 0.18 * ((t - 0.72) / 0.28) : 1;
      slot.mesh.scale.setScalar(slot.baseScale * scaleIn * scaleOut);

      const fadeIn = Math.min(1, t / 0.14);
      const fadeOut = t > 0.62 ? Math.max(0, (1 - t) / 0.38) : 1;
      slot.mesh.material.opacity = 0.94 * fadeIn * fadeOut;

      const tilt = slot.tiltBase + Math.sin(slot.age * 3.1 + slot.phase) * slot.tiltAmp;
      if (viewQuaternion) {
        this.tmpEuler.set(0, 0, tilt);
        this.tmpQuat.setFromEuler(this.tmpEuler);
        slot.mesh.quaternion.copy(viewQuaternion).multiply(this.tmpQuat);
      } else {
        slot.mesh.rotation.set(0, 0, tilt);
      }
    }
  }

  private syncLayers(viewQuaternion?: Quaternion): void {
    const t = this.elapsedS;
    for (const layer of this.layers) {
      const { mesh, particles, billboard, maxTilt } = layer;
      for (let i = 0; i < particles.length; i++) {
        const p = particles[i]!;
        const span = Math.max(0.01, p.maxY - p.minY);
        const norm = (p.y - p.minY) / span;
        const env = fadeEnvelope(norm, 0.14, 0.22);
        const twinkle = p.twinkleAmp > 0 ? 1 + p.twinkleAmp * Math.sin(t * p.twinkleFreq + p.phase) : 1;
        const grow = p.grow ? 1 + p.grow * norm : 1;
        const scale = Math.max(0.0001, p.baseScale * env * twinkle * grow);

        const sway = Math.sin(t * p.swayFreq + p.phase) * p.swayAmp;
        const roll =
          maxTilt !== undefined ? Math.sin(t * (0.7 + Math.abs(p.spinSpeed)) + p.phase) * maxTilt : p.phase + t * p.spinSpeed;
        this.dummy.position.set(p.x + sway, p.y, p.z);
        if (billboard && viewQuaternion) {
          this.tmpEuler.set(0, 0, roll);
          this.tmpQuat.setFromEuler(this.tmpEuler);
          this.dummy.quaternion.copy(viewQuaternion).multiply(this.tmpQuat);
        } else {
          this.dummy.rotation.set(0, 0, roll);
        }
        this.dummy.scale.setScalar(scale);
        this.dummy.updateMatrix();
        mesh.setMatrixAt(i, this.dummy.matrix);
      }
      mesh.instanceMatrix.needsUpdate = true;
    }
  }
}
