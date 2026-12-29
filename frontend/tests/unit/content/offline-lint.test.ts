// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent, validateOfflineNavigability } from '../../../src/content';
import type { Content } from '../../../src/domain';

function cloneContent(): Content {
  return structuredClone(loadContent());
}

describe('offline navigability linter (validateOfflineNavigability)', () => {
  it('passes cleanly on the shipped game content', () => {
    expect(validateOfflineNavigability(loadContent())).toEqual([]);
  });

  it('flags a progression trigger with no ask, useItem, or give effect', () => {
    const content = cloneContent();
    const trigger = content.characters['bartender']!.triggers!.find((t) => t.id === 'prime-slot-plan')!;
    delete trigger.ask;

    const issues = validateOfflineNavigability(content);
    expect(issues).toContainEqual(
      expect.objectContaining({
        file: 'content/characters.json',
        message: expect.stringContaining('bartender/prime-slot-plan'),
      }),
    );
  });

  it('flags a progression trigger relying only on a consumable useItem without requiring it in when or providing ask', () => {
    const content = cloneContent();
    const trigger = content.characters['mayor']!.triggers!.find((t) => t.id === 'asked-for-key')!;
    delete trigger.ask;

    const issues = validateOfflineNavigability(content);
    expect(issues).toContainEqual(
      expect.objectContaining({
        file: 'content/characters.json',
        message: expect.stringContaining('consumable useItem "broken-guitar"'),
      }),
    );
  });

  it('flags a leaf goal whose only reaching path is an AI-only trigger', () => {
    const content = cloneContent();
    for (const cid of ['sheryl-caw', 'second-crow', 'third-crow']) {
      const t = content.characters[cid]!.triggers!.find((tr) => tr.id === 'explained-rules')!;
      delete t.ask;
      // Nor by their written chats.
      content.rooms.pub!.hotspots.find((h) => h.id === cid)!.interactions = [];
      for (const id of Object.keys(content.conversations)) if (content.conversations[id]!.character === cid) delete (content.conversations as Record<string, unknown>)[id];
    }

    const issues = validateOfflineNavigability(content);
    expect(issues).toContainEqual(
      expect.objectContaining({
        file: 'content/acts.json',
        field: 'acts.1.goals.meet-crows',
        message: expect.stringContaining('leaf goal "meet-crows"'),
      }),
    );
  });

  it('flags a model-judged deal that has no offline say/show/join face', () => {
    const content = cloneContent();
    content.characters['mayor']!.deals = [
      {
        id: 'mystery-deal',
        asks: 'something impossible to click offline',
        judge: 'model',
        gives: { effects: [{ set: 'mane-given', to: true }], line: 'Done.' },
      },
    ];

    const issues = validateOfflineNavigability(content);
    expect(issues).toContainEqual(
      expect.objectContaining({
        file: 'content/characters.json',
        message: expect.stringContaining('mayor/mystery-deal'),
      }),
    );
  });
});
