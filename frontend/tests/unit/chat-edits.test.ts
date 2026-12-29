// Dev mode's "Edit chat" (scenes spec, "Fixing a chat", Alex 2026-12-16): the chat just had, its
// lines fixed by hand, is kept in Annie as the character's written chat for where the story is now.
import { describe, expect, it, vi } from 'vitest';
import { type ActId, type ChatStage, type Effect, goalAsk, goalTree, type WrittenChats, newGame } from '../../src/domain';
import { conditionPicker, giftPicker } from '../../src/app/chatConditions';
import { chatEditing, editedStages, editTargets, fixedChat, NEW_STAGE, saveLinesToAnnie, saveToAnnie, targetStage, withFixedChat, withoutOthersOpening } from '../../src/app/chatEdits';
import { momentOf, refOf, ruleAt, storyMoments } from '../../src/app/storyRules';
import { overlayChats, writtenChats } from '../../src/app/writtenChats';
import { type EditableLine, type EditedLine, keptAsIs } from '../../src/presentation/ui';
import { type ChatEditorOptions, withGifts } from '../../src/presentation/ui/chatEditor';
import { chatGame } from './fixtures/chats';

const content = chatGame();
const chats: WrittenChats = {
  chats: {
    cop: [
      { id: 'base', note: 'The beat cop, always.', opening: 'Evening.', topics: [{ ask: 'Who are you?', reply: 'The law, son.' }] },
      { id: 'act-2', when: [{ act: '2' as ActId }], opening: 'You again.', topics: [] },
    ],
  },
};

describe('Fixing a chat', () => {
  it('plays the chats fixed in Annie over the shipped ones, stage by stage, keeping every other character’s', () => {
    const fixed = { id: 'base', opening: 'Evening, son.', topics: [] };
    const added = { id: 'fixed-1', when: [{ act: '2' as ActId }], opening: 'Hm.', topics: [] };
    const both = overlayChats({ chats: { ...chats.chats, bartender: [fixed] } }, { cop: [fixed, added] });
    expect(both.chats.cop).toEqual([fixed, chats.chats.cop![1], added]);
    expect(both.chats.bartender).toEqual([fixed]);
  });

  it('reads the chat as a written chat: their first lines open it, each of the cat’s lines asks and theirs after it reply', () => {
    const chat = fixedChat(
      [
        { by: 'cop', text: 'Evening, son.', was: 'Evening.' },
        { by: 'player', text: 'Who are you?', was: 'Who r u' },
        { by: 'cop', text: 'The law.', was: 'The law.' },
        { by: 'cop', text: 'Move along.', was: 'Move along.' },
        { by: 'player', text: 'Bye then.', was: 'Bye then.' },
        { by: 'player', text: '', was: 'dropped' },
      ],
      'cop',
    );
    expect(chat).toEqual({ opening: 'Evening, son.', topics: [{ ask: 'Who are you?', was: 'Who r u', reply: 'The law. Move along.' }] });
  });

  it('keeps that an answer closes the conversation, or no longer does', () => {
    const lines = [
      { by: 'player', text: 'Who are you?', was: 'Who are you?' },
      { by: 'cop', text: 'The law.', was: 'The law.', ends: true },
    ];
    const kept = withFixedChat(chats.chats.cop![0]!, fixedChat(lines, 'cop'));
    expect(kept.topics).toEqual([{ ask: 'Who are you?', reply: 'The law.', ends: true }]);
    expect(withFixedChat(kept, fixedChat([lines[0]!, { ...lines[1]!, ends: false }], 'cop')).topics).toEqual([{ ask: 'Who are you?', reply: 'The law.' }]);
  });

  it('puts the fixed lines in the stage: the opening, a topic in place of the one it was asked as, new topics first', () => {
    const stage = withFixedChat(chats.chats.cop![0]!, {
      opening: 'Evening, son.',
      topics: [
        { ask: 'Who are you, officer?', was: 'Who are you?', reply: 'The law, son. Always.' },
        { ask: 'Seen any rats?', was: 'Seen any rats?', reply: 'Only in the band.' },
      ],
    });
    expect(stage).toEqual({
      id: 'base',
      note: 'The beat cop, always.',
      opening: 'Evening, son.',
      topics: [
        { ask: 'Seen any rats?', reply: 'Only in the band.' },
        { ask: 'Who are you, officer?', reply: 'The law, son. Always.' },
      ],
    });
  });

  it('keeps a stage’s own opening when the chat opened with another’s, which gets the opening as reworded', () => {
    const stages: ChatStage[] = [
      { id: 'before', opening: 'Lost, son?', topics: [] },
      { id: 'after', opening: 'You again.', topics: [] },
    ];
    const lines = (opening: string): EditedLine[] => [
      { by: 'cop', text: opening, was: 'Lost, son?' },
      { by: 'player', text: 'Where is the pub?', was: 'Where is the pub?' },
      { by: 'cop', text: 'There.', was: 'There.' },
    ];
    expect(withoutOthersOpening(lines('Lost, son?'), stages, 'after', 'cop')).toEqual({ lines: lines('').slice(1) });
    expect(withoutOthersOpening(lines('Lost, kid?'), stages, 'after', 'cop').opened).toEqual({ ...stages[0], opening: 'Lost, kid?' });
    // Its own, or one no stage has (the AI's), stays with the chat.
    expect(withoutOthersOpening(lines('Lost, kid?'), stages, 'before', 'cop').lines).toHaveLength(3);
    expect(withoutOthersOpening([{ by: 'cop', text: 'Hm.', was: 'Hm.' }], stages, 'after', 'cop').lines).toHaveLength(1);
  });

  it('offers the stages that hold now, most particular first, and a new stage for this act', () => {
    const state = { ...newGame(content), act: '2' as ActId };
    expect(editTargets(chats, content, state, 'cop').map((t) => t.id)).toEqual(['act-2', 'base', NEW_STAGE]);
    const fresh = targetStage(chats, state, 'cop', NEW_STAGE, '2026-12-16');
    expect(fresh).toMatchObject({ id: 'fixed-1', when: [{ act: '2' }], opening: '', topics: [] });
    expect(targetStage(chats, state, 'cop', 'base', '2026-12-16')).toBe(chats.chats.cop![0]);
  });

  it('keeps when an option shows in the chosen stage and in every other that offers it, and nothing else', () => {
    const guitar = [{ has: 'guitar' }] as never;
    const holding = [
      { id: 'act-2', opening: 'You again.', topics: [{ ask: 'Seen any rats?', reply: 'No.' }] },
      { id: 'base', opening: 'Evening.', topics: [{ ask: 'Seen any rats?', reply: 'Never.' }, { ask: 'Nice star.', reply: 'Ta.' }] },
      { id: 'other', opening: 'Hm.', topics: [{ ask: 'Bye?', reply: 'Bye.' }] },
    ];
    const lines = [
      { by: 'player', text: 'Seen any rats?', was: 'Seen any rats?', when: guitar, gives: [], changes: { when: guitar } },
      { by: 'cop', text: 'No.', was: 'No.' },
    ];
    const others = [{ ask: 'Nice star.', when: 'never' as const }, { ask: 'Bye?' }];
    expect(editedStages(holding[0]!, holding, lines, others, 'cop')).toEqual([
      { id: 'act-2', opening: 'You again.', topics: [{ ask: 'Seen any rats?', reply: 'No.', when: guitar }] },
      { id: 'base', opening: 'Evening.', topics: [{ ask: 'Seen any rats?', reply: 'Never.', when: guitar }] },
    ]);
    // Back to any time: the conditions go.
    const free = editedStages({ ...holding[0]!, topics: [{ ask: 'Seen any rats?', reply: 'No.', when: guitar }] }, [], [{ ...lines[0]!, when: [], changes: { when: [] } }, lines[1]!], [], 'cop');
    expect(free[0]!.topics).toEqual([{ ask: 'Seen any rats?', reply: 'No.' }]);
  });

  it('keeps what an option gives, told in words', () => {
    const gifts = giftPicker(content).written;
    const pub = gifts.make({ kind: 'place', thing: 'pub-marked' });
    expect(pub).toEqual({ set: 'pub-marked', to: true });
    expect(gifts.describe(pub)).toBe('Puts on the map The pub');
    expect(gifts.read(pub)).toEqual({ kind: 'place', thing: 'pub-marked' });
    expect(gifts.make({ kind: 'give', thing: 'map' })).toEqual({ give: 'map' });
    const stage = { id: 'base', opening: 'Evening.', topics: [{ ask: 'Got a map?', reply: 'Here.', when: [{ act: '1' as ActId }] }] };
    const [kept] = editedStages(stage, [stage], [], [{ ask: 'Got a map?', gives: [pub] }], 'cop');
    expect(kept!.topics).toEqual([{ ...stage.topics[0], gives: [pub] }]);
  });

  it('tells conditions in words, and picks those about one thing', () => {
    const picker = conditionPicker(content, { ...newGame(content), act: '2' as ActId });
    const member = { not: { inBand: 'busker' } } as never;
    expect(picker.read(member)).toEqual({ kind: 'not:inBand', thing: 'busker' });
    expect(picker.make({ kind: 'not:inBand', thing: 'busker' })).toEqual(member);
    expect(picker.describe(member)).toBe('not in his band: Busker');
    expect(picker.holds?.(member)).toBe(true);
    expect(picker.read({ week: { atMost: 1 } })).toEqual({ kind: 'week:atMost', number: 1 });
    expect(picker.describe({ week: { atMost: 1 } })).toBe('the week: at most 1');
  });

  describe('What the story requires and gives', () => {
    const MILK = 'Could I have glass of milk?';
    const POURED = 'One milk, cold as the cellar.';
    const { changes } = giftPicker(content);

    it('tells which of two moments a button set off: the one that happened last', () => {
      const own = chatGame();
      const moments = storyMoments(own, newGame(own), 'bartender', changes);
      const after = (...fired: string[]) => momentOf(own, { ...newGame(own), fired }, moments, (ask) => ask === MILK)?.fired;
      expect(after('bartender/serve-milk')).toBe('bartender/serve-milk');
      expect(after('bartender/serve-milk', 'bartender/milk-for-omelette')).toBe('bartender/milk-for-omelette');
      expect(after()).toBe('bartender/serve-milk');
    });

    /** Edits the chat in which he asked the bartender for milk with the game's own button. */
    async function milk() {
      const own = chatGame();
      const state = { ...newGame(own), fired: ['bartender/serve-milk'] };
      const backend = writtenChats({ content: own, state, offers: () => [] }, { turn: vi.fn() } as never, () => true, async () => ({ chats: { bartender: [{ id: 'base', opening: 'Evening.', topics: [] }] } }));
      const sent: { path: string; body: { edits?: unknown[]; stage?: ChatStage } }[] = [];
      const fetch = vi.fn(async (url: string, init: RequestInit) => {
        sent.push({ path: url.split('/game/')[1]!, body: JSON.parse(init.body as string) });
        return new Response('{}');
      });
      let opened: ChatEditorOptions;
      const edit = chatEditing(() => ({ content: own, state, chats: backend.current }), { project: 'p1', token: 't' }, backend.rewrite, (_host, options) => (opened = options as ChatEditorOptions), fetch as never);
      await edit('bartender', [{ by: 'bartender', text: 'Evening.' }, { by: 'player', text: MILK }, { by: 'bartender', text: POURED }], {} as HTMLElement);
      return { own, opened: opened!, sent };
    }

    it('shows what asking for the milk requires and gives, and that it closes the chat', async () => {
      const { opened } = await milk();
      const [, asked, poured] = opened.lines;
      expect(asked).toMatchObject({ when: 'story', button: true });
      expect(asked!.story!.lists.map(({ label }) => label)).toEqual(['Requires', 'Gives']);
      expect(asked!.story!.lists[1]).toMatchObject({ effects: [{ give: 'milk' }, { set: 'milk-served', to: true }] });
      // His answer is the trigger's own line, fixed where it is stored.
      expect(poured!.automatic).toBe(POURED);
      expect(opened.story!.some((moment) => moment === asked!.story)).toBe(false);
      expect(opened.story!.map(({ title }) => title)).toEqual([
        'the cat has ordered another milk, for the omelette',
        'Tells him: The milk is frothy because you shake it.',
      ]);
    });

    it('sends a changed requirement to where the game stores it, plays it from then on, and saves it again', async () => {
      const { own, opened, sent } = await milk();
      const [requires] = opened.lines[1]!.story!.lists;
      const was = structuredClone(ruleAt(own, refOf(requires!.key)));
      const lines = opened.lines.map(({ by, text, automatic }) => ({ by, text: automatic ?? text, was: text, ...(automatic && { automatic }) }));
      const now = [{ act: '1' as ActId }];
      expect(await opened.save(lines, 'base', { rules: [{ key: requires!.key, now }] })).toBeNull();
      const path = ['triggers', { id: 'serve-milk' }, 'when'];
      expect(sent.filter((s) => s.path === 'rules')).toEqual([{ path: 'rules', body: { edits: [{ kind: 'character', id: 'bartender', path, was, now }] } }]);
      // The button and its answer are the game's: no written question is made of them.
      expect(JSON.stringify(sent)).not.toContain(MILK);
      expect(ruleAt(own, refOf(requires!.key))).toEqual(now);
      // Saved again with nothing more changed, it is not sent again; changed again, it is told as it now is.
      sent.length = 0;
      expect(await opened.save(lines, 'base', { rules: [{ key: requires!.key, now }] })).toBeNull();
      expect(sent.filter((s) => s.path === 'rules')).toEqual([]);
      expect(await opened.save(lines, 'base', { rules: [{ key: requires!.key, now: [] }] })).toBeNull();
      expect(sent.find((s) => s.path === 'rules')?.body.edits).toEqual([{ kind: 'character', id: 'bartender', path, was: now, now: [] }]);
    });

    it('keeps when the whole chat plays', async () => {
      const { opened, sent } = await milk();
      const stageWhen = [{ has: 'map' }] as never;
      expect(await opened.save([], 'base', { stageWhen })).toBeNull();
      expect(sent).toEqual([{ path: 'chats/bartender', body: { stage: { id: 'base', opening: 'Evening.', topics: [], when: stageWhen } } }]);
    });

    it('leaves what only plays where it is, and gives before the act or the chat ends', () => {
      const effects = [{ say: 'Here.' }, { give: 'map' }, { wait: 100 }, { set: 'a', to: true }, { reachGoal: 'g' }] as unknown as Effect[];
      const row = (was: unknown, now = was) => ({ was: was as Effect | null, read: () => now as Effect | null });
      expect(withGifts(effects, changes, [row(effects[1], { give: 'pick' }), row(effects[4]), row(null, { closeChat: true }), row(null, { give: 'map' })])).toEqual([
        { say: 'Here.' }, { give: 'pick' }, { wait: 100 }, { give: 'map' }, { reachGoal: 'g' }, { closeChat: true },
      ]);
    });
  });

  it('keeps only the cat’s and the character’s own lines editable', () => {
    expect(keptAsIs({ by: 'player', text: '(Shows: Guitar)' }, 'cop')).toBe(true);
    expect(keptAsIs({ by: 'bartender', text: 'Oi.' }, 'cop')).toBe(true);
    expect(keptAsIs({ by: 'cop', text: 'Evening.' }, 'cop')).toBe(false);
  });

  it('sends the stage to Annie with the token, and says why when Annie refuses', async () => {
    const fetch = vi.fn(async () => new Response('{}', { status: 200 }));
    const stage = chats.chats.cop![0]!;
    expect(await saveToAnnie({ project: 'p1', token: 't' }, 'cop', stage, fetch as never)).toBeNull();
    expect(fetch).toHaveBeenCalledWith('https://annie.interstellarai.net/api/projects/p1/game/chats/cop', {
      method: 'POST',
      headers: { Authorization: 'Bearer t', 'Content-Type': 'application/json' },
      body: JSON.stringify({ stage }),
    });
    const refused = vi.fn(async () => new Response('{}', { status: 403 }));
    expect(await saveToAnnie({ project: 'p1', token: 't' }, 'cop', stage, refused as never)).toMatch(/connect it again/i);
    const wrong = vi.fn(async () => new Response(JSON.stringify({ error: 'cop is not a character' }), { status: 400 }));
    expect(await saveToAnnie({ project: 'p1', token: 't' }, 'cop', stage, wrong as never)).toBe('Not saved: cop is not a character.');
  });

  it('keeps a cutscene’s fixed lines where the game stores them, one post per line changed', async () => {
    const fetch = vi.fn(async () => new Response('{"ok":true,"changed":1}', { status: 200 }));
    const lines = [
      { by: 'cop', text: 'Move along, kid.', was: 'Move along.' },
      { by: 'player', text: 'Fine.', was: 'Fine.' },
      { by: 'cop', text: '', was: 'Dropped.' },
    ];
    expect(await saveLinesToAnnie({ project: 'p1', token: 't' }, lines, fetch as never)).toBeNull();
    expect(fetch).toHaveBeenCalledTimes(1);
    expect(fetch).toHaveBeenCalledWith('https://annie.interstellarai.net/api/projects/p1/game/lines', {
      method: 'POST',
      headers: { Authorization: 'Bearer t', 'Content-Type': 'application/json' },
      body: JSON.stringify({ was: 'Move along.', text: 'Move along, kid.' }),
    });
    expect(await saveLinesToAnnie({ project: 'p1', token: 't' }, [lines[1]!], fetch as never)).toMatch(/no line was changed/);
    const missing = vi.fn(async () => new Response(JSON.stringify({ error: 'No stored line says that word for word' }), { status: 404 }));
    expect(await saveLinesToAnnie({ project: 'p1', token: 't' }, lines, missing as never)).toMatch(/Move along\.”: Not saved: No stored line/);
  });

  it('lets every speaker’s line in a cutscene be fixed, but never a stage direction', () => {
    expect(keptAsIs({ by: 'bartender', text: 'Hi.' }, 'cop', true)).toBe(false);
    expect(keptAsIs({ by: 'bartender', text: 'Hi.' }, 'cop')).toBe(true);
    expect(keptAsIs({ by: 'cop', text: '(Shows: Guitar)' }, 'cop', true)).toBe(true);
  });

  it('plays the fixed stage offline straight away, once Annie has kept it', async () => {
    const session = { content, state: newGame(content), offers: () => [] };
    const backend = writtenChats(session, { turn: vi.fn() } as never, () => true, async () => chats);
    const fetch = vi.fn(async () => new Response('{}', { status: 200 }));
    let saving: ((lines: never, target: string) => Promise<string | null>) | undefined;
    const edit = chatEditing(
      () => ({ content, state: session.state, chats: backend.current }),
      { project: 'p1', token: 't' },
      backend.rewrite,
      (_host, options) => {
        saving = options.save as never;
      },
      fetch as never,
    );
    await edit('cop', [], {} as HTMLElement);
    const lines = [
      { by: 'cop', text: 'Evening, son.', was: 'Evening.' },
      { by: 'player', text: 'Who are you?', was: 'Who are you?' },
      { by: 'cop', text: 'The law, and proud.', was: 'The law, son.' },
    ];
    expect(await saving!(lines as never, 'base')).toBeNull();
    expect((await backend.turn('cop', "Hi, I'm Paws Anka!", []))?.line).toBe('Evening, son.');
    expect((await backend.turn('cop', 'Who are you?', []))?.line).toBe('The law, and proud.');
  });

  // An answer that moves the story on is saved after it, while a replay asks it where it was had.
  describe('a line reworded or emptied', () => {
    const OLD = { opening: 'Evening.', topics: [{ ask: 'Who are you?', reply: 'The law, son.' }] };
    async function saved(rewrite: Record<string, string>) {
      const two: WrittenChats = { chats: { cop: [{ id: 'base', ...OLD }, { id: 'later', when: [{ flag: 'pub-marked' }], opening: 'Back?', topics: [] }] } };
      const state = { ...newGame(content), flags: { 'pub-marked': true } };
      const session = { content, state, offers: () => [] };
      const backend = writtenChats(session, { turn: vi.fn() } as never, () => true, async () => two);
      let opened!: ChatEditorOptions;
      const edit = chatEditing(() => ({ content, state: session.state, chats: backend.current }), { project: 'p1', token: 't' }, backend.rewrite, (_host, options) => (opened = options as ChatEditorOptions), vi.fn(async () => new Response('{}')) as never);
      const chat = [
        { by: 'cop', text: 'Evening.' },
        { by: 'player', text: 'Who are you?' },
        { by: 'cop', text: 'The law, son.' },
      ];
      await edit('cop', chat, {} as HTMLElement);
      const answer = await opened.save(chat.map(({ by, text }) => ({ by, was: text, text: rewrite[text] ?? text })), 'later', {});
      const stages = (await backend.current()).chats.cop!;
      return { answer, base: stages.find((s) => s.id === 'base')! };
    }

    it('is reworded in the stage it was had in too', async () => {
      const { answer, base } = await saved({ 'The law, son.': 'The law, and proud.' });
      expect(answer).toBeNull();
      expect(base.topics).toEqual([{ ask: 'Who are you?', reply: 'The law, and proud.' }]);
    });

    it('drops the question and its answer when a line of them is emptied', async () => {
      expect((await saved({ 'The law, son.': '' })).base.topics).toEqual([]);
      expect((await saved({ 'Who are you?': '' })).base.topics).toEqual([]);
    });

    it('says so when the first line is emptied, which stays', async () => {
      const { answer, base } = await saved({ 'Evening.': '' });
      expect(answer).toMatch(/Evening\.”: Not removed/);
      expect(base.opening).toBe('Evening.');
    });
  });

  describe('lines the game stores', () => {
    const ASK = 'Ask: Can you show me the stage on my map?';
    const HAND = 'Give it here. You are here.';
    const CHAT = [
      { by: 'player', text: ASK },
      { by: 'cop', text: HAND },
      { by: 'player', text: 'Thanks! Now I know the way.' },
      { by: 'cop', text: 'Off you go then, son.' },
    ];
    /** Edits the chat with the cop, each line `rewrite` answers for reworded; what Annie was sent, and what the editor said. */
    async function edited(rewrite: Record<string, string>, chat = CHAT, refuse = false) {
      const own = chatGame();
      const session = { content: own, state: newGame(own), offers: () => [] };
      const backend = writtenChats(session, { turn: vi.fn() } as never, () => true, async () => chats);
      const sent: { path: string; body: { was?: string; text?: string; stage?: ChatStage } }[] = [];
      const fetch = vi.fn(async (url: string, init: RequestInit) => {
        sent.push({ path: url.split('/game/')[1]!, body: JSON.parse(init.body as string) });
        return refuse && url.endsWith('/lines') ? new Response('{"error":"No"}', { status: 404 }) : new Response('{}');
      });
      let opened: { lines: readonly EditableLine[]; save(lines: readonly EditedLine[], target: string): Promise<string | null> };
      const saved = vi.fn();
      const edit = chatEditing(() => ({ content: own, state: session.state, chats: backend.current }), { project: 'p1', token: 't' }, backend.rewrite, (_host, options) => (opened = options), fetch as never);
      await edit('cop', chat, {} as HTMLElement, false, { state: session.state, saved });
      const lines = opened!.lines.map(({ by, text, automatic }) => ({ by, was: text, text: rewrite[text] ?? automatic ?? text, ...(automatic !== undefined && { automatic }) }));
      const answer = await opened!.save(lines, 'base');
      return { answer, own, opened: opened!, saved, lines: sent.filter((s) => s.path === 'lines').map((s) => s.body), stages: sent.filter((s) => s.path !== 'lines').map((s) => s.body.stage!) };
    }

    it('sends a question the story answers as it is stored, without its "Ask: "', async () => {
      const { answer, lines, own } = await edited({ [ASK]: 'Ask: Where is the stage? Here is my map.' });
      expect(answer).toBeNull();
      expect(lines).toEqual([{ was: 'Can you show me the stage on my map?', text: 'Where is the stage? Here is my map.' }]);
      expect(own.questions.find((q) => q.id === 'where-stage')?.text).toBe('Where is the stage? Here is my map.');
      // Its "Ask: " taken off is no other question.
      expect(await edited({ [ASK]: ASK.slice(5) })).toMatchObject({ answer: null, lines: [] });
    });

    it('fixes a line the game says by itself where it is stored, and keeps it out of the written chat', async () => {
      const { answer, lines, stages, own, opened, saved } = await edited({ [CHAT[2]!.text]: 'Thanks!', [CHAT[3]!.text]: 'Off you go, kid. Now scram!' });
      expect(opened.lines.map((l) => l.automatic !== undefined)).toEqual([false, false, true, true]);
      expect(opened.lines[2]!.when).toBeUndefined();
      expect(answer).toBeNull();
      expect(lines).toEqual([
        { was: CHAT[2]!.text, text: 'Thanks!' },
        { was: CHAT[3]!.text, text: 'Off you go, kid. Now scram!' },
      ]);
      expect(stages[0]!.topics[0]).toEqual({ ask: ASK, reply: HAND });
      expect(JSON.stringify(stages)).not.toMatch(/know the way|Thanks!|scram/);
      expect(JSON.stringify(own.knowledge)).toContain('Off you go, kid. Now scram!');
      expect(saved.mock.calls[0]![0].map((l: { text: string }) => l.text)).toEqual([ASK, HAND, 'Thanks!', 'Off you go, kid. Now scram!']);
    });

    it('says what was not saved: a line Annie refuses, one the game says dropped, a question made from an objective', async () => {
      expect((await edited({ [CHAT[2]!.text]: 'Thanks!' }, CHAT, true)).answer).toMatch(/^The rest of the chat is saved\. “Thanks! Now.*Not saved: No\./);
      expect((await edited({ [CHAT[2]!.text]: '' })).answer).toMatch(/Not removed: the game says this line by itself/);
      const goal = content.acts.flatMap((act) => goalTree(act)).find(({ goal }) => goal.ask === undefined)!.goal;
      const ask = goalAsk(goal);
      const made = await edited({ [ask]: 'Something else?' }, [{ by: 'player', text: ask }, { by: 'cop', text: 'No idea.' }]);
      expect(made).toMatchObject({ lines: [], answer: expect.stringMatching(/makes this question from the name of its objective or item/) });
    });

    it('never offers a line the cat says by himself as a question offline', async () => {
      const session = { content, state: newGame(content), offers: () => [] };
      const withLine = { chats: { cop: [{ id: 'base', opening: 'Evening.', topics: [{ ask: CHAT[2]!.text, reply: 'Scram!' }, { ask: 'Who are you?', reply: 'The law.' }] }] } };
      const turn = await writtenChats(session, { turn: vi.fn() } as never, () => true, async () => withLine).turn('cop', null, []);
      expect(turn?.options.map((o) => o.text)).not.toContain(CHAT[2]!.text);
      expect(turn?.options.map((o) => o.text)).toContain('Who are you?');
    });
  });

});
