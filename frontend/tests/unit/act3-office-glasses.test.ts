// @vitest-environment node
import { describe, expect, it } from "vitest";
import { loadContent } from "../../src/content";
import {
  type Command,
  type GameEvent,
  type GameState,
  newGame,
} from "../../src/domain";
import { apply } from "../../src/rules";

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
    const { state, events } = play(onTheMap([]), toOffice);
    const off = events.findIndex((e) => e.type === "tookOff");
    const known = events.findIndex(
      (e) => e.type === "said" && e.line.startsWith("There he is!"),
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
});
