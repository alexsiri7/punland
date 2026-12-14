import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../src/app/session';
import { thinking } from '../../src/app/think';
import { goalToWorkOn, newGame, THINK_AFTER_MS, THINK_MAX_MS, thoughtOf } from '../../src/domain';
import { apply } from '../../src/rules';
import { AUTO_FOLD_MS, createProgress } from '../../src/presentation/ui/progress';
import { content, edited } from './fixtures/content';

// Progress spec: "Thinking of what to do next", "The goals panel folds by itself" and "What a goal
// is about" (schema 1.88).

const described = edited({
  acts: (file) => {
    file.acts[0].goals[0].description = 'It is one string short.';
  },
});

describe('the cat thinking of what to do next', () => {
  it('thinks of the goal the folded header shows, the thoughts taken in turn', () => {
    const state = newGame(content);
    expect(goalToWorkOn(content.acts[0]!, state)?.id).toBe('guitar');
    expect(thoughtOf(content, state, 0)).toBe('I should fix the guitar.');
    expect(thoughtOf(content, state, 1)).toBe('Right. What was next? Oh yes: fix the guitar.');
    expect(thoughtOf(content, state, 2)).toBe('Hmm. I still need to fix the guitar.');
    expect(thoughtOf(content, state, 3)).toBe('I should fix the guitar.');
    expect(thoughtOf(content, { ...state, goals: ['guitar'] }, 0)).toBe('I should get a job.');
    // No goal to work on: no thought.
    expect(thoughtOf(content, { ...state, goals: ['guitar', 'job'] }, 0)).toBeUndefined();
  });

  it('says it over his head as a thought, and only while nothing else goes on', () => {
    const state = newGame(content);
    const { events } = apply(content, state, { type: 'think', n: 0 });
    expect(events).toEqual([{ type: 'said', line: 'I should fix the guitar.', by: 'player', thought: true }]);
    // Scenario: Busy. In a chat, he thinks nothing.
    expect(apply(content, { ...state, talking: 'bartender' }, { type: 'think', n: 0 }).events).toEqual([]);
    expect(apply(content, { ...state, cue: { ms: 100, effects: [], hotspot: null } }, { type: 'think', n: 0 }).events).toEqual([]);
  });

  describe('left standing about', () => {
    beforeEach(() => vi.useFakeTimers());
    afterEach(() => vi.useRealTimers());

    it('thinks after a while, each thought waiting twice as long, and input starts the wait over', () => {
      const game = new GameSession(content, newGame(content), { save: async () => {} });
      const thoughts: string[] = [];
      game.subscribe((event) => {
        if (event.type === 'said' && event.thought) thoughts.push(event.line);
      });
      const think = thinking(game, () => false);
      const play = (ms: number) => {
        for (let t = 0; t < ms; t += 100) think.frame(100);
      };
      play(THINK_AFTER_MS - 100);
      expect(thoughts).toEqual([]);
      play(100);
      expect(thoughts).toEqual(['I should fix the guitar.']);
      play(THINK_AFTER_MS * 2 - 100);
      expect(thoughts).toHaveLength(1);
      play(100);
      expect(thoughts).toHaveLength(2);
      play(THINK_MAX_MS);
      expect(thoughts).toHaveLength(3);
      // The player does something: back to the first wait, and the first thought.
      think.input();
      play(THINK_AFTER_MS);
      expect(thoughts.at(-1)).toBe('I should fix the guitar.');
      expect(thoughts).toHaveLength(4);
    });

    it('does not count while a line is up', () => {
      const game = new GameSession(content, newGame(content), { save: async () => {} });
      let said = 0;
      game.subscribe((event) => {
        if (event.type === 'said') said += 1;
      });
      const think = thinking(game, () => true);
      for (let t = 0; t < THINK_AFTER_MS * 2; t += 100) think.frame(100);
      expect(said).toBe(0);
    });
  });
});

describe('the goals panel', () => {
  let container: HTMLElement;
  beforeEach(() => {
    vi.useFakeTimers();
    localStorage.clear();
    container = document.createElement('div');
    document.body.append(container);
  });
  afterEach(() => {
    container.remove();
    vi.useRealTimers();
  });

  const make = (given = content) => {
    const game = new GameSession(given, newGame(given), { save: async () => {} });
    const progress = createProgress(document, game);
    container.replaceChildren(progress.goals);
    const header = container.querySelector<HTMLButtonElement>('.goals-toggle')!;
    const open = () => header.getAttribute('aria-expanded') === 'true';
    return { game, progress, header, open };
  };

  it('folds by itself once left alone, but not while the pointer is on it', () => {
    const { game, progress, header, open } = make();
    // Scenario: Left open. Open with a mouse at first, then folded by itself.
    expect(open()).toBe(true);
    vi.advanceTimersByTime(AUTO_FOLD_MS - 1);
    expect(open()).toBe(true);
    vi.advanceTimersByTime(1);
    expect(open()).toBe(false);
    // Folding by itself is not the player's choice: the next game opens it again.
    expect(make().open()).toBe(true);
    container.replaceChildren(progress.goals);

    // Scenario: Read with the pointer on it.
    header.click();
    expect(open()).toBe(true);
    progress.goals.dispatchEvent(new Event('pointerenter'));
    vi.advanceTimersByTime(AUTO_FOLD_MS * 3);
    expect(open()).toBe(true);
    progress.goals.dispatchEvent(new Event('pointerleave'));
    vi.advanceTimersByTime(AUTO_FOLD_MS);
    expect(open()).toBe(false);

    // A goal reached while open starts the wait over.
    header.click();
    vi.advanceTimersByTime(AUTO_FOLD_MS - 1000);
    game.dispatch({ type: 'devGoal', goal: 'job', reached: true });
    vi.advanceTimersByTime(AUTO_FOLD_MS - 1);
    expect(open()).toBe(true);
    vi.advanceTimersByTime(1);
    expect(open()).toBe(false);
  });

  it("shows what a goal is about under its name, and a click keeps it open", () => {
    const { header } = make(described);
    expect(header.getAttribute('aria-expanded')).toBe('true');
    const about = container.querySelector<HTMLElement>('.goals-about')!;
    expect(about.textContent).toBe('It is one string short.');
    const label = about.previousElementSibling!.querySelector<HTMLElement>('.goals-name')!;
    expect(label.textContent).toBe('Fix the guitar');
    expect(label.getAttribute('role')).toBe('button');
    expect(label.getAttribute('aria-describedby')).toBe(about.id);
    // Only the goal with a description has one.
    expect(container.querySelectorAll('.goals-about')).toHaveLength(1);
    // Scenario: Tapping a goal.
    label.click();
    expect(container.querySelector('.goals-about-open .goals-about')?.textContent).toBe('It is one string short.');
    container.querySelector<HTMLElement>('.goals-described .goals-name')!.click();
    expect(container.querySelector('.goals-about-open')).toBeNull();
  });

  it('reads a description from the acts file', () => {
    expect(described.acts[0]!.goals[0]!.description).toBe('It is one string short.');
  });
});
