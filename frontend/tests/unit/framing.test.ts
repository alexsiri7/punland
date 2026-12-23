import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { playGame } from "../../src/app/game";
import { GameSession } from "../../src/app/session";
import {
  type Content,
  type GameState,
  newGame,
  speechMs,
} from "../../src/domain";
import { FakeRenderer } from "./fakes/renderer";
import { content, editedRoom } from "./fixtures/content";

// Close-up (dialogue spec): the room is drawn close up on the player and the character they talk
// to, in a conversation and while lines go between them, and in its own view otherwise.

describe("close-ups", () => {
  let container: HTMLElement;
  let renderer: FakeRenderer;
  let game: GameSession;

  async function start(state: GameState, from: Content = content) {
    container?.remove();
    container = document.createElement("div");
    document.body.append(container);
    renderer = new FakeRenderer();
    game = new GameSession(from, state, { save: async () => {} });
    await playGame(container, game, renderer, {
      turn: () => new Promise(() => {}),
    });
  }

  beforeEach(() => vi.useFakeTimers());
  afterEach(() => {
    container.remove();
    vi.useRealTimers();
  });

  async function walk() {
    while (game.state.walk || game.state.cue) {
      renderer.step(100);
      await vi.advanceTimersByTimeAsync(0);
    }
  }

  const closeUps = () =>
    renderer.calls.flatMap((call) =>
      call.method === "setCloseUp" ? [call.hotspot] : [],
    );

  it("turns two characters to each other when they talk, with no close-up on the player", async () => {
    const given = editedRoom("pub", (room) => {
      room.onStart = [
        {
          effects: [
            { say: "Evening.", by: "busker" },
            { say: "Quiet tonight.", by: "bartender" },
          ],
        },
      ];
    });
    await start({ ...newGame(given), room: "pub" }, given);
    await vi.advanceTimersByTimeAsync(
      speechMs("Evening.") + speechMs("Quiet tonight.") + 500,
    );
    renderer.step(16);
    expect(closeUps().filter((h) => h !== null)).toEqual([]);
    expect(renderer.calls).toContainEqual({
      method: "face",
      hotspot: "busker",
      toward: "bartender",
    });
    expect(renderer.calls).toContainEqual({
      method: "face",
      hotspot: "bartender",
      toward: "busker",
    });
  });

  it("is on the character for a conversation, until the player leaves it", async () => {
    await start({ ...newGame(content), room: "pub" });
    game.dispatch({ type: "activate", hotspot: "bartender" });
    await walk();
    expect(closeUps()).toEqual(["bartender"]);
    container.querySelector<HTMLButtonElement>(".dialogue-leave")!.click();
    expect(closeUps()).toEqual(["bartender", null]);
  });

  it("keeps the room's view for a closeUp: false character's chat it didn't open by clicking it, the two turned to each other", async () => {
    // Owner 2026-12-12: Starchy's many chats in Act 3 zoomed in each time and broke the flow.
    const wide = editedRoom("pub", (room) =>
      room.hotspots
        .find((h: { id: string }) => h.id === "bar")
        .interactions.unshift({ verb: "look", effects: [{ talk: "bartender" }] }),
    );
    wide.characters = {
      ...wide.characters,
      bartender: { ...wide.characters.bartender!, closeUp: false },
    };
    await start({ ...newGame(wide), room: "pub" }, wide);
    game.dispatch({ type: "activate", hotspot: "bar" });
    await walk();
    expect(game.state.talking).toBe("bartender");
    expect(closeUps().filter((h) => h !== null)).toEqual([]);
    expect(renderer.calls).toContainEqual({
      method: "face",
      hotspot: "bartender",
      toward: "player",
    });
    expect(renderer.calls).toContainEqual({
      method: "face",
      hotspot: "player",
      toward: "bartender",
    });
  });

  it("is close up on a closeUp: false character when the player opens the chat", async () => {
    // Owner 2026-12-16: "We seem to have removed the chat-zoom for Starchy altogether, please allow it back."
    const wide: Content = {
      ...content,
      characters: {
        ...content.characters,
        bartender: { ...content.characters.bartender!, closeUp: false },
      },
    };
    await start({ ...newGame(wide), room: "pub" }, wide);
    game.dispatch({ type: "activate", hotspot: "bartender" });
    await walk();
    expect(closeUps()).toEqual(["bartender"]);
    container.querySelector<HTMLButtonElement>(".dialogue-leave")!.click();
    expect(closeUps()).toEqual(["bartender", null]);
  });

  it("keeps the room's view while the player and the character sit side by side (schema 1.76)", async () => {
    // A guest on the sofa beside him: the room's view frames the two, and they turn to each other.
    const sofa = editedRoom("pub", (room) =>
      room.hotspots
        .find((h: { id: string }) => h.id === "bar")
        .interactions.unshift({
          verb: "look",
          effects: [{ sit: "stool-2", by: "bartender" }, { sit: "stool-1" }, { talk: "bartender" }],
        }),
    );
    await start({ ...newGame(sofa), room: "pub" }, sofa);
    game.dispatch({ type: "activate", hotspot: "bar" });
    await walk();
    expect(game.state.talking).toBe("bartender");
    expect(closeUps().filter((h) => h !== null)).toEqual([]);
    expect(renderer.calls).toContainEqual({ method: "face", hotspot: "player", toward: "bartender" });
  });

  it("holds the close-up when the character ends the conversation, until Leave", async () => {
    container?.remove();
    container = document.createElement("div");
    document.body.append(container);
    renderer = new FakeRenderer();
    game = new GameSession(
      content,
      { ...newGame(content), room: "pub" },
      { save: async () => {} },
    );
    await playGame(container, game, renderer, {
      turn: async () => ({
        line: "Not tonight, kid.",
        options: [],
        ended: true,
      }),
    });
    game.dispatch({ type: "activate", hotspot: "bartender" });
    await walk();
    await vi.advanceTimersByTimeAsync(0);
    expect(closeUps()).toEqual(["bartender"]);
    container.querySelector<HTMLButtonElement>(".dialogue-leave")!.click();
    expect(closeUps()).toEqual(["bartender", null]);
  });

  it("keeps a conversation close-up while the player tries to walk away", async () => {
    await start({ ...newGame(content), room: "pub" });
    game.dispatch({ type: "activate", hotspot: "bartender" });
    await walk();
    game.dispatch({ type: "walk", to: { x: 600, y: 585 } });
    renderer.step(100);
    // Walking is refused while the conversation is open (dialogue spec, "Leaving and failure").
    expect(closeUps()).toEqual(["bartender"]);
  });

  it("holds while a character and the player trade lines in a cutscene, then goes back to the room", async () => {
    const pub = content.rooms.pub!;
    const lines = [
      { say: "Hello?" },
      { say: "Evening.", by: "busker" },
      { say: "Any requests?", by: "busker" },
      { say: "Not tonight." },
    ];
    const cutscene = {
      ...content,
      rooms: {
        ...content.rooms,
        pub: {
          ...pub,
          onStart: [
            {
              effects: [
                { wait: 500 },
                { say: "Quiet in here." },
                { wait: 500 },
                ...lines,
              ],
            },
          ],
        },
      },
    } as Content;
    await start({ ...newGame(cutscene), room: "pub" }, cutscene);
    const run = async (ms: number) => {
      for (let t = 0; t < ms; t += 50) {
        renderer.step(50);
        await vi.advanceTimersByTimeAsync(50);
      }
    };
    await run(500 + speechMs("Quiet in here."));
    // A line of the player's alone stays on the room.
    expect(closeUps()).toEqual([]);
    await run(500);
    // The player's line that the busker answers is already close up.
    expect(closeUps()).toEqual(["busker"]);
    await run(lines.reduce((ms, l) => ms + speechMs(l.say), 0) + 200);
    expect(closeUps()).toEqual(["busker", null]);
  });

  it("stays on the room for a character a cutscene turned away, muttering to itself", async () => {
    // Owner 2026-12-13: Mr P. Ano mutters up his ladder, his back to the shop, while the cat
    // takes the pass from his pocket; a close-up would turn him round.
    const pub = content.rooms.pub!;
    const cutscene = {
      ...content,
      rooms: {
        ...content.rooms,
        pub: {
          ...pub,
          onStart: [
            {
              effects: [
                { face: "camera", by: "busker" },
                { gesture: "take" },
                { say: "No... not here... not this one...", by: "busker" },
                { say: "Got it." },
                // The line before one of theirs, as at a rehearsal the bartender watches, is no close-up either.
                { wait: 500 },
                { say: "Once more." },
                { say: "Not there either.", by: "busker" },
              ],
            },
          ],
        },
      },
    } as Content;
    await start({ ...newGame(cutscene), room: "pub" }, cutscene);
    for (let t = 0; t < 3000 + speechMs("No... not here... not this one...") + speechMs("Got it.") + 500 + speechMs("Once more.") + speechMs("Not there either."); t += 50) {
      renderer.step(50);
      await vi.advanceTimersByTimeAsync(50);
    }
    expect(game.state.cue ?? null).toBeNull();
    expect(closeUps().filter((h) => h !== null)).toEqual([]);
  });

  it("stays close up while a character goes on with its own lines, though another answers the last", async () => {
    // The bartender's vouch (QA 2026-12-04, item 23): three lines of hers to the cat, then Russell's.
    const lines = [
      { say: "Is that... a hair from the Mayor's mane?", by: "bartender" },
      { say: "There's a job in my kitchen if you want it.", by: "bartender" },
      { say: "And I'll have a word with Russell.", by: "bartender" },
      { say: "Fine: I'll vouch for you.", by: "busker" },
    ];
    const given = editedRoom("pub", (room) => {
      // A beat between her lines, as a slow frame gives one: nothing is said for a moment.
      room.onStart = [
        {
          effects: [lines[0]!, lines[1]!, { wait: 300 }, lines[2]!, lines[3]!],
        },
      ];
    });
    await start({ ...newGame(given), room: "pub" }, given);
    const run = async (ms: number) => {
      for (let t = 0; t < ms; t += 50) {
        renderer.step(50);
        await vi.advanceTimersByTimeAsync(50);
      }
    };
    await run(speechMs(lines[0]!.say) + speechMs(lines[1]!.say) + 300 + 200);
    expect(game.state.cue?.effects.find((e) => "say" in e)).toMatchObject({
      by: "busker",
    });
    // Her last line, though Russell answers it, is still hers to the cat: no cut out of the close-up.
    expect(closeUps()).toEqual(["bartender"]);
    await run(speechMs(lines[2]!.say) + speechMs(lines[3]!.say) + 400);
    expect(closeUps()).toEqual(["bartender", null]);
  });

  it("closes up on an exchange said on a click, and goes back once its lines are over", async () => {
    await start({ ...newGame(content), room: "pub" });
    game.dispatch({ type: "activate", hotspot: "busker" });
    await walk();
    expect(closeUps()).toEqual(["busker"]);
    await vi.advanceTimersByTimeAsync(
      speechMs("Evening.") +
        speechMs("Any requests?") +
        speechMs("Not tonight."),
    );
    renderer.step(16);
    expect(closeUps()).toEqual(["busker", null]);
  });

  it("moves on to the next line when one is skipped", async () => {
    await start({ ...newGame(content), room: "pub" });
    game.dispatch({ type: "activate", hotspot: "busker" });
    await walk();
    game.dispatch({ type: "skip" });
    game.dispatch({ type: "skip" });
    game.dispatch({ type: "skip" });
    renderer.step(16);
    expect(closeUps()).toEqual(["busker", null]);
  });

  it("stays on the room for a line of the player alone", async () => {
    await start(newGame(content));
    game.dispatch({ type: "activate", hotspot: "sign" });
    await walk();
    await vi.advanceTimersByTimeAsync(speechMs("A sign."));
    renderer.step(16);
    expect(closeUps()).toEqual([]);
  });

  it("turns the player to whom a cutscene has him speak to, before the chat opens", async () => {
    // Dev-site report 2026-12-22: he walked up to the beet cop and introduced himself to the wall.
    const line = "Hi. I want to be a star!";
    const given = editedRoom("pub", (room) => {
      room.onStart = [{ effects: [{ say: line, to: "bartender" }, { chat: "bartender" }] }];
    });
    await start({ ...newGame(given), room: "pub" }, given);
    const turned = { method: "face", hotspot: "player", toward: "bartender" };
    expect(game.state.chat).toBeUndefined();
    expect(renderer.calls).toContainEqual(turned);
    await vi.advanceTimersByTimeAsync(speechMs(line) + 500);
    for (let i = 0; i < 80; i++) renderer.step(100);
    expect(renderer.calls.filter((c) => c.method === "face" && c.hotspot === "player")).toHaveLength(2);
  });
});
