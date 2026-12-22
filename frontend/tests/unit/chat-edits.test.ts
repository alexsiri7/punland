// Dev mode's "Edit chat" (scenes spec, "Fixing a chat", Alex 2026-12-16): the chat just had, its
// lines fixed by hand, is kept in Annie as the character's written chat for where the story is now.
import { describe, expect, it, vi } from 'vitest';
import { type ActId, type WrittenChats, newGame } from '../../src/domain';
import { loadContent, readContent } from '../../src/content';
import { conditionPicker, giftPicker, stageContext } from '../../src/app/chatConditions';
import { chatEditing, editedStages, editTargets, fixedChat, NEW_STAGE, saveLinesToAnnie, saveToAnnie, targetStage, withFixedChat } from '../../src/app/chatEdits';
import { overlayChats, writtenChats } from '../../src/app/writtenChats';
import { keptAsIs } from '../../src/presentation/ui';
import shipped from '../../src/content/chats.json';

const content = loadContent();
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
    const gifts = giftPicker(content);
    const pub = gifts.make('place', 'crows-marked');
    expect(pub).toEqual({ set: 'crows-marked', to: true });
    expect(gifts.describe(pub)).toBe('puts on the map The Three Crows');
    expect(gifts.read(pub)).toEqual({ kind: 'place', thing: 'crows-marked' });
    expect(gifts.make('give', 'map')).toEqual({ give: 'map' });
    const stage = { id: 'base', opening: 'Evening.', topics: [{ ask: 'Got a map?', reply: 'Here.', when: [{ act: '1' as ActId }] }] };
    const [kept] = editedStages(stage, [stage], [], [{ ask: 'Got a map?', gives: [pub] }], 'cop');
    expect(kept!.topics).toEqual([{ ...stage.topics[0], gives: [pub] }]);
  });

  it('tells conditions in words, and picks those about one thing', () => {
    const picker = conditionPicker(content, { ...newGame(content), act: '2' as ActId });
    const member = { not: { inBand: 'hare-styles' } } as never;
    expect(picker.read(member)).toEqual({ kind: 'not:inBand', thing: 'hare-styles' });
    expect(picker.make('not:inBand', 'hare-styles')).toEqual(member);
    expect(picker.describe(member)).toBe('not in his band: Hare Styles');
    expect(picker.holds?.(member)).toBe(true);
    expect(picker.read({ week: { atMost: 1 } })).toBeNull();
    expect(picker.describe({ week: { atMost: 1 } })).toBe('the week: at most 1');
    expect(stageContext(picker, [])).toBe('any time');
    expect(stageContext(picker, [{ act: '2' as ActId }])).toBe('it is Act 2: Building the career');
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
    expect(await backend.turn('cop', null, [])).toMatchObject({ line: 'Evening, son.' });
    expect((await backend.turn('cop', 'Who are you?', []))?.line).toBe('The law, and proud.');
  });

  it('reads a game’s written chats from content/chats.json, refusing a stage for no character', () => {
    expect(content.chats).toEqual((shipped as WrittenChats).chats);
    const files = { ...filesOf(), 'content/chats.json': { chats: { nobody: [{ id: 'base', opening: 'Hi.', topics: [] }] } } };
    const { issues } = readContent(files);
    expect(issues).toContainEqual(expect.objectContaining({ file: 'content/chats.json', field: 'chats.nobody' }));
  });
});

function filesOf(): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(import.meta.glob('../../src/content/**/*.json', { eager: true, import: 'default' })).map(([path, data]) => [
      path.replace('../../src/', ''),
      data,
    ]),
  );
}
