import {
  addServer,
  advanceCustomerOrders,
  allHold,
  arrivePatrolStop,
  cancelCustomerOrder,
  claimGroupSeats,
  claimSeat,
  consumeClip,
  createGroupChat,
  createQueueWalker,
  DEFAULT_CONSUME_MS,
  DEFAULT_TRAY_CAPACITY,
  DOOR_MS,
  emptyProps,
  emptyQueues,
  emptySeatClaims,
  emptyService,
  errandSeed,
  type Facing,
  type FloorPoint,
  footprint,
  type Gait,
  type GameEvent,
  GESTURES,
  type GroupVisit,
  halfTurnYaw,
  heldOf,
  insideObstacle,
  insidePolygon,
  isFollowing,
  isMoving,
  isSeatedPose,
  isVisitingHotspot,
  joinQueue,
  KEEP_APART_M,
  leave,
  leaveQueue,
  type ModelId,
  nearestFree,
  type Neighbor,
  nextHeldState,
  nextPatrolStop,
  type ObjectId,
  openCustomerOrder,
  optimizeMeetingPair,
  paceIn,
  pathFrom,
  type Patrol,
  type PatrolClip,
  type Patroller,
  patroller,
  patrolStep,
  onRounds,
  placedAt,
  type PlaceId,
  type Pose,
  type PropState,
  type PropStateChange,
  type Condition,
  type PropTable,
  putProp,
  type QueueConfig,
  queueDefOf,
  queueIndex,
  queueSlotPoint,
  type QueueTable,
  type QueueWalker,
  releaseSeats,
  removeServer,
  resolvePatrolPath,
  routineAt,
  type Room,
  type RoomProp,
  sampleRailStops,
  SEATED_CLIPS,
  type SeatedClip,
  SEATED_FOOTPRINT,
  type SeatClaims,
  type SeatId,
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
  setQueuePaused,
  speechMs,
  stepGroupVisit,
  stepProps,
  stepQueueWalker,
  stepServer,
  type StopCounterpart,
  suspendServer,
  syncServerAt,
  takeProp,
  unblockQueues,
  usesHands,
  VISIT_AWAY_MS,
  VISIT_STAY_MS,
  visitGroupLeader,
  visitGroupMembers,
  type VisitPhase,
  type Visitor,
  visitor,
  visitStep,
  walkPath,
  walkSpace,
} from '../domain';
import { CHAT_DISTANCE } from '../rules';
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

/** Minimum continuous micro-wait (ms) before dropping a walking clip to `idle`, preventing walk/idle strobing. */
const WAIT_IDLE_MS = 180;

/**
 * How long a character on its rounds stands before it first sets off when the player walks into
 * the room, at most, staggered per character so they don't all leave at once: a whole pause there
 * read as everyone standing still.
 */
export const ENTRY_STAGGER_MS = [300, 700, 1100, 1500] as const;

/** The characters of the room on their rounds (scenes spec, "Characters walk their rounds"). */
export interface Patrols {
  /** Where the character of `hotspot` is now on its rounds, in the room's units; null if it is on none. */
  where(hotspot: string): FloorPoint | null;
  /**
   * Resolves where the character of `hotspot` will meet the player when activated (room units):
   * where it stands now when unobstructed, or a nearby clear spot along its bar/floor when
   * bystanders block every sightline (setting its meeting walk in motion). Null if not movable.
   */
  meet(hotspot: string): FloorPoint | null;
  /** Live positions (room units) of all other present moving characters in the room, omitting `except`. */
  bystanders(except?: string): FloorPoint[];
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
  /**
   * Characters talk to each other (app/chatter.ts): each hotspot of `toward` stays where it is,
   * turned to the one it names, until they are done (null).
   */
  chatting(toward: ReadonlyMap<string, string> | null): void;
  /** Walks the rounds on by `dtMs`, or stops the characters the player is dealing with. */
  frame(dtMs: number): void;
  /**
   * What the character of `hotspot` is at on its rounds now, for noticing the player (#731): on its
   * way (`walking`: walking, coming, going, through its door or standing up), at a clip that keeps
   * its hands busy (`hands`), or standing idle with nothing at all to do (`idle`: no rounds to walk,
   * no table to serve, no seat, pose or group, in the room). Null for a character with no rounds.
   */
  activity?(hotspot: string): { walking: boolean; hands: boolean; idle: boolean } | null;
  /**
   * Current dining state of a seated/leaning customer with `orders`, for table chatter (#731):
   * `active` is true while the hotspot has an active dining place (ordered/waiting/eating/drinking),
   * and `clip` is the consume clip (`'eat'` or `'drink'`) when a non-empty dish/drink is in front
   * of it, else null. Null if the hotspot is not a tracked dining customer.
   */
  diningState?(hotspot: string): { active: boolean; clip: SeatedClip | null } | null;
}

interface StopAction {
  clip: PatrolClip | undefined;
  hold: { object: ObjectId; model: ModelId; state?: PropState } | null | undefined;
  heldState?: PropState | 'next';
  putDown?: RoomProp;
  pickUp?: PlaceId;
  propState?: PropStateChange;
  faces?: Facing;
  seat?: SeatId;
  seats?: readonly SeatId[];
  place?: PlaceId;
  orders?: readonly ObjectId[];
  consumeMs?: number;
  queue?: true | QueueConfig;
  counterpart?: StopCounterpart;
  walkAt?: FloorPoint;
}

interface ActiveQueueMembership {
  key: string;
  stopPoint: number;
  front: FloorPoint;
  slot: number;
  slotAt: FloorPoint;
  walker: QueueWalker | null;
  serving: boolean;
}

interface ActiveGroup {
  leader: string;
  members: string[];
  /** Where the group is in its visits (domain/group.ts `stepGroupVisit`). */
  visit: GroupVisit;
  claimedSeats: Record<string, SeatId>;
}

interface Round {
  hotspot: string;
  /** Coming or going, whether it stands waiting for someone in its way (#495). */
  waiting?: boolean;
  /** Clock time when the current micro-wait began, to debounce walk->idle animation strobing. */
  waitSince?: number | undefined;
  character: string;
  /** Authored patrol definition (re-resolved per visit for `{ pick, from }` pools and `once` errands, #583). */
  patrolDef?: Patrol;
  /** Whether this character runs a one-shot errand (`patrol.once: true`, #583). */
  errand?: boolean;
  /** Incremented each time a visitor starts a new visit, for deterministic per-visit seeding. */
  visitIndex: number;
  /** Its rounds, if it has a patrol: walked while it is in the room. */
  patroller: Patroller | null;
  /** Its rounds as it sets off on them from where it stands, each time it comes in. */
  start: Patroller | null;
  /** Whether this character is a table/bar server (`serves`, schema 1.59, #582). */
  server?: boolean;
  /** Authored/resolved server stops in room units, for sampling clear behind-the-bar meeting spots. */
  serviceStops?: readonly FloorPoint[];
  /** Temporary meeting destination (walk space) when stepping out from behind bystanders to talk. */
  meetingAt?: FloorPoint | undefined;
  /** Remaining waypoints (walk space) to `meetingAt`. */
  meetingRoute?: FloorPoint[] | undefined;
  /** Leader hotspot id if this character belongs to a `visit.with` group (#583). */
  groupLeader?: string;
  /** Where it stands while it is in the room, in the walk space. */
  spot: FloorPoint;
  /** Its comings and goings, if it has a visit (or follows its group leader's visit). */
  visitor: Visitor | null;
  /** Placement-level seat/seats/pose/orders for a visiting or stationary customer (#582, #583). */
  homeSeat?: SeatId;
  homeSeats?: readonly SeatId[];
  /** Dynamically claimed seat for the current visit/stop, if any (#583). */
  claimedSeat?: SeatId | undefined;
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
   * and what prop/queue action it performs arriving there.
   */
  points: readonly StopAction[];
  /** Active queue membership when approaching or waiting at a queued stop (#583). */
  queue?: ActiveQueueMembership | undefined;
  /** The seat it sits on at the stop it stands at, if any (schema 1.39). */
  seat?: string | undefined;
  /** Standing up from its seat, the clock time it is up and walks on. */
  upAt?: number | undefined;
  /** What its rounds gave it to carry (from `hold` or `pickUp`), if anything. */
  holding: { object: ObjectId; model: ModelId; state?: PropState } | null;
  /** Whether it holds something a cutscene gave it, which its rounds leave in its hands. */
  story: boolean;
  /** Its hotspot's `presentWhen`: while the story keeps it out of the room, it neither orders nor serves. */
  presentWhen?: readonly Condition[] | undefined;
  /** Room id this routine hotspot belongs to (present only while its routine puts its character here). */
  routine?: string | undefined;
  /** Kept out of the room by its `presentWhen` or `routine`: nothing it does shows, nor does it block live walkers. */
  offstage?: boolean;
  /** When it next goes at its clip, standing at a point; 0 to go at once. */
  nextBusy: number;
  /** When its clip is over and it stands idle again; 0 while it is not at it. */
  idleAt: number;
  /** Until when its stop's clip keeps its hands (and eyes) busy (#731): a once-clip's end, Infinity for a loop till it walks on or stops for the player; 0 while none does. */
  handsUntil?: number;
  /** Whether it is turned to the player, who dealt with it: it turns back to where it looks once they are done. */
  turned: boolean;
  /**
   * Whether a cutscene's `face` turned it away from the player (to a point or the camera): it
   * keeps looking there, not at him, until the cutscene and its lines are over, as when someone
   * distracts it while the player picks its pocket.
   */
  lookedAway?: boolean;
}

/**
 * Walks the room's characters round their patrols, errands, queues, table service, and group
 * visits in the renderer (`moveEntity` one frame at a time, `walk` and `idle` clips, and at each
 * point its stop's or patrol's `clip`), in the room's walk space (domain/walkspace.ts), round the
 * floor's dents and the footprints of what stands still.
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
    | 'seatPoint'
    | 'heldStates'
  > &
    Partial<Pick<Renderer, 'setFacing'>>,
  random: () => number = () => Math.random(),
  /** The hotspot of the character the player has lines with now (app/framing.ts): it stays turned to him until they are over. */
  partner: () => string | null = () => null,
): Patrols {
  let rounds = new Map<string, Round>();
  let groups = new Map<string, ActiveGroup>();
  let props: PropTable = emptyProps();
  let service: ServiceState = emptyService();
  let queues: QueueTable = emptyQueues();
  let seatClaims: SeatClaims = emptySeatClaims();
  let roomFloor: FloorPoint[] = [];
  let roomStill: FloorPoint[][] = [];
  let roomGait: Gait | null = null;
  /** For each place in the current room's `room.props`, the index of the active entry (-1 if none holds). */
  let roomPropActive = new Map<PlaceId, number>();
  /** Whether the current room has any `room.props` with `presentWhen` conditions. */
  let hasConditionalProps = false;
  let roomShown = false;
  let clock = 0;
  let hovered: string | null = null;
  /** The hotspots whose characters talk to each other now, each with whom it faces (`chatting`). */
  let chatting: ReadonlyMap<string, string> = new Map();
  /** Patrolling/serving characters who chimed in during the active chat; held still until it ends. */
  const chatGuests = new Set<string>();
  /** When the lines up now are over, as lines are up one after another. */
  let linesEnd = 0;
  /** The player's previous position (ground metres) and velocity (m/s), for predictive steering. */
  let lastPlayerM: FloorPoint | null = null;
  let playerVel: FloorPoint = { x: 0, y: 0 };

  const space = () => walkSpace(session.content.rooms[session.state.room]!.units);
  const ground = () => walkSpace('metres');
  const baseSeed = () => ((session.state.weekSeed ?? 0) ^ Math.imul(session.state.day ?? 0, 0x9e3779b1)) >>> 0;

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
        others.push({ at: playerAt, velocity, rightOfWay: 'theirs' });
      }
    }
    for (const other of rounds.values()) {
      if (other === round || other.offstage || other.visitor?.phase === 'away' || other.throughUntil !== undefined) continue;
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
  /** The footprints of what stands still in the room, in its walk space: also a character a `move` took off its rounds, where it was left. */
  const standing = (room: Room): FloorPoint[][] => {
    const { state } = session;
    const walk = walkSpace(room.units);
    return room.hotspots
      .filter((h) => 'entity' in h.target && !onRounds(state, state.room, h) && !isVisitingHotspot(room, h) && !h.target.serves && !isFollowing(session.content, state, h.id) && session.isPresent(h))
      .map((h) => {
        const target = h.target as { at: FloorPoint; pose?: string; seat?: string };
        const moved = state.placed[`${state.room}/${h.id}`];
        const seated = !moved && (isSeatedPose(target.pose) || target.seat !== undefined);
        return footprint(walk.to(moved ?? target.at), seated ? SEATED_FOOTPRINT : 1);
      });
  };
  const roundOf = (character: string) => [...rounds.values()].find((r) => r.character === character);

  const dealtWith = (round: Round): boolean => {
    const { state } = session;
    return (
      round.lookedAway === true ||
      hovered === round.hotspot ||
      partner() === round.hotspot ||
      state.walk?.then?.hotspot === round.hotspot ||
      state.talking === round.character ||
      state.chat === round.character ||
      chatGuests.has(round.hotspot)
    );
  };

  /** Whether it stays where it is: the player deals with it, or did until just now, or it talks with another. */
  const kept = (round: Round): boolean => dealtWith(round) || clock < round.until || chatting.has(round.hotspot);

  /**
   * It turns to the player who deals with it: not while a cutscene has it looking away, nor while
   * he is about to pick its pocket (rules `stealsFrom`), which it doesn't notice.
   */
  const turnToPlayer = (round: Round) => {
    if (round.lookedAway) {
      if (session.state.cue !== null || clock < linesEnd) return;
      // The cutscene is over: back to where it looked before, and on with its rounds.
      round.lookedAway = false;
      round.until = Math.min(round.until, clock);
      renderer.setFacing?.(round.hotspot, round.homeFaces ?? null);
      return;
    }
    const { state } = session;
    if (state.talking !== round.character && state.chat !== round.character && session.stealsFrom(round.hotspot)) return;
    renderer.face(round.hotspot, 'player');
    round.turned = true;
  };

  /** It stands idle where it is (subscribed before app/animation.ts, so a `talk` it is given wins). */
  const stop = (round: Round) => {
    if (!round.walking && !round.idleAt && !round.consuming) return;
    round.walking = false;
    round.idleAt = 0;
    round.nextBusy = 0;
    round.consuming = null;
    round.handsUntil = 0;
    renderer.play(round.hotspot, 'idle');
  };

  /**
   * Walks a character smoothly to its chosen clear meeting spot (`round.meetingAt`) while the
   * player is walking up or talking to it. Returns true while still in motion.
   */
  const stepMeeting = (round: Round, dtMs: number): boolean => {
    if (!round.meetingAt) return false;
    const room = session.content.rooms[session.state.room];
    if (!room) {
      round.meetingAt = undefined;
      round.meetingRoute = undefined;
      return false;
    }
    const walk = space();
    const speed = paceIn(room.units, 'npc');
    const route = round.meetingRoute && round.meetingRoute.length > 0 ? [...round.meetingRoute] : [round.meetingAt];
    let curRoom = walk.from(at(round));
    let budget = speed * (dtMs / 1000);
    while (budget > 0 && route.length > 0) {
      const wpRoom = walk.from(route[0]!);
      const d = Math.hypot(wpRoom.x - curRoom.x, wpRoom.y - curRoom.y);
      if (d <= budget + 1e-4) {
        curRoom = wpRoom;
        budget -= d;
        route.shift();
      } else {
        curRoom = {
          x: curRoom.x + ((wpRoom.x - curRoom.x) / d) * budget,
          y: curRoom.y + ((wpRoom.y - curRoom.y) / d) * budget,
        };
        budget = 0;
      }
    }
    const nextWalk = walk.to(curRoom);
    if (round.server) service = syncServerAt(service, round.hotspot, nextWalk);
    if (round.patroller) {
      round.patroller = { ...round.patroller, at: nextWalk, speed: 0, velocity: { x: 0, y: 0 } };
    }
    if (round.visitor) {
      round.visitor = { ...round.visitor, at: nextWalk, route: [] };
    }
    const nextTarget = walk.from(route[0] ?? round.meetingAt);
    renderer.moveEntity(round.hotspot, curRoom, nextTarget, speed);
    if (route.length === 0) {
      round.meetingAt = undefined;
      round.meetingRoute = undefined;
      stop(round);
      turnToPlayer(round);
      return false;
    }
    round.meetingRoute = route;
    if (!round.walking) {
      round.walking = true;
      round.idleAt = 0;
      round.consuming = null;
      round.handsUntil = 0;
      renderer.play(round.hotspot, 'walk');
    }
    return true;
  };

  /** Resolves a patrol (including `{ pick, from }` pools) into concrete stops and a `Patroller`. */
  const buildPatrol = (
    patrolDef: Patrol,
    character: string,
    fromAt: FloorPoint,
    visitIndex: number,
    startPaused?: boolean,
  ): { patroller: Patroller; points: StopAction[] } => {
    const walk = space();
    const gait = roomGait ?? { space: walk, pace: paceIn(session.content.rooms[session.state.room]!.units, 'npc'), ease: false };
    const seed = errandSeed(baseSeed(), character, visitIndex, clock);
    const resolved = resolvePatrolPath(patrolDef.path, seed);
    const walkStops = resolved.map((s) => ({ ...s, at: walk.to(s.at) }));
    const built = patroller(
      fromAt,
      { ...patrolDef, path: walkStops },
      roomFloor,
      roomStill,
      gait,
      {
        once: Boolean(patrolDef.once),
        stopPauses: [undefined, ...resolved.map((s) => s.pauseMs)],
        ...(startPaused !== undefined && { startPaused }),
      },
    );
    const points: StopAction[] = [
      { clip: patrolDef.clip, hold: undefined },
      ...resolved.map((stop, idx): StopAction => {
        const held = heldOf(stop);
        const heldModel = held !== undefined ? session.content.objects[held.object]?.model : undefined;
        return {
          clip: stop.clip ?? patrolDef.clip,
          hold: stop.putAway
            ? null
            : held !== undefined && heldModel !== undefined
              ? { object: held.object, model: heldModel, ...(held.state !== undefined && { state: held.state }) }
              : undefined,
          ...(stop.heldState !== undefined && { heldState: stop.heldState }),
          ...(stop.putDown !== undefined && { putDown: stop.putDown }),
          ...(stop.pickUp !== undefined && { pickUp: stop.pickUp }),
          ...(stop.propState !== undefined && { propState: stop.propState }),
          ...(stop.faces !== undefined && { faces: stop.faces }),
          ...(stop.seat !== undefined && { seat: stop.seat }),
          ...(stop.seats !== undefined && { seats: stop.seats }),
          ...(stop.place !== undefined && { place: stop.place }),
          ...(stop.orders !== undefined && { orders: stop.orders }),
          ...(stop.consumeMs !== undefined && { consumeMs: stop.consumeMs }),
          ...(stop.queue !== undefined && { queue: stop.queue }),
          ...(stop.counterpart !== undefined && { counterpart: stop.counterpart }),
          walkAt: walkStops[idx]!.at,
        };
      }),
    ];
    return { patroller: built, points };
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

  /** Whether its hotspot's `presentWhen` or `routine` keeps it out of the room just now (a visit's comings and goings aside). */
  const offstage = (round: Round): boolean => {
    if (round.presentWhen !== undefined && !allHold(session.content, session.state, round.presentWhen)) return true;
    if (round.routine !== undefined) {
      const now = routineAt(session.content, session.state, round.character);
      if (!now || now.room !== round.routine) return true;
    }
    return false;
  };

  /** Cancels any unserved orders for a customer who stands up or leaves (#582). */
  const stopDining = (round: Round) => {
    if (round.diningPlace === undefined && !Object.hasOwn(service.customers, round.hotspot)) return;
    service = cancelCustomerOrder(service, round.hotspot);
    round.diningPlace = undefined;
    round.diningClip = undefined;
    round.consuming = null;
  };

  /** Resolves a seat's walk-space floor point, falling back to `fallback`. */
  const seatWalkPoint = (seat: SeatId, fallback: FloorPoint): FloorPoint => {
    const pt = renderer.seatPoint?.(seat);
    return pt ? space().to(pt) : fallback;
  };

  /** Settles a customer onto their placement/claimed seat or leaning pose on arrival/entry, opening any order (#582, #583). */
  const settleHome = (round: Round, alreadySeated = false) => {
    let targetSeat = round.claimedSeat ?? round.homeSeat;
    if (targetSeat === undefined && round.homeSeats && round.homeSeats.length > 0) {
      const claimed = claimSeat(seatClaims, round.homeSeats, round.hotspot, errandSeed(baseSeed(), round.character, round.visitIndex, clock));
      seatClaims = claimed.claims;
      if (claimed.seat !== null) {
        round.claimedSeat = claimed.seat;
        targetSeat = claimed.seat;
      }
    }
    if (targetSeat !== undefined && round.seat !== targetSeat) {
      round.seat = targetSeat;
      if (!alreadySeated) renderer.sit?.(round.hotspot, targetSeat);
    } else if (round.homePose === 'lean' && round.seat === undefined) {
      if (round.homeFaces !== undefined && renderer.turnToward) renderer.turnToward(round.hotspot, round.homeFaces);
      renderer.play(round.hotspot, 'lean');
    }
    if (round.homeOrders && round.homeOrders.length > 0) {
      startDining(round, seatPlace(targetSeat, round.homePlace), round.homeOrders, round.homeConsumeMs, round.homeClip);
    }
  };

  /** Keeps each seated/leaning customer's eating/drinking clip in sync with the prop on their place (#582). */
  const syncDining = () => {
    for (const round of rounds.values()) {
      if (round.diningPlace === undefined) continue;
      if (round.visitor?.phase === 'away' || round.visitor?.phase === 'coming' || round.visitor?.phase === 'going') continue;
      if (clock < round.until || chatting.has(round.hotspot) || round.walking) continue;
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

  /** Triggers a stop's responder character (cashier `take`, or explicit `counterpart`, #583). */
  const triggerCounterpart = (round: Round, stop: StopAction) => {
    const responder: StopCounterpart | undefined =
      stop.counterpart ??
      (typeof stop.queue === 'object' && stop.queue.cashier !== undefined
        ? { character: stop.queue.cashier, clip: stop.queue.cashierClip ?? 'take' }
        : undefined);
    if (!responder) return;
    const room = session.content.rooms[session.state.room];
    if (!room) return;
    const targetHotspot = room.hotspots.find(
      (h) => 'entity' in h.target && h.target.entity === responder.character && session.isPresent(h),
    );
    if (!targetHotspot) return;
    const cashierRound = rounds.get(targetHotspot.id);
    if (chatting.has(targetHotspot.id) || (cashierRound && kept(cashierRound))) return;
    renderer.face(targetHotspot.id, round.hotspot);
    if (GESTURE_CLIPS.has(responder.clip) && renderer.gesture) {
      renderer.gesture(targetHotspot.id, responder.clip);
    } else {
      renderer.play(targetHotspot.id, responder.clip);
    }
  };

  /** Applies all arrival side-effects (`hold`, `heldState`, `putAway`, `pickUp`, `putDown`, `propState`, cashier) for a reached stop. */
  const applyStopArrival = (round: Round, pointIndex: number) => {
    const stop = round.points[pointIndex];
    if (!stop) return;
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
    if (stop.heldState !== undefined && !round.story && round.holding) {
      const nextState =
        stop.heldState === 'next'
          ? nextHeldState(round.holding.state, renderer.heldStates?.(round.hotspot) ?? null)
          : stop.heldState;
      if (nextState !== null && nextState !== round.holding.state) {
        round.holding = { ...round.holding, state: nextState };
        renderer.hold(round.hotspot, round.holding.model, nextState);
      }
    }
    if (stop.propState !== undefined) {
      const updated = setPropState(props, stop.propState.at, stop.propState.state);
      props = updated.props;
      if (updated.changed) renderer.setPropState?.(stop.propState.at, stop.propState.state);
    }
    triggerCounterpart(round, stop);
  };

  /** Turns one group member toward a companion: seated characters twist via `face`, bar leaners half-turn toward each other (#583). */
  const faceGroupCompanion = (member: Round, toward: Round) => {
    if (member.homePose === 'lean' && member.seat === undefined && renderer.turn) {
      const yaw = halfTurnYaw(at(member), at(toward), member.homeFaces, ground(), space());
      renderer.turn(member.hotspot, yaw);
    } else {
      renderer.face(member.hotspot, toward.hotspot);
    }
  };

  /** Turns a character that talks with another to them, unless the player has it. */
  const faceChatter = (hotspot: string) => {
    const toward = chatting.get(hotspot);
    if (toward === undefined) return;
    const [round, other] = [rounds.get(hotspot), rounds.get(toward)];
    if (round && dealtWith(round)) return;
    if (round && other) faceGroupCompanion(round, other);
    else renderer.face(hotspot, toward);
  };

  /** Whether its talk with another holds it now, turned back to them if the player had it meanwhile. */
  const heldByChatter = (round: Round): boolean => {
    if (!chatting.has(round.hotspot) || dealtWith(round)) return false;
    if (round.turned) {
      round.turned = false;
      faceChatter(round.hotspot);
    }
    return true;
  };

  /** Orients all settled members of a group toward each other (never the camera, #583). */
  const orientGroup = (group: ActiveGroup) => {
    const settled = group.members
      .map((id) => rounds.get(id))
      .filter((r): r is Round => r !== undefined && r.visitor?.phase === 'here');
    if (settled.length < 2) return;
    for (let i = 0; i < settled.length; i++) {
      const member = settled[i]!;
      const partner = settled[(i + 1) % settled.length]!;
      faceGroupCompanion(member, partner);
    }
  };

  /** Claims seats (explicit or from `Room.seatGroups` / `seats`) for a group's current visit (#583). */
  const assignGroupSeats = (group: ActiveGroup) => {
    const room = session.content.rooms[session.state.room];
    if (!room) return;
    const members = group.members.map((id) => rounds.get(id)).filter((r): r is Round => r !== undefined);
    const allExplicit = members.every((m) => m.homeSeat !== undefined);
    const anyWantsSeat = members.some((m) => m.homeSeat !== undefined || m.homeSeats !== undefined);
    const leader = rounds.get(group.leader);
    const leaningGroup = !anyWantsSeat && members.every((m) => m.homePose === 'lean');
    if (leaningGroup) {
      group.claimedSeats = {};
      return;
    }
    if (allExplicit) {
      const next: Record<string, string> = { ...seatClaims };
      const assigned: Record<string, SeatId> = {};
      for (const m of members) {
        if (m.homeSeat !== undefined) {
          next[m.homeSeat] = m.hotspot;
          assigned[m.hotspot] = m.homeSeat;
          m.claimedSeat = m.homeSeat;
        }
      }
      seatClaims = next;
      group.claimedSeats = assigned;
      return;
    }
    const seed = errandSeed(baseSeed(), group.leader, group.visit.visitIndex, clock);
    const pool = leader?.homeSeats;
    const claimed = claimGroupSeats(seatClaims, group.members, room.seatGroups, pool, seed);
    seatClaims = claimed.claims;
    group.claimedSeats = claimed.seats ? { ...claimed.seats } : {};
    for (const m of members) {
      const seat = group.claimedSeats[m.hotspot] ?? m.homeSeat;
      m.claimedSeat = seat;
      if (seat !== undefined && m.visitor) {
        const seatAt = seatWalkPoint(seat, m.spot);
        m.visitor = {
          ...m.visitor,
          spot: seatAt,
          ...(m.visitor.phase === 'here' ? { at: seatAt } : {}),
        };
      }
    }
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
    const back = () => {
      if (seated) return;
      if (faces !== undefined && renderer.turnToward) renderer.turnToward(round.hotspot, faces);
      else renderer.turn?.(round.hotspot, Math.PI);
    };
    if (round.idleAt && clock >= round.idleAt) {
      round.idleAt = 0;
      renderer.play(round.hotspot, 'idle');
      back();
    }
    if (clock >= round.nextBusy) {
      back();
      if (LOOPS.has(clip)) {
        renderer.play(round.hotspot, clip);
        round.nextBusy = Infinity;
        round.handsUntil = usesHands(clip) ? Infinity : 0;
      } else if (GESTURE_CLIPS.has(clip)) {
        renderer.gesture?.(round.hotspot, clip);
        round.nextBusy = clock + GESTURE_EVERY_MS;
        round.handsUntil = usesHands(clip) ? clock + ONCE_MS : 0;
      } else {
        renderer.play(round.hotspot, clip);
        round.idleAt = clock + ONCE_MS;
        round.nextBusy = clock + BUSY_EVERY_MS;
        // At its work (`use`, `pickup`, ...) it keeps its eyes on it until the clip is done (#731).
        round.handsUntil = usesHands(clip) ? round.idleAt : 0;
      }
    }
  };

  /** Walks one visitor on its way in or out by `dtMs`, waiting for whoever is in its way; the phase it is in then. */
  const walkVisitor = (round: Round, from: Visitor, dtMs: number): VisitPhase => {
    if (!round.walking) {
      round.walking = true;
      renderer.play(round.hotspot, 'walk');
    }
    const to = visitStep(from, dtMs, othersThan(round));
    round.visitor = to;
    const moved = from.at.x !== to.at.x || from.at.y !== to.at.y;
    const waiting = (to.waited ?? 0) > 0 && !moved;
    if (waiting !== Boolean(round.waiting)) {
      round.waiting = waiting;
      renderer.play(round.hotspot, waiting ? 'idle' : 'walk');
    }
    const walk = space();
    if (moved) renderer.moveEntity(round.hotspot, walk.from(from.at), walk.from(to.at), 0);
    if (to.phase !== 'coming' && to.phase !== 'going') round.waiting = false;
    return to.phase;
  };

  /** A group member steps in at the door. */
  const enterMember = (member: Round) => {
    if (!member.visitor) return;
    // Its time away is the group's: it comes now, whatever is left of its own.
    member.visitor = visitStep({ ...member.visitor, left: 0 }, 0);
    const door = space().from(member.visitor.door);
    if (member.door !== undefined && renderer.through) {
      renderer.through(member.hotspot, member.door, 'in', [door], DOOR_MS);
      member.throughUntil = clock + DOOR_MS;
    } else {
      renderer.moveEntity(member.hotspot, door, door, 0);
    }
    session.dispatch({ type: 'visit', hotspot: member.hotspot, here: true });
    member.walking = true;
    renderer.play(member.hotspot, 'walk');
  };

  /** Walks a group's members in or out, each held on its own while the player deals with it. */
  const walkGroup = (group: ActiveGroup, members: readonly Round[], dtMs: number) => {
    for (const m of members) {
      if (!m.visitor || m.visitor.phase === 'away') continue;
      if (m.upAt !== undefined && clock < m.upAt) continue;
      m.upAt = undefined;
      if (m.throughUntil !== undefined && clock < m.throughUntil) continue;
      m.throughUntil = undefined;
      if (dealtWith(m)) m.until = Math.max(m.until, clock + LINGER_MS);
      if (clock < m.until) {
        stop(m);
        turnToPlayer(m);
        continue;
      }
      if (m.turned) {
        m.turned = false;
        m.nextBusy = 0;
      }
      if (m.visitor.phase === 'here') continue;
      const phase = walkVisitor(m, m.visitor, dtMs);
      if (phase === 'here') {
        m.walking = false;
        m.nextBusy = 0;
        renderer.play(m.hotspot, 'idle');
        settleHome(m, false);
        orientGroup(group);
      } else if (phase === 'away') {
        stopDining(m);
        putDown(m);
        m.walking = false;
        renderer.play(m.hotspot, 'idle');
        if (m.door !== undefined) renderer.through?.(m.hotspot, m.door, 'out', [], DOOR_MS);
        session.dispatch({ type: 'visit', hotspot: m.hotspot, here: false });
      }
    }
  };

  /**
   * Whether a member of a group that is here is held, by the player (until LINGER_MS after) or its
   * own talk with another, which holds them all (#583); once none is, those turned away turn back.
   */
  const holdGroup = (group: ActiveGroup, members: readonly Round[]): boolean => {
    let held = false;
    for (const m of members) {
      if (dealtWith(m)) m.until = Math.max(m.until, clock + LINGER_MS);
      if (heldByChatter(m)) held = true;
      else if (clock < m.until) {
        held = true;
        stop(m);
        turnToPlayer(m);
      }
    }
    if (held) return true;
    let returned = false;
    for (const m of members) {
      if (!m.turned) continue;
      m.turned = false;
      m.nextBusy = 0;
      returned = true;
      if (!m.walking) renderer.play(m.hotspot, m.homePose === 'lean' && m.seat === undefined ? 'lean' : 'idle');
    }
    if (returned) orientGroup(group);
    return false;
  };

  /** A group's stay is over: everyone gives up their seat and stands up to leave, one just after another. */
  const leaveTogether = (group: ActiveGroup, members: readonly Round[]) => {
    seatClaims = releaseSeats(seatClaims, group.members);
    group.claimedSeats = {};
    members.forEach((m, i) => {
      stopDining(m);
      m.claimedSeat = undefined;
      m.upAt = clock + i * 250;
      if (m.seat !== undefined) {
        m.seat = undefined;
        renderer.sit?.(m.hotspot, null);
        m.upAt += STAND_MS;
      }
      if (m.visitor) m.visitor = leave(m.visitor, at(m));
      m.walking = false;
      m.idleAt = 0;
    });
  };

  /** Steps one `visit.with` group: walks its members, then does what `stepGroupVisit` decides (#583). */
  const stepGroup = (group: ActiveGroup, dtMs: number) => {
    const members = group.members.map((id) => rounds.get(id)).filter((r): r is Round => r !== undefined);
    let held = false;
    if (group.visit.phase === 'here') held = holdGroup(group, members);
    else walkGroup(group, members, dtMs);
    const step = stepGroupVisit(group.visit, dtMs, {
      leader: group.leader,
      members: members.flatMap((m) => (m.visitor ? [{ hotspot: m.hotspot, phase: m.visitor.phase }] : [])),
      held,
      clock,
      seed: baseSeed(),
    });
    group.visit = step.visit;
    for (const action of step.actions) {
      switch (action.type) {
        case 'claimSeats':
          assignGroupSeats(group);
          break;
        case 'settle':
          orientGroup(group);
          break;
        case 'leave':
          leaveTogether(group, members);
          break;
        default: {
          const actor = rounds.get(action.hotspot);
          if (!actor) break;
          if (action.type === 'release') {
            enterMember(actor);
          } else if (action.type === 'face') {
            const target = rounds.get(action.toward);
            if (target) faceGroupCompanion(actor, target);
          } else if (action.type === 'clip') {
            if (!actor.consuming) renderer.play(actor.hotspot, action.clip);
          } else {
            renderer.gesture?.(actor.hotspot, action.clip);
          }
        }
      }
    }
  };

  /** Begins leaving the room for a solo visitor (cancels dining, releases seats/queues/service, stands up). */
  const startLeaving = (round: Round, v: Visitor) => {
    stopDining(round);
    if (round.server) {
      service = suspendServer(service, round.hotspot, at(round));
    }
    if (round.queue) {
      queues = leaveQueue(queues, round.hotspot, round.queue.key);
      round.queue = undefined;
    }
    if (round.claimedSeat !== undefined) {
      seatClaims = releaseSeats(seatClaims, [round.hotspot]);
      round.claimedSeat = undefined;
    }
    if (round.seat !== undefined) {
      round.seat = undefined;
      renderer.sit?.(round.hotspot, null);
    }
    round.visitor = leave(v, at(round));
    round.walking = true;
    round.idleAt = 0;
    renderer.play(round.hotspot, 'walk');
  };

  /** A character moved off its rounds stands where the `move` leaves it: everyone on their way goes round it from now on. */
  const standWhereLeft = (hotspot: string) => {
    const room = session.content.rooms[session.state.room];
    const moved = room?.hotspots.find((h) => h.id === hotspot);
    if (!room || !moved || !('entity' in moved.target) || !moved.target.patrol) return;
    roomStill = standing(room);
    for (const round of rounds.values()) {
      if (round.patroller) round.patroller = { ...round.patroller, obstacles: roomStill };
      if (round.visitor) round.visitor = { ...round.visitor, obstacles: roomStill };
    }
  };

  session.subscribe((event: GameEvent) => {
    if (event.type === 'roomChanged') {
      rounds = new Map();
      chatting = new Map();
      chatGuests.clear();
      groups = new Map();
      props = emptyProps();
      service = emptyService();
      queues = emptyQueues();
      seatClaims = emptySeatClaims();
      roomFloor = [];
      roomStill = [];
      roomGait = null;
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
      // A cutscene moves it: where it goes is the story's, not its rounds', queue's, group's or table service's.
      const movedRound = rounds.get(event.hotspot);
      if (movedRound) {
        stopDining(movedRound);
        if (movedRound.groupLeader) {
          const group = groups.get(movedRound.groupLeader);
          if (group) {
            group.members = group.members.filter((id) => id !== event.hotspot);
            if (group.members.length === 0) groups.delete(movedRound.groupLeader);
          }
        }
      }
      queues = leaveQueue(queues, event.hotspot);
      seatClaims = releaseSeats(seatClaims, [event.hotspot]);
      service = removeServer(service, event.hotspot);
      rounds.delete(event.hotspot);
      if (roomShown) standWhereLeft(event.hotspot);
    } else if (event.type === 'chatEnded' || event.type === 'chatClosed') {
      chatGuests.clear();
    } else if (event.type === 'said') {
      linesEnd = Math.max(linesEnd, clock) + speechMs(event.line);
      const round = event.by === 'player' ? undefined : roundOf(event.by);
      if (round) {
        // One overheard keeps it only while it is said (`chatting`).
        if (!event.overheard) {
          round.until = Math.max(round.until, linesEnd + LINGER_MS);
          if (session.state.chat !== undefined) chatGuests.add(round.hotspot);
        }
        stop(round);
      }
    } else if (event.type === 'faced' && event.toward !== 'player') {
      // A cutscene turns it away from the player: it stops where it is and looks there.
      const round = rounds.get(event.who);
      if (round) {
        round.lookedAway = true;
        round.turned = false;
        round.until = Math.max(round.until, clock + LINGER_MS);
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

  const bystandersOf = (except?: string): FloorPoint[] => {
    const walk = space();
    const out: FloorPoint[] = [];
    for (const round of rounds.values()) {
      if (round.hotspot === except || round.offstage || round.visitor?.phase === 'away' || round.throughUntil !== undefined) continue;
      if (round.patroller || round.visitor || round.server) out.push(walk.from(at(round)));
    }
    return out;
  };

  return {
    where(hotspot) {
      const round = rounds.get(hotspot);
      return round && (round.patroller || round.visitor || round.server) ? space().from(at(round)) : null;
    },
    bystanders(except) {
      return bystandersOf(except);
    },
    meet(hotspot) {
      const round = rounds.get(hotspot);
      if (!round || (!round.patroller && !round.visitor && !round.server)) return null;
      if (round.offstage || round.visitor?.phase === 'away' || round.throughUntil !== undefined) return null;
      const walk = space();
      const curWalk = at(round);
      const curRoom = walk.from(curWalk);
      const room = session.content.rooms[session.state.room];
      if (
        !room ||
        !Object.hasOwn(session.content.characters, round.character) ||
        round.seat !== undefined ||
        round.lookedAway === true ||
        session.stealsFrom(round.hotspot)
      ) {
        round.meetingAt = undefined;
        round.meetingRoute = undefined;
        return curRoom;
      }
      const gap = CHAT_DISTANCE[room.units];
      const blockers: FloorPoint[] = [];
      for (const h of room.hotspots) {
        if (h.id === hotspot || !('entity' in h.target) || !Object.hasOwn(session.content.characters, h.target.entity)) continue;
        if (onRounds(session.state, session.state.room, h) || h.target.serves || isVisitingHotspot(room, h) || isFollowing(session.content, session.state, h.id) || !session.isPresent(h)) continue;
        blockers.push(placedAt(session.state, session.state.room, h.id, h.target.at));
      }
      blockers.push(...bystandersOf(hotspot));

      const behindBar = Boolean((round.server || round.patroller) && roomFloor.length >= 3 && !insidePolygon(curWalk, roomFloor));
      const targetCandidates: FloorPoint[] = [];
      if (behindBar) {
        const railStops =
          round.serviceStops && round.serviceStops.length > 0
            ? round.serviceStops
            : round.patroller
              ? round.patroller.route.map((p) => walk.from(p))
              : [];
        if (railStops.length > 0) targetCandidates.push(...sampleRailStops(railStops, 0.35 * gap));
      } else if (roomFloor.length >= 3) {
        for (const mult of [0.75, 1.35]) {
          const r = mult * gap;
          for (let i = 0; i < 12; i++) {
            const a = (i / 12) * Math.PI * 2;
            const snappedWalk = nearestFree(walk.to({ x: curRoom.x + Math.cos(a) * r, y: curRoom.y + Math.sin(a) * r }), roomFloor, roomStill);
            targetCandidates.push(walk.from(snappedWalk));
          }
        }
      }

      const around = roomStill.filter((o) => !insideObstacle(walk.to(session.state.at), o));
      const preferredFor = (cand: FloorPoint): FloorPoint => {
        const dx = session.state.at.x - cand.x;
        const dy = session.state.at.y - cand.y;
        const apart = Math.hypot(dx, dy);
        const [ux, uy] = apart > 1e-6 ? [dx / apart, dy / apart] : [0, 1];
        const raw = { x: cand.x + ux * gap, y: cand.y + uy * gap };
        return roomFloor.length >= 3 ? walk.from(nearestFree(walk.to(raw), roomFloor, around)) : raw;
      };

      const pair = optimizeMeetingPair({
        playerAt: session.state.at,
        targetAt: curRoom,
        targetCandidates,
        preferredFor,
        gap,
        floor: roomFloor,
        around,
        space: walk,
        blockers,
        allowStay: true,
      });

      if (pair.moved) {
        const destWalk = walk.to(pair.target);
        round.meetingAt = destWalk;
        round.meetingRoute = behindBar ? [destWalk] : walkPath(curWalk, destWalk, roomFloor, roomStill);
        round.until = Math.max(round.until, clock + LINGER_MS);
        return pair.target;
      }
      round.meetingAt = undefined;
      round.meetingRoute = undefined;
      return curRoom;
    },
    walkers(except) {
      const walk = space();
      const out: Neighbor[] = [];
      for (const round of rounds.values()) {
        if (round.hotspot === except || round.offstage || round.visitor?.phase === 'away' || round.throughUntil !== undefined) continue;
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
        if (round.offstage || round.visitor?.phase === 'away') continue;
        if (kept(round)) continue;
        const onLeg =
          round.walking ||
          round.throughUntil !== undefined ||
          round.visitor?.phase === 'coming' ||
          round.visitor?.phase === 'going' ||
          (round.patroller !== null && !round.patroller.done && round.patroller.pauseLeft <= 0 && !round.waiting);
        if (onLeg) out.add(round.hotspot);
      }
      return out;
    },
    hovered(hotspot) {
      hovered = hotspot;
    },
    activity(hotspot) {
      const round = rounds.get(hotspot);
      if (!round) return null;
      const phase = round.visitor?.phase;
      const walking =
        round.walking ||
        phase === 'coming' ||
        phase === 'going' ||
        round.throughUntil !== undefined ||
        (round.upAt !== undefined && clock < round.upAt);
      const srv = round.server ? service.servers[hotspot] : undefined;
      const serverIdle = round.server ? srv?.phase === 'idle' && !srv.holding : true;
      const idle =
        !walking &&
        phase !== 'away' &&
        !round.patroller &&
        serverIdle &&
        round.groupLeader === undefined &&
        round.seat === undefined &&
        round.homePose === undefined &&
        round.diningPlace === undefined;
      return { walking, hands: !walking && clock < (round.handsUntil ?? 0), idle };
    },
    diningState(hotspot) {
      const round = rounds.get(hotspot);
      if (!round || (!round.homeOrders && round.diningPlace === undefined)) return null;
      if (round.diningPlace === undefined) return { active: false, clip: null };
      const standing = Object.hasOwn(props, round.diningPlace) ? props[round.diningPlace] : undefined;
      const clip = standing && standing.state !== 'empty' ? consumeClip(standing.object, round.diningClip) : null;
      return { active: true, clip };
    },
    chatting(toward) {
      const before = chatting;
      chatting = toward ?? new Map();
      for (const hotspot of before.keys()) {
        if (chatting.has(hotspot)) continue;
        const round = rounds.get(hotspot);
        // Turned away, as from the player: its rounds turn it back and go on from there.
        if (round) round.turned = true;
        else renderer.play(hotspot, 'idle');
      }
      for (const hotspot of chatting.keys()) {
        const round = rounds.get(hotspot);
        if (round && !before.has(hotspot)) stop(round);
        faceChatter(hotspot);
      }
    },
    shown() {
      rounds = new Map();
      chatting = new Map();
      chatGuests.clear();
      groups = new Map();
      props = emptyProps();
      service = emptyService();
      queues = emptyQueues();
      seatClaims = emptySeatClaims();
      roomPropActive = new Map();
      roomShown = true;
      const { content, state } = session;
      const room = content.rooms[state.room];
      if (!room) return;
      hasConditionalProps = (room.props ?? []).some((prop) => prop.presentWhen !== undefined);
      syncRoomProps();
      const walk = walkSpace(room.units);
      const floor = room.walkable.map((p) => walk.to(p));
      const gait: Gait = { space: walk, pace: paceIn(room.units, 'npc'), ease: room.units === 'metres' };
      const placed = (id: string) => Object.hasOwn(state.placed, `${state.room}/${id}`);
      const still = standing(room);
      roomFloor = floor;
      roomStill = still;
      roomGait = gait;

      // Record static seats already occupied by non-visiting characters so dynamic seat claims never collide with them.
      const staticClaims: Record<string, string> = {};
      for (const h of room.hotspots) {
        if (!('entity' in h.target) || placed(h.id) || isVisitingHotspot(room, h) || h.target.patrol) continue;
        if (h.target.seat !== undefined && session.isPresent(h)) staticClaims[h.target.seat] = h.id;
      }
      seatClaims = staticClaims;

      // Map each table/bar place to a customer's floor point as a fallback when a server gives a bare PlaceId.
      const customerAtByPlace = new Map<PlaceId, FloorPoint>();
      for (const h of room.hotspots) {
        if (!('entity' in h.target)) continue;
        const p = seatPlace(h.target.seat, h.target.place);
        if (p !== undefined && !customerAtByPlace.has(p)) customerAtByPlace.set(p, walk.to(h.target.at));
        if (h.target.patrol) {
          for (const stop of resolvePatrolPath(h.target.patrol.path, 0)) {
            const sp = seatPlace(stop.seat, stop.place);
            if (sp !== undefined && !customerAtByPlace.has(sp)) customerAtByPlace.set(sp, walk.to(stop.at));
          }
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
          return { x: raw.x, y: idleAt.y };
        }
        if (floor.length < 3) return raw;
        const clamped = nearestFree(raw, floor, still);
        // If `raw` sat outside the walkable floor (e.g. a table place behind a banquette), `clamped`
        // lands flush on the polygon edge where float rounding can scrape `segmentFree`. Nudge a few
        // centimetres further into the floor along `(clamped - raw)` when that point is also free.
        if (!insidePolygon(raw, floor)) {
          const dx = clamped.x - raw.x;
          const dy = clamped.y - raw.y;
          const len = Math.hypot(dx, dy);
          if (len > 1e-6) {
            const rawM = ground().from(raw);
            const clampedM = ground().from(clamped);
            const lenM = Math.hypot(clampedM.x - rawM.x, clampedM.y - rawM.y);
            if (lenM > 1e-6) {
              const inset = walk.to({
                x: clampedM.x + ((clampedM.x - rawM.x) / lenM) * 0.06,
                y: clampedM.y + ((clampedM.y - rawM.y) / lenM) * 0.06,
              });
              if (insidePolygon(inset, floor) && !still.some((o) => insideObstacle(inset, o))) return inset;
            }
          }
        }
        return clamped;
      };

      // Pre-discover `visit.with` groups so leaders and companions share one synchronized group state.
      const groupByMember = new Map<string, ActiveGroup>();
      const groupDoorByLeader = new Map<string, { door?: string; from?: FloorPoint }>();
      for (const h of room.hotspots) {
        if (!('entity' in h.target) || placed(h.id) || !h.target.visit?.with?.length) continue;
        const memberIds = visitGroupMembers(room, h.id).filter((id) => !placed(id));
        if (memberIds.length < 2) continue;
        const v = h.target.visit;
        const door = v.via !== undefined ? room.hotspots.find((d) => d.id === v.via && d.door) : undefined;
        const from = door?.walkTo ?? v.from;
        if (!from) continue;
        const stayMs = Math.max(0, v.stayMs ?? VISIT_STAY_MS);
        const awayMs = Math.max(0, v.awayMs ?? VISIT_AWAY_MS);
        const t = Math.min(Math.max(random(), 0), 1) * (stayMs + awayMs);
        const here = t < stayMs || awayMs === 0;
        const group: ActiveGroup = {
          leader: h.id,
          members: memberIds,
          visit: {
            phase: here ? 'here' : 'away',
            left: here ? stayMs - t : stayMs + awayMs - t,
            stayMs,
            awayMs,
            visitIndex: 0,
            chat: null,
            releaseAt: {},
          },
          claimedSeats: {},
        };
        groups.set(h.id, group);
        groupDoorByLeader.set(h.id, { ...(door !== undefined && { door: door.id }), from });
        for (const id of memberIds) groupByMember.set(id, group);
      }

      const away: string[] = [];
      const placedGround: FloorPoint[] = [];
      const entryPointOf = (entry: Patrol['path'][number] | undefined): FloorPoint | undefined =>
        entry === undefined ? undefined : 'from' in entry ? undefined : 'at' in entry ? entry.at : entry;
      const toGroundM = (pt: FloorPoint): FloorPoint => ground().from(walk.to(pt));
      const tooCloseToPlaced = (pt: FloorPoint): boolean => {
        const g = toGroundM(pt);
        return placedGround.some((other) => Math.hypot(g.x - other.x, g.y - other.y) < KEEP_APART_M);
      };
      for (const h of room.hotspots) {
        if (!('entity' in h.target) || placed(h.id)) continue;
        const group = groupByMember.get(h.id);
        const leaderHotspot = visitGroupLeader(room, h);
        if (!h.target.patrol && !h.target.visit && !h.target.serves && !h.target.orders && !group && !leaderHotspot && !h.target.seats) {
          continue;
        }
        if (!content.characters[h.target.entity]) continue;
        const { visit, serves } = h.target;
        // A routine visitor found part way through its errand walks on from there (#685); if
        // another patroller or routine visitor already occupies that stop, rotate to the next free
        // stop along the errand so multiple visitors sharing a template never spawn stacked.
        const rawNow = h.routine !== undefined && h.target.patrol ? routineAt(content, state, h.target.entity) : null;
        const now = rawNow && rawNow.room === h.routine ? rawNow : null;
        let patrol = now && h.target.patrol ? { ...h.target.patrol, path: pathFrom(h.target.patrol.path, now.progress) } : h.target.patrol;
        if (now && patrol && patrol.path.length > 1) {
          const initialPt = entryPointOf(patrol.path[0]);
          if (initialPt && tooCloseToPlaced(initialPt)) {
            let bestRot = 0;
            let bestMinDist = -1;
            for (let r = 1; r < patrol.path.length; r++) {
              const candPt = entryPointOf(patrol.path[r]);
              if (!candPt) continue;
              const g = toGroundM(candPt);
              const minD = placedGround.reduce((m, o) => Math.min(m, Math.hypot(g.x - o.x, g.y - o.y)), Infinity);
              if (minD >= KEEP_APART_M) {
                bestRot = r;
                break;
              }
              if (minD > bestMinDist) {
                bestMinDist = minD;
                bestRot = r;
              }
            }
            if (bestRot > 0) {
              patrol = { ...patrol, path: [...patrol.path.slice(bestRot), ...patrol.path.slice(0, bestRot)] };
            }
          }
        }
        const first = now && patrol ? patrol.path[0] : undefined;
        const firstAt = entryPointOf(first);
        const startPt = firstAt ?? h.target.at;
        if (session.isPresent(h)) placedGround.push(toGroundM(startPt));
        const spot = walk.to(startPt);
        const built = patrol ? buildPatrol(patrol, h.target.entity, spot, 0) : null;
        // Walked in on: it sets off soon, already turned the way it goes, without busying itself first.
        const setsOff = built && built.patroller.pauseLeft > 0 && built.patroller.route.length > 0 ? built.patroller.route[0]! : null;
        if (built && setsOff) {
          const stagger = ENTRY_STAGGER_MS[room.hotspots.indexOf(h) % ENTRY_STAGGER_MS.length]!;
          built.patroller = { ...built.patroller, pauseLeft: Math.min(built.patroller.pauseLeft, stagger) };
        }
        if (firstAt !== undefined) renderer.moveEntity(h.id, firstAt, firstAt, 0);
        let doorId: string | undefined;
        let comes: Visitor | null = null;
        if (group) {
          const entry = groupDoorByLeader.get(group.leader);
          doorId = entry?.door;
          const fromPt = entry?.from;
          if (fromPt) {
            const base = visitor(
              spot,
              walk.to(fromPt),
              { from: fromPt, stayMs: group.visit.stayMs, awayMs: group.visit.awayMs },
              group.visit.phase === 'here' ? 0 : 1,
              floor,
              still,
              gait,
            );
            comes = { ...base, phase: group.visit.phase, left: group.visit.left };
          }
        } else if (visit) {
          const door = visit.via !== undefined ? room.hotspots.find((d) => d.id === visit.via && d.door) : undefined;
          doorId = door?.id;
          const from = door?.walkTo ?? visit.from;
          comes = from ? visitor(spot, walk.to(from), visit, random(), floor, still, gait) : null;
        }
        if (comes?.phase === 'away') away.push(h.id);
        let serviceStops: FloorPoint[] | undefined;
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
          serviceStops = [spot, fromAt, backAt, ...Object.values(tableAt)].map((p) => walk.from(p));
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
          ...(patrol !== undefined && { patrolDef: patrol }),
          ...(patrol?.once && { errand: true }),
          visitIndex: 0,
          patroller: built?.patroller ?? null,
          start: built?.patroller ?? null,
          ...(serves !== undefined && { server: true }),
          ...(serviceStops !== undefined && { serviceStops }),
          ...(group !== undefined && { groupLeader: group.leader }),
          spot,
          visitor: comes,
          ...(h.target.seat !== undefined && { homeSeat: h.target.seat }),
          ...(h.target.seats !== undefined && { homeSeats: h.target.seats }),
          ...(h.target.pose !== undefined && { homePose: h.target.pose }),
          ...(h.target.faces !== undefined && { homeFaces: h.target.faces }),
          ...(h.target.clip !== undefined && { homeClip: h.target.clip }),
          ...(h.target.place !== undefined && { homePlace: h.target.place }),
          ...(h.target.orders !== undefined && { homeOrders: h.target.orders }),
          ...(h.target.consumeMs !== undefined && { homeConsumeMs: h.target.consumeMs }),
          ...(doorId !== undefined && { door: doorId }),
          walking: false,
          until: 0,
          points: built?.points ?? [{ clip: patrol?.clip, hold: undefined }],
          holding: null,
          story: false,
          ...(h.presentWhen !== undefined && { presentWhen: h.presentWhen }),
          ...(h.routine !== undefined && { routine: h.routine }),
          nextBusy: 0,
          idleAt: 0,
          turned: false,
        };
        rounds.set(h.id, round);
        // Kept out by the story: no orders and no serving until it is there.
        if (offstage(round)) {
          round.offstage = true;
          continue;
        }
        if (setsOff && !h.target.seat && !h.target.pose && (setsOff.x !== spot.x || setsOff.y !== spot.y)) {
          round.nextBusy = Infinity;
          renderer.turnToward?.(h.id, walk.from(setsOff));
        }
        // Non-group visiting customer starting `here`, or stationary customer with orders/seats: settle immediately.
        if (!group) {
          if (comes?.phase === 'here' && !patrol) {
            settleHome(round, false);
          } else if (!comes && !patrol && !serves && (h.target.orders || h.target.seats)) {
            settleHome(round, h.target.seat !== undefined);
          }
        }
      }

      // Settle any groups that start `here` on room entry.
      for (const group of groups.values()) {
        if (group.visit.phase === 'here') {
          assignGroupSeats(group);
          for (const id of group.members) {
            const m = rounds.get(id);
            if (m) settleHome(m, false);
          }
          const chat = createGroupChat(
            group.members,
            errandSeed(baseSeed(), group.leader, group.visit.visitIndex, clock),
          );
          group.visit = { ...group.visit, chat };
          orientGroup(group);
        }
      }

      // Drawn before its first frame: those away are gone from the room before it is seen.
      for (const id of away) session.dispatch({ type: 'visit', hotspot: id, here: false });
    },
    frame(dtMs) {
      clock += dtMs;
      if (hasConditionalProps) syncRoomProps();
      const propStep = stepProps(props, dtMs, (model, state) => renderer.propStates?.(model).includes(state) ?? false);
      props = propStep.props;
      for (const change of propStep.changes) renderer.setPropState?.(change.at, change.state);
      service = advanceCustomerOrders(service, props, clock);
      if (rounds.size === 0) return;

      // Keep queue pause flags in sync and unblock any queue stalled behind a chatting shopper (#583).
      for (const round of rounds.values()) {
        if (!round.queue) continue;
        const paused = kept(round);
        queues = setQueuePaused(queues, round.queue.key, round.hotspot, paused, clock);
      }
      queues = unblockQueues(queues, clock, LINGER_MS);
      for (const round of rounds.values()) {
        if (round.queue?.serving && queueIndex(queues, round.queue.key, round.hotspot) > 0) {
          round.queue.serving = false;
          round.queue.walker = null;
        }
      }

      const walk = space();
      const nowPlayerM = ground().from(walk.to(session.state.at));
      if (lastPlayerM && dtMs > 0) {
        const dt = dtMs / 1000;
        playerVel = { x: (nowPlayerM.x - lastPlayerM.x) / dt, y: (nowPlayerM.y - lastPlayerM.y) / dt };
      } else {
        playerVel = { x: 0, y: 0 };
      }
      lastPlayerM = nowPlayerM;

      // Step `visit.with` groups in unison (#583).
      for (const group of [...groups.values()]) {
        stepGroup(group, dtMs);
      }

      for (const round of [...rounds.values()]) {
        if (round.groupLeader !== undefined) continue;
        if (offstage(round)) {
          // The story took it out of the room: it stops ordering, and a server stops serving.
          if (!round.offstage) {
            round.offstage = true;
            stopDining(round);
            if (round.server) {
              service = suspendServer(service, round.hotspot);
              putDown(round);
            }
          }
          continue;
        }
        if (round.offstage) {
          // Back in the room: a customer who stays put sits down and orders again.
          round.offstage = false;
          if (!round.server && !round.patroller && (!round.visitor || round.visitor.phase === 'here')) {
            settleHome(round, !round.visitor && round.homeSeat !== undefined);
          }
        }
        if (round.visitor?.phase === 'away') {
          round.visitor = visitStep(round.visitor, dtMs);
          if (round.visitor.phase !== 'coming') continue;
          round.visitIndex++;
          // For solo visitors with a `seats` pool, claim an unclaimed seat before walking in.
          if (round.homeSeat === undefined && round.homeSeats && round.homeSeats.length > 0) {
            const claimed = claimSeat(
              seatClaims,
              round.homeSeats,
              round.hotspot,
              errandSeed(baseSeed(), round.character, round.visitIndex, clock),
            );
            seatClaims = claimed.claims;
            round.claimedSeat = claimed.seat ?? undefined;
            if (claimed.seat !== null) {
              const seatAt = seatWalkPoint(claimed.seat, round.spot);
              round.visitor = { ...round.visitor, spot: seatAt };
              round.visitor = visitStep({ ...round.visitor, phase: 'away', left: 0 }, 0);
            }
          }
          // In at its door, walking to where it stands (or directly into its errand): through a door first.
          const door = walk.from(round.visitor.door);
          if (round.door !== undefined && renderer.through) {
            renderer.through(round.hotspot, round.door, 'in', [door], DOOR_MS);
            round.throughUntil = clock + DOOR_MS;
          } else renderer.moveEntity(round.hotspot, door, door, 0);
          session.dispatch({ type: 'visit', hotspot: round.hotspot, here: true });
          // One-shot errand visitors start their errand directly from the door/entry point (#583).
          if (round.errand && round.patrolDef) {
            const fresh = buildPatrol(round.patrolDef, round.character, round.visitor.door, round.visitIndex, false);
            round.patroller = fresh.patroller;
            round.points = fresh.points;
            round.visitor = { ...round.visitor, phase: 'here', at: { ...round.visitor.door }, route: [], left: round.visitor.stayMs };
          }
          round.walking = true;
          renderer.play(round.hotspot, 'walk');
          continue;
        }
        // Coming through its door, it walks on once it is through.
        if (round.throughUntil !== undefined) {
          if (clock < round.throughUntil) continue;
          round.throughUntil = undefined;
        }
        const activeTalk =
          session.state.walk?.then?.hotspot === round.hotspot ||
          session.state.talking === round.character ||
          session.state.chat === round.character;
        if (!activeTalk && round.meetingAt !== undefined) {
          round.meetingAt = undefined;
          round.meetingRoute = undefined;
        }
        if (dealtWith(round)) round.until = Math.max(round.until, clock + LINGER_MS);
        if (activeTalk && round.meetingAt !== undefined && stepMeeting(round, dtMs)) continue;
        if (heldByChatter(round)) continue;
        if (clock < round.until) {
          stop(round);
          turnToPlayer(round);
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
            // Errand visits (`patrol.once: true`) leave when the errand finishes rather than cutting off mid-errand.
            if (!round.errand) {
              const next = visitStep(round.visitor, dtMs);
              if (next.phase === 'here') {
                round.visitor = next;
              } else {
                startLeaving(round, next);
                continue;
              }
            }
          } else {
            const now = walkVisitor(round, round.visitor, dtMs);
            if (now === 'here') {
              // In: it stands where it stands, setting off on its rounds from there (or sitting and ordering).
              if (round.server) {
                service = syncServerAt(service, round.hotspot, round.visitor.at);
              }
              if (round.patrolDef) {
                const fresh = buildPatrol(round.patrolDef, round.character, round.spot, round.visitIndex);
                round.patroller = fresh.patroller;
                round.points = fresh.points;
              } else {
                round.patroller = round.start;
              }
              round.walking = false;
              round.nextBusy = 0;
              renderer.play(round.hotspot, 'idle');
              if (!round.patroller && !round.server) settleHome(round, false);
            } else if (now === 'away') {
              stopDining(round);
              if (round.server) service = suspendServer(service, round.hotspot, round.spot);
              putDown(round);
              if (round.claimedSeat !== undefined) {
                seatClaims = releaseSeats(seatClaims, [round.hotspot]);
                round.claimedSeat = undefined;
              }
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
          if (!step.waiting) round.waitSince = undefined;
          else if (round.waitSince === undefined) round.waitSince = clock;
          const showWalking = step.walking || (step.waiting && round.walking && clock - (round.waitSince ?? clock) < WAIT_IDLE_MS);
          if (showWalking !== round.walking) {
            round.walking = showWalking;
            round.idleAt = 0;
            round.nextBusy = 0;
            renderer.play(round.hotspot, showWalking ? 'walk' : 'idle');
          }
          applyServiceActions(round, step.actions);
          continue;
        }
        if (!round.patroller) continue;
        if (round.upAt !== undefined && clock < round.upAt) continue;
        round.upAt = undefined;

        // Queue handling for stops marked `queue: true | QueueConfig` (#583).
        if (!round.queue?.serving) {
          const upcoming = round.queue ? round.queue.stopPoint : nextPatrolStop(round.patroller);
          const upcomingStop = upcoming !== null ? round.points[upcoming] : undefined;
          if (upcoming !== null && upcomingStop?.queue !== undefined && upcomingStop.walkAt !== undefined) {
            if (round.seat !== undefined) {
              round.seat = undefined;
              round.upAt = clock + STAND_MS;
              renderer.sit?.(round.hotspot, null);
              continue;
            }
            if (!round.queue) {
              const def = queueDefOf(upcomingStop.walkAt, upcomingStop.faces, upcomingStop.queue, ground(), walk);
              const joined = joinQueue(queues, def, round.hotspot, clock);
              if (joined.index < 0) {
                if (round.walking) {
                  round.walking = false;
                  renderer.play(round.hotspot, 'idle');
                }
                round.waiting = true;
                continue;
              }
              queues = joined.queues;
              const line = queues[def.key]!;
              const slotAt = queueSlotPoint(line, joined.index, roomFloor, roomStill, ground());
              const gait = roomGait ?? round.patroller.gait;
              round.queue = {
                key: def.key,
                stopPoint: upcoming,
                front: def.front,
                slot: joined.index,
                slotAt,
                walker: createQueueWalker(round.patroller.at, slotAt, roomFloor, roomStill, gait),
                serving: false,
              };
            }
            const idx = queueIndex(queues, round.queue.key, round.hotspot);
            const line = Object.hasOwn(queues, round.queue.key) ? queues[round.queue.key] : undefined;
            if (idx < 0 || !line) {
              round.queue = undefined;
            } else {
              const desiredAt = queueSlotPoint(line, idx, roomFloor, roomStill, ground());
              if (
                idx !== round.queue.slot ||
                Math.hypot(desiredAt.x - round.queue.slotAt.x, desiredAt.y - round.queue.slotAt.y) > 1e-3 ||
                round.queue.walker === null
              ) {
                round.queue.slot = idx;
                round.queue.slotAt = desiredAt;
                round.queue.walker = createQueueWalker(
                  round.patroller.at,
                  desiredAt,
                  roomFloor,
                  roomStill,
                  roomGait ?? round.patroller.gait,
                );
              }
              const from = round.patroller.at;
              const wStep = stepQueueWalker(round.queue.walker, dtMs, othersThan(round));
              round.queue.walker = wStep.walker;
              round.patroller = {
                ...round.patroller,
                at: wStep.walker.at,
                velocity: wStep.walker.velocity,
                speed: wStep.walker.speed,
              };
              const to = wStep.walker.at;
              if (from.x !== to.x || from.y !== to.y) {
                renderer.moveEntity(round.hotspot, walk.from(from), walk.from(to), 0);
              }
              round.waiting = wStep.waiting;
              if (wStep.walking !== round.walking) {
                round.walking = wStep.walking;
                round.idleAt = 0;
                round.nextBusy = 0;
                renderer.play(round.hotspot, wStep.walking ? 'walk' : 'idle');
              }
              if (wStep.arrived) {
                if (idx === 0) {
                  round.queue.serving = true;
                  round.queue.walker = null;
                  round.waiting = false;
                  const arrived = arrivePatrolStop(round.patroller, to);
                  if (arrived) {
                    round.patroller = arrived.patroller;
                    applyStopArrival(round, arrived.arrived);
                    const stop = round.points[arrived.arrived];
                    if (stop?.clip) busy(round, stop.clip, stop.faces, false);
                  }
                } else {
                  // Waiting in line behind the front of the queue: stand idle and face the front (#583).
                  round.waiting = true;
                  renderer.turnToward?.(round.hotspot, walk.from(round.queue.front));
                }
              }
              continue;
            }
          }
        }

        const step = patrolStep(round.patroller, dtMs, othersThan(round));
        if (round.queue?.serving && (step.walking || step.done)) {
          queues = leaveQueue(queues, round.hotspot, round.queue.key);
          round.queue = undefined;
        }
        if (step.done) {
          round.patroller = step.patroller;
          for (const point of step.arrived) {
            applyStopArrival(round, point);
          }
          round.waiting = false;
          if (round.walking) {
            round.walking = false;
            renderer.play(round.hotspot, 'idle');
          }
          if (round.visitor) {
            startLeaving(round, round.visitor);
          }
          continue;
        }
        if (step.walking && round.diningPlace !== undefined) {
          stopDining(round);
        }
        if (step.walking && round.seat !== undefined) {
          round.seat = undefined;
          if (round.claimedSeat !== undefined) {
            seatClaims = releaseSeats(seatClaims, [round.hotspot]);
            round.claimedSeat = undefined;
          }
          round.upAt = clock + STAND_MS;
          renderer.sit?.(round.hotspot, null);
          continue;
        }
        const from = round.patroller.at;
        round.patroller = step.patroller;
        const to = step.patroller.at;
        if (from.x !== to.x || from.y !== to.y) renderer.moveEntity(round.hotspot, walk.from(from), walk.from(to), 0);
        round.waiting = Boolean(step.waiting);
        if (step.walking !== round.walking) {
          round.walking = step.walking;
          round.idleAt = 0;
          round.nextBusy = 0;
          round.handsUntil = 0;
          renderer.play(round.hotspot, step.walking ? 'walk' : 'idle');
        }
        for (const point of step.arrived) {
          applyStopArrival(round, point);
        }
        const point = round.points[step.patroller.point];
        let stopSeat = point?.seat;
        if (stopSeat === undefined && point?.seats && point.seats.length > 0 && !round.walking && !step.waiting && round.seat === undefined) {
          const claimed = claimSeat(
            seatClaims,
            point.seats,
            round.hotspot,
            errandSeed(baseSeed(), round.character, round.visitIndex + step.patroller.point, clock),
          );
          seatClaims = claimed.claims;
          if (claimed.seat !== null) {
            round.claimedSeat = claimed.seat;
            stopSeat = claimed.seat;
          }
        }
        if (!round.walking && !step.waiting && stopSeat !== undefined && round.seat !== stopSeat) {
          round.seat = stopSeat;
          renderer.sit?.(round.hotspot, stopSeat);
          if (point?.orders && point.orders.length > 0) {
            const explicitClip = point.clip && (SEATED_CLIPS as readonly string[]).includes(point.clip) ? (point.clip as SeatedClip) : undefined;
            startDining(round, seatPlace(stopSeat, point.place), point.orders, point.consumeMs, explicitClip);
          } else if (point?.clip) {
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
