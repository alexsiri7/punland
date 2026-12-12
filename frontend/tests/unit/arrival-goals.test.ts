import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../src/app/session';
import { loadContent } from '../../src/content';
import { newGame } from '../../src/domain';
import { createProgress, REACHED_MS } from '../../src/presentation/ui/progress';

// The goals panel through the Arrival, on the real content: the Arrival reaches the one-goal acts'
// goals in turn ("arrive" → "star" → "crows"), each act giving way to the next at once. Each goal
// is ticked in its act the moment it is reached, then fades, and the next act's goals take its place.

const content = loadContent();

describe('the goals panel through the Arrival', () => {
  let container: HTMLElement;
  beforeEach(() => {
    vi.useFakeTimers();
    container = document.createElement('div');
    document.body.append(container);
  });
  afterEach(() => {
    container.remove();
    vi.useRealTimers();
  });

  const panel = () => [
    container.querySelector('.goals-act')?.textContent,
    ...[...container.querySelectorAll<HTMLInputElement>('[aria-label="Goals"] input')].map(
      (box) => `${box.checked ? '[x]' : '[ ]'}${box.closest('label')!.textContent}`,
    ),
  ];

  it('ticks arriving in Punland the moment the cat gets off the bus, then moves on to the next act', () => {
    const game = new GameSession(content, newGame(content), { save: async () => {} });
    const progress = createProgress(document, game);
    container.append(progress.goals);
    expect(panel()).toEqual(['Arrive in Punland', '[ ] Arrive in Punland']);

    game.dispatch({ type: 'begin' });
    const seen: string[][] = [];
    let ticked: number | null = null;
    let ms = 0;
    while (game.state.cue || game.state.walk) {
      game.dispatch({ type: 'tick', dtMs: 50 });
      vi.advanceTimersByTime(50);
      ms += 50;
      const now = panel() as string[];
      if (JSON.stringify(now) !== JSON.stringify(seen.at(-1))) seen.push(now);
      if (ticked === null && now.includes('[x] Arrive in Punland')) ticked = ms;
    }
    // Ticked, in its own act, the moment it was reached; gone REACHED_MS later.
    expect(seen).toContainEqual(['Arrive in Punland', '[x] Arrive in Punland']);
    const arrived = seen.findIndex((s) => s.includes('[x] Arrive in Punland'));
    expect(seen[arrived + 1]).toEqual(['Become a star', '[ ] Find out where musicians play']);
    expect(ticked).not.toBeNull();

    vi.advanceTimersByTime(REACHED_MS);
    expect(game.state.act).toBe('crows');
    expect(panel()).toEqual(['Become a star', '[ ] Find where the musicians play']);
    expect(container.textContent).not.toContain('Arrive in Punland');
  });
});
