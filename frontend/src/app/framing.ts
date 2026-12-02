import type { Effect } from '../domain';
import { createLineQueue, type SpokenLine } from '../presentation/ui/speech';
import type { GameSession } from './session';

/**
 * When the room is drawn in a close-up of the player and another character (dialogue spec,
 * "Close-up"), from the session's events; `closeUp` gets the hotspot of that character, or null
 * for the room's own view, each time it changes.
 *
 * - In a conversation, the close-up is on the character talked to, from its start until the
 *   player walks, the room changes or the player leaves it (`conversationLeft`).
 * - In an exchange, a cutscene's or a click's (picking goes through the close-up), lines
 *   are up in turn, as the speech line shows them. A line of a character in
 *   the room puts the close-up on them, and so does a line of the player's answered by one of
 *   theirs: the line waiting after it, or the next effect of the cutscene. A line of the player's
 *   after one of theirs keeps it. It ends once no line is up and the cutscene is over (`frame`
 *   checks), or when the player walks, someone moves or the room changes.
 */
export function frameShots(
  session: GameSession,
  closeUp: (hotspot: string | null) => void,
): { conversationLeft(): void; frame(): void } {
  /** The hotspot of the character the player is in a conversation with. */
  let talker: string | null = null;
  /** The hotspot of the character the lines being said are between the player and. */
  let partner: string | null = null;
  let lineUp = false;
  let shown: string | null = null;

  const update = () => {
    const next = talker ?? partner;
    if (next === shown) return;
    shown = next;
    closeUp(next);
  };
  const hotspotOf = (character: string) =>
    session.content.rooms[session.state.room]?.hotspots.find(
      (h) => 'entity' in h.target && h.target.entity === character && session.isPresent(h),
    )?.id ?? null;
  /** Who says the line after `line`: the one waiting, else the cutscene's next effect if it is a line. */
  const answeredBy = (next: SpokenLine | undefined): string => {
    if (next) return next.by;
    const effect: Effect | undefined = session.state.cue?.effects[0];
    return effect && 'say' in effect ? (effect.by ?? 'player') : 'player';
  };
  const over = () => {
    if (partner !== null && !lineUp && !session.state.cue) partner = null;
  };

  const lines = createLineQueue((line, next) => {
    lineUp = line !== null;
    if (!line) over();
    else if (line.by !== 'player') partner = hotspotOf(line.by);
    else if (partner === null) {
      const by = answeredBy(next);
      partner = by === 'player' ? null : hotspotOf(by);
    }
    update();
  });

  session.subscribe((event) => {
    switch (event.type) {
      case 'said':
        lines.say(event.line, event.by);
        return;
      case 'hushed':
        lines.hush();
        return;
      case 'skipped':
        lines.skip();
        return;
      case 'conversationStarted':
      case 'chatStarted':
        talker = hotspotOf(event.character);
        break;
      case 'chatEnded':
        talker = null;
        break;
      case 'moved':
        // A cutscene's chat stays close up while the player steps about in it.
        if (session.state.chat !== undefined) return;
        talker = null;
        partner = null;
        break;
      case 'roomChanged':
        talker = null;
        partner = null;
        break;
      case 'entityMoved':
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
