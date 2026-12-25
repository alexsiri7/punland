import { THINK_AFTER_MS, THINK_MAX_MS } from '../domain';
import type { GameSession } from './session';

/**
 * The cat, left standing about, thinks of what to do next (progress spec, "Thinking of what to do
 * next"): once the player has done nothing for THINK_AFTER_MS of play, he thinks of the goal to
 * work on now, and each thought after that waits twice as long as the one before, up to
 * THINK_MAX_MS, until the player does something again.
 */
export interface Thinking {
  /** The player did something (a click, a tap, a key): the wait starts over, from the first thought. */
  input(): void;
  /** Play goes on by `dtMs`: not counted while a line is up. */
  frame(dtMs: number): void;
}

/** When the cat could think but something goes on (a walk, a chat), he tries again this much later, in ms. */
const RETRY_MS = 2_000;

export function thinking(session: GameSession, saying: () => boolean): Thinking {
  /** Play since the player last did anything, or since the last line, in ms. */
  let idle = 0;
  /** Thoughts had since the player last did anything. */
  let n = 0;
  const wait = () => Math.min(THINK_AFTER_MS * 2 ** n, THINK_MAX_MS);
  session.subscribe((event) => {
    // Anything said (but a voice calling now and then, or characters overheard), or a new room, is something going on: the wait starts over, at the same thought.
    if ((event.type === 'said' && !event.thought && !event.call && !event.overheard) || event.type === 'roomChanged') idle = 0;
  });
  return {
    input() {
      idle = 0;
      n = 0;
    },
    frame(dtMs) {
      if (saying()) return;
      idle += dtMs;
      if (idle < wait()) return;
      const thought = session.dispatch({ type: 'think', n }).some((event) => event.type === 'said');
      if (thought) {
        idle = 0;
        n += 1;
      } else idle = wait() - RETRY_MS;
    },
  };
}
