import type { FloorPoint, Rect } from '../../../src/domain';
import type { AnimationName, Pick, PickOptions, Renderer, ScenePoint, SceneView } from '../../../src/presentation/renderer';
import { SCENE_HEIGHT, SCENE_WIDTH, UI_BAR_HEIGHT } from '../../../src/presentation/theme';
import { bounds as fixtureBounds } from '../fixtures/content';

/** Hotspot bounds in scene pixels, by hotspot id, by the scene model of the room they are in. */
export type BoundsTable = Readonly<Record<string, Readonly<Record<string, Rect>>>>;

/** A call the renderer was told to make, by method name. */
export type RendererCall =
  | { method: 'mount' }
  | { method: 'show'; view: SceneView }
  | { method: 'setPlayer'; at: FloorPoint; facing: 'left' | 'right' }
  | { method: 'setVisible'; hotspot: string; visible: boolean }
  | { method: 'play'; who: string; clip: AnimationName }
  | { method: 'moveEntity'; hotspot: string; from: FloorPoint; to: FloorPoint; ms: number }
  | { method: 'setCloseUp'; hotspot: string | null; group?: readonly string[] }
  | { method: 'face'; hotspot: string; toward: string }
  | { method: 'lookRound'; hotspot: string; toward: string | null }
  | { method: 'turn'; hotspot: string; yaw: number }
  | { method: 'turnToward'; hotspot: string; toward: FloorPoint | 'camera' }
  | { method: 'gesture'; who: string; clip: AnimationName }
  | { method: 'glance'; hotspot: string; toward: string | null }
  | { method: 'perform'; hotspot: string; clip: AnimationName | null }
  | { method: 'sit'; who: string; seat: string | null }
  | { method: 'through'; who: string; door: string; way: 'in' | 'out'; path: readonly FloorPoint[]; doorMs: number }
  | { method: 'setFacing'; hotspot: string; toward: FloorPoint | 'camera' | null }
  | { method: 'setGlow'; hotspot: string; color: string }
  | { method: 'setZoom'; hotspot: string | null; dolly?: number }
  | { method: 'setPullBack'; shot: string; ms: number }
  | { method: 'smoke'; hotspots: readonly string[]; ms: number }
  | { method: 'setExpression'; who: string; expression: string }
  | { method: 'setTalking'; who: string; talking: boolean }
  | { method: 'hold'; who: string; model: string | null; state?: string }
  | { method: 'placeProp'; at: string; model: string | null; state?: string }
  | { method: 'setPropState'; at: string; state: string }
  | { method: 'setCarried'; items: readonly string[] }
  | { method: 'setWorn'; items: readonly string[] }
  | { method: 'setWornBy'; hotspot: string; items: readonly string[] }
  | { method: 'setBandName'; name: string | null }
  | { method: 'setPage'; page: { followers: number; posts: number; faces: readonly string[] } };

/**
 * A renderer for jsdom (docs/ARCHITECTURE.md, section 5): it draws nothing and records what it
 * is told. Each view is drawn at once, its hotspots at the fixed `bounds` (the fixture content's,
 * by default). Its canvas is the scene and the UI bar at the page's origin, so a pointer's client
 * position is in scene pixels, and frames come only from `step`.
 */
export class FakeRenderer implements Renderer {
  readonly calls: RendererCall[] = [];
  readonly picksHotspots: boolean = false;
  private element: HTMLCanvasElement | null = null;
  protected view: SceneView | null = null;
  private at: FloorPoint = { x: 0, y: 0 };
  private readonly frames = new Set<(dtMs: number) => void>();
  private readonly placed = new Map<string, string>();
  private readonly heldModels = new Map<string, string>();

  constructor(
    private readonly bounds: BoundsTable = fixtureBounds,
    private readonly modelStates: Readonly<Record<string, readonly string[]>> = {},
    private readonly placePoints: Readonly<Record<string, FloorPoint>> = {},
    private readonly seatPoints: Readonly<Record<string, FloorPoint>> = {},
  ) {}

  async mount(container: HTMLElement): Promise<void> {
    this.calls.push({ method: 'mount' });
    const canvas = container.ownerDocument.createElement('canvas');
    canvas.getBoundingClientRect = () => new DOMRect(0, 0, SCENE_WIDTH, SCENE_HEIGHT + UI_BAR_HEIGHT);
    container.append(canvas);
    this.element = canvas;
  }

  async show(view: SceneView): Promise<void> {
    this.calls.push({ method: 'show', view });
    this.view = view;
    this.at = view.player.at;
    this.placed.clear();
    this.heldModels.clear();
  }

  setPlayer(at: FloorPoint, facing: 'left' | 'right'): void {
    this.calls.push({ method: 'setPlayer', at, facing });
    this.at = at;
  }

  setVisible(hotspot: string, visible: boolean): void {
    this.calls.push({ method: 'setVisible', hotspot, visible });
  }

  play(who: string, clip: AnimationName): void {
    this.calls.push({ method: 'play', who, clip });
  }

  lookRound(hotspot: string, toward: string | null): void {
    this.calls.push({ method: 'lookRound', hotspot, toward });
  }

  turn(hotspot: string, yaw: number): void {
    this.calls.push({ method: 'turn', hotspot, yaw });
  }

  turnToward(hotspot: string, toward: FloorPoint | 'camera'): void {
    this.calls.push({ method: 'turnToward', hotspot, toward });
  }

  gesture(who: string, clip: AnimationName): void {
    this.calls.push({ method: 'gesture', who, clip });
  }

  glance(hotspot: string, toward: string | null): void {
    this.calls.push({ method: 'glance', hotspot, toward });
  }

  through(who: string, door: string, way: 'in' | 'out', path: readonly FloorPoint[], doorMs: number): void {
    this.calls.push({ method: 'through', who, door, way, path: path.map((p) => ({ ...p })), doorMs });
  }

  sit(who: string, seat: string | null): void {
    this.calls.push({ method: 'sit', who, seat });
  }

  perform(hotspot: string, clip: AnimationName | null): void {
    this.calls.push({ method: 'perform', hotspot, clip });
  }

  moveEntity(hotspot: string, from: FloorPoint, to: FloorPoint, ms: number): void {
    this.calls.push({ method: 'moveEntity', hotspot, from, to, ms });
  }

  smoke(hotspots: readonly string[], ms: number): void {
    this.calls.push({ method: 'smoke', hotspots, ms });
  }

  setPullBack(shot: string, ms: number): void {
    this.calls.push({ method: 'setPullBack', shot, ms });
  }

  setZoom(hotspot: string | null, dolly?: number): void {
    this.calls.push(dolly === undefined ? { method: 'setZoom', hotspot } : { method: 'setZoom', hotspot, dolly });
  }

  setExpression(who: string, expression: string): void {
    this.calls.push({ method: 'setExpression', who, expression });
  }

  setTalking(who: string, talking: boolean): void {
    this.calls.push({ method: 'setTalking', who, talking });
  }

  hold(who: string, model: string | null, state?: string): void {
    if (model === null) this.heldModels.delete(who);
    else this.heldModels.set(who, model);
    this.calls.push(state === undefined ? { method: 'hold', who, model } : { method: 'hold', who, model, state });
  }

  /** On a place the scene lacks (one the test gave no `placePoints` for) it does nothing, as three3d. */
  placeProp(at: string, model: string | null, state?: string): void {
    if (!Object.hasOwn(this.placePoints, at)) return;
    if (model === null) this.placed.delete(at);
    else this.placed.set(at, model);
    this.calls.push(
      state === undefined ? { method: 'placeProp', at, model } : { method: 'placeProp', at, model, state },
    );
  }

  setPropState(at: string, state: string): void {
    if (!this.placed.has(at)) return;
    this.calls.push({ method: 'setPropState', at, state });
  }

  propStates(model: string): readonly string[] {
    return this.modelStates[model] ?? [];
  }

  placePoint(at: string): FloorPoint | null {
    const pt = this.placePoints[at];
    return pt ? { ...pt } : null;
  }

  seatPoint(seat: string): FloorPoint | null {
    const pt = this.seatPoints[seat];
    return pt ? { ...pt } : null;
  }

  heldStates(who: string): readonly string[] | null {
    const model = this.heldModels.get(who);
    return model !== undefined ? (this.modelStates[model] ?? null) : null;
  }

  setWorn(items: readonly string[]): void {
    this.calls.push({ method: 'setWorn', items: [...items] });
  }
  setWornBy(hotspot: string, items: readonly string[]): void {
    this.calls.push({ method: 'setWornBy', hotspot, items: [...items] });
  }


  setCarried(items: readonly string[]): void {
    this.calls.push({ method: 'setCarried', items: [...items] });
  }

  setBandName(name: string | null): void {
    this.calls.push({ method: 'setBandName', name });
  }

  setPage(page: { followers: number; posts: number; faces: readonly string[] }): void {
    this.calls.push({ method: 'setPage', page });
  }

  setGlow(hotspot: string, color: string): void {
    this.calls.push({ method: 'setGlow', hotspot, color });
  }

  setFacing(hotspot: string, toward: FloorPoint | 'camera' | null): void {
    this.calls.push({ method: 'setFacing', hotspot, toward });
  }

  face(hotspot: string, toward: string): void {
    this.calls.push({ method: 'face', hotspot, toward });
  }

  setCloseUp(hotspot: string | null, group?: readonly string[]): void {
    this.calls.push({ method: 'setCloseUp', hotspot, ...(group && { group }) });
  }

  pick(screen: ScenePoint, _options?: PickOptions): Pick {
    if (!this.view || screen.y >= SCENE_HEIGHT) return { kind: 'none' };
    return { kind: 'floor', at: { x: screen.x, y: screen.y } };
  }

  /** Set by a test to say the room's view moved this frame. */
  panning = false;

  panned(): boolean {
    return this.panning;
  }

  hotspotBounds(hotspot: string): Rect | null {
    return this.view && (this.bounds[this.view.model]?.[hotspot] ?? null);
  }

  /** The player's head is 200 scene px over their feet. */
  anchor(who: string, name: 'head' | 'hand_r'): ScenePoint | null {
    if (who !== 'player' || name !== 'head') return null;
    return { x: this.at.x, y: this.at.y - 200 };
  }

  canvas(): HTMLCanvasElement {
    if (!this.element) throw new Error('the renderer is not mounted');
    return this.element;
  }

  onResize(): () => void {
    return () => {};
  }

  frame(callback: (dtMs: number) => void): () => void {
    this.frames.add(callback);
    return () => this.frames.delete(callback);
  }

  destroy(): void {
    this.element?.remove();
    this.frames.clear();
  }

  /** Runs one frame of `dtMs`. */
  step(dtMs: number): void {
    for (const frame of this.frames) frame(dtMs);
  }

  /** The views shown, by room id. */
  shown(): string[] {
    return this.calls.flatMap((call) => (call.method === 'show' ? [call.view.room] : []));
  }
}
