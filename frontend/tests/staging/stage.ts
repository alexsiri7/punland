import {
  Box3,
  type InstancedMesh,
  type Mesh,
  type Object3D,
  Quaternion,
  Sphere,
  type SkinnedMesh,
  Triangle,
  Vector3,
} from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { vi } from 'vitest';
import { models as registry } from '../../src/assets/registry';
import { playGame, type Begin } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import type { Command, Content, GameState } from '../../src/domain';
import { Models } from '../../src/presentation/three3d/models';
import { Three3dRenderer } from '../../src/presentation/three3d/renderer';
import type { Room } from '../../src/presentation/three3d/room';
import { readBytes } from '../unit/support/files';

/**
 * The staging check: the real game (playGame, the 3D renderer's Room, the shipped models) played
 * without a GPU, watched frame by frame for what a player sees wrong and no test of the rules can:
 * two who talk without looking at each other, and a camera that goes through someone or a wall,
 * stands in one, or has the face it is on hidden.
 */

/** What was wrong, in what, for how long, and the worst of it. */
export interface Fault {
  kind: 'player-looks-away' | 'character-looks-away' | 'camera-through' | 'camera-inside' | 'face-hidden' | 'face-off-frame' | 'view-crowded';
  what: string;
  ms: number;
  worst: number;
  /** When it was first seen, in ms from the start. */
  at: number;
}

const STEP = 50;
/** How long two have to turn to each other before it counts. */
const TURNING_MS = 900;
/** The most a body or a head may be off the one it talks with, in degrees. */
const OFF = 50;
/** A camera nearer to a surface than this, in metres, is in it. */
const INSIDE = 0.06;

GLTFLoader.prototype.loadAsync = async function (this: GLTFLoader, url: string) {
  return this.parseAsync(readBytes(`public/${url.replace(/^\//, '')}`).slice().buffer, '');
} as typeof GLTFLoader.prototype.loadAsync;

/** Parts of Room the check looks at. */
interface Inside {
  scene: Object3D;
  model: Object3D | null;
  view: Room['view'];
  player: Object3D | null;
  entities: Map<string, Object3D>;
  characters: Set<string> | Map<string, unknown>;
  inLens: Set<string>;
  closeUpOn: string | null;
  zoomOn: string | null;
  dolly: unknown;
  pull: unknown;
  trips: Map<string, unknown>;
  lookingRound: Map<string, string>;
  sitting: Set<string> | Map<string, unknown>;
  aside: number;
  solids(except: Object3D[], of?: Object3D): Mesh[];
  nearby(solids: Mesh[], centre: Vector3, radius: number): number[];
  blocked(from: Vector3, to: Vector3, triangles: number[], either?: boolean): boolean;
  covered(camera: Room['view'], reach: number, triangles: number[], most: number): number;
  turnedHead(model: Object3D): Vector3;
  eyesOf(model: Object3D, head: Vector3): Vector3;
}

/** The models, loaded once for every stage. */
const models = new Models(registry);

/** Triangles by the half-metre cells they reach into, to look up those round a point fast. */
class Grid {
  private static readonly CELL = 0.5;
  private readonly cells = new Map<string, number[]>();
  private readonly big: number[] = [];
  constructor(private readonly triangles: number[]) {
    for (let i = 0; i < triangles.length; i += 9) {
      const [lo, hi] = [[0, 1, 2], [0, 1, 2]] as [number[], number[]];
      for (let k = 0; k < 3; k++) {
        const v = [triangles[i + k]!, triangles[i + 3 + k]!, triangles[i + 6 + k]!];
        lo[k] = Math.floor(Math.min(...v) / Grid.CELL);
        hi[k] = Math.floor(Math.max(...v) / Grid.CELL);
      }
      if ((hi[0]! - lo[0]! + 1) * (hi[1]! - lo[1]! + 1) * (hi[2]! - lo[2]! + 1) > 64) {
        this.big.push(i);
        continue;
      }
      for (let x = lo[0]!; x <= hi[0]!; x++)
        for (let y = lo[1]!; y <= hi[1]!; y++)
          for (let z = lo[2]!; z <= hi[2]!; z++) {
            const key = `${x},${y},${z}`;
            const cell = this.cells.get(key);
            if (cell) cell.push(i);
            else this.cells.set(key, [i]);
          }
    }
  }
  around(centre: Vector3, radius: number): number[] {
    const found = new Set<number>(this.big);
    const from = [centre.x, centre.y, centre.z].map((v) => Math.floor((v - radius) / Grid.CELL));
    const to = [centre.x, centre.y, centre.z].map((v) => Math.floor((v + radius) / Grid.CELL));
    for (let x = from[0]!; x <= to[0]!; x++)
      for (let y = from[1]!; y <= to[1]!; y++)
        for (let z = from[2]!; z <= to[2]!; z++) for (const i of this.cells.get(`${x},${y},${z}`) ?? []) found.add(i);
    const out: number[] = [];
    const sphere = new Sphere(centre, radius);
    const box = new Box3();
    const [a, b, c] = [new Vector3(), new Vector3(), new Vector3()];
    for (const i of found) {
      a.fromArray(this.triangles, i);
      b.fromArray(this.triangles, i + 3);
      c.fromArray(this.triangles, i + 6);
      if (!sphere.intersectsBox(box.makeEmpty().expandByPoint(a).expandByPoint(b).expandByPoint(c))) continue;
      for (let k = i; k < i + 9; k++) out.push(this.triangles[k]!);
    }
    return out;
  }
}

const flush = () => new Promise<void>((resolve) => realImmediate(resolve));
const realImmediate = setImmediate;

export class Stage {
  readonly faults = new Map<string, Fault>();
  now = 0;
  /** How long there was a close-up and a zoom to look at, in ms. */
  readonly seen = { closeUp: 0, zoom: 0, talk: 0 };
  private loop: ((time: number) => void) | null = null;
  private lastEye: Vector3 | null = null;
  private lastRoom: unknown = null;
  private lastCloseUp: string | null = null;
  private lastZoom: string | null = null;
  private since = 0;
  private pairKey = '';
  private readonly rest = new WeakMap<Object3D, Vector3>();
  readonly container: HTMLElement;

  private constructor(
    readonly session: GameSession,
    readonly renderer: Three3dRenderer,
  ) {
    this.container = document.createElement('div');
    Object.defineProperties(this.container, { clientWidth: { value: 1280 }, clientHeight: { value: 800 } });
    document.body.append(this.container);
  }

  static async open(content: Content, state: GameState, begin: Begin = {}): Promise<Stage> {
    const session = new GameSession(content, state, { save: async () => {} });
    const renderer = new Three3dRenderer(registry);
    (renderer as unknown as { models: Models }).models = models;
    const stage = new Stage(session, renderer);
    (globalThis as Record<string, unknown>).__loop = (f: ((time: number) => void) | null) => (stage.loop = f);
    const playing = playGame(stage.container, session, renderer, {
      turn: async () => ({ line: 'Well now. Let me think about that one.', options: [{ text: 'Go on.' }, { text: 'Right.' }], ended: false }) as never,
    }, begin);
    let ready = false;
    let failed: unknown;
    playing.then(
      () => (ready = true),
      (e) => (failed = e),
    );
    for (let i = 0; !ready && !failed && i < 4000; i++) {
      await flush();
      vi.advanceTimersByTime(1);
    }
    if (failed) throw failed;
    if (!ready) throw new Error('the room never loaded');
    return stage;
  }

  close(): void {
    this.renderer.destroy();
    this.container.remove();
  }

  get room(): Inside | null {
    return (this.renderer as unknown as { room: Inside | null }).room;
  }

  /** Whether something still plays by itself: a walk, a cutscene or a line. */
  get busy(): boolean {
    const s = this.session.state;
    return !!s.walk || !!s.cue || !!this.container.dataset.say || this.room === null || this.room.trips.size > 0;
  }

  async step(): Promise<void> {
    this.now += STEP;
    vi.advanceTimersByTime(STEP);
    this.loop?.(performance.now());
    await flush();
    for (let i = 0; this.room === null && i < 4000; i++) await flush();
    this.look();
  }

  async run(ms: number): Promise<void> {
    for (let t = 0; t < ms; t += STEP) await this.step();
  }

  /** Until nothing plays by itself any more, or a choice is the player's, or `most` ms. */
  async settle(most = 60_000): Promise<void> {
    let quiet = 0;
    for (let t = 0; t < most && quiet < 400; t += STEP) {
      await this.step();
      quiet = this.busy ? 0 : quiet + STEP;
    }
  }

  /** Leaves the conversation as the player does, with the panel's Leave (or Escape's way, while it has none). */
  leave(): void {
    const button = this.container.querySelector<HTMLButtonElement>('.dialogue-leave');
    if (button && !button.hidden && !button.disabled) button.click();
    else this.do({ type: 'leave' });
  }

  do(command: Command): void {
    this.session.dispatch(command);
  }

  private fault(kind: Fault['kind'], what: string, worst: number, ms = STEP): void {
    const key = `${kind} ${what}`;
    const was = this.faults.get(key);
    if (was) {
      was.ms += ms;
      was.worst = Math.max(was.worst, worst);
    } else this.faults.set(key, { kind, what, ms, worst, at: this.now });
  }

  /** How far, in degrees, the head and the body of `who` are turned from `to`. */
  private off(who: Object3D, to: Object3D): { body: number; head: number } {
    const way = to.getWorldPosition(new Vector3()).sub(who.getWorldPosition(new Vector3())).setY(0).normalize();
    const turned = (dir: Vector3) => (dir.setY(0).normalize().angleTo(way) * 180) / Math.PI;
    const body = turned(new Vector3(0, 0, 1).applyQuaternion(who.getWorldQuaternion(new Quaternion())));
    const bone = who.getObjectByName('head');
    if (!bone) return { body, head: body };
    let ahead = this.rest.get(bone);
    if (!ahead) {
      let skin: SkinnedMesh | undefined;
      who.traverse((o) => {
        const s = o as SkinnedMesh;
        if (s.isSkinnedMesh && s.skeleton.bones.includes(bone as never)) skin ??= s;
      });
      if (!skin) return { body, head: body };
      const bind = new Quaternion();
      skin.skeleton.boneInverses[skin.skeleton.bones.indexOf(bone as never)]!.clone().invert().decompose(new Vector3(), bind, new Vector3());
      ahead = new Vector3(0, 0, 1).applyQuaternion(bind.invert());
      this.rest.set(bone, ahead);
    }
    return { body, head: turned(ahead.clone().applyQuaternion(bone.getWorldQuaternion(new Quaternion()))) };
  }

  private look(): void {
    const room = this.room;
    if (!room) return;
    const { state } = this.session;
    if (room !== this.lastRoom) {
      this.lastRoom = room;
      this.lastEye = null;
    }
    room.scene.updateMatrixWorld(true);
    if (room.closeUpOn !== null) this.seen.closeUp += STEP;
    if (room.zoomOn !== null) this.seen.zoom += STEP;
    if (state.talking !== undefined || state.chat !== undefined) this.seen.talk += STEP;
    this.faces(room, state);
    this.camera(room);
  }

  private faces(room: Inside, state: GameState): void {
    const chat = state.talking ?? state.chat;
    const character = typeof chat === 'string' ? chat : (chat as { character?: string } | undefined)?.character;
    const hotspot =
      room.closeUpOn ??
      this.session.content.rooms[state.room]?.hotspots.find(
        (h) => 'entity' in h.target && h.target.entity === character && this.session.isPresent(h),
      )?.id ??
      null;
    const key = `${state.room}/${hotspot}/${room.zoomOn}`;
    if (key !== this.pairKey) {
      this.pairKey = key;
      this.since = 0;
    } else this.since += STEP;
    const other = hotspot === null ? undefined : room.entities.get(hotspot);
    const { player } = room;
    if (!other?.visible || !player?.visible || !hotspot || room.zoomOn !== null) return;
    if (state.walk || room.trips.has(hotspot) || room.trips.has('player') || this.since < TURNING_MS) return;
    if (room.characters.has(hotspot)) {
      if (!room.lookingRound.has(hotspot)) {
        const { body, head } = this.off(other, player);
        if (head > OFF || (body > OFF && !room.sitting.has(hotspot))) this.fault('character-looks-away', hotspot, Math.max(head, room.sitting.has(hotspot) ? 0 : body));
      }
    }
    const { body, head } = this.off(player, other);
    if (head > OFF || (body > OFF && !room.sitting.has('player'))) this.fault('player-looks-away', hotspot, Math.max(head, room.sitting.has('player') ? 0 : body));
  }

  /** The bodies of the room that a camera can run into: the scene and everyone and everything in it. */
  private bodies(room: Inside): [string, Object3D, boolean][] {
    const all: [string, Object3D, boolean][] = [];
    if (room.player?.visible) all.push(['player', room.player, true]);
    // Not those the close-up leaves out of the picture while they are in its lens (Room.clearLens).
    for (const [id, object] of room.entities) if (object.visible && !room.inLens.has(id)) all.push([id, object, room.characters.has(id)]);
    if (room.model) all.push(['the room', room.model, false]);
    return all;
  }

  /** The triangles of `body` near `centre`, where its bones have them now; the room's own from a grid, as it hardly moves. */
  private near(room: Inside, body: Object3D, moves: boolean, centre: Vector3, radius: number): number[] {
    if (body === room.model) return this.still(room, body).around(centre, radius);
    if (body.getWorldPosition(new Vector3()).distanceTo(centre) > radius + 2.5) return [];
    if (moves)
      body.traverse((o) => {
        const s = o as SkinnedMesh;
        if (s.isSkinnedMesh) s.boundingBox = null as never;
      });
    return room.nearby(room.solids([], body), centre, radius);
  }

  private grid: { key: string; at: number; grid: Grid } | null = null;

  private still(room: Inside, body: Object3D): Grid {
    if (this.grid && this.grid.key.startsWith(body.uuid) && this.now - this.grid.at < 1000) return this.grid.grid;
    const solids = room.solids([], body);
    const key = `${body.uuid} ${solids.map((m) => `${m.id}.${(m as InstancedMesh).instanceMatrix?.version ?? 0}`).join()}`;
    if (this.grid?.key === key) this.grid.at = this.now;
    else this.grid = { key, at: this.now, grid: new Grid(room.nearby(solids, new Vector3(), 1e4)) };
    return this.grid!.grid;
  }

  private camera(room: Inside): void {
    const eye = room.view.getWorldPosition(new Vector3());
    const from = this.lastEye;
    const cut = room.closeUpOn !== this.lastCloseUp || (room.dolly !== null && this.lastZoom !== room.zoomOn);
    const moved = from ? from.distanceTo(eye) : 0;
    this.lastEye = eye;
    this.lastCloseUp = room.closeUpOn;
    this.lastZoom = room.zoomOn;
    const shot = room.zoomOn !== null ? `zoom on ${room.zoomOn}` : room.closeUpOn !== null ? `close-up on ${room.closeUpOn}` : 'room view';
    if (room.zoomOn === null && room.closeUpOn === null && moved < 1e-4) return;
    const still = moved < 1e-4 && this.now % 200 !== 0;
    if (still) return;
    const reach = Math.max(moved, 0.01) / 2 + INSIDE;
    const middle = from && !cut ? from.clone().lerp(eye, 0.5) : eye;
    const way = room.closeUpOn !== null && room.zoomOn === null ? room.entities.get(room.closeUpOn) : undefined;
    const face = way?.visible ? room.eyesOf(way, room.turnedHead(way)) : null;
    const hiders: string[] = [];
    for (const [name, body, moves] of this.bodies(room)) {
      const triangles = this.near(room, body, moves, middle, cut ? INSIDE : reach);
      if (triangles.length > 0) {
        if (from && !cut && moved > 1e-4 && room.blocked(from, eye.clone().add(eye.clone().sub(from).setLength(0.05)), triangles, true))
          this.fault('camera-through', `${name}, ${shot}`, moved);
        const triangle = new Triangle();
        const at = new Vector3();
        for (let i = 0; i < triangles.length; i += 9) {
          triangle.a.fromArray(triangles, i);
          triangle.b.fromArray(triangles, i + 3);
          triangle.c.fromArray(triangles, i + 6);
          if (triangle.closestPointToPoint(eye, at).distanceTo(eye) < INSIDE) {
            this.fault('camera-inside', `${name}, ${shot}`, 1, moved < 1e-4 ? 200 : STEP);
            break;
          }
        }
      }
      if (face && body !== way && this.now % 500 === 0) {
        const apart = eye.distanceTo(face);
        if (moves && body.getWorldPosition(new Vector3()).distanceTo(eye) > apart + 1.5) continue;
        const between = this.near(room, body, moves, eye.clone().lerp(face, 0.5), apart / 2);
        // Most of the face, not one point of it: a cell's bars cross a face without hiding it.
        const side = face.clone().sub(eye).setY(0).normalize().cross(room.view.up).multiplyScalar(0.08);
        // Nor is one that leans its head back against a wall hidden by it.
        const to = face.clone().lerp(eye, 0.12 / apart);
        const points = [to, to.clone().add(side), to.clone().sub(side), to.clone().setY(to.y + 0.07), to.clone().setY(to.y - 0.07)];
        if (between.length > 0 && points.filter((point) => room.blocked(eye, point, between)).length >= 3) hiders.push(name);
      }
    }
    if (way && face && room.player && this.now % 1000 === 0 && this.since > 1500) {
      // Someone or something right before the lens, over the part of the frame clear of the drawer.
      const lens = room.view.clone(false);
      lens.clearViewOffset();
      lens.updateMatrixWorld(true);
      const reach = 0.8 * eye.distanceTo(room.turnedHead(room.player));
      for (const [name, body, moves] of this.bodies(room)) {
        if (body === way || body === room.player) continue;
        const close = this.near(room, body, moves, eye, reach);
        if (close.length === 0) continue;
        const share = room.covered(lens, reach, close, Infinity);
        if (share > 0.12) this.fault('view-crowded', `${room.closeUpOn} by ${name}`, Math.round(share * 100), 1000);
      }
    }
    for (const name of hiders) this.fault('face-hidden', `${room.closeUpOn} by ${name}`, 1, 500);
    if (face && this.now % 500 === 0 && this.since > 1500) {
      const seen = face.clone().project(room.view);
      if (Math.abs(seen.x) > 1 || Math.abs(seen.y) > 1 || seen.z > 1) this.fault('face-off-frame', String(room.closeUpOn), Math.max(Math.abs(seen.x), Math.abs(seen.y)), 500);
    }
  }
}
