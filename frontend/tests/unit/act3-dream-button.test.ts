import { describe, expect, it } from "vitest";
import { loadContent } from "../../src/content";
import { type GameEvent, type GameState, newGame } from "../../src/domain";
import { apply } from "../../src/rules";

// Act 3 is about clearing his name: the Dream button doesn't write songs then (Alex, 2026-12-16).
// The case's own dream on the detectives' sofa still goes in by its goTo.
const content = loadContent();
const said = (events: GameEvent[]) =>
  events.flatMap((e) => (e.type === "said" ? [e.line] : []));

function inOffice(act: string): GameState {
  const base = newGame(content);
  return {
    ...base,
    act,
    room: "detectives-office",
    at: { ...content.rooms["detectives-office"]!.start },
    flags: { ...base.flags, "dream-open": true },
  };
}

describe("the Dream button in Act 3", () => {
  it("says there is no time to write a song and stays put", () => {
    const { state, events } = apply(content, inOffice("3"), {
      type: "enterWorld",
      world: "dream",
    });
    expect(said(events)).toEqual([
      "No time to write a song. I need to clear my name.",
    ]);
    expect(state.room).toBe("detectives-office");
  });

  it("still goes into the dream in Act 2", () => {
    const { state } = apply(content, inOffice("2"), {
      type: "enterWorld",
      world: "dream",
    });
    expect(state.room).toBe("dream");
  });
});
