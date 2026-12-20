import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { Content, GameEvent, GameState } from '../../src/domain';
import type { Session } from '../../src/presentation/session';
import { CAPTION_EASE_MS, createCaption } from '../../src/presentation/ui/caption';

// A title card shown by a `caption` effect (presentation/ui/caption.ts; scenes spec, "A title card").

function fakeSession() {
  const listeners: ((event: GameEvent) => void)[] = [];
  const session: Session = {
    content: {} as Content,
    state: {} as GameState,
    dispatch: () => [],
    subscribe: (listener) => {
      listeners.push(listener);
      return () => {};
    },
    isPresent: () => true,
    isUnlocked: () => true,
  };
  const send = (event: GameEvent) => listeners.forEach((l) => l(event));
  return { session, send };
}

describe('the title card', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    document.body.replaceChildren();
  });

  it('shows its text, and is gone by the time the effects after it run', () => {
    const { session, send } = fakeSession();
    const card = createCaption(document, session);
    document.body.append(card);
    expect(card.hidden).toBe(true);

    send({ type: 'captioned', text: 'Three months later.', ms: 2500 });
    expect(card.hidden).toBe(false);
    expect(card.textContent).toBe('Three months later.');
    expect(card.style.opacity).toBe('1');
    expect(card.style.transitionDuration).toBe(`${CAPTION_EASE_MS}ms`);

    vi.advanceTimersByTime(2500 - CAPTION_EASE_MS);
    expect(card.style.opacity).toBe('0');
    expect(card.hidden).toBe(false);
    vi.advanceTimersByTime(CAPTION_EASE_MS);
    expect(card.hidden).toBe(true);
  });

  it('is gone at once when the cutscene skips it', () => {
    const { session, send } = fakeSession();
    const card = createCaption(document, session);
    send({ type: 'captioned', text: 'Three months later.', ms: 2500 });
    send({ type: 'skipped', hurried: true });
    expect(card.hidden).toBe(true);
    expect(card.textContent).toBe('');
  });

  it('reads dark over a fade to white, and light over a fade to black', () => {
    const { session, send } = fakeSession();
    const card = createCaption(document, session);
    send({ type: 'faded', fade: 'out', colour: 'white', ms: 300 });
    expect(card.dataset.over).toBe('white');
    send({ type: 'faded', fade: 'in', colour: 'white', ms: 300 });
    send({ type: 'faded', fade: 'out', colour: 'black', ms: 300 });
    expect(card.dataset.over).toBe('black');
  });

  it('cuts in and out with reduced motion asked for', () => {
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: query.includes('reduce'), media: query }));
    const { session, send } = fakeSession();
    const card = createCaption(document, session);
    send({ type: 'captioned', text: 'Later.', ms: 1000 });
    expect(card.style.transitionDuration).toBe('0ms');
  });
});
