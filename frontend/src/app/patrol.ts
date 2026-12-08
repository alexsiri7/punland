import {
  addServer,
  advanceCustomerOrders,
  allHold,
  cancelCustomerOrder,
  consumeClip,
  DEFAULT_CONSUME_MS,
  DEFAULT_TRAY_CAPACITY,
  DOOR_MS,
  emptyProps,
  emptyService,
  type Facing,
  type FloorPoint,
  GESTURES,
  footprint,
  type GameEvent,
  heldOf,
  insidePolygon,
  isMoving,
  isSeatedPose,
  leave,
  nearestFree,
  openCustomerOrder,
  paceIn,
  type ModelId,
  type Neighbor,
  type ObjectId,
  type Patroller,
  type PatrolClip,
  type PlaceId,
  type Pose,
  type PropState,
  type PropStateChange,
  type PropTable,
  putProp,
  removeServer,
  type RoomProp,
  SEATED_CLIPS,
  type SeatedClip,
  SEATED_FOOTPRINT,
  seatPlace,
  type ServiceAction,
  servicePointAt,
  servicePointFaces,
  servicePointPlace,
  type ServiceState,
  serviceTableAt,
  serviceTableFaces,
  serviceTablePlace,
  setPropState,
  patroller,
  patrolStep,
  patrolStop,
  speechMs,
  stepProps,
  stepServer,
  takeProp,
  type Visitor,
  visitor,
  visitStep,
  walkSpace,
} from '../domain';
import { ONCE_MS } from './animation';
import type { Renderer } from '../presentation/renderer';
import type { GameSession } from './session';

/** How often a character on its rounds goes at its clip (its stop's or patrol's `clip`) while it stands at a point. */
export const BUSY_EVERY_MS = 1400;

/** How often a character on its rounds plays a gesture at a point (the gestures run up to 2.5 s). */
export const GESTURE_EVERY_MS = 3200;

/** The clips of a patrol that loop: played the whole time it stands or sits at the point. */
const LOOPS: ReadonlySet<PatrolClip> = new Set<PatrolClip>(['lean', ...SEATED_CLIPS]);
/** The clips of a patrol played with the upper body only, once (Renderer.gesture). */
const GESTURE_CLIPS: ReadonlySet<PatrolClip> = new Set<PatrolClip>(GESTURES);

/** How long a character on its rounds takes to stand up from a seat before it walks on (`stand_up` runs 0.75 s). */
export const STAND_MS = 800;

/** How long a character stays put after the player stops dealing with it, before it walks on. */
export const LINGER_MS = 1500;

/** The characters of the room on their rounds (scenes spec, "Characters walk their rounds"). */
export interface Patrols {
  /** Where the character of `hotspot` is now on its rounds, in the room's units; null if it is on none. */
  where(hotspot: string): FloorPoint | null;
  /**
   * Moving characters currently in the room (positions in room units, ground velocities in m/s),
   * for the player's local avoidance (#521); omits `except` (the hotspot the player walks up to).
   */
  walkers(except?: string): Neighbor[];
  /**
   * Hotspot ids of characters currently walking past on their rounds or visits (not stopped for
   * the player or resting at a pause), so picking can prefer static targets behind them.
   */
  moving(): ReadonlySet<string>;
  /** The hotspot under the pointer or focus: its character stops for the player. */
  hovered(hotspot: string | null): void;
  /**
   * The session's room is drawn: its characters with a patrol set off from where they stand, and
   * of those that come and go, some are in the room and the rest away (dispatched as `visit`s).
   */
  shown(): void;
  /** Walks the rounds on by `dtMs`, or stops the characters the player is dealing with. */
  frame(dtMs: number): void;
}

interface Round {
  hotspot: string;
  /** Coming or going, whether it stands waiting for someone in its way (#495). */
  waiting?: boolean;
  character: string;
  /** Its rounds, if it has a patrol: walked while it is in the room. */
  patroller: Patroller | null;
  /** Its rounds as it sets off on them from where it stands, each time it comes in. */
  start: Patroller | null;
  /** Whether this character is a table/bar server (`serves`, schema 1.59, #582). */
  server?: boolean;
  /** Where it stands while it is in the room, in the walk space. */
  spot: FloorPoint;
  /** Its comings and goings, if it has a visit. */
  visitor: Visitor | null;
  /** Placement-level seat/pose/orders for a visiting or stationary customer (#582). */
  homeSeat?: string;
  homePose?: Pose;
  homeFaces?: Facing;
  homeClip?: SeatedClip;
  homePlace?: PlaceId;
  homeOrders?: readonly ObjectId[];
  homeConsumeMs?: number;
  /** Table/bar place this customer is currently ordering/consuming at, if any (#582). */
  diningPlace?: PlaceId | undefined;
  /** Explicit seated clip for the current dining stop, if any. */
  diningClip?: SeatedClip | undefined;
  /** Eating/drinking clip currently played while a non-empty prop stands on `diningPlace`. */
  consuming?: SeatedClip | null;
  /** The door hotspot it comes and goes by (schema 1.40), if its visit has one. */
  door?: string;
  /** Coming in through its door: the clock time it is through (DOOR_MS). */
  throughUntil?: number | undefined;
  walking: boolean;
  /** The clock time it stays put until: the player dealt with it until shortly before. */
  until: number;
  /**
   * Each point of its patrol (as in Patroller.stops): what it busies itself with there, if anything,
   * and what prop action it performs arriving there (`hold`, `putAway`, `putDown`, `pickUp`, `propState`, `orders`).
   */
  points: readonly {
    clip: PatrolClip | undefined;
    hold: { object: ObjectId; model: ModelId; state?: PropState } | null | undefined;
    putDown?: RoomProp;
    pickUp?: PlaceId;
    propState?: PropStateChange;
    faces?: Facing;
    seat?: string;
    place?: PlaceId;
    orders?: readonly ObjectId[];
    consumeMs?: number;
  }[];
  /** The seat it sits on at the stop it stands at, if any (schema 1.39). */
  seat?: string | undefined;
  /** Standing up from its seat, the clock time it is up and walks on. */
  upAt?: number | undefined;
  /** What its rounds gave it to carry (from `hold` or `pickUp`), if anything. */
  holding: { object: ObjectId; model: ModelId; state?: PropState } | null;
  /** Whether it holds something a cutscene gave it, which its rounds leave in its hands. */
  story: boolean;
  /** When it next goes at its clip, standing at a point; 0 to go at once. */
  nextBusy: number;
  /** When its clip is over and it stands idle again; 0 while it is not at it. */
  idleAt: number;
  /** Whether it is turned to the player, who dealt with it: it turns back to where it looks once they are done. */
  turned: boolean;
}

/**
 * Walks the room's characters round their patrols in the renderer (`moveEntity` one frame at a
 * time, `walk` and `idle` clips, and at each point its stop's or patrol's `clip` now and then), in the room's walk space (domain/walkspace.ts), round the floor's
 * dents and the footprints of what stands still. A character stops, turns to the player and plays
 * `idle` while the player points at it, goes to it, talks or chats with it, or a line of its own is
 * up, and for LINGER_MS after; then it walks on from where it stopped. A cutscene's `move` of it
 * ends its rounds for the visit: it stays where the move leaves it, as it is saved. Arriving at a
 * stop that holds an object it carries it (`renderer.hold`) until a stop that puts it away, or it
 * walks out of the room; a cutscene's `hold` or `putAway` of it takes its hands over, and while a
 * cutscene has it holding something its stops neither take nor put down a prop. Its rounds
 * aren't saved: in a room shown again, it starts from where its hotspot stands it.
 */
export function patrols(
  session: GameSession,
  renderer: Pick<
    Renderer,
    | 'moveEntity'
    | 'play'
    | 'face'
    | 'hold'
    | 'turn'
    | 'turnToward'
    | 'gesture'
    | 'sit'
    | 'through'
    | 'placeProp'
    | 'setPropState'
    | 'propStates'
    | 'placePoint'
  >,
  random: () => number = () => Math.random(),
): Patrols {
  let rounds = new Map<string, Round>();
  let props: PropTable = emptyProps();
  let service: ServiceState = emptyService();
  /** For each place in the current room's `room.props`, the index of the active entry (-1 if none holds). */
  let roomPropActive = new Map<PlaceId, number>();
  /** Whether the current room has any `room.props` with `presentWhen` conditions. */
  let hasConditionalProps = false;
  let roomShown = false;
  let clock = 0;
  let hovered: string | null = null;
  /** When the lines up now are over, as lines are up one after another. */
  let linesEnd = 0;
  /** The player's previous position (ground metres) and velocity (m/s), for predictive steering. */
  let lastPlayerM: FloorPoint | null = null;
  let playerVel: FloorPoint = { x: 0, y: 0 };

  const space = () => walkSpace(session.content.rooms[session.state.room]!.units);
  const ground = () => walkSpace('metres');
  /** Where it is now, in the walk space: coming or going, serving, on its rounds, or where it stands. */
  const at = (round: Round): FloorPoint => {
    const phase = round.visitor?.phase;
    if (phase === 'coming' || phase === 'going') return round.visitor!.at;
    if (round.server) return service.servers[round.hotspot]?.at ?? round.spot;
    return round.patroller?.at ?? round.spot;
  };
  /** Its current ground velocity (m/s), or zero when stopped, paused or waiting. */
  const velocityOf = (round: Round): FloorPoint => {
    if (!round.walking || clock < round.until || round.waiting) return { x: 0, y: 0 };
    const phase = round.visitor?.phase;
    if (phase === 'coming' || phase === 'going') return round.visitor!.velocity ?? { x: 0, y: 0 };
    if (round.server) return service.servers[round.hotspot]?.velocity ?? { x: 0, y: 0 };
    return round.patroller?.velocity ?? { x: 0, y: 0 };
  };
  /**
   * Where the others a walker steers clear of stand (#495, #521), in the walk space with ground
   * velocities (m/s): the player, unless hidden, and every other character in the room on its
   * rounds, serving, or coming and going.
   */
  const othersThan = (round: Round): Neighbor[] => {
    const others: Neighbor[] = [];
    const walk = space();
    const room = session.content.rooms[session.state.room];
    const floor = room ? room.walkable.map((p) => walk.to(p)) : [];
    // A behind-the-bar server stands off the walkable floor, separated by the counter from floor walkers.
    const behindBar = Boolean(round.server && floor.length >= 3 && !insidePolygon(at(round), floor));
    if (!session.state.hidden) {
      const playerAt = walk.to(session.state.at);
      if (!behindBar || !insidePolygon(playerAt, floor)) {
        const velocity = session.state.walk ? (session.state.walk.velocity ?? playerVel) : { x: 0, y: 0 };
        others.push({ at: playerAt, velocity });
      }
    }
    for (const other of rounds.values()) {
      if (other === round || other.visitor?.phase === 'away' || other.throughUntil !== undefined) continue;
      // Servers approaching seated or bar-dining patrons must reach their tables without being repelled by them.
      if (round.server && (other.seat !== undefined || other.diningPlace !== undefined)) continue;
      if (other.patroller || other.visitor || other.server) {
        const otherPos = at(other);
        if (behindBar && insidePolygon(otherPos, floor)) continue;
        others.push({ at: otherPos, velocity: velocityOf(other) });
      }
    }
    return others;
  };
  const roundOf = (character: string) => [...rounds.values()].find((r) => r.character === character);

  const dealtWith = (round: Round): boolean => {
    const { state } = session;
    return (
      hovered === round.hotspot ||
      state.walk?.then?.hotspot === round.hotspot ||
      state.talking === round.character ||
      state.chat === round.character
    );
  };

  /** It stands idle where it is (subscribed before app/animation.ts, so a `talk` it is given wins). */
  const stop = (round: Round) => {
    if (!round.walking && !round.idleAt && !round.consuming) return;
    round.walking = false;
    round.idleAt = 0;
    round.nextBusy = 0;
    round.consuming = null;
    renderer.play(round.hotspot, 'idle');
  };

  /** Opens a customer's order and begins watching their table/bar place for eating/drinking clips (#582). */
  const startDining = (
    round: Round,
    place: PlaceId | undefined,
    orders: readonly ObjectId[] | undefined,
    consumeMs: number | undefined,
    clip: SeatedClip | undefined,
  ) => {
    if (!place || !orders || orders.length === 0) return;
    round.diningPlace = place;
    round.diningClip = clip;
    round.consuming = null;
    service = openCustomerOrder(service, round.hotspot, place, orders, consumeMs ?? DEFAULT_CONSUME_MS, clock);
  };

  /** Cancels any unserved orders for a customer who stands up or leaves (#582). */
  const stopDining = (round: Round) => {
    if (round.diningPlace === undefined && !Object.hasOwn(service.customers, round.hotspot)) return;
    service = cancelCustomerOrder(service, round.hotspot);
    round.diningPlace = undefined;
    round.diningClip = undefined;
    round.consuming = null;
  };

  /** Settles a customer onto their placement seat or leaning pose on arrival/entry, opening any order (#582). */
  const settleHome = (round: Round, alreadySeated = false) => {
    if (round.homeSeat !== undefined && round.seat !== round.homeSeat) {
      round.seat = round.homeSeat;
      if (!alreadySeated) renderer.sit?.(round.hotspot, round.homeSeat);
    } else if (round.homePose === 'lean' && round.seat === undefined) {
      if (round.homeFaces !== undefined && renderer.turnToward) renderer.turnToward(round.hotspot, round.homeFaces);
      renderer.play(round.hotspot, 'lean');
    }
    if (round.homeOrders && round.homeOrders.length > 0) {
      startDining(round, seatPlace(round.homeSeat, round.homePlace), round.homeOrders, round.homeConsumeMs, round.homeClip);
    }
  };

  /** Keeps each seated/leaning customer's eating/drinking clip in sync with the prop on their place (#582). */
  const syncDining = () => {
    for (const round of rounds.values()) {
      if (round.diningPlace === undefined) continue;
      if (round.visitor?.phase === 'away' || round.visitor?.phase === 'coming' || round.visitor?.phase === 'going') continue;
      if (clock < round.until || round.walking) continue;
      const standing = Object.hasOwn(props, round.diningPlace) ? props[round.diningPlace] : undefined;
      const wanted = standing && standing.state !== 'empty' ? consumeClip(standing.object, round.diningClip) : null;
      if (wanted === round.consuming) continue;
      round.consuming = wanted;
      if (wanted !== null) {
        renderer.play(round.hotspot, wanted);
      } else {
        renderer.play(round.hotspot, round.homePose === 'lean' && round.seat === undefined ? 'lean' : 'idle');
      }
    }
  };

  /** Applies presentation actions emitted by `stepServer` (#582). */
  const applyServiceActions = (round: Round, actions: readonly ServiceAction[]) => {
    for (const action of actions) {
      switch (action.type) {
        case 'hold':
          if (round.story) break;
          if (action.object === null) {
            putDown(round);
          } else {
            const model = session.content.objects[action.object]?.model;
            if (model) {
              round.holding = {
                object: action.object,
                model,
                ...(action.state !== undefined && { state: action.state }),
              };
              renderer.hold(round.hotspot, model, action.state);
            }
          }
          break;
        case 'face':
          if (action.customer !== undefined) {
            renderer.face(round.hotspot, action.customer);
          } else if (action.faces !== undefined && renderer.turnToward) {
            renderer.turnToward(round.hotspot, action.faces);
          } else if (action.place !== undefined && renderer.turnToward) {
            const pt = renderer.placePoint?.(action.place);
            if (pt) renderer.turnToward(round.hotspot, pt);
          }
          break;
        case 'clip':
          if (action.clip === 'give') {
            if (renderer.gesture) renderer.gesture(round.hotspot, 'give');
            else renderer.play(round.hotspot, 'give');
          } else {
            renderer.play(round.hotspot, action.clip);
          }
          break;
        case 'putDown': {
          const model = session.content.objects[action.object]?.model;
          if (!model) break;
          props = putProp(props, action.place, {
            object: action.object,
            model,
            state: action.state,
            becomes: action.becomes,
            afterMs: action.afterMs,
          });
          renderer.placeProp?.(action.place, model, action.state);
          break;
        }
        case 'pickUp': {
          const picked = takeProp(props, action.place);
          if (picked.taken) {
            props = picked.props;
            renderer.placeProp?.(action.place, null);
          }
          break;
        }
        case 'putAway':
          if (!round.story) putDown(round);
          break;
      }
    }
  };

  /** It puts away what its rounds gave it to carry, if anything. */
  const putDown = (round: Round) => {
    if (!round.holding) return;
    round.holding = null;
    renderer.hold(round.hotspot, null);
  };

  /**
   * Evaluates `room.props` (`presentWhen`, schema 1.56, #598): first matching entry per place
   * wins. Places whose active entry index did not change are left untouched so patrol actions
   * (`pickUp`/`putDown`/`propState`/`becomes`) are never clobbered.
   */
  const syncRoomProps = () => {
    if (!roomShown) return;
    const { content, state } = session;
    const list = content.rooms[state.room]?.props;
    if (!list || list.length === 0) return;
    const matched = new Map<PlaceId, number>();
    for (let i = 0; i < list.length; i++) {
      const prop = list[i]!;
      if (!matched.has(prop.at)) matched.set(prop.at, -1);
      if (matched.get(prop.at) === -1 && allHold(content, state, prop.presentWhen)) {
        matched.set(prop.at, i);
      }
    }
    for (const [place, idx] of matched) {
      if (roomPropActive.get(place) === idx) continue;
      roomPropActive.set(place, idx);
      if (idx === -1) {
        const taken = takeProp(props, place);
        if (taken.taken) {
          props = taken.props;
          renderer.placeProp?.(place, null);
        }
        continue;
      }
      const prop = list[idx]!;
      const model = content.objects[prop.object]?.model;
      if (!model) continue;
      props = putProp(props, prop.at, {
        object: prop.object,
        model,
        ...(prop.state !== undefined && { state: prop.state }),
        ...(prop.becomes !== undefined && prop.afterMs !== undefined && { becomes: prop.becomes, afterMs: prop.afterMs }),
      });
      renderer.placeProp?.(prop.at, model, prop.state);
    }
  };

  /**
   * At a point, it goes at `clip`: a once-clip every BUSY_EVERY_MS, standing idle in between; a
   * gesture every GESTURE_EVERY_MS with its upper body; a loop (`lean`, or seated `eat`/`drink`/`chat`/`laugh`)
   * once, kept until it walks on. Seated stops keep their seat's facing instead of turning away.
   */
  const busy = (round: Round, clip: PatrolClip, faces: Facing | undefined, seated = false) => {
    // Turned where the stop faces, or else to the back of the room, where the shelves are: away
    // from the camera (#493: it turns there). A seated character stays turned with its seat.
    const back = () => {
      if (seated) return;
      if (faces !== undefined && renderer.turnToward) renderer.turnToward(round.hotspot, faces);
      else renderer.turn?.(round.hotspot, Math.PI);
    };
    if (round.idleAt && clock >= round.idleAt) {
      round.idleAt = 0;
      renderer.play(round.hotspot, 'idle');
      // Standing idle between goes, it stays turned to the shelves, not to where it looks (`faces`).
      back();
    }
    if (clock >= round.nextBusy) {
      back();
      if (LOOPS.has(clip)) {
        // A loop: on at it while it stands or sits here; walking on plays `walk` over it.
        renderer.play(round.hotspot, clip);
        round.nextBusy = Infinity;
      } else if (GESTURE_CLIPS.has(clip)) {
        renderer.gesture?.(round.hotspot, clip);
        round.nextBusy = clock + GESTURE_EVERY_MS;
      } else {
        renderer.play(round.hotspot, clip);
        round.idleAt = clock + ONCE_MS;
        round.nextBusy = clock + BUSY_EVERY_MS;
      }
    }
  };

  session.subscribe((event: GameEvent) => {
    if (event.type === 'roomChanged') {
      rounds = new Map();
      props = emptyProps();
      service = emptyService();
      roomPropActive = new Map();
      hasConditionalProps = false;
      roomShown = false;
      lastPlayerM = null;
      playerVel = { x: 0, y: 0 };
      return;
    } else if (event.type === 'propStateChanged') {
      props = setPropState(props, event.at, event.state).props;
      renderer.setPropState?.(event.at, event.state);
    } else if (event.type === 'entityMoved') {
      // A cutscene moves it: where it goes is the story's, not its rounds' or table service's.
      const movedRound = rounds.get(event.hotspot);
      if (movedRound) stopDining(movedRound);
      service = removeServer(service, event.hotspot);
      rounds.delete(event.hotspot);
    } else if (event.type === 'said') {
      linesEnd = Math.max(linesEnd, clock) + speechMs(event.line);
      const round = event.by === 'player' ? undefined : roundOf(event.by);
      if (round) {
        round.until = Math.max(round.until, linesEnd + LINGER_MS);
        stop(round);
      }
    } else if (event.type === 'hushed') {
      linesEnd = clock;
    } else if (event.type === 'held') {
      // A cutscene's: what it carries is the story's now, not its rounds'.
      const round = rounds.get(event.who);
      if (round) {
        round.holding = null;
        round.story = event.model !== null;
      }
    }
    if (
      hasConditionalProps &&
      event.type !== 'moved' &&
      event.type !== 'arrived' &&
      event.type !== 'turned' &&
      event.type !== 'said' &&
      event.type !== 'hushed' &&
      event.type !== 'skipped' &&
      event.type !== 'selected' &&
      event.type !== 'propStateChanged' &&
      event.type !== 'entityMoved'
    ) {
      syncRoomProps();
    }
  });

  return {
    where(hotspot) {
      const round = rounds.get(hotspot);
      return round && (round.patroller || round.visitor || round.server) ? space().from(at(round)) : null;
    },
    walkers(except) {
      const walk = space();
      const out: Neighbor[] = [];
      for (const round of rounds.values()) {
        if (round.hotspot === except || round.visitor?.phase === 'away' || round.throughUntil !== undefined) continue;
        if (round.patroller || round.visitor || round.server) {
          const velocity = velocityOf(round);
          if (isMoving(velocity)) out.push({ at: walk.from(at(round)), velocity });
        }
      }
      return out;
    },
    moving() {
      const out = new Set<string>();
      for (const round of rounds.values()) {
        if (round.visitor?.phase === 'away') continue;
        if (dealtWith(round) || clock < round.until) continue;
        const onLeg =
          round.walking ||
          round.throughUntil !== undefined ||
          round.visitor?.phase === 'coming' ||
          round.visitor?.phase === 'going' ||
          (round.patroller !== null && round.patroller.pauseLeft <= 0);
        if (onLeg) out.add(round.hotspot);
      }
      return out;
    },
    hovered(hotspot) {
      hovered = hotspot;
    },
    shown() {
      rounds = new Map();
      props = emptyProps();
      service = emptyService();
      roomPropActive = new Map();
      roomShown = true;
      const { content, state } = session;
      const room = content.rooms[state.room];
      if (!room) return;
      hasConditionalProps = (room.props ?? []).some((prop) => prop.presentWhen !== undefined);
      syncRoomProps();
      const walk = walkSpace(room.units);
      const floor = room.walkable.map((p) => walk.to(p));
      // Their pace measured on the floor: m/s in a room in metres (#492), there round the bends and easing in and out (#494).
      const gait = { space: walk, pace: paceIn(room.units, 'npc'), ease: room.units === 'metres' };
      const placed = (id: string) => Object.hasOwn(state.placed, `${state.room}/${id}`);
      // What stands still, where it stands: the characters on their rounds, serving, and those coming and going, walk round it.
      const still = room.hotspots
        .filter((h) => 'entity' in h.target && !h.target.patrol && !h.target.visit && !h.target.serves && session.isPresent(h))
        .map((h) => {
          // A seated character's covers its knees and the seat's front too (#495).
          const target = h.target as { at: FloorPoint; pose?: string; seat?: string };
          const moved = state.placed[`${state.room}/${h.id}`];
          const seated = !moved && (isSeatedPose(target.pose) || target.seat !== undefined);
          return footprint(walk.to(moved ?? target.at), seated ? SEATED_FOOTPRINT : 1);
        });
      // Map each table/bar place to a customer's floor point as a fallback when a server gives a bare PlaceId.
      const customerAtByPlace = new Map<PlaceId, FloorPoint>();
      for (const h of room.hotspots) {
        if (!('entity' in h.target)) continue;
        const p = seatPlace(h.target.seat, h.target.place);
        if (p !== undefined && !customerAtByPlace.has(p)) customerAtByPlace.set(p, walk.to(h.target.at));
        for (const pt of h.target.patrol?.path ?? []) {
          const s = patrolStop(pt);
          const sp = seatPlace(s.seat, s.place);
          if (sp !== undefined && !customerAtByPlace.has(sp)) customerAtByPlace.set(sp, walk.to(s.at));
        }
      }
      const resolveServerStop = (
        idleAt: FloorPoint,
        onFloor: boolean,
        explicit: FloorPoint | undefined,
        place: PlaceId | undefined,
      ): FloorPoint => {
        if (explicit !== undefined) return walk.to(explicit);
        const fromRenderer = place !== undefined ? renderer.placePoint?.(place) : null;
        const raw = fromRenderer ? walk.to(fromRenderer) : place !== undefined ? customerAtByPlace.get(place) : undefined;
        if (!raw) return { ...idleAt };
        if (!onFloor) {
          // Behind-the-bar server: slide parallel to the bar at the server's depth without crossing onto the floor.
          return { x: raw.x, y: idleAt.y };
        }
        return floor.length >= 3 ? nearestFree(raw, floor, still) : raw;
      };
      const away: string[] = [];
      for (const h of room.hotspots) {
        if (!('entity' in h.target) || placed(h.id)) continue;
        if (!h.target.patrol && !h.target.visit && !h.target.serves && !h.target.orders) continue;
        if (!content.characters[h.target.entity]) continue;
        const { patrol, visit, serves } = h.target;
        const spot = walk.to(h.target.at);
        const stops = (patrol?.path ?? []).map(patrolStop);
        const start = patrol
          ? patroller(spot, { ...patrol, path: stops.map((stop) => walk.to(stop.at)) }, floor, still, gait)
          : null;
        // In and out by a door of the room (schema 1.40), from its front; else by its `from`.
        const door = visit?.via !== undefined ? room.hotspots.find((d) => d.id === visit.via && d.door) : undefined;
        const from = door?.walkTo ?? visit?.from;
        const comes = visit && from ? visitor(spot, walk.to(from), visit, random(), floor, still, gait) : null;
        if (comes?.phase === 'away') away.push(h.id);
        if (serves) {
          const onFloor = floor.length >= 3 && insidePolygon(spot, floor);
          const fromPlace = servicePointPlace(serves.from);
          const fromAt = resolveServerStop(spot, onFloor, servicePointAt(serves.from), fromPlace);
          const fromFaces = servicePointFaces(serves.from);
          const backDef = serves.back ?? serves.from;
          const backPlace = servicePointPlace(backDef);
          const backAt = resolveServerStop(spot, onFloor, servicePointAt(backDef), backPlace);
          const backFaces = servicePointFaces(backDef);
          const tables: PlaceId[] = [];
          const tableAt: Record<PlaceId, FloorPoint> = {};
          const tableFaces: Record<PlaceId, Facing> = {};
          for (const entry of serves.tables) {
            const p = serviceTablePlace(entry);
            tables.push(p);
            tableAt[p] = resolveServerStop(spot, onFloor, serviceTableAt(entry), p);
            const f = serviceTableFaces(entry);
            if (f !== undefined) tableFaces[p] = f;
          }
          const capacity = serves.capacity ?? (serves.tray !== undefined ? DEFAULT_TRAY_CAPACITY : 1);
          service = addServer(service, {
            id: h.id,
            idleAt: spot,
            ...(h.target.faces !== undefined && { idleFaces: h.target.faces }),
            fromAt,
            ...(fromPlace !== undefined && { fromPlace }),
            ...(fromFaces !== undefined && { fromFaces }),
            backAt,
            ...(backPlace !== undefined && { backPlace }),
            ...(backFaces !== undefined && { backFaces }),
            tables,
            tableAt,
            tableFaces,
            ...(serves.tray !== undefined && { tray: serves.tray }),
            capacity,
            floor,
            obstacles: still,
            gait,
          });
        }
        const round: Round = {
          hotspot: h.id,
          character: h.target.entity,
          patroller: start,
          start,
          ...(serves !== undefined && { server: true }),
          spot,
          visitor: comes,
          ...(h.target.seat !== undefined && { homeSeat: h.target.seat }),
          ...(h.target.pose !== undefined && { homePose: h.target.pose }),
          ...(h.target.faces !== undefined && { homeFaces: h.target.faces }),
          ...(h.target.clip !== undefined && { homeClip: h.target.clip }),
          ...(h.target.place !== undefined && { homePlace: h.target.place }),
          ...(h.target.orders !== undefined && { homeOrders: h.target.orders }),
          ...(h.target.consumeMs !== undefined && { homeConsumeMs: h.target.consumeMs }),
          ...(door !== undefined && { door: door.id }),
          walking: false,
          until: 0,
          points: [
            { clip: patrol?.clip, hold: undefined },
            ...stops.map((stop) => {
              const held = heldOf(stop);
              const heldModel = held !== undefined ? content.objects[held.object]?.model : undefined;
              return {
                clip: stop.clip ?? patrol?.clip,
                hold: stop.putAway
                  ? null
                  : held !== undefined && heldModel !== undefined
                    ? { object: held.object, model: heldModel, ...(held.state !== undefined && { state: held.state }) }
                    : undefined,
                ...(stop.putDown !== undefined && { putDown: stop.putDown }),
                ...(stop.pickUp !== undefined && { pickUp: stop.pickUp }),
                ...(stop.propState !== undefined && { propState: stop.propState }),
                ...(stop.faces !== undefined && { faces: stop.faces }),
                ...(stop.seat !== undefined && { seat: stop.seat }),
                ...(stop.place !== undefined && { place: stop.place }),
                ...(stop.orders !== undefined && { orders: stop.orders }),
                ...(stop.consumeMs !== undefined && { consumeMs: stop.consumeMs }),
              };
            }),
          ],
          holding: null,
          story: false,
          nextBusy: 0,
          idleAt: 0,
          turned: false,
        };
        rounds.set(h.id, round);
        // Visiting customer starting `here`, or stationary customer with orders: settle and open order immediately.
        if (comes?.phase === 'here') {
          settleHome(round, false);
        } else if (!comes && !patrol && !serves && h.target.orders) {
          settleHome(round, h.target.seat !== undefined);
        }
      }
      // Drawn before its first frame: those away are gone from the room before it is seen.
      for (const id of away) session.dispatch({ type: 'visit', hotspot: id, here: false });
    },
    frame(dtMs) {
      clock += dtMs;
      if (hasConditionalProps) syncRoomProps();
      const propStep = stepProps(props, dtMs, (place, state) => renderer.propStates?.(place)?.includes(state) ?? false);
      props = propStep.props;
      for (const change of propStep.changes) renderer.setPropState?.(change.at, change.state);
      service = advanceCustomerOrders(service, props, clock);
      if (rounds.size === 0) return;
      const walk = space();
      const nowPlayerM = ground().from(walk.to(session.state.at));
      if (lastPlayerM && dtMs > 0) {
        const dt = dtMs / 1000;
        playerVel = { x: (nowPlayerM.x - lastPlayerM.x) / dt, y: (nowPlayerM.y - lastPlayerM.y) / dt };
      } else {
        playerVel = { x: 0, y: 0 };
      }
      lastPlayerM = nowPlayerM;
      for (const round of [...rounds.values()]) {
        if (round.visitor?.phase === 'away') {
          round.visitor = visitStep(round.visitor, dtMs);
          if (round.visitor.phase !== 'coming') continue;
          // In at its door, walking to where it stands: through a door of the scene first, as it opens.
          const door = walk.from(round.visitor.door);
          if (round.door !== undefined && renderer.through) {
            renderer.through(round.hotspot, round.door, 'in', [door], DOOR_MS);
            round.throughUntil = clock + DOOR_MS;
          } else renderer.moveEntity(round.hotspot, door, door, 0);
          session.dispatch({ type: 'visit', hotspot: round.hotspot, here: true });
          round.walking = true;
          renderer.play(round.hotspot, 'walk');
          continue;
        }
        // Coming through its door, it walks on once it is through.
        if (round.throughUntil !== undefined) {
          if (clock < round.throughUntil) continue;
          round.throughUntil = undefined;
        }
        if (dealtWith(round)) round.until = Math.max(round.until, clock + LINGER_MS);
        if (clock < round.until) {
          stop(round);
          renderer.face(round.hotspot, 'player');
          round.turned = true;
          continue;
        }
        if (round.turned) {
          // The player is done with it: idle, it turns back to where it looks (its `faces`), and resumes any stop loop.
          round.turned = false;
          round.nextBusy = 0;
          if (!round.walking) renderer.play(round.hotspot, 'idle');
        }
        if (round.visitor) {
          const phase = round.visitor.phase;
          if (phase === 'here') {
            const next = visitStep(round.visitor, dtMs);
            if (next.phase === 'here') {
              round.visitor = next;
            } else {
              // Its stay is over: cancel any open orders, up off its seat first, and walk out.
              stopDining(round);
              if (round.seat !== undefined) {
                round.seat = undefined;
                renderer.sit?.(round.hotspot, null);
              }
              round.visitor = leave(next, at(round));
              round.walking = true;
              round.idleAt = 0;
              renderer.play(round.hotspot, 'walk');
              continue;
            }
          } else {
            const from = round.visitor.at;
            if (!round.walking) {
              round.walking = true;
              renderer.play(round.hotspot, 'walk');
            }
            round.visitor = visitStep(round.visitor, dtMs, othersThan(round));
            const to = round.visitor.at;
            // Waiting for someone in its way (#495), it stands; on its way again, it walks.
            const waiting = (round.visitor.waited ?? 0) > 0 && from.x === to.x && from.y === to.y;
            if (waiting !== Boolean(round.waiting)) {
              round.waiting = waiting;
              renderer.play(round.hotspot, waiting ? 'idle' : 'walk');
            }
            if (from.x !== to.x || from.y !== to.y) renderer.moveEntity(round.hotspot, walk.from(from), walk.from(to), 0);
            if (round.visitor.phase !== 'coming' && round.visitor.phase !== 'going') round.waiting = false;
            if (round.visitor.phase === 'here') {
              // In: it stands where it stands, setting off on its rounds from there (or sitting and ordering).
              round.patroller = round.start;
              round.walking = false;
              round.nextBusy = 0;
              renderer.play(round.hotspot, 'idle');
              if (!round.patroller) settleHome(round, false);
            } else if (round.visitor.phase === 'away') {
              // Out of the room: it comes again from the start of its rounds, empty-handed; out
              // through a door of the scene, as it opens, it is out of sight once through.
              stopDining(round);
              putDown(round);
              round.walking = false;
              renderer.play(round.hotspot, 'idle');
              if (round.door !== undefined) renderer.through?.(round.hotspot, round.door, 'out', [], DOOR_MS);
              session.dispatch({ type: 'visit', hotspot: round.hotspot, here: false });
            }
            continue;
          }
        }
        if (round.server) {
          const prevAt = service.servers[round.hotspot]?.at ?? round.spot;
          const step = stepServer(service, round.hotspot, dtMs, props, othersThan(round));
          service = step.state;
          const nextAt = service.servers[round.hotspot]?.at ?? prevAt;
          if (prevAt.x !== nextAt.x || prevAt.y !== nextAt.y) {
            renderer.moveEntity(round.hotspot, walk.from(prevAt), walk.from(nextAt), 0);
          }
          round.waiting = step.waiting;
          if (step.walking !== round.walking) {
            round.walking = step.walking;
            round.idleAt = 0;
            round.nextBusy = 0;
            renderer.play(round.hotspot, step.walking ? 'walk' : 'idle');
          }
          applyServiceActions(round, step.actions);
          continue;
        }
        if (!round.patroller) continue;
        if (round.upAt !== undefined && clock < round.upAt) continue;
        round.upAt = undefined;
        const step = patrolStep(round.patroller, dtMs, othersThan(round));
        if (step.walking && round.diningPlace !== undefined) {
          // Walking on from a dining stop: cancel any unserved order before leaving.
          stopDining(round);
        }
        if (step.walking && round.seat !== undefined) {
          // Walking on from a seat: it stands up first, and sets off once it is up.
          round.seat = undefined;
          round.upAt = clock + STAND_MS;
          renderer.sit?.(round.hotspot, null);
          continue;
        }
        const from = round.patroller.at;
        round.patroller = step.patroller;
        const to = step.patroller.at;
        if (from.x !== to.x || from.y !== to.y) renderer.moveEntity(round.hotspot, walk.from(from), walk.from(to), 0);
        if (step.walking !== round.walking) {
          round.walking = step.walking;
          round.idleAt = 0;
          round.nextBusy = 0;
          renderer.play(round.hotspot, step.walking ? 'walk' : 'idle');
        }
        for (const point of step.arrived) {
          const stop = round.points[point];
          if (!stop) continue;
          if (stop.hold === null) putDown(round);
          else if (stop.hold !== undefined && !round.story) {
            round.holding = {
              object: stop.hold.object,
              model: stop.hold.model,
              ...(stop.hold.state !== undefined && { state: stop.hold.state }),
            };
            renderer.hold(round.hotspot, stop.hold.model, stop.hold.state);
          } else if (stop.pickUp !== undefined && !round.story) {
            const picked = takeProp(props, stop.pickUp);
            if (picked.taken) {
              props = picked.props;
              renderer.placeProp?.(stop.pickUp, null);
              round.holding = {
                object: picked.taken.object,
                model: picked.taken.model,
                ...(picked.taken.state !== undefined && { state: picked.taken.state }),
              };
              renderer.hold(round.hotspot, picked.taken.model, picked.taken.state);
            }
          } else if (stop.putDown !== undefined && !round.story && round.holding) {
            const placedModel = session.content.objects[stop.putDown.object]?.model;
            if (placedModel) {
              const state =
                stop.putDown.state ?? (stop.putDown.object === round.holding.object ? round.holding.state : undefined);
              props = putProp(props, stop.putDown.at, {
                object: stop.putDown.object,
                model: placedModel,
                ...(state !== undefined && { state }),
                ...(stop.putDown.becomes !== undefined &&
                  stop.putDown.afterMs !== undefined && {
                    becomes: stop.putDown.becomes,
                    afterMs: stop.putDown.afterMs,
                  }),
              });
              round.holding = null;
              renderer.hold(round.hotspot, null);
              renderer.placeProp?.(stop.putDown.at, placedModel, state);
            }
          }
          if (stop.propState !== undefined) {
            const updated = setPropState(props, stop.propState.at, stop.propState.state);
            props = updated.props;
            if (updated.changed) renderer.setPropState?.(stop.propState.at, stop.propState.state);
          }
        }
        const point = round.points[step.patroller.point];
        if (!round.walking && !step.waiting && point?.seat !== undefined && round.seat !== point.seat) {
          // At a seat: it sits down there until it walks on, optionally playing a seated clip (`eat`/`drink`/`chat`/`laugh`) or opening an order (#582).
          round.seat = point.seat;
          renderer.sit?.(round.hotspot, point.seat);
          if (point.orders && point.orders.length > 0) {
            const explicitClip = point.clip && (SEATED_CLIPS as readonly string[]).includes(point.clip) ? (point.clip as SeatedClip) : undefined;
            startDining(round, seatPlace(point.seat, point.place), point.orders, point.consumeMs, explicitClip);
          } else if (point.clip) {
            busy(round, point.clip, point.faces, true);
          }
        } else if (!round.walking && !step.waiting && point?.orders && point.orders.length > 0 && round.diningPlace === undefined) {
          const explicitClip = point.clip && (SEATED_CLIPS as readonly string[]).includes(point.clip) ? (point.clip as SeatedClip) : undefined;
          startDining(round, seatPlace(point.seat, point.place), point.orders, point.consumeMs, explicitClip);
          if (point.clip === 'lean') busy(round, point.clip, point.faces, false);
        } else if (!round.walking && !step.waiting && point?.clip && round.diningPlace === undefined) {
          busy(round, point.clip, point.faces, round.seat !== undefined);
        }
      }
      syncDining();
    },
  };
}
