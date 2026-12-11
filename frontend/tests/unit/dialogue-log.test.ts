import { describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../src/app/session';
import { type CharacterId, type DialogueTurn, newGame } from '../../src/domain';
import { createDialoguePanel } from '../../src/presentation/ui/dialogue';
import { content } from './fixtures/content';

// The conversation drawer's log (ui/dialogue.ts): the talk so far, and nothing of an earlier talk.
describe('the conversation log', () => {
  it('logs earlier exchanges, and a new conversation starts with an empty log', async () => {
    const session = new GameSession(content, newGame(content), { save: async () => {} });
    let n = 0;
    const panel = createDialoguePanel(
      document,
      session,
      {
        turn: async (): Promise<DialogueTurn> => ({
          line: `Line ${++n}.`,
          options: [{ text: 'Go on.' }, { text: 'Really?' }, { text: 'Bye.' }],
          ended: false,
        }),
      },
      { left: () => {} },
    );
    const el = panel.element;
    const logged = () => [...el.querySelectorAll('.dialogue-log li')].map((li) => li.textContent);

    session.dispatch({ type: 'begin', talk: 'busker' as CharacterId });
    await vi.waitFor(() => expect(el.querySelector('.dialogue-line')?.textContent).toBe('Line 1.'));
    expect(logged()).toEqual([]);
    el.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
    await vi.waitFor(() => expect(el.querySelector('.dialogue-line')?.textContent).toBe('Line 2.'));
    expect(logged()).toEqual(['Line 1.']);
    expect(el.querySelector('.dialogue-said')?.textContent).toBe('Go on.');

    el.querySelector<HTMLButtonElement>('.dialogue-leave')!.click();
    expect(el.hidden).toBe(true);
    session.dispatch({ type: 'begin', talk: 'busker' as CharacterId });
    await vi.waitFor(() => expect(el.querySelector('.dialogue-line')?.textContent).toBe('Line 3.'));
    // Not "Go on." nor "Line 2." from the talk before.
    expect(logged()).toEqual([]);
    expect(el.querySelector<HTMLElement>('.dialogue-said')!.hidden).toBe(true);
  });
});
