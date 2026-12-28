// Settings > Character AI "Offline" (Alex 2026-12-15): the characters say written chats, made from
// their prompts, instead of the AI; what moves the story on stays on the game's own buttons.
import { describe, expect, it, vi } from 'vitest';
import { type ActId, type DialogueTurn, type WrittenChats, chatNow, goalTree, newGame } from '../../src/domain';
import { loadContent } from '../../src/content';
import { apply } from '../../src/rules';
import { alike } from '../../src/app/alike';
import { coveredByOffer, keptHeard, overlayChats, writtenChats } from '../../src/app/writtenChats';
import shipped from '../../src/content/chats.json';
import type { DialogueBackend } from '../../src/presentation/ui';

vi.mock('../../src/rules', async (original) => ({
  ...(await original<typeof import('../../src/rules')>()),
  triggerOf: (_c: unknown, _s: unknown, character: string, id: string) =>
    character === 'cop' && id === 'answer-crows' ? { id, condition: '', onFire: [], line: 'The Three Crows, up the road.' } : undefined,
}));

const content = loadContent();
const WRITTEN_CHATS = shipped as WrittenChats;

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
    const say = { kind: 'say', trigger: 'answer-crows', text: 'Where do the musicians play?' } as const;
    const session = { content, state: newGame(content), offers: () => [say] };
    const offline = writtenChats(session, online(), () => true, async () => chats);
    const first = await offline.turn('cop', null, []);
    expect(first?.options[0]).toEqual({ text: 'Where do the musicians play?' });
    const answered = await offline.turn('cop', 'Where do the musicians play?', []);
    expect(answered).toMatchObject({ line: 'The Three Crows, up the road.', fired: ['answer-crows'], ended: false });
    expect(answered?.options.map((o) => o.text)).toEqual(['Who are you?', 'See you around.']);
  });

  it('offers a question only while its own conditions hold', () => {
    const picky: WrittenChats = { chats: { cop: [{ id: 'base', opening: 'Evening.', topics: [{ ask: 'Seen my band?', reply: 'No.', when: [{ act: '2' as ActId }] }] }] } };
    const topics = (act: string) => chatNow(picky, content, { ...newGame(content), act: act as ActId }, 'cop')?.topics.map((t) => t.ask);
    expect(topics('1')).toEqual([]);
    expect(topics('2')).toEqual(['Seen my band?']);
  });

  it('never offers again as a plain question what the story asks, or what he says in a scene', async () => {
    const goal = 'Where do the musicians play around here?';
    const kept: WrittenChats = {
      chats: { cop: [{ id: 'base', opening: 'You.', topics: [{ ask: "Hi, I'm Paws Anka, and I want to be a star!", reply: 'Move along.' }, { ask: goal, reply: 'The Three Crows.' }, { ask: 'Nice star.', reply: 'Ta.' }] }] },
    };
    const offline = writtenChats({ content, state: { ...newGame(content), act: '1' as ActId }, offers: () => [] }, online(), () => true, async () => kept);
    expect((await offline.turn('cop', null, []))?.options.map((o) => o.text)).toEqual(['Nice star.', 'See you around.']);
  });

  it('offers a hint kept in a chat only while its objective is open', async () => {
    const hint = 'Any idea how to get the approval of a long-standing Punlander?';
    const kept: WrittenChats = { chats: { bartender: [{ id: 'base', opening: 'Evening.', topics: [{ ask: hint, reply: 'Try the Mayor.' }] }] } };
    const start = { ...newGame(content), act: '1' as ActId };
    const asks = async (state: typeof start) =>
      (await writtenChats({ content, state, offers: () => [] }, online(), () => true, async () => kept).turn('bartender', null, []))?.options.map((o) => o.text);
    const placed = goalTree(content.acts.find((a) => a.id === '1')!).find(({ goal }) => goal.id === 'get-approval')!;
    const open = { ...start, addedGoals: [...placed.above, placed.goal].map((g) => g.id) };
    expect(await asks(start)).not.toContain(hint);
    expect(await asks(open)).toContain(hint);
    expect(await asks({ ...open, goals: [placed.goal.id] })).not.toContain(hint);
  });

  it('gives what the reply gives: an objective or a place each time, an item only once', async () => {
    const gives = [{ give: 'map' }, { set: 'crows-marked', to: true }] as never;
    const giving: WrittenChats = { chats: { cop: [{ id: 'base', opening: 'Evening.', topics: [{ ask: 'Got a map?', reply: 'Here.', gives }] }] } };
    const start = { ...newGame(content), talking: 'cop' as never };
    const offline = writtenChats({ content, state: start, offers: () => [] }, online(), () => true, async () => giving);
    await offline.turn('cop', null, []);
    expect(await offline.turn('cop', 'Got a map?', [])).toMatchObject({ line: 'Here.', gives });
    const once = apply(content, start, { type: 'gifts', character: 'cop', gives }).state;
    expect(once.inventory.carried).toContain('map');
    expect(once.flags['crows-marked']).toBe(true);
    const used = { ...once, inventory: { ...once.inventory, carried: [] } };
    expect(apply(content, used, { type: 'gifts', character: 'cop', gives }).state.inventory.carried).toEqual([]);
    // Only from whoever the cat is talking to.
    expect(apply(content, start, { type: 'gifts', character: 'mayor', gives }).state).toBe(start);
  });

  it('never has the cat ask what no longer makes sense: a member to join, or a name he knows', () => {
    const state = { ...newGame(content), act: '2' as ActId };
    const asks = (at: typeof state, character: string) => chatNow(WRITTEN_CHATS, content, at, character)!.topics.map((t) => t.ask);
    const member = { ...state, band: [{ character: 'hare-styles', instrument: 'piano' }] as never };
    expect(asks(state, 'hare-styles')).toContain('What sort of band would tempt you?');
    expect(asks(member, 'hare-styles').filter((ask) => /my band|band would tempt/.test(ask))).toEqual([]);
    expect(asks(state, 'dolly-partridge')).toContain("What's your name?");
    expect(asks({ ...state, named: ['dolly-partridge'] as never }, 'dolly-partridge')).not.toContain("What's your name?");
  });

  it('says what is true now, and records what a reply tells', () => {
    const stage = (character: string, id: string) => WRITTEN_CHATS.chats[character]!.find((s) => s.id === id)!;
    const topic = (character: string, id: string, ask: string) => stage(character, id).topics.find((t) => t.ask === ask)!;
    // The hen's hiccups are what "Where can I get a fresh egg?" asks for, and they are over once the egg is laid.
    expect(topic('eggy-pop', 'brief-1', 'Are you all right? You keep jumping.').gives).toEqual([{ learn: 'eggy-hiccups' }]);
    expect(stage('eggy-pop', 'brief-1').when).toContainEqual({ not: { flag: 'egg-laid' } });
    // Mr P. Ano judges the band only once it has rehearsed.
    for (const id of ['brief-16', 'brief-22']) expect(stage('shop-owner', id).when).toContainEqual({ stat: 'practice', atLeast: 1 });
  });

  it('ends the conversation on a reply that ends it, with nothing left to say', async () => {
    const closing: WrittenChats = { chats: { cop: [{ id: 'base', opening: 'Evening.', topics: [{ ask: 'Bye?', reply: 'Move along.', ends: true }] }] } };
    const say = { kind: 'say', trigger: 'answer-crows', text: 'Where do the musicians play?' } as const;
    const offline = writtenChats({ content, state: newGame(content), offers: () => [say] }, online(), () => true, async () => closing);
    await offline.turn('cop', null, []);
    expect(await offline.turn('cop', 'Bye?', [])).toEqual({ line: 'Move along.', options: [], ended: true, reason: 'scripted' });
  });

  it('says the written reply in place of a trigger’s own line, also from a stage that only holds once it is set off', async () => {
    // As dev mode keeps it: the chat was fixed after the answer, so in the stage for a cat who knows it.
    const ask = 'Where do the musicians play around here?';
    // Only that stage answers the question: the shipped chats answer it in another too.
    const shipped = { chats: { ...WRITTEN_CHATS.chats, cop: WRITTEN_CHATS.chats['cop']!.map((s) => ({ ...s, topics: s.topics.filter((t) => t.ask !== ask) })) } };
    const fixed = overlayChats(shipped, {
      cop: [{ id: 'brief-2', when: [{ known: 'crows-named' }] as never, opening: 'You.', topics: [{ ask, reply: 'Here, hand me a map.', ends: true }] }],
    });
    const say = { kind: 'say', trigger: 'answer-crows-named', text: ask } as const;
    const session = { content, state: { ...newGame(content), act: 'star' as ActId, talking: 'cop' as never }, offers: () => [say] };
    const rules = await import('../../src/rules');
    vi.spyOn(rules, 'triggerOf').mockReturnValue({ id: say.trigger, condition: '', onFire: [], line: 'The Three Crows.' } as never);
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

  it('has a written chat for the characters of the game, each line said and every stage checkable', () => {
    const state = newGame(content);
    const ids = Object.keys(WRITTEN_CHATS.chats);
    expect(ids.length).toBeGreaterThan(0);
    for (const [character, stages] of Object.entries(WRITTEN_CHATS.chats)) {
      expect(Object.hasOwn(content.characters, character), character).toBe(true);
      for (const stage of stages) {
        expect(stage.opening.trim(), `${character}/${stage.id}`).not.toBe('');
        for (const topic of stage.topics) {
          expect(topic.ask.trim(), `${character}/${stage.id}`).not.toBe('');
          expect(topic.reply.trim(), `${character}/${stage.id}`).not.toBe('');
        }
      }
      expect(() => chatNow(WRITTEN_CHATS, content, state, character)).not.toThrow();
    }
  });

  it('greets the cat for the moment it is, not as a stranger', () => {
    const start = newGame(content);
    const opening = (state: Partial<typeof start>, character: string) => chatNow(WRITTEN_CHATS, content, { ...start, ...state }, character)?.opening;
    const act = (id: string) => id as ActId;
    expect(opening({ act: act('1'), flags: { 'egg-laid': true } }, 'eggy-pop')).toMatch(/startled/);
    const show = { act: act('3'), flags: { 'bark-show-seen': true, 'bark-took-elvis-parsley': true } };
    expect(opening(show, 'elvis-parsley')).toMatch(/brie/);
    expect(opening({ act: act('3'), flags: { 'bark-on-stage': true } }, 'dobermann')).toBe('Crew and band only. No badge, no stairs.');
    expect(opening({ act: act('4-studio') }, 'colonel')).toMatch(/^Drink up, kitten/);
    expect(opening({ act: act('4-jingle') }, 'henny-lennox')).toMatch(/jingle/);
    const interview = chatNow(WRITTEN_CHATS, content, { ...start, act: act('4-star') }, 'pidge-hilton')!;
    // On camera she asks and he answers.
    expect(interview.topics.map((t) => t.ask).filter((ask) => ask.endsWith('?'))).toEqual([]);
  });
});
