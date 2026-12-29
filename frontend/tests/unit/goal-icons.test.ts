// @vitest-environment jsdom
import { describe, expect, it } from 'vitest';
import { GameSession } from '../../src/app/session';
import { loadContent, validateContent } from '../../src/content';
import { type Goal, type GoalId, newGame } from '../../src/domain';
import { GOAL_ICON_PATHS, goalIconOf } from '../../src/presentation/ui/goalIcons';
import { createProgress } from '../../src/presentation/ui/progress';
import { files as fixtureFiles } from './fixtures/content';

describe('goal icon resolution', () => {
  it('prefers an explicit goal.icon over heuristic matching and falls back to flag for unknown text', () => {
    const overridden: Pick<Goal, 'id' | 'name' | 'icon'> = {
      id: 'fix-guitar' as GoalId,
      name: 'Fix the guitar',
      icon: 'star',
    };
    expect(goalIconOf(overridden)).toBe('star');

    const generic: Pick<Goal, 'id' | 'name'> = {
      id: 'mystery-task' as GoalId,
      name: 'Do the thing',
    };
    expect(goalIconOf(generic)).toBe('flag');
  });
});

describe('goal.icon content validation', () => {
  it('accepts valid icon values, allows omitting icon, and rejects unknown icon values', () => {
    const valid = structuredClone(fixtureFiles);
    valid['content/acts.json'].acts[0].goals[0].icon = 'guitar';
    expect(validateContent(valid)).toEqual([]);
    const loaded = loadContent(valid);
    expect(loaded.acts[0]!.goals[0]!.icon).toBe('guitar');
    expect(loaded.acts[0]!.goals[1]!.icon).toBeUndefined();

    const invalid = structuredClone(fixtureFiles);
    invalid['content/acts.json'].acts[0].goals[0].icon = 'rocket';
    const issues = validateContent(invalid);
    expect(issues).toEqual([
      expect.objectContaining({
        file: 'content/acts.json',
        field: 'acts[0].goals[0].icon',
      }),
    ]);
  });
});

describe('goal.note content validation and rendering', () => {
  it('accepts non-empty note strings, allows omitting note, and rejects empty or non-string notes', () => {
    const valid = structuredClone(fixtureFiles);
    valid['content/acts.json'].acts[0].goals[0].note = 'get someone into the band?';
    expect(validateContent(valid)).toEqual([]);
    const loaded = loadContent(valid);
    expect(loaded.acts[0]!.goals[0]!.note).toBe('get someone into the band?');
    expect(loaded.acts[0]!.goals[1]!.note).toBeUndefined();

    const empty = structuredClone(fixtureFiles);
    empty['content/acts.json'].acts[0].goals[0].note = '   ';
    expect(validateContent(empty)).toEqual([
      expect.objectContaining({
        file: 'content/acts.json',
        field: 'acts[0].goals[0].note',
      }),
    ]);

    const nonString = structuredClone(fixtureFiles);
    nonString['content/acts.json'].acts[0].goals[0].note = 42;
    expect(validateContent(nonString)).toEqual([
      expect.objectContaining({
        file: 'content/acts.json',
        field: 'acts[0].goals[0].note',
      }),
    ]);
  });

  it('renders Paws handwritten note underneath the goal label while keeping the header crisp', () => {
    const copy = structuredClone(fixtureFiles);
    copy['content/acts.json'].acts[0].goals[0].note = 'get someone into the band?';
    copy['content/acts.json'].acts[0].goals[0].description = 'Maybe it means recruiting a musician.';
    const content = loadContent(copy);
    const game = new GameSession(content, newGame(content), { save: async () => {} });
    const progress = createProgress(document, game);

    // Collapsed header stays crisp (title only, no note crammed in).
    expect(progress.goals.querySelector('.goals-now')!.textContent).toBe('Fix the guitar');

    const rows = [...progress.goals.querySelectorAll('[aria-label="Goals"] > li')];
    expect(rows[0]!.querySelector('label')!.textContent).toBe(' Fix the guitar');
    const noteEl = rows[0]!.querySelector<HTMLElement>('.goal-note');
    expect(noteEl).not.toBeNull();
    expect(noteEl!.tagName).toBe('SPAN');
    expect(noteEl!.textContent).toBe('get someone into the band?');
    // Goals without a note do not render a .goal-note element.
    expect(rows[1]!.querySelector('.goal-note')).toBeNull();
    // Description still renders alongside the note.
    expect(rows[0]!.querySelector('.goals-about')!.textContent).toBe('Maybe it means recruiting a musician.');
  });
});

describe('goals panel icon rendering', () => {
  it('renders accessible SVG icons for goals, the collapsed header, reached goals, and Ask around questions', () => {
    const copy = structuredClone(fixtureFiles);
    copy['content/acts.json'].acts[0].goals[0].description = 'Get the guitar playable again.';
    copy['content/knowledge.json'] = {
      questions: [{ id: 'where-mayor', text: 'Where do I find the Mayor?', opensWhen: [{ has: 'guitar' }] }],
      knowledge: [],
    };
    const content = loadContent(copy);
    const game = new GameSession(
      content,
      { ...newGame(content), room: 'pub', inventory: { carried: ['guitar'], pickedUp: ['guitar'] } },
      { save: async () => {} },
    );
    const progress = createProgress(document, game);

    // Header icon matches the active goal ("Fix the guitar" -> guitar).
    const headerIcon = progress.goals.querySelector<SVGSVGElement>('.goals-toggle .goals-flag')!;
    expect(headerIcon.getAttribute('aria-hidden')).toBe('true');
    expect(headerIcon.dataset.icon).toBe('guitar');
    expect(headerIcon.querySelector('path')?.getAttribute('d')).toBe(GOAL_ICON_PATHS.guitar);

    // Goal rows render accessible SVG icons beside checkboxes without altering textContent.
    const rows = [...progress.goals.querySelectorAll('[aria-label="Goals"] > li')];
    expect(rows).toHaveLength(2);
    const [firstIcon, secondIcon] = rows.map((li) => li.querySelector<SVGSVGElement>('svg.goals-icon')!);
    expect(firstIcon!.getAttribute('aria-hidden')).toBe('true');
    expect(firstIcon!.dataset.icon).toBe('guitar');
    expect(secondIcon!.dataset.icon).toBe('gear');
    expect(rows[0]!.querySelector('label')!.textContent).toBe(' Fix the guitar');

    // Open "Ask around" questions render the "ask" icon while preserving textContent.
    const askRow = progress.goals.querySelector('[aria-label="Ask around"] li')!;
    const askIcon = askRow.querySelector<SVGSVGElement>('svg.goals-icon')!;
    expect(askIcon.getAttribute('aria-hidden')).toBe('true');
    expect(askIcon.dataset.icon).toBe('ask');
    expect(askRow.textContent).toBe('Ask around: Where do I find the Mayor?');

    // Reaching the first goal keeps its checked checkbox + icon and updates the header icon to the next goal.
    game.dispatch({ type: 'devGoal', goal: 'guitar', reached: true });
    const reachedRow = progress.goals.querySelector('[aria-label="Goals"] > li.goals-reached')!;
    expect(reachedRow.querySelector<HTMLInputElement>('input')!.checked).toBe(true);
    expect(reachedRow.querySelector<SVGSVGElement>('svg.goals-icon')!.dataset.icon).toBe('guitar');
    expect(headerIcon.dataset.icon).toBe('gear');
    expect(headerIcon.querySelector('path')?.getAttribute('d')).toBe(GOAL_ICON_PATHS.gear);
  });
});
