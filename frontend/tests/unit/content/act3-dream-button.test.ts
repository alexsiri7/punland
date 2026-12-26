import { describe, expect, it } from "vitest";
import { loadContent } from "../../../src/content";
import { type GameEvent, type GameState, newGame } from "../../../src/domain";
import { apply } from "../../../src/rules";
import { having, linesOf } from './files';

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
  it("says his head is too full to dream up a song and stays put", () => {
    const { state, events } = apply(content, inOffice("3"), {
      type: "enterWorld",
      world: "dream",
    });
    const dream = content.worlds.find((w) => w.id === "dream")!;
    expect(said(events)).toEqual(linesOf(having(dream.press, { act: "3" })));
    expect(state.room).toBe("detectives-office");
  });

  it("still goes into the dream in Act 2", () => {
    // After the opening night: the glasses are in and the bartender's talk is done.
    const act2 = inOffice("2");
    const after = { ...act2, goals: [...act2.goals, "help-close"], flags: { ...act2.flags, "band-name-asked": true } };
    const { state } = apply(content, after, {
      type: "enterWorld",
      world: "dream",
    });
    expect(state.room).toBe("dream");
  });
});
