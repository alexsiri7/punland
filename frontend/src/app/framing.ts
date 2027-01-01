import type { Effect } from "../domain";
import { createLineQueue, type SpokenLine } from "../presentation/ui/speech";
import type { GameSession } from "./session";

/**
 * When the room is drawn in a close-up of the player and another character (dialogue spec,
 * "Close-up"), from the session's events; `closeUp` gets the hotspot of that character, or null
 * for the room's own view, each time it changes.
 *
 * - A character whose sheet says `closeUp: false` (a companion who goes everywhere with the player)
 *   is drawn close up only in a chat the player opens, by clicking it or showing it something: its
 *   lines in passing, in cutscenes, and chats a cutscene or another hotspot leads into keep the
 *   room's own view, the two turned to each other. Nor is one sitting while the player sits too (side by side on a
 *   sofa, schema 1.76): the room's view frames them, and they turn to each other as they sit.
 * - In a conversation, the close-up is on the character talked to, from its start until the
 *   player walks, the room changes or the player leaves it (`conversationLeft`).
 * - In a conversation several characters speak in (`chatStarted` with `participants`), the shot is of
 *   them all and the player: `closeUp` gets their hotspots too.
 * - In an exchange, a cutscene's or a click's (picking goes through the close-up), lines
 *   are up in turn, as the speech line shows them. A line of a character in
 *   the room puts the close-up on them, and so does a line of the player's answered by one of
 *   theirs: the line waiting after it, or the next effect of the cutscene. A line of the player's
 *   after one of theirs keeps it, and so does a character's next line after its own. It ends
 *   once no line is up and the cutscene is over (`frame` checks), or when the player walks,
 *   someone moves or the room changes.
 * - A character a cutscene turned away (a `face` to a point or the camera) says its lines to
 *   itself, in the room's own view: muttering up a ladder with its back to the shop while the
 *   player picks its pocket. It looks back as the face itself does once the cutscene is over, or
 *   sooner once a `face` turns it to the player, it moves, or the room changes.
 * - A line only overheard (`Room.chatter`) is no exchange with the player: it leaves the view as it is.
 */
export function frameShots(
  session: GameSession,
  closeUp: (hotspot: string | null, group?: readonly string[]) => void,
  face?: (hotspot: string, toward: string) => void,
): { conversationLeft(): void; frame(): void; with(): string | null } {
  /** The hotspot of the character the player is in a conversation with. */
  let talker: string | null = null;
  /** The hotspots of everyone the player is in a conversation with, when they are several. */
  let group: readonly string[] | undefined;
  /** A bystander character currently chiming in during a 1-on-1 chat (framed only while speaking). */
  let guest: string | null = null;
  /** Whether the player opened that conversation (a click or a show), not a cutscene. */
  let opened = false;
  /** The character the player's last click or show went on to talk with, until its chat starts. */
  let asked: string | null = null;
  /** The hotspot of the character the lines being said are between the player and. */
  let partner: string | null = null;
  let lineUp = false;
  /** Who said the line before this one, while lines come one after another. */
  let lastBy: string | null = null;
  let shown: string | null = null;
  let shownGroup: readonly string[] | undefined;
  /** The characters a `sit` with `by` sat down, by hotspot, until they stand or the room changes. */
  const sitting = new Set<string>();
  /** The characters a cutscene's `face` turned away from the player, by hotspot. */
  const turnedAway = new Set<string>();

  const sameGroup = (a: readonly string[] | undefined, b: readonly string[] | undefined) =>
    a === b || (a !== undefined && b !== undefined && a.length === b.length && a.every((x, i) => x === b[i]));

  const update = () => {
    let next = talker ?? partner;
    const chosen = next !== null && next === talker && opened;
    if (next !== null && ((!chosen && !closesUp(next)) || sideBySide(next))) {
      // A character that keeps the room's view (`closeUp: false`): the two just turn to each other.
      face?.(next, "player");
      face?.("player", next);
      next = null;
    }
    const all = next !== null && next === talker ? (group ?? (guest ? [talker, guest] : undefined)) : undefined;
    if (next === shown && sameGroup(all, shownGroup)) return;
    shown = next;
    shownGroup = all;
    if (all) closeUp(next, all);
    else closeUp(next);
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
  /** Whether the player sits, and so does the character of `hotspot` (on its placement's seat or a `sit` with `by`). */
  const sideBySide = (hotspot: string) => {
    if (session.state.seated === undefined) return false;
    if (sitting.has(hotspot)) return true;
    const target = session.content.rooms[session.state.room]?.hotspots.find(
      (h) => h.id === hotspot,
    )?.target;
    return !!target && "entity" in target && target.seat !== undefined;
  };
  /** The character placed at `hotspot` in the room, if any. */
  const characterAt = (hotspot: string): string | null => {
    const target = session.content.rooms[session.state.room]?.hotspots.find(
      (h) => h.id === hotspot,
    )?.target;
    return target && "entity" in target && target.entity in session.content.characters
      ? target.entity
      : null;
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
  const facePlayerTo = (hotspot: string | null) => {
    if (hotspot !== null) face?.("player", hotspot);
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
    if (talker !== null && group === undefined) {
      if (line && line.by !== "player") {
        const sp = hotspotOf(line.by);
        if (sp !== null && sp !== talker) {
          guest = sp;
          face?.(sp, "player");
        } else {
          guest = null;
        }
      } else {
        guest = null;
      }
    }
    if (!line) {
      // A beat between a cutscene's lines is still one line after another.
      if (!session.state.cue) lastBy = null;
      over();
    } else if (line.by !== "player" && line.by === lastBy) {
      // A character going on with its own lines says them to whom it said the first: the shot
      // holds, though someone else answers the last (the bartender's vouch, then Russell's).
    } else if (line.by !== "player" && turnedAway.has(hotspotOf(line.by) ?? "")) {
      // Turned away, it talks to itself: no close-up.
      partner = null;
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
      const answering = by === "player" ? null : hotspotOf(by);
      // One turned away answers in the room's own view, so the line before it is said there too.
      partner = answering !== null && turnedAway.has(answering) ? null : answering;
    }
    if (line) lastBy = line.by;
    update();
  }, session);

  session.subscribe((event) => {
    switch (event.type) {
      case "said":
        // Characters overheard or calling out across the room stay in the room's own view.
        if (event.overheard || event.call) return;
        // His first words to someone (a `say` with `to`): he turns to them as he says it.
        if (event.to !== undefined) facePlayerTo(hotspotOf(event.to));
        lines.say(event.line, event.by);
        return;
      case "hushed":
        lines.hush();
        return;
      case "skipped":
        lines.skip();
        return;
      case "interacted":
        // Only a click on the character itself: a prop that leads into its chat is a remark in passing.
        asked =
          event.talks !== undefined && characterAt(event.hotspot) === event.talks
            ? event.talks
            : null;
        return;
      case "used":
        asked = characterAt(event.hotspot);
        return;
      case "conversationStarted":
        talker = hotspotOf(event.character);
        group = undefined;
        guest = null;
        opened = asked === event.character;
        asked = null;
        // Walked up by a cutscene, he still faces the way he came.
        facePlayerTo(talker);
        break;
      case "chatStarted": {
        const present = (event.participants ?? [])
          .map(hotspotOf)
          .filter((h) => h !== null);
        group = present.length > 1 ? present : undefined;
        guest = null;
        talker = hotspotOf(event.character) ?? present[0] ?? null;
        opened = asked === event.character;
        asked = null;
        facePlayerTo(talker);
        for (const one of group ?? []) face?.(one, "player");
        break;
      }
      case "chatEnded":
        talker = null;
        guest = null;
        opened = false;
        break;
      case "moved":
        // A cutscene's chat stays close up while the player steps about in it.
        if (session.state.chat !== undefined) return;
        talker = null;
        guest = null;
        partner = null;
        break;
      case "roomChanged":
        talker = null;
        guest = null;
        asked = null;
        partner = null;
        sitting.clear();
        turnedAway.clear();
        break;
      case "faced":
        if (event.toward === "player") turnedAway.delete(event.who);
        else turnedAway.add(event.who);
        return;
      case "sat":
        if (event.who !== undefined) sitting.add(event.who);
        break;
      case "stood":
        if (event.who !== undefined) sitting.delete(event.who);
        break;
      case "entityMoved":
        partner = null;
        sitting.delete(event.hotspot);
        turnedAway.delete(event.hotspot);
        break;
      default:
        return;
    }
    update();
  });

  return {
    /** The hotspot of the character the player talks or has lines with now, drawn close up or not, if any. */
    with: () => talker ?? partner,
    conversationLeft() {
      talker = null;
      guest = null;
      update();
    },
    frame() {
      if (!session.state.cue) turnedAway.clear();
      over();
      update();
    },
  };
}
