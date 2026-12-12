import type { Effect } from "../domain";
import { createLineQueue, type SpokenLine } from "../presentation/ui/speech";
import type { GameSession } from "./session";

/**
 * When the room is drawn in a close-up of the player and another character (dialogue spec,
 * "Close-up"), from the session's events; `closeUp` gets the hotspot of that character, or null
 * for the room's own view, each time it changes.
 *
 * - A character whose sheet says `closeUp: false` is never drawn close up: the two turn to each
 *   other in the room's own view.
 * - In a conversation, the close-up is on the character talked to, from its start until the
 *   player walks, the room changes or the player leaves it (`conversationLeft`).
 * - In an exchange, a cutscene's or a click's (picking goes through the close-up), lines
 *   are up in turn, as the speech line shows them. A line of a character in
 *   the room puts the close-up on them, and so does a line of the player's answered by one of
 *   theirs: the line waiting after it, or the next effect of the cutscene. A line of the player's
 *   after one of theirs keeps it, and so does a character's next line after its own. It ends
 *   once no line is up and the cutscene is over (`frame` checks), or when the player walks,
 *   someone moves or the room changes.
 */
export function frameShots(
  session: GameSession,
  closeUp: (hotspot: string | null) => void,
  face?: (hotspot: string, toward: string) => void,
): { conversationLeft(): void; frame(): void } {
  /** The hotspot of the character the player is in a conversation with. */
  let talker: string | null = null;
  /** The hotspot of the character the lines being said are between the player and. */
  let partner: string | null = null;
  let lineUp = false;
  /** Who said the line before this one, while lines come one after another. */
  let lastBy: string | null = null;
  let shown: string | null = null;

  const update = () => {
    let next = talker ?? partner;
    if (next !== null && !closesUp(next)) {
      // A character that keeps the room's view (`closeUp: false`): the two just turn to each other.
      face?.(next, "player");
      face?.("player", next);
      next = null;
    }
    if (next === shown) return;
    shown = next;
    closeUp(next);
  };
  /** Whether lines with the character of `hotspot` are drawn close up: all but a `closeUp: false` one's. */
  const closesUp = (hotspot: string) => {
    const target = session.content.rooms[session.state.room]?.hotspots.find(
      (h) => h.id === hotspot,
    )?.target;
    const character =
      target && "entity" in target
        ? session.content.characters[target.entity]
        : undefined;
    return character?.closeUp !== false;
  };
  const hotspotOf = (character: string) =>
    session.content.rooms[session.state.room]?.hotspots.find(
      (h) =>
        "entity" in h.target &&
        h.memoryModel === undefined &&
        h.target.entity === character &&
        session.isPresent(h),
    )?.id ?? null;
  /** Who says the line after `line`: the one waiting, else the cutscene's next effect if it is a line. */
  const answeredBy = (next: SpokenLine | undefined): string => {
    if (next) return next.by;
    const effect: Effect | undefined = session.state.cue?.effects[0];
    return effect && "say" in effect ? (effect.by ?? "player") : "player";
  };
  const over = () => {
    if (partner !== null && !lineUp && !session.state.cue) partner = null;
  };

  /** Who says the cutscene's next line, if its next effect is one. */
  const nextSay = (): string | null => {
    const effect: Effect | undefined = session.state.cue?.effects[0];
    return effect && "say" in effect ? (effect.by ?? "player") : null;
  };

  const lines = createLineQueue((line, next) => {
    lineUp = line !== null;
    if (!line) {
      // A beat between a cutscene's lines is still one line after another.
      if (!session.state.cue) lastBy = null;
      over();
    } else if (line.by !== "player" && line.by === lastBy) {
      // A character going on with its own lines says them to whom it said the first: the shot
      // holds, though someone else answers the last (the bartender's vouch, then Russell's).
    } else if (line.by !== "player") {
      // Whom the line is to: who answers it, else who it answers, else the player.
      const ahead = next ? next.by : nextSay();
      const other =
        ahead !== null && ahead !== line.by
          ? ahead
          : lastBy !== null && lastBy !== line.by
            ? lastBy
            : "player";
      const speaker = hotspotOf(line.by);
      const listener = other === "player" ? null : hotspotOf(other);
      if (listener !== null) {
        // Two characters talk to each other: no close-up on the player; they turn to each other.
        partner = null;
        if (speaker !== null) {
          face?.(speaker, listener);
          face?.(listener, speaker);
        }
      } else partner = speaker;
    } else if (partner === null) {
      const by = answeredBy(next);
      partner = by === "player" ? null : hotspotOf(by);
    }
    if (line) lastBy = line.by;
    update();
  });

  session.subscribe((event) => {
    switch (event.type) {
      case "said":
        lines.say(event.line, event.by);
        return;
      case "hushed":
        lines.hush();
        return;
      case "skipped":
        lines.skip();
        return;
      case "conversationStarted":
      case "chatStarted":
        talker = hotspotOf(event.character);
        break;
      case "chatEnded":
        talker = null;
        break;
      case "moved":
        // A cutscene's chat stays close up while the player steps about in it.
        if (session.state.chat !== undefined) return;
        talker = null;
        partner = null;
        break;
      case "roomChanged":
        talker = null;
        partner = null;
        break;
      case "entityMoved":
        partner = null;
        break;
      default:
        return;
    }
    update();
  });

  return {
    conversationLeft() {
      talker = null;
      update();
    },
    frame() {
      over();
      update();
    },
  };
}
