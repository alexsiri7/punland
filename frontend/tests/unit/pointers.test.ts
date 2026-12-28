// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../src/content';
import type { CharacterId } from '../../src/domain';

// docs/CONVERSATIONS.md, "Knowledge spread around town": one of the townsfolk may send the player to
// whoever holds the answer in this game. A character whose chat of the act is written says only what
// is in it, so they are no holder to send him to (the blind runs' "ask Bob", who had no such reply).
const content = loadContent();

/** The act whose goals an item answers; the first act for one that answers only questions. */
const actOf = (answers: readonly string[]) =>
  Object.values(content.acts).find((act) => answers.some((id) => JSON.stringify(act.goals).includes(`"id":"${id}"`)))?.id ?? '1';

/** Whether a character's talk of `act` opens a written conversation, somewhere in the game. */
const written = (character: CharacterId, act: string) =>
  Object.values(content.rooms).some((room) =>
    room.hotspots.some((h) =>
      h.interactions.some(
        (i) =>
          i.verb === 'talk' &&
          (i.when ?? []).some((c) => 'act' in c && c.act === act) &&
          i.effects.some((e) => 'converse' in e && content.conversations[e.converse]?.character === character),
      ),
    ),
  );

describe('whom townsfolk send the player to', () => {
  const pointed = Object.values(content.knowledge).filter((k) => (k.spread?.pointers ?? 0) > 0);

  it('has knowledge some of them only point to', () => {
    expect(pointed.length).toBeGreaterThan(0);
    expect(written('bob-marrow' as CharacterId, '1')).toBe(true);
  });

  for (const k of pointed)
    it(`can say it: ${k.id}`, () => {
      const act = actOf(k.answers ?? []);
      expect(k.spread!.among.filter((c) => written(c, act))).toEqual([]);
    });
});
