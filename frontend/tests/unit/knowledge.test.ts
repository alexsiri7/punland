// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent, validateContent } from '../../src/content';
import { type Content, fromSave, type GameEvent, type GameState, gameFacts, newGame, toSave } from '../../src/domain';
import { apply, canGive, closedQuestions, type Command, helpsHere, helpsWith, offers, openGoals, openQuestions } from '../../src/rules';
import { files } from './fixtures/content';

// The player's open questions and the characters' knowledge (docs/CONVERSATIONS.md, "Knowledge and
// the player's open questions"; dialogue spec, "Asking around"): questions open from game state or
// an `ask`, a character who knows an answer gives it (the model, an offer, an item, or a `learn`),
// and the answer closes the question and runs its effects.

const KNOWLEDGE = {
  questions: [
    { id: 'where-mayor', text: 'Where do I find the Mayor?', opensWhen: [{ flag: 'mayor-lead' }], closesWhen: [{ flag: 'office-marked' }] },
    { id: 'where-string', text: 'Where do I get a string?', opensWhen: [{ not: { has: 'string' } }] },
    { id: 'prove-it', text: 'How do I prove I live here?' },
  ],
  knowledge: [
    {
      id: 'mayor-office',
      answers: ['where-mayor'],
      fact: "The Mayor's office is off the High Street.",
      line: "Her office is off the High Street. I'll mark your map.",
      common: true,
      effects: [{ set: 'office-marked', to: true }, { reachGoal: 'job' }],
    },
    { id: 'string-shop', answers: ['where-string'], fact: 'The music shop sells strings.', line: 'Try the music shop.', useItems: ['string', 'flyer'] },
    { id: 'the-mayor', answers: ['prove-it'], fact: 'Win over the Mayor.', line: 'Get the Mayor on your side.' },
  ],
};

/** The fixture content with knowledge.json; the bartender knows the shop and the Mayor, the busker is a stranger to the Mayor's office. */
function given(knowledge: object = KNOWLEDGE, edit: (copy: Record<string, any>) => void = () => {}): Content {
  const copy = structuredClone(files);
  copy['content/knowledge.json'] = knowledge;
  const [bartender, busker] = copy['content/characters.json'].characters;
  bartender.knows = ['string-shop', 'the-mayor'];
  busker.doesNotKnow = ['mayor-office'];
  edit(copy);
  return loadContent(copy);
}

function play(c: Content, state: GameState, commands: readonly Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  for (const command of commands) {
    let step = apply(c, state, command);
    events.push(...step.events);
    while (step.state.walk || step.state.cue) {
      step = apply(c, step.state, { type: 'tick', dtMs: 50 });
      events.push(...step.events);
    }
    state = step.state;
  }
  return { state, events };
}

const inPub = (c: Content, state: Partial<GameState> = {}): GameState => ({ ...newGame(c), room: 'pub', at: { x: 700, y: 550 }, ...state });
const talking = (c: Content, state: Partial<GameState> = {}) => play(c, inPub(c, state), [{ type: 'activate', hotspot: 'bartender' }]).state;
const ids = (c: Content, s: GameState) => openQuestions(c, s).map((q) => q.id);
const lines = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'said' ? [`${e.by}: ${e.line}`] : []));

describe('open questions', () => {
  it('opens a question while its opensWhen holds, in the file order, and only by an ask without one', () => {
    const c = given();
    const start = newGame(c);
    expect(ids(c, start)).toEqual(['where-string']);
    expect(ids(c, { ...start, flags: { 'mayor-lead': true } })).toEqual(['where-mayor', 'where-string']);
    expect(ids(c, { ...start, inventory: { carried: ['string'], pickedUp: [] } })).toEqual([]);
  });

  it('opens one with an ask effect, once, and keeps it in the save', () => {
    const c = given(KNOWLEDGE, (copy) => {
      copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'bar').interactions[0].effects.push({ ask: 'prove-it' });
    });
    const { state, events } = play(c, inPub(c, { at: { x: 800, y: 550 } }), [{ type: 'activate', hotspot: 'bar' }]);
    expect(events).toContainEqual({ type: 'questionAsked', question: 'prove-it' });
    expect(ids(c, state)).toContain('prove-it');
    const again = play(c, state, [{ type: 'activate', hotspot: 'bar' }]);
    expect(again.events.some((e) => e.type === 'questionAsked')).toBe(false);
    expect(fromSave(toSave(state), c)).toMatchObject({ asked: ['prove-it'] });
  });

  it('closes one by its closesWhen, as an old save that got the answer another way', () => {
    const c = given();
    const marked = { ...newGame(c), flags: { 'mayor-lead': true, 'office-marked': true } };
    expect(ids(c, marked)).not.toContain('where-mayor');
    expect(closedQuestions(c, marked).map((q) => q.id)).toEqual(['where-mayor']);
  });
});

describe('a character who knows the answer', () => {
  it('gives it as an answer trigger: the model is offered it, and firing it closes the question and runs its effects', () => {
    const c = given();
    const state = talking(c, { flags: { 'mayor-lead': true } });
    const facts = gameFacts(c, state, ids(c, state));
    expect(facts.questions).toEqual(['where-mayor', 'where-string']);
    const fired = play(c, state, [{ type: 'trigger', character: 'bartender', trigger: 'answer-mayor-office' }]);
    expect(fired.events).toContainEqual({ type: 'learned', knowledge: 'mayor-office', questions: ['where-mayor'] });
    expect(fired.state.known).toEqual(['mayor-office']);
    expect(fired.state.flags['office-marked']).toBe(true);
    // Its effects run as any do: a goal reached on the way.
    expect(fired.state.goals).toContain('job');
    expect(ids(c, fired.state)).toEqual(['where-string']);
    expect(gameFacts(c, fired.state, ids(c, fired.state)).known).toEqual(['mayor-office']);
    expect(closedQuestions(c, fired.state).map((q) => q.id)).toEqual(['where-mayor']);
    expect(fromSave(toSave(fired.state), c)).toMatchObject({ known: ['mayor-office'] });
  });

  it("offers it without the AI as \"Ask: <question>\", saying the item's line", () => {
    const c = given();
    const state = talking(c, { flags: { 'mayor-lead': true } });
    const offered = offers(c, state, 'bartender');
    expect(offered).toContainEqual({ kind: 'say', trigger: 'answer-mayor-office', text: 'Where do I find the Mayor?' });
    expect(offered).toContainEqual({ kind: 'say', trigger: 'answer-string-shop', text: 'Where do I get a string?' });
    const asked = play(c, state, [{ type: 'offer', character: 'bartender', trigger: 'answer-string-shop' }]);
    expect(lines(asked.events)).toContain('bartender: Try the music shop.');
    expect(asked.state.known).toEqual(['string-shop']);
    expect(offers(c, asked.state, 'bartender')).not.toContainEqual(expect.objectContaining({ trigger: 'answer-string-shop' }));
  });

  it('gives it for one of its useItems, used on a character that knows it itself, while it answers an open question', () => {
    const c = given();
    const state = inPub(c, { inventory: { carried: ['guitar', 'flyer'], pickedUp: [] } });
    const { state: after, events } = play(c, state, [{ type: 'select', item: 'flyer' }, { type: 'activate', hotspot: 'bartender' }]);
    expect(events).toContainEqual(expect.objectContaining({ type: 'triggerFired', character: 'bartender', trigger: 'answer-string-shop' }));
    expect(lines(events)).toContain('bartender: Try the music shop.');
    expect(after.known).toEqual(['string-shop']);
  });

  it("doesn't take an item for common knowledge from a character that doesn't hold it itself", () => {
    const c = given(KNOWLEDGE, (copy) => {
      copy['content/knowledge.json'].knowledge[1].common = true;
      copy['content/characters.json'].characters[0].knows = ['the-mayor'];
    });
    const state = inPub(c, { inventory: { carried: ['guitar', 'flyer'], pickedUp: [] } });
    const { state: after, events } = play(c, state, [{ type: 'select', item: 'flyer' }, { type: 'activate', hotspot: 'bartender' }]);
    expect(events.some((e) => e.type === 'triggerFired')).toBe(false);
    expect(after.known ?? []).toEqual([]);
    // It is still asked for.
    expect(offers(c, talking(c), 'bartender')).toContainEqual(expect.objectContaining({ trigger: 'answer-string-shop' }));
  });

  it('is given once a game, by whoever gives it first: common knowledge by anyone not a stranger to it', () => {
    const c = given(KNOWLEDGE, (copy) => {
      copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'busker').interactions.unshift({ verb: 'talk', effects: [{ talk: 'busker' }] });
    });
    const state = inPub(c, { flags: { 'mayor-lead': true } });
    // The busker is a stranger to the Mayor's office (doesNotKnow); anyone else may give it.
    expect(offers(c, { ...state, talking: 'busker' }, 'busker')).not.toContainEqual(expect.objectContaining({ trigger: 'answer-mayor-office' }));
    expect(offers(c, { ...state, talking: 'bartender' }, 'bartender')).toContainEqual(expect.objectContaining({ trigger: 'answer-mayor-office' }));
    const given1 = play(c, { ...state, talking: 'bartender' }, [{ type: 'trigger', character: 'bartender', trigger: 'answer-mayor-office' }]);
    expect(offers(c, { ...given1.state, talking: 'bartender' }, 'bartender')).not.toContainEqual(expect.objectContaining({ trigger: 'answer-mayor-office' }));
  });

  it("doesn't give an answer to a question that isn't open, nor one it doesn't know", () => {
    const c = given();
    const state = talking(c);
    expect(apply(c, state, { type: 'trigger', character: 'bartender', trigger: 'answer-mayor-office' }).state).toBe(state);
    expect(apply(c, state, { type: 'trigger', character: 'bartender', trigger: 'answer-nothing' }).state).toBe(state);
  });

  it('is told by a learn effect too, from a scripted line, once', () => {
    const c = given(KNOWLEDGE, (copy) => {
      copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'bar').interactions[0].effects.push({ learn: 'mayor-office' });
    });
    const state = inPub(c, { at: { x: 800, y: 550 } });
    const once = play(c, state, [{ type: 'activate', hotspot: 'bar' }]);
    expect(once.state.known).toEqual(['mayor-office']);
    expect(once.events).toContainEqual({ type: 'learned', knowledge: 'mayor-office', questions: [] });
    const twice = play(c, once.state, [{ type: 'activate', hotspot: 'bar' }]);
    expect(twice.events.some((e) => e.type === 'learned')).toBe(false);
  });

  it('holds a known condition once the item is known', () => {
    const c = given(KNOWLEDGE, (copy) => {
      copy['content/knowledge.json'].questions[1].closesWhen = [{ known: 'the-mayor' }];
    });
    const s = newGame(c);
    expect(ids(c, s)).toContain('where-string');
    expect(ids(c, { ...s, known: ['the-mayor'] })).not.toContain('where-string');
  });
});

// Facts the player finds out (schema 1.68; progress spec, "Facts the player finds out"): a knowledge
// item that answers nothing needs no line; a learn effect gives it and known holds after, as for any.
describe('a fact the player finds out', () => {
  const FACT = { id: 'sm-wants-cheese', fact: 'The Song Master wants cheese.', mentions: ['cheese', 'no visitors'] };

  it('needs no answers or line, and keeps the words that give it away', () => {
    const c = given({ ...KNOWLEDGE, knowledge: [...KNOWLEDGE.knowledge, FACT] });
    expect(c.knowledge['sm-wants-cheese']).toEqual({ ...FACT, answers: [], line: '' });
  });

  it('is learned by an effect and then holds a known condition, and is never an answer', () => {
    const c = given({ ...KNOWLEDGE, knowledge: [...KNOWLEDGE.knowledge, FACT] }, (copy) => {
      copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'bar').interactions[0].effects.push({ learn: 'sm-wants-cheese' });
      copy['content/characters.json'].characters[0].knows.push('sm-wants-cheese');
    });
    const before = inPub(c, { at: { x: 800, y: 550 } });
    expect(offers(c, talking(c), 'bartender')).not.toContainEqual(expect.objectContaining({ trigger: 'answer-sm-wants-cheese' }));
    const after = play(c, before, [{ type: 'activate', hotspot: 'bar' }]).state;
    expect(after.known).toEqual(['sm-wants-cheese']);
  });

  it('still needs a line when it answers something, and refuses an empty giveaway word', () => {
    const copy = structuredClone(files);
    copy['content/knowledge.json'] = {
      questions: [{ id: 'q', text: 'Q?' }],
      knowledge: [
        { id: 'k', answers: ['q'], fact: 'f' },
        { id: 'fact', fact: 'f', mentions: [''] },
      ],
    };
    expect(validateContent(copy)).toEqual([
      expect.objectContaining({ file: 'content/knowledge.json', field: 'knowledge[0].line' }),
      expect.objectContaining({ file: 'content/knowledge.json', field: 'knowledge[1].mentions[0]' }),
    ]);
  });
});

describe('knowledge.json', () => {
  it('may be left out: no questions, no knowledge', () => {
    const c = loadContent(files);
    expect(c.questions).toEqual([]);
    expect(c.knowledge).toEqual({});
    expect(openQuestions(c, newGame(c))).toEqual([]);
  });

  it('refuses unknown questions, knowledge, items and duplicate ids, by file and field', () => {
    const copy = structuredClone(files);
    copy['content/knowledge.json'] = {
      questions: [
        { id: 'q', text: 'Q?' },
        { id: 'q', text: 'Again?' },
      ],
      knowledge: [{ id: 'k', answers: ['nope'], fact: 'f', line: 'l', useItems: ['nothing'], effects: [{ goTo: 'pub' }] }],
    };
    copy['content/characters.json'].characters[0].knows = ['unknown'];
    copy['content/characters.json'].characters[1].doesNotKnow = ['k'];
    copy['content/rooms/pub.json'].hotspots[1].interactions[0].effects.push({ ask: 'missing' }, { learn: 'missing' });
    const issues = validateContent(copy);
    expect(issues).toEqual(
      expect.arrayContaining([
        { file: 'content/knowledge.json', field: 'questions[1].id', message: 'is used by another question' },
        { file: 'content/knowledge.json', field: 'knowledge[0].answers[0]', message: '"nope" is not a known question or goal' },
        { file: 'content/knowledge.json', field: 'knowledge[0].useItems[0]', message: '"nothing" is not a known item' },
        { file: 'content/knowledge.json', field: 'knowledge[0].effects[0]', message: "goes only in a hotspot's interactions" },
        { file: 'content/characters.json', field: 'characters[0].knows[0]', message: '"unknown" is not a known knowledge' },
        { file: 'content/rooms/pub.json', field: 'hotspots[1].interactions[0].effects[1].ask', message: '"missing" is not a known question' },
        { file: 'content/rooms/pub.json', field: 'hotspots[1].interactions[0].effects[2].learn', message: '"missing" is not a known knowledge' },
      ]),
    );
    expect(issues).toHaveLength(7);
  });
});

// Asking any character about an open objective (#443; dialogue spec, "Asking about an objective"):
// every shown goal not reached is a topic, unless its `ask` is false; a character who knows an item
// that answers the goal, or whose triggers reach it, can help, and the rest can't.
describe('asking about an open goal', () => {
  const WORK = { id: 'work', answers: ['job'], fact: 'The pub needs someone behind the bar.', line: 'We need a barman. Start Monday?', effects: [{ set: 'barman', to: true }] };

  /** The fixture with the bartender knowing an item that answers the goal "Get a job"; `goal` edits that goal. */
  function asking(goal: (job: Record<string, unknown>) => void = () => {}, edit: (copy: Record<string, any>) => void = () => {}): Content {
    return given({ questions: [], knowledge: [WORK] }, (copy) => {
      copy['content/characters.json'].characters[0].knows = ['work'];
      delete copy['content/characters.json'].characters[1].doesNotKnow;
      goal(copy['content/acts.json'].acts[0].goals[1]);
      edit(copy);
    });
  }

  const topics = (c: Content, s: GameState) => openGoals(c, s).map((g) => g.id);

  it('is an open topic with every character while it is shown, and stops being one once reached', () => {
    const c = asking();
    const start = newGame(c);
    expect(topics(c, start)).toEqual(['guitar', 'job']);
    // The facts any character is sent name it, by id with its name.
    expect(gameFacts(c, start, [], [], { open: openGoals(c, start) }).objectives).toEqual([
      { id: 'guitar', name: 'Fix the guitar' },
      { id: 'job', name: 'Get a job' },
    ]);
    const reached = { ...start, goals: ['job'] };
    expect(topics(c, reached)).toEqual(['guitar']);
    expect(offers(c, { ...talking(c), goals: ['job'] }, 'bartender')).not.toContainEqual(expect.objectContaining({ trigger: 'answer-work' }));
  });

  it('is sent with the open goal it is under, so that the one above it is not asked about too', () => {
    const c = asking((job) => (job.goals = [{ id: 'apply', name: 'Apply for it' } as never]));
    const start = newGame(c);
    expect(gameFacts(c, start, [], [], { open: openGoals(c, start) }).objectives).toContainEqual({ id: 'apply', name: 'Apply for it', under: 'job' });
  });

  it('is not a topic while the goal is hidden', () => {
    const c = asking((job) => (job.hidden = true));
    expect(topics(c, newGame(c))).toEqual(['guitar']);
    expect(topics(c, { ...newGame(c), addedGoals: ['job'] })).toEqual(['guitar', 'job']);
  });

  it('is answered by a character who knows an item answering it: the model is offered it, and firing it gives the item', () => {
    const c = asking();
    const state = talking(c);
    expect(helpsWith(c, state, 'bartender')).toEqual(['job']);
    const fired = play(c, state, [{ type: 'trigger', character: 'bartender', trigger: 'answer-work' }]);
    expect(fired.events).toContainEqual({ type: 'learned', knowledge: 'work', questions: [] });
    expect(fired.state.known).toEqual(['work']);
    expect(fired.state.flags.barman).toBe(true);
    // The goal is still to reach: learning about it doesn't reach it.
    expect(topics(c, fired.state)).toContain('job');
    expect(helpsWith(c, fired.state, 'bartender')).toEqual([]);
  });

  it('waits for one of its own questions to be open, when it has any: never too soon, nor once it is stale', () => {
    // Play-test 2026-12-27: "How do I get a job?" offered around town with the trial already under way.
    const c = asking(undefined, (copy) => {
      const own = structuredClone(copy['content/knowledge.json']);
      own.questions.push({ id: 'who-hires', text: 'Who is hiring?', opensWhen: [{ flag: 'broke' }], closesWhen: [{ flag: 'on-trial' }] });
      own.knowledge.find((k: { id: string }) => k.id === 'work').answers.push('who-hires');
      copy['content/knowledge.json'] = own;
    });
    const asked = (flags: Record<string, boolean>) => {
      const state = { ...talking(c), flags: { ...talking(c).flags, ...flags } };
      return { offered: offers(c, state, 'bartender').some((o) => 'trigger' in o && o.trigger === 'answer-work'), helps: helpsWith(c, state, 'bartender').includes('job' as never) };
    };
    expect(asked({})).toEqual({ offered: false, helps: false });
    expect(asked({ broke: true })).toEqual({ offered: true, helps: true });
    expect(asked({ broke: true, 'on-trial': true })).toEqual({ offered: false, helps: false });
  });

  it('offers it without the AI as "How do I <goal>?", saying the item\'s line and running its effects', () => {
    const c = asking();
    const state = talking(c);
    expect(offers(c, state, 'bartender')).toContainEqual({ kind: 'say', trigger: 'answer-work', text: 'How do I get a job?' });
    const asked = play(c, state, [{ type: 'offer', character: 'bartender', trigger: 'answer-work' }]);
    expect(lines(asked.events)).toContain('bartender: We need a barman. Start Monday?');
    expect(asked.state.known).toEqual(['work']);
    expect(asked.state.flags.barman).toBe(true);
  });

  it("is not answered by a character who doesn't know an item answering it", () => {
    const c = asking();
    const state = { ...talking(c), talking: 'busker' };
    // Only the guitar goal, which using the guitar on the busker reaches (an interaction of this act).
    expect(helpsWith(c, state, 'busker')).toEqual(['guitar']);
    expect(offers(c, state, 'busker')).not.toContainEqual(expect.objectContaining({ trigger: 'answer-work' }));
    expect(apply(c, state, { type: 'trigger', character: 'busker', trigger: 'answer-work' }).state).toBe(state);
  });

  it('can be helped with by a character whose trigger reaches it, or a goal under it', () => {
    const c = asking(
      (job) => (job.goals = [{ id: 'apply', name: 'Apply for the job' }]),
      (copy) => {
        copy['content/characters.json'].characters[0].knows = [];
        copy['content/characters.json'].characters[1].triggers = [
          { id: 'hire', condition: 'the cat asks for work', onFire: [{ effects: [{ reachGoal: 'apply' }] }] },
        ];
      },
    );
    const state = newGame(c);
    expect(helpsWith(c, state, 'busker')).toEqual(['guitar', 'job', 'apply']);
    expect(helpsWith(c, state, 'bartender')).toEqual([]);
    expect(gameFacts(c, state, [], [], { open: openGoals(c, state), helps: helpsWith(c, state, 'busker') }).helps).toEqual(['guitar', 'job', 'apply']);
  });

  it('is asked about in a room where something can help with it, deepest only, whoever the chat is with', () => {
    // Alex 2026-12-12: "I'm in the Co-op, and I need the egg, but Paws does not ask about the egg".
    const c = asking(
      (job) => (job.goals = [{ id: 'apply', name: 'Apply for the job' }]),
      (copy) => {
        copy['content/characters.json'].characters[0].knows = [];
        copy['content/characters.json'].characters[1].triggers = [
          { id: 'hire', condition: 'the cat asks for work', onFire: [{ effects: [{ reachGoal: 'apply' }] }] },
        ];
      },
    );
    const state = { ...newGame(c), room: 'pub' };
    // The busker here helps with the guitar and applying; the job is only the goal above applying.
    expect(helpsHere(c, state)).toEqual(['guitar', 'apply']);
    expect(helpsHere(c, newGame(c))).toEqual([]);
    const facts = gameFacts(c, state, [], [], { open: openGoals(c, state), helps: helpsWith(c, state, 'bartender'), here: helpsHere(c, state) });
    expect(facts.here).toEqual(['guitar', 'apply']);
    expect(helpsHere(c, { ...state, room: 'nowhere' })).toEqual([]);
  });

  it('can be helped with by a character whose trigger of this act reaches it later, whatever else the trigger waits for', () => {
    // Play-test 2026-12-09: Mr P. Ano was told he can't help mend the guitar before the cat had the string.
    const c = asking(
      () => {},
      (copy) => {
        copy['content/characters.json'].characters[0].knows = [];
        copy['content/characters.json'].characters[1].triggers = [
          { id: 'hire', condition: 'the cat asks for work', when: [{ act: 'one' }, { flag: 'later' }], onFire: [{ effects: [{ reachGoal: 'job' }] }] },
          { id: 'other-act', condition: 'never now', when: [{ not: { act: 'one' } }], onFire: [{ effects: [{ reachGoal: 'job' }] }] },
        ];
      },
    );
    expect(helpsWith(c, newGame(c), 'busker')).toEqual(['guitar', 'job']);
    expect(helpsWith(c, { ...newGame(c), fired: ['busker/hire'] }, 'busker')).toEqual(['guitar']);
  });

  it('is never a topic with ask: false', () => {
    const c = asking((job) => (job.ask = false));
    const state = talking(c);
    expect(topics(c, state)).toEqual(['guitar']);
    expect(helpsWith(c, state, 'bartender')).toEqual([]);
    expect(offers(c, state, 'bartender')).not.toContainEqual(expect.objectContaining({ trigger: 'answer-work' }));
  });

  it("is asked in the goal's own words when its ask is a string", () => {
    const c = asking((job) => (job.ask = 'Is there any work going?'));
    const state = talking(c);
    expect(offers(c, state, 'bartender')).toContainEqual({ kind: 'say', trigger: 'answer-work', text: 'Is there any work going?' });
    expect(gameFacts(c, state, [], [], { open: openGoals(c, state) }).objectives).toContainEqual({
      id: 'job',
      name: 'Get a job',
      ask: 'Is there any work going?',
    });
  });

  it("refuses a question with a goal's id, an answer that is neither, and an ask that is neither words nor false", () => {
    const copy = structuredClone(files);
    copy['content/knowledge.json'] = {
      questions: [{ id: 'job', text: 'Any work?' }],
      knowledge: [{ id: 'k', answers: ['guitar', 'job', 'nope'], fact: 'f', line: 'l' }],
    };
    copy['content/acts.json'].acts[0].goals[0].ask = true;
    expect(validateContent(copy)).toEqual([
      { file: 'content/acts.json', field: 'acts[0].goals[0].ask', message: 'must be the words to ask with, or false' },
      { file: 'content/knowledge.json', field: 'questions[0].id', message: "is a goal's id too: a knowledge item answering it would be ambiguous" },
      { file: 'content/knowledge.json', field: 'knowledge[0].answers[2]', message: '"nope" is not a known question or goal' },
    ]);
  });
});

// Act-limited common knowledge (#532, schema 1.53): common knowledge may limit itself to specific
// acts via `common: true, acts: [...]` (Annie export) or `common: { acts: [...] }`, so Act 1
// common knowledge stops applying in later acts without per-character `doesNotKnow`.
describe('act-limited common knowledge (#532)', () => {
  function twoActFiles(knowledgeItem: Record<string, unknown>): Record<string, any> {
    const copy = structuredClone(files) as Record<string, any>;
    copy['content/knowledge.json'] = {
      questions: [{ id: 'where-string', text: 'Where do I get a string?', opensWhen: [{ not: { has: 'string' } }] }],
      knowledge: [knowledgeItem],
    };
    return copy;
  }

  it.each([
    ['common: true with acts (Annie shape)', { common: true, acts: ['one'] }],
    ['common: { acts } shape', { common: { acts: ['one'] } }],
  ])('applies common knowledge only in the listed acts (%s)', (_label, commonConfig) => {
    const copy = twoActFiles({
      id: 'shop-strings',
      answers: ['where-string'],
      fact: 'The music shop sells strings.',
      line: 'Try the music shop.',
      ...commonConfig,
    });
    expect(validateContent(copy)).toEqual([]);
    const c = loadContent(copy);
    const k = c.knowledge['shop-strings']!;

    // Act one: any character without doesNotKnow can give it.
    expect(canGive(c, 'bartender', k, 'one')).toBe(true);
    expect(offers(c, talking(c, { act: 'one' }), 'bartender')).toContainEqual({
      kind: 'say',
      trigger: 'answer-shop-strings',
      text: 'Where do I get a string?',
    });

    // Act two: stops applying even though bartender has no doesNotKnow.
    expect(canGive(c, 'bartender', k, 'two')).toBe(false);
    expect(offers(c, talking(c, { act: 'two' }), 'bartender')).not.toContainEqual(
      expect.objectContaining({ trigger: 'answer-shop-strings' }),
    );
  });

  it("still lets a character with the item in its own knows give it in later acts", () => {
    const copy = twoActFiles({
      id: 'shop-strings',
      answers: ['where-string'],
      fact: 'The music shop sells strings.',
      line: 'Try the music shop.',
      common: true,
      acts: ['one'],
    });
    copy['content/characters.json'].characters[0].knows = ['shop-strings'];
    const c = loadContent(copy);
    expect(canGive(c, 'bartender', c.knowledge['shop-strings']!, 'two')).toBe(true);
    expect(canGive(c, 'busker', c.knowledge['shop-strings']!, 'two')).toBe(false);
  });

  it('validates common and acts in knowledge.json and rejects invalid shapes', () => {
    const badAct = twoActFiles({
      id: 'shop-strings',
      answers: ['where-string'],
      fact: 'F',
      line: 'L',
      common: { acts: ['no-such-act'] },
    });
    expect(validateContent(badAct)).toEqual([
      { file: 'content/knowledge.json', field: 'knowledge[0].common.acts[0]', message: '"no-such-act" is not a known act' },
    ]);

    const actsWithoutCommon = twoActFiles({
      id: 'shop-strings',
      answers: ['where-string'],
      fact: 'F',
      line: 'L',
      acts: ['one'],
    });
    expect(validateContent(actsWithoutCommon)).toEqual([
      { file: 'content/knowledge.json', field: 'knowledge[0].acts', message: 'goes only with common knowledge' },
    ]);

    const bothForms = twoActFiles({
      id: 'shop-strings',
      answers: ['where-string'],
      fact: 'F',
      line: 'L',
      common: { acts: ['one'] },
      acts: ['one'],
    });
    expect(validateContent(bothForms)).toEqual([
      { file: 'content/knowledge.json', field: 'knowledge[0].acts', message: 'use either common.acts or acts, not both' },
    ]);

    const badCommon = twoActFiles({
      id: 'shop-strings',
      answers: ['where-string'],
      fact: 'F',
      line: 'L',
      common: 'yes',
    });
    expect(validateContent(badCommon)).toEqual([
      { file: 'content/knowledge.json', field: 'knowledge[0].common', message: 'must be true, false, or { acts?: ActId[] }' },
    ]);

    const extraKey = twoActFiles({
      id: 'shop-strings',
      answers: ['where-string'],
      fact: 'F',
      line: 'L',
      common: { acts: ['one'], bogus: true },
    });
    expect(validateContent(extraKey)).toEqual([
      { file: 'content/knowledge.json', field: 'knowledge[0].common', message: 'unknown field "bogus"; expected only "acts"' },
    ]);
  });
});
