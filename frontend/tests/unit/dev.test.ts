import { describe, expect, it } from 'vitest';
import { devStore } from '../../src/app/dev';
import { GameSession } from '../../src/app/session';
import { newGame } from '../../src/domain';
import { createDevTools } from '../../src/presentation/ui/dev';
import { apply } from '../../src/rules';
import { content } from './fixtures/content';

// Scenes spec, "Dev mode": on the dev site and in local builds, a Dev button shows every item
// with a checkbox to carry it or not, and the state of the character being talked to.

describe('dev mode (rules)', () => {
  it('carries an item, or puts it away, as the dev panel says, and saves', () => {
    const state = newGame(content);
    const added = apply(content, state, { type: 'devItem', item: 'flyer', carried: true });
    expect(added.state.inventory.carried).toContain('flyer');
    expect(added.events).toEqual([{ type: 'itemAdded', item: 'flyer' }, { type: 'saved' }]);
    const removed = apply(content, added.state, { type: 'devItem', item: 'flyer', carried: false });
    expect(removed.state.inventory.carried).not.toContain('flyer');
    expect(removed.events).toContainEqual({ type: 'itemRemoved', item: 'flyer' });
  });

  it('takes no item the game does not have, and changes nothing already so', () => {
    const state = newGame(content);
    expect(apply(content, state, { type: 'devItem', item: 'nothing', carried: true }).events).toEqual([]);
    expect(apply(content, state, { type: 'devItem', item: 'flyer', carried: false }).events).toEqual([]);
  });
});

describe('dev mode (ui)', () => {
  const store = () => {
    let on = false;
    return { on: () => on, set: (v: boolean) => (on = v) };
  };

  it('is off at first; on, it lists every item, ticked while carried, and ticking one carries it', () => {
    const session = new GameSession(content, newGame(content), { save: async () => {} });
    const dev = createDevTools(document, session, store());
    const toggle = dev.element.querySelector('button')!;
    const items = dev.element.querySelector<HTMLElement>('.dev-items')!;
    expect(items.hidden).toBe(true);
    toggle.click();
    expect(toggle.getAttribute('aria-pressed')).toBe('true');
    expect(items.hidden).toBe(false);
    const boxes = [...items.querySelectorAll<HTMLInputElement>('input[type=checkbox]')];
    expect(boxes).toHaveLength(Object.keys(content.items).length);
    const flyer = [...items.querySelectorAll('label')].find((l) => l.textContent?.includes('Flyer'))!.querySelector('input')!;
    expect(flyer.checked).toBe(session.state.inventory.carried.includes('flyer'));
    flyer.checked = !flyer.checked;
    flyer.dispatchEvent(new Event('change'));
    expect(session.state.inventory.carried.includes('flyer')).toBe(flyer.checked);
  });

  it('shows the state the backend sent for the character being talked to', () => {
    const session = new GameSession(content, { ...newGame(content), talking: 'busker' }, { save: async () => {} });
    const dev = createDevTools(document, session, { on: () => true, set: () => {} });
    dev.turn('busker', {
      line: 'Evening.',
      options: [],
      goal_reached: false,
      ended: false,
      debug: { brief: 'You are a busker.', goal_open: true, goal_reached: false, attempts: 2, reaching: 0, conceding: false, offered: ['tip'], settled: [], done: false, by_model: true },
    });
    const npc = dev.element.querySelector<HTMLElement>('.dev-npc')!;
    expect(npc.hidden).toBe(false);
    expect(npc.textContent).toContain('You are a busker.');
    expect(npc.textContent).toContain('tip');
  });

  it('is there on the dev site and in local builds only', () => {
    expect(devStore(false)).toBeUndefined();
    expect(devStore(true, null)?.on()).toBe(false);
  });
});
