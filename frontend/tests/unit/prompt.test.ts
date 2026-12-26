import { describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../src/app/session';
import { loadContent, validateContent } from '../../src/content';
import { type Content, type GameState, isTownClockPaused, newGame } from '../../src/domain';
import { storedLines } from '../../src/app/storedLines';
import { createPromptView } from '../../src/presentation/ui/prompt';
import { createLineQueue, createSpeech } from '../../src/presentation/ui/speech';
import { apply, type Command, type GameEvent } from '../../src/rules';
import { files } from './fixtures/content';

// A `prompt` (schema 1.73): a question put to the player, such as the photo booth camera's
// "Should we do a photo shoot?". A button per option whose conditions hold; the option picked
// runs its effects, then the effects after the prompt run.

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const cloneFiles = (): Record<string, any> => structuredClone(files);

const PROMPT = {
  prompt: 'Should we do a photo shoot?',
  options: [
    { text: 'Only with a flag', when: [{ flag: 'never' }], effects: [{ say: 'Never.' }] },
    { text: 'Yes!', effects: [{ set: 'shot', to: true }, { say: 'Click.' }] },
    { text: 'Not now', effects: [] },
  ],
};

/** The fixture game, the pub's bar asking when looked at. */
function promptContent(prompt: Record<string, unknown> = PROMPT): Record<string, unknown> {
  const copy = cloneFiles();
  copy['content/rooms/pub.json'].hotspots[1].interactions[0] = {
    verb: 'look',
    effects: [{ say: 'Before.' }, prompt, { say: 'After.' }],
  };
  return copy;
}

function run(content: Content, start: GameState, ...commands: Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  let state = start;
  for (const command of commands) {
    const step = apply(content, state, command);
    state = step.state;
    events.push(...step.events);
  }
  return { state, events };
}

/** The prompt opened by looking at the bar. */
function opened() {
  const content = loadContent(promptContent());
  const start: GameState = { ...newGame(content), room: 'pub' };
  return { content, ...run(content, start, { type: 'activate', hotspot: 'bar' }, { type: 'tick', dtMs: 10000 }, { type: 'skip' }) };
}

const said = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'said' ? [e.line] : []));

describe('a prompt in content', () => {
  it('is accepted with a question and options', () => {
    expect(validateContent(promptContent())).toEqual([]);
  });

  it('refuses no options, an unknown key, and a prompt inside a prompt', () => {
    const messages = (prompt: Record<string, unknown>) => validateContent(promptContent(prompt)).map((p) => `${p.field} ${p.message}`);
    expect(messages({ prompt: 'Well?', options: [] }).some((m) => m.includes('at least one option'))).toBe(true);
    expect(messages({ ...PROMPT, extra: 1 }).some((m) => m.includes('not part of a prompt'))).toBe(true);
    const nested = { prompt: 'Well?', options: [{ text: 'Again', effects: [PROMPT] }] };
    expect(messages(nested).some((m) => m.includes('another prompt'))).toBe(true);
  });
});

describe('a prompt in play', () => {
  it('opens after the lines before it with the options that hold, and holds the rest and the input', () => {
    const { content, state, events } = opened();
    expect(said(events)).toEqual(['Before.']);
    expect(events).toContainEqual({ type: 'prompted', text: 'Should we do a photo shoot?', options: ['Yes!', 'Not now'] });
    expect(isTownClockPaused(state)).toBe(true);
    expect(run(content, state, { type: 'activate', hotspot: 'door' }).state).toBe(state);
  });

  it("runs the option picked, then the effects after it", () => {
    const { content, state } = opened();
    const yes = run(content, state, { type: 'answer', option: 0 }, { type: 'skip' }, { type: 'skip' });
    expect(yes.events).toContainEqual({ type: 'answered', option: 0 });
    expect(yes.state.prompting).toBeUndefined();
    expect(yes.state.flags.shot).toBe(true);
    expect(said(yes.events)).toEqual(['Click.', 'After.']);
    const no = run(content, state, { type: 'answer', option: 1 }, { type: 'skip' });
    expect(no.state.flags.shot).toBeUndefined();
    expect(said(no.events)).toEqual(['After.']);
  });

  it('ignores an option it does not offer, and is skipped when none holds', () => {
    const { content, state } = opened();
    expect(run(content, state, { type: 'answer', option: 5 }).state).toBe(state);
    const none = loadContent(promptContent({ prompt: 'Well?', options: [{ text: 'No', when: [{ flag: 'never' }], effects: [] }] }));
    const out = run(none, { ...newGame(none), room: 'pub' }, { type: 'activate', hotspot: 'bar' }, { type: 'tick', dtMs: 10000 }, { type: 'skip' });
    expect(out.events.some((e) => e.type === 'prompted')).toBe(false);
    expect(said(out.events)).toEqual(['Before.', 'After.']);
  });
});

describe('a line that stays', () => {
  it('is up until it is hushed, however long, and the next is said at once', () => {
    vi.useFakeTimers();
    try {
      const shown: (string | null)[] = [];
      const lines = createLineQueue((line) => shown.push(line?.text ?? null));
      lines.say('I can get out.', 'player', false, true);
      vi.advanceTimersByTime(60_000);
      expect(shown).toEqual(['I can get out.']);
      lines.hush();
      lines.say('After.', 'player');
      expect(shown).toEqual(['I can get out.', null, 'After.']);
    } finally {
      vi.useRealTimers();
    }
  });
});

describe('the prompt card', () => {
  it('shows the question with a button per option; a click answers, Escape picks the last', () => {
    const { content, state } = opened();
    const session = new GameSession(content, state, { save: async () => {} });
    const view = createPromptView(document, session);
    document.body.append(view.element);
    expect(view.open()).toBe(true);
    expect(view.element.getAttribute('role')).toBe('dialog');
    expect(view.element.querySelector('h2')?.textContent).toBe('Should we do a photo shoot?');
    const buttons = [...view.element.querySelectorAll('.prompt-actions button')].map((b) => b.textContent);
    expect(buttons).toEqual(['Yes!', 'Not now']);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    expect(session.state.prompting).toBeUndefined();
    expect(view.open()).toBe(false);
    expect(session.state.flags.shot).toBeUndefined();
    view.element.remove();
  });

  /** A one-option prompt in the pub, with the card and the speech line mounted. */
  function spokenPrompt() {
    const content = loadContent(promptContent({ prompt: 'I can get out.', options: [{ text: 'Climb out', effects: [{ set: 'shot', to: true }] }] }));
    const session = new GameSession(content, { ...newGame(content), room: 'pub' }, { save: async () => {} });
    const renderer = { anchor: () => ({ x: 640, y: 320 }), frame: () => () => {}, hotspotBounds: () => null };
    const speech = createSpeech(document, session, renderer as never);
    const view = createPromptView(document, session);
    document.body.replaceChildren(speech.element, view.element);
    const events: GameEvent[] = [];
    session.subscribe((event) => events.push(event));
    const open = () => {
      session.dispatch({ type: 'activate', hotspot: 'bar' });
      session.dispatch({ type: 'tick', dtMs: 10000 });
      session.dispatch({ type: 'skip' });
    };
    return { session, speech, view, events, open, anywhere: view.element.querySelector<HTMLButtonElement>('.prompt-anywhere')! };
  }

  it('with one option only is said by the cat, with no card, until a click anywhere', () => {
    vi.useFakeTimers();
    try {
      const { session, speech, view, events, open, anywhere } = spokenPrompt();
      speech.shown();
      open();
      expect(session.state.prompting?.spoken).toBe(true);
      // Said like any line, so dev mode's log has it too.
      expect(said(events)).toEqual(['Before.', 'I can get out.']);
      expect(view.element.querySelector<HTMLElement>('.prompt-sheet')?.hidden).toBe(true);
      // Long after an ordinary line would be gone, it is still up.
      vi.advanceTimersByTime(60_000);
      expect(speech.element.hidden).toBe(false);
      expect(speech.element.textContent).toBe('I can get out.');
      // Nor does "." end it, for anything that follows lines.
      expect(session.dispatch({ type: 'skip' })).toEqual([]);
      // Dev mode finds it among the stored lines, so its log offers Edit.
      expect(storedLines(session.content).find('I can get out.')).toBe('I can get out.');
      // The whole view is the button, focused, so Enter presses it too.
      expect(anywhere.getAttribute('aria-label')).toBe('Climb out');
      expect(document.activeElement).toBe(anywhere);
      anywhere.click();
      expect(session.state.flags.shot).toBe(true);
      expect(view.open()).toBe(false);
      expect(speech.element.textContent).toBe('After.');
      // The line is over for everything that follows lines, before the next one is said.
      expect(events.slice(-20).map((e) => e.type).filter((t) => t === 'hushed' || t === 'answered' || t === 'said').slice(-3)).toEqual(['hushed', 'answered', 'said']);
    } finally {
      vi.useRealTimers();
      document.body.replaceChildren();
    }
  });

  it('shows a one-option line once the room is drawn, when Skip got to it before that', () => {
    const { speech, open } = spokenPrompt();
    open();
    expect(speech.element.hidden).toBe(true);
    speech.shown();
    expect(speech.element.hidden).toBe(false);
    expect(speech.element.textContent).toBe('I can get out.');
    document.body.replaceChildren();
  });

  it('still asks on a card when only one of several options holds', () => {
    const content = loadContent(
      promptContent({ prompt: 'Well?', options: [{ text: 'Never', when: [{ flag: 'never' }], effects: [] }, { text: 'Not now', effects: [] }] }),
    );
    const out = run(content, { ...newGame(content), room: 'pub' }, { type: 'activate', hotspot: 'bar' }, { type: 'tick', dtMs: 10000 }, { type: 'skip' });
    expect(out.state.prompting?.options.map((o) => o.text)).toEqual(['Not now']);
    expect(out.state.prompting?.spoken).toBeUndefined();
    expect(said(out.events)).toEqual(['Before.']);
  });
});
