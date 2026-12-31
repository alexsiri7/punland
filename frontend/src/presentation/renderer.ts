import type { Expression, FloorPoint, FloorUnits, Lighting, ModelId, PlaceId, PropState, Rect, RoomCamera, SeatId } from '../domain';

/** A point in scene pixels (1280 x 640 for the room, with the UI bar under it). */
export interface ScenePoint {
  x: number;
  y: number;
}

/**
 * What to draw, built by the app from content and state. Models are ids in the model registry
 * (src/assets), which says how each one looks to each renderer.
 */
/** How a room is lit: the street's indie dusk, or the online world's bright screen. */
export type RoomLight = 'dusk' | 'screen';

export interface SceneView {
  room: string;
  /** The room's scene model: its art and its hotspots' hit areas. */
  model: ModelId;
  /** What the view's floor points are in: metres on the scene's ground, or `cam_main`'s scene pixels. */
  units: FloorUnits;
  /** The camera follows the player through a room bigger than one view; `cam_main` stays put when left out. */
  camera?: RoomCamera;
  /** The room's floor, in `units`: a following camera's bounds are its width when the room gives none. */
  walkable?: readonly FloorPoint[];
  /** The room's hotspots, with the model of the character or object each one places, if it places one. */
  entities: SceneEntity[];
  /**
   * `visible` false: out of the scene, between a cutscene's `hide` and `show`. `carries`: the items
   * the player carries, whose `carried_<item>` nodes (such as the guitar on his back) are drawn on
   * them; the others are not. Left out, every one is drawn. `wears`: the items the player wears,
   * whose `worn_<item>` nodes (such as a disguise's cap and glasses) are drawn; the others never
   * are, and left out, none is.
   */
  player: { model: ModelId; at: FloorPoint; visible: boolean; carries?: readonly string[]; wears?: readonly string[] };
  /**
   * How the room is lit: `screen` for the online world's bright screen glow (STYLE.md, "The online
   * world"); left out, the street's indie dusk.
   */
  light?: RoomLight;
  /**
   * The mood the room is lit in, from its content (schema 1.83); left out, the renderer picks one
   * for the room. `light: 'screen'` wins over it.
   */
  lighting?: Lighting;
  /** The player's chosen band name when set, drawn on the feed's `band-name` sign (schema 1.50). */
  bandName?: string;
  /** The band's page as the feed scene shows it (#608): its follower count, posts and the band's faces. */
  page?: BandPage;
  /** Live unread message count drawn on the inbox's `unread-count` split-flap sign and the phone's Inbox badge. */
  unreadCount?: number;
  /** Kinetic Doomscroll travelator speed multiplier (1.0 normal, faster in Act 3 climax). */
  doomSpeed?: number;
}

/**
 * What the feed scene's band page shows (#608): the follower count and posts on its banner, and
 * in its four photo frames the faces of the band, the player's first, by model.
 */
export interface BandPage {
  followers: number;
  posts: number;
  /** The likes the page's counter shows (domain pageLikes). */
  likes?: number;
  faces: readonly ModelId[];
  /**
   * The items the player wears now: the player's photo (the first face) shows their `worn_<item>`
   * nodes and no others, so the page shows the outfit the player has on.
   */
  wears?: readonly string[];
}

/**
 * A hotspot of the room: one that places a character or object has its model and the floor point
 * it stands on, and a part of the scene has the node that draws it in the scene model.
 */
export type SceneEntity = { hotspot: string; visible: boolean } & (
  /** `fit`: drawn no taller than the player, as a song's candidate in a dream is, a coach too. */
  /** `pose`: the clip the character rests in instead of `idle`, e.g. `sit`. */
  /** `faces`: the floor point a character looks at while idle, in the view's units; the camera when left out. */
  /** `seat`: the seat of the scene (its `seat_<id>` node) the character sits on, drawn there instead of at `at` (schema 1.39). */
  /** `place`: the place of the scene (its `place_<id>` node) an object stands on, drawn there instead of at `at`, and `state` the `state_<name>` it shows (schema 1.71). */
  | {
      model: ModelId;
      at: FloorPoint;
      fit?: true;
      /** `glow`: the colour of the light round its feet: how a memory in the dream felt (schema 1.109). */
      glow?: string;
      pose?: AnimationName;
      faces?: FloorPoint;
      seat?: string;
      place?: string;
      state?: string;
      /** `wears`: the items whose `worn_<item>` nodes a character has on now (schema 1.97); none when left out. */
      wears?: readonly string[];
    }
  /** `scenery`: only drawn, never picked: a click on it is for what is behind it. */
  | { model?: undefined; node: string; scenery?: true }
);

/** What is under a point of the canvas. */
export type Pick =
  | { kind: 'hotspot'; hotspot: string }
  | { kind: 'bandName' }
  | { kind: 'floor'; at: FloorPoint }
  | { kind: 'none' };

/** Context for `Renderer.pick` when multiple hotspots overlap under the pointer. */
export interface PickOptions {
  /** Hotspots currently walking past on their rounds: a static target hit behind one wins. */
  moving?: ReadonlySet<string>;
  /** Hotspot already under the pointer / targeted: preferred when hit too. */
  prefer?: string | null;
  /** Whether to resolve a floor walk target when no hotspot is hit (default true; hover passes false). */
  floor?: boolean;
}

/** The character clips of the asset contract (docs/ARCHITECTURE.md, section 8). */
export type AnimationName =
  | 'idle'
  | 'walk'
  /** Walking fast, on a double click: a model's own `run`, else its `walk` played faster. */
  | 'run'
  | 'talk'
  | 'pickup'
  | 'use'
  | 'look'
  | 'bored'
  | 'curious'
  | 'smug'
  | 'panicked'
  /** Sitting, a loop: a placement's `pose`, played wherever `idle` would be. */
  | 'sit'
  /** Lying curled on its side on a bed, a loop (a `lie` effect, schema 1.63): played for anything but a walk while it lies. */
  | 'lie'
  /** Stage performance loops for band members and solo shows (an instrument's `clip`). */
  | 'strum'
  | 'sing'
  /** Singing into a hand-held microphone (`object/microphone` in the right hand). */
  | 'sing_mic'
  | 'drum'
  | 'keys'
  | 'trumpet'
  /** An upright double bass, plucked. */
  | 'bass'
  | 'tambourine'
  | 'bongos'
  /** Dances (schema 1.100), loops: made from a biped's `idle` (three3d/dance.ts) unless its model has its own. */
  | 'dance'
  | 'disco'
  | 'twist'
  /** Gestures and interactions (#497): loops, then once-clips; a model without one plays idle. */
  | 'listen'
  | 'talk_b'
  | 'talk_c'
  /** Personality talk loops (three3d/talk.ts): upper-body loops made from a biped's `idle`. */
  | 'talk_deadpan'
  | 'talk_grand'
  | 'talk_nervous'
  | 'talk_warm'
  | 'talk_cool'
  | 'lean'
  | 'carry'
  | 'nod'
  | 'headshake'
  | 'shrug'
  | 'point'
  | 'wave'
  | 'clap'
  | 'give'
  | 'take'
  | 'reach_high'
  | 'reach_mid'
  | 'knock'
  | 'open_door'
  | 'turn_l'
  | 'turn_r'
  /** Into `sit` from standing at the seat's front edge, and out of it to `idle`. */
  | 'sit_down'
  | 'stand_up'
  /** Living places (#584): seated upper-body loops and walking with a raised serving tray. */
  | 'eat'
  | 'drink'
  | 'carry_tray'
  | 'laugh'
  | 'chat';

/**
 * Draws the game (docs/ARCHITECTURE.md, section 5) and decides nothing: the app tells it what to
 * show from the session's state and events, and turns its picks into commands. The DOM UI lines
 * up with its canvas and places its controls and speech from its bounds and anchors.
 */
export interface Renderer {
  /**
   * Whether `pick` finds hotspots: the hotspot buttons then leave the pointer to the canvas and
   * stay for the keyboard and screen readers. Otherwise they take it, and the canvas is all floor.
   */
  readonly picksHotspots: boolean;
  /** Creates its canvas inside `container`. */
  mount(container: HTMLElement): Promise<void>;
  /** Loads the view's assets (cached) and draws the room; resolves once it is drawn. */
  show(view: SceneView): Promise<void>;
  setPlayer(at: FloorPoint, facing: 'left' | 'right'): void;
  setVisible(hotspot: string, visible: boolean): void;
  play(who: 'player' | string, clip: AnimationName): void;
  /**
   * How the player or the character of `hotspot` moves as drawn now, for the #game mirror: the
   * way it faces (`yaw`, radians about the up axis, 0 facing the camera) and the ground speed its
   * feet keep to (`stride`, m/s: its walk or run clip's rate times the speed the clip steps at,
   * 0 for any other clip). Null when it isn't drawn.
   */
  motion?(who: 'player' | string): { yaw: number; stride: number } | null;
  /**
   * Turns the character of `hotspot` to face `yaw` (radians about the up axis, 0 to the camera, π
   * to the back of the room), over a few frames as characters turn (#493).
   */
  turn?(hotspot: string, yaw: number): void;
  /**
   * Turns the character of `hotspot` once toward a floor point (in the view's units) or the camera,
   * as it turns (#493), without changing where it looks while idle (its `faces`): a stop of its
   * rounds that `faces` somewhere.
   */
  turnToward?(hotspot: string, toward: FloorPoint | 'camera'): void;
  /**
   * The player ("player") or the character of `hotspot` plays the clip once with its upper body,
   * over whatever its legs play (standing, walking or seated), then goes back to what it played:
   * a `gesture` effect, or a gesture on its rounds. A model without the clip, or without an upper
   * body (asset contract `spine`), does nothing.
   */
  gesture?(who: 'player' | string, clip: AnimationName): void;
  /**
   * The character of `hotspot` turns its head (its `head` bone) toward the player ("player") or the
   * character of another hotspot, or with null back to straight ahead (#731): eased over a few
   * frames as the protagonist's gaze is, at most 60° either way and 20° up or down, over whatever
   * its body plays and wherever it faces. Someone behind it, or out of sight, it doesn't look at.
   */
  glance?(hotspot: string, toward: 'player' | string | null): void;
  /**
   * The character of `hotspot` performs `clip` (a `perform` effect), a loop played wherever it
   * would stand idle or talk, until a null, a `moveEntity` of it over time, or the next room drawn.
   * The player's performing is the app's (`play`).
   */
  perform?(hotspot: string, clip: AnimationName | null): void;
  /**
   * What is drawn now, for the #game mirror: the clip each character and the player play, by
   * 'player' or hotspot (the base clip, then "+" and the upper body's when it plays another),
   * how many musical notes are in flight, which doors are open, and which props stand on places.
   */
  drawn?(): { clips: Record<string, string>; notes: number; doors?: string[]; props?: Record<string, string> };
  /**
   * The player ("player") or the character of `hotspot` goes through the door hotspot `door`
   * (schema 1.40), the door's leaf (`leaf_<node>`) swinging open as it does and shut after: `in`,
   * it appears behind the door (`spawn_<node>`) and walks to the first point of `path` in `doorMs`,
   * then on along the rest, a `moveEntity` of it meanwhile waiting till it is through; `out`, once
   * the way it is on ends, it walks along `path` and on through the door in `doorMs`, and a
   * character is out of sight after (hidden then, though hidden meanwhile).
   */
  through?(who: 'player' | string, door: string, way: 'in' | 'out', path: readonly FloorPoint[], doorMs: number): void;
  /**
   * How long the player's or a character's clip plays once, in ms, and when in it its hand meets
   * what it reaches for (glTF `extras.contact`), in ms or null; null when its model hasn't the clip.
   */
  clipTiming?(who: 'player' | string, clip: AnimationName): { ms: number; contactMs: number | null } | null;
  /**
   * The clip the player reaches for the hotspot with, by how high its top is against their
   * height (#500): `pickup` below 0.35 of it, `reach_mid` below 0.8, else `reach_high`; null when
   * it can't tell.
   */
  reach?(hotspot: string): 'pickup' | 'reach_mid' | 'reach_high' | null;
  /**
   * The player ("player") or the character of `hotspot` sits on a seat of the scene (its
   * `seat_<id>` node, schema 1.39): it steps to the seat's front edge, turns the way the seat
   * faces, sits down (`sit_down`, when its model has it) and rests in `sit`, its hips at the seat's
   * height; with null it stands up (`stand_up`) and stands idle, a walk asked for meanwhile waiting
   * until it is up. A seat the scene hasn't does nothing. `lying` (schema 1.63): it is put on the
   * seat at once, lying in `lie` (`sit` for a model without it), its side on the seat's surface.
   */
  sit?(who: 'player' | string, seat: string | null, lying?: boolean): void;
  /**
   * A placed entity goes from `from` to `to` over `ms` (a `move` effect); points may be off-screen.
   * A character walks through `via` on the way (#494), easing in and out, or runs with `run`
   * (schema 1.86); an object glides straight.
   */
  moveEntity(hotspot: string, from: FloorPoint, to: FloorPoint, ms: number, via?: readonly FloorPoint[], run?: boolean): void;
  /**
   * Every `moveEntity` and `through` under way is over at once: each entity, and the player, is
   * where its way ends (a cutscene's wait skipped, `skipped` with `hurried`).
   */
  hurry?(): void;
  /** Stops the picture as it is, everyone in it mid-move, or lets it move again (dev mode's Pause). */
  freeze?(frozen: boolean): void;
  /**
   * Draws the player and the character of `hotspot` close up, from behind the player's head and
   * turned to face each other (a lying player stays as it lies), or with null the room's own view
   * (dialogue spec, "Close-up").
   * With `group`, the hotspots of several characters the player talks with at once, all of them and
   * the player are framed together instead, their faces showing.
   * The setting carries over into the next room drawn.
   */
  setCloseUp(hotspot: string | null, group?: readonly string[]): void;
  /**
   * Turns the character of `hotspot` to face the character of `toward`, when two characters talk,
   * or the player ("player"), when the player comes to deal with a character on its rounds. With
   * `hotspot` "player", the player turns to face the hotspot `toward` (a character, an object or a
   * part of the scene), arrived to deal with it. Lying (`sit`), it is not turned.
   */
  face(hotspot: string, toward: 'player' | string): void;
  /**
   * The character of `hotspot` looks round at the character of `toward`, following it as it goes,
   * also in a close-up, where it would face the player: the shot stays as it is. With null it no
   * longer does, and faces the player again if the close-up is on it. The next room forgets it.
   */
  lookRound?(hotspot: string, toward: string | null): void;
  /**
   * Where the character of `hotspot` looks while it stands idle, as its view's `faces` says (a
   * `face` effect): a floor point, or the camera ("camera"). It turns there now, unless it is on
   * its way somewhere, and again each time it stands idle after turning to someone (`face`, a
   * close-up). With null it keeps whichever way it last turned, as after a `move`. The next room
   * drawn goes by its view's `faces`.
   */
  setFacing(hotspot: string, toward: FloorPoint | 'camera' | null): void;
  /** The light round the feet of `hotspot`'s model, from now until the next room: as its view's `glow`. */
  setGlow(hotspot: string, color: string): void;
  /**
   * Moves the camera in on a hotspot or the player ("player") (a `zoom` effect), looking the way the room's camera does,
   * or with null back out; a zoom outranks a close-up. The next room drawn starts zoomed out. On a thing that the player or a
   * character hides, it goes round them, up to 110° to either side; on a character, the player or a mirror it never does.
   * With `dolly` (ms), a dolly zoom on its face instead (a `dollyZoom` effect): the camera backs
   * away as the lens narrows, so the face keeps its size while the room behind it stretches.
   */
  setZoom(hotspot: string | null, dolly?: number): void;
  /**
   * Pulls the camera back from where it is to the scene's camera `cam_<shot>` over `ms` (a
   * `pullBack` effect), held there until `setZoom(null)` or the next room. A scene without that
   * camera keeps its view.
   */
  setPullBack(shot: string, ms: number): void;
  /**
   * A cloud of smoke billows up over the hotspots, one after the other, hides them within `ms`, and
   * then clears by itself over SMOKE_CLEAR_MS (a `smoke` effect, schema 1.107). `hurry` and the next
   * room drawn end it at once. A hotspot the room draws as nothing gets none.
   */
  smoke?(hotspots: readonly string[], ms: number): void;
  /**
   * The face of the player ("player") or of the character of `hotspot` shows an expression (an
   * `expression` effect) until another, or the next room drawn; a model without the face's parts
   * keeps its own.
   */
  setExpression(who: 'player' | string, expression: Expression): void;
  /**
   * The player ("player") or the character of `hotspot` starts or stops saying a line: their mouth
   * moves while they talk (the face's open mouth, a model's own `face_mouth_open`, or a `jaw` node).
   */
  setTalking?(who: 'player' | string, talking: boolean): void;
  /**
   * The player ("player") or the character of `hotspot` holds the model in front of them, ready to
   * play (a `hold` effect), or with null puts it away; the room changing puts it away too.
   * Optional `state` picks the model's `state_<name>` variant (schema 1.45; first by default).
   */
  hold(who: 'player' | string, model: ModelId | null, state?: PropState): void;
  /**
   * Places `model` standing on the room scene's `place_<at>` node (schema 1.45, #581), showing
   * its `state_<state>` child (or the first `state_*` child when left out), or with null removes
   * whatever stands there. A place the scene lacks does nothing.
   */
  placeProp?(at: PlaceId, model: ModelId | null, state?: PropState): void;
  /**
   * Changes the shown `state_<state>` child of the prop standing on `place_<at>` (schema 1.45,
   * #581). Does nothing when nothing stands there or the model has no `state_<state>` node.
   */
  setPropState?(at: PlaceId, state: PropState): void;
  /**
   * The state names (`<name>` of `state_<name>` children) of an object's model, in no set order:
   * known at once, whether or not the model has loaded, so what follows from them doesn't depend
   * on the network (#590).
   */
  propStates?(model: ModelId): readonly PropState[];
  /**
   * The floor coordinates (in the view's `units`) under the room scene's `place_<at>` node
   * (schema 1.59, #582), or null when the scene lacks the node or the renderer cannot tell.
   */
  placePoint?(at: PlaceId): FloorPoint | null;
  /**
   * The floor coordinates (in the view's `units`) of the room scene's `seat_<seat>` node
   * (schema 1.60, #583), or null when the scene lacks the node or the renderer cannot tell.
   */
  seatPoint?(seat: SeatId): FloorPoint | null;
  /**
   * The state names (`<name>` of `state_<name>` children) of the object currently held by `who`,
   * in node order, or null when holding nothing or unknown (schema 1.60, #583).
   */
  heldStates?(who: 'player' | string): readonly PropState[] | null;
  /**
   * The items the player carries now: of their `carried_<item>` nodes only these are drawn, as
   * the view's `player.carries`, so mending the guitar puts the mended one on his back.
   */
  setCarried(items: readonly string[]): void;
  /**
   * The items the player wears now (`wear` and `takeOff` effects): of the player's `worn_<item>`
   * nodes only these are drawn, as the view's `player.wears`; a model without the node draws nothing
   * for it. It carries over into the next room drawn.
   */
  setWorn(items: readonly string[]): void;
  /**
   * What the character of `hotspot` has on now (a hotspot's `wears`, schema 1.97): each of its
   * model's `worn_<item>` nodes is drawn only while its item is one of `items`.
   */
  setWornBy?(hotspot: string, items: readonly string[]): void;
  /**
   * Subtly highlights the hovered hotspot's 3D prop or character so the player can see what is
   * interactive as they point around the room, or clears the highlight with null.
   */
  setHover?(hotspot: string | null): void;
  /** Shows a brief pulsing marker on the floor at the point the player clicked/tapped to walk to. */
  showWalkTarget?(at: FloorPoint, run?: boolean): void;
  /**
   * Renders an object model once off-screen as a square `size` px image on a transparent ground
   * in the renderer's look, cached by model and size, or null when missing or unavailable.
   * `face`: just a character's head and shoulders, as on the band page and in an online post.
   */
  thumbnail?(model: ModelId, size: number, framing?: 'whole' | 'face'): Promise<string | null>;
  /**
   * Mounts an interactive 3D turntable preview for `model` inside `container` (drag to rotate,
   * keyboard arrows, gentle auto-spin respecting reduced motion). Returns a handle whose
   * `destroy()` tears down the WebGL context, loop, and listeners; fails silently without WebGL.
   */
  inspect?(container: HTMLElement, model: ModelId): { destroy(): void };
  /** `screen` is in scene pixels. Nothing is picked while no room is drawn; in a
   * close-up, what the close-up draws there, a floor point still as the room's camera sees it. */
  pick(screen: ScenePoint, options?: PickOptions): Pick;
  /**
   * Updates the feed scene's `band-name` sign using `{band}` substitution (`"the band"` fallback
   * when null, schema 1.50 / 1.56).
   */
  setBandName?(name: string | null): void;
  /** The feed scene's band page: follower count, posts and the band's faces in its photo frames (#608). */
  setPage?(page: BandPage): void;
  /** Live unread message count drawn on the inbox's `unread-count` split-flap sign and the phone's Inbox badge. */
  setUnreadCount?(count: number): void;
  /** Kinetic Doomscroll travelator speed multiplier on the feed corridor (`timeline`). */
  setDoomSpeed?(speed: number): void;
  /**
   * Live floor spot right beside a moving scene prop (e.g. a scrolling Doomscroll station), or null;
   * with a `walker`, the spot where one that sets off from `at` now at `pace` (m/s) meets it.
   */
  movingHotspotAt?(hotspot: string, walker?: { at: FloorPoint; pace: number }): FloorPoint | null;
  /** The scrolling Doomscroll station Paws's head follows while he reads it, walking on; null for none. */
  setDoomWatch?(hotspot: string | null): void;
  /** Plays the cartoon Taz-Devil whirlwind animation when Paws builds his Band Page in `feed`. */
  playPageBuild?(): void;
  /** Switches The Bird Place between cozy Dark Mode (night) and sunny Light Mode (day, sun on). */
  setDayMode?(day: boolean): void;
  /**
   * Projected bounds of the feed scene's `band-name` banner in scene pixels, or null when the
   * current room has no `band-name` sign (schema 1.50, #602).
   */
  bandNameBounds?(): Rect | null;
  /**
   * A photo of the room's hotspot `hotspot`, as an image URL: what it is drawn as, from where the
   * room's camera stands, filling a frame of `aspect` (width over height), without the player in
   * front of it. The online world shows what the player checks this way (ui/post.ts). Null when
   * the hotspot is drawn as nothing or the renderer can't take one.
   */
  photo?(hotspot: string, aspect: number): string | null;
  /**
   * A photo of everyone drawn in the room now, the player too, as an image URL: from where the
   * room's camera stands, filling a frame of `aspect` (width over height). A `snap` effect's print
   * shows it (ui/instant.ts). Null when no one is drawn or the renderer can't take one.
   */
  groupPhoto?(aspect: number): string | null;
  /**
   * The canvas as the player sees it now, as a JPEG data URL, for a dev-site report (app/report.ts):
   * drawn and copied in the same task. Null when nothing is drawn yet.
   */
  screenshot?(): string | null;
  /** In scene pixels, for the DOM hotspot buttons. */
  hotspotBounds(hotspot: string): Rect | null;
  /**
   * Whether the room's own view moved in the last frame (a camera following the player): what is
   * laid out by `hotspotBounds` is laid out again.
   */
  panned(): boolean;
  /** Whether a wide room with a following camera still extends off-screen to the left or right. */
  panRoom?(): { left: boolean; right: boolean };
  /** In scene pixels: `head` is where speech goes. Outside the scene for one out of the shot or behind the camera. */
  anchor(who: 'player' | string, name: 'head' | 'hand_r'): ScenePoint | null;
  /** For the DOM overlay to line up with. */
  canvas(): HTMLCanvasElement;
  /** Calls back whenever the canvas is resized or moved; returns the unsubscribe. */
  onResize(callback: () => void): () => void;
  /** Calls back every frame with the real time since the last one; returns the unsubscribe. */
  frame(callback: (dtMs: number) => void): () => void;
  destroy(): void;
}
