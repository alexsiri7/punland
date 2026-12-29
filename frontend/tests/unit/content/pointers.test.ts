// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { actsHolding, type CharacterId, type GoalId } from '../../../src/domain';

// docs/CONVERSATIONS.md, "Knowledge spread around town": one of the townsfolk may send the player to
// whoever holds the answer in this game. A character whose chat of the act is written says only what
// is in it, so they are no holder to send him to (the blind runs' "ask Bob", who had no such reply).
const content = loadContent();

/** The acts an item can be asked about in: those of the goals it answers, and those its questions open in. */
const actsAsked = (answers: readonly string[]) =>
  new Set(
    answers.flatMap((id) => {
      const question = content.questions.find((q) => q.id === id);
      return [...actsHolding(content, question ? (question.opensWhen ?? []) : [{ goal: id as GoalId }])];
    }),
  );

/** The acts in which a character's talk opens a written conversation, somewhere in the game. */
const actsWritten = (character: CharacterId) =>
  new Set(
    Object.values(content.rooms).flatMap((room) =>
      room.hotspots.flatMap((h) =>
        h.interactions
          .filter((i) => i.verb === 'talk' && i.effects.some((e) => 'converse' in e && content.conversations[e.converse]?.character === character))
          .flatMap((i) => [...actsHolding(content, [...(h.presentWhen ?? []), ...(i.when ?? [])])]),
      ),
    ),
  );

describe('whom townsfolk send the player to', () => {
  const pointed = Object.values(content.knowledge).filter((k) => (k.spread?.pointers ?? 0) > 0);

  it('has knowledge some of them only point to', () => {
    expect(pointed.length).toBeGreaterThan(0);
    expect(actsWritten('bob-marrow' as CharacterId)).toContain('1');
    // His is open in several acts, by an `any` of them.
    expect(actsWritten('cop' as CharacterId)).toContain('1');
  });

  for (const k of pointed)
    it(`can say it: ${k.id}`, () => {
      const acts = actsAsked(k.answers ?? []);
      expect(k.spread!.among.filter((c) => [...actsWritten(c)].some((act) => acts.has(act)))).toEqual([]);
    });
});
