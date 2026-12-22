import type { GameSession } from './session';

/**
 * Voices calling from a part of the room (scenes spec, "Voices calling from a part of the room",
 * `Room.calls`): each calls every so many seconds of play in the room, its lines in turn, for as
 * long as its conditions hold.
 */
export interface Calling {
  /** Play goes on by `dtMs`: not counted while a line is up. */
  frame(dtMs: number): void;
}

/** When a call is due but something goes on (a cutscene, a chat), it is tried again this much later, in ms. */
const RETRY_MS = 2_000;

export function calling(session: GameSession, saying: () => boolean): Calling {
  /** Play in the room since each of its calls was last heard, in ms, and how many it has made this visit. */
  let voices: { idle: number; n: number }[] = [];
  session.subscribe((event) => {
    if (event.type === 'roomChanged') voices = [];
    // A cutscene's line in the same voice is a call too: the next comes a while after it.
    else if (event.type === 'said') {
      session.content.rooms[session.state.room]?.calls?.forEach((call, i) => {
        if (call.by === event.by && voices[i]) voices[i].idle = 0;
      });
    }
  });
  return {
    frame(dtMs) {
      const calls = session.content.rooms[session.state.room]?.calls;
      if (!calls || saying()) return;
      for (const [i, { every }] of calls.entries()) {
        const voice = (voices[i] ??= { idle: 0, n: 0 });
        voice.idle += dtMs;
        if (voice.idle < every * 1_000) continue;
        if (session.dispatch({ type: 'call', call: i, n: voice.n }).some((event) => event.type === 'said')) {
          voice.idle = 0;
          voice.n += 1;
          return;
        }
        voice.idle = Math.max(0, every * 1_000 - RETRY_MS);
      }
    },
  };
}
