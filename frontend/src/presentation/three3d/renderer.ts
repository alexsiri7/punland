import { BasicShadowMap, Color, Matrix4, type PerspectiveCamera, WebGLRenderer } from 'three';
import { modelStates, type Registry } from '../../assets/registry';
import { type Expression, type FloorPoint, type ModelId, type PlaceId, type PropState, type Rect, SMOKE_CLEAR_MS } from '../../domain';
import { DRAWER, holds, PHONE_DRAWER, PHONE_LANDSCAPE } from '../layout';
import type { AnimationName, BandPage, Pick, PickOptions, Renderer, ScenePoint, SceneView } from '../renderer';
import { palette, SCENE_HEIGHT, SCENE_WIDTH, UI_BAR_HEIGHT } from '../theme';
import { type InspectorHandle, mountModelInspector } from './inspector';
import { Models } from './models';
import { Pace } from './pace';
import { Room } from './room';
import { Thumbnails } from './thumbnail';

const HEIGHT = SCENE_HEIGHT + UI_BAR_HEIGHT;
const UI_GROUND = new Color(palette.uiGround);
/** The smallest target a finger can hit, in CSS pixels: a small hotspot picks this wide (WCAG 2.5.5). */
export const TARGET = 44;
/**
 * At most two drawn pixels per CSS pixel: a phone's DPR 3 would draw near-desktop-1080p fill
 * with the toon materials and the shadow map on a phone GPU.
 */
const MAX_PIXEL_RATIO = 2;
/**
 * How long after a room is shown its frames don't count towards the pace (Pace): its shaders
 * compile and its textures upload in the first few.
 */
const PACE_AFTER_SHOW_MS = 1500;
/**
 * How long after the page comes back (its tab shown again, its window focused again) its frames
 * don't count towards the pace either: a browser throttles the frames of a hidden tab or an
 * unfocused window, and the first frames back redraw what it dropped meanwhile. Counted, they
 * read as a slow device and lowered the pixel ratio for the rest of the session.
 */
const PACE_AFTER_RETURN_MS = 3000;
/** The size the band page's portraits are rendered at (#608). */
const PAGE_FACE_PX = 256;
/**
 * The shortest time between two drawn frames while something moves: 60 a second, so a 120 Hz
 * phone screen doesn't draw the room twice as often for nothing.
 */
const MOTION_MS = 1000 / 60;
/**
 * The time between drawn frames while the room is calm: nothing is walked, moved, turned or
 * changed and the view stands still, so only the characters' idle breathing moves. Half the
 * drawing, and the battery it costs, while the player reads or thinks.
 */
const CALM_MS = 1000 / 30;
/** How long after a change the room is drawn at the full rate before it counts as calm. */
const SETTLE_MS = 500;
/**
 * While the room is calm only the characters' idle breathing and glances move, which shifts their
 * shadows by next to nothing: the shadow map, as many draws again as the room itself, is drawn
 * again on one calm frame in this many.
 */
const CALM_SHADOW_EVERY = 3;
/** How much earlier than its time a frame may be drawn: the display's ticks jitter a little. */
const SLACK_MS = 2;
/**
 * On a phone held sideways, 1.5 drawn pixels per CSS pixel: about half the fill of 2 on a phone
 * GPU, and with the antialiasing the toon shapes' edges look the same at arm's length.
 */
const PHONE_PIXEL_RATIO = 1.5;

/**
 * The 3D renderer (docs/ARCHITECTURE.md, sections 5 and 7): each view is a Room of glb models
 * from the game's registry, drawn with Three.js in the 1280 x 640 scene at the top of the canvas, the
 * 160 px UI bar's ground under it. The canvas fits its container and is
 * centred in it, with the grain overlay over the scene. On a phone held sideways (layout.ts) the
 * scene alone fits the screen, and the UI bar gets what height is left under it, if any: the UI
 * lies over the scene's foot there (style.css, `.ui.phone`).
 */
export class Three3dRenderer implements Renderer {
  private gl: WebGLRenderer | null = null;
  private container: HTMLElement | null = null;
  private grain: HTMLElement | null = null;
  private observer: ResizeObserver | null = null;
  private readonly models: Models;
  private readonly thumbnails: Thumbnails;
  private readonly inspectors = new Set<InspectorHandle>();
  private view: SceneView | null = null;
  /** The room of `view`, once it is drawn. */
  private room: Room | null = null;
  private at: FloorPoint = { x: 0, y: 0 };
  /** The items the player carries, for their `carried_<item>` nodes; null: the view gave none. */
  private carries: readonly string[] | null = null;
  /** The items the player wears, for their `worn_<item>` nodes. */
  private wears: readonly string[] = [];
  /** The player's chosen band name when set, drawn on the feed's `band-name` sign (schema 1.50). */
  private bandName: string | null = null;
  private page: BandPage | null = null;
  private unreadCount = 0;
  private doomSpeed = 1;
  private dayMode = false;
  /** Each holder's latest `hold`: a model still loading for an older one is not put in its hands. */
  private readonly holdAsked = new Map<string, object>();
  /** Each place's latest `placeProp`: keeps the newest request and any state updates while loading. */
  private readonly placeAsked = new Map<string, { state: PropState | undefined }>();
  /** The hotspot of the character the view is in a close-up with, if any. */
  private closeUp: string | null = null;
  private closeUpGroup: readonly string[] | undefined;
  /** The player's clip, kept from room to room. */
  private playerClip: AnimationName = 'idle';
  /** The canvas's size in CSS pixels. */
  private size = { width: 0, height: 0 };
  /** The scene's height on the canvas, in CSS pixels. */
  private sceneHeight = 0;
  /** The share of the scene's width, from its right, the conversation drawer covers in a close-up (Room.setAside). */
  private aside = DRAWER;
  private readonly resized = new Set<() => void>();
  private readonly frames = new Set<(dtMs: number) => void>();
  /** Until when the room counts as changing, on the animation loop's clock (performance.now). */
  private changing = 0;
  /** The time since the room was last moved on (Room.animate), in ms. */
  private undrawnMs = 0;
  /** The picture is held as it is (`freeze`). */
  private frozen = false;
  /** Lowers the pixel ratio on a device that can't draw the room at the full rate. */
  private readonly pace = new Pace();
  /** Until when, on the animation loop's clock, frames don't count towards the pace. */
  private paceFrom = 0;
  /** Stops listening for the page going away and coming back (pauses()). */
  private unlisten: (() => void) | null = null;
  /** When the room was last drawn; -Infinity: draw it on the next frame. */
  private drawnAt = -Infinity;
  /** Calm frames drawn since the shadow map was last drawn. */
  private calmFrames = 0;
  /** The view's matrices when it was last drawn, to tell a moving camera from a still one. */
  private readonly lastView = { world: new Matrix4(), projection: new Matrix4() };
  /** Hover and click hit what is drawn: the hotspot buttons are for the keyboard and screen readers. */
  readonly picksHotspots = true;

  constructor(private readonly registry: Registry) {
    this.models = new Models(registry);
    this.thumbnails = new Thumbnails(
      this.models,
      () => this.container?.ownerDocument ?? (typeof document !== 'undefined' ? document : null),
    );
  }

  /**
   * Without WebGL the game can't be drawn: #game says so, and the promise never resolves, so
   * nothing goes on to use a canvas that isn't there.
   */
  mount(container: HTMLElement): Promise<void> {
    const document = container.ownerDocument;
    const canvas = document.createElement('canvas');
    // At two or more drawn pixels per CSS pixel the toon edges are as smooth without multisampling,
    // which would take four samples of each of those pixels: most of a laptop GPU's fill.
    const dense = (document.defaultView?.devicePixelRatio ?? 1) >= 2;
    const context = canvas.getContext('webgl2', { antialias: !dense });
    if (!context) {
      const message = document.createElement('p');
      message.className = 'game-message';
      message.setAttribute('role', 'alert');
      message.textContent = "This browser can't draw the game in 3D: WebGL is turned off or unavailable.";
      container.prepend(message);
      return new Promise(() => {});
    }
    const gl = new WebGLRenderer({ canvas, context });
    gl.shadowMap.enabled = true;
    // STYLE.md wants hard, flat shadows, and a filtered map costs much more to sample under a
    // software WebGL renderer (headless Chromium in CI), so the hard-edged map stays.
    gl.shadowMap.type = BasicShadowMap;
    // Drawn again when draw() says so: on every frame while something moves, now and then when calm.
    gl.shadowMap.autoUpdate = false;
    gl.autoClear = false;
    canvas.style.display = 'block';
    const grain = document.createElement('div');
    grain.className = 'grain';
    grain.setAttribute('aria-hidden', 'true');
    // Before the DOM UI, which lies over both.
    container.prepend(canvas, grain);
    this.gl = gl;
    this.container = container;
    this.grain = grain;
    this.layout();
    this.observer = new ResizeObserver(() => {
      this.layout();
      for (const callback of this.resized) callback();
    });
    this.observer.observe(container);
    this.unlisten = this.pauses(document);
    let last: number | undefined;
    let movedBefore = false;
    gl.setAnimationLoop((time) => {
      const dtMs = last === undefined ? 0 : time - last;
      last = time;
      // The game runs every frame; the room is drawn only as often as it needs to be, and its
      // clips, trips and camera move on by the time since it was last drawn when it is.
      if (!this.frozen) this.undrawnMs += dtMs;
      const before = this.drawnAt;
      const moving = time < this.changing;
      const drawing = this.due(time);
      // A gap between two frames drawn at the full rate tells how fast this device draws the room.
      const paced =
        drawing && moving && movedBefore && time >= this.paceFrom && !document.hidden && document.hasFocus();
      if (paced && this.pace.observe(time - before, gl.getPixelRatio())) {
        this.layout();
        this.drawnAt = time;
      }
      if (drawing) movedBefore = moving;
      if (drawing) {
        // The room's trips first: a cue the frame ends finds the move it waited for over.
        this.room?.animate(this.undrawnMs);
        this.undrawnMs = 0;
      }
      for (const callback of this.frames) callback(dtMs);
      if (drawing) this.draw();
    });
    return Promise.resolve();
  }

  /**
   * While the page is away (its tab hidden, its window unfocused) and for a while after it comes
   * back, frames don't count towards the pace, and what was counted before starts afresh.
   */
  private pauses(document: Document): () => void {
    const view = document.defaultView;
    const pause = (): void => {
      this.pace.reset();
      this.paceFrom = performance.now() + PACE_AFTER_RETURN_MS;
    };
    document.addEventListener('visibilitychange', pause);
    view?.addEventListener('blur', pause);
    view?.addEventListener('focus', pause);
    return () => {
      document.removeEventListener('visibilitychange', pause);
      view?.removeEventListener('blur', pause);
      view?.removeEventListener('focus', pause);
    };
  }

  /** The seat the player was put on while the room was loading, put on it once the room is drawn. */
  private seatAsked: { seat: string; lying: boolean } | null = null;

  /** The seat sit() asked for while the room loaded, and forgets it. */
  private takeSeatAsked(): { seat: string; lying: boolean } | null {
    const asked = this.seatAsked;
    this.seatAsked = null;
    return asked;
  }

  async show(view: SceneView): Promise<void> {
    this.engine();
    this.view = view;
    this.at = view.player.at;
    this.carries = view.player.carries ?? null;
    this.wears = view.player.wears ?? [];
    this.bandName = view.bandName ?? null;
    this.page = view.page ?? null;
    this.unreadCount = view.unreadCount ?? 0;
    this.doomSpeed = view.doomSpeed ?? 1;
    this.room?.dispose();
    this.room = null;
    this.seatAsked = null;
    this.placeAsked.clear();
    this.changed();
    const compact = holds(this.container?.ownerDocument.defaultView ?? null, PHONE_LANDSCAPE);
    const room = await Room.build(view, this.models, compact);
    // Another view was asked for while this one loaded: it is never drawn.
    if (view !== this.view) return room.dispose();
    room.placePlayer(this.at);
    // What the player carries now: it may have changed while the room was loading.
    if (this.carries) room.setCarried(this.carries);
    room.setWorn(this.wears);
    room.play('player', this.playerClip);
    room.setAside(this.aside);
    room.setCloseUp(this.closeUp, this.closeUpGroup);
    room.setBandName(this.bandName);
    room.setUnreadCount(this.unreadCount);
    room.setDoomSpeed(this.doomSpeed);
    room.setDayMode(this.dayMode);
    const seated = this.takeSeatAsked();
    if (seated) room.sit('player', seated.seat, seated.lying);
    this.room = room;
    this.drawPage();
    this.undrawnMs = 0;
    this.changed();
    this.drawnAt = -Infinity;
    this.pace.reset();
    this.paceFrom = performance.now() + PACE_AFTER_SHOW_MS;
  }

  setPlayer(at: FloorPoint): void {
    this.at = at;
    this.changed();
    this.room?.placePlayer(at);
  }

  setVisible(hotspot: string, visible: boolean): void {
    this.changed();
    this.room?.setVisible(hotspot, visible);
  }

  moveEntity(hotspot: string, from: FloorPoint, to: FloorPoint, ms: number, via?: readonly FloorPoint[], run?: boolean): void {
    this.changed(ms);
    this.room?.moveEntity(hotspot, from, to, ms, via, run);
  }

  hurry(): void {
    this.changed();
    this.room?.hurry();
  }

  freeze(frozen: boolean): void {
    this.frozen = frozen;
    this.changed();
  }

  play(who: string, clip: AnimationName): void {
    if (who === 'player') this.playerClip = clip;
    this.changed();
    this.room?.play(who, clip);
  }

  motion(who: string): { yaw: number; stride: number } | null {
    return this.room?.motion(who) ?? null;
  }

  turn(hotspot: string, yaw: number): void {
    this.changed();
    this.room?.turnTo(hotspot, yaw);
  }

  turnToward(hotspot: string, toward: FloorPoint | 'camera'): void {
    this.changed();
    this.room?.turnToward(hotspot, toward);
  }

  gesture(who: string, clip: AnimationName): void {
    this.changed();
    this.room?.gesture(who, clip);
  }

  glance(hotspot: string, toward: 'player' | string | null): void {
    this.changed(1000);
    this.room?.glance(hotspot, toward);
  }

  perform(hotspot: string, clip: AnimationName | null): void {
    this.changed();
    this.room?.perform(hotspot, clip);
  }

  sit(who: string, seat: string | null, lying?: boolean): void {
    this.changed(1000);
    // Put on a seat of a room still loading (lying down to sleep as the view fades into it): seated once it is drawn.
    if (!this.room && this.view && who === 'player') this.seatAsked = seat === null ? null : { seat, lying: lying === true };
    this.room?.sit(who, seat, lying);
  }

  drawn(): { clips: Record<string, string>; notes: number; doors: string[]; props: Record<string, string> } {
    return this.room?.drawn() ?? { clips: {}, notes: 0, doors: [], props: {} };
  }

  clipTiming(who: string, clip: AnimationName): { ms: number; contactMs: number | null } | null {
    return this.room?.clipTiming(who, clip) ?? null;
  }

  reach(hotspot: string): 'pickup' | 'reach_mid' | 'reach_high' | null {
    return this.room?.reach(hotspot) ?? null;
  }

  through(who: string, door: string, way: 'in' | 'out', path: readonly FloorPoint[], doorMs: number): void {
    this.changed(doorMs + 4000);
    this.room?.through(who, door, way, path, doorMs);
  }

  face(hotspot: string, toward: string): void {
    this.changed();
    this.room?.face(hotspot, toward);
  }

  lookRound(hotspot: string, toward: string | null): void {
    this.changed();
    this.room?.lookRound(hotspot, toward);
  }

  setGlow(hotspot: string, color: string): void {
    this.changed();
    this.room?.setGlow(hotspot, color);
  }

  setFacing(hotspot: string, toward: FloorPoint | 'camera' | null): void {
    this.changed();
    this.room?.setFacing(hotspot, toward);
  }

  setCloseUp(hotspot: string | null, group?: readonly string[]): void {
    this.closeUp = hotspot;
    this.closeUpGroup = group;
    this.changed();
    if (hotspot !== null) this.room?.setHover(null);
    this.room?.setCloseUp(hotspot, group);
  }

  setZoom(hotspot: string | null, dolly?: number): void {
    this.changed();
    if (hotspot !== null) this.room?.setHover(null);
    this.room?.setZoom(hotspot, dolly);
  }

  setPullBack(shot: string, ms: number): void {
    this.changed();
    this.room?.setHover(null);
    this.room?.setPullBack(shot, ms);
  }

  smoke(hotspots: readonly string[], ms: number): void {
    this.changed(ms + SMOKE_CLEAR_MS);
    this.room?.smoke(hotspots, ms);
  }

  setExpression(who: string, expression: Expression): void {
    this.changed();
    this.room?.setExpression(who, expression);
  }

  setTalking(who: string, talking: boolean): void {
    this.changed();
    this.room?.setTalking(who, talking);
  }

  hold(who: string, model: ModelId | null, state?: PropState): void {
    const room = this.room;
    if (!room) return;
    const asked = {};
    this.holdAsked.set(who, asked);
    if (model === null) {
      this.changed();
      room.hold(who, null, null);
      return;
    }
    void this.models.instance(model).then((object) => {
      // A room drawn since, or a later hold, puts it away.
      if (this.room === room && this.holdAsked.get(who) === asked) room.hold(who, object, model, state);
      this.changed();
    });
  }

  placeProp(at: PlaceId, model: ModelId | null, state?: PropState): void {
    const room = this.room;
    if (!room) return;
    const asked = { state };
    this.placeAsked.set(at, asked);
    if (model === null) {
      this.changed();
      room.placeProp(at, null, null);
      return;
    }
    void this.models.instance(model).then((object) => {
      if (this.room === room && this.placeAsked.get(at) === asked) room.placeProp(at, object, model, asked.state);
      this.changed();
    });
  }

  setPropState(at: PlaceId, state: PropState): void {
    const asked = this.placeAsked.get(at);
    if (asked) asked.state = state;
    this.changed();
    this.room?.setPropState(at, state);
  }

  propStates(model: ModelId): readonly PropState[] {
    return modelStates(this.registry, model);
  }

  placePoint(at: PlaceId): FloorPoint | null {
    return this.room?.placePoint(at) ?? null;
  }

  seatPoint(seat: string): FloorPoint | null {
    return this.room?.seatPoint(seat) ?? null;
  }

  heldStates(who: 'player' | string): readonly PropState[] | null {
    return this.room?.heldStates(who) ?? null;
  }

  setCarried(items: readonly string[]): void {
    this.carries = items;
    this.changed();
    this.room?.setCarried(items);
  }

  setWorn(items: readonly string[]): void {
    this.wears = items;
    this.changed();
    this.room?.setWorn(items);
  }

  setWornBy(hotspot: string, items: readonly string[]): void {
    this.changed();
    this.room?.setWornBy(hotspot, items);
  }

  setBandName(name: string | null): void {
    this.bandName = name;
    this.changed();
    this.room?.setBandName(name);
  }

  setPage(page: BandPage): void {
    this.page = page;
    this.drawPage();
  }

  setUnreadCount(count: number): void {
    this.unreadCount = count;
    this.changed();
    this.room?.setUnreadCount(count);
  }

  setDoomSpeed(speed: number): void {
    this.doomSpeed = speed;
    this.changed();
    this.room?.setDoomSpeed(speed);
  }

  movingHotspotAt(hotspot: string, walker?: { at: FloorPoint; pace: number }): FloorPoint | null {
    return this.room?.movingHotspotAt(hotspot, walker) ?? null;
  }

  setDoomWatch(hotspot: string | null): void {
    this.room?.setDoomWatch(hotspot);
    this.changed();
  }

  playPageBuild(): void {
    this.room?.playTazBuild();
    this.changed();
  }

  setDayMode(day: boolean): void {
    this.dayMode = day;
    this.room?.setDayMode(day);
    this.changed();
  }

  /** The band's page on the room's feed, its faces rendered as portraits first (#608). */
  private drawPage(): void {
    const page = this.page;
    const room = this.room;
    if (!page || !room) return;
    // The player's photo, the first, shows the outfit they wear now and nothing they carry.
    const wears = page.wears ?? this.wears;
    const photos = page.faces.map((model, slot) =>
      this.thumbnails.render(model, PAGE_FACE_PX, 'face', slot === 0 ? { wears } : undefined),
    );
    void Promise.all(photos).then((faces) => {
      if (this.room !== room || this.page !== page) return;
      return room.setPage(page, faces).then(() => {
        if (this.room === room) this.changed();
      });
    });
  }

  bandNameBounds(): Rect | null {
    return this.room?.bandNameBounds() ?? null;
  }

  setHover(hotspot: string | null): void {
    if (!this.room || this.room.hovered === hotspot) return;
    this.room.setHover(hotspot);
    this.changed();
  }

  showWalkTarget(at: FloorPoint, run = false): void {
    if (!this.room) return;
    this.room.showWalkTarget(at, run);
    this.changed(450);
  }

  thumbnail(model: ModelId, size: number, framing: 'whole' | 'face' = 'whole'): Promise<string | null> {
    // The player as they are dressed now, not in every outfit there is.
    const dress = model === this.view?.player.model ? { wears: this.wears } : undefined;
    return this.thumbnails.render(model, size, framing, dress);
  }

  inspect(container: HTMLElement, model: ModelId): { destroy(): void } {
    const inner = mountModelInspector(container, this.models, model);
    const handle: InspectorHandle = {
      destroy: () => {
        this.inspectors.delete(handle);
        inner.destroy();
      },
    };
    this.inspectors.add(handle);
    return handle;
  }

  /** What is drawn at the point, in a close-up too: a hotspot in the room, else the floor. */
  pick(screen: ScenePoint, options?: PickOptions): Pick {
    if (!this.room || screen.y >= SCENE_HEIGHT) return { kind: 'none' };
    if (this.room.hitsBandName(screen)) return { kind: 'bandName' };
    // A small hotspot is a finger's width (TARGET CSS pixels) wide, whatever scale the scene is drawn at.
    const reach = this.size.width > 0 ? ((TARGET / 2) * SCENE_WIDTH) / this.size.width : 0;
    // Cutting back to the room from a close-up, a click where a hotspot will stand still picks it.
    const hotspot =
      this.room.hotspotNear(screen, reach, undefined, options) ?? this.room.settledHotspotNear(screen, reach, options);
    if (hotspot !== null) return { kind: 'hotspot', hotspot };
    if (options?.floor === false) return { kind: 'none' };
    const at = this.room.floorNear(screen);
    return at ? { kind: 'floor', at } : { kind: 'none' };
  }

  panned(): boolean {
    return this.room?.panned ?? false;
  }

  panRoom(): { left: boolean; right: boolean } {
    return this.room?.panRoom() ?? { left: false, right: false };
  }

  /** The projected bounds of a placed entity's model, or of a part of the scene's `hit_*` node. */
  hotspotBounds(hotspot: string): Rect | null {
    return this.room?.hotspotBounds(hotspot) ?? null;
  }

  /**
   * Draws the photo into the top left of the canvas and copies it out in the same task, before
   * the browser shows the canvas, then draws the room back over it: the player never sees it.
   */
  photo(hotspot: string, aspect: number): string | null {
    const { room } = this;
    if (!room || !(aspect > 0)) return null;
    const url = room.withBeltLaidOut(() => {
      const camera = room.photoCamera(hotspot, aspect);
      return camera && this.expose(room, camera, aspect, (draw) => room.withoutPlayer(draw, camera.userData.topDown === true));
    });
    if (url !== null) this.draw();
    return url;
  }

  groupPhoto(aspect: number): string | null {
    const { room } = this;
    const camera = aspect > 0 ? room?.groupCamera(aspect) : null;
    const url = room && camera ? this.expose(room, camera, aspect, (draw) => draw()) : null;
    if (url !== null) this.draw();
    return url;
  }

  /**
   * What `camera` sees of the room, as a JPEG; `around` stages the room for the drawing of it.
   * It leaves the picture on the canvas: the caller draws the room back over it.
   */
  private expose(room: Room, camera: PerspectiveCamera, aspect: number, around: (draw: () => void) => void): string | null {
    const { gl } = this;
    const doc = this.container?.ownerDocument;
    if (!gl || !doc) return null;
    const { width, height } = this.size;
    const h = Math.floor(Math.min(this.sceneHeight, width / aspect));
    const w = Math.floor(h * aspect);
    if (w < 1 || h < 1) return null;
    const ratio = gl.getPixelRatio();
    const out = doc.createElement('canvas');
    out.width = Math.max(1, Math.floor(w * ratio));
    out.height = Math.max(1, Math.floor(h * ratio));
    const context = out.getContext('2d');
    if (!context) return null;
    around(() => {
      gl.setScissorTest(true);
      gl.setViewport(0, height - h, w, h);
      gl.setScissor(0, height - h, w, h);
      gl.setClearColor(room.sky);
      gl.clear();
      gl.render(room.scene, camera);
      context.drawImage(gl.domElement, 0, 0, out.width, out.height, 0, 0, out.width, out.height);
    });
    return out.toDataURL('image/jpeg', 0.9);
  }

  /** Draws the room and copies the canvas out in the same task, before the browser clears it. */
  screenshot(): string | null {
    if (!this.gl || !this.room) return null;
    this.draw();
    return this.gl.domElement.toDataURL('image/jpeg', 0.85);
  }

  anchor(who: string, name: 'head' | 'hand_r'): ScenePoint | null {
    return this.room?.anchor(who, name) ?? null;
  }

  canvas(): HTMLCanvasElement {
    return this.engine().domElement;
  }

  onResize(callback: () => void): () => void {
    this.resized.add(callback);
    return () => this.resized.delete(callback);
  }

  frame(callback: (dtMs: number) => void): () => void {
    this.frames.add(callback);
    return () => this.frames.delete(callback);
  }

  destroy(): void {
    for (const handle of [...this.inspectors]) handle.destroy();
    this.observer?.disconnect();
    this.unlisten?.();
    this.unlisten = null;
    this.gl?.setAnimationLoop(null);
    this.gl?.dispose();
    this.gl?.domElement.remove();
    this.grain?.remove();
    this.gl = null;
    this.room?.dispose();
    this.room = null;
    this.placeAsked.clear();
    this.thumbnails.dispose();
  }

  /**
   * Fits the canvas in the container, centred, and lays the grain over its scene. On a phone held
   * sideways the scene fits, and the canvas takes as much of the UI bar as the container has room for.
   */
  private layout(): void {
    const gl = this.engine();
    const container = this.container;
    if (!container) return;
    const phone = holds(container.ownerDocument.defaultView, PHONE_LANDSCAPE);
    const { clientWidth, clientHeight } = container;
    const scale = Math.min(clientWidth / SCENE_WIDTH, clientHeight / (phone ? SCENE_HEIGHT : HEIGHT));
    const ratio = container.ownerDocument.defaultView?.devicePixelRatio ?? 1;
    gl.setPixelRatio(this.pace.ratio(Math.min(ratio, phone ? PHONE_PIXEL_RATIO : MAX_PIXEL_RATIO)));
    const width = Math.floor(SCENE_WIDTH * scale);
    const height = phone ? Math.min(Math.floor(HEIGHT * scale), clientHeight) : Math.floor(HEIGHT * scale);
    gl.setSize(width, height);
    // Resizing clears the canvas: it is drawn again on the next frame.
    this.drawnAt = -Infinity;
    this.size = { width, height };
    this.sceneHeight = phone ? SCENE_HEIGHT * scale : (height * SCENE_HEIGHT) / HEIGHT;
    // The conversation drawer lies over the scene's right: a close-up frames the two left of it.
    this.aside = phone ? PHONE_DRAWER : DRAWER;
    this.room?.setAside(this.aside);
    const canvas = gl.domElement;
    canvas.style.marginLeft = `${Math.floor((clientWidth - width) / 2)}px`;
    canvas.style.marginTop = `${Math.floor((clientHeight - height) / 2)}px`;
    if (!this.grain) return;
    this.grain.style.left = `${canvas.offsetLeft}px`;
    this.grain.style.top = `${canvas.offsetTop}px`;
    this.grain.style.width = `${width}px`;
    this.grain.style.height = `${SCENE_HEIGHT * scale}px`;
  }

  /** The room is changing for the next SETTLE_MS, or for the next `ms` and then SETTLE_MS. */
  private changed(ms = 0): void {
    this.changing = Math.max(this.changing, performance.now() + Math.max(ms, 0) + SETTLE_MS);
  }

  /**
   * Whether to draw the frame at `time`: at most every MOTION_MS, and every CALM_MS once the room
   * is calm. The view moving (a following camera, a close-up's drift, a song's orbit) is a change.
   */
  private due(time: number): boolean {
    const view = this.room?.view;
    if (view) {
      view.updateMatrixWorld();
      const { world, projection } = this.lastView;
      if (!world.equals(view.matrixWorld) || !projection.equals(view.projectionMatrix)) {
        world.copy(view.matrixWorld);
        projection.copy(view.projectionMatrix);
        this.changing = Math.max(this.changing, time + SETTLE_MS);
      }
    }
    if (this.room?.hasContinuousMotion) {
      this.changing = Math.max(this.changing, time + SETTLE_MS);
    }
    const gap = time < this.changing ? MOTION_MS : CALM_MS;
    if (time - this.drawnAt < gap - SLACK_MS) return false;
    this.drawnAt = time;
    return true;
  }

  /** Clears the canvas to the UI bar's ground and draws the room in the scene above it, on its sky. */
  private draw(): void {
    const gl = this.engine();
    gl.setScissorTest(false);
    gl.setClearColor(UI_GROUND);
    gl.clear();
    if (!this.room) return;
    const { width, height } = this.size;
    const { sceneHeight } = this;
    gl.setViewport(0, height - sceneHeight, width, sceneHeight);
    gl.setScissor(0, height - sceneHeight, width, sceneHeight);
    gl.setScissorTest(true);
    gl.setClearColor(this.room.sky);
    gl.clear();
    const calm = performance.now() >= this.changing;
    gl.shadowMap.needsUpdate = !calm || this.calmFrames === 0;
    this.calmFrames = calm ? (this.calmFrames + 1) % CALM_SHADOW_EVERY : 0;
    const { room } = this;
    room.withClearLens(() => gl.render(room.scene, room.view));
  }

  private engine(): WebGLRenderer {
    if (!this.gl) throw new Error('the renderer is not mounted');
    return this.gl;
  }
}
