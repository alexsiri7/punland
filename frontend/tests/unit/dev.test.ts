import { describe, expect, it } from 'vitest';
import { devStore } from '../../src/app/dev';
import { GameSession } from '../../src/app/session';
import { newGame } from '../../src/domain';
import { createDevTools } from '../../src/presentation/ui/dev';
import { loadContent } from '../../src/content';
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

describe('dev mode: places on the map and objectives (rules)', () => {
  const game = loadContent();
  const act = game.acts[3]!;
  const playing = { ...newGame(game), act: act.id };

  it('shows a place on the map by meeting its conditions, and hides it by unmeeting one', () => {
    const state = newGame(game);
    expect(state.flags['crows-marked']).toBeUndefined();
    const shown = apply(game, state, { type: 'devPlace', room: 'map', hotspot: 'pub', shown: true });
    expect(shown.state.flags['crows-marked']).toBe(true);
    expect(shown.events).toContainEqual({ type: 'saved' });
    const hidden = apply(game, shown.state, { type: 'devPlace', room: 'map', hotspot: 'pub', shown: false });
    expect(hidden.state.flags['crows-marked']).toBe(false);
    // A place always shown, or one already so, changes nothing.
    expect(apply(game, state, { type: 'devPlace', room: 'map', hotspot: 'coach-station', shown: false }).events).toEqual([]);
    expect(apply(game, shown.state, { type: 'devPlace', room: 'map', hotspot: 'pub', shown: true }).events).toEqual([]);
  });

  it('reaches an objective as the game would, opening what it opens, and takes it back with those above it', () => {
    const reached = apply(game, playing, { type: 'devGoal', goal: 'meet-crows', reached: true });
    expect(reached.state.goals).toContain('meet-crows');
    expect(reached.events).toContainEqual({ type: 'goalReached', goal: 'meet-crows' });
    expect(reached.state.addedGoals).toEqual(expect.arrayContaining(['convince-sheryl', 'convince-edgar', 'convince-russell']));
    const undone = apply(game, reached.state, { type: 'devGoal', goal: 'meet-crows', reached: false });
    expect(undone.state.goals).not.toContain('meet-crows');
    expect(undone.events).toEqual(expect.arrayContaining([{ type: 'goalUnreached', goal: 'meet-crows' }, { type: 'saved' }]));
    // A goal of another act changes nothing.
    expect(apply(game, playing, { type: 'devGoal', goal: 'arrive-punland', reached: true }).events).toEqual([]);
  });

  it("lists the map's places and the act's objectives as a tree, ticked while shown or reached", () => {
    const session = new GameSession(game, playing, { save: async () => {} });
    const dev = createDevTools(document, session, { on: () => true, set: () => {} });
    const places = dev.element.querySelector<HTMLElement>('.dev-places')!;
    const names = [...places.querySelectorAll('label')].map((l) => l.textContent?.trim());
    expect(names).toEqual(['The Three Crows', 'High Street', "Mayor's office"]);
    const pub = [...places.querySelectorAll('label')].find((l) => l.textContent?.includes('Three Crows'))!.querySelector('input')!;
    expect(pub.checked).toBe(false);
    pub.checked = true;
    pub.dispatchEvent(new Event('change'));
    expect(session.state.flags['crows-marked']).toBe(true);

    const goals = dev.element.querySelector<HTMLElement>('.dev-goals')!;
    expect(goals.querySelector('h3')!.textContent).toBe(`Objectives: ${act.name}`);
    const meet = [...goals.querySelectorAll('label')].find((l) => l.textContent?.includes('Talk to the Three Crows'))!;
    expect(meet.closest('ul')!.parentElement!.closest('li')!.textContent).toContain('Get a slot to play (hidden)');
    const box = meet.querySelector('input')!;
    box.checked = true;
    box.dispatchEvent(new Event('change'));
    expect(session.state.goals).toContain('meet-crows');
    const again = [...goals.querySelectorAll('label')].find((l) => l.textContent?.includes('Talk to the Three Crows'))!;
    expect(again.querySelector('input')!.checked).toBe(true);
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
