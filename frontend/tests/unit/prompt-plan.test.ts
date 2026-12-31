import { describe, expect, it } from 'vitest';
import {
  type ActId,
  type CharacterId,
  type Condition,
  type Content,
  conditionId,
  dealFacts,
  type GoalId,
  type ItemId,
  newGame,
  promptPlan,
  type RoomId,
  type WorldId,
} from '../../src/domain';
import { UNKNOWN_ID_KEYS } from '../../src/services/dialogue';
import conditionIdFixture from '../fixtures/condition-ids.json';
import promptContract from '../fixtures/prompt-contract.json';

function fixtureContent(): Content {
  const real = 'real' as WorldId;
  const dream = 'dream' as WorldId;
  const cafe = 'cafe' as RoomId;
  const cloud = 'cloud' as RoomId;
  const act1 = '1' as ActId;
  const act2 = '2' as ActId;
  const host = 'host' as CharacterId;
  const guide = 'guide' as CharacterId;
  const ticket = 'ticket' as ItemId;
  const mainGoal = 'win-slot' as GoalId;
  const dealGoal = 'get-vouch' as GoalId;

  return {
    worlds: [
      { id: real, name: 'Town', start: cafe },
      { id: dream, name: 'Dream', start: cloud },
    ],
    rooms: {
      [cafe]: {
        world: real,
        model: 'scene/cafe',
        label: 'CAFE',
        place: { verb: 'In', name: 'the Cafe' },
        hint: 'Look around.',
        units: 'scene',
        walkable: [
          { x: 0, y: 0 },
          { x: 10, y: 0 },
          { x: 10, y: 10 },
          { x: 0, y: 10 },
        ],
        start: { x: 5, y: 5 },
        hotspots: [],
      },
      [cloud]: {
        world: dream,
        model: 'scene/cloud',
        label: 'CLOUD',
        place: { verb: 'On', name: 'the Cloud' },
        hint: 'Look around.',
        units: 'scene',
        walkable: [
          { x: 0, y: 0 },
          { x: 10, y: 0 },
          { x: 10, y: 10 },
          { x: 0, y: 10 },
        ],
        start: { x: 5, y: 5 },
        hotspots: [],
      },
    },
    items: {
      [ticket]: { name: 'Ticket', noUse: 'Nothing happens.' },
    },
    characters: {
      [host]: {
        id: host,
        name: 'Host',
        model: 'character/host',
        triggers: [
          {
            id: 'open-trig',
            condition: 'cat asks',
            when: [{ flag: 'ready' }],
            onFire: [{ effects: [] }],
          },
          {
            id: 'not-yet-trig',
            condition: 'cat asks for ticket',
            when: [{ act: act1 }, { has: ticket }],
            notYet: [
              { when: [{ flag: 'special-refusal' }], text: 'Come back with the ticket, friend.' },
              { text: 'Not yet.' },
            ],
            onFire: [{ effects: [] }],
          },
          {
            id: 'later-trig',
            condition: 'act 2 offer',
            when: [{ act: act2 }, { has: ticket }],
            notYet: [{ text: 'Wait until later.' }],
            onFire: [{ effects: [] }],
          },
          {
            id: 'dead-trig',
            condition: 'never',
            when: [{ flag: 'impossible' }],
            onFire: [{ effects: [] }],
          },
        ],
        deals: [
          {
            id: 'vouch',
            asks: 'a ticket',
            judge: 'model',
            reaches: dealGoal,
            requires: [{ has: ticket }],
            gives: { effects: [{ reachGoal: dealGoal }], line: 'Here you go.' },
            notYet: [
              { when: [{ flag: 'close' }], text: 'Almost there.' },
              { text: 'Bring the ticket first.' },
            ],
            hints: [{ after: { steps: 1 }, text: 'Find the ticket.' }],
          },
        ],
      },
      [guide]: {
        id: guide,
        name: 'Guide',
        model: 'character/guide',
        givesHints: true,
      },
    },
    watches: [],
    says: [
      { text: 'Always true.' },
      { when: [{ world: dream }], text: 'You are dreaming.' },
      { when: [{ flag: 'heard-news' }], text: 'News broke.' },
    ],
    objects: {},
    protagonist: { name: 'Cat', model: 'character/cat' },
    start: { room: cafe, items: [] },
    stats: [],
    acts: [
      {
        id: act1,
        name: 'Act 1',
        goals: [
          {
            id: mainGoal,
            name: 'Win the slot',
            hints: [
              { after: { steps: 0 }, text: 'Step zero hint.' },
              { after: { asks: 2 }, text: 'Step one hint.' },
            ],
          },
          { id: dealGoal, name: 'Get a vouch' },
        ],
        next: [{ act: act2 }],
      },
      { id: act2, name: 'Act 2', goals: [] },
    ],
    conversations: {},
    questions: [],
    knowledge: {},
    instruments: {},
    rankings: {},
    sheets: {
      [host]: {
        situation: [[{ flag: 'ready' }], [{ flag: 'ready' }], [{ flag: 'nope' }]],
        knowsText: [[{ world: real }]],
        mustNotReveal: [[{ act: act1 }]],
        must_say: [[{ flag: 'ready' }]],
        goals: [[{ act: act1 }]],
        brief: [[{ world: dream }]],
      },
    },
  };
}

describe('conditionId', () => {
  it('matches the shared condition-ids fixture', () => {
    for (const entry of conditionIdFixture) {
      expect(conditionId(entry.when as Condition[])).toBe(entry.id);
    }
  });
});

describe('prompt wire contract', () => {
  it('matches the shared prompt-contract fixture for unknown-id keys and full PromptPlan shape', () => {
    expect([...UNKNOWN_ID_KEYS]).toEqual(promptContract.unknown_id_keys);

    const base = fixtureContent();
    const hostId = 'host' as CharacterId;
    const met: Condition[] = [{ flag: 'met' }];
    const content: Content = {
      ...base,
      says: [{ when: met, text: 'Met.' }],
      characters: {
        ...base.characters,
        [hostId]: {
          ...base.characters[hostId]!,
          givesHints: true,
          triggers: [
            { id: 'open-trig', condition: 'asks', when: met, onFire: [{ effects: [] }] },
            {
              id: 'not-yet-trig',
              condition: 'asks for ticket',
              when: [{ act: '1' as ActId }, { has: 'ticket' as ItemId }],
              notYet: [{ when: met, text: 'Not yet.' }],
              onFire: [{ effects: [] }],
            },
            {
              id: 'later-trig',
              condition: 'act 2 offer',
              when: [{ act: '2' as ActId }, { has: 'ticket' as ItemId }],
              notYet: [{ text: 'Later.' }],
              onFire: [{ effects: [] }],
            },
          ],
        },
      },
      sheets: {
        [hostId]: {
          situation: [met],
          knowsText: [met],
          mustNotReveal: [met],
          must_say: [met],
          goals: [met],
          brief: [met],
        },
      },
    };
    const state = {
      ...newGame(content),
      flags: { met: true },
      steps: 2,
      hintAsks: { 'win-slot': 2 },
    };
    const plan = promptPlan(content, state, 'host', {
      answers: ['k-open'],
      told: ['k-old'],
    });
    expect(plan).toEqual(promptContract.plan);
  });
});

describe('promptPlan', () => {
  it('includes only holding says when no character is given, evaluating world from state.room', () => {
    const content = fixtureContent();
    const base = newGame(content);
    expect(promptPlan(content, base)).toEqual({ says: [] });

    const dreaming = { ...base, room: 'cloud' as RoomId, flags: { 'heard-news': true } };
    expect(promptPlan(content, dreaming)).toEqual({
      says: [conditionId([{ world: 'dream' as WorldId }]), conditionId([{ flag: 'heard-news' }])],
    });
  });

  it('compiles sheet lists, trigger states, answers and told for a character', () => {
    const content = fixtureContent();
    const state = {
      ...newGame(content),
      flags: { ready: true, 'special-refusal': true },
    };
    const plan = promptPlan(content, state, 'host', {
      answers: ['k-open'],
      told: ['k-old'],
    });
    expect(plan).toEqual({
      says: [],
      situation: [conditionId([{ flag: 'ready' }])],
      knowsText: [conditionId([{ world: 'real' as WorldId }])],
      mustNotReveal: [conditionId([{ act: '1' as ActId }])],
      must_say: [conditionId([{ flag: 'ready' }])],
      goals: [conditionId([{ act: '1' as ActId }])],
      triggers: [
        { id: 'open-trig', state: 'open' },
        {
          id: 'not-yet-trig',
          state: 'notYet',
          not_yet: conditionId([{ flag: 'special-refusal' }]),
        },
        { id: 'later-trig', state: 'later' },
      ],
      answers: ['k-open'],
      told: ['k-old'],
    });
  });

  it('falls back to the first holding notYet entry and omits spent triggers', () => {
    const content = fixtureContent();
    const state = {
      ...newGame(content),
      flags: { ready: true },
      fired: ['host/open-trig'],
    };
    const plan = promptPlan(content, state, 'host');
    expect(plan.triggers).toEqual([
      { id: 'not-yet-trig', state: 'notYet', not_yet: conditionId([]) },
      { id: 'later-trig', state: 'later' },
    ]);
  });

  it('includes goal and deal hints for a hint-giver, marking deal ladders with deal', () => {
    const content = fixtureContent();
    const state = {
      ...newGame(content),
      steps: 2,
      hintAsks: { 'win-slot': 2 },
    };
    const plan = promptPlan(content, state, 'guide');
    expect(plan.hints).toEqual([
      { id: 'win-slot', step: 1 },
      { id: 'get-vouch', step: 0, deal: 'host/vouch' },
    ]);
  });
});

describe('dealFacts not_yet', () => {
  it('sets not_yet to the first holding entry while stated, and omits it when ready', () => {
    const content = fixtureContent();
    const base = newGame(content);
    expect(dealFacts(content, base).host).toEqual([
      { id: 'vouch', state: 'stated', not_yet: conditionId([]) },
    ]);

    const close = { ...base, flags: { close: true } };
    expect(dealFacts(content, close).host).toEqual([
      { id: 'vouch', state: 'stated', not_yet: conditionId([{ flag: 'close' }]) },
    ]);

    const ready = {
      ...base,
      inventory: { ...base.inventory, carried: ['ticket' as ItemId] },
    };
    expect(dealFacts(content, ready).host).toEqual([
      { id: 'vouch', state: 'ready', can_give: true },
    ]);
  });
});
