import { type Command, type GameEvent, type GameState, toSave } from '../domain';
import type { FeedbackSender } from '../presentation/ui';
import type { Telemetry } from '../services/telemetry';
import type { GameSession } from './session';

/** How often a heartbeat of active play goes, with where the player is and the goals still open. */
export const HEARTBEAT_MS = 60_000;
/** Play counts as active while the page is shown and the player did something this recently. */
export const IDLE_MS = 90_000;
/** Open goals a heartbeat names at most. */
const GOALS = 15;
/** Recent actions a feedback report carries. */
const RECENT = 40;
/** An action's result is gathered for this long, or until the next action. */
export const SETTLE_MS = 4000;
/** Page errors reported at most per game. */
const ERRORS = 10;

/** How the game was started: a new game, a saved one, or a dev playtest preset. */
export type Start = 'new' | 'continue' | 'preset';

/** Events that change nothing a player would see as progress: not what an interaction came to. */
const QUIET = new Set<GameEvent['type']>([
  'moved',
  'entityMoved',
  'arrived',
  'turned',
  'faced',
  'expressed',
  'gestured',
  'performed',
  'held',
  'sounded',
  'musicChanged',
  'saved',
  'selected',
  'zoomed',
  'pulledBack',
  'hushed',
]);

/** A session event as a play event (kind and data), or null for one not worth keeping. */
export function playEvent(event: GameEvent): [string, Record<string, unknown>] | null {
  switch (event.type) {
    case 'roomChanged':
      return ['room', { room: event.room }];
    case 'worldChanged':
      return ['world', { world: event.world }];
    case 'actStarted':
      return ['act', { act: event.act }];
    case 'goalReached':
      return ['goal', { goal: event.goal, ...(event.completedBy && { by: event.completedBy }) }];
    case 'goalAdded':
      return ['goalAdded', { goal: event.goal }];
    case 'dayStarted':
      return ['day', { day: event.day }];
    case 'pickedUp':
      return ['pickUp', { item: event.item, hotspot: event.hotspot }];
    case 'itemAdded':
      return ['itemAdded', { item: event.item }];
    case 'conversationStarted':
      return ['talk', { character: event.character, ...(event.item && { item: event.item }) }];
    case 'fellBack':
      return ['aiFallback', { character: event.character }];
    case 'triggerFired':
      return ['trigger', { character: event.character, trigger: event.trigger }];
    case 'itemShown':
      return ['show', { character: event.character, item: event.item, fired: event.fired.length > 0 }];
    case 'dealRevealed':
      return ['dealRevealed', { character: event.character, deal: event.deal }];
    case 'dealGiven':
      return ['deal', { character: event.character, deal: event.deal }];
    case 'learned':
      return ['learned', { knowledge: event.knowledge }];
    case 'joinedBand':
      return ['band', { character: event.character, instrument: event.instrument, joined: true }];
    case 'leftBand':
      return ['band', { character: event.character, joined: false }];
    case 'rankChanged':
      return ['rank', { ranking: event.ranking, place: event.place }];
    case 'songComposed':
      return ['song', { ...(event.source && { source: event.source }), ...(event.score !== undefined && { score: event.score }) }];
    case 'stringsSolved':
      return ['stringsSolved', {}];
    case 'weekClosed':
      return ['week', { week: event.week }];
    case 'bandNamed':
      return ['bandNamed', {}];
    default:
      return null;
  }
}

/**
 * An action the player took (what they clicked, and with which item), or null. What came of it is
 * gathered from the events that follow: an item used on something that came to nothing but a
 * line is how a stuck player shows.
 */
export function playAction(command: Command, before: GameState): [string, Record<string, unknown>] | null {
  switch (command.type) {
    case 'activate':
      return ['interact', { hotspot: command.hotspot, ...(before.selected && { item: before.selected }) }];
    case 'combine':
      return ['combine', { item: command.item, on: command.on }];
    case 'useItem':
      return ['useItem', { item: command.item }];
    case 'askHint':
      return ['hint', { character: command.character, target: command.target }];
    case 'tieString':
      return ['tieString', { a: command.a, b: command.b }];
    default:
      return null;
  }
}

/** What an action came to: the kinds of the events past the quiet ones. */
export function cameOf(events: readonly GameEvent[]): GameEvent['type'][] {
  return events.map((e) => e.type).filter((t) => !QUIET.has(t));
}

/**
 * Follows a game's play for telemetry (telemetry spec): its start, what happens in it, what the
 * player does and with what result, a heartbeat of active play naming the goals still open, and
 * page errors. Returns the feedback sender for the Settings menu, which sends what the player
 * writes with where they are and their recent actions.
 */
export function trackPlay(
  session: GameSession,
  telemetry: Telemetry,
  start: Start,
  page: Window | null = typeof window === 'undefined' ? null : window,
): FeedbackSender {
  const recent: string[] = [];
  const note = (kind: string, data: Record<string, unknown>) => {
    telemetry.track(kind, data);
    recent.push(`${kind} ${JSON.stringify(data)}`);
    if (recent.length > RECENT) recent.shift();
  };
  const where = () => {
    const state = session.state;
    return {
      act: state.act,
      room: state.room,
      ...(state.day !== undefined && { day: state.day }),
      goals: session
        .openGoals()
        .slice(0, GOALS)
        .map((g) => g.id),
    };
  };
  const screen = () => ({
    w: page?.innerWidth ?? 0,
    h: page?.innerHeight ?? 0,
    touch: page?.matchMedia?.('(pointer: coarse)').matches ?? false,
    app: __APP__,
    dev: __DEV_SITE__,
  });

  let lastInput = Date.now();
  let activeMs = 0;
  /** The player's latest action, gathering what came of it until it settles. */
  let pending: { kind: string; data: Record<string, unknown>; came: Set<string>; at: number } | null = null;
  const settle = () => {
    if (!pending) return;
    note(pending.kind, { ...pending.data, came: [...pending.came].slice(0, 8) });
    pending = null;
  };

  telemetry.onLeave(settle);

  note('start', { mode: start, ...where(), ...screen() });
  session.subscribe((event) => {
    const play = playEvent(event);
    if (play) note(...play);
  });
  session.watchCommands((command, events, before) => {
    const now = Date.now();
    if (command.type !== 'tick') {
      settle();
      lastInput = now;
    }
    const action = playAction(command, before);
    if (action) pending = { kind: action[0], data: action[1], came: new Set(), at: now };
    if (!pending) return;
    for (const type of cameOf(events)) pending.came.add(type);
    if (now - pending.at > SETTLE_MS) settle();
  });

  if (page) {
    for (const type of ['pointerdown', 'keydown'] as const) page.addEventListener(type, () => (lastInput = Date.now()), true);
    page.setInterval(() => {
      const shown = page.document?.visibilityState !== 'hidden';
      if (!shown || Date.now() - lastInput > IDLE_MS) return;
      activeMs += HEARTBEAT_MS;
      // Not into the recent actions: a heartbeat is where the player is, not what they did.
      telemetry.track('active', { ...where(), mins: Math.round(activeMs / 60_000) });
    }, HEARTBEAT_MS);
    let errors = 0;
    const error = (message: string) => {
      if (++errors > ERRORS) return;
      note('error', { message: message.slice(0, 300), room: session.state.room });
    };
    page.addEventListener('error', (e) => error(e.message || 'error'));
    page.addEventListener('unhandledrejection', (e) => error(String((e as PromiseRejectionEvent).reason).slice(0, 300)));
  }

  return {
    sharing: () => telemetry.sharing(),
    setSharing: (on) => {
      telemetry.setSharing(on);
      if (on) note('sharingOn', {});
    },
    send: async (message, withGame) => {
      const context: Record<string, unknown> = { ...screen(), ua: page?.navigator?.userAgent ?? '' };
      if (withGame) {
        Object.assign(context, where(), {
          items: session.state.inventory.carried,
          recent: [...recent],
          save: toSave(session.state, session.content),
        });
      }
      const result = await telemetry.feedback(message, context);
      if (result === 'sent') note('feedback', {});
      return result;
    },
  };
}
