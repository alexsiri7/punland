import { describe, expect, it } from 'vitest';
import { devStore } from '../../src/app/dev';
import { GameSession } from '../../src/app/session';
import { newGame } from '../../src/domain';
import { createDevTools } from '../../src/presentation/ui/dev';
import { apply } from '../../src/rules';
import { chatGame } from './fixtures/chats';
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

describe('dev mode: band and stats (rules)', () => {
  const game = chatGame();
  const playing = { ...newGame(game), act: '2' };
  const [id, character] = Object.entries(game.characters).find(([, c]) => (c.plays?.length ?? 0) > 0)!;
  const instrument = character.plays![0]!.instrument;

  it('puts a character in the band and takes them out, as joining and leaving would, and saves', () => {
    const joined = apply(game, playing, { type: 'devBand', character: id, instrument });
    expect(joined.state.band).toEqual([{ character: id, instrument }]);
    expect(joined.events).toContainEqual({ type: 'joinedBand', character: id, instrument });
    expect(joined.events).toContainEqual({ type: 'saved' });
    const left = apply(game, joined.state, { type: 'devBand', character: id, instrument: null });
    expect(left.state.band).toEqual([]);
    expect(left.events).toContainEqual({ type: 'leftBand', character: id });
    expect(apply(game, playing, { type: 'devBand', character: id, instrument: null }).events).toEqual([]);
    expect(apply(game, playing, { type: 'devBand', character: id, instrument: 'kazoo-of-nothing' }).events).toEqual([]);
  });

  it('sets a stat of its own, but not a sum of others or the band size', () => {
    const set = apply(game, playing, { type: 'devStat', stat: 'fame', value: 250 });
    expect(set.state.stats.fame).toBe(250);
    expect(set.events).toContainEqual({ type: 'statChanged', stat: 'fame', value: 250 });
    expect(set.events).toContainEqual({ type: 'saved' });
    expect(apply(game, playing, { type: 'devStat', stat: 'renown', value: 9 }).events).toEqual([]);
    expect(apply(game, playing, { type: 'devStat', stat: 'musicians', value: 9 }).events).toEqual([]);
    expect(apply(game, playing, { type: 'devStat', stat: 'nothing', value: 9 }).events).toEqual([]);
  });
});

describe('dev mode: places on the map and objectives (rules)', () => {
  const game = chatGame();
  const act = game.acts[0]!;
  const playing = { ...newGame(game), act: act.id };

  it('shows a place on the map by meeting its conditions, and hides it by unmeeting one', () => {
    const state = newGame(game);
    expect(state.flags['pub-marked']).toBeUndefined();
    const shown = apply(game, state, { type: 'devPlace', room: 'map', hotspot: 'pub', shown: true });
    expect(shown.state.flags['pub-marked']).toBe(true);
    expect(shown.events).toContainEqual({ type: 'saved' });
    const hidden = apply(game, shown.state, { type: 'devPlace', room: 'map', hotspot: 'pub', shown: false });
    expect(hidden.state.flags['pub-marked']).toBe(false);
    // A place always shown, or one already so, changes nothing.
    expect(apply(game, state, { type: 'devPlace', room: 'map', hotspot: 'station', shown: false }).events).toEqual([]);
    expect(apply(game, shown.state, { type: 'devPlace', room: 'map', hotspot: 'pub', shown: true }).events).toEqual([]);
  });

  it('reaches an objective as the game would, opening what it opens, and takes it back with those above it', () => {
    const reached = apply(game, playing, { type: 'devGoal', goal: 'meet-regulars', reached: true });
    expect(reached.state.goals).toContain('meet-regulars');
    expect(reached.events).toContainEqual({ type: 'goalReached', goal: 'meet-regulars' });
    expect(reached.state.addedGoals).toEqual(expect.arrayContaining(['win-bartender', 'win-busker']));
    const undone = apply(game, reached.state, { type: 'devGoal', goal: 'meet-regulars', reached: false });
    expect(undone.state.goals).not.toContain('meet-regulars');
    expect(undone.events).toEqual(expect.arrayContaining([{ type: 'goalUnreached', goal: 'meet-regulars' }, { type: 'saved' }]));
    // A goal of another act changes nothing.
    expect(apply(game, playing, { type: 'devGoal', goal: 'gig', reached: true }).events).toEqual([]);
  });

  it("lists the map's places and the act's objectives as a tree, ticked while shown or reached", () => {
    const session = new GameSession(game, playing, { save: async () => {} });
    const dev = createDevTools(document, session, { on: () => true, set: () => {} });
    const places = dev.column.querySelector<HTMLElement>('.dev-places')!;
    const names = [...places.querySelectorAll('label')].map((l) => l.textContent?.trim());
    expect(names).toEqual(expect.arrayContaining(['The pub', 'The market']));
    expect(names).not.toContain('Station');
    const pub = [...places.querySelectorAll('label')].find((l) => l.textContent?.includes('The pub'))!.querySelector('input')!;
    expect(pub.checked).toBe(false);
    pub.checked = true;
    pub.dispatchEvent(new Event('change'));
    expect(session.state.flags['pub-marked']).toBe(true);

    const goals = dev.column.querySelector<HTMLElement>('.dev-goals')!;
    expect(goals.querySelector('h3')!.textContent).toBe(`Objectives: ${act.name}`);
    const meet = [...goals.querySelectorAll('label')].find((l) => l.textContent?.includes('Meet the regulars'))!;
    expect(meet.closest('ul')!.parentElement!.closest('li')!.textContent).toContain('Get a slot (hidden)');
    const box = meet.querySelector('input')!;
    box.checked = true;
    box.dispatchEvent(new Event('change'));
    expect(session.state.goals).toContain('meet-regulars');
    const again = [...goals.querySelectorAll('label')].find((l) => l.textContent?.includes('Meet the regulars'))!;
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
    const items = dev.column.querySelector<HTMLElement>('.dev-items')!;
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
      ended: false,
      debug: { brief: 'You are a busker.', offered: ['tip'], settled: [], done: false, by_model: true },
    });
    const npc = dev.column.querySelector<HTMLElement>('.dev-npc')!;
    expect(npc.hidden).toBe(false);
    expect(npc.textContent).toContain('You are a busker.');
    expect(npc.textContent).toContain('tip');
  });

  it("shows the band's state: stats, each member's mood and clocks, and who left", () => {
    const game = chatGame();
    const state = {
      ...newGame(game),
      act: '2',
      week: 1,
      day: 5,
      bandName: 'The Whiskers',
      band: [{ character: 'busker', instrument: 'bass' }],
      stats: { ...newGame(game).stats, fame: 42 },
      stamps: { joined: { 'busker': { step: 0, day: 1 } }, left: { 'drummer': { step: 0, day: 4 } } },
    };
    const session = new GameSession(game, state, { save: async () => {} });
    const dev = createDevTools(document, session, { on: () => true, set: () => {} });
    const band = dev.column.querySelector<HTMLElement>('.dev-band')!;
    expect(band.hidden).toBe(false);
    expect(band.textContent).toContain('The Whiskers');
    expect(band.querySelector<HTMLInputElement>('input[aria-label="Fame"]')!.value).toBe('42');
    const busker = band.querySelector<HTMLElement>('.dev-band-members li')!;
    // Joined on day 1 and never talked to since: four days on, he is neglected.
    expect(busker.dataset.mood).toBe('unhappy');
    expect(busker.textContent).toContain('talked 4d ago');
    expect(busker.textContent).toContain('has been ignored too long');
    expect(band.querySelector('.dev-band-left')!.textContent).toContain('can rejoin in 1d');
  });

  it('edits a stat, and ticks band members in and out, on the instrument chosen', () => {
    const game = chatGame();
    const session = new GameSession(game, { ...newGame(game), act: '2' }, { save: async () => {} });
    const dev = createDevTools(document, session, { on: () => true, set: () => {} });
    const band = () => dev.column.querySelector<HTMLElement>('.dev-band')!;
    const fame = band().querySelector<HTMLInputElement>('input[aria-label="Fame"]')!;
    fame.value = '120';
    fame.dispatchEvent(new Event('change'));
    expect(session.state.stats.fame).toBe(120);
    const busker = [...band().querySelectorAll<HTMLLabelElement>('.dev-band-roster label')].find((l) =>
      l.textContent!.includes(game.characters['busker']!.name),
    )!;
    const box = busker.querySelector('input')!;
    expect(box.checked).toBe(false);
    box.checked = true;
    box.dispatchEvent(new Event('change'));
    expect(session.state.band.map((m) => m.character)).toEqual(['busker']);
    const again = [...band().querySelectorAll<HTMLLabelElement>('.dev-band-roster label')].find((l) =>
      l.textContent!.includes(game.characters['busker']!.name),
    )!.querySelector('input')!;
    expect(again.checked).toBe(true);
    again.checked = false;
    again.dispatchEvent(new Event('change'));
    expect(session.state.band).toEqual([]);
  });

  it('shows its tools in a column beside the game while on, takes added tools, and Hide turns it off', () => {
    const session = new GameSession(content, newGame(content), { save: async () => {} });
    const dev = createDevTools(document, session, store());
    expect(dev.column.hidden).toBe(true);
    dev.element.querySelector('button')!.click();
    expect(dev.column.hidden).toBe(false);
    const tool = document.createElement('button');
    tool.textContent = 'Report';
    dev.addTool(tool);
    expect(dev.column.querySelector('.dev-actions')!.lastElementChild).toBe(tool);
    dev.column.querySelector<HTMLButtonElement>('.dev-hide')!.click();
    expect(dev.column.hidden).toBe(true);
    expect(dev.element.querySelector('button')!.getAttribute('aria-pressed')).toBe('false');
  });

  const tabs = (dev: { column: HTMLElement }) => ({
    pick: (name: string) => [...dev.column.querySelectorAll<HTMLElement>('[role=tab]')].find((t) => t.textContent === name)!.click(),
    open: () => dev.column.querySelector('[role=tab][aria-selected=true]')!.textContent,
    panels: () => [...dev.column.querySelectorAll<HTMLElement>('[role=tabpanel]')].filter((p) => !p.hidden).map((p) => p.firstElementChild!.className),
  });

  it('shows one part at a time, by tabs, kept for the next visit, an added part in its own', () => {
    const session = new GameSession(content, newGame(content), { save: async () => {} });
    let kept: string | null = null;
    const store = { on: () => true, set: () => {}, tab: () => kept, setTab: (name: string) => (kept = name) };
    const make = () => {
      const dev = createDevTools(document, session, store);
      const lines = document.createElement('section');
      lines.className = 'dev-lines';
      dev.addSection(lines, 'Lines');
      return dev;
    };
    const dev = make();
    expect(tabs(dev).panels()).toEqual(['dev-items']);
    tabs(dev).pick('Band');
    expect(tabs(dev).panels()).toEqual(['dev-band']);
    tabs(dev).pick('Lines');
    expect(tabs(dev).panels()).toEqual(['dev-lines']);
    expect(tabs(make()).open()).toBe('Lines');
  });

  it('opens the chat tab as a conversation starts, and goes back once it is over', () => {
    const session = new GameSession(content, { ...newGame(content), talking: 'busker' }, { save: async () => {} });
    const dev = createDevTools(document, session, { on: () => true, set: () => {} });
    const turn = { line: 'Evening.', options: [], ended: false };
    tabs(dev).pick('Map');
    dev.turn('busker', turn);
    expect(tabs(dev).open()).toBe('Chat');
    session.dispatch({ type: 'leave' });
    dev.frame();
    expect(tabs(dev).open()).toBe('Map');
  });

  it('filters items and objectives by act: the one played, another, or all', () => {
    const game = chatGame();
    const session = new GameSession(game, { ...newGame(game), act: '1' }, { save: async () => {} });
    const dev = createDevTools(document, session, { on: () => true, set: () => {} });
    const pick = dev.column.querySelector<HTMLSelectElement>('.dev-filter select')!;
    const filter = (value: string) => {
      pick.value = value;
      pick.dispatchEvent(new Event('change'));
    };
    const items = () => [...dev.column.querySelectorAll('.dev-items label')].map((l) => l.textContent!.trim());
    expect(items()).toEqual(expect.arrayContaining(['Amp manual', 'Map', 'Guitar']));
    expect(items()).not.toContain('Pumpkin');
    filter('3');
    expect(items()).toEqual(expect.arrayContaining(['Pumpkin', 'Map', 'Guitar']));
    expect(items()).not.toContain('Amp manual');
    const goals = dev.column.querySelector('.dev-goals')!;
    expect(goals.querySelector('h3')!.textContent).toContain('Act 3');
    expect([...goals.querySelectorAll('input')].every((box) => box.disabled)).toBe(true);
    filter('all');
    expect(items()).toHaveLength(Object.keys(game.items).length);
    filter('now');
    expect(goals.querySelector('h3')!.textContent).toContain('Act 1');
    expect(goals.querySelector('input')!.disabled).toBe(false);
  });

  it('is there on the dev site and in local builds only', () => {
    expect(devStore(false)).toBeUndefined();
    expect(devStore(true, null)?.on()).toBe(false);
  });
});
