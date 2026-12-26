// @vitest-environment node
import { describe, expect, it } from "vitest";
import { loadContent } from "../../../src/content";
import { type GameState, newGame } from "../../../src/domain";
import { apply, type Command, type GameEvent, news } from "../../../src/rules";

// Things that are new in the online world flash, and so do the doors that lead to them and the
// Online world's button while the player is elsewhere (Alex, 2026-12-10). Only what is new about
// the player since they first came in flashes, not everything on the first visit (Alex, 2026-12-12).

const content = loadContent();
const tick = (dtMs = 50): Command => ({ type: "tick", dtMs });

/** Applies the command, then ticks until the player stands still and nothing waits. */
function play(
  state: GameState,
  command: Command,
): { state: GameState; events: GameEvent[] } {
  let step = apply(content, state, command);
  const events = [...step.events];
  for (
    let i = 0;
    i < 2000 &&
    (step.state.walk !== null ||
      step.state.cue !== null ||
      step.state.saying !== null);
    i++
  ) {
    step = apply(content, step.state, tick(200));
    events.push(...step.events);
  }
  return { state: step.state, events };
}

/** Act 2, online, in `room`: a morning after the phone was found (Online opens then). */
const online = (room: string, more: Partial<GameState> = {}): GameState => ({
  ...newGame(content),
  act: "2",
  day: 1,
  flags: { "online-open": true, "page-made": true },
  room,
  at: content.rooms[room]!.start ?? newGame(content).at,
  visited: ["coach-station", room],
  // Billy Gruff has told him what a band needs, so clicking him tags him (Alex, 2026-12-22).
  addedGoals: ["prime-slot", "top-charts"],
  ...more,
});

/** The player has come into the online world: what is there now has been seen. */
const seen = (state: GameState): GameState => apply(content, state, tick()).state;

describe("news in the online world", () => {
  it("flashes nothing on the first visit", () => {
    const first = online("feed", { stats: { followers: 12 } });
    expect(news(content, first).hotspots).toEqual([]);
    expect(news(content, seen(first)).hotspots).toEqual([]);
    expect(news(content, { ...seen(first), room: "trending" }).hotspots).toEqual([]);
  });

  it("does not flash a daily action that is ready again: the player has seen it before", () => {
    // Alex, 2026-12-16: "Sometimes, online blinks, but inside the online world there is nothing".
    const state = seen(online("feed"));
    expect(news(content, state).hotspots).not.toContain("superfan");
    const after = play(state, { type: "activate", hotspot: "superfan" }).state;
    expect(after.flags["online-tagged-billy"]).toBe(true);
    expect(news(content, after).hotspots).not.toContain("superfan");
    // What the tag brought (more likes, the first followers) is news until looked at.
    let looked = after;
    for (const id of news(content, after).hotspots) looked = play(looked, { type: "activate", hotspot: id }).state;
    expect(news(content, looked).hotspots).toEqual([]);
    // The next day it is ready again, but the same as before: not news, and the button stays quiet.
    const tomorrow = { ...looked, day: (looked.day ?? 0) + 1 };
    expect(news(content, tomorrow).hotspots).not.toContain("superfan");
    expect(news(content, { ...tomorrow, room: "coach-station" }).worlds).toEqual([]);
  });

  it("flashes a thing again once it has something else to show", () => {
    const looked = play(seen(online("feed")), {
      type: "activate",
      hotspot: "likes",
    }).state;
    expect(news(content, looked).hotspots).not.toContain("likes");
    expect(
      news(content, { ...looked, stats: { "online-presence": 5 } }).hotspots,
    ).toContain("likes");
  });

  it("flashes a thing that came into the room after, until it is looked at", () => {
    const state = seen(online("feed"));
    const more = { ...state, stats: { ...state.stats, followers: 12 } };
    expect(news(content, more).hotspots).toContain("followers-10");
    const after = play(more, {
      type: "activate",
      hotspot: "followers-10",
    }).state;
    expect(news(content, after).hotspots).not.toContain("followers-10");
  });

  it("does not flash what was always there", () => {
    const state = seen(online("feed"));
    expect(news(content, state).hotspots).not.toContain("likes");
    expect(news(content, { ...state, room: "timeline" }).hotspots).not.toContain("thread");
    expect(news(content, { ...state, room: "trending" }).hotspots).not.toContain(
      "treadmill",
    );
  });

  it("flashes nothing while a cutscene plays: the band turning up for a photo shoot", () => {
    // Seen before the band turned up, so the band at the shoot is new.
    const before = seen(online("photo-booth", { band: [{ character: "bob-marrow", instrument: "ukulele" }] }));
    const state = { ...before, flags: { ...before.flags, "photo-shoot": true } };
    expect(news(content, state).hotspots).toContain("shoot-bob-marrow");
    const cutscene = { ...state, cue: { ms: 1000, effects: [], hotspot: null } };
    expect(news(content, cutscene).hotspots).toEqual([]);
  });

  it("flashes the app tile on the phone map leading to a room with news", () => {
    const state = seen(online("trending"));
    const more = { ...state, stats: { ...state.stats, followers: 12 } };
    expect(news(content, { ...more, room: "feed" }).hotspots).toContain("followers-10");
    const looked = play({ ...more, room: "feed" }, { type: "activate", hotspot: "followers-10" }).state;
    const far = { ...looked, room: "trending", at: content.rooms.trending!.start ?? looked.at };
    const charted = seen(far);
    const later = { ...charted, stats: { ...charted.stats, "online-presence": 500 } };
    expect(news(content, { ...later, room: "feed" }).hotspots).toContain("likes");
    expect(news(content, { ...later, room: "phone-map" }).hotspots).toContain("bird-place");
  });

  it("flashes the phone for news in another online room, not for news in the room the player is in", () => {
    const state = seen(online("trending"));
    // Nothing new yet: the phone is still.
    expect(news(content, state).phone).toBe(false);
    const more = { ...state, stats: { ...state.stats, followers: 12 } };
    // The feed has news: from Trending the phone flashes, it leads there.
    expect(news(content, more).phone).toBe(true);
    // In the feed itself the news flashes in the room, and the phone has nothing else to show.
    expect(news(content, { ...more, room: "feed" }).phone).toBe(false);
    // On the phone's map the app tiles flash instead.
    expect(news(content, { ...more, room: "phone-map" }).phone).toBe(false);
    // Not on the street, and not while a cutscene plays.
    expect(news(content, { ...more, room: "coach-station" }).phone).toBe(false);
    expect(news(content, { ...more, cue: { ms: 1000, effects: [], hotspot: null } }).phone).toBe(false);
  });

  it("flashes the Online world only for news the player can reach from where they come in", () => {
    const state = seen(online("feed"));
    const more = { ...state, stats: { ...state.stats, followers: 12 } };
    const street = { ...more, room: "coach-station" };
    expect(news(content, street).worlds).toEqual(["online"]);
    // Coming back in where a room with no way to the feed was left: the news can't be reached from there.
    const away = { ...street, journey: { ...street.journey, left: { online: { room: "feed-later", at: content.rooms["feed-later"]!.start ?? state.at } } } };
    expect(news(content, away).worlds).toEqual([]);
  });

  it("flashes the Online world from the street while it holds news, and not once in it", () => {
    const state = seen(online("feed"));
    const more = { ...state, stats: { ...state.stats, followers: 12 } };
    const street = { ...more, room: "coach-station" };
    expect(news(content, street).worlds).toEqual(["online"]);
    expect(news(content, more).worlds).toEqual([]);
    expect(news(content, { ...street, flags: {} }).worlds).toEqual([]);
    // Never been in: nothing there is news yet.
    expect(news(content, { ...online("feed"), room: "coach-station" }).worlds).toEqual([]);
  });

  it("keeps what was seen and tried in the save", async () => {
    const { fromSave, toSave } = await import("../../../src/domain");
    const after = play(seen(online("feed")), {
      type: "activate",
      hotspot: "superfan",
    }).state;
    expect(after.checked?.["@online"]).toEqual([]);
    const back = fromSave(toSave(after, content), content);
    expect(back.checked).toEqual(after.checked);
  });
});

describe("news in the online world when an act starts", () => {
  it("flashes what Act 3 brings to the inbox in a game started at Act 3", async () => {
    // Alex, 2026-12-12: "I entered online in the start of act 3. I expect 3 things to be marked as new".
    const { startState } = await import("../../../src/app/draft");
    const start = startState(content, { act: "3" });
    if (!("state" in start)) throw new Error(start.problem);
    // The detectives' ad is on the timeline (story sync, 12 Dec): Starchy and Husk write in once it is seen.
    const ad = { ...start.state, flags: { ...start.state.flags, "detectives-ad": true } };
    const inbox = seen({ ...ad, room: "inbox", at: content.rooms.inbox!.start ?? ad.at });
    expect(news(content, inbox).hotspots).toEqual(
      expect.arrayContaining(["starchy", "husk"]),
    );
    // What was there in Act 2 too doesn't flash.
    expect(news(content, inbox).hotspots).not.toContain("spam");
  });

  it("flashes what the new act brings to a player who never went online in the act before", async () => {
    const { seenBefore } = await import("../../../src/rules");
    const base = online("coach-station");
    const never: GameState = { ...base, act: "3", room: "coach-station", flags: { ...base.flags, "detectives-ad": true } };
    const inbox = seen({ ...seenBefore(content, never), room: "inbox", at: content.rooms.inbox!.start ?? never.at });
    expect(news(content, inbox).hotspots).toEqual(expect.arrayContaining(["starchy", "husk"]));
  });
});
