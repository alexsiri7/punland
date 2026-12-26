import { type Command, type GameEvent, type GameState, toSave } from '../domain';
import type { FeedbackSender, PlayLog } from '../presentation/ui';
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
/** Full dev playtest entries kept in memory for Copy/Download Play Log. */
const MAX_LOG_ENTRIES = 1500;
/** An action's result is gathered for this long, or until the next action. */
export const SETTLE_MS = 4000;
/** Page errors reported at most per game. */
const ERRORS = 10;

/** How the game was started: a new game, a saved one, a dev playtest preset, or an Annie draft. */
export type Start = 'new' | 'continue' | 'preset' | 'draft';

export interface PlayTracker extends FeedbackSender {
  readonly log: PlayLog;
}

interface LogEntry {
  at: number;
  kind: string;
  data: Record<string, unknown>;
}

function clip(text: string, max: number): string {
  return text.length <= max ? text : `${text.slice(0, max - 1)}…`;
}

/**
 * A page error as play data may hold it: its type and the script, line and column it came from.
 * Never its message, which can quote what the player typed or an address with its query.
 */
function errorLabel(thrown: unknown): string {
  if (!(thrown instanceof Error || thrown instanceof DOMException)) return 'not an Error';
  const name = /^\w{1,60}$/.test(thrown.name) ? thrown.name : 'Error';
  // Chromium's stacks open with the message.
  const frames = (thrown.stack ?? '').replace(thrown.message, () => '');
  const at = /\/([\w.-]+\.[jt]s)(?:\?[^\s:)]*)?:(\d+):(\d+)/.exec(frames);
  return at ? `${name} at ${at[1]}:${at[2]}:${at[3]}` : name;
}

function formatOffset(ms: number): string {
  const total = Math.max(0, Math.floor(ms / 1000));
  const m = Math.floor(total / 60);
  const s = total % 60;
  return `+${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

/** Formats a sequence of play events as a compact, readable Markdown playtest transcript. */
export function formatPlayLogMarkdown(
  meta: { game: string; session: string; act: string; room: string; openGoals: readonly string[] },
  entries: readonly LogEntry[],
): string {
  const startAt = entries[0]?.at ?? Date.now();
  const endAt = entries[entries.length - 1]?.at ?? startAt;
  const lines: string[] = [
    `# Punland Playtest Log (\`${meta.session}\`)`,
    '',
    `- **Game:** \`${meta.game}\``,
    `- **Started:** ${new Date(startAt).toISOString()}`,
    `- **Duration:** ${formatOffset(endAt - startAt).slice(1)} (${entries.length} events)`,
    `- **Current state:** Act \`${meta.act}\` · Room \`${meta.room}\``,
    `- **Open goals:** ${meta.openGoals.length ? meta.openGoals.map((g) => `\`${g}\``).join(', ') : '(none)'}`,
    '',
    '## Timeline',
    '',
  ];
  for (const entry of entries) {
    const t = formatOffset(entry.at - startAt);
    const d = entry.data;
    switch (entry.kind) {
      case 'start':
        lines.push(`- **${t}** ▶ Start (\`${d.mode}\`) in \`${d.room}\` (act \`${d.act}\`)`);
        break;
      case 'room':
        lines.push(`- **${t}** 🚪 Enter room \`${d.room}\``);
        break;
      case 'world':
        lines.push(`- **${t}** 🌌 Switch world → \`${d.world}\``);
        break;
      case 'act':
        lines.push(`- **${t}** 🎬 Act started: \`${d.act}\``);
        break;
      case 'goalAdded':
        lines.push(`- **${t}** 📌 Goal added: \`${d.goal}\``);
        break;
      case 'goal':
        lines.push(`- **${t}** ✅ Goal reached: \`${d.goal}\``);
        break;
      case 'pickUp':
        lines.push(`- **${t}** 🎒 Picked up \`${d.item}\` (from \`${d.hotspot}\`)`);
        break;
      case 'itemAdded':
        lines.push(`- **${t}** ➕ Item added: \`${d.item}\``);
        break;
      case 'learned':
        lines.push(`- **${t}** 💡 Learned: \`${d.knowledge}\``);
        break;
      case 'trigger':
        lines.push(`- **${t}** ⚡ Trigger fired: \`${d.character}/${d.trigger}\``);
        break;
      case 'interact': {
        const came = Array.isArray(d.came) ? (d.came as string[]) : [];
        const progressed = came.some((c) => ['used', 'goalReached', 'itemAdded', 'pickedUp', 'triggerFired', 'conversationStarted', 'roomChanged'].includes(c));
        const badge = progressed ? '✓' : '❌ dead-end';
        const via = d.item ? ` with \`${d.item}\`` : '';
        lines.push(`- **${t}** 👆 Click \`${d.hotspot}\`${via} → ${badge} (${came.join(', ') || 'nothing'})`);
        break;
      }
      case 'combine': {
        const came = Array.isArray(d.came) ? (d.came as string[]) : [];
        lines.push(`- **${t}** 🔧 Combine \`${d.item}\` + \`${d.on}\` → (${came.join(', ') || 'nothing'})`);
        break;
      }
      case 'eyeHint': {
        const target = d.targetKind ? `${d.targetKind}:${d.targetId ?? ''}` : 'none';
        lines.push(`- **${t}** 👁 **Eye hint** in \`${d.room}\` (target: \`${target}\`)${d.text ? `: "${d.text}"` : ''}`);
        break;
      }
      case 'thought': {
        const target = d.targetKind ? `${d.targetKind}:${d.targetId ?? ''}` : 'none';
        lines.push(`- **${t}** 💭 Idle thought in \`${d.room}\` (target: \`${target}\`): "${d.text ?? ''}"`);
        break;
      }
      case 'hint':
        lines.push(`- **${t}** ❓ Asked \`${d.character}\` for hint about \`${d.target}\``);
        break;
      case 'talk':
        lines.push(`- **${t}** 💬 Started talking to \`${d.character}\`${d.item ? ` (showing \`${d.item}\`)` : ''}`);
        break;
      case 'turn': {
        const parts: string[] = [];
        if (d.player) parts.push(`Paws: "${d.player}"`);
        if (d.line) parts.push(`${d.character}: "${d.line}"`);
        lines.push(`- **${t}** 🗣 \`${d.character}\` — ${parts.join(' → ') || '(turn)'}`);
        if (Array.isArray(d.options) && d.options.length) {
          lines.push(`  - Options: ${(d.options as string[]).map((o) => `"${o}"`).join(' | ')}`);
        }
        if (Array.isArray(d.questions) && d.questions.length) {
          lines.push(`  - Open questions: ${(d.questions as string[]).map((q) => `\`${q}\``).join(', ')}`);
        }
        if (Array.isArray(d.offered) && d.offered.length) {
          lines.push(`  - Offered triggers: ${(d.offered as string[]).map((o) => `\`${o}\``).join(', ')}`);
        }
        if (Array.isArray(d.fired) && d.fired.length) {
          lines.push(`  - Fired: ${(d.fired as string[]).map((f) => `\`${f}\``).join(', ')}`);
        }
        if (d.reason) lines.push(`  - Fallback reason: \`${d.reason}\``);
        break;
      }
      case 'said':
        lines.push(`- **${t}** 🗨 \`${d.by ?? 'paws'}\`: "${d.text ?? ''}"`);
        break;
      case 'error':
        lines.push(`- **${t}** 🚨 Error in \`${d.room}\`: ${d.message}`);
        break;
      default:
        lines.push(`- **${t}** \`${entry.kind}\` ${JSON.stringify(d)}`);
        break;
    }
  }
  lines.push('');
  return lines.join('\n');
}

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
  'smoked',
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
  verbose: boolean = __DEV_SITE__ || __DRAFTS__,
): PlayTracker {
  const recent: string[] = [];
  const entries: LogEntry[] = [];
  const note = (kind: string, data: Record<string, unknown>) => {
    telemetry.track(kind, data);
    recent.push(`${kind} ${JSON.stringify(data)}`);
    if (recent.length > RECENT) recent.shift();
    entries.push({ at: Date.now(), kind, data });
    if (entries.length > MAX_LOG_ENTRIES) entries.shift();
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
    // Dev mode's step back plays what was noted already.
    if (session.replaying) return;
    const play = playEvent(event);
    if (play) note(...play);
    else if (verbose && event.type === 'said' && !event.thought && event.line) {
      note('said', {
        by: event.by ?? 'paws',
        room: session.state.room,
        text: clip(event.line, 260),
      });
    }
  });
  session.watchCommands((command, events, before) => {
    // Characters overheard are nothing the player did, nor what came of it.
    if (command.type === 'overhear') return;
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
    const report = (thrown: unknown) => {
      if (++errors > ERRORS) return;
      note('error', { message: errorLabel(thrown), room: session.state.room });
    };
    page.addEventListener('error', (e) => report(e.error));
    page.addEventListener('unhandledrejection', (e) => report((e as PromiseRejectionEvent).reason));
  }

  const log: PlayLog = {
    sessionId: telemetry.session,
    recordEyeHint: (info) => {
      note('eyeHint', {
        room: info.room,
        ...(info.targetKind && { targetKind: info.targetKind }),
        ...(info.targetId && { targetId: info.targetId }),
        ...(info.text && { text: clip(info.text, 220) }),
        goals: info.goals.slice(0, 8),
      });
    },
    recordThought: (info) => {
      note('thought', {
        room: info.room,
        ...(info.targetKind && { targetKind: info.targetKind }),
        ...(info.targetId && { targetId: info.targetId }),
        text: clip(info.text, 220),
      });
    },
    recordTurn: (info) => {
      // Dialogue transcripts are strictly dev/draft only — never emitted from production play.
      if (!verbose) return;
      note('turn', {
        character: info.character,
        ...(info.player && { player: clip(info.player, 240) }),
        ...(info.line && { line: clip(info.line, 300) }),
        options: info.options.slice(0, 6).map((o) => clip(o, 110)),
        questions: info.questions.slice(0, 10),
        ...(info.offered && info.offered.length > 0 && { offered: info.offered.slice(0, 10) }),
        ...(info.fired && info.fired.length > 0 && { fired: info.fired.slice(0, 6) }),
        ended: info.ended,
        ...(info.reason && { reason: info.reason }),
        ...(info.source && { source: info.source }),
      });
    },
    markdown: () => {
      const now = where();
      return formatPlayLogMarkdown(
        { game: telemetry.game, session: telemetry.session, act: now.act, room: now.room, openGoals: now.goals },
        entries,
      );
    },
  };

  return {
    log,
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
