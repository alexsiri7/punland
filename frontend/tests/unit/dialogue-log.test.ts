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

  it('renders streamed NPC line immediately while options are still loading, without double-speaking', async () => {
    const session = new GameSession(content, newGame(content), { save: async () => {} });
    let finishOptions!: (turn: DialogueTurn) => void;
    const spokeEvents: string[] = [];
    const turnEvents: { line: string; alreadySpoke: boolean | undefined }[] = [];
    const panel = createDialoguePanel(
      document,
      session,
      {
        turn: async (_char, _reply, _carrying, _facts, _showing, _fired, _said, _stay, onPartial) => {
          onPartial?.({ line: 'Streamed line.', mood: 'curious', gesture: 'nod' });
          return await new Promise<DialogueTurn>((resolve) => {
            finishOptions = resolve;
          });
        },
      },
      {
        left: () => {},
        spoke: (_char, preview) => spokeEvents.push(preview.line),
        turn: (_char, turn, alreadySpoke) => turnEvents.push({ line: turn.line, alreadySpoke }),
      },
    );
    const el = panel.element;
    session.dispatch({ type: 'begin', talk: 'busker' as CharacterId });

    await vi.waitFor(() => expect(el.querySelector('.dialogue-line')?.textContent).toBe('Streamed line.'));
    expect(spokeEvents).toEqual(['Streamed line.']);
    expect(el.querySelector('.dialogue-options-loading')?.textContent).toBe('…');
    expect(el.querySelectorAll('.dialogue-options button')).toHaveLength(0);

    finishOptions({
      line: 'Streamed line.',
      mood: 'curious',
      gesture: 'nod',
      options: [{ text: 'First.' }, { text: 'Second.' }, { text: 'Bye.', leave: true }],
      ended: false,
    });

    await vi.waitFor(() => expect(el.querySelectorAll('.dialogue-options button')).toHaveLength(3));
    expect(el.querySelector('.dialogue-options-loading')).toBeNull();
    expect(turnEvents).toEqual([{ line: 'Streamed line.', alreadySpoke: true }]);
  });
});
