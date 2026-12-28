import {
  apart,
  DOOR_MS,
  type FidgetClock,
  fidgetClock,
  type FloorPoint,
  FRESH_GREET,
  type GameEvent,
  glanceOf,
  type Greet,
  GREET_M,
  type Greeting,
  greetingOf,
  type Hotspot,
  type HotspotTarget,
  isVisitingHotspot,
  noticeSeed,
  noticeShare,
  noticesPlayer,
  placedAt,
  type Room,
  type SeatedClip,
  stepFidget,
  stepGreet,
  stepTableChat,
  type TableChat,
  tableChat,
  type TableClip,
  tablesOf,
  walkSpace,
} from '../domain';
import type { Renderer } from '../presentation/renderer';
import { createLineQueue } from '../presentation/ui/speech';
import type { Patrols } from './patrol';
import type { GameSession } from './session';

/**
 * The room's characters noticing the player and each other (#731), over what their rounds do
 * (app/patrol.ts): they glance at him, greet him once a visit when they know him, fidget instead
 * of standing frozen, chatter at their tables, and look at whoever says the line up.
 */
export interface Noticing {
  /** The session's room is drawn: a new visit, every greeting fresh. */
  shown(): void;
  /** The hotspot under the pointer or focus: its character glances at the player. */
  hovered(hotspot: string | null): void;
  /**
   * Where the present characters `characters` are, in metres, in that order; null unless each is
   * in the room and free to talk: not walking, on stage or busy with its hands.
   */
  gathered(characters: readonly string[]): { hotspot: string; at: FloorPoint }[] | null;
  /** Where the player is, in metres; null while hidden. */
  player(): FloorPoint | null;
  /** Characters talk to each other (app/chatter.ts): each hotspot looks at the one it names, until they are done (null). */
  chatting(toward: ReadonlyMap<string, string> | null): void;
  /** Looks, greets, fidgets and chatters on by `dtMs`. */
  frame(dtMs: number): void;
}

/** A character of the room as it notices the player this visit. */
interface Watcher {
  hotspot: Hotspot & { target: Extract<HotspotTarget, { entity: string }> };
  character: string;
  /** Whom it glances at now, as the renderer was last told. */
  looking: 'player' | string | null;
  greet: Greet;
  greeting: Greeting;
  fidget: FidgetClock;
  /** Placed standing with nothing to do and no rounds: it fidgets while idle. */
  standing: boolean;
  /** Seated alone (not in any table chat group): fidgets gently while waiting for service. */
  soloSeated: boolean;
  /** Its seeded place, for the game, in the line of townsfolk who notice the player as he gets famous. */
  fan: number;
}

/** What one visit of a room notices with. */
interface Visit {
  room: Room;
  watchers: Map<string, Watcher>;
  tables: TableChat[];
  /** Whom each character at a table looks at when nothing else draws its eye. */
  companions: Map<string, string>;
}

/** A floor point of a room in `units`, in metres on the floor. */
function inMetres(room: Room, at: FloorPoint): FloorPoint {
  return room.units === 'metres' ? at : walkSpace('metres').from(walkSpace(room.units).to(at));
}

/** Whether the player has talked with the character (the `talked` record). */
function knows(session: GameSession, character: string): boolean {
  const { met, stamps } = session.state;
  return (Object.hasOwn(met, character) && met[character]!.how === 'talked') || (stamps?.talked !== undefined && Object.hasOwn(stamps.talked, character));
}

/**
 * Has the session's room's characters notice the player (#731), in the renderer: `glance` turns a
 * head, `gesture` plays a greeting or a fidget once with the upper body, `play` a table's clip. All
 * seeded from the week's seed, the day and the character. With reduced motion (`still`), only the
 * glances: no once-clips, no chatter.
 */
export function notice(
  session: GameSession,
  renderer: Pick<Renderer, 'glance' | 'gesture' | 'play'>,
  rounds: Pick<Patrols, 'where' | 'activity'> & Partial<Pick<Patrols, 'diningState'>>,
  still: () => boolean = () => false,
  /** The hotspot of the character the player has lines with now (app/framing.ts). */
  partner: () => string | null = () => null,
): Noticing {
  let visit: Visit | null = null;
  let clock = 0;
  let hovered: string | null = null;
  /** Who says the line up, as the speech line shows the lines: in turn. */
  let speaking: string | null = null;
  const lines = createLineQueue((line) => {
    speaking = line?.by ?? null;
  }, session);
  /** Characters on a cutscene's move or through a door, by hotspot: until when, on the clock. */
  const moving = new Map<string, number>();
  /** Characters performing (a `perform` effect): on stage, they keep their eyes on it. */
  const performing = new Set<string>();
  /** Characters a cutscene's `face` turned away from the player: they look there, not at him, till it is over. */
  const lookingAway = new Set<string>();
  /** The hotspots whose characters talk to each other now, each with whom it looks at (`chatting`). */
  let chatting: ReadonlyMap<string, string> = new Map();

  session.subscribe((event: GameEvent) => {
    if (event.type === 'roomChanged') {
      visit = null;
      chatting = new Map();
      moving.clear();
      performing.clear();
      lookingAway.clear();
    } else if (event.type === 'said') lines.say(event.line, event.by);
    else if (event.type === 'hushed') lines.hush();
    else if (event.type === 'skipped') lines.skip();
    else if (event.type === 'entityMoved') {
      performing.delete(event.hotspot);
      if (event.ms > 0) moving.set(event.hotspot, clock + event.ms);
    } else if (event.type === 'wentThrough' && event.who !== 'player') moving.set(event.who, clock + DOOR_MS * 2);
    else if (event.type === 'faced') {
      if (event.toward === 'player') lookingAway.delete(event.who);
      else lookingAway.add(event.who);
    } else if (event.type === 'performed' && event.who !== 'player') {
      if (event.perform === null) performing.delete(event.who);
      else performing.add(event.who);
    }
  });

  const seedOf = (character: string, salt: number) => noticeSeed(session.state.weekSeed ?? 0, session.state.day ?? 0, character, salt);

  /** Where the character of `hotspot` is now, in metres: on its rounds, where a `move` left it, or where it is placed. */
  const whereOf = (room: Room, watcher: Watcher): FloorPoint => {
    const { hotspot } = watcher;
    const live = rounds.where(hotspot.id);
    return inMetres(room, live ?? placedAt(session.state, session.state.room, hotspot.id, hotspot.target.at));
  };

  const onStage = (w: Watcher) => performing.has(w.hotspot.id) || w.hotspot.target.pose === 'play';
  /** Whether a character in the room has its body to itself: it may turn its head, or talk. */
  const isFree = (w: Watcher, activity: ReturnType<NonNullable<Patrols['activity']>>) =>
    !moving.has(w.hotspot.id) && !onStage(w) && !activity?.walking && !activity?.hands;

  return {
    gathered(characters) {
      if (!visit) return null;
      const { room, watchers } = visit;
      const found: { hotspot: string; at: FloorPoint }[] = [];
      for (const character of characters) {
        const w = [...watchers.values()].find((other) => other.character === character && session.isPresent(other.hotspot));
        if (!w || !isFree(w, rounds.activity?.(w.hotspot.id) ?? null)) return null;
        found.push({ hotspot: w.hotspot.id, at: whereOf(room, w) });
      }
      return found;
    },
    player() {
      return visit && !session.state.hidden ? inMetres(visit.room, session.state.at) : null;
    },
    chatting(toward) {
      chatting = toward ?? new Map();
    },
    shown() {
      const { content, state } = session;
      const room = content.rooms[state.room];
      visit = null;
      if (!room) return;
      const watchers = new Map<string, Watcher>();
      const sitters: { hotspot: string; seat?: string; at: FloorPoint }[] = [];
      for (const h of room.hotspots) {
        if (!('entity' in h.target) || h.memory !== undefined || !Object.hasOwn(content.characters, h.target.entity)) continue;
        const target = h.target;
        const moved = Object.hasOwn(state.placed, `${state.room}/${h.id}`);
        const fixed = !target.patrol && !target.visit && !target.serves && !target.seats;
        const unscheduled = fixed && !target.orders;
        const standing = unscheduled && target.pose === undefined && (moved || (target.seat === undefined && target.clip === undefined));
        // Seated where it is placed, for good (including seated diners with `orders`): it sits at a
        // table with those seated in the same seat group or near it.
        if (fixed && !moved && target.seat !== undefined && !isVisitingHotspot(room, h) && session.isPresent(h)) {
          sitters.push({ hotspot: h.id, seat: target.seat, at: inMetres(room, target.at) });
        }
        watchers.set(h.id, {
          hotspot: h as Watcher['hotspot'],
          character: target.entity,
          looking: null,
          greet: FRESH_GREET,
          greeting: greetingOf(seedOf(target.entity, 1)),
          fidget: fidgetClock(seedOf(target.entity, 2)),
          standing,
          soloSeated: false,
          fan: noticeSeed(state.weekSeed ?? 0, 0, target.entity, 4),
        });
      }
      const tables = tablesOf(sitters, room.seatGroups).map((members) => tableChat(members, seedOf(`table:${members.join(',')}`, 3)));
      const tableMembers = new Set(tables.flatMap((t) => t.members));
      for (const s of sitters) {
        if (!tableMembers.has(s.hotspot)) {
          const w = watchers.get(s.hotspot);
          if (w) w.soloSeated = true;
        }
      }
      visit = { room, watchers, tables, companions: new Map() };
    },
    hovered(hotspot) {
      hovered = hotspot;
    },
    frame(dtMs) {
      clock += dtMs;
      for (const [hotspot, until] of moving) if (until <= clock) moving.delete(hotspot);
      const { content, state } = session;
      if (!visit || content.rooms[state.room] !== visit.room) return;
      const { room, watchers, companions } = visit;
      const calm = !still();
      const cutscene = state.cue !== null;
      const busy = cutscene || state.talking !== undefined || state.chat !== undefined || state.choosing !== undefined || state.prompting !== undefined;
      const inConversation = (w: Watcher) => state.talking === w.character || state.chat === w.character;
      const present = new Map<string, boolean>();
      const isHere = (w: Watcher) => {
        let here = present.get(w.hotspot.id);
        if (here === undefined) present.set(w.hotspot.id, (here = session.isPresent(w.hotspot)));
        return here;
      };

      // A table's chatter (#731): who talks, the clips they play, and whom each looks at.
      for (let i = 0; i < visit.tables.length; i++) {
        if (cutscene) break;
        const stepped = stepTableChat(visit.tables[i]!, dtMs);
        visit.tables[i] = stepped.chat;
        for (const action of stepped.actions) {
          const w = watchers.get(action.hotspot);
          if (!w || !isHere(w) || inConversation(w) || onStage(w) || chatting.has(action.hotspot)) continue;
          if (action.type === 'look') companions.set(action.hotspot, action.toward);
          else if (calm) {
            let clip: TableClip | SeatedClip | 'idle' = action.clip;
            if (clip === 'drink') {
              // Tracked diners match what is actually on their table (`eat` for food, `drink` for
              // drinks) and never pantomime drinking from an empty place while waiting to be served.
              const dining = rounds.diningState?.(action.hotspot);
              if (dining?.active) clip = dining.clip ?? 'idle';
            }
            renderer.play(action.hotspot, clip);
          }
        }
      }

      if (!cutscene && speaking === null) lookingAway.clear();
      const player = state.hidden ? null : inMetres(room, state.at);
      // How many of the townsfolk turn to look at him as he walks by: more as he gets famous.
      const share = noticeShare(content, state);
      let speaker: { who: string; at: FloorPoint } | null = null;
      if (speaking === 'player') speaker = player && { who: 'player', at: player };
      else if (speaking !== null) {
        const by = [...watchers.values()].find((w) => w.character === speaking && isHere(w));
        if (by) speaker = { who: by.hotspot.id, at: whereOf(room, by) };
      }

      for (const w of watchers.values()) {
        const id = w.hotspot.id;
        const here = isHere(w);
        const activity = rounds.activity?.(id) ?? null;
        const travelling = moving.has(id);
        const free = here && isFree(w, activity);
        const chatsWith = chatting.get(id);
        const at = whereOf(room, w);
        // 1 and 4: it glances at the speaker of the line up, the player near it or pointing at it, or its companion.
        // Turned away by a cutscene, or about to have its pocket picked, it doesn't see the player.
        const unaware = lookingAway.has(id) || (!inConversation(w) && session.stealsFrom(id));
        const toward =
          chatsWith !== undefined && free && hovered !== id
            ? chatsWith
            : // Talking with the player, it looks at nobody else: not at its companion at the table, nor at who speaks nearby.
              free && !unaware && player !== null && (inConversation(w) || partner() === id)
              ? 'player'
              : glanceOf(
                { hotspot: id, at, free, companion: companions.get(id) ?? null, noticesPlayer: noticesPlayer(w.fan, share) },
                { player: unaware ? null : player, hovered: unaware ? null : hovered, speaker },
              );
        if (toward !== w.looking) {
          w.looking = toward;
          renderer.glance?.(id, toward);
        }
        // 2: the first time this visit the player comes near it, knowing it, it greets him once.
        const near = here && !unaware && player !== null && apart(at, player) <= GREET_M;
        const greeted = stepGreet(w.greet, { near, knows: knows(session, w.character), busy: busy || travelling || onStage(w) || chatsWith !== undefined });
        w.greet = greeted.greet;
        if (greeted.greets && calm) renderer.gesture?.(id, w.greeting);
        // 3: standing idle (or seated alone waiting to be served) with nothing to do, it fidgets now and then rather than freeze.
        const dining = rounds.diningState?.(id);
        const soloSeatedIdle = w.soloSeated && (!dining?.active || dining.clip === null);
        const idle =
          calm &&
          here &&
          !cutscene &&
          !inConversation(w) &&
          !travelling &&
          !onStage(w) &&
          chatsWith === undefined &&
          ((activity ? activity.idle : w.standing) || soloSeatedIdle);
        const fidgeted = stepFidget(w.fidget, dtMs, idle && !greeted.greets);
        w.fidget = fidgeted.clock;
        if (fidgeted.clip) {
          const clip = soloSeatedIdle && fidgeted.clip === 'point' ? 'listen' : fidgeted.clip;
          renderer.gesture?.(id, clip);
        }
      }
    },
  };
}
