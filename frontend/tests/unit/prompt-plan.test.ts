import { describe, expect, it, vi } from 'vitest';
import { buildLabFacts } from '../../src/app/aiLab';
import { GameSession } from '../../src/app/session';
import { readContent } from '../../src/content';
import {
  type CharacterId,
  type Condition,
  type Content,
  dropUnknown,
  type GameFacts,
  type GameState,
  newGame,
  partId,
  type PromptPlan,
  saysInForce,
} from '../../src/domain';
import { createDialoguePanel } from '../../src/presentation/ui/dialogue';
import { AiLabApi } from '../../src/services/aiLabApi';
import { BackendDialogue } from '../../src/services/dialogue';
import { files } from './fixtures/content';

// Dialogue spec, "The game says what applies" (#547): the game works out which parts of a
// character's sheet, which triggers, deals, knowledge and hints, and which world facts apply, and
// sends them by id with the turn.

const RAINING: Condition = { flag: 'raining' };
const DRY: Condition = { not: { flag: 'raining' } };
const only = (condition: Condition) => partId([condition]);

const SHEET = {
  name: 'Bartender',
  sheet: 'You pour drinks.',
  canned: 'Busy.',
  situation: [{ text: 'You stand at the bar.' }, { when: [RAINING], text: 'You are soaked.' }, { when: [DRY], text: 'You are dry.' }],
  knowsText: [{ when: [RAINING], text: 'The roof leaks.' }],
  mustNotReveal: [{ text: 'your name.' }, { when: [RAINING], text: 'whose umbrella it is.' }],
  must_say: [
    { when: [RAINING], line: 'Mind the puddle.' },
    { line: 'Take a flyer.', unless_carrying: 'flyer' },
  ],
  brief: [
    { when: [RAINING], line: 'The cat drips on your floor.' },
    { when: [{ world: 'online' }], line: 'You are on a screen.' },
    { when: [{ world: 'street' }], line: 'You are at the pub.' },
  ],
  goals: [{ when: [RAINING], line: 'Keep dry.' }],
  triggers: [
    { id: 'poured', condition: 'the cat asked for a drink' },
    {
      id: 'opened-cellar',
      condition: 'the cat asked about the cellar',
      when: [{ act: 'one' }, { has: 'string' }],
      notYet: [{ when: [RAINING], text: 'It is flooded.' }, { text: 'It is locked.' }],
    },
    { id: 'booked', condition: 'the cat asked for a gig', when: [{ act: 'two' }], notYet: [{ text: 'Not tonight.' }] },
    { id: 'sang', condition: 'the cat asked for a song', when: [{ has: 'string' }] },
  ],
  knowledge: [
    { id: 'cellar', answers: ['what-below'], fact: 'There is a cellar.', line: 'A cellar.', own: true },
    { id: 'gossip', answers: ['what-below'], fact: 'It is haunted.', line: 'Ghosts.', acts: ['two'] },
  ],
  questions: [{ id: 'what-below', text: 'What is below?' }],
};

function pub(edit: (story: typeof files) => void = () => {}): Content {
  const story = structuredClone(files);
  story['content/says.json'] = { says: [{ text: 'It is Friday.' }, { when: [RAINING], text: 'It is pouring.' }] };
  story['content/knowledge.json'] = {
    questions: [{ id: 'what-below', text: 'What is below?' }],
    knowledge: SHEET.knowledge.map(({ id, answers, fact, line }) => ({ id, answers, fact, line })),
  };
  const bartender = story['content/characters.json'].characters[0];
  bartender.knows = ['cellar'];
  bartender.triggers = SHEET.triggers.map((trigger) => ({ ...trigger, onFire: [{ effects: [] }] }));
  story['characters/bartender.json'] = SHEET;
  edit(story);
  const { content, issues } = readContent(story);
  expect(issues).toEqual([]);
  return content!;
}

function planOf(content: Content, changes: Partial<GameState> = {}, character = 'bartender'): PromptPlan | undefined {
  const facts = buildLabFacts(content, { ...newGame(content), ...changes }, character);
  return facts.plan as PromptPlan | undefined;
}

describe('the prompt plan', () => {
  it('names the lines that hold in each section, and never one that always does', () => {
    const content = pub();
    const wet = planOf(content, { flags: { raining: true } })!;
    expect(wet).toMatchObject({
      situation: [only(RAINING)],
      knows: [only(RAINING)],
      must_not_reveal: [only(RAINING)],
      must_say: [only(RAINING), only({ not: { has: 'flyer' } } as Condition)],
      briefs: [only(RAINING), only({ world: 'street' } as Condition)],
      goals: [only(RAINING)],
      says: [only(RAINING)],
    });
    expect(planOf(content)).toMatchObject({ situation: [only(DRY)], knows: [], must_not_reveal: [], goals: [], says: [] });
  });

  it('counts a line for whoever does not carry an item as one of its conditions', () => {
    const content = pub();
    const { inventory } = newGame(content);
    const carrying = { ...inventory, carried: [...inventory.carried, 'flyer' as never] };
    expect(planOf(content, { inventory: carrying })?.must_say).toEqual([]);
  });

  it('names a trigger that may fire, or why it may not, or only that another act has it', () => {
    const content = pub();
    const plan = planOf(content)!;
    expect(plan.triggers).toEqual(['poured']);
    // `sang` gives no reason, so there is nothing to say of it.
    expect(plan.not_yet).toEqual({ 'opened-cellar': partId([]), booked: null });
    expect(planOf(content, { flags: { raining: true } })?.not_yet['opened-cellar']).toBe(only(RAINING));
    expect(planOf(content, { fired: ['bartender/poured'] })?.triggers).toEqual([]);
  });

  it('names the knowledge the character can give now, and what the player already has of it', () => {
    const content = pub();
    const asked = { asked: ['what-below' as never] };
    expect(planOf(content, asked)).toMatchObject({ answers: ['cellar'], known: [] });
    // `gossip` is of the second act only.
    const known = ['cellar' as never, 'gossip' as never];
    expect(planOf(content, { ...asked, known })).toMatchObject({ answers: [], known: ['cellar'] });
  });

  it('goes with a turn from the chat panel, the knowledge the character can give included', async () => {
    const content = pub();
    const session = new GameSession(content, { ...newGame(content), asked: ['what-below' as never] }, { save: async () => {} });
    const sent: (GameFacts | undefined)[] = [];
    const turn = async (_character: string, _reply: string | null, _carrying: readonly string[], facts?: GameFacts) => {
      sent.push(facts);
      return null;
    };
    createDialoguePanel(document, session, { turn }, { left: () => {} });
    session.dispatch({ type: 'begin', talk: 'bartender' as CharacterId });
    await vi.waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0]?.plan).toMatchObject({ answers: ['cellar'], triggers: ['poured'] });
  });

  it("names a hint-giver's hint of a goal, also of one the player is not offered to ask about", () => {
    const content = pub((story) => {
      story['content/characters.json'].characters[0].givesHints = true;
      story['content/acts.json'].acts[0].goals[0] = {
        id: 'guitar',
        name: 'Fix the guitar',
        ask: false,
        hints: [
          { after: { steps: 2 }, text: 'Look about.' },
          { after: { asks: 2 }, text: 'Try the shop.' },
        ],
      };
    });
    expect(planOf(content)?.hints).toEqual([]);
    expect(planOf(content, { steps: 3 })?.hints).toEqual([{ id: 'guitar', step: 0 }]);
    expect(planOf(content, { steps: 3, hintAsks: { guitar: 2 } })?.hints).toEqual([{ id: 'guitar', step: 1 }]);
    expect(planOf(content, { steps: 9 }, 'busker')).toBeUndefined();
  });

  it('is not made for a character without a sheet: what it must not reveal would go unsaid', () => {
    const content = pub();
    expect(planOf(content, {}, 'busker')).toBeUndefined();
    expect(buildLabFacts(content, newGame(content), 'busker')).not.toHaveProperty('plan');
  });

  it("gives the week director the world's lines alone", () => {
    const content = pub();
    const state = { ...newGame(content), flags: { raining: true } };
    expect(saysInForce(content, state, 'street')).toEqual([only(RAINING)]);
  });
});

describe('the id of a line', () => {
  it('is of its conditions: not its words or its place, nor how they are written down', () => {
    expect(partId([{ is: 'x', flag: 'mood' } as unknown as Condition])).toBe(partId([{ flag: 'mood', is: 'x' } as Condition]));
    expect(partId([RAINING, DRY])).not.toBe(partId([DRY, RAINING]));
    const reordered = pub((story) => {
      story['characters/bartender.json'] = { ...SHEET, brief: [...SHEET.brief].reverse().map((entry) => ({ ...entry, line: 'Reworded.' })) };
    });
    const flags = { flags: { raining: true } };
    expect(new Set(planOf(reordered, flags)?.briefs)).toEqual(new Set(planOf(pub(), flags)?.briefs));
  });
});

const FACTS = {
  deals: { bartender: [{ id: 'tab', state: 'stated' }, { id: 'loan', state: 'ready' }] },
  plan: {
    briefs: ['a', 'b'],
    triggers: ['poured', 'gone'],
    not_yet: { cellar: 'stale', booked: 'kept', gone: 'kept' },
    deal_not_yet: { tab: 'stale', loan: 'kept' },
    hints: [{ id: 'guitar', step: 0 }, { id: 'gone', step: 1 }],
  },
} as unknown as GameFacts;

describe('ids the backend does not have', () => {
  it('are left out, a trigger with its reason gone still counting as left to do', () => {
    const unknown = { briefs: ['a'], triggers: ['gone'], not_yet: ['gone', 'stale'], deal_not_yet: ['stale'], hints: ['gone'], deals: ['loan'] };
    expect(dropUnknown(FACTS, unknown, 'bartender')).toEqual({
      deals: { bartender: [{ id: 'tab', state: 'stated' }] },
      plan: {
        briefs: ['b'],
        triggers: ['poured'],
        not_yet: { cellar: null, booked: 'kept' },
        deal_not_yet: { loan: 'kept' },
        hints: [{ id: 'guitar', step: 0 }],
      },
    });
  });

  it('never make a plan of facts that have none', () => {
    const { plan: _, ...planless } = FACTS;
    expect(dropUnknown(planless as GameFacts, { deals: ['loan'] }, 'bartender')).not.toHaveProperty('plan');
  });

  const refusal = () => Response.json({ detail: { message: 'unknown plan ids', unknown: { briefs: ['a'] } } }, { status: 400 });
  const turn = { line: 'Evening.', options: [{ text: 'Hi.' }], ended: false };

  /** Answers with `responses` in order, and keeps the briefs each request sent. */
  function answering(...responses: Response[]) {
    const sent: string[][] = [];
    const fetch = async (_url: unknown, init?: RequestInit) => {
      sent.push(JSON.parse(String(init?.body)).state.plan.briefs);
      return responses.shift()!;
    };
    return { sent, fetch: fetch as typeof globalThis.fetch };
  }
  const talk = (fetch: typeof globalThis.fetch) =>
    new BackendDialogue({ game: null, base: '', headers: () => ({}), fetch }).turn('bartender' as CharacterId, 'Hi.', [], FACTS);

  it('are dropped and the turn asked once more', async () => {
    const { sent, fetch } = answering(refusal(), Response.json(turn));
    expect(await talk(fetch)).toEqual(turn);
    expect(sent).toEqual([['a', 'b'], ['b']]);
  });

  it('refused a second time, fail the turn as any refusal does', async () => {
    const { sent, fetch } = answering(refusal(), refusal());
    expect(await talk(fetch)).toMatchObject({ line: '', ended: true });
    expect(sent).toHaveLength(2);
  });

  it('are the only 400 asked again', async () => {
    const { sent, fetch } = answering(Response.json({ detail: 'state has no plan' }, { status: 400 }));
    expect(await talk(fetch)).toMatchObject({ line: '', ended: true });
    expect(sent).toHaveLength(1);
  });

  it('are dropped from a prompt asked for too, as a device plays it', async () => {
    const { sent, fetch } = answering(refusal(), Response.json({ messages: [], tools: [], offered: [], opening: false, done: false }));
    const api = new AiLabApi({ base: '', headers: () => ({}), fetch });
    await api.prompt({ character: 'bartender', reply: 'Hi.', carrying: [], state: FACTS, history: [] });
    expect(sent).toEqual([['a', 'b'], ['b']]);
  });
});
