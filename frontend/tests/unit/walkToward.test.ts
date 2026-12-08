// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { type GameState, newGame } from '../../src/domain';
import { apply, type Command } from '../../src/rules';
import { content, editedRoom } from './fixtures/content';

const toward = (x: number, y: number, run?: boolean): Command => ({ type: 'walkToward', toward: { x, y }, ...(run && { run }) });
const tick = (dtMs = 50): Command => ({ type: 'tick', dtMs });

/** Ticks until the player stands still. */
function walkOn(state: GameState, given = content): GameState {
  for (let i = 0; i < 1000 && state.walk !== null; i++) state = apply(given, state, tick()).state;
  return state;
}

// The fixture's street: a floor from (0, 500) to (1000, 600), the player starting at (100, 550).
describe('walking with the arrow keys', () => {
  it('walks right to the edge of the floor', () => {
    const { state } = apply(content, newGame(content), toward(1, 0));
    expect(state.walk?.then).toBeNull();
    expect(state.walk?.target.y).toBeCloseTo(550);
    expect(state.walk?.target.x).toBeGreaterThan(999);
    expect(walkOn(state).at.x).toBeGreaterThan(999);
  });

  it('walks up the screen to the back of the floor, and down to its front', () => {
    const up = apply(content, newGame(content), toward(0, -1)).state;
    expect(up.walk?.target.x).toBeCloseTo(100);
    expect(up.walk?.target.y).toBeLessThan(501);
    const down = apply(content, newGame(content), toward(0, 1)).state;
    expect(down.walk?.target.y).toBeGreaterThan(599);
  });

  it('stops where the player is when the keys are let go', () => {
    let state = apply(content, newGame(content), toward(1, 0)).state;
    state = apply(content, state, tick(500)).state;
    const at = state.at;
    state = apply(content, state, toward(0, 0)).state;
    expect(state.walk?.target).toEqual(at);
    expect(walkOn(state).at).toEqual(at);
  });

  it('runs with Shift', () => {
    expect(apply(content, newGame(content), toward(1, 0, true)).state.walk?.run).toBe(true);
  });

  it('does nothing against the edge, and slides along it on a diagonal', () => {
    const atBack = { ...newGame(content), at: { x: 100, y: 500 } };
    expect(apply(content, atBack, toward(0, -1)).state.walk).toBeNull();
    const slid = apply(content, atBack, toward(1, -1)).state;
    expect(slid.walk?.target.y).toBeCloseTo(500);
    expect(slid.walk?.target.x).toBeGreaterThan(999);
  });

  it('stops short of a dent in the floor, never walking round it', () => {
    const given = editedRoom('street', (room) => {
      room.walkable = [
        { x: 0, y: 500 }, { x: 1000, y: 500 }, { x: 1000, y: 600 }, { x: 600, y: 600 },
        { x: 600, y: 570 }, { x: 400, y: 570 }, { x: 400, y: 600 }, { x: 0, y: 600 },
      ];
    });
    const state = apply(given, { ...newGame(given), at: { x: 100, y: 590 } }, toward(1, 0)).state;
    expect(state.walk?.target.x).toBeGreaterThan(399);
    expect(state.walk?.target.x).toBeLessThan(401);
  });

  it('leaves a walk to a hotspot going when no key is held', () => {
    const going = { ...newGame(content), walk: { target: { x: 500, y: 550 }, then: { hotspot: 'sign', item: null } } };
    expect(apply(content, going, toward(0, 0)).state).toBe(going);
  });

  it('waits in a conversation', () => {
    const talking = { ...newGame(content), chat: 'bartender' } as GameState;
    expect(apply(content, talking, toward(1, 0)).state.walk).toBeNull();
  });
});
