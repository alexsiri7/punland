import type { Command, GameEvent, GameState } from '../domain';
import type { ChatUndo } from './chatUndo';
import type { GameSession } from './session';

/**
 * Stepping back through what just played (scenes spec, "Stepping back on the dev site", Alex
 * 2026-12-22): dev mode's Back goes to the line or beat before, in a cutscene or out of one, and
 * holds the game there, to look at or take a screenshot of.
 *
 * What the scene looks like is not all in the game's state: poses, faces, the camera and what is
 * held come from the events. So the way back is the room drawn anew as the player came into it,
 * then every event since told again at once, up to the step gone back to.
 *
 * Going back undoes what happened since, a whole chat with what it gave included, and "Replay chat"
 * goes back to just before the last chat and starts it again, as it is written now.
 */

/** A command and its outcome: the state after it and the events it made. */
interface Moment {
  /** Null for how it all began. */
  readonly command: Command | null;
  readonly state: GameState;
  events: readonly GameEvent[];
  /** Whether it can be gone back to. */
  step: boolean;
  /** The chat turns asked for by then (ChatUndo). */
  readonly asked: number;
}

/** The rooms' worth of moments kept: how far back one can go. */
export const ROOMS_KEPT = 8;

/** Events that ask the AI for something or open a panel that waits for the player: never told again. */
const NOT_AGAIN: ReadonlySet<GameEvent['type']> = new Set<GameEvent['type']>([
  'conversationStarted',
  'itemShown',
  'fellBack',
  'choiceOffered',
  'chosen',
  'songRequested',
  'weekDirectorRequested',
  'boardShown',
  'stringsShown',
  'stringTied',
  'stringSnapped',
  'stringUntied',
  'stringsSolved',
  'storyRequested',
  'storyTold',
]);

/** Whether a panel over the room, which only the player closes, is open: there is no stepping back from under it. */
function panelOpen(state: GameState): boolean {
  return Boolean(state.board ?? state.connecting ?? state.namingBand ?? state.prompting ?? state.composing ?? state.weekClosing);
}

/** Whether these events led to something to go back to: a line, a title card, or a cutscene's next beat. */
function isStep(state: GameState, events: readonly GameEvent[], before: GameState): boolean {
  if (panelOpen(state) || state.talking !== undefined || state.choosing) return false;
  if (events.some((e) => (e.type === 'said' && !e.thought && !e.call) || e.type === 'captioned')) return true;
  return state.cue !== null && state.cue.effects !== before.cue?.effects;
}

/** Whether a chat is under way: a conversation, or the lines written for it. */
const chatting = (state: GameState) => state.talking !== undefined || state.chat !== undefined;

/** The index of the last of `list` that `ok` takes, or -1. */
function lastIndex<T>(list: readonly T[], ok: (item: T, i: number) => boolean): number {
  for (let i = list.length - 1; i >= 0; i--) if (ok(list[i]!, i)) return i;
  return -1;
}

const isWalk = (events: readonly GameEvent[]) => events.every((e) => e.type === 'moved');
const roomIn = (events: readonly GameEvent[]) => lastIndex(events, (e) => e.type === 'roomChanged');

/** The events as told again: on the way to the step (`passing`), with no sounds and no news of items. */
function again(events: readonly GameEvent[], passing: boolean): GameEvent[] {
  return events.flatMap((event): GameEvent[] => {
    if (NOT_AGAIN.has(event.type)) return [];
    if (!passing) return [event];
    if (event.type === 'sounded') return [];
    // The bag and what the cat carries follow the state on any of these; only this one is no news.
    if (event.type === 'pickedUp' || event.type === 'itemAdded') return [{ type: 'itemRemoved', item: event.item }];
    return [event];
  });
}

export interface Rewind {
  /** Whether there is a step to go back to now. */
  canBack(): boolean;
  /** Goes back a step and holds the game there; false when there is none, or one is under way. */
  back(): Promise<boolean>;
  /** Whether there is a chat to have again. */
  canRechat(): boolean;
  /** Undoes the last chat, the one under way or one that is over, and starts it again; false as for `back`. */
  rechat(): Promise<boolean>;
}

/** Follows `session` from now on. `drawn` is when the room last asked for is drawn (app/game.ts). */
export function createRewind(session: GameSession, drawn: () => Promise<void>, chats?: ChatUndo): Rewind {
  const start = session.state;
  let moments: Moment[] = [
    { command: null, state: start, events: [{ type: 'roomChanged', room: start.room, at: start.at }], step: false, asked: 0 },
  ];
  /** The moment gone back to, while nothing has happened since. */
  let landed: Moment | null = null;
  let going = false;

  session.watchCommands((command, events, before) => {
    if (events.length === 0) return;
    landed = null;
    const { state } = session;
    const last = moments.at(-1);
    const step = isStep(state, events, before);
    // Just before a chat the player walked up to is somewhere to go back to: from there it can go differently.
    if (last && chatting(state) && !chatting(before) && before.cue === null && !panelOpen(last.state)) last.step = true;
    // A walk is a step a frame: only where it got to is kept.
    if (last && !last.step && !step && isWalk(events) && isWalk(last.events)) moments.pop();
    moments.push({ command, state, events, step, asked: chats?.asked() ?? 0 });
    if (roomIn(events) < 0) return;
    const rooms = moments.flatMap((m, i) => (roomIn(m.events) >= 0 ? [i] : []));
    if (rooms.length > ROOMS_KEPT) moments = moments.slice(rooms[rooms.length - ROOMS_KEPT]);
  });

  /** The step before the one that is up now; once nothing is up, the last one. */
  const target = (): number => {
    const last = lastIndex(moments, (m) => m.step);
    const up = last >= 0 && (session.state.cue !== null || moments[last] === landed) && !session.state.talking;
    return up ? lastIndex(moments, (m, i) => m.step && i < last) : last;
  };

  /** The command the last chat began with, after something that can be gone back to; or -1. */
  const lastChat = (): number => {
    let at = lastIndex(moments, (m) => chatting(m.state));
    while (at > 0 && chatting(moments[at - 1]!.state)) at -= 1;
    return at > 0 ? at : -1;
  };

  const busy = () => going || panelOpen(session.state);

  /** What came before is over at once: its lines, however many were waiting, its walks and fades. */
  const over = (moment: Moment | undefined): GameEvent[] => {
    const lines = moment?.events.filter((e) => e.type === 'said').length ?? 0;
    return Array.from({ length: Math.max(1, lines) }, () => ({ type: 'skipped', hurried: true }));
  };

  /** Makes moment `to` the present, held: as it was then, or `passing`, with its lines over. */
  const goTo = async (to: number, passing: boolean): Promise<void> => {
    going = true;
    session.pause(true);
    const from = lastIndex(moments, (m, i) => i <= to && roomIn(m.events) >= 0);
    const first = moments[from]!;
    const there = moments[to]!;
    try {
      await session.replay(async (play) => {
        // The fade outlives a room, and is told only as it changes: as it was before this room.
        const { fade } = moments[from - 1]?.state ?? start;
        play(first.state, [
          { type: 'skipped', hurried: true },
          { type: 'faded', fade: fade ? 'out' : 'in', colour: fade ?? 'black', ms: 0 },
          ...again(first.events.slice(roomIn(first.events)), passing || from < to),
        ]);
        await drawn();
        for (let i = from + 1; i <= to; i++) {
          const { state, events } = moments[i]!;
          play(state, [...over(moments[i - 1]), ...again(events, passing || i < to)]);
          // What listeners put off until a command's events are all in happens before the next one's.
          await Promise.resolve();
        }
        if (passing) play(there.state, over(there));
      });
      moments = moments.slice(0, to + 1);
      landed = there;
      chats?.undo(there.asked);
    } finally {
      going = false;
    }
  };

  return {
    canBack: () => !busy() && target() >= 0,
    async back() {
      const to = target();
      if (busy() || to < 0) return false;
      await goTo(to, false);
      return true;
    },
    canRechat: () => !busy() && lastChat() >= 0,
    async rechat() {
      const at = lastChat();
      const command = moments[at]?.command;
      if (busy() || !command) return false;
      await goTo(at - 1, true);
      session.pause(false);
      session.dispatch(command);
      return true;
    },
  };
}

/**
 * Dev mode's buttons for it: Back (or ","), Pause and Play, and Next (or "."), which goes on to the
 * next line or beat, held too while the game is. `freeze` stops the picture itself, as Pause does;
 * a step gone to plays out its moves and then stays. "Replay chat" has the last chat again.
 */
export function rewindButtons(
  doc: Document,
  session: GameSession,
  rewind: Rewind,
  on: { freeze(frozen: boolean): void; keys(): boolean },
): { element: HTMLElement; frame(): void } {
  const element = doc.createElement('div');
  element.className = 'dev-steps';
  element.setAttribute('role', 'group');
  element.setAttribute('aria-label', 'Dev: step through the scene');
  const button = (text: string, title: string, press: () => void) => {
    const b = doc.createElement('button');
    b.type = 'button';
    b.className = 'dev-log-btn';
    b.textContent = text;
    b.title = title;
    b.addEventListener('click', press);
    element.append(b);
    return b;
  };
  const goBack = () => {
    on.freeze(false);
    void rewind.back();
  };
  const back = button('◀ Back', 'Back to the line or beat before, and hold there (,)', goBack);
  const hold = button('Pause', 'Hold the scene as it is, or let it play on', () => {
    const paused = !session.paused;
    session.pause(paused);
    on.freeze(paused);
  });
  const next = button('Next ▶', 'On to the next line or beat (.)', () => session.dispatch({ type: 'skip' }));
  const rechat = button('↻ Replay chat', 'Undo the last chat, with all it gave and changed, and start it again', () => {
    on.freeze(false);
    void rewind.rechat();
  });
  session.onPause((paused) => {
    hold.textContent = paused ? 'Play' : 'Pause';
    if (!paused) on.freeze(false);
  });
  session.watchCommands((command) => {
    if (command.type === 'skip') on.freeze(false);
  });
  doc.addEventListener('keydown', (event) => {
    const target = event.target as HTMLElement | null;
    if (event.key !== ',' || event.ctrlKey || event.metaKey || event.altKey || !on.keys()) return;
    if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.isContentEditable)) return;
    goBack();
  });
  return {
    element,
    frame() {
      const can = rewind.canBack();
      if (back.disabled === can) back.disabled = !can;
      const chat = rewind.canRechat();
      if (rechat.disabled === chat) rechat.disabled = !chat;
      const more = session.state.cue !== null;
      if (next.disabled === more) next.disabled = !more;
    },
  };
}
