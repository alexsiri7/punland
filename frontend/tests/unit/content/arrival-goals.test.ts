import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../../src/app/session';
import { loadContent } from '../../../src/content';
import { newGame } from '../../../src/domain';
import { createProgress, REACHED_MS } from '../../../src/presentation/ui/progress';
import { chooseNext, commandOf } from '../support/chat';
import { goalIn } from './files';

// The goals panel through the Arrival, on the real content: the Arrival reaches the "arrive" act's
// goal and leaves the cat in "star", finding out where musicians play, which the beet cop answers
// by naming The Three Crows ("crows-named"); only then comes "crows", finding the way there. Each
// goal is ticked in its act the moment it is reached, then fades, and the next act's goals take its place.

const content = loadContent();
const actName = (id: string) => content.acts.find((a) => a.id === id)!.name;
const [ARRIVE, STAR, CROWS] = [actName('arrive'), actName('star'), actName('crows')];
const [arrivePunland, askAround, reachCrows] = ['arrive-punland', 'ask-around', 'reach-crows'].map((id) => goalIn(content, id).name);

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
    expect(panel()).toEqual([ARRIVE, `[ ] ${arrivePunland}`]);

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
      if (ticked === null && now.includes(`[x] ${arrivePunland}`)) ticked = ms;
    }
    // Ticked, in its own act, the moment it was reached; gone REACHED_MS later.
    expect(seen).toContainEqual([ARRIVE, `[x] ${arrivePunland}`]);
    const arrived = seen.findIndex((s) => s.includes(`[x] ${arrivePunland}`));
    expect(seen[arrived + 1]).toEqual([STAR, `[ ] ${askAround}`]);
    expect(ticked).not.toBeNull();

    vi.advanceTimersByTime(REACHED_MS);
    // Off the coach, the cat still has to find out where musicians play: the cop is asked.
    expect(game.state.act).toBe('star');
    expect(game.state.chat).toBe('cop');
    expect(panel()).toEqual([STAR, `[ ] ${askAround}`]);
    expect(container.textContent).not.toContain(arrivePunland);

    // The cop names The Three Crows: that's found out, and the way there is next.
    game.dispatch(commandOf(chooseNext(content, 'crows-pub-up-the-road'), game.state));
    while (game.state.cue) game.dispatch({ type: 'tick', dtMs: 50 });
    expect(game.state.known).toContain('crows-named');
    vi.advanceTimersByTime(REACHED_MS);
    expect(game.state.act).toBe('crows');
    expect(panel()).toEqual([CROWS, `[ ] ${reachCrows}`]);
  });
});
