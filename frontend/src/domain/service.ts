import type { Facing, ObjectId, PlaceId, PropState, SeatedClip } from './content';
import { type FloorPoint, insideObstacle, insidePolygon, segmentFree, smoothPath, walkPath } from './geometry';
import {
  checkSteerProgress,
  clearanceFrom,
  GIVE_WAY_MS,
  MAX_STEER_MS,
  mustLetPass,
  otherAt,
  type OtherWalker,
  someonePassing,
  steerStep,
} from './giveway';
import { easedSpeed, groundLength, ROUND_RADIUS, stepToward } from './pace';
import { type Gait, groundSpaceOf } from './patrol';
import type { PropTable } from './props';

/**
 * Pure presentation scheduling for table and bar service (schema 1.59, #582): customers open
 * orders once seated or at the bar, and servers deterministically pick open orders in arrival
 * order, else collect empties from tables back to `back`, else stand idle. Never saved; resets on
 * room entry.
 */

/** Default time (ms) for an ordered prop to go `full -> half -> empty` when `consumeMs` is omitted. */
export const DEFAULT_CONSUME_MS = 20_000;

/** Default number of items carried on one trip when a server uses a `tray` without an explicit `capacity`. */
export const DEFAULT_TRAY_CAPACITY = 2;

/** Brief pause (ms) at pickup, handover (`give`) and drop-off stations (matches `ONCE_MS`). */
export const SERVICE_ACTION_MS = 600;

/** Food keywords used to pick `eat` vs `drink` when a customer stop gives no explicit seated `clip`. */
const FOOD_WORDS =
  /(?:^|[-_])(plate|chips|stew|food|pie|meal|soup|burger|cake|dish|bowl|sandwich|fries|bread|cheese|steak|roast|salad|snack|noodles|pasta|curry)(?:$|[-_])/i;

/** The seated eating/drinking clip for an ordered object (`explicit` wins if provided). */
export function consumeClip(object: ObjectId, explicit?: SeatedClip): SeatedClip {
  if (explicit !== undefined) return explicit;
  return FOOD_WORDS.test(object) ? 'eat' : 'drink';
}

export type OrderStatus = 'open' | 'claimed' | 'served';

/** One item ordered by a seated or leaning customer. */
export interface ServiceOrder {
  readonly id: number;
  /** Hotspot id of the customer who placed the order. */
  readonly customer: string;
  /** Table or bar `place_<id>` where the item is delivered. */
  readonly place: PlaceId;
  readonly object: ObjectId;
  readonly consumeMs: number;
  /** Clock time (ms) when the order opened, used for deterministic FIFO ordering. */
  readonly openedAt: number;
  readonly status: OrderStatus;
  /** Hotspot id of the server currently carrying this order (when `status === 'claimed'`). */
  readonly server?: string;
}

/** Active customer queue (supports multi-item `orders` served course by course on the same place). */
export interface CustomerOrderState {
  readonly customer: string;
  readonly place: PlaceId;
  readonly orders: readonly ObjectId[];
  readonly nextIndex: number;
  readonly consumeMs: number;
}

/** Immutable configuration of one server in walk-space coordinates. */
export interface ServerConfig {
  readonly id: string;
  readonly idleAt: FloorPoint;
  readonly idleFaces?: Facing;
  readonly fromAt: FloorPoint;
  readonly fromPlace?: PlaceId;
  readonly fromFaces?: Facing;
  readonly backAt: FloorPoint;
  readonly backPlace?: PlaceId;
  readonly backFaces?: Facing;
  readonly tables: readonly PlaceId[];
  /** Walk target (in walk space) for each place in `tables`. */
  readonly tableAt: Readonly<Record<PlaceId, FloorPoint>>;
  readonly tableFaces?: Readonly<Record<PlaceId, Facing>>;
  readonly tray?: ObjectId;
  readonly capacity: number;
  readonly floor: readonly FloorPoint[];
  readonly obstacles: readonly (readonly FloorPoint[])[];
  readonly gait: Gait;
}

/** The next job selected by the pure deterministic scheduler. */
export type ChosenJob =
  | { readonly kind: 'deliver'; readonly orderIds: readonly number[] }
  | { readonly kind: 'clear'; readonly places: readonly PlaceId[] }
  | { readonly kind: 'idle' };

/** The active job a server is executing. */
export type ServerJob =
  | { readonly kind: 'deliver'; readonly orderIds: readonly number[] }
  | { readonly kind: 'clear'; readonly places: readonly PlaceId[]; readonly collected: number };

export type ServerPhase =
  | 'idle'
  | 'toIdle'
  | 'toPickup'
  | 'pickingUp'
  | 'toDeliver'
  | 'delivering'
  | 'toCollect'
  | 'collecting'
  | 'toReturn'
  | 'returning';

/** Full immutable state of one server. */
export interface ServerState {
  readonly config: ServerConfig;
  readonly phase: ServerPhase;
  readonly job: ServerJob | null;
  readonly at: FloorPoint;
  readonly route: readonly FloorPoint[];
  readonly pauseLeft: number;
  readonly holding: { readonly object: ObjectId; readonly state?: PropState } | null;
  readonly speed: number;
  readonly velocity: FloorPoint;
  readonly waited: number;
  readonly bestDist: number;
  readonly replanned: boolean;
  readonly yielded: boolean;
  /** Target order id currently walked toward in `toDeliver`, to detect cancellation/retarget. */
  readonly targetOrderId?: number | undefined;
  /** Target place currently walked toward in `toCollect`, to detect already-cleared places. */
  readonly targetPlace?: PlaceId | undefined;
}

/** Presentation actions emitted by `stepServer` for `app/patrol.ts` to apply to `PropTable` and `Renderer`. */
export type ServiceAction =
  | { readonly type: 'hold'; readonly server: string; readonly object: ObjectId | null; readonly state?: PropState }
  | { readonly type: 'face'; readonly server: string; readonly customer?: string; readonly place?: PlaceId; readonly faces?: Facing }
  | { readonly type: 'clip'; readonly server: string; readonly clip: 'give' | 'pickup' }
  | {
      readonly type: 'putDown';
      readonly server: string;
      readonly place: PlaceId;
      readonly object: ObjectId;
      readonly state: PropState;
      readonly becomes: PropState;
      readonly afterMs: number;
      readonly customer: string;
    }
  | { readonly type: 'pickUp'; readonly server: string; readonly place: PlaceId }
  | { readonly type: 'putAway'; readonly server: string };

/** Complete room table-service state (presentation-only, never saved). */
export interface ServiceState {
  readonly nextOrderId: number;
  readonly customers: Readonly<Record<string, CustomerOrderState>>;
  readonly orders: readonly ServiceOrder[];
  /** Table places currently claimed for empty collection, mapped to server hotspot id. */
  readonly claimedClears: Readonly<Record<PlaceId, string>>;
  readonly servers: Readonly<Record<string, ServerState>>;
}

export interface ServiceStep {
  readonly state: ServiceState;
  readonly walking: boolean;
  readonly waiting: boolean;
  readonly actions: readonly ServiceAction[];
}

const ZERO: FloorPoint = { x: 0, y: 0 };
const ARRIVE_EPS = 1e-4;
const distance = (a: FloorPoint, b: FloorPoint) => Math.hypot(a.x - b.x, a.y - b.y);

/** Creates an empty table-service state on room entry. */
export function emptyService(): ServiceState {
  return {
    nextOrderId: 1,
    customers: {},
    orders: [],
    claimedClears: {},
    servers: {},
  };
}

/** Registers a server starting idle at `config.idleAt`. */
export function addServer(state: ServiceState, config: ServerConfig): ServiceState {
  const server: ServerState = {
    config,
    phase: 'idle',
    job: null,
    at: { ...config.idleAt },
    route: [],
    pauseLeft: 0,
    holding: null,
    speed: 0,
    velocity: ZERO,
    waited: 0,
    bestDist: Infinity,
    replanned: false,
    yielded: false,
  };
  return {
    ...state,
    servers: { ...state.servers, [config.id]: server },
  };
}

/** Removes a server (e.g. when taken over by a cutscene `move`), releasing any orders or empties it had claimed. */
export function removeServer(state: ServiceState, serverId: string): ServiceState {
  if (!Object.hasOwn(state.servers, serverId)) return state;
  const servers = { ...state.servers };
  delete servers[serverId];
  const orders = state.orders.map((order): ServiceOrder => {
    if (order.status !== 'claimed' || order.server !== serverId) return order;
    const { server: _dropped, ...rest } = order;
    return { ...rest, status: 'open' };
  });
  const claimedClears: Record<PlaceId, string> = {};
  for (const [place, owner] of Object.entries(state.claimedClears)) {
    if (owner !== serverId) claimedClears[place] = owner;
  }
  return { ...state, servers, orders, claimedClears };
}

/**
 * Suspends a server (e.g. when a visiting server leaves the room or goes offstage): releases any
 * orders or empties it had claimed, drops its held item/tray, resets it to `idle`, and optionally
 * updates its floor position so returning from a visit never teleports back to stale coordinates.
 */
export function suspendServer(state: ServiceState, serverId: string, at?: FloorPoint): ServiceState {
  const srv = Object.hasOwn(state.servers, serverId) ? state.servers[serverId] : undefined;
  if (!srv) return state;
  const orders = state.orders.map((order): ServiceOrder => {
    if (order.status !== 'claimed' || order.server !== serverId) return order;
    const { server: _dropped, ...rest } = order;
    return { ...rest, status: 'open' };
  });
  const claimedClears: Record<PlaceId, string> = {};
  for (const [place, owner] of Object.entries(state.claimedClears)) {
    if (owner !== serverId) claimedClears[place] = owner;
  }
  const reset: ServerState = {
    ...srv,
    phase: 'idle',
    at: at ? { ...at } : { ...srv.at },
    route: [],
    job: null,
    holding: null,
    pauseLeft: 0,
    speed: 0,
    velocity: ZERO,
    waited: 0,
    bestDist: Infinity,
    replanned: false,
    yielded: false,
    targetOrderId: undefined,
    targetPlace: undefined,
  };
  return {
    ...state,
    servers: { ...state.servers, [serverId]: reset },
    orders,
    claimedClears,
  };
}

/** Updates an idle server's position (e.g. when a visiting server finishes walking back in). */
export function syncServerAt(state: ServiceState, serverId: string, at: FloorPoint): ServiceState {
  const srv = Object.hasOwn(state.servers, serverId) ? state.servers[serverId] : undefined;
  if (!srv) return state;
  return {
    ...state,
    servers: {
      ...state.servers,
      [serverId]: {
        ...srv,
        at: { ...at },
        route: [],
        speed: 0,
        velocity: ZERO,
      },
    },
  };
}

/**
 * Opens an order for a customer who has sat down or arrived at the bar. If the customer already
 * has an active order entry for this visit, returns `state` unchanged.
 */
export function openCustomerOrder(
  state: ServiceState,
  customer: string,
  place: PlaceId,
  items: readonly ObjectId[],
  consumeMs: number = DEFAULT_CONSUME_MS,
  nowMs = 0,
): ServiceState {
  if (items.length === 0 || Object.hasOwn(state.customers, customer)) return state;
  const duration = consumeMs > 0 ? consumeMs : DEFAULT_CONSUME_MS;
  const first: ServiceOrder = {
    id: state.nextOrderId,
    customer,
    place,
    object: items[0]!,
    consumeMs: duration,
    openedAt: nowMs,
    status: 'open',
  };
  return {
    ...state,
    nextOrderId: state.nextOrderId + 1,
    customers: {
      ...state.customers,
      [customer]: {
        customer,
        place,
        orders: [...items],
        nextIndex: 1,
        consumeMs: duration,
      },
    },
    orders: [...state.orders, first],
  };
}

/**
 * Advances multi-item customer orders: when a seated customer has another item queued and their
 * place is now free (previous item cleared) with no open/claimed order, opens the next item.
 */
export function advanceCustomerOrders(state: ServiceState, props: PropTable, nowMs: number): ServiceState {
  let nextState = state;
  for (const customer of Object.values(state.customers)) {
    if (customer.nextIndex >= customer.orders.length) continue;
    if (Object.hasOwn(props, customer.place)) continue;
    const hasPending = nextState.orders.some(
      (o) => o.customer === customer.customer && (o.status === 'open' || o.status === 'claimed'),
    );
    if (hasPending) continue;
    const nextItem = customer.orders[customer.nextIndex]!;
    const order: ServiceOrder = {
      id: nextState.nextOrderId,
      customer: customer.customer,
      place: customer.place,
      object: nextItem,
      consumeMs: customer.consumeMs,
      openedAt: nowMs,
      status: 'open',
    };
    nextState = {
      ...nextState,
      nextOrderId: nextState.nextOrderId + 1,
      customers: {
        ...nextState.customers,
        [customer.customer]: { ...customer, nextIndex: customer.nextIndex + 1 },
      },
      orders: [...nextState.orders, order],
    };
  }
  return nextState;
}

/**
 * Cancels all open/claimed orders for a customer who stands up or leaves the room. Also strips the
 * cancelled order ids from any server's active delivery batch so nothing ever deadlocks.
 */
export function cancelCustomerOrder(state: ServiceState, customer: string): ServiceState {
  const hasCustomer = Object.hasOwn(state.customers, customer);
  const cancelledIds = new Set<number>();
  const remainingOrders: ServiceOrder[] = [];
  for (const order of state.orders) {
    if (order.customer === customer) {
      cancelledIds.add(order.id);
    } else {
      remainingOrders.push(order);
    }
  }
  if (!hasCustomer && cancelledIds.size === 0) return state;

  const customers = { ...state.customers };
  delete customers[customer];

  let serversChanged = false;
  const servers: Record<string, ServerState> = { ...state.servers };
  if (cancelledIds.size > 0) {
    for (const [id, srv] of Object.entries(state.servers)) {
      if (srv.job?.kind !== 'deliver') continue;
      const filtered = srv.job.orderIds.filter((oid) => !cancelledIds.has(oid));
      if (filtered.length !== srv.job.orderIds.length) {
        serversChanged = true;
        servers[id] = {
          ...srv,
          job: { kind: 'deliver', orderIds: filtered },
        };
      }
    }
  }

  return {
    ...state,
    customers,
    orders: remainingOrders,
    ...(serversChanged && { servers }),
  };
}

/**
 * Pure deterministic job choice for `server`:
 * 1. Open orders on this server's `tables` whose place is currently free, in FIFO arrival order
 *    (`openedAt`, then `id`), up to `server.capacity` (at most one per distinct place).
 * 2. Else empty props (`state === 'empty'`, timer finished) on this server's `tables` not already
 *    claimed by another server — prioritizing places that have a waiting open order, then
 *    longest-standing `elapsedMs`, then `tables` order — up to `server.capacity`.
 * 3. Else idle.
 */
export function chooseServerJob(
  server: Pick<ServerConfig, 'id' | 'tables' | 'capacity'>,
  state: Pick<ServiceState, 'orders' | 'claimedClears'>,
  props: PropTable,
): ChosenJob {
  const tableSet = new Set(server.tables);
  const capacity = Math.max(1, server.capacity);

  // 1. Deliverable open orders in FIFO arrival order.
  const openOrders = state.orders
    .filter((o) => o.status === 'open' && tableSet.has(o.place) && !Object.hasOwn(props, o.place))
    .sort((a, b) => a.openedAt - b.openedAt || a.id - b.id);

  if (openOrders.length > 0) {
    const orderIds: number[] = [];
    const seenPlaces = new Set<PlaceId>();
    for (const order of openOrders) {
      if (seenPlaces.has(order.place)) continue;
      seenPlaces.add(order.place);
      orderIds.push(order.id);
      if (orderIds.length >= capacity) break;
    }
    return { kind: 'deliver', orderIds };
  }

  // 2. Empty props on tables not already claimed by another server.
  const blockedPlaces = new Set(
    state.orders.filter((o) => o.status === 'open' && tableSet.has(o.place)).map((o) => o.place),
  );
  const emptyCandidates: { place: PlaceId; blocked: boolean; elapsedMs: number; index: number }[] = [];
  server.tables.forEach((place, index) => {
    const prop = Object.hasOwn(props, place) ? props[place] : undefined;
    if (!prop || prop.state !== 'empty' || prop.becomes !== undefined) return;
    if (Object.hasOwn(state.claimedClears, place)) return;
    emptyCandidates.push({
      place,
      blocked: blockedPlaces.has(place),
      elapsedMs: prop.elapsedMs,
      index,
    });
  });

  if (emptyCandidates.length > 0) {
    emptyCandidates.sort(
      (a, b) =>
        Number(b.blocked) - Number(a.blocked) ||
        b.elapsedMs - a.elapsedMs ||
        a.index - b.index,
    );
    return {
      kind: 'clear',
      places: emptyCandidates.slice(0, capacity).map((c) => c.place),
    };
  }

  // 3. Nothing to do: stand idle.
  return { kind: 'idle' };
}

/** Route from `from` to `to`: around floor dents and static obstacles when both are on the walkable floor, else straight (behind the bar). */
function way(config: ServerConfig, from: FloorPoint, to: FloorPoint): FloorPoint[] {
  if (distance(from, to) <= ARRIVE_EPS) return [];
  const walkable = config.floor.length >= 3 && insidePolygon(from, config.floor) && insidePolygon(to, config.floor);
  if (!walkable) return [{ ...to }];
  const corners = walkPath(from, to, config.floor, config.obstacles);
  return config.gait.ease ? smoothPath(from, corners, config.floor, config.obstacles, ROUND_RADIUS, config.gait.space) : corners;
}

/** Walks `srv` along `srv.route` by `dtMs` with local avoidance (#521), returning updated kinematics and whether it reached the end. */
function stepWalk(
  srv: ServerState,
  dtMs: number,
  others: readonly OtherWalker[],
): { server: ServerState; arrived: boolean; waiting: boolean } {
  if (srv.route.length === 0) {
    return {
      server: { ...srv, speed: 0, velocity: ZERO, waited: 0, bestDist: Infinity, replanned: false, yielded: false },
      arrived: true,
      waiting: false,
    };
  }

  const { config } = srv;
  const ground = groundSpaceOf(config.gait);
  let at = srv.at;
  let route = [...srv.route];
  let speed = srv.speed;
  let velocity = srv.velocity;
  let waited = srv.waited;
  let bestDist = srv.bestDist;
  let replanned = srv.replanned;
  let yielded = srv.yielded;

  const end0 = route.at(-1)!;
  const onWalkable = config.floor.length >= 3 && insidePolygon(at, config.floor) && insidePolygon(end0, config.floor);
  const steerFloor = onWalkable ? config.floor : [];
  const steerObstacles = onWalkable ? config.obstacles : [];

  if (yielded && mustLetPass(at, others, ground)) {
    return { server: { ...srv, speed: 0, velocity: ZERO }, arrived: false, waiting: true };
  }
  let remainMs = dtMs;
  if (others.length > 0 && !yielded && route.length > 0) {
    let left = dtMs;
    const maxGuards = Math.max(4 * route.length + 8, Math.ceil(left / MAX_STEER_MS) * 4 + 16);
    for (let guard = 0; left > 1e-6 && route.length > 0 && guard < maxGuards; guard++) {
      const chunk = Math.min(left, MAX_STEER_MS);
      if (speed === 0 && waited < GIVE_WAY_MS && someonePassing(at, others, ground)) {
        waited += chunk;
        return {
          server: { ...srv, at, route, speed: 0, velocity: ZERO, waited, bestDist, replanned, yielded },
          arrived: false,
          waiting: true,
        };
      }
      const end = route.at(-1)!;
      const inFloor = steerFloor.length >= 3 && insidePolygon(at, steerFloor);
      const blocking = steerObstacles.filter((o) => !insideObstacle(at, o) && !insideObstacle(end, o));

      if (inFloor) {
        while (route.length > 1) {
          if (!segmentFree(at, route[1]!, steerFloor, blocking)) break;
          const dHere = distance(at, route[0]!);
          const dAfter = distance(at, route[1]!);
          const dSeg = distance(route[0]!, route[1]!);
          if (dAfter < dSeg || dHere < 15) route.shift();
          else break;
        }
        if (!segmentFree(at, route[0]!, steerFloor, blocking) && insidePolygon(end, steerFloor)) {
          const nearAt = { x: at.x + (route[0]!.x - at.x) * 1e-3, y: at.y + (route[0]!.y - at.y) * 1e-3 };
          if (!insidePolygon(nearAt, steerFloor) || !segmentFree(nearAt, route[0]!, steerFloor, blocking)) {
            route = way(config, at, end);
            if (route.length === 0) break;
          }
        }
      }
      while (route.length > 1 && distance(at, route[0]!) < 1e-6) route.shift();

      const pace = config.gait.ease ? easedSpeed(speed, config.gait.pace, groundLength(at, route, config.gait.space), chunk) : config.gait.pace;
      const res = steerStep({
        at,
        target: route[0]!,
        goal: end,
        speed: pace,
        dtMs: chunk,
        velocity,
        others,
        floor: steerFloor,
        obstacles: steerObstacles,
        space: config.gait.space,
        ground,
      });

      const check = checkSteerProgress(at, route, res, chunk, { waited, bestDist }, ground);
      waited = check.waited;
      bestDist = check.bestDist;

      if (check.action === 'wait') {
        return {
          server: { ...srv, at, route, speed: 0, velocity: ZERO, waited, bestDist, replanned, yielded },
          arrived: false,
          waiting: true,
        };
      }
      if (check.action === 'giveUp') {
        if (!replanned && inFloor && insidePolygon(end, steerFloor)) {
          const round = others.map((o) => clearanceFrom(at, otherAt(o))).filter((z): z is FloorPoint[] => z !== null);
          if (round.length > 0) {
            const raw = walkPath(at, end, config.floor, [...config.obstacles, ...round]);
            const detourEnd = raw.at(-1);
            if (detourEnd && distance(detourEnd, end) <= 1e-3) {
              const detour = config.gait.ease
                ? smoothPath(at, raw, config.floor, [...config.obstacles, ...round], ROUND_RADIUS, config.gait.space)
                : raw;
              return {
                server: { ...srv, at, route: detour, speed: 0, velocity: ZERO, waited: 0, bestDist: Infinity, replanned: true, yielded: false },
                arrived: false,
                waiting: true,
              };
            }
          }
        }
        yielded = true;
        waited = GIVE_WAY_MS;
        break;
      }

      at = res.at;
      velocity = res.velocity;
      speed = pace;
      if (!res.there) {
        left -= chunk;
        continue;
      }
      left -= pace > 0 ? Math.min(chunk, (res.used / pace) * 1000) : chunk;
      route.shift();
    }

    if (route.length === 0) {
      return {
        server: { ...srv, at, route: [], speed: 0, velocity: ZERO, waited: 0, bestDist: Infinity, replanned: false, yielded: false },
        arrived: true,
        waiting: false,
      };
    }
    if (!yielded) {
      return {
        server: { ...srv, at, route, speed, velocity, waited, bestDist, replanned, yielded },
        arrived: false,
        waiting: false,
      };
    }
    remainMs = left;
  }

  if (route.length > 0 && steerFloor.length >= 3 && insidePolygon(at, steerFloor)) {
    const end = route.at(-1)!;
    const blocking = steerObstacles.filter((o) => !insideObstacle(at, o) && !insideObstacle(end, o));
    if (!segmentFree(at, route[0]!, steerFloor, blocking) && insidePolygon(end, steerFloor)) {
      route = way(config, at, end);
    }
  }

  const nextSpeed = config.gait.ease ? easedSpeed(speed, config.gait.pace, groundLength(at, route, config.gait.space), remainMs) : config.gait.pace;
  let reach = (nextSpeed * remainMs) / 1000;
  let prev = at;
  while (route.length > 0) {
    const step = stepToward(at, route[0]!, reach, config.gait.space);
    prev = at;
    at = step.at;
    if (!step.there) {
      const dt = remainMs / 1000;
      const a = ground.from(prev);
      const b = ground.from(at);
      velocity = dt > 1e-9 ? { x: (b.x - a.x) / dt, y: (b.y - a.y) / dt } : ZERO;
      return {
        server: { ...srv, at, route, speed: nextSpeed, velocity, waited, bestDist, replanned, yielded },
        arrived: false,
        waiting: false,
      };
    }
    reach -= step.used;
    route.shift();
  }
  return {
    server: { ...srv, at, route: [], speed: 0, velocity: ZERO, waited: 0, bestDist: Infinity, replanned: false, yielded: false },
    arrived: true,
    waiting: false,
  };
}

/** Creates a walking `ServerState` heading to `goal` in `phase`. */
function headTo(
  srv: ServerState,
  phase: ServerPhase,
  goal: FloorPoint,
  extra?: Partial<Pick<ServerState, 'job' | 'targetOrderId' | 'targetPlace' | 'holding'>>,
): ServerState {
  return {
    ...srv,
    ...extra,
    phase,
    route: way(srv.config, srv.at, goal),
    pauseLeft: 0,
    speed: 0,
    velocity: ZERO,
    waited: 0,
    bestDist: Infinity,
    replanned: false,
    yielded: false,
  };
}

/** Helper to update one server inside `ServiceState`. */
function withServer(state: ServiceState, srv: ServerState): ServiceState {
  return {
    ...state,
    servers: { ...state.servers, [srv.config.id]: srv },
  };
}

/** Helper to release clear claims for `places` owned by `serverId`. */
function releaseClears(state: ServiceState, serverId: string, places: readonly PlaceId[]): ServiceState {
  const drop = new Set(places);
  let changed = false;
  const next: Record<PlaceId, string> = {};
  for (const [place, owner] of Object.entries(state.claimedClears)) {
    if (owner === serverId && drop.has(place)) {
      changed = true;
      continue;
    }
    next[place] = owner;
  }
  return changed ? { ...state, claimedClears: next } : state;
}

/** Starts a chosen job on `srv` (claiming its orders or clear places in `state`). */
function beginJob(state: ServiceState, srv: ServerState, chosen: ChosenJob): ServiceState {
  if (chosen.kind === 'deliver') {
    const claimSet = new Set(chosen.orderIds);
    const orders = state.orders.map((o): ServiceOrder =>
      claimSet.has(o.id) ? { ...o, status: 'claimed', server: srv.config.id } : o,
    );
    const nextSrv = headTo(srv, 'toPickup', srv.config.fromAt, {
      job: { kind: 'deliver', orderIds: chosen.orderIds },
      targetOrderId: undefined,
      targetPlace: undefined,
    });
    return withServer({ ...state, orders }, nextSrv);
  }
  if (chosen.kind === 'clear') {
    const claimedClears: Record<PlaceId, string> = { ...state.claimedClears };
    for (const place of chosen.places) claimedClears[place] = srv.config.id;
    const firstPlace = chosen.places[0]!;
    const goal = srv.config.tableAt[firstPlace] ?? srv.config.idleAt;
    const nextSrv = headTo(srv, 'toCollect', goal, {
      job: { kind: 'clear', places: chosen.places, collected: 0 },
      targetOrderId: undefined,
      targetPlace: firstPlace,
    });
    return withServer({ ...state, claimedClears }, nextSrv);
  }
  // Idle: if not at idleAt, walk back there; else stay idle.
  if (distance(srv.at, srv.config.idleAt) > ARRIVE_EPS) {
    return withServer(
      state,
      headTo(srv, 'toIdle', srv.config.idleAt, { job: null, targetOrderId: undefined, targetPlace: undefined }),
    );
  }
  return withServer(state, {
    ...srv,
    phase: 'idle',
    job: null,
    route: [],
    pauseLeft: 0,
    speed: 0,
    velocity: ZERO,
    targetOrderId: undefined,
    targetPlace: undefined,
  });
}

/** Looks up an order by id in `state.orders`. */
function findOrder(state: ServiceState, id: number): ServiceOrder | undefined {
  return state.orders.find((o) => o.id === id);
}

/**
 * Advances one server by `dtMs` against the current `props` and `others` (for local avoidance).
 * Pure and deterministic: returns the next `ServiceState`, whether the server is currently
 * walking/waiting, and the ordered presentation actions to execute.
 */
export function stepServer(
  state: ServiceState,
  serverId: string,
  dtMs: number,
  props: PropTable,
  others: readonly OtherWalker[] = [],
): ServiceStep {
  const initial = state.servers[serverId];
  if (!initial) return { state, walking: false, waiting: false, actions: [] };

  let cur = state;
  let srv = initial;
  const dt = Math.max(0, dtMs);
  const actions: ServiceAction[] = [];

  const setIdleOrNext = () => {
    const chosen = chooseServerJob(srv.config, cur, props);
    cur = beginJob(cur, srv, chosen);
    srv = cur.servers[serverId]!;
    if (srv.phase === 'idle' && srv.config.idleFaces !== undefined) {
      actions.push({ type: 'face', server: serverId, faces: srv.config.idleFaces });
    }
  };

  // When idle or walking back to idle, check immediately if a real job has appeared.
  if (srv.phase === 'idle' || srv.phase === 'toIdle') {
    const chosen = chooseServerJob(srv.config, cur, props);
    if (chosen.kind !== 'idle') {
      cur = beginJob(cur, srv, chosen);
      srv = cur.servers[serverId]!;
    }
  }

  // Handle transitions cleanly; allow immediate zero-distance transitions in a bounded loop.
  for (let step = 0; step < 6; step++) {
    switch (srv.phase) {
      case 'idle':
        return { state: cur, walking: false, waiting: false, actions };

      case 'toIdle': {
        const walked = stepWalk(srv, dt, others);
        srv = walked.server;
        if (!walked.arrived) {
          cur = withServer(cur, srv);
          return { state: cur, walking: !walked.waiting, waiting: walked.waiting, actions };
        }
        srv = { ...srv, phase: 'idle', route: [], speed: 0, velocity: ZERO };
        cur = withServer(cur, srv);
        if (srv.config.idleFaces !== undefined) {
          actions.push({ type: 'face', server: serverId, faces: srv.config.idleFaces });
        }
        return { state: cur, walking: false, waiting: false, actions };
      }

      case 'toPickup': {
        const validIds =
          srv.job?.kind === 'deliver'
            ? srv.job.orderIds.filter((oid) => findOrder(cur, oid)?.status === 'claimed')
            : [];
        if (validIds.length === 0) {
          srv = { ...srv, job: null };
          setIdleOrNext();
          if (srv.phase === 'idle') return { state: cur, walking: false, waiting: false, actions };
          continue;
        }
        const walked = stepWalk(srv, dt, others);
        srv = walked.server;
        if (!walked.arrived) {
          cur = withServer(cur, srv);
          return { state: cur, walking: !walked.waiting, waiting: walked.waiting, actions };
        }
        // Arrived at `from`: top up tray with any additional open orders up to capacity (still FIFO).
        let batchIds = [...validIds];
        if (batchIds.length < srv.config.capacity) {
          const tableSet = new Set(srv.config.tables);
          const takenPlaces = new Set(
            batchIds.map((oid) => findOrder(cur, oid)?.place).filter((p): p is PlaceId => p !== undefined),
          );
          const extra = cur.orders
            .filter(
              (o) =>
                o.status === 'open' &&
                tableSet.has(o.place) &&
                !Object.hasOwn(props, o.place) &&
                !takenPlaces.has(o.place),
            )
            .sort((a, b) => a.openedAt - b.openedAt || a.id - b.id);
          const newlyClaimed = new Set<number>();
          for (const order of extra) {
            if (batchIds.length >= srv.config.capacity) break;
            if (takenPlaces.has(order.place)) continue;
            takenPlaces.add(order.place);
            batchIds.push(order.id);
            newlyClaimed.add(order.id);
          }
          if (newlyClaimed.size > 0) {
            cur = {
              ...cur,
              orders: cur.orders.map((o): ServiceOrder =>
                newlyClaimed.has(o.id) ? { ...o, status: 'claimed', server: serverId } : o,
              ),
            };
          }
        }
        const firstOrder = findOrder(cur, batchIds[0]!)!;
        const heldObject = srv.config.tray ?? firstOrder.object;
        const heldState = srv.config.tray ? undefined : 'full';
        srv = {
          ...srv,
          phase: 'pickingUp',
          job: { kind: 'deliver', orderIds: batchIds },
          pauseLeft: SERVICE_ACTION_MS,
          holding: { object: heldObject, ...(heldState !== undefined && { state: heldState }) },
        };
        cur = withServer(cur, srv);
        actions.push({
          type: 'face',
          server: serverId,
          ...(srv.config.fromPlace !== undefined && { place: srv.config.fromPlace }),
          ...(srv.config.fromFaces !== undefined && { faces: srv.config.fromFaces }),
        });
        actions.push({
          type: 'hold',
          server: serverId,
          object: heldObject,
          ...(heldState !== undefined && { state: heldState }),
        });
        return { state: cur, walking: false, waiting: false, actions };
      }

      case 'pickingUp': {
        const validIds =
          srv.job?.kind === 'deliver'
            ? srv.job.orderIds.filter((oid) => findOrder(cur, oid)?.status === 'claimed')
            : [];
        if (validIds.length === 0) {
          // All customers left while picking up: put away right at `from` and re-pick.
          if (srv.holding) {
            actions.push({ type: 'putAway', server: serverId });
          }
          srv = { ...srv, holding: null, job: null, pauseLeft: 0 };
          setIdleOrNext();
          return { state: cur, walking: false, waiting: false, actions };
        }
        const pauseLeft = srv.pauseLeft - dt;
        if (pauseLeft > 0) {
          srv = { ...srv, pauseLeft, job: { kind: 'deliver', orderIds: validIds } };
          cur = withServer(cur, srv);
          return { state: cur, walking: false, waiting: false, actions };
        }
        const firstOrder = findOrder(cur, validIds[0]!)!;
        const goal = srv.config.tableAt[firstOrder.place] ?? srv.config.idleAt;
        srv = headTo(srv, 'toDeliver', goal, {
          job: { kind: 'deliver', orderIds: validIds },
          targetOrderId: firstOrder.id,
        });
        cur = withServer(cur, srv);
        if (srv.route.length === 0) continue;
        return { state: cur, walking: true, waiting: false, actions };
      }

      case 'toDeliver': {
        const validIds =
          srv.job?.kind === 'deliver'
            ? srv.job.orderIds.filter((oid) => findOrder(cur, oid)?.status === 'claimed')
            : [];
        if (validIds.length === 0) {
          // All orders were cancelled mid-walk: return held item/tray to `back` and put away.
          if (srv.holding) {
            srv = headTo(srv, 'toReturn', srv.config.backAt, {
              job: null,
              targetOrderId: undefined,
            });
            cur = withServer(cur, srv);
            if (srv.route.length === 0) continue;
            return { state: cur, walking: true, waiting: false, actions };
          }
          srv = { ...srv, job: null, targetOrderId: undefined };
          setIdleOrNext();
          return { state: cur, walking: false, waiting: false, actions };
        }
        const nextOrder = findOrder(cur, validIds[0]!)!;
        if (srv.targetOrderId !== nextOrder.id) {
          // Head order was cancelled; redirect immediately to the next order on the tray!
          const goal = srv.config.tableAt[nextOrder.place] ?? srv.config.idleAt;
          srv = headTo(srv, 'toDeliver', goal, {
            job: { kind: 'deliver', orderIds: validIds },
            targetOrderId: nextOrder.id,
          });
          cur = withServer(cur, srv);
          if (srv.route.length === 0) continue;
        }
        const walked = stepWalk(srv, dt, others);
        srv = walked.server;
        if (!walked.arrived) {
          cur = withServer(cur, srv);
          return { state: cur, walking: !walked.waiting, waiting: walked.waiting, actions };
        }
        // Arrived at the customer's table: turn to customer, play `give`, putDown prop.
        // Without a tray, handing over the last item empties the server's hands; with a tray,
        // the server keeps carrying the tray to clear nearby empties or return it to `back`.
        const restIds = validIds.slice(1);
        const orders = cur.orders.map((o): ServiceOrder =>
          o.id === nextOrder.id ? { ...o, status: 'served' } : o,
        );
        const dropHold = restIds.length === 0 && srv.config.tray === undefined;
        srv = {
          ...srv,
          phase: 'delivering',
          job: { kind: 'deliver', orderIds: restIds },
          pauseLeft: SERVICE_ACTION_MS,
          holding: dropHold ? null : srv.holding,
          targetOrderId: undefined,
        };
        cur = withServer({ ...cur, orders }, srv);
        actions.push({
          type: 'face',
          server: serverId,
          customer: nextOrder.customer,
          place: nextOrder.place,
          ...(srv.config.tableFaces?.[nextOrder.place] !== undefined && {
            faces: srv.config.tableFaces[nextOrder.place],
          }),
        });
        actions.push({ type: 'clip', server: serverId, clip: 'give' });
        actions.push({
          type: 'putDown',
          server: serverId,
          place: nextOrder.place,
          object: nextOrder.object,
          state: 'full',
          becomes: 'empty',
          afterMs: nextOrder.consumeMs,
          customer: nextOrder.customer,
        });
        if (dropHold) {
          actions.push({ type: 'hold', server: serverId, object: null });
        }
        return { state: cur, walking: false, waiting: false, actions };
      }

      case 'delivering': {
        const pauseLeft = srv.pauseLeft - dt;
        if (pauseLeft > 0) {
          srv = { ...srv, pauseLeft };
          cur = withServer(cur, srv);
          return { state: cur, walking: false, waiting: false, actions };
        }
        const validIds =
          srv.job?.kind === 'deliver'
            ? srv.job.orderIds.filter((oid) => findOrder(cur, oid)?.status === 'claimed')
            : [];
        if (validIds.length > 0) {
          const nextOrder = findOrder(cur, validIds[0]!)!;
          const goal = srv.config.tableAt[nextOrder.place] ?? srv.config.idleAt;
          srv = headTo(srv, 'toDeliver', goal, {
            job: { kind: 'deliver', orderIds: validIds },
            targetOrderId: nextOrder.id,
          });
          cur = withServer(cur, srv);
          if (srv.route.length === 0) continue;
          return { state: cur, walking: true, waiting: false, actions };
        }
        // Still holding a tray (finished deliveries) or leftover item after cancellation:
        // with a tray, bus any waiting empties on the way back; otherwise return to `back`.
        if (srv.holding) {
          if (srv.config.tray !== undefined) {
            const nextJob = chooseServerJob(srv.config, cur, props);
            if (nextJob.kind === 'clear') {
              cur = beginJob(cur, srv, nextJob);
              srv = cur.servers[serverId]!;
              if (srv.route.length === 0) continue;
              return { state: cur, walking: true, waiting: false, actions };
            }
          }
          srv = headTo(srv, 'toReturn', srv.config.backAt, { job: null });
          cur = withServer(cur, srv);
          if (srv.route.length === 0) continue;
          return { state: cur, walking: true, waiting: false, actions };
        }
        srv = { ...srv, job: null, pauseLeft: 0 };
        setIdleOrNext();
        return { state: cur, walking: srv.phase !== 'idle', waiting: false, actions };
      }

      case 'toCollect': {
        if (srv.job?.kind !== 'clear') {
          setIdleOrNext();
          return { state: cur, walking: false, waiting: false, actions };
        }
        const collectedSoFar = srv.job.collected;
        // Drop any places whose empty prop disappeared before we got there.
        const dropped: PlaceId[] = [];
        const stillEmpty: PlaceId[] = [];
        for (const place of srv.job.places) {
          const prop = Object.hasOwn(props, place) ? props[place] : undefined;
          if (prop && prop.state === 'empty' && prop.becomes === undefined) stillEmpty.push(place);
          else dropped.push(place);
        }
        if (dropped.length > 0) cur = releaseClears(cur, serverId, dropped);
        if (stillEmpty.length === 0) {
          if (collectedSoFar > 0 && srv.holding) {
            srv = headTo(srv, 'toReturn', srv.config.backAt, { job: null, targetPlace: undefined });
            cur = withServer(cur, srv);
            if (srv.route.length === 0) continue;
            return { state: cur, walking: true, waiting: false, actions };
          }
          srv = { ...srv, job: null, targetPlace: undefined };
          setIdleOrNext();
          return { state: cur, walking: srv.phase !== 'idle', waiting: false, actions };
        }
        const nextPlace = stillEmpty[0]!;
        if (srv.targetPlace !== nextPlace) {
          const goal = srv.config.tableAt[nextPlace] ?? srv.config.idleAt;
          srv = headTo(srv, 'toCollect', goal, {
            job: { kind: 'clear', places: stillEmpty, collected: collectedSoFar },
            targetPlace: nextPlace,
          });
          cur = withServer(cur, srv);
          if (srv.route.length === 0) continue;
        }
        const walked = stepWalk(srv, dt, others);
        srv = walked.server;
        if (!walked.arrived) {
          cur = withServer(cur, srv);
          return { state: cur, walking: !walked.waiting, waiting: walked.waiting, actions };
        }
        // Arrived at table: pick up the empty prop!
        const pickedProp = props[nextPlace]!;
        const restPlaces = stillEmpty.slice(1);
        const heldObject = srv.config.tray ?? pickedProp.object;
        const heldState = srv.config.tray ? undefined : 'empty';
        cur = releaseClears(cur, serverId, [nextPlace]);
        srv = {
          ...srv,
          phase: 'collecting',
          job: { kind: 'clear', places: restPlaces, collected: collectedSoFar + 1 },
          pauseLeft: SERVICE_ACTION_MS,
          holding: { object: heldObject, ...(heldState !== undefined && { state: heldState }) },
          targetPlace: undefined,
        };
        cur = withServer(cur, srv);
        actions.push({
          type: 'face',
          server: serverId,
          place: nextPlace,
          ...(srv.config.tableFaces?.[nextPlace] !== undefined && {
            faces: srv.config.tableFaces[nextPlace],
          }),
        });
        actions.push({ type: 'clip', server: serverId, clip: 'pickup' });
        actions.push({ type: 'pickUp', server: serverId, place: nextPlace });
        actions.push({
          type: 'hold',
          server: serverId,
          object: heldObject,
          ...(heldState !== undefined && { state: heldState }),
        });
        return { state: cur, walking: false, waiting: false, actions };
      }

      case 'collecting': {
        const pauseLeft = srv.pauseLeft - dt;
        if (pauseLeft > 0) {
          srv = { ...srv, pauseLeft };
          cur = withServer(cur, srv);
          return { state: cur, walking: false, waiting: false, actions };
        }
        if (srv.job?.kind === 'clear' && srv.job.places.length > 0) {
          const nextPlace = srv.job.places[0]!;
          const goal = srv.config.tableAt[nextPlace] ?? srv.config.idleAt;
          srv = headTo(srv, 'toCollect', goal, { targetPlace: nextPlace });
          cur = withServer(cur, srv);
          if (srv.route.length === 0) continue;
          return { state: cur, walking: true, waiting: false, actions };
        }
        srv = headTo(srv, 'toReturn', srv.config.backAt, { job: null, targetPlace: undefined });
        cur = withServer(cur, srv);
        if (srv.route.length === 0) continue;
        return { state: cur, walking: true, waiting: false, actions };
      }

      case 'toReturn': {
        const walked = stepWalk(srv, dt, others);
        srv = walked.server;
        if (!walked.arrived) {
          cur = withServer(cur, srv);
          return { state: cur, walking: !walked.waiting, waiting: walked.waiting, actions };
        }
        srv = {
          ...srv,
          phase: 'returning',
          pauseLeft: SERVICE_ACTION_MS,
          holding: null,
        };
        cur = withServer(cur, srv);
        actions.push({
          type: 'face',
          server: serverId,
          ...(srv.config.backPlace !== undefined && { place: srv.config.backPlace }),
          ...(srv.config.backFaces !== undefined && { faces: srv.config.backFaces }),
        });
        actions.push({ type: 'putAway', server: serverId });
        return { state: cur, walking: false, waiting: false, actions };
      }

      case 'returning': {
        const pauseLeft = srv.pauseLeft - dt;
        if (pauseLeft > 0) {
          srv = { ...srv, pauseLeft };
          cur = withServer(cur, srv);
          return { state: cur, walking: false, waiting: false, actions };
        }
        srv = { ...srv, job: null, pauseLeft: 0 };
        setIdleOrNext();
        return { state: cur, walking: srv.phase !== 'idle', waiting: false, actions };
      }
    }
  }

  return { state: cur, walking: false, waiting: false, actions };
}
