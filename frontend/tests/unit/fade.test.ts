import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { Content, GameEvent, GameState } from '../../src/domain';
import type { Session } from '../../src/presentation/session';
import { createFade, STILL_FADE_MS } from '../../src/presentation/ui/fade';

// The view faded by a `fade` effect (presentation/ui/fade.ts; scenes spec, "Fading the view").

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

describe('the fade', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    document.body.replaceChildren();
  });

  it('shows over the view as it fades out, and clears once it has faded back in', () => {
    const { session, send } = fakeSession();
    const fade = createFade(document, session);
    document.body.append(fade);
    expect(fade.hidden).toBe(true);

    send({ type: 'faded', fade: 'out', colour: 'white', ms: 800 });
    expect(fade.hidden).toBe(false);
    expect(fade.dataset.colour).toBe('white');
    expect(fade.style.opacity).toBe('1');
    expect(fade.style.transitionDuration).toBe('800ms');

    send({ type: 'faded', fade: 'in', colour: 'white', ms: 500 });
    expect(fade.style.opacity).toBe('0');
    vi.advanceTimersByTime(499);
    expect(fade.hidden).toBe(false);
    vi.advanceTimersByTime(1);
    expect(fade.hidden).toBe(true);
  });

  it('stays up when it fades out again before it has cleared', () => {
    const { session, send } = fakeSession();
    const fade = createFade(document, session);
    send({ type: 'faded', fade: 'out', colour: 'black', ms: 300 });
    send({ type: 'faded', fade: 'in', colour: 'black', ms: 300 });
    send({ type: 'faded', fade: 'out', colour: 'black', ms: 300 });
    vi.advanceTimersByTime(1000);
    expect(fade.hidden).toBe(false);
    expect(fade.style.opacity).toBe('1');
  });

  it('is over at once when the cutscene skips it', () => {
    const { session, send } = fakeSession();
    const fade = createFade(document, session);
    send({ type: 'faded', fade: 'out', colour: 'black', ms: 800 });
    send({ type: 'skipped', hurried: true });
    expect(fade.style.transitionDuration).toBe('0ms');
    expect(fade.hidden).toBe(false);
    send({ type: 'faded', fade: 'in', colour: 'black', ms: 800 });
    send({ type: 'skipped', hurried: true });
    expect(fade.style.transitionDuration).toBe('0ms');
    expect(fade.hidden).toBe(true);
  });

  it('is a short cut with reduced motion asked for', () => {
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: query === '(prefers-reduced-motion: reduce)' }));
    const { session, send } = fakeSession();
    const fade = createFade(document, session);
    send({ type: 'faded', fade: 'out', colour: 'black', ms: 2000 });
    expect(fade.style.transitionDuration).toBe(`${STILL_FADE_MS}ms`);
    send({ type: 'faded', fade: 'in', colour: 'black', ms: 2000 });
    vi.advanceTimersByTime(STILL_FADE_MS);
    expect(fade.hidden).toBe(true);
  });
});
