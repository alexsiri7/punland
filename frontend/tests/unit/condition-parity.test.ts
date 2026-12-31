// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { CONDITIONS } from '../../src/content';
import {
  type ActId,
  type CharacterId,
  type Condition,
  type Content,
  type GameState,
  gameFacts,
  type GoalId,
  type KnowledgeId,
  partId,
  type QuestionId,
} from '../../src/domain';
import { answers, holds, rankingsOf } from '../../src/rules';
import answerCases from '../fixtures/answers.json';
import conditionCases from '../fixtures/conditions.json';
import { type Facts, fromFacts } from './support/plan-facts';

// TS <-> Python parity over shared fixtures (dialogue spec, "What the character knows now"; #523):
// both name a sheet's line by the same id of its conditions, in conditions.json, which vitest also
// runs through `holds` and pytest through `punland_api.facts.check_condition`; answers.json keeps `answer-<knowledge>` trigger synthesis
// in step between `rules/apply.ts` and `punland_api/eligibility.py`.

interface ConditionCase {
  facts: Facts;
  condition: Record<string, unknown>;
  /** `refused`: a malformed condition, which `holds` throws on and the backend refuses. */
  expected: boolean | 'refused';
  /** The id of a line with just this condition, unless it is refused. */
  id?: string;
}

interface AnswerCase {
  questions: { id: string; text: string }[];
  objectives: { id: string; name: string }[];
  known: string[];
  knowledge: { id: string; answers: string[]; fact: string; line: string };
  expected: { id: string; condition: string; line: string } | null;
}

/** Collect every condition kind present in `condition`, descending into `not` and `any`. */
function kindsIn(condition: Record<string, unknown>, out: Set<string>): void {
  for (const kind of CONDITIONS) {
    if (Object.hasOwn(condition, kind)) out.add(kind);
  }
  if (typeof condition.not === 'object' && condition.not !== null) {
    kindsIn(condition.not as Record<string, unknown>, out);
  }
  if (Array.isArray(condition.any)) {
    for (const item of condition.any) {
      if (typeof item === 'object' && item !== null) kindsIn(item as Record<string, unknown>, out);
    }
  }
}

describe('TS <-> Python condition parity fixture', () => {
  const cases = conditionCases as ConditionCase[];

  // Requirement: What the character knows now. Every Condition kind in the validator's reader
  // table must be covered by the shared fixture so TS and Python cannot drift silently.
  it('covers every Condition kind in the validator reader table', () => {
    const covered = new Set<string>();
    for (const c of cases) kindsIn(c.condition, covered);
    // `ran` holds only as a run ends, and only a watch may ask it: the backend never sees it.
    const missing = CONDITIONS.filter((kind) => kind !== 'ran' && !covered.has(kind));
    expect(missing).toEqual([]);
  });

  it.each(cases.map((c, i) => [i, JSON.stringify(c.condition), c.expected, c] as const))(
    'case %i: %s -> %s',
    (_i, _label, expected, c) => {
      const { content, state, world } = fromFacts(c.facts);
      const evaluate = () => holds(content, state, c.condition as unknown as Condition, world);
      if (expected === 'refused') {
        expect(evaluate).toThrow();
        return;
      }
      expect(evaluate()).toBe(expected);
      expect(partId([c.condition as unknown as Condition])).toBe(c.id);
      if (c.facts.rankings !== undefined) {
        const sent = gameFacts(content, state, [], [], {}, rankingsOf(content, state));
        expect(sent.rankings).toEqual(c.facts.rankings);
      }
      if (c.facts.talked !== undefined) {
        const sent = gameFacts(content, state, [], [], {}, rankingsOf(content, state));
        expect(sent.talked).toEqual(c.facts.talked);
      }
      if (c.facts.band_name !== undefined || c.facts.songs !== undefined) {
        const sent = gameFacts(content, state, [], [], {}, rankingsOf(content, state));
        if (c.facts.band_name !== undefined) expect(sent.band_name).toBe(c.facts.band_name);
        if (c.facts.songs !== undefined) {
          if (c.facts.songs > 0) expect(sent.songs).toBe(c.facts.songs);
          else expect('songs' in sent).toBe(false);
        }
      }
      if (c.facts.day !== undefined) {
        const sent = gameFacts(content, state, [], [], {}, rankingsOf(content, state));
        if (c.facts.day > 0) expect(sent.day).toBe(c.facts.day);
        else expect('day' in sent).toBe(false);
      }
      if (c.facts.weekActionsLeft !== undefined) {
        const sent = gameFacts(content, state, [], [], {}, rankingsOf(content, state));
        expect(sent.weekActionsLeft).toBe(c.facts.weekActionsLeft);
      }
      if (c.facts.dayOver !== undefined) {
        const sent = gameFacts(content, state, [], [], {}, rankingsOf(content, state));
        if (c.facts.dayOver) expect(sent.dayOver).toBe(true);
        else expect('dayOver' in sent).toBe(false);
      }
      if (c.facts.stamps?.stats !== undefined) {
        const sent = gameFacts(content, state, [], [], {}, rankingsOf(content, state));
        if (Object.keys(c.facts.stamps.stats).length > 0) expect(sent.stamps?.stats).toEqual(c.facts.stamps.stats);
        else expect('stats' in (sent.stamps ?? {})).toBe(false);
      }
    },
  );
});

describe('TS <-> Python answer-<knowledge> parity fixture', () => {
  const cases = answerCases as AnswerCase[];

  it.each(cases.map((c, i) => [i, c.knowledge.id, c.expected?.id ?? 'none', c] as const))(
    'case %i: %s -> %s',
    (_i, _id, _expectedId, c) => {
      const { content, state } = fromFacts({ act: '1', known: c.known });
      const knowledgeId = c.knowledge.id as KnowledgeId;
      const withKnowledge: Content = {
        ...content,
        characters: {
          npc: {
            id: 'npc' as CharacterId,
            name: 'NPC',
            model: 'character/npc',
            knows: [knowledgeId],
          },
        },
        questions: c.questions.map((q) => ({ id: q.id as QuestionId, text: q.text })),
        acts: [
          {
            id: '1' as ActId,
            name: 'Act 1',
            goals: c.objectives.map((o) => ({ id: o.id as GoalId, name: o.name })),
          },
        ],
        knowledge: {
          [knowledgeId]: {
            id: knowledgeId,
            answers: c.knowledge.answers as (QuestionId | GoalId)[],
            fact: c.knowledge.fact,
            line: c.knowledge.line,
          },
        },
      };
      const withAsked: GameState = {
        ...state,
        asked: c.questions.map((q) => q.id),
      };
      const got = answers(withKnowledge, withAsked, 'npc');
      if (c.expected === null) {
        expect(got).toEqual([]);
      } else {
        expect(got).toHaveLength(1);
        expect({ id: got[0]!.id, condition: got[0]!.condition, line: got[0]!.line }).toEqual(c.expected);
      }
    },
  );
});
