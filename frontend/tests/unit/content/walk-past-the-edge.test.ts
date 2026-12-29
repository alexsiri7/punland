// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type FloorPoint, type GameState, newGame } from '../../../src/domain';
import { apply } from '../../../src/rules';

// Scenes spec, "Walking": a click off the floor walks to the nearest point of it. Such a point,
// measured in the walk space and back, lands a hair past the floor's edge: the walk must still end
// (a click past the kerb outside The Three Crows had Paws pace up and down for ever).
const content = loadContent();
const start = newGame(content);

/** Walks from `at` in `room` to `to`, for at most half a minute: where it ends, or null when it never does. */
function walked(room: string, at: FloorPoint, to: FloorPoint): FloorPoint | null {
  let state: GameState = { ...start, room, at, flags: { ...start.flags, arrived: true } };
  state = apply(content, state, { type: 'walk', to }).state;
  for (let ms = 0; ms < 30_000 && state.walk; ms += 50) state = apply(content, state, { type: 'tick', dtMs: 50 }).state;
  return state.walk ? null : state.at;
}

describe('walking to a point past the edge of the floor', () => {
  for (const [id, room] of Object.entries(content.rooms)) {
    if (room.units !== 'metres' || room.walkable.length < 3) continue;
    it(`ends in ${id}, past every corner, and leads back`, () => {
      const middle = {
        x: room.walkable.reduce((sum, p) => sum + p.x, 0) / room.walkable.length,
        y: room.walkable.reduce((sum, p) => sum + p.y, 0) / room.walkable.length,
      };
      for (const corner of room.walkable) {
        const past = { x: corner.x + Math.sign(corner.x - middle.x) * 0.8, y: corner.y };
        const at = walked(id, room.start, past);
        expect(at, `past (${corner.x}, ${corner.y})`).not.toBeNull();
        // And back: he isn't stuck on the edge he came to.
        const back = walked(id, at!, room.start);
        expect(back, `back from (${corner.x}, ${corner.y})`).not.toBeNull();
        expect(Math.hypot(back!.x - room.start.x, back!.y - room.start.y), `back from (${corner.x}, ${corner.y})`).toBeLessThan(0.3);
      }
    }, 30_000);
  }

  it("gets there from the High Street's clothes rail, on the arrow to the left", () => {
    const at = walked('high-street', { x: -10.8, y: -1.1 }, { x: -15.3, y: -1.1 });
    expect(at?.x).toBeLessThan(-14);
  });
});
