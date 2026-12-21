import { type Content, type GameState, type Hotspot, worldMapOf } from "../domain";
import { faceOf, isPresent, isUnlocked, NEWS_WORLDS } from "./apply";

/**
 * What is new for the player in a news world (the online world), which the UI flashes: the
 * hotspots of the room the player is in that are news, the doors of that room that lead to news
 * (through as many rooms as it takes), the worlds other than the player's own that hold news, and
 * whether the phone (the world's map) leads to news.
 */
export interface News {
  hotspots: string[];
  worlds: string[];
  /** Whether the world's phone (its world map, which the Phone button opens) leads to news elsewhere in it. */
  phone: boolean;
}

/**
 * The key in `checked` that says the player has seen a news world: from their first step into it,
 * what each of its rooms showed then is what they have seen (rules `checking`).
 */
export const seenKey = (world: string): string => `@${world}`;

/**
 * Whether a present hotspot is news, something about the player they haven't seen yet (Alex,
 * 2026-12-12): it offers an interaction with conditions (one that came with the story) that the
 * player has never seen it offer, so a daily action ready again is not news (2026-12-16); or
 * it came into the room by its own conditions after the player first came into the world. What
 * was there when they first came in is not news.
 */
export function isNews(
  content: Content,
  state: GameState,
  room: string,
  hotspot: Hotspot,
): boolean {
  const face = faceOf(content, state, hotspot);
  const gated = face.filter(
    (i) => (hotspot.interactions[i]!.when ?? []).length > 0,
  );
  const checked = state.checked?.[`${room}/${hotspot.id}`];
  if (checked === undefined) {
    const world = content.rooms[room]?.world;
    if (world === undefined || state.checked?.[seenKey(world)] === undefined)
      return false;
    return gated.length > 0 || (hotspot.presentWhen ?? []).length > 0;
  }
  return gated.some((i) => !checked.includes(i));
}

/** The room a hotspot's `go` leads to now, if it is a door. */
function doorTo(
  content: Content,
  state: GameState,
  hotspot: Hotspot,
): string | undefined {
  for (const i of faceOf(content, state, hotspot)) {
    const interaction = hotspot.interactions[i]!;
    if (interaction.verb !== "go") continue;
    for (const effect of interaction.effects)
      if ("goTo" in effect && typeof effect.goTo === "string")
        return effect.goTo;
  }
  return undefined;
}

/** What is new in the game now (see `News`). */
export function news(content: Content, state: GameState): News {
  const present = (room: string) =>
    (content.rooms[room]?.hotspots ?? []).filter((h) =>
      isPresent(content, state, h),
    );
  /** Whether `room` holds news, or a door (or the world's Phone/map hub) leads to news, without going back through `past`. */
  const holds = (room: string, past: Set<string>): boolean => {
    past.add(room);
    const roomWorldId = content.rooms[room]?.world;
    if (
      present(room).some((h) => {
        if (isNews(content, state, room, h)) return true;
        const to = doorTo(content, state, h);
        return (
          to !== undefined &&
          !past.has(to) &&
          content.rooms[to]?.world === roomWorldId &&
          holds(to, past)
        );
      })
    ) {
      return true;
    }
    if (room === "cookie-bridge" && !past.has("feed") && holds("feed", past)) {
      return true;
    }
    const roomWorld = content.worlds.find((w) => w.id === roomWorldId);
    const worldMap = roomWorld ? worldMapOf(content, roomWorld) : undefined;
    if (
      worldMap !== undefined &&
      worldMap !== room &&
      room !== "feed-later" &&
      room !== "photo-booth-later" &&
      !past.has(worldMap)
    ) {
      return holds(worldMap, past);
    }
    return false;
  };
  const here = content.rooms[state.room];
  // Nothing in the room flashes while a cutscene plays: the band turning up for a photo shoot isn't news.
  const hotspots =
    here && NEWS_WORLDS.includes(here.world) && state.cue === null
      ? present(state.room).flatMap((h) => {
          if (isNews(content, state, state.room, h)) return [h.id];
          const to = doorTo(content, state, h);
          return to !== undefined &&
            content.rooms[to]?.world === here.world &&
            holds(to, new Set([state.room]))
            ? [h.id]
            : [];
        })
      : [];
  // A world's button flashes only for news the player can reach from where they would come in
  // (where they left it, else its start): never for a room with no way to it from there.
  const away = content.worlds
    .filter(
      (w) =>
        NEWS_WORLDS.includes(w.id) &&
        w.id !== here?.world &&
        isUnlocked(content, state, w),
    )
    .filter((w) => {
      const arrival = state.journey.left[w.id]?.room ?? w.start;
      return content.rooms[arrival]?.world === w.id && holds(arrival, new Set());
    })
    .map((w) => w.id);
  // The Phone button opens the world's map: it flashes for news in another room of the world,
  // reached through the map, not for what is new in the room the player is in (Alex, 2026-12-21).
  const hereWorld = content.worlds.find((w) => w.id === here?.world);
  const phoneMap = hereWorld ? worldMapOf(content, hereWorld) : undefined;
  const phone =
    hereWorld !== undefined &&
    NEWS_WORLDS.includes(hereWorld.id) &&
    state.cue === null &&
    phoneMap !== undefined &&
    phoneMap !== state.room &&
    holds(phoneMap, new Set([state.room]));
  return { hotspots, worlds: away, phone };
}
