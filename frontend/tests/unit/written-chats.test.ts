// Settings > Character AI "Offline" (Alex 2026-12-15): the characters say written chats, made from
// their prompts, instead of the AI; what moves the story on stays on the game's own buttons.
import { describe, expect, it, vi } from 'vitest';
import { type ActId, type DialogueTurn, type WrittenChats, chatNow, goalTree, newGame } from '../../src/domain';
import { apply } from '../../src/rules';
import { alike } from '../../src/app/alike';
import { coveredByOffer, keptHeard, overlayChats, writtenChats } from '../../src/app/writtenChats';
import type { DialogueBackend } from '../../src/presentation/ui';
import { chatGame } from './fixtures/chats';

vi.mock('../../src/rules', async (original) => ({
  ...(await original<typeof import('../../src/rules')>()),
  triggerOf: (_c: unknown, _s: unknown, character: string, id: string) =>
    character === 'cop' && id === 'answer-stage' ? { id, condition: '', onFire: [], line: 'The pub, up the road.' } : undefined,
}));

const content = chatGame();

const chats: WrittenChats = {
  chats: {
    cop: [
      { id: 'base', opening: 'Evening.', topics: [{ ask: 'Who are you?', reply: 'The law, son.' }] },
      {
        id: 'act-2',
        when: [{ act: '2' as ActId }],
        opening: 'You again.',
        topics: [{ ask: 'How is the beat?', reply: 'Beet as ever.' }],
      },
    ],
  },
};

function online(): DialogueBackend & { turn: ReturnType<typeof vi.fn> } {
  const turn = vi.fn(async (): Promise<DialogueTurn> => ({ line: 'AI line.', options: [], ended: false }));
  return { turn, compose: vi.fn(async () => ['la']) } as never;
}

describe('Written chats', () => {
  it('opens with the line of the stage that holds, most particular first, and offers every question once', () => {
    const state = newGame(content);
    expect(chatNow(chats, content, state, 'cop')).toEqual({ opening: 'Evening.', topics: [chats.chats.cop![0]!.topics[0]] });
    const later = { ...state, act: '2' as ActId };
    expect(chatNow(chats, content, later, 'cop')?.opening).toBe('You again.');
    expect(chatNow(chats, content, later, 'cop')?.topics.map((t) => t.ask)).toEqual(['How is the beat?', 'Who are you?']);
    expect(chatNow(chats, content, state, 'nobody')).toBeNull();
  });

  it('answers offline from the written chat, a question asked once, with the game buttons brought up', async () => {
    const backend = online();
    const session = { content, state: newGame(content), offers: () => [] };
    const offline = writtenChats(session, backend, () => true, async () => chats);
    const first = await offline.turn('cop', null, []);
    expect(first).toEqual({
      line: '',
      options: [{ text: 'Who are you?', aside: true }, { text: 'See you around.', leave: true }],
      ended: false,
      reason: 'scripted',
      silent: true,
    });
    const second = await offline.turn('cop', 'Who are you?', []);
    expect(second?.line).toBe('The law, son.');
    expect(second?.options).toEqual([{ text: 'See you around.', leave: true }]);
    expect(backend.turn).not.toHaveBeenCalled();
    expect(await offline.compose!([], {} as never)).toBeNull();
    // With nothing new to ask, a new conversation offers the questions again.
    expect((await offline.turn('cop', null, []))?.options).toHaveLength(2);
  });

  it('leaves out on a later visit what was already answered, while there is something new to ask', async () => {
    const own = (topics: WrittenChats['chats'][string][number]['topics']): WrittenChats => ({ chats: { cop: [{ id: 'base', opening: 'Evening.', topics }] } });
    const beat = { ask: 'How is the beat?', reply: 'Beet as ever.' };
    const who = { ask: 'Who are you?', reply: 'The law, son.' };
    const offline = writtenChats({ content, state: newGame(content), offers: () => [] }, online(), () => true, async () => own([who, beat]));
    const visit = async () => (await offline.turn('cop', null, []))!.options.filter((o) => !o.leave).map((o) => o.text);
    await visit();
    await offline.turn('cop', who.ask, []);
    expect(await visit()).toEqual([beat.ask]);
    await offline.turn('cop', beat.ask, []);
    expect(await visit()).toEqual([who.ask, beat.ask]);
    // A reply that has changed is worth asking for again.
    offline.rewrite('cop', { id: 'base', opening: 'Evening.', topics: [who, { ...beat, reply: 'Quiet, now.' }] });
    expect(await visit()).toEqual([beat.ask]);
    // Dev mode stepped back: nothing was heard.
    offline.forget();
    expect(await visit()).toEqual([who.ask, beat.ask]);
  });

  it('remembers what was answered once the page is loaded again, until a new game', async () => {
    // Requirement: A question already answered (dialogue spec).
    const kept = new Map<string, string>();
    const storage = { getItem: (key: string) => kept.get(key) ?? null, setItem: (key: string, value: string) => void kept.set(key, value) };
    const topics = [
      { ask: 'Who are you?', reply: 'The law, son.' },
      { ask: 'How is the beat?', reply: 'Beet as ever.' },
    ];
    const load = async (): Promise<WrittenChats> => ({ chats: { cop: [{ id: 'base', opening: 'Evening.', topics }] } });
    const page = (seed: number) => {
      const { asked, keep } = keptHeard(storage, seed);
      return writtenChats({ content, state: newGame(content), offers: () => [] }, online(), () => true, load, asked, undefined, keep);
    };
    const first = page(7);
    await first.turn('cop', null, []);
    await first.turn('cop', 'Who are you?', []);
    const asks = async (seed: number) => (await page(seed).turn('cop', null, []))!.options.filter((o) => !o.leave).map((o) => o.text);
    expect(await asks(7)).toEqual(['How is the beat?']);
    expect(await asks(8)).toEqual(['Who are you?', 'How is the beat?']);
  });

  it.each([
    ['Why are you singing so loudly in here?', 'Why are you so loud in here?', true],
    ["Why are you polishing a glass that's already clean?", 'Why do you keep polishing glasses that are already clean?', true],
    ['Do you sell strings?', 'Do you sell maps?', false],
  ])('takes "%s" and "%s" for the same question: %s', (a, b, same) => {
    expect(alike(a, b)).toBe(same);
  });

  it('says nothing until the player picks one of the chat\'s own questions (dialogue spec, "Starting a written chat")', async () => {
    const session = { content, state: newGame(content), offers: () => [] };
    const offline = writtenChats(session, online(), () => true, async () => chats);
    const silent = { line: '', silent: true, options: [{ text: 'Who are you?', aside: true }, { text: 'See you around.', leave: true }] };
    expect(await offline.turn('cop', null, [])).toMatchObject(silent);
    // Nor after a line the room has the character say leading in, which stays up.
    expect(await offline.turn('cop', null, [], undefined, undefined, undefined, 'Oi.')).toMatchObject(silent);
    // A line the cat walks up with is answered.
    expect(await offline.turn('cop', "Hi, I'm Paws Anka!", [])).toMatchObject({ line: 'Evening.', opened: true });
  });

  it('answers a question still on a button after the reply before it moved the story to another stage', async () => {
    const session = { content, state: { ...newGame(content), act: '1' as ActId }, offers: () => [] };
    const moving: WrittenChats = {
      chats: {
        cop: [
          { id: 'before', when: [{ act: '1' as ActId }], opening: 'Evening.', topics: [{ ask: 'Who are you?', reply: 'The law, son.' }, { ask: 'Been here long?', reply: 'Since the first frost.' }] },
          chats.chats.cop![1]!,
        ],
      },
    };
    const offline = writtenChats(session, online(), () => true, async () => moving);
    await offline.turn('cop', null, []);
    await offline.turn('cop', 'Who are you?', []);
    session.state = { ...session.state, act: '2' as ActId };
    const answered = await offline.turn('cop', 'Been here long?', []);
    expect(answered?.line).toBe('Since the first frost.');
    expect(answered?.options.map((o) => o.text)).toEqual(['How is the beat?', 'See you around.']);
  });

  it('leaves out a question that asks for what one of the game buttons does', () => {
    const offers = [
      { kind: 'ask', trigger: 'milk', item: 'milk', name: 'Glass of milk' },
      { kind: 'say', trigger: 'answer-job', text: 'Is there any work going here?' },
    ] as const;
    expect(coveredByOffer('Could I have a glass of milk, please?', offers)).toBe(true);
    expect(coveredByOffer('Any work going here tonight?', offers)).toBe(true);
    expect(coveredByOffer('Who are the crows on the perch?', offers)).toBe(false);
  });

  it('asks what sets a trigger off among the replies, so the talk goes on after it', async () => {
    const say = { kind: 'say', trigger: 'answer-stage', text: 'Where do people play?' } as const;
    const session = { content, state: newGame(content), offers: () => [say] };
    const offline = writtenChats(session, online(), () => true, async () => chats);
    const first = await offline.turn('cop', null, []);
    expect(first?.options[0]).toEqual({ text: 'Where do people play?' });
    const answered = await offline.turn('cop', 'Where do people play?', []);
    expect(answered).toMatchObject({ line: 'The pub, up the road.', fired: ['answer-stage'], ended: false });
    expect(answered?.options.map((o) => o.text)).toEqual(['Who are you?', 'See you around.']);
  });

  it('offers a question only while its own conditions hold', () => {
    const picky: WrittenChats = { chats: { cop: [{ id: 'base', opening: 'Evening.', topics: [{ ask: 'Seen my band?', reply: 'No.', when: [{ act: '2' as ActId }] }] }] } };
    const topics = (act: string) => chatNow(picky, content, { ...newGame(content), act: act as ActId }, 'cop')?.topics.map((t) => t.ask);
    expect(topics('1')).toEqual([]);
    expect(topics('2')).toEqual(['Seen my band?']);
  });

  it('never offers again as a plain question what the story asks, or what he says in a scene', async () => {
    const goal = 'Where do people play around here?';
    const kept: WrittenChats = {
      chats: { cop: [{ id: 'base', opening: 'You.', topics: [{ ask: `Hi, I'm ${content.protagonist.name}, and I play guitar!`, reply: 'Move along.' }, { ask: goal, reply: 'The pub.' }, { ask: 'Nice star.', reply: 'Ta.' }] }] },
    };
    const offline = writtenChats({ content, state: { ...newGame(content), act: '1' as ActId }, offers: () => [] }, online(), () => true, async () => kept);
    expect((await offline.turn('cop', null, []))?.options.map((o) => o.text)).toEqual(['Nice star.', 'See you around.']);
  });

  it('offers a hint kept in a chat only while its objective is open', async () => {
    const hint = 'Any idea how to win the bartender over?';
    const kept: WrittenChats = { chats: { bartender: [{ id: 'base', opening: 'Evening.', topics: [{ ask: hint, reply: 'Try a tip.' }] }] } };
    const start = { ...newGame(content), act: '1' as ActId };
    const asks = async (state: typeof start) =>
      (await writtenChats({ content, state, offers: () => [] }, online(), () => true, async () => kept).turn('bartender', null, []))?.options.map((o) => o.text);
    const placed = goalTree(content.acts.find((a) => a.id === '1')!).find(({ goal }) => goal.id === 'win-bartender')!;
    const open = { ...start, addedGoals: [...placed.above, placed.goal].map((g) => g.id) };
    expect(await asks(start)).not.toContain(hint);
    expect(await asks(open)).toContain(hint);
    expect(await asks({ ...open, goals: [placed.goal.id] })).not.toContain(hint);
  });

  it('gives what the reply gives: an objective or a place each time, an item only once', async () => {
    const gives = [{ give: 'map' }, { set: 'pub-marked', to: true }] as never;
    const giving: WrittenChats = { chats: { cop: [{ id: 'base', opening: 'Evening.', topics: [{ ask: 'Got a map?', reply: 'Here.', gives }] }] } };
    const start = { ...newGame(content), talking: 'cop' as never };
    const offline = writtenChats({ content, state: start, offers: () => [] }, online(), () => true, async () => giving);
    await offline.turn('cop', null, []);
    expect(await offline.turn('cop', 'Got a map?', [])).toMatchObject({ line: 'Here.', gives });
    const once = apply(content, start, { type: 'gifts', character: 'cop', gives }).state;
    expect(once.inventory.carried).toContain('map');
    expect(once.flags['pub-marked']).toBe(true);
    const used = { ...once, inventory: { ...once.inventory, carried: [] } };
    expect(apply(content, used, { type: 'gifts', character: 'cop', gives }).state.inventory.carried).toEqual([]);
    // Only from whoever the cat is talking to.
    expect(apply(content, start, { type: 'gifts', character: 'busker', gives }).state).toBe(start);
  });

  it('ends the conversation on a reply that ends it, with nothing left to say', async () => {
    const closing: WrittenChats = { chats: { cop: [{ id: 'base', opening: 'Evening.', topics: [{ ask: 'Bye?', reply: 'Move along.', ends: true }] }] } };
    const say = { kind: 'say', trigger: 'answer-stage', text: 'Where do people play?' } as const;
    const offline = writtenChats({ content, state: newGame(content), offers: () => [say] }, online(), () => true, async () => closing);
    await offline.turn('cop', null, []);
    expect(await offline.turn('cop', 'Bye?', [])).toEqual({ line: 'Move along.', options: [], ended: true, reason: 'scripted' });
  });

  it('says the written reply in place of a trigger’s own line, also from a stage that only holds once it is set off', async () => {
    // As dev mode keeps it: the chat was fixed after the answer, so in the stage for a cat who knows it.
    const ask = 'Where do people play around here?';
    const fixed = overlayChats(chats, {
      cop: [{ id: 'brief-2', when: [{ known: 'pub-place' }] as never, opening: 'You.', topics: [{ ask, reply: 'Here, hand me a map.', ends: true }] }],
    });
    const say = { kind: 'say', trigger: 'answer-pub-place', text: ask } as const;
    const start = newGame(content);
    const session = { content, state: { ...start, talking: 'cop' as never, inventory: { ...start.inventory, carried: ['map'] } }, offers: () => [say] };
    const rules = await import('../../src/rules');
    vi.spyOn(rules, 'triggerOf').mockReturnValue({ id: say.trigger, condition: '', onFire: [], line: 'The pub.' } as never);
    const offline = writtenChats(session, online(), () => true, async () => fixed);
    await offline.turn('cop', null, []);
    expect(await offline.turn('cop', ask, [])).toMatchObject({ line: 'Here, hand me a map.', fired: [say.trigger], ended: true, options: [] });
    vi.restoreAllMocks();
  });

  it('asks the AI when AI chat is chosen', async () => {
    const backend = online();
    const ai = writtenChats({ content, state: newGame(content), offers: () => [] }, backend, () => false, async () => chats);
    expect((await ai.turn('cop', null, []))?.line).toBe('AI line.');
    expect(await ai.compose!([], {} as never)).toEqual(['la']);
  });
});
