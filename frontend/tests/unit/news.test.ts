// @vitest-environment node
import { describe, expect, it } from "vitest";
import { loadContent } from "../../src/content";
import { type GameState, newGame } from "../../src/domain";
import { apply, type Command, type GameEvent, news } from "../../src/rules";

// Things that are new in the online world flash, and so do the doors that lead to them and the
// Online world's button while the player is elsewhere (Alex, 2026-12-10).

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

/** Act 2, online, in `room`. */
const online = (room: string, more: Partial<GameState> = {}): GameState => ({
  ...newGame(content),
  act: "2",
  flags: { "online-open": true },
  room,
  at: content.rooms[room]!.start ?? newGame(content).at,
  visited: ["coach-station", room],
  ...more,
});

describe("news in the online world", () => {
  it("flashes a daily action that is ready, until the player does it", () => {
    const state = online("feed");
    expect(news(content, state).hotspots).toContain("superfan");
    const after = play(state, { type: "activate", hotspot: "superfan" }).state;
    expect(after.flags["online-tagged-billy"]).toBe(true);
    expect(news(content, after).hotspots).not.toContain("superfan");
    // The next day it is ready again, and new again.
    expect(
      news(content, { ...after, day: (after.day ?? 0) + 1 }).hotspots,
    ).toContain("superfan");
  });

  it("flashes a thing again once it has something else to show", () => {
    const looked = play(online("feed"), {
      type: "activate",
      hotspot: "likes",
    }).state;
    expect(news(content, looked).hotspots).not.toContain("likes");
    expect(
      news(content, { ...looked, stats: { "online-presence": 5 } }).hotspots,
    ).toContain("likes");
  });

  it("flashes a thing that came into the room until it is looked at", () => {
    const state = online("feed", { stats: { followers: 12 } });
    expect(news(content, state).hotspots).toContain("followers-10");
    const after = play(state, {
      type: "activate",
      hotspot: "followers-10",
    }).state;
    expect(news(content, after).hotspots).not.toContain("followers-10");
  });

  it("does not flash what was always there", () => {
    expect(news(content, online("feed")).hotspots).not.toContain("likes");
    expect(news(content, online("timeline")).hotspots).not.toContain("thread");
    expect(news(content, online("trending")).hotspots).not.toContain(
      "kale-ie-jenner",
    );
  });

  it("flashes nothing while a cutscene plays: the band turning up for a photo shoot", () => {
    const state = online("photo-booth", {
      band: [{ character: "bob-marrow", instrument: "ukulele" }],
      flags: { "online-open": true, "photo-shoot": true },
    });
    expect(news(content, state).hotspots).toContain("shoot-bob-marrow");
    const cutscene = { ...state, cue: { ms: 1000, effects: [], hotspot: null } };
    expect(news(content, cutscene).hotspots).toEqual([]);
  });

  it("flashes the door to a room with news, and through it to the rooms beyond", () => {
    const state = online("feed");
    // The viral lamp in trending is a daily action, two rooms away through the timeline.
    expect(news(content, { ...state, room: "trending" }).hotspots).toContain(
      "viral",
    );
    expect(news(content, state).hotspots).toContain("to-timeline");
  });

  it("flashes the Online world from the street while it holds news, and not once in it", () => {
    const street = { ...online("feed"), room: "coach-station" };
    expect(news(content, street).worlds).toEqual(["online"]);
    expect(news(content, online("feed")).worlds).toEqual([]);
    expect(news(content, { ...street, flags: {} }).worlds).toEqual([]);
  });

  it("keeps what was tried in the save", async () => {
    const { fromSave, toSave } = await import("../../src/domain");
    const after = play(online("feed"), {
      type: "activate",
      hotspot: "superfan",
    }).state;
    const back = fromSave(toSave(after, content), content);
    expect(back.checked).toEqual(after.checked);
  });
});
