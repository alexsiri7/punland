import { describe, expect, it } from 'vitest';
import { GameSession } from '../../src/app/session';
import { loadContent } from '../../src/content';
import { newGame } from '../../src/domain';
import { createProgress } from '../../src/presentation/ui/progress';
import { files } from './fixtures/content';

// The player's open questions in the goals panel (docs/CONVERSATIONS.md, "Knowledge and the
// player's open questions"; dialogue spec, "Asking around"): "Ask around: <question>" under the
// goals, following the game as questions open and close.

describe('the goals panel', () => {
  it('lists the open questions under the goals as "Ask around", following them as they open and close', () => {
    const copy = structuredClone(files);
    copy['content/knowledge.json'] = {
      questions: [{ id: 'where-mayor', text: 'Where do I find the Mayor?', opensWhen: [{ has: 'flyer' }] }],
      knowledge: [{ id: 'office', answers: ['where-mayor'], fact: 'Off the High Street.', line: 'Off the High Street.', common: true }],
    };
    copy['content/rooms/pub.json'].hotspots
      .find((h: { id: string }) => h.id === 'bar')
      .interactions.unshift({ verb: 'look', when: [{ not: { pickedUp: 'flyer' } }], effects: [{ pickUp: 'flyer' }] });
    const content = loadContent(copy);
    const game = new GameSession(content, { ...newGame(content), room: 'pub', at: { x: 800, y: 550 } }, { save: async () => {} });
    const progress = createProgress(document, game);
    const asks = () => [...progress.goals.querySelectorAll('[aria-label="Ask around"] li')].map((li) => li.textContent);
    const settle = () => {
      for (let i = 0; i < 200 && (game.state.walk || game.state.cue); i++) game.dispatch({ type: 'tick', dtMs: 50 });
    };
    expect(asks()).toEqual([]);
    game.dispatch({ type: 'activate', hotspot: 'bar' });
    settle();
    expect(game.state.inventory.carried).toContain('flyer');
    expect(asks()).toEqual(['Ask around: Where do I find the Mayor?']);
    game.dispatch({ type: 'activate', hotspot: 'bartender' });
    settle();
    game.dispatch({ type: 'trigger', character: 'bartender', trigger: 'answer-office' });
    expect(asks()).toEqual([]);
  });
});
