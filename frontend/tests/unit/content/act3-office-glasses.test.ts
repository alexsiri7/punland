// @vitest-environment node
import { describe, expect, it } from "vitest";
import { loadContent } from "../../../src/content";
import {
  type Command,
  type GameEvent,
  type GameState,
  newGame,
} from "../../../src/domain";
import { apply } from "../../../src/rules";
import { having, hotspotIn, linesOf } from "./files";

const content = loadContent();
const GLASSES = "incognito-glasses";

function play(
  state: GameState,
  command: Command,
): { state: GameState; events: GameEvent[] } {
  let step = apply(content, state, command);
  const events = [...step.events];
  for (
    let guard = 0;
    (step.state.walk || step.state.cue) && guard < 4000;
    guard++
  ) {
    step = apply(content, step.state, { type: "tick", dtMs: 100 });
    events.push(...step.events);
  }
  return { state: step.state, events };
}

/** On the map in Act 3, in the glasses, with the office marked. */
function onTheMap(goals: string[]): GameState {
  const base = newGame(content);
  return {
    ...base,
    act: "3",
    room: "map",
    at: { ...content.rooms["map"]!.start },
    goals: ["find-out", "meet-detectives", "leave-home", ...goals],
    flags: { ...base.flags, "crows-marked": true, "office-marked": true },
    inventory: { carried: [GLASSES, "map"], pickedUp: [GLASSES, "map"] },
    worn: [GLASSES],
  };
}

const toOffice: Command = { type: "activate", hotspot: "detectives-office" };

describe("Act 3: the glasses come off in the detectives’ office", () => {
  it("Husk knows Paws only once they are off, and they stay off", () => {
    const intro = having(content.rooms["detectives-office"]!.onStart, { reachGoal: "meet-at-station" }).effects;
    const afterOff = linesOf(intro.slice(intro.findIndex((e) => "takeOff" in e) + 1))[0]!;
    const { state, events } = play(onTheMap([]), toOffice);
    const off = events.findIndex((e) => e.type === "tookOff");
    const known = events.findIndex(
      (e) => e.type === "said" && e.line === afterOff,
    );
    expect(off).toBeGreaterThan(-1);
    expect(known).toBeGreaterThan(off);
    expect(state.room).toBe("detectives-office");
    expect(state.goals).toContain("meet-at-station");
    expect(state.worn ?? []).not.toContain(GLASSES);
  });

  it.each<[string, Command]>([
    ["the door", { type: "activate", hotspot: "door" }],
    ["the map in the bag", { type: "useItem", item: "map" }],
  ])("they are back on when he leaves by %s", (_way, leave) => {
    const office = play(onTheMap([]), toOffice).state;
    const { state } = play(office, leave);
    expect(state.room).toBe("map");
    expect(state.worn).toContain(GLASSES);
  });

  it("they come off again on the next visit", () => {
    const { state } = play(onTheMap(["meet-at-station"]), toOffice);
    expect(state.room).toBe("detectives-office");
    expect(state.worn ?? []).not.toContain(GLASSES);
  });

  it("they come off for the case board, which only its own cutscene opens", () => {
    const { state, events } = play(
      onTheMap(["meet-at-station", "question-band", "find-motive"]),
      toOffice,
    );
    expect(state.flags["board-pinned"]).toBe(true);
    expect(events.some((e) => e.type === "tookOff")).toBe(true);
    expect(state.worn ?? []).not.toContain(GLASSES);
  });

  it.each<[string, string | null]>([
    ["looking at the camera", null],
    ["using the pass on it", "backstage-pass"],
  ])("online from the office, he puts them on for Felix’s photo by %s", (_way, item) => {
    const { worn: _worn, ...bare } = onTheMap(["meet-at-station"]);
    const holding = play(
      {
        ...bare,
        room: "photo-booth",
        at: { ...content.rooms["photo-booth"]!.start },
        inventory: {
          carried: [GLASSES, "backstage-pass"],
          pickedUp: [GLASSES, "backstage-pass"],
        },
      },
      { type: "select", item },
    ).state;
    const shoot = hotspotIn(content, "photo-booth", "camera").interactions.find(
      (i) => (item ? i.item === item : i.item === undefined) && i.effects.some((e) => "give" in e && e.give === "booth-photo"),
    )!.effects;
    const afterWear = linesOf(shoot.slice(shoot.findIndex((e) => "wear" in e) + 1))[0]!;
    const { state, events } = play(holding, {
      type: "activate",
      hotspot: "camera",
    });
    const on = events.findIndex((e) => e.type === "wore");
    const felix = events.findIndex(
      (e) => e.type === "said" && e.line === afterWear,
    );
    expect(on).toBeGreaterThan(-1);
    expect(felix).toBeGreaterThan(on);
    expect(state.inventory.carried).toContain("booth-photo");
  });

  it("they are on in the street when he uses the map from the photo studio", () => {
    const office = play(onTheMap(["meet-at-station"]), toOffice).state;
    const { state } = play(
      {
        ...office,
        room: "photo-booth",
        at: { ...content.rooms["photo-booth"]!.start },
        journey: {
          ...office.journey,
          left: {
            ...office.journey.left,
            street: { room: "detectives-office", at: office.at },
          },
        },
        worn: [GLASSES],
      },
      { type: "useItem", item: "map" },
    );
    expect(state.room).toBe("map");
    expect(state.worn).toContain(GLASSES);
  });

  it("once the Song Master is rescued they stay off by the door", () => {
    const office = play(
      onTheMap(["meet-at-station", "rescue-song-master"]),
      toOffice,
    ).state;
    const { state } = play(office, { type: "activate", hotspot: "door" });
    expect(state.room).not.toBe("detectives-office");
    expect(state.worn ?? []).not.toContain(GLASSES);
  });
});
