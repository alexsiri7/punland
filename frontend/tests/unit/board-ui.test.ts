import { afterEach, describe, expect, it } from 'vitest';
import type { Command, Content, GameEvent, GameState } from '../../src/domain';
import type { Session } from '../../src/presentation/session';
import { createBoardView } from '../../src/presentation/ui/board';

// A ranking's chart (presentation/ui/board.ts; progress spec, "Ranking boards"): the places as the
// rules gave them, the player's own line marked, Close and Escape asking the rules to close it.

function fakeSession() {
  const listeners: ((event: GameEvent) => void)[] = [];
  const dispatched: Command[] = [];
  const state = { room: 'street' } as GameState;
  const session: Session = {
    content: {} as Content,
    state,
    dispatch: (command) => {
      dispatched.push(command);
      if (command.type === 'closeBoard') {
        delete (state as { board?: unknown }).board;
        send({ type: 'boardClosed', ranking: 'charts' });
      }
      return [];
    },
    subscribe: (listener) => {
      listeners.push(listener);
      return () => {};
    },
    isPresent: () => true,
    isUnlocked: () => true,
  };
  const send = (event: GameEvent) => listeners.forEach((l) => l(event));
  const open = () => {
    state.board = {
      ranking: 'charts',
      name: 'Charts',
      places: [
        { place: 1, name: 'The Crows' },
        { place: 2, name: 'The Hum' },
        { place: 7, name: 'Paws', player: true },
      ],
      effects: [],
      hotspot: null,
    };
    send({ type: 'boardShown', ranking: 'charts' });
  };
  return { session, open, dispatched };
}

describe('the chart', () => {
  afterEach(() => document.body.replaceChildren());

  it('is hidden until a chart is shown, then lists its places with the player marked', () => {
    const { session, open } = fakeSession();
    const view = createBoardView(document, session);
    document.body.append(view.element);
    expect(view.open()).toBe(false);
    open();
    expect(view.open()).toBe(true);
    expect(view.element.getAttribute('role')).toBe('dialog');
    expect(view.element.querySelector('h2')?.textContent).toBe('Charts');
    const rows = [...view.element.querySelectorAll('li')].map((li) => li.textContent);
    expect(rows).toEqual(['1The Crows', '2The Hum', '7Paws']);
    expect(view.element.querySelector('[aria-current]')?.textContent).toBe('7Paws');
    expect(document.activeElement?.textContent).toBe('Close');
  });

  it('closes on Close and on Escape', () => {
    const { session, open, dispatched } = fakeSession();
    const view = createBoardView(document, session);
    document.body.append(view.element);
    open();
    view.element.querySelector<HTMLButtonElement>('.board-close')!.click();
    expect(dispatched).toEqual([{ type: 'closeBoard' }]);
    expect(view.open()).toBe(false);
    open();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    expect(dispatched).toHaveLength(2);
    expect(view.open()).toBe(false);
  });

  // Issue #606: `{band}` substitutes on the rendered board using the band name or fallback.
  it('substitutes {band} in rendered chart title and entry names', () => {
    const s1 = fakeSession();
    s1.session.state.board = {
      ranking: 'charts',
      name: 'Charts for {band}',
      places: [{ place: 1, name: '{band}', player: true }],
      effects: [],
      hotspot: null,
    };
    const v1 = createBoardView(document, s1.session);
    expect(v1.element.querySelector('h2')?.textContent).toBe('Charts for the band');
    expect(v1.element.querySelector('.board-name')?.textContent).toBe('the band');

    const s2 = fakeSession();
    s2.session.state.bandName = 'Purr Fighters';
    s2.session.state.board = {
      ranking: 'charts',
      name: 'Charts for {band}',
      places: [{ place: 1, name: '{band}', player: true }],
      effects: [],
      hotspot: null,
    };
    const v2 = createBoardView(document, s2.session);
    expect(v2.element.querySelector('h2')?.textContent).toBe('Charts for Purr Fighters');
    expect(v2.element.querySelector('.board-name')?.textContent).toBe('Purr Fighters');
  });
});
