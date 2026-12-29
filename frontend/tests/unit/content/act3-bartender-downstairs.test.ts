// @vitest-environment node
import { describe, expect, it } from "vitest";
import { loadContent } from "../../../src/content";
import {
  type Command,
  type GameEvent,
  type GameState,
  newGame,
} from "../../../src/domain";
import { startState } from "../../../src/app/draft";
import { apply, isPresent } from "../../../src/rules";
import { having, hotspotIn, linesOf } from "./files";

const content = loadContent();

function play(
  state: GameState,
  commands: readonly Command[],
): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  for (const command of commands) {
    let step = apply(content, state, command);
    events.push(...step.events);
    let guard = 0;
    while ((step.state.walk || step.state.cue) && guard < 4000) {
      step = apply(content, step.state, { type: "tick", dtMs: 100 });
      events.push(...step.events);
      guard++;
    }
    state = step.state;
  }
  return { state, events };
}

/** Act 3, Bark's show seen, the rat in the last stall talked to, Felix's glasses on. */
function afterTheShow(
  room: "pub" | "holding-pen",
  flags: Record<string, boolean> = {},
): GameState {
  const base = newGame(content);
  return {
    ...base,
    act: "3",
    room,
    at: { ...content.rooms[room]!.start },
    goals: ["find-out", "meet-detectives", "leave-home", "meet-at-station"],
    addedGoals: ["clear-name", "rescue-song-master"],
    flags: {
      ...base.flags,
      "crows-agreed": true,
      "back-in-punland": true,
      "bark-on-stage": true,
      "bark-show-seen": true,
      "stall-rat-talked": true,
      "bark-key-seen": true,
      "bartender-upstairs": true,
      ...flags,
    },
    inventory: {
      carried: ["incognito-glasses", "backstage-pass"],
      pickedUp: ["incognito-glasses"],
    },
    worn: ["incognito-glasses"],
  };
}

const hotspot = (room: string, id: string) =>
  content.rooms[room]!.hotspots.find((h) => h.id === id)!;

describe("Act 3: the bartender is downstairs at Bark's show, ignoring Felix until glasses off", () => {
  it("Act 3 begins with her up behind the bar", () => {
    const start = startState(content, { act: "3" });
    if ("problem" in start) throw new Error(start.problem);
    expect(start.state.flags["bartender-upstairs"]).toBe(true);
    expect(content.acts.find((a) => a.id === "3")!.onStart).toContainEqual({
      set: "bartender-upstairs",
      to: true,
    });
  });

  it("she is already downstairs at Bark’s show, ignoring Felix in his glasses", () => {
    expect(
      isPresent(
        content,
        afterTheShow("holding-pen"),
        hotspot("holding-pen", "bartender"),
      ),
    ).toBe(true);
    expect(
      isPresent(content, afterTheShow("pub"), hotspot("pub", "bartender")),
    ).toBe(false);
    const looked = play(afterTheShow("holding-pen"), [
      { type: "activate", hotspot: "bartender" },
    ]);
    const lines = looked.events.flatMap((e) => (e.type === "said" ? [e.line] : []));
    const ignoreLines = linesOf(
      having(
        hotspotIn(content, "holding-pen", "bartender").interactions.filter(
          (i) => i.item === undefined && !JSON.stringify(i.when ?? []).includes("bartender-knows"),
        ),
        { act: "3" },
        { flag: "bark-show-seen" },
        { not: { goal: "rescue-song-master" } },
      ),
    );
    expect(lines).toEqual(expect.arrayContaining(ignoreLines));
    expect(looked.state.inventory.carried).not.toContain("stall-key");
  });

  it("glasses off for her downstairs: she knows him, plays the mad fan, and gets the stall key", () => {
    let { state } = play(afterTheShow("holding-pen"), [
      { type: "select", item: "incognito-glasses" },
    ]);
    ({ state } = play(state, [{ type: "activate", hotspot: "bartender" }]));
    expect(state.flags["bartender-knows"]).toBe(true);
    expect(state.worn).toContain("incognito-glasses");
    expect(state.inventory.carried).toContain("stall-key");
  });

  it("once the Song Master is rescued she is back behind the bar too", () => {
    const state = {
      ...afterTheShow("pub", { "bartender-knows": true }),
      goals: ["rescue-song-master"],
    };
    expect(isPresent(content, state, hotspot("pub", "bartender"))).toBe(true);
  });
});

/** The lines said when Paws comes into the Holding Pen with these flags. */
function comingIn(flags: Record<string, boolean>, goals: string[] = []) {
  const start = afterTheShow("pub", flags);
  const { state, events } = play(
    { ...start, room: "bathroom", at: { ...content.rooms.bathroom!.start }, goals: [...start.goals, ...goals] },
    [{ type: "activate", hotspot: "door" }],
  );
  return { state, lines: events.flatMap((e) => (e.type === "said" ? [e.line] : [])) };
}

describe("Act 3: Bark calls a fan up on stage once Paws has found the rat in the stall", () => {
  const showLines = linesOf(having(content.rooms["holding-pen"]!.onStart, { set: "bark-show-seen", to: true }));
  const keyScene = having(content.rooms["holding-pen"]!.onStart, { set: "bark-key-seen", to: true });
  const [CALL, KEY] = linesOf(keyScene) as [string, string];

  it("not during the show itself, which still sets the rescue going", () => {
    const base = afterTheShow("pub", {
      "pass-photo": true,
      "bark-show-seen": false,
      "stall-rat-talked": false,
      "bark-key-seen": false,
    });
    const { state, events } = play({ ...base, at: { ...content.rooms.pub!.start }, goals: [...base.goals, "get-pass"] }, [
      { type: "activate", hotspot: "stairs" },
    ]);
    const lines = events.flatMap((e) => (e.type === "said" ? [e.line] : []));
    expect(state.room).toBe("holding-pen");
    expect(lines).toContain(showLines.at(-1));
    expect(lines).not.toContain(CALL);
    expect(state.flags["bark-show-seen"]).toBe(true);
    expect(state.goals).toContain("go-to-show");
  });

  it("not when he comes out having only seen the padlock", () => {
    const { state, lines } = comingIn({ "stall-rat-talked": false, "stall-lock-seen": true, "bark-key-seen": false });
    expect(lines).not.toContain(CALL);
    expect(state.flags["bark-key-seen"]).toBe(false);
  });

  it("when he comes back out after talking to the rat, and he spots the key", () => {
    const { state, lines } = comingIn({ "stall-lock-seen": true, "bark-key-seen": false });
    expect(lines.indexOf(CALL)).toBeGreaterThanOrEqual(0);
    expect(lines.indexOf(KEY)).toBeGreaterThan(lines.indexOf(CALL));
    expect(state.flags["bark-key-seen"]).toBe(true);
  });

  it("only once", () => {
    expect(comingIn({ "stall-lock-seen": true }).lines).not.toContain(CALL);
  });
});
