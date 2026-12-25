import { CHATTER_EVERY_MS, CHATTER_GAP_MS, type CharacterId, chatterKey, inEarshot, noticeSeed, pickChatter, type RoomChatter } from '../domain';
import type { Renderer } from '../presentation/renderer';
import { canOverhear } from '../rules';
import type { Noticing } from './notice';
import type { Patrols } from './patrol';
import type { GameSession } from './session';

/**
 * The room's characters talking to each other (scenes spec, "Overheard chatter", `Room.chatter`):
 * as the player comes within earshot of all who take part, they say their lines in turn, turned to
 * each other and staying where they are meanwhile. One at a time, each again only a while later.
 */
export interface Overhearing {
  /** Play goes on by `dtMs`. */
  frame(dtMs: number): void;
}

export function overhearing(
  session: GameSession,
  renderer: Pick<Renderer, 'play'>,
  rounds: Pick<Patrols, 'chatting'>,
  noticing: Pick<Noticing, 'gathered' | 'player' | 'chatting'>,
  now: {
    /** Whether a line is up. */
    saying(): boolean;
    /** Whether something over the room, such as a panel, a chat's drawer or an online post, keeps the character's lines from the player. */
    unheard(by: CharacterId): boolean;
    /** Whether the player asked for reduced motion. */
    still(): boolean;
  },
): Overhearing {
  let clock = 0;
  /** When each chatter was last over, by its key, and until when none starts, on the clock. */
  const overAt = new Map<string, number>();
  let quietUntil = 0;
  /** How many have played, so that each pick has a seed of its own. */
  let played = 0;
  let playing: { chatter: RoomChatter; key: string; next: number } | null = null;

  /** Who takes part and where, while the player may hear them; null otherwise. */
  const within = (chatter: RoomChatter) => {
    if (chatter.between.some(now.unheard) || !canOverhear(session.content, session.state, chatter)) return null;
    const speakers = noticing.gathered(chatter.between);
    return speakers && inEarshot(speakers.map(({ at }) => at), noticing.player()) ? speakers : null;
  };

  /** Says a line of the chatter, its speaker turned to one of the others and they to the speaker; false when it can't be. */
  const say = (chatter: RoomChatter, line: number): boolean => {
    const speakers = within(chatter);
    if (!speakers) return false;
    const by = chatter.between.indexOf(chatter.lines[line]!.by);
    const speaker = speakers[by]!.hotspot;
    const listener = speakers[(by + 1) % speakers.length]!.hotspot;
    const toward = new Map(speakers.map(({ hotspot }) => [hotspot, hotspot === speaker ? listener : speaker]));
    session.dispatch({ type: 'overhear', chatter: chatter.id, line });
    // Something else came with it (a watch that was due) and has the word already.
    if (session.state.saying?.overheard !== chatter.id) return false;
    rounds.chatting(toward);
    noticing.chatting(toward);
    if (!now.still()) for (const hotspot of toward.keys()) if (hotspot !== speaker) renderer.play(hotspot, 'listen');
    return true;
  };

  const end = () => {
    if (!playing) return;
    overAt.set(playing.key, clock);
    quietUntil = clock + CHATTER_GAP_MS;
    playing = null;
    rounds.chatting(null);
    noticing.chatting(null);
  };

  session.subscribe((event) => {
    if (event.type === 'hushed' || event.type === 'roomChanged') end();
  });

  return {
    frame(dtMs) {
      clock += dtMs;
      if (now.saying()) return;
      if (playing) {
        if (playing.next < playing.chatter.lines.length && say(playing.chatter, playing.next)) playing.next += 1;
        else end();
        return;
      }
      if (clock < quietUntil) return;
      const { content, state } = session;
      const ready = (content.rooms[state.room]?.chatter ?? []).filter((chatter) => {
        const over = overAt.get(chatterKey(state.room, chatter.id));
        return (over === undefined || clock - over >= (chatter.everyMs ?? CHATTER_EVERY_MS)) && within(chatter) !== null;
      });
      const chatter = pickChatter(ready, noticeSeed(state.weekSeed ?? 0, state.day ?? 0, `chatter:${state.room}`, played));
      if (!chatter || !say(chatter, 0)) return;
      played += 1;
      playing = { chatter, key: chatterKey(state.room, chatter.id), next: 1 };
    },
  };
}
