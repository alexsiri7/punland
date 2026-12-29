import { describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../src/app/session';
import { type CharacterId, type DialogueTurn, type HotspotId, newGame, type RoomId } from '../../src/domain';
import { createDialoguePanel } from '../../src/presentation/ui/dialogue';
import { content } from './fixtures/content';
import { loadContent } from '../../src/content';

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

  it('shows three-dots thinking, streams NPC line char-by-char, and shows answers loading indicator', async () => {
    const session = new GameSession(content, newGame(content), { save: async () => {} });
    let emitPartial!: (preview: { line: string; mood?: 'curious'; gesture?: 'nod'; streaming?: boolean }) => void;
    let finishTurn!: (turn: DialogueTurn) => void;
    let calls = 0;
    const spokeEvents: string[] = [];
    const turnEvents: { line: string; alreadySpoke: boolean | undefined }[] = [];
    const panel = createDialoguePanel(
      document,
      session,
      {
        turn: async (_char, _reply, _carrying, _facts, _showing, _fired, _said, _stay, onPartial) => {
          calls += 1;
          if (calls === 1) {
            return {
              line: '',
              options: [{ text: 'Evening!' }, { text: 'Any news?' }, { text: 'Bye.', leave: true }],
              ended: false,
            };
          }
          emitPartial = (p) => onPartial?.(p);
          return await new Promise<DialogueTurn>((resolve) => {
            finishTurn = resolve;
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
    await vi.waitFor(() => expect(el.querySelectorAll('.dialogue-options button')).toHaveLength(3));

    // Send a reply: NPC bubble shows three bouncing dots and options show loading indicator.
    el.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
    const lineEl = el.querySelector<HTMLElement>('.dialogue-line')!;
    expect(lineEl.classList.contains('thinking')).toBe(true);
    expect(lineEl.querySelectorAll('.dialogue-thinking-dot')).toHaveLength(3);
    expect(el.querySelector('.dialogue-options-loading')).not.toBeNull();
    expect(el.querySelectorAll('.dialogue-options button')).toHaveLength(0);

    // First streaming delta replaces thinking dots and begins char-by-char reveal.
    emitPartial({ line: 'Streamed ', streaming: true });
    expect(lineEl.classList.contains('thinking')).toBe(false);
    expect(lineEl.classList.contains('streaming')).toBe(true);
    expect(lineEl.textContent).toBe('S');
    expect(spokeEvents).toEqual([]);

    // Final event: line arrives with mood & gesture, firing spoke once and finishing reveal.
    emitPartial({ line: 'Streamed line.', mood: 'curious', gesture: 'nod' });
    expect(spokeEvents).toEqual(['Streamed line.']);
    // Clicking the streaming line finishes the char-by-char reveal immediately.
    lineEl.click();
    expect(lineEl.textContent).toBe('Streamed line.');
    expect(lineEl.classList.contains('streaming')).toBe(false);
    expect(el.querySelector('.dialogue-options-loading')).not.toBeNull();

    // Cat Brain finishes with options; does not double-speak.
    finishTurn({
      line: 'Streamed line.',
      mood: 'curious',
      gesture: 'nod',
      options: [{ text: 'First.' }, { text: 'Second.' }, { text: 'Bye.', leave: true }],
      ended: false,
    });

    await vi.waitFor(() => expect(el.querySelectorAll('.dialogue-options button')).toHaveLength(3));
    expect(el.querySelector('.dialogue-options-loading')).toBeNull();
    expect(lineEl.textContent).toBe('Streamed line.');
    expect(turnEvents.at(-1)).toEqual({ line: 'Streamed line.', alreadySpoke: true });
  });
});

// Alex's playtest 2026-12-14: after a streamed AI line, every line of a scripted talk in the drawer
// turned into that first line as it went into the log.
describe('lines said in the drawer after a streamed line', () => {
  it('log as themselves, not as the streamed line', async () => {
    const session = new GameSession(content, newGame(content), { save: async () => {} });
    let calls = 0;
    const panel = createDialoguePanel(
      document,
      session,
      {
        turn: async (_char, _reply, _carrying, _facts, _showing, _fired, _said, _stay, onPartial) => {
          calls += 1;
          if (calls === 1) return { line: '', options: [{ text: 'Hello.' }, { text: 'Bye.', leave: true }], ended: false };
          onPartial?.({ line: 'First line.' });
          return { line: 'First line.', options: [{ text: 'Go on.' }, { text: 'Bye.', leave: true }], ended: false };
        },
      },
      { left: () => {} },
    );
    const el = panel.element;
    const logged = () => [...el.querySelectorAll('.dialogue-log li')].map((li) => li.textContent);
    session.dispatch({ type: 'begin', talk: 'busker' as CharacterId });
    await vi.waitFor(() => expect(el.querySelectorAll('.dialogue-options button')).toHaveLength(2));
    el.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
    await vi.waitFor(() => expect(el.querySelector('.dialogue-options button')?.textContent).toContain('Go on.'));
    el.querySelector<HTMLElement>('.dialogue-line')!.click();
    expect(el.querySelector('.dialogue-line')?.textContent).toBe('First line.');

    // A scripted talk's lines, as the session says them while the drawer is up.
    const listeners = (session as unknown as { listeners: Set<(event: unknown) => void> }).listeners;
    const say = (line: string, by: string) => {
      for (const listener of listeners) listener({ type: 'said', line, by });
    };
    say('Second line.', 'busker');
    say('Mine.', 'player');
    say('Third line.', 'busker');
    say('Fourth line.', 'busker');
    expect(logged()).toEqual(['Hello.', 'First line.', 'Second line.', 'Mine.', 'Third line.']);
    expect(el.querySelector('.dialogue-line')?.textContent).toBe('Fourth line.');
  });
});

// Dev-site report 2026-12-29: the beet cop's "I'll move along." had no leave mark, and the drawer stayed up.
const shipped = loadContent();

describe("a written chat's reply that ends it", () => {
  const opened = () => {
    const session = new GameSession(shipped, { ...newGame(shipped), act: 'crows', room: 'coach-station' as RoomId, flags: { arrived: true, coach: 'gone' } }, { save: async () => {} });
    // As on the dev site, which keeps an exchange that is over up, to edit.
    const panel = createDialoguePanel(document, session, { turn: async () => null as never }, { left: () => {}, editChat: async () => undefined, canEditChat: () => true } as never);
    const settle = async (until: () => boolean) => {
      for (let i = 0; i < 2000 && !until(); i++) session.dispatch({ type: 'tick', dtMs: 50 });
      await Promise.resolve();
    };
    const buttons = () => [...panel.element.querySelectorAll<HTMLButtonElement>('.dialogue-options button')];
    return { session, el: panel.element, settle, buttons };
  };

  it('is marked to leave, and closes the drawer once the cat has said it', async () => {
    const { session, el, settle, buttons } = opened();
    session.dispatch({ type: 'activate', hotspot: 'cop' as HotspotId });
    await settle(() => buttons().length > 0);
    const marked = buttons().filter((b) => b.querySelector('.dialogue-mark')?.textContent === '(Leave)');
    expect(marked).toHaveLength(1);
    expect(marked[0]).toBe(buttons().at(-1));
    marked[0]!.click();
    expect(el.hidden).toBe(false);
    await settle(() => session.state.cue === null && session.state.chat === undefined);
    expect(el.hidden).toBe(true);
  });
});
