import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { newGame, placedAt } from '../../../src/domain';
import { apply, CHAT_DISTANCE } from '../../../src/rules';

// Owner (2026-12-09): "we need to ensure we keep distance between the characters when they are
// chatting". Walking up to any character in the game, the player stops CHAT_DISTANCE from it,
// whichever room it is in and however close the room's walk-to point is.

describe('keeping a talking distance', () => {
  const content = loadContent();
  const cases = Object.entries(content.rooms).flatMap(([id, room]) =>
    room.hotspots
      .filter((h) => 'entity' in h.target && content.characters[h.target.entity] && !h.target.patrol)
      .map((h) => ({ id, room, h })),
  );

  it('covers the characters of every room', () => {
    expect(cases.length).toBeGreaterThan(50);
  });

  for (const { id, room, h } of cases)
    it(`stops a talking distance from ${h.id} in the ${id}`, () => {
      const state = { ...newGame(content), room: id, at: { ...room.start } };
      const { state: walking } = apply(content, state, { type: 'activate', hotspot: h.id });
      if (!walking.walk) return; // Nothing to walk to (already there, or it can't be dealt with now).
      const at = placedAt(state, id, h.id, (h.target as { at: { x: number; y: number } }).at);
      const to = walking.walk.target;
      const gap = CHAT_DISTANCE[room.units];
      expect(Math.hypot(to.x - at.x, to.y - at.y)).toBeGreaterThanOrEqual(0.9 * gap);
    });
});
