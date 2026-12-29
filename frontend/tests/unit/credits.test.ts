import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Act, ActId, Content, GameEvent, GameState, GoalId } from '../../src/domain';
import type { Session } from '../../src/presentation/session';
import { completedFinalAct, createCreditsView, type CreditsView } from '../../src/presentation/ui/credits';
import { edited } from './fixtures/content';

/** Three acts that lead on, and two endings whose copy the game has by the act's id. */
const game = edited({
  acts: (file) => {
    const act = (id: string, name: string, goals: string[], next?: string[]) => ({
      id,
      name,
      goals: goals.map((goal) => ({ id: goal, name: goal })),
      ...(next && { next: next.map((to) => ({ act: to })) }),
    });
    file.acts = [
      act('1', 'Act 1', ['guitar', 'become-star'], ['2']),
      act('2', 'Act 2', ['act2-first', 'act2-last'], ['3']),
      act('3', 'Act 3', ['act3-first', 'act3-last'], ['4-band']),
      act('4-star', 'Act 4: The Star', ['star-headline']),
      act('4-band', 'Act 4: The Band', ['band-record']),
    ];
  },
});

function fakeSession(initial: { act: string; goals?: string[]; content?: Content }) {
  const listeners: ((event: GameEvent) => void)[] = [];
  const state = {
    act: initial.act,
    goals: [...(initial.goals ?? [])],
    addedGoals: [],
  } as unknown as GameState;

  const session: Session = {
    content: initial.content ?? game,
    state,
    dispatch: vi.fn(),
    subscribe: (listener) => {
      listeners.push(listener);
      return () => {
        const index = listeners.indexOf(listener);
        if (index >= 0) listeners.splice(index, 1);
      };
    },
    isPresent: () => true,
    isUnlocked: () => true,
  };

  const reach = (goal: string) => {
    if (!state.goals.includes(goal)) state.goals.push(goal);
    listeners.forEach((l) => l({ type: 'goalReached', goal }));
  };

  const unreach = (goal: string) => {
    const idx = state.goals.indexOf(goal);
    if (idx >= 0) state.goals.splice(idx, 1);
    listeners.forEach((l) => l({ type: 'goalUnreached', goal }));
  };

  const setAct = (act: string, goals: string[] = []) => {
    (state as { act: string; goals: string[] }).act = act;
    (state as { goals: string[] }).goals = [...goals];
    listeners.forEach((l) => l({ type: 'actStarted', act }));
  };

  return { session, state, reach, unreach, setAct };
}

describe('Act 4 finale & credits presentation', () => {
  const mounted: CreditsView[] = [];

  afterEach(() => {
    while (mounted.length > 0) mounted.pop()!.destroy();
    document.body.replaceChildren();
  });

  function mount(session: Session, onReturnToTitle?: () => void) {
    const view = createCreditsView(document, session, onReturnToTitle ? { onReturnToTitle } : {});
    document.body.append(view.element);
    mounted.push(view);
    return view;
  }

  it.each([
    ['Act 1', '1', ['guitar', 'become-star']],
    ['Act 2', '2', ['act2-first', 'act2-last']],
    ['Act 3', '3', ['act3-first', 'act3-last']],
  ])('does not open prematurely during %s even when all its top-level goals are reached', (_, act, goals) => {
    const { session, reach } = fakeSession({ act });
    const view = mount(session);
    for (const goal of goals) reach(goal);
    expect(completedFinalAct(session)).toBeNull();
    expect(view.open()).toBe(false);
    expect(view.element.hidden).toBe(true);
  });

  it('opens with The Star finale copy when Act 4: The Star final goal is reached', () => {
    const { session, reach } = fakeSession({ act: '4-star' });
    const trigger = document.createElement('button');
    trigger.textContent = 'Trigger';
    document.body.append(trigger);
    trigger.focus();

    const view = mount(session);
    expect(view.open()).toBe(false);

    reach('star-headline');

    expect(view.open()).toBe(true);
    expect(view.element.hidden).toBe(false);
    expect(view.element.getAttribute('role')).toBe('dialog');
    expect(view.element.getAttribute('aria-modal')).toBe('true');
    expect(view.element.dataset.ending).toBe('4-star');
    expect(view.element.querySelector('.credits-headline')?.textContent).toBe('HEADLINING PUNLAND');
    expect(view.element.querySelector('.credits-subtitle')?.textContent).toContain('The Three Crows');
    expect(view.element.textContent).toContain(game.protagonist.name);
    expect(document.activeElement).toBe(view.element.querySelector('[data-action="explore"]'));
  });

  it('opens with distinct The Band finale copy when Act 4: The Band final goal is reached', () => {
    const { session, reach } = fakeSession({ act: '4-band' });
    const view = mount(session);

    reach('band-record');

    expect(view.open()).toBe(true);
    expect(view.element.dataset.ending).toBe('4-band');
    expect(view.element.querySelector('.credits-headline')?.textContent).toBe('THE BOWL IS SOLD OUT');
    expect(view.element.querySelector('.credits-subtitle')?.textContent).toContain('band');
  });

  it('presents a generic finale for custom Annie games and waits until all final top-level goals are reached', () => {
    const customActs: Act[] = [
      {
        id: 'finale' as ActId,
        name: 'The Grand Encore',
        goals: [
          { id: 'tune-up' as GoalId, name: 'Tune up' },
          { id: 'take-bow' as GoalId, name: 'Take a bow' },
        ],
      },
    ];
    const customContent: Content = {
      ...game,
      protagonist: { ...game.protagonist, name: 'Jazzy Fox' },
      acts: customActs,
    };
    const { session, reach } = fakeSession({ act: 'finale', content: customContent });
    const view = mount(session);

    reach('tune-up');
    expect(view.open()).toBe(false);

    reach('take-bow');
    expect(view.open()).toBe(true);
    expect(view.element.dataset.ending).toBe('custom');
    expect(view.element.querySelector('.credits-headline')?.textContent).toBe('CURTAIN CALL');
    expect(view.element.querySelector('.credits-subtitle')?.textContent).toContain('The Grand Encore');
    expect(view.element.textContent).toContain('Jazzy Fox');
  });

  it('closes cleanly on Keep exploring, restores focus, and does not reopen on further events', () => {
    const { session, reach } = fakeSession({ act: '4-star' });
    const before = document.createElement('button');
    before.textContent = 'Stage';
    document.body.append(before);
    before.focus();

    const view = mount(session);
    reach('star-headline');
    expect(view.open()).toBe(true);

    view.element.querySelector<HTMLButtonElement>('[data-action="explore"]')!.click();
    expect(view.open()).toBe(false);
    expect(view.element.hidden).toBe(true);
    expect(document.activeElement).toBe(before);

    // Reaching again without unreaching must not re-open the dismissed overlay.
    reach('star-headline');
    expect(view.open()).toBe(false);
  });

  it('closes cleanly on Escape', () => {
    const { session, reach } = fakeSession({ act: '4-band' });
    const view = mount(session);
    reach('band-record');
    expect(view.open()).toBe(true);

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    expect(view.open()).toBe(false);
    expect(view.element.hidden).toBe(true);
  });

  it('invokes return-to-title action when Back to title is clicked', () => {
    const onReturnToTitle = vi.fn();
    const { session, reach } = fakeSession({ act: '4-star' });
    const view = mount(session, onReturnToTitle);
    reach('star-headline');

    view.element.querySelector<HTMLButtonElement>('[data-action="title"]')!.click();
    expect(onReturnToTitle).toHaveBeenCalledTimes(1);
  });

  it('can reopen if a final goal is unreached and reached again', () => {
    const { session, reach, unreach } = fakeSession({ act: '4-star' });
    const view = mount(session);

    reach('star-headline');
    expect(view.open()).toBe(true);
    view.close();
    expect(view.open()).toBe(false);

    unreach('star-headline');
    reach('star-headline');
    expect(view.open()).toBe(true);
  });
});
