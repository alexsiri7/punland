// Dev mode's "Edit chat" (scenes spec, "Fixing a chat") can show and change all the story's chats use.
import { describe, expect, it } from 'vitest';
import { conditionPicker, giftPicker } from '../../../src/app/chatConditions';
import { asStored, refOf, ruleAt, storyMoments } from '../../../src/app/storyRules';
import { loadContent, readContent } from '../../../src/content';
import { type Condition, type Effect, newGame } from '../../../src/domain';
import { contentFiles } from './files';

const content = loadContent();

describe('Fixing a chat', () => {
  it('picks every condition and gift the game uses, and makes the same one again, but for a few told in words', () => {
    const conditions = conditionPicker(content, newGame(content));
    const { story, changes } = giftPicker(content);
    const inWords = new Set<string>();
    let [asked, given] = [0, 0];
    const visit = (value: unknown): void => {
      if (typeof value !== 'object' || value === null) return;
      for (const [key, held] of Object.entries(value)) {
        if (Array.isArray(held) && ['when', 'requires', 'opensWhen', 'closesWhen', 'presentWhen'].includes(key))
          for (const condition of held as Condition[]) {
            asked += 1;
            const pick = conditions.read(condition);
            if (pick) expect(conditions.make(pick)).toEqual(condition);
            else inWords.add(conditions.describe(condition));
          }
        if (Array.isArray(held) && key === 'effects')
          for (const effect of (held as Effect[]).filter(changes)) {
            given += 1;
            const pick = story.read(effect);
            if (pick) expect(story.make(pick)).toEqual(effect);
            else inWords.add(story.describe(effect));
          }
        visit(held);
      }
    };
    visit(content);
    expect(asked).toBeGreaterThan(500);
    expect(given).toBeGreaterThan(300);
    // Told in words, never as data.
    expect([...inWords].filter((words) => words.includes('{"'))).toEqual([]);
  });

  it('finds what each character does in chats where the game stores it, as it is stored', () => {
    const { changes } = giftPicker(content);
    const files = contentFiles as Record<string, never>;
    /** The list as the files hold it, which is as Annie does. */
    const stored = ({ kind, id, path }: ReturnType<typeof refOf>): unknown => {
      const lists = { character: ['characters', 'characters'], knowledge: ['knowledge', 'knowledge'], question: ['knowledge', 'questions'] } as const;
      type Held = Record<string | number, unknown> & { id?: string }[];
      const from = kind === 'room' || kind === 'conversation' ? files[`content/${kind}s/${id}.json`] : (files[`content/${lists[kind][0]}.json`]![lists[kind][1]] as Held).find((o) => o.id === id);
      return path.reduce<unknown>((at, step) => (typeof step === 'object' ? (at as Held).find((o) => o.id === step.id) : (at as Held)[step as number]), from);
    };
    let lists = 0;
    for (const character of Object.keys(content.characters)) {
      for (const moment of storyMoments(content, newGame(content), character, changes)) {
        expect(moment.title).not.toBe('');
        for (const list of moment.lists) {
          const held = 'conditions' in list ? list.conditions : list.effects;
          expect(ruleAt(content, refOf(list.key)) ?? []).toEqual(held);
          expect(stored(refOf(list.key)) ?? [], list.key).toEqual(asStored(content, held));
          lists += 1;
        }
      }
    }
    expect(lists).toBeGreaterThan(300);
  });

  it('reads a game’s written chats from content/chats.json, refusing a stage for no character', () => {
    expect(content.chats).toEqual((contentFiles['content/chats.json'] as { chats: unknown }).chats);
    const files = { ...contentFiles, 'content/chats.json': { chats: { nobody: [{ id: 'base', opening: 'Hi.', topics: [] }] } } };
    const { issues } = readContent(files);
    expect(issues).toContainEqual(expect.objectContaining({ file: 'content/chats.json', field: 'chats.nobody' }));
  });
});
