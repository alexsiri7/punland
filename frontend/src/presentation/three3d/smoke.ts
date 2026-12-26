import {
  Box3,
  CircleGeometry,
  Color,
  Group,
  InstancedMesh,
  MeshBasicMaterial,
  Object3D,
  Quaternion,
  Vector3,
} from 'three';
import { palette } from '../theme';

/** How far apart the puffs of a cloud are, in metres; each is wide enough to overlap its neighbours. */
const SPACING = 0.34;
const RADIUS = 0.33;
/** How long one puff takes to swell, as a share of the time the cloud takes to cover everything. */
const SWELL = 0.35;
/** How long one puff takes to shrink away, as a share of the time the cloud takes to clear. */
const SHRINK = 0.55;
/** How far a puff drifts up as the cloud clears, in metres. */
const RISE = 0.3;
/** How far in front of the one before it each puff is, in metres, so they overlap without flickering. */
const LAYER = 0.002;

interface Puff {
  at: Vector3;
  radius: number;
  /** When it starts to swell, 0 to 1 - SWELL of the time the cloud takes to cover. */
  from: number;
  /** When it starts to shrink, 0 to 1 - SHRINK of the time the cloud takes to clear. */
  until: number;
  roll: number;
  /** Where it is among the puffs from the back of the cloud to its front, in no order. */
  layer: number;
}

const ease = (t: number) => t * t * (3 - 2 * t);

/** 0 to 1, the same each time for the same `n`. */
const scatter = (n: number) => {
  const x = Math.sin(n * 12.9898 + 78.233) * 43758.5453;
  return x - Math.floor(x);
};

/**
 * A cloud of spray and smoke (a `smoke` effect): flat puffs in two tones, lit from the upper left,
 * that swell over each box in turn until, after `coverMs`, nothing of it shows, and then shrink
 * away over `clearMs`. What it covers may change under it unseen. It takes no clicks and casts no shadow.
 */
export class Smoke {
  readonly group = new Group();
  private readonly puffs: Puff[] = [];
  private readonly geometry = new CircleGeometry(1, 14);
  private readonly material = new MeshBasicMaterial({ color: 0xffffff });
  /** Two discs a puff: its shaded edge, and its lit face a little up and to the left. */
  private readonly discs: InstancedMesh;
  private age = 0;

  constructor(
    boxes: readonly Box3[],
    private readonly coverMs: number,
    private readonly clearMs: number,
  ) {
    this.group.name = 'smoke';
    boxes.forEach((box, b) => {
      const size = box.getSize(new Vector3());
      const across = Math.max(1, Math.ceil(size.x / SPACING));
      const up = Math.max(1, Math.ceil(size.y / SPACING));
      for (let i = 0; i <= across; i++) {
        for (let j = 0; j <= up; j++) {
          const n = this.puffs.length;
          // It starts low in the middle of the first box and billows out; the next box's come a little later.
          const out = Math.hypot(i / across - 0.5, j / up) / Math.hypot(0.5, 1);
          const start = (b / boxes.length) * 0.4 + out * 0.5 + scatter(n) * 0.1;
          this.puffs.push({
            at: new Vector3(
              box.min.x + (size.x * i) / across + (scatter(n + 0.3) - 0.5) * 0.1,
              box.min.y + (size.y * j) / up + (scatter(n + 0.6) - 0.5) * 0.1,
              box.max.z + 0.05,
            ),
            radius: RADIUS * (1 + scatter(n + 0.9) * 0.6),
            from: Math.min(1, start) * (1 - SWELL),
            until: scatter(n + 0.45) * (1 - SHRINK),
            roll: scatter(n + 0.75) * Math.PI,
            layer: 0,
          });
        }
      }
    });
    // Which puff is in front is mixed up, so they don't lie like roof tiles.
    [...this.puffs.keys()]
      .sort((a, b) => scatter(a + 0.2) - scatter(b + 0.2))
      .forEach((n, layer) => (this.puffs[n]!.layer = layer));
    this.discs = new InstancedMesh(this.geometry, this.material, this.puffs.length * 2);
    this.discs.frustumCulled = false;
    this.discs.raycast = () => {};
    // Dusk smoke: greys between the palette's, not the UI's full white.
    const lit = new Color(palette.mutedText).lerp(new Color(palette.uiText), 0.35);
    const shaded = new Color(palette.mutedText).lerp(new Color(palette.uiGround), 0.35);
    const paint = [new Color(palette.sprayTeal), new Color(palette.signGold)];
    this.puffs.forEach((_, n) => {
      // Mostly smoke, with a puff of paint here and there.
      const tint = scatter(n + 0.15) < 0.16 ? paint[n % paint.length]! : null;
      this.discs.setColorAt(n * 2, tint ? tint.clone().lerp(shaded, 0.35) : shaded);
      this.discs.setColorAt(n * 2 + 1, tint ? tint.clone().lerp(lit, 0.3) : lit);
    });
    this.group.add(this.discs);
    this.place(new Quaternion());
  }

  /** Whether it has cleared. */
  get over(): boolean {
    return this.age >= this.coverMs + this.clearMs;
  }

  /** How much of its full size a puff has now. */
  private swell(puff: Puff): number {
    const cover = this.age / this.coverMs;
    if (cover < 1) return ease(Math.min(1, Math.max(0, (cover - puff.from) / SWELL)));
    const clear = (this.age - this.coverMs) / this.clearMs;
    return 1 - ease(Math.min(1, Math.max(0, (clear - puff.until) / SHRINK)));
  }

  /** Moves it on by `dtMs`, its puffs turned to the camera. */
  update(dtMs: number, view: Quaternion): void {
    this.age += dtMs;
    this.place(view);
  }

  private place(view: Quaternion): void {
    const toCamera = new Vector3(0, 0, 1).applyQuaternion(view);
    const upLeft = new Vector3(-0.09, 0.12, 0).applyQuaternion(view);
    const dummy = new Object3D();
    const roll = new Quaternion();
    const axis = new Vector3(0, 0, 1);
    const rising = Math.max(0, this.age - this.coverMs) / this.clearMs;
    this.puffs.forEach((puff, n) => {
      const scale = Math.max(1e-4, puff.radius * this.swell(puff));
      dummy.quaternion.copy(view).multiply(roll.setFromAxisAngle(axis, puff.roll + this.age * 0.0003));
      dummy.position.copy(puff.at).addScaledVector(toCamera, puff.layer * LAYER);
      dummy.position.y += rising * RISE;
      dummy.scale.setScalar(scale);
      dummy.updateMatrix();
      this.discs.setMatrixAt(n * 2, dummy.matrix);
      dummy.position.addScaledVector(upLeft, scale).addScaledVector(toCamera, LAYER / 2);
      dummy.scale.setScalar(scale * 0.8);
      dummy.updateMatrix();
      this.discs.setMatrixAt(n * 2 + 1, dummy.matrix);
    });
    this.discs.instanceMatrix.needsUpdate = true;
  }

  dispose(): void {
    this.discs.dispose();
    this.geometry.dispose();
    this.material.dispose();
    this.group.removeFromParent();
  }
}
