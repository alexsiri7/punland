// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { CONDITIONS } from '../../src/content';
import {
  type ActId,
  type CharacterId,
  type Condition,
  type Content,
  type FlagValue,
  type GameState,
  gameFacts,
  type GoalId,
  type HotspotId,
  type InstrumentId,
  type KnowledgeId,
  type QuestionId,
  type RankingId,
  type RoomId,
  type Stamp,
  type StatId,
  TOWN_MORNING_MINUTE,
  type WorldId,
} from '../../src/domain';
import { answers, holds, rankingsOf } from '../../src/rules';
import answerCases from '../fixtures/answers.json';
import conditionCases from '../fixtures/conditions.json';

// TS <-> Python parity over shared fixtures (dialogue spec, "What the character knows now"; #523):
// vitest runs frontend/tests/fixtures/conditions.json through `holds`, and pytest runs the same
// file through `punland_api.facts.holds`; answers.json keeps `answer-<knowledge>` trigger synthesis
// in step between `rules/apply.ts` and `punland_api/conversation.py`.

interface FixtureFacts {
  carrying?: string[];
  wearing?: string[];
  picked_up?: string[];
  gathered?: string[];
  flags?: Record<string, FlagValue>;
  stats?: Record<string, number>;
  act?: string;
  goals?: string[];
  shown?: string[];
  visited?: string[];
  world?: string | null;
  known?: string[];
  talked?: string[];
  strangers?: string[];
  band?: { character: string; instrument: string; skill: number }[];
  band_name?: string;
  songs?: number;
  rankings?: Record<string, string[]>;
  steps?: number;
  week?: number;
  day?: number;
  weekActionsLeft?: number;
  dayOver?: boolean;
  stamps?: {
    flags?: Record<string, Stamp>;
    talked?: Record<string, Stamp>;
    shown?: Record<string, Stamp>;
    stats?: Record<string, Stamp>;
  };
}

interface ConditionCase {
  facts: FixtureFacts;
  condition: Record<string, unknown>;
  /** `refused`: a malformed condition, which both evaluators throw on. */
  expected: boolean | 'refused';
}

interface AnswerCase {
  questions: { id: string; text: string }[];
  objectives: { id: string; name: string }[];
  known: string[];
  knowledge: { id: string; answers: string[]; fact: string; line: string };
  expected: { id: string; condition: string; line: string } | null;
}

/** Build the minimal Content, GameState and world matching a fixture's `facts`. */
function fromFacts(facts: FixtureFacts): { content: Content; state: GameState; world: string | null } {
  const actId = (facts.act ?? '1') as ActId;
  const world = facts.world ?? null;
  const goalIds = [...new Set([...(facts.goals ?? []), ...(facts.shown ?? [])])];
  const statIds = Object.keys(facts.stats ?? {});
  const band = facts.band ?? [];
  const characters: Record<string, Content['characters'][CharacterId]> = Object.fromEntries(
    band.map((m) => [
      m.character,
      {
        id: m.character as CharacterId,
        name: m.character,
        model: `character/${m.character}`,
        plays: [{ instrument: m.instrument as InstrumentId, skill: m.skill }],
      },
    ]),
  );
  // Each stranger (schema 1.69, `named`): a character with a `stranger` description, its name unheard.
  for (const id of facts.strangers ?? []) {
    characters[id as CharacterId] = { id: id as CharacterId, name: id, model: `character/${id}`, stranger: `someone ${id}` };
  }
  const instruments: Content['instruments'] = Object.fromEntries(
    band.map((m) => [m.instrument, { id: m.instrument as InstrumentId, name: m.instrument }]),
  );
  const rankings: Content['rankings'] = Object.fromEntries(
    Object.entries(facts.rankings ?? {}).map(([id, entries]) => [
      id,
      {
        id: id as RankingId,
        name: id,
        entries: entries.map((entry, i) => ({
          id: entry,
          name: entry,
          score: [{ value: entries.length - i }],
        })),
      },
    ]),
  );
  const roomId = 'room' as RoomId;
  const worldId = (world ?? 'w') as WorldId;
  const hasWeeks = facts.weekActionsLeft !== undefined;
  const weekActions = hasWeeks ? Math.max(1, facts.weekActionsLeft! + 1) : 6;
  const day = facts.day ?? (hasWeeks ? weekActions : undefined);
  const weekStartDay = hasWeeks ? day! - (weekActions - facts.weekActionsLeft!) : undefined;
  const content: Content = {
    worlds: [{ id: worldId, name: worldId, start: roomId }],
    rooms: {
      [roomId]: {
        world: worldId,
        model: 'scene/room',
        label: 'ROOM',
        place: { verb: 'Look', name: 'room' },
        hint: '',
        units: 'scene',
        walkable: [
          { x: 0, y: 0 },
          { x: 1, y: 0 },
          { x: 1, y: 1 },
          { x: 0, y: 1 },
        ],
        start: { x: 0, y: 0 },
        hotspots: [],
      },
    },
    items: {},
    characters,
    watches: [],
    says: [],
    objects: {},
    protagonist: { name: 'Paws', model: 'character/protagonist' },
    start: { room: roomId, items: [] },
    stats: statIds.map((id) => ({ id: id as StatId, name: id, start: 0 })),
    acts: [
      {
        id: actId,
        name: `Act ${actId}`,
        goals: goalIds.map((id) => ({ id: id as GoalId, name: id, hidden: true })),
      },
    ],
    conversations: {},
    questions: [],
    knowledge: {},
    instruments,
    rankings,
    ...(hasWeeks && {
      weeks: {
        actions: weekActions,
        unit: 'days',
        show: { room: roomId, hotspot: 'show' as HotspotId },
        from: { act: actId },
      },
    }),
  };
  const state: GameState = {
    room: roomId,
    at: { x: 0, y: 0 },
    inventory: { carried: [...(facts.carrying ?? [])], pickedUp: [...(facts.picked_up ?? [])] },
    worn: [...(facts.wearing ?? [])],
    journey: { left: {}, gathered: [...(facts.gathered ?? [])] },
    flags: { ...(facts.flags ?? {}) },
    stats: { ...(facts.stats ?? {}) },
    act: actId,
    goals: [...(facts.goals ?? [])],
    addedGoals: [...(facts.shown ?? [])],
    visited: [...(facts.visited ?? [])],
    fired: [],
    known: [...(facts.known ?? [])],
    band: band.map(({ character, instrument }) => ({ character, instrument })),
    ...(facts.band_name !== undefined && { bandName: facts.band_name }),
    placed: {},
    met: Object.fromEntries((facts.talked ?? []).map((id) => [id, { how: 'talked' as const, room: roomId }])),
    song: null,
    songsWritten: facts.songs ?? 0,
    hidden: false,
    back: null,
    selected: null,
    walk: null,
    saying: null,
    cue: null,
    steps: facts.steps ?? 0,
    townMinute: TOWN_MORNING_MINUTE,
    ...(facts.week !== undefined ? { week: facts.week } : hasWeeks ? { week: 1 } : {}),
    ...(day !== undefined && { day }),
    ...(weekStartDay !== undefined && { weekStartDay }),
    ...(facts.dayOver === true && { dayPending: 'end' as const }),
    ...(facts.stamps && {
      stamps: {
        ...(facts.stamps.flags && { flags: facts.stamps.flags }),
        ...(facts.stamps.talked && { talked: facts.stamps.talked }),
        ...(facts.stamps.shown && { shown: facts.stamps.shown }),
        ...(facts.stamps.stats && { stats: facts.stamps.stats }),
      },
    }),
  };
  return { content, state, world };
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
      const { content, state } = fromFacts({ known: c.known });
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
