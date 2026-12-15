import {
  InstancedMesh,
  type Material,
  Matrix4,
  Mesh,
  type Object3D,
  type WebGLProgramParametersWithUniforms,
  type WebGLRenderer,
  Vector3,
} from "three";

/** How long a crowd takes to get going, or to settle, in seconds. */
const EASE_S = 0.8;
/** The beat the crowd bounces to, per second. */
const BEATS_PER_S = 1.1;
/** How many fans sing out musical notes at a time. */
const VOICES = 6;
/** How long a fan sings out notes before another one does, in seconds. */
const VOICE_S = 2.4;

/**
 * A part of the scene that sings along (schema 1.92: the stadium's crowd, a `perform` by the
 * character the part is named after). While it sings each of its fans bounces to the beat and sways
 * side to side, a wave rolling round the ground, and the farther a fan is the more it bounces, so
 * the stands still move from a camera pulled far back. Done in the vertex shader, on copies of the
 * part's own materials made the first time it sings: the fans are instances of a few kinds, and the
 * stands' fans are merged into the stadium's few meshes, so no fan can be moved on its own.
 */
export class CrowdSway {
  private readonly uniforms = {
    uSwayTime: { value: 0 },
    uSwayAmp: { value: 0 },
  };
  private readonly own: Material[] = [];
  /** Where its instanced fans stand, in the world, for the notes they sing out. */
  private readonly fans: Vector3[] = [];
  private patched = false;
  private on = false;
  private time = 0;

  constructor(private readonly parts: readonly Object3D[]) {}

  /** Whether it sings now, or is still settling after. */
  get singing(): boolean {
    return this.on || this.uniforms.uSwayAmp.value > 0;
  }

  /** How strongly it sways now, 0 to 1 (for tests). */
  get amount(): number {
    return this.uniforms.uSwayAmp.value;
  }

  /** It starts singing, or stops. */
  sing(on: boolean): void {
    this.on = on;
    if (on && !this.patched) this.patch();
  }

  /** Moves it on by `dtMs`. */
  update(dtMs: number): void {
    if (!this.singing) return;
    const dt = dtMs / 1000;
    this.time += dt;
    this.uniforms.uSwayTime.value = this.time;
    const goal = this.on ? 1 : 0;
    const amp = this.uniforms.uSwayAmp.value;
    const step = dt / EASE_S;
    this.uniforms.uSwayAmp.value =
      goal > amp ? Math.min(goal, amp + step) : Math.max(goal, amp - step);
  }

  /** Where its fans that sing out notes now stand, a few at a time, each for a while. */
  voices(): Vector3[] {
    if (!this.on || this.fans.length === 0) return [];
    const turn = Math.floor(this.time / VOICE_S);
    const out: Vector3[] = [];
    for (let k = 0; k < Math.min(VOICES, this.fans.length); k++) {
      const i = ((turn * 7 + k) * 2654435761) % this.fans.length;
      out.push(this.fans[i]!);
    }
    return out;
  }

  dispose(): void {
    for (const material of this.own) material.dispose();
    this.own.length = 0;
  }

  /** Gives each drawn mesh of the part a copy of its material that sways. */
  private patch(): void {
    this.patched = true;
    const copies = new Map<Material, Material>();
    for (const part of this.parts) part.updateMatrixWorld(true);
    for (const part of this.parts)
      part.traverse((object) => {
        if (!(object instanceof Mesh) || Array.isArray(object.material)) return;
        const material = object.material as Material;
        if (!material.visible) return;
        let copy = copies.get(material);
        if (!copy) {
          copy = this.swaying(material);
          copies.set(material, copy);
        }
        object.material = copy;
        if (object instanceof InstancedMesh) {
          const at = new Matrix4();
          for (let i = 0; i < object.count; i++) {
            object.getMatrixAt(i, at);
            const fan = new Vector3().setFromMatrixPosition(
              at.premultiply(object.matrixWorld),
            );
            // One fan's parts are instances of meshes of their own: one point a fan, its head height.
            if (
              !this.fans.some(
                (f) =>
                  Math.abs(f.x - fan.x) < 0.05 && Math.abs(f.z - fan.z) < 0.05,
              )
            )
              this.fans.push(fan.setY(fan.y + 1.45));
          }
        }
      });
  }

  private swaying(material: Material): Material {
    const copy = material.clone();
    const uniforms = this.uniforms;
    const before = material.onBeforeCompile.bind(material);
    const key = material.customProgramCacheKey.bind(material);
    copy.onBeforeCompile = (
      shader: WebGLProgramParametersWithUniforms,
      renderer: WebGLRenderer,
    ) => {
      before(shader, renderer);
      shader.uniforms.uSwayTime = uniforms.uSwayTime;
      shader.uniforms.uSwayAmp = uniforms.uSwayAmp;
      shader.vertexShader =
        `uniform float uSwayTime;\nuniform float uSwayAmp;\n${shader.vertexShader}`.replace(
          "#include <begin_vertex>",
          `#include <begin_vertex>
        {
          // Where the fan stands: an instance's own place, else the vertex's.
          #ifdef USE_INSTANCING
            vec4 swayAt = modelMatrix * instanceMatrix * vec4(0.0, 0.0, 0.0, 1.0);
          #else
            vec4 swayAt = modelMatrix * vec4(transformed, 1.0);
          #endif
          float swayBeat = uSwayTime * ${(2 * Math.PI * BEATS_PER_S).toFixed(4)} - swayAt.x * 0.45 - swayAt.z * 0.2;
          float swayFar = clamp(length(swayAt.xz) / 12.0, 1.0, 4.0);
          transformed.y += uSwayAmp * 0.07 * swayFar * (0.5 + 0.5 * sin(swayBeat));
          #ifdef USE_INSTANCING
            // Side to side, from the feet, a sway every two bounces.
            transformed.x += uSwayAmp * 0.09 * sin(swayBeat * 0.5) * transformed.y;
          #else
            // Far fans, merged, have no feet to sway from: each one shifts side to side whole.
            transformed.x += uSwayAmp * 0.06 * swayFar * sin(swayBeat * 0.5);
          #endif
        }`,
        );
    };
    copy.customProgramCacheKey = () => `${key()}|crowd-sway`;
    this.own.push(copy);
    return copy;
  }
}
