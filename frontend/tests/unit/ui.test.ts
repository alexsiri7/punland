import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../src/app/session';
import { type Content, type DialogueTurn, type GameState, newGame, type Rect, speechMs } from '../../src/domain';
import type { ScenePoint } from '../../src/presentation/renderer';
import { type DialogueBackend, mountUi } from '../../src/presentation/ui';
import { FALLBACK_NOTES, OFFERS_NOTE, OVER_NOTE } from '../../src/presentation/ui/dialogue';
import { createProgress, GOALS_OPEN_KEY, NEWS_MS, PEEK_MS, REACHED_MS } from '../../src/presentation/ui/progress';
import { CALLOUT_MS } from '../../src/presentation/ui/callout';
import { OFF_SCREEN } from '../../src/presentation/ui/speech';
import { loadContent } from '../../src/content';
import { bounds, content, edited, editedRoom, files } from './fixtures/content';
import { readBytes } from './support/files';

// The DOM UI (presentation/ui, docs/ARCHITECTURE.md section 5): the UI bar, the speech line and
// the room's controls and the dialogue panel, driven by the session and by hover.

describe('the DOM UI', () => {
  let container: HTMLElement;
  let hovered: string[];
  let asked: { character: string; reply: string | null; carrying: readonly string[]; showing?: string; fired?: string; stay?: true }[];
  let answers: ((turn: DialogueTurn | null) => void)[];
  const dialogue: DialogueBackend = {
    turn: (character, reply, carrying, _facts, showing, fired, _said, stay) => {
      asked.push({
        character,
        reply,
        carrying,
        ...(showing !== undefined && { showing }),
        ...(fired !== undefined && { fired }),
        ...(stay === true && { stay: true as const }),
      });
      return new Promise((resolve) => answers.push(resolve));
    },
  };

  beforeEach(() => {
    vi.useFakeTimers();
    localStorage.clear();
    container = document.createElement('div');
    document.body.append(container);
    hovered = [];
    asked = [];
    answers = [];
  });

  afterEach(() => {
    container.remove();
    vi.useRealTimers();
  });

  /** `head` is the player's head, and `anchors` the heads of the characters by hotspot. */
  function mount({
    given = content,
    head = { x: 560, y: 300 },
    state = newGame(given),
    picksHotspots = false,
    anchors = {},
    boundsOf,
    thumbnail,
  }: {
    given?: Content;
    head?: ScenePoint;
    state?: GameState;
    picksHotspots?: boolean;
    anchors?: Record<string, ScenePoint>;
    boundsOf?: (id: string) => Rect | null;
    thumbnail?: (model: string, size: number) => Promise<string | null>;
  } = {}) {
    const game = new GameSession(given, state, { save: async () => {} });
    const canvas = document.createElement('canvas');
    const frames: Array<(dtMs: number) => void> = [];
    const renderer = {
      picksHotspots,
      canvas: () => canvas,
      onResize: () => () => {},
      frame: (callback: (dtMs: number) => void) => {
        frames.push(callback);
        return () => {};
      },
      hotspotBounds: boundsOf ?? ((id: string) => bounds[given.rooms[game.state.room]!.model]?.[id] ?? null),
      anchor: (who: string) => (who === 'player' ? head : (anchors[who] ?? null)),
      panned: () => false,
      ...(thumbnail ? { thumbnail } : {}),
    };
    const ui = mountUi(container, game, renderer, { hover: (name) => hovered.push(name), left: () => {} }, dialogue);
    ui.shown();
    const text = (selector: string) => container.querySelector(selector)?.textContent;
    const button = (group: string, name: string) =>
      container.querySelector<HTMLButtonElement>(`[aria-label="${group}"] button[aria-label="${name}"]`)!;
    const frame = () => frames.forEach((callback) => callback(16));
    return { game, ui, text, button, frame };
  }

  it("shows the room's label, place and hint in the UI bar", () => {
    const { text } = mount();
    expect(text('.ui-bar-label')).toBe('STREET');
    expect(text('.ui-bar-action')).toBe('OutsideThe pub');
    expect(text('.ui-bar-hint')).toBe('Try the door.');
  });

  it('puts the hovered hotspot on the action line and reports it for the mirror', () => {
    const { text, button } = mount();
    button('Hotspots', 'Sign').dispatchEvent(new Event('pointerenter'));
    expect([text('.ui-bar-verb'), text('.ui-bar-name')]).toEqual(['Look at', 'Sign']);
    button('Hotspots', 'Sign').dispatchEvent(new Event('pointerleave'));
    expect([text('.ui-bar-verb'), text('.ui-bar-name')]).toEqual(['Outside', 'The pub']);
    expect(hovered).toEqual(['Sign', '']);
  });

  it("shows the career stats and the act's goals, and follows them as they change", () => {
    const withJob = edited({
      characters: (file) => {
        file.characters[0].triggers = [
          {
            id: 'job',
            condition: 'asks for a job',
            when: [{ act: 'one' }, { not: { goal: 'job' } }],
            onFire: [{ effects: [{ changeStat: 'fame', by: 10 }, { reachGoal: 'job' }] }],
          },
        ];
      },
    });
    const game = new GameSession(withJob, { ...newGame(withJob), room: 'pub', talking: 'bartender' }, { save: async () => {} });
    const progress = createProgress(document, game);
    container.append(progress.goals, progress.stats);
    const stats = () =>
      [...container.querySelectorAll('[aria-label="Career stats"] li')].map((entry) => entry.textContent);
    const goals = () =>
      [...container.querySelectorAll<HTMLInputElement>('[aria-label="Goals"] input')].map(
        (box) => `${box.checked ? '[x]' : '[ ]'}${box.closest('label')!.textContent}`,
      );
    expect(stats()).toEqual(['Fame 0', 'Skill 1']);
    expect(container.querySelector('.goals-act')?.textContent).toBe('Act One');
    expect(goals()).toEqual(['[ ] Fix the guitar', '[ ] Get a job']);

    game.dispatch({ type: 'trigger', character: 'bartender', trigger: 'job' });
    game.dispatch({ type: 'leave' });
    expect(stats()).toEqual(['Fame 10', 'Skill 1']);
    // A reached goal is ticked for a moment, then gone.
    expect(goals()).toEqual(['[ ] Fix the guitar', '[x] Get a job']);
    vi.advanceTimersByTime(REACHED_MS);
    expect(goals()).toEqual(['[ ] Fix the guitar']);

    game.dispatch({ type: 'select', item: 'guitar' });
    game.dispatch({ type: 'activate', hotspot: 'busker' });
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
    expect(stats()).toEqual(['Fame 10', 'Skill 1']);
    // The goal that ended Act One is ticked in it for a moment, then Act Two's goals take its place.
    expect(container.querySelector('.goals-act')?.textContent).toBe('Act One');
    expect(goals()).toEqual(['[x] Fix the guitar']);
    vi.advanceTimersByTime(REACHED_MS);
    expect(container.querySelector('.goals-act')?.textContent).toBe('Act Two');
    expect(goals()).toEqual(['[ ] Play a gig']);
  });

  it('folds the goals panel into its header, keeps the choice, and opens it for a moment for a goal reached', () => {
    const make = () => {
      const game = new GameSession(content, { ...newGame(content), room: 'pub' }, { save: async () => {} });
      const progress = createProgress(document, game);
      container.replaceChildren(progress.goals);
      const header = container.querySelector<HTMLButtonElement>('.goals-toggle')!;
      const open = () => [header.getAttribute('aria-expanded'), container.querySelector<HTMLElement>('.goals-body')!.hidden];
      return { game, header, open };
    };
    // With a mouse, open by default; the header names the goal to work on and how many are left.
    let { game, header, open } = make();
    expect(open()).toEqual(['true', false]);
    expect(header.getAttribute('aria-label')).toBe('Goals, 2 to go: Fix the guitar');
    expect(container.querySelector('.goals-count')?.textContent).toBe('2');
    header.click();
    expect(open()).toEqual(['false', true]);
    expect(localStorage.getItem(GOALS_OPEN_KEY)).toBe('folded');

    // Kept for the next game.
    ({ game, header, open } = make());
    expect(open()).toEqual(['false', true]);
    // A goal reached while folded: open for a moment, ticked, then folded again, and that isn't kept.
    game.dispatch({ type: 'devGoal', goal: 'job', reached: true });
    expect(open()).toEqual(['true', false]);
    expect(container.querySelector('.goals-reached input')).not.toBeNull();
    expect(header.getAttribute('aria-label')).toBe('Goals, 1 to go: Fix the guitar');
    vi.advanceTimersByTime(PEEK_MS - 1);
    expect(open()).toEqual(['true', false]);
    vi.advanceTimersByTime(1);
    expect(open()).toEqual(['false', true]);
    expect(localStorage.getItem(GOALS_OPEN_KEY)).toBe('folded');

    // The header pressed while it peeks is the player's choice: folded, and kept.
    ({ game, header, open } = make());
    game.dispatch({ type: 'devGoal', goal: 'job', reached: true });
    header.click();
    expect(open()).toEqual(['false', true]);
    header.click();
    expect(open()).toEqual(['true', false]);
    vi.advanceTimersByTime(PEEK_MS);
    expect(open()).toEqual(['true', false]);
    expect(localStorage.getItem(GOALS_OPEN_KEY)).toBe('open');
  });

  it('opens the inventory from the bag, and closes it from the bag, outside it, Escape or picking an item', () => {
    const { game, button } = mount({
      state: { ...newGame(content), inventory: { carried: ['guitar', 'flyer'], pickedUp: [] } },
    });
    const bag = container.querySelector<HTMLButtonElement>('.inventory-bag')!;
    const panel = container.querySelector<HTMLElement>('.inventory-panel')!;
    const backdrop = container.querySelector<HTMLElement>('.inventory-backdrop')!;
    expect(bag.getAttribute('aria-label')).toBe('Inventory, 2 items');
    expect([panel.hidden, bag.getAttribute('aria-expanded')]).toEqual([true, 'false']);
    bag.click();
    expect([panel.hidden, backdrop.hidden, bag.getAttribute('aria-expanded')]).toEqual([false, false, 'true']);
    expect(document.activeElement).toBe(button('Inventory', 'Guitar'));
    bag.click();
    expect(panel.hidden).toBe(true);
    bag.click();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    expect(panel.hidden).toBe(true);
    bag.click();
    backdrop.click();
    expect([panel.hidden, backdrop.hidden]).toEqual([true, true]);

    // An item picked is held: the panel closes and the chip by the bag puts it away.
    bag.click();
    button('Inventory', 'Guitar').click();
    expect([game.state.selected, panel.hidden]).toEqual(['guitar', true]);
    const held = container.querySelector<HTMLElement>('.inventory-held')!;
    expect([held.hidden, held.textContent]).toEqual([false, 'Use Guitar on…']);
    container.querySelector<HTMLButtonElement>('[aria-label="Put away Guitar"]')!.click();
    expect([game.state.selected, held.hidden]).toEqual([null, true]);
  });

  it('shows 3D thumbnails in the panel and held chip, resolves item.model, and falls back to SVG', async () => {
    const given = edited({
      items: (file) => {
        file.items.flyer.model = 'object/custom-flyer';
      },
    });
    const requests: Array<{ model: string; size: number }> = [];
    const urls: Record<string, string | null> = {
      'object/guitar': 'data:image/png;base64,GUITAR3D',
      'object/custom-flyer': 'data:image/png;base64,FLYER3D',
      'object/string': null,
    };
    const thumbnail = vi.fn(async (model: string, size: number) => {
      requests.push({ model, size });
      return urls[model] ?? null;
    });
    const { button } = mount({
      given,
      state: { ...newGame(given), inventory: { carried: ['guitar', 'flyer', 'string'], pickedUp: [] } },
      thumbnail,
    });

    // Starts immediately on the SVG icons before the async 3D renders resolve.
    const guitarImg = button('Inventory', 'Guitar').querySelector('img')!;
    const flyerImg = button('Inventory', 'Flyer').querySelector('img')!;
    const stringImg = button('Inventory', 'String').querySelector('img')!;
    expect(guitarImg.getAttribute('src')).toBe('items/guitar.svg');
    expect(guitarImg.classList.contains('inventory-thumb-3d')).toBe(false);
    expect(requests.map((r) => r.model)).toEqual(['object/guitar', 'object/custom-flyer', 'object/string']);

    await Promise.resolve();
    expect(guitarImg.getAttribute('src')).toBe('data:image/png;base64,GUITAR3D');
    expect(guitarImg.classList.contains('inventory-thumb-3d')).toBe(true);
    expect(flyerImg.getAttribute('src')).toBe('data:image/png;base64,FLYER3D');
    expect(flyerImg.classList.contains('inventory-thumb-3d')).toBe(true);
    // Missing 3D model keeps the SVG icon cleanly without the 3D class.
    expect(stringImg.getAttribute('src')).toBe('items/string.svg');
    expect(stringImg.classList.contains('inventory-thumb-3d')).toBe(false);

    // Selecting an item reuses the same cached 3D thumbnail in the held chip synchronously.
    button('Inventory', 'Guitar').click();
    const heldImg = container.querySelector<HTMLImageElement>('.inventory-held img')!;
    expect(heldImg.getAttribute('src')).toBe('data:image/png;base64,GUITAR3D');
    expect(heldImg.classList.contains('inventory-thumb-3d')).toBe(true);
    expect(thumbnail).toHaveBeenCalledTimes(3);
  });

  it('ignores stale thumbnail callbacks after the inventory re-renders', async () => {
    const pending = new Map<string, (url: string | null) => void>();
    const thumbnail = (model: string) =>
      new Promise<string | null>((resolve) => {
        pending.set(model, resolve);
      });
    const { game } = mount({
      state: { ...newGame(content), inventory: { carried: ['guitar', 'flyer'], pickedUp: [] }, selected: 'guitar' },
      thumbnail,
    });
    const heldImg = container.querySelector<HTMLImageElement>('.inventory-held img')!;
    expect(heldImg.getAttribute('src')).toBe('items/guitar.svg');

    // Switch the held item to flyer before guitar's thumbnail resolves.
    const resolveGuitar = pending.get('object/guitar')!;
    game.dispatch({ type: 'select', item: 'flyer' });
    const resolveFlyer = pending.get('object/flyer')!;

    resolveGuitar('data:image/png;base64,GUITAR_LATE');
    await Promise.resolve();
    // The stale guitar callback must not overwrite the held chip now showing flyer.
    expect(heldImg.getAttribute('src')).toBe('items/flyer.svg');
    expect(heldImg.classList.contains('inventory-thumb-3d')).toBe(false);

    resolveFlyer('data:image/png;base64,FLYER_FRESH');
    await Promise.resolve();
    expect(heldImg.getAttribute('src')).toBe('data:image/png;base64,FLYER_FRESH');
    expect(heldImg.classList.contains('inventory-thumb-3d')).toBe(true);
  });

  it('shows what the player got and what came onto the map as ticked news under the goals, and marks the map new', async () => {
    // The flyer opens the street, a map of sorts: the echo on it shows once the open mic is gathered.
    const given = edited({
      items: (file) => {
        file.items.flyer.onUse = [{ effects: [{ goTo: 'street' }] }];
      },
    });
    const { game } = mount({ given });
    const notes = () => [...container.querySelectorAll('[aria-label="Just now"] li')].map((li) => li.textContent?.trim());
    const bag = container.querySelector<HTMLElement>('.inventory-bag')!;
    expect(notes()).toEqual([]);
    game.dispatch({ type: 'activate', hotspot: 'flyer' });
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
    await Promise.resolve();
    expect(notes()).toEqual(['Got: Flyer', 'New on the map: Echo']);
    expect(container.querySelector('[aria-label="Just now"] input')).toHaveProperty('checked', true);
    expect(bag.classList.contains('inventory-new')).toBe(true);
    expect(container.querySelector('.inventory-map')!.classList.contains('inventory-new')).toBe(true);
    bag.click();
    expect(container.querySelector('.inventory-items [aria-label="Flyer"]')!.classList.contains('inventory-fresh')).toBe(true);
    bag.click();
    expect(container.querySelector('.inventory-items [aria-label="Flyer"]')!.classList.contains('inventory-fresh')).toBe(false);
    vi.advanceTimersByTime(REACHED_MS);
    expect(notes()).toEqual([]);
  });

  it('keeps at most a few lines of news, and the same news once', () => {
    const game = new GameSession(content, { ...newGame(content), room: 'pub' }, { save: async () => {} });
    const progress = createProgress(document, game);
    container.append(progress.goals);
    const notes = () => [...container.querySelectorAll('[aria-label="Just now"] li')].map((li) => li.textContent?.trim());
    for (const text of ['Got: A', 'Got: B', 'Got: A', 'Got: C', 'Got: D']) progress.note(text);
    expect(notes()).toEqual(['Got: A', 'Got: C', 'Got: D']);
  });

  it('calls out the button an announce names, which flashes, one call-out at a time', () => {
    const given = edited({
      'rooms/street': (room) => {
        const sign = room.hotspots.find((h: { id: string }) => h.id === 'sign');
        sign.interactions[0].effects.push({ announce: 'Now you can dream!', at: 'dream' });
      },
    });
    const { game } = mount({ given });
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
    vi.advanceTimersByTime(0);
    const callout = container.querySelector<HTMLElement>('.callout')!;
    const dream = container.querySelector<HTMLElement>('.worlds button[data-world="dream"]')!;
    expect([callout.hidden, callout.textContent]).toEqual([false, 'Now you can dream!']);
    expect(dream.classList.contains('callout-flash')).toBe(true);
    vi.advanceTimersByTime(CALLOUT_MS);
    expect([callout.hidden, dream.classList.contains('callout-flash')]).toEqual([true, false]);
  });

  it('shows the shown goals as a tree in data order that folds a reached parent, and announces goals added and reached', () => {
    const tree = edited({
      acts: (file) =>
        file.acts[0].goals.push({
          id: 'star',
          name: 'Become a star',
          hidden: true,
          goals: [
            {
              id: 'crows',
              name: 'Win the crows',
              hidden: true,
              goals: [
                { id: 'crow-1', name: 'The first crow', hidden: true },
                { id: 'crow-2', name: 'The second crow', hidden: true },
              ],
            },
            { id: 'stage', name: 'Find the stage' },
          ],
        }),
      characters: (file) =>
        (file.characters[0].triggers = [
          { id: 'step-1', condition: 'step 1', onFire: [{ effects: [{ addGoal: 'crow-2' }, { addGoal: 'crow-1' }] }] },
          { id: 'step-2', condition: 'step 2', onFire: [{ effects: [{ reachGoal: 'crow-1' }] }] },
          { id: 'step-3', condition: 'step 3', onFire: [{ effects: [{ reachGoal: 'crow-2' }] }] },
        ]),
    });
    const game = new GameSession(tree, { ...newGame(tree), room: 'pub', talking: 'bartender' }, { save: async () => {} });
    const progress = createProgress(document, game);
    container.append(progress.goals, progress.news);
    const talked = (trigger: string) => game.dispatch({ type: 'trigger', character: 'bartender', trigger });
    const goals = () =>
      [...container.querySelectorAll<HTMLInputElement>('[aria-label="Goals"] input')].map((box) => {
        const depth = [...container.querySelectorAll('.goals-list')].filter((list) => list.contains(box)).length;
        const dim = box.closest('li')!.classList.contains('goals-reached') ? ' (dim)' : '';
        return `${'  '.repeat(depth - 1)}${box.checked ? '[x]' : '[ ]'}${box.closest('label')!.textContent}${dim}`;
      });
    const news = () => [...progress.news.children].map((toast) => toast.textContent);
    expect(progress.news.getAttribute('role')).toBe('status');
    expect(goals()).toEqual(['[ ] Fix the guitar', '[ ] Get a job']);

    talked('step-1');
    expect(goals()).toEqual([
      '[ ] Fix the guitar',
      '[ ] Get a job',
      '[ ] Become a star',
      '  [ ] Win the crows',
      '    [ ] The first crow',
      '    [ ] The second crow',
      '  [ ] Find the stage',
    ]);
    expect(news()).toEqual(['New objective: The second crow', 'New objective: The first crow']);

    talked('step-2');
    expect(goals()).toContain('    [x] The first crow (dim)');
    expect(news()).toContain('Objective complete: The first crow');
    vi.advanceTimersByTime(NEWS_MS);
    expect(news()).toEqual([]);

    talked('step-3');
    expect(goals()).toEqual([
      '[ ] Fix the guitar',
      '[ ] Get a job',
      '[ ] Become a star',
      '  [x] Win the crows (dim)',
      '  [ ] Find the stage',
    ]);
    expect(news()).toEqual(['Objective complete: Win the crows']);
    vi.advanceTimersByTime(REACHED_MS);
    expect(goals()).toEqual(['[ ] Fix the guitar', '[ ] Get a job', '[ ] Become a star', '  [ ] Find the stage']);
  });

  it('neither ticks nor announces a top goal that the next act goes on with under the same name', () => {
    // Act 1's "Become a star" ends with the first show and Act 2 opens with "Become a star": it
    // isn't done, so it isn't ticked off, only the goal under it that was.
    const carriedOn = edited({
      acts: (file) => {
        file.acts[0].goals.push({ id: 'star-1', name: 'Become a star', goals: [{ id: 'first-show', name: 'Play my first show' }] });
        file.acts[1].goals = [{ id: 'star-2', name: 'Become a star', goals: [{ id: 'gig', name: 'Play a gig' }] }];
      },
    });
    const game = new GameSession(carriedOn, { ...newGame(carriedOn), room: 'pub', goals: ['guitar', 'job'] }, { save: async () => {} });
    const progress = createProgress(document, game);
    container.append(progress.goals, progress.news);
    const goals = () =>
      [...container.querySelectorAll<HTMLInputElement>('[aria-label="Goals"] input')].map(
        (box) => `${box.checked ? '[x]' : '[ ]'}${box.closest('label')!.textContent}`,
      );
    const news = () => [...progress.news.children].map((toast) => toast.textContent);
    game.dispatch({ type: 'devGoal', goal: 'first-show', reached: true });
    expect(game.state.act).toBe('two');
    expect(goals()).toEqual(['[ ] Become a star', '[x] Play my first show']);
    expect(news()).toEqual(['Objective complete: Play my first show']);
    vi.advanceTimersByTime(REACHED_MS);
    expect(goals()).toEqual(['[ ] Become a star', '[ ] Play a gig']);
  });

  it("announces a goal's message once, though another goal of the same name is reached or added later", () => {
    // Tune Story's acts before Act 1 have goals named as Act 1's ("Go to The Three Crows", "Arrive in
    // Punland"): coming into the pub announced each of them again, five toasts at once.
    const twins = edited({
      acts: (file) =>
        file.acts[0].goals.push(
          { id: 'arrive-1', name: 'Arrive in Punland', hidden: true },
          { id: 'arrive-2', name: 'Arrive in Punland', hidden: true },
        ),
      characters: (file) =>
        (file.characters[0].triggers = [
          { id: 'a1', condition: 'first', onFire: [{ effects: [{ addGoal: 'arrive-1' }, { reachGoal: 'arrive-1' }] }] },
          { id: 'a2', condition: 'second', onFire: [{ effects: [{ addGoal: 'arrive-2' }, { reachGoal: 'arrive-2' }] }] },
        ]),
    });
    const game = new GameSession(twins, { ...newGame(twins), room: 'pub', talking: 'bartender' }, { save: async () => {} });
    const progress = createProgress(document, game);
    container.append(progress.goals, progress.news);
    const news = () => [...progress.news.children].map((toast) => toast.textContent);
    game.dispatch({ type: 'trigger', character: 'bartender', trigger: 'a1' });
    expect(news()).toEqual(['New objective: Arrive in Punland', 'Objective complete: Arrive in Punland']);
    game.dispatch({ type: 'trigger', character: 'bartender', trigger: 'a2' });
    expect(game.state.goals).toContain('arrive-2');
    expect(news()).toEqual(['New objective: Arrive in Punland', 'Objective complete: Arrive in Punland']);
  });

  it('lets the pointer through the hotspot buttons to the canvas only when the renderer picks hotspots', () => {
    const style = document.createElement('style');
    style.textContent = new TextDecoder().decode(readBytes('src/presentation/style.css'));
    document.head.append(style);
    try {
      for (const picksHotspots of [false, true]) {
        container.replaceChildren();
        const { button } = mount({ picksHotspots });
        const sign = button('Hotspots', 'Sign');
        expect(getComputedStyle(sign).pointerEvents).toBe(picksHotspots ? 'none' : 'auto');
        sign.focus();
        expect(document.activeElement).toBe(sign);
      }
    } finally {
      style.remove();
    }
  });

  it('says what the selected item would be used on', () => {
    const { game, text, button } = mount();
    button('Inventory', 'Guitar').click();
    expect(game.state.selected).toBe('guitar');
    expect([text('.ui-bar-verb'), text('.ui-bar-name')]).toEqual(['Use', 'Guitar']);
    button('Hotspots', 'Sign').dispatchEvent(new Event('pointerenter'));
    expect([text('.ui-bar-verb'), text('.ui-bar-name')]).toEqual(['Use Guitar on', 'Sign']);
  });

  it('stops saying the item would be used once using it puts it away', () => {
    const { game, text, button } = mount();
    button('Inventory', 'Guitar').click();
    button('Hotspots', 'Sign').dispatchEvent(new Event('pointerenter'));
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    expect(game.state.selected).toBeNull();
    expect([text('.ui-bar-verb'), text('.ui-bar-name')]).toEqual(['Look at', 'Sign']);
  });

  it('shows what the player says until they are hushed or the line has been up long enough', () => {
    const { game } = mount();
    const speech = container.querySelector<HTMLElement>('.speech')!;
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
    expect(speech.hidden).toBe(false);
    expect(speech.textContent).toBe('A sign.');
    expect([speech.style.left, speech.style.top]).toEqual(['43.75%', '37.5%']);
    vi.advanceTimersByTime(60_000);
    expect(speech.hidden).toBe(true);
  });

  it('shows a line of a character the room does not place low in the middle of the scene, a voice from off-screen', () => {
    // Requirement: A voice from off-screen (scenes spec).
    const given = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions[0].effects = [{ say: 'Woo!', by: 'busker' }];
    });
    const { game } = mount({ given });
    const speech = container.querySelector<HTMLElement>('.speech')!;
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    while (game.state.walk || game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
    expect(speech.textContent).toBe('Woo!');
    expect([speech.style.left, speech.style.top]).toEqual(['50%', `${(100 * OFF_SCREEN.y) / 800}%`]);
  });

  it('shows a line low in the middle of the scene while the camera is in on a thing and the speaker is out of the shot', () => {
    // Requirement: A voice from off-screen (scenes spec). Dev-site report 2026-12-22: the cat's lines about the cheese were out of view.
    const given = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions[0].effects = [
        { zoom: 'sign' },
        { say: 'Tiny print.' },
        { wait: 4000 },
        { zoomOut: true },
        { say: 'A sign.' },
      ];
    });
    const head = { x: 560, y: 300 };
    const { game, frame } = mount({ given, head });
    const speech = container.querySelector<HTMLElement>('.speech')!;
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    while (game.state.walk || speech.hidden) game.dispatch({ type: 'tick', dtMs: 100 });
    expect(speech.textContent).toBe('Tiny print.');
    Object.assign(head, { x: 640, y: 1280 });
    frame();
    expect([speech.style.left, speech.style.top]).toEqual(['50%', `${(100 * OFF_SCREEN.y) / 800}%`]);
    vi.advanceTimersByTime(20_000);
    Object.assign(head, { x: 560, y: 300 });
    while (game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
    expect(speech.textContent).toBe('A sign.');
    frame();
    expect([speech.style.left, speech.style.top]).toEqual([`${(100 * head.x) / 1280}%`, `${(100 * head.y) / 800}%`]);
  });

  it('shows a voice calling from a part of the room over it', () => {
    // Requirement: Voices calling from a part of the room (scenes spec).
    const given = editedRoom('street', (room) => {
      room.calls = [{ by: 'busker', from: 'sign', say: ['Psst!'], every: 5 }];
    });
    let part = { x: 300, y: 100, width: 40, height: 200 };
    const { game } = mount({ given, boundsOf: () => part });
    const speech = container.querySelector<HTMLElement>('.speech')!;
    game.dispatch({ type: 'call', call: 0, n: 0 });
    expect(speech.textContent).toBe('Psst!');
    expect([speech.style.left, speech.style.top]).toEqual(['25%', '25%']);
    // While the camera is elsewhere: at the view's edge, with an arrow that way.
    vi.advanceTimersByTime(60_000);
    part = { ...part, x: 1500 };
    game.dispatch({ type: 'call', call: 0, n: 0 });
    expect(speech.classList.contains('speech-from-right')).toBe(true);
    expect(Number.parseFloat(speech.style.left)).toBeLessThan(100);
  });

  it('moves a line that would lie under the goals beside them', () => {
    // Requirement: Speech over the room (scenes spec): no line lies under the goals.
    const { game } = mount();
    const root = container.querySelector<HTMLElement>('.ui')!;
    const laid = (e: Element, r: Partial<DOMRect>) => {
      e.getBoundingClientRect = () => ({ left: 0, top: 0, right: 0, bottom: 0, ...r }) as DOMRect;
      e.getClientRects = () => [e.getBoundingClientRect()] as unknown as DOMRectList;
    };
    laid(root, {});
    laid(root.querySelector('.goals')!, { left: 8, right: 600, bottom: 400 });
    const speech = container.querySelector<HTMLElement>('.speech')!;
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
    // Its half width here is the 16 px margin.
    expect([speech.style.left, speech.style.top]).toEqual([`${(100 * 616) / 1280}%`, '37.5%']);
  });

  describe('on a phone held sideways, where the HUD lies over the scene', () => {
    /** Lays the phone's HUD out: the strip over the scene's foot from y 590, the goals over its top. */
    const phone = (goals: { left: number; right: number; bottom: number }) => {
      const root = container.querySelector<HTMLElement>('.ui')!;
      root.classList.add('phone');
      const rect = (r: Partial<DOMRect>) => () => ({ left: 0, top: 0, right: 0, bottom: 0, ...r }) as DOMRect;
      const laid = (e: Element, r: Partial<DOMRect>) => {
        e.getBoundingClientRect = rect(r);
        e.getClientRects = () => [rect(r)()] as unknown as DOMRectList;
      };
      laid(root, { left: 0, top: 0 });
      laid(root.querySelector('.ui-bar')!, { top: 590, bottom: 642 });
      laid(root.querySelector('.goals')!, { top: 8, ...goals });
    };

    it('keeps a voice from off-screen off the strip of stats at the foot', () => {
      const given = editedRoom('street', (room) => {
        room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions[0].effects = [{ say: 'Woo!', by: 'busker' }];
      });
      const { game } = mount({ given });
      phone({ left: 8, right: 300, bottom: 60 });
      const speech = container.querySelector<HTMLElement>('.speech')!;
      game.dispatch({ type: 'activate', hotspot: 'sign' });
      while (game.state.walk || game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
      expect(speech.textContent).toBe('Woo!');
      expect([speech.style.left, speech.style.top]).toEqual(['50%', `${(100 * (590 - 8)) / 800}%`]);
    });

    it('puts a line that would lie under the goals low in the middle, as a subtitle over the strip', () => {
      const { game } = mount();
      phone({ left: 8, right: 1272, bottom: 400 });
      const speech = container.querySelector<HTMLElement>('.speech')!;
      game.dispatch({ type: 'activate', hotspot: 'sign' });
      while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
      expect(speech.textContent).toBe('A sign.');
      expect([speech.style.left, speech.style.top]).toEqual(['50%', `${(100 * (590 - 8)) / 800}%`]);
    });

    it('leaves a line over its speaker where the HUD is clear of it', () => {
      const { game } = mount();
      phone({ left: 8, right: 300, bottom: 60 });
      const speech = container.querySelector<HTMLElement>('.speech')!;
      game.dispatch({ type: 'activate', hotspot: 'sign' });
      while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
      expect([speech.style.left, speech.style.top]).toEqual(['43.75%', '37.5%']);
    });
  });

  it("shows a voice that is a part of the scene over that part: the hotspot of the speaker's name on a scene node", () => {
    // Requirement: a crowd drawn in the scene (the Holding Pen's) speaks from over its heads.
    const given = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions[0].effects = [{ say: 'Woo!', by: 'busker' }];
      room.hotspots.push({ id: 'busker', name: 'The crowd', verb: 'Look at', target: { node: 'sign' }, walkTo: { x: 640, y: 580 }, interactions: [] });
    });
    const { game } = mount({ given, anchors: { busker: { x: 960, y: 320 } } });
    const speech = container.querySelector<HTMLElement>('.speech')!;
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    while (game.state.walk || game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
    expect(speech.textContent).toBe('Woo!');
    expect([speech.style.left, speech.style.top]).toEqual(['75%', '40%']);
  });

  it('shows lines said one after another in turn, each over its speaker, until they are hushed', () => {
    const { game, frame } = mount({
      state: { ...newGame(content), room: 'pub' },
      anchors: { busker: { x: 960, y: 320 } },
    });
    const speech = container.querySelector<HTMLElement>('.speech')!;
    game.dispatch({ type: 'activate', hotspot: 'busker' });
    while (game.state.walk || game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
    expect(speech.textContent).toBe('Evening.');
    expect([speech.style.left, speech.style.top]).toEqual(['75%', '40%']);
    expect(speech.style.color).not.toBe('');
    vi.advanceTimersByTime(speechMs('Evening.'));
    expect(speech.textContent).toBe('Any requests?');
    vi.advanceTimersByTime(speechMs('Any requests?'));
    expect(speech.textContent).toBe('Not tonight.');
    frame();
    expect([speech.style.left, speech.style.top]).toEqual(['43.75%', '37.5%']);

    game.dispatch({ type: 'activate', hotspot: 'busker' });
    game.dispatch({ type: 'walk', to: { x: 300, y: 580 } });
    expect(speech.hidden).toBe(true);
    vi.advanceTimersByTime(60_000);
    expect(speech.hidden).toBe(true);
  });

  it("keeps a hotspot's button over it while a move takes it, hidden once it is off-screen", () => {
    const given = editedRoom('street', (room) => {
      room.onStart = [{ effects: [{ move: 'flyer', to: { x: 1700, y: 520 } }] }];
    });
    let flyerAt = { x: 180, y: 480, width: 40, height: 40 };
    const { game, frame, button } = mount({
      given,
      boundsOf: (id) => (id === 'flyer' ? flyerAt : null),
    });
    const flyer = button('Hotspots', 'Flyer');
    game.dispatch({ type: 'begin' });
    flyerAt = { ...flyerAt, x: 640 };
    frame();
    expect([flyer.style.left, flyer.hidden]).toEqual(['50%', false]);
    flyerAt = { ...flyerAt, x: 1690 };
    while (game.state.cue) {
      game.dispatch({ type: 'tick', dtMs: 16 });
      frame();
    }
    frame();
    expect(flyer.hidden).toBe(true);
  });

  it("keeps a table server's button over it as it walks its rounds", () => {
    const given = editedRoom('pub', (room) => {
      const { target } = room.hotspots.find((h: { id: string }) => h.id === 'bartender');
      target.serves = { from: 'bar', tables: ['bar'] };
    });
    let at = { x: 660, y: 300, width: 80, height: 220 };
    const { frame, button } = mount({
      given,
      state: { ...newGame(given), room: 'pub' },
      boundsOf: (id) => (id === 'bartender' ? at : null),
    });
    frame();
    at = { ...at, x: 640 };
    frame();
    const name = given.rooms.pub!.hotspots.find((h) => h.id === 'bartender')!.name;
    expect(button('Hotspots', name).style.left).toBe('50%');
  });

  it("places a hotspot shown during onStart once its bounds are known and after the room finishes entering (#596)", () => {
    const given = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'flyer').presentWhen = [{ flag: 'closing' }];
      room.onStart = [{ effects: [{ wait: 100 }, { set: 'closing', to: true }] }];
    });
    // Initially off-screen / unknown while the room is entering, then settled at its real spot.
    let flyerAt: { x: number; y: number; width: number; height: number } | null = null;
    const { game, frame, button } = mount({
      given,
      boundsOf: (id) => (id === 'flyer' ? flyerAt : null),
    });
    expect(button('Hotspots', 'Flyer')).toBeNull();
    game.dispatch({ type: 'begin' });
    frame();
    // onStart finishes its wait and sets `closing`, emitting hotspotShown while bounds are still null.
    game.dispatch({ type: 'tick', dtMs: 100 });
    expect(button('Hotspots', 'Flyer')).toBeNull();

    // Bounds become known (first at a stale/off-screen spot, then settled on the next frame).
    flyerAt = { x: -300, y: 900, width: 40, height: 40 };
    frame();
    const flyer = button('Hotspots', 'Flyer');
    expect(flyer).not.toBeNull();
    expect(flyer.hidden).toBe(true);

    flyerAt = { x: 640, y: 400, width: 64, height: 80 };
    frame();
    expect(flyer.hidden).toBe(false);
    expect([flyer.style.left, flyer.style.top, flyer.style.width, flyer.style.height]).toEqual([
      '50%',
      '50%',
      '5%',
      '10%',
    ]);
  });

  it("re-places a newly shown hotspot on the next frame and when an onStart cutscene ends (#596)", () => {
    const given = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'flyer').presentWhen = [{ flag: 'closing' }];
      room.onStart = [{ effects: [{ set: 'closing', to: true }, { wait: 200 }] }];
    });
    // Stale off-screen bounds at the moment hotspotShown fires during onStart.
    let flyerAt = { x: -300, y: 900, width: 40, height: 40 };
    const { game, frame, button } = mount({
      given,
      boundsOf: (id) => (id === 'flyer' ? flyerAt : null),
    });
    game.dispatch({ type: 'begin' });
    const flyer = button('Hotspots', 'Flyer');
    expect(flyer).not.toBeNull();
    expect(flyer.hidden).toBe(true);
    // Still during onStart (cue active), bounds remain stale on the first frame.
    frame();
    expect(flyer.hidden).toBe(true);

    // When onStart finishes (cue ends), the real bounds are placed even without a camera pan.
    flyerAt = { x: 320, y: 200, width: 64, height: 80 };
    game.dispatch({ type: 'tick', dtMs: 200 });
    frame();
    expect(flyer.hidden).toBe(false);
    expect([flyer.style.left, flyer.style.top]).toEqual(['25%', '25%']);
  });

  it('uses a selected item on another inventory item, or selects that one when it does nothing to it', () => {
    const { game, button } = mount({
      state: { ...newGame(content), inventory: { carried: ['guitar', 'flyer', 'string'], pickedUp: [] } },
    });
    button('Inventory', 'Flyer').click();
    button('Inventory', 'Guitar').click();
    expect(game.state.selected).toBe('guitar');
    expect(button('Inventory', 'Guitar').getAttribute('aria-pressed')).toBe('true');

    button('Inventory', 'String').click();
    expect(game.state.selected).toBeNull();
    const items = [
      ...container.querySelectorAll('[aria-label="Inventory"] button:not(.inventory-use-on):not(.inventory-inspect)'),
    ].map((b) => b.ariaLabel);
    expect(items).toEqual(['Guitar', 'Flyer']);
  });

  it('keeps the inventory panel open when selecting or clicking Use on… for an item that combines in the bag', () => {
    const { game, button } = mount({
      state: { ...newGame(content), inventory: { carried: ['guitar', 'flyer', 'string'], pickedUp: [] } },
    });
    const bag = container.querySelector<HTMLButtonElement>('.inventory-bag')!;
    const panel = container.querySelector<HTMLElement>('.inventory-panel')!;

    bag.click();
    expect(panel.hidden).toBe(false);
    // String can combine with Guitar in the bag, so clicking Use on… keeps the panel open.
    container.querySelector<HTMLButtonElement>('button[aria-label="Use String on…"]')!.click();
    expect(game.state.selected).toBe('string');
    expect(panel.hidden).toBe(false);

    // Combining closes the panel.
    button('Inventory', 'Guitar').click();
    expect(game.state.selected).toBeNull();
    expect(panel.hidden).toBe(true);

    // Flyer has no combinable partner in the bag, so clicking it closes the panel.
    bag.click();
    button('Inventory', 'Flyer').click();
    expect(panel.hidden).toBe(true);
  });

  it('uses an item on its own when the story gives it a use, and selects one it gives none', () => {
    const given = edited({
      items: (file) => {
        file.items.flyer.onUse = [{ effects: [{ say: 'Open mic tonight.' }] }];
      },
    });
    const { game, button } = mount({
      given,
      state: { ...newGame(given), inventory: { carried: ['guitar', 'flyer'], pickedUp: [] } },
    });
    button('Inventory', 'Flyer').click();
    expect(game.state).toMatchObject({ selected: null, saying: { line: 'Open mic tonight.' } });
    button('Inventory', 'Guitar').click();
    expect(game.state.selected).toBe('guitar');
    button('Inventory', 'Guitar').click();
    expect(game.state.selected).toBeNull();
  });

  it('enables a world in the switcher once it unlocks', () => {
    const given = edited({
      worlds: (file) => {
        Object.assign(file.worlds[2], { locked: 'Not dreaming yet.', unlockWhen: [{ flag: 'dreaming' }] });
      },
      'rooms/street': (room) => {
        const sign = room.hotspots.find((h: { id: string }) => h.id === 'sign');
        sign.interactions[0].effects.push({ set: 'dreaming', to: true });
      },
    });
    const { game } = mount({ given });
    const dream = () => container.querySelector<HTMLButtonElement>('.worlds button:nth-of-type(3)')!;
    expect([dream().textContent, dream().disabled]).toEqual(['Dream', true]);
    expect(container.querySelector('#world-locked-dream')?.textContent).toMatch(/^Locked: /);

    game.dispatch({ type: 'activate', hotspot: 'sign' });
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
    expect(container.querySelectorAll('.worlds')).toHaveLength(1);
    expect([dream().textContent, dream().disabled]).toEqual(['Dream', false]);
    expect(container.querySelector('.inventory + .worlds')).not.toBeNull();
  });

  it("keeps the line over the player's head as it moves", () => {
    const head = { x: 560, y: 300 };
    const { game, frame } = mount({ head });
    const speech = container.querySelector<HTMLElement>('.speech')!;
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
    head.x = 800;
    head.y = 320;
    frame();
    expect([speech.style.left, speech.style.top]).toEqual(['62.5%', '40%']);
  });

  it('keeps a line spoken near the edge of the scene inside it', () => {
    const { game } = mount({ head: { x: 4, y: -40 } });
    const speech = container.querySelector<HTMLElement>('.speech')!;
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
    // jsdom lays nothing out, so the line is 0 wide: kept 16 scene px from the left and top.
    expect([speech.style.left, speech.style.top]).toEqual(['1.25%', '2%']);
  });

  it('clears the action line and the hover when the player clicks the floor', () => {
    const { ui, text, button } = mount();
    button('Hotspots', 'Sign').focus();
    expect(text('.ui-bar-name')).toBe('Sign');
    ui.walked();
    expect([text('.ui-bar-verb'), text('.ui-bar-name')]).toEqual(['Outside', 'The pub']);
    expect(hovered.at(-1)).toBe('');
  });

  it("swaps in the new room's controls once it is shown, and takes the old ones away at once", () => {
    const { game, ui, text, button } = mount();
    game.dispatch({ type: 'activate', hotspot: 'door' });
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
    expect(game.state.room).toBe('pub');
    expect(container.querySelector('.hotspots')).toBeNull();
    expect(container.querySelector('.worlds')).toBeNull();
    ui.shown();
    expect(container.querySelectorAll('.hotspots')).toHaveLength(1);
    expect(button('Hotspots', 'Sign')).toBeNull();
    expect(text('.ui-bar-label')).toBe('PUB');
  });

  describe('a cutscene chat', () => {
    it("shows the chat's lines in the conversation panel, with no replies and no speech over the speakers, until the cutscene ends", async () => {
      const given = editedRoom('pub', (room) => {
        room.onStart = [{ effects: [{ chat: 'bartender' }, { say: 'Evening.', by: 'bartender' }, { say: 'Hi.' }] }];
      });
      const { game, ui } = mount({ given, state: { ...newGame(given), room: 'pub' } });
      ui.shown();
      const panel = container.querySelector<HTMLElement>('.dialogue')!;
      const speech = container.querySelector<HTMLElement>('.speech')!;
      game.dispatch({ type: 'begin' });
      expect(panel.hidden).toBe(false);
      expect(panel.querySelector('.dialogue-name')?.textContent).toBe('Bartender');
      expect(panel.querySelector('.dialogue-line')?.textContent).toBe('Evening.');
      expect(panel.querySelector<HTMLElement>('.dialogue-own')?.hidden).toBe(true);
      expect(panel.querySelector<HTMLElement>('.dialogue-leave')?.hidden).toBe(true);
      expect(speech.hidden).toBe(true);
      while (game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
      await Promise.resolve();
      expect(panel.hidden).toBe(true);
    });
  });

  describe("an improv node's fallback", () => {
    it('puts its line in the panel when the AI does not answer, and goes on to the rest of the conversation', async () => {
      const copy = structuredClone(files);
      copy['content/conversations/hello.json'] = {
        id: 'hello',
        character: 'bartender',
        entry: 'chat',
        nodes: [
          { id: 'chat', type: 'improv', fallback: { line: 'Busy night, kid.', next: 'bye' } },
          { id: 'bye', type: 'line', speaker: 'bartender', text: 'Come back later.', next: null },
        ],
      };
      copy['content/rooms/pub.json'].onStart = [{ effects: [{ converse: 'hello' }] }];
      const given = loadContent(copy);
      const { game, ui } = mount({ given, state: { ...newGame(given), room: 'pub' } });
      ui.shown();
      game.dispatch({ type: 'begin' });
      expect(game.state.talking).toBe('bartender');
      const panel = container.querySelector<HTMLElement>('.dialogue')!;
      answers.shift()!({ line: '', options: [], ended: true, reason: 'unavailable' });
      for (let i = 0; i < 5; i++) await Promise.resolve();
      expect(game.state.talking).toBeUndefined();
      expect(panel.hidden).toBe(false);
      expect(panel.querySelector('.dialogue-line')?.textContent).toBe('Busy night, kid.');
      while (game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
      await Promise.resolve();
      expect(panel.hidden).toBe(true);
    });
  });

  describe('a conversation the character ends (schema 1.84 `stay`)', () => {
    it('offers no Leave, no option that leaves and no Escape until the character sets off a trigger', async () => {
      const copy = structuredClone(files);
      copy['content/conversations/hello.json'] = {
        id: 'hello',
        character: 'bartender',
        entry: 'chat',
        nodes: [{ id: 'chat', type: 'improv' }],
      };
      copy['content/rooms/pub.json'].onStart = [{ effects: [{ converse: 'hello', stay: true }] }];
      copy['content/characters.json'].characters[0].triggers = [
        { id: 'wrapped', condition: 'the interview is over', onFire: [{ effects: [{ set: 'wrapped', to: true }] }] },
      ];
      const given = loadContent(copy);
      const { game, ui } = mount({ given, state: { ...newGame(given), room: 'pub' } });
      ui.shown();
      game.dispatch({ type: 'begin' });
      expect(game.state.talking).toBe('bartender');
      const panel = container.querySelector<HTMLElement>('.dialogue')!;
      const leave = panel.querySelector<HTMLButtonElement>('.dialogue-leave')!;
      expect(leave.hidden).toBe(true);
      expect(asked.at(-1)?.stay).toBe(true);
      answers.shift()!({ line: 'Where did it begin?', options: [{ text: 'Bye for now.', leave: true }], ended: false });
      for (let i = 0; i < 5; i++) await Promise.resolve();
      expect(leave.hidden).toBe(true);
      const option = panel.querySelector<HTMLButtonElement>('.dialogue-options button')!;
      expect(option.textContent).not.toContain('Leave');
      panel.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
      expect(game.state.talking).toBe('bartender');
      option.click();
      expect(game.state.talking).toBe('bartender');
      answers.shift()!({ line: "That's a wrap!", options: [], ended: false, fired: ['wrapped'] });
      for (let i = 0; i < 5; i++) await Promise.resolve();
      expect(game.state.flags['wrapped']).toBe(true);
      expect(leave.hidden).toBe(false);
    });

    it('keeps stay locked after an intermediate trigger fires while another objective with them is still open', async () => {
      const copy = structuredClone(files);
      copy['content/conversations/hello.json'] = {
        id: 'hello',
        character: 'bartender',
        entry: 'chat',
        nodes: [{ id: 'chat', type: 'improv' }],
      };
      copy['content/rooms/pub.json'].onStart = [{ effects: [{ converse: 'hello', stay: true }] }];
      copy['content/acts.json'].acts[0].goals.push({
        id: 'last-orders',
        name: 'Sit with the bartender at closing time',
        ask: false,
      });
      copy['content/characters.json'].characters[0].triggers = [
        {
          id: 'told-her-name',
          condition: 'the cat asks her name',
          onFire: [{ effects: [{ set: 'encore-together', to: true }] }],
        },
        {
          id: 'said-goodnight',
          condition: 'the cat says goodnight',
          onFire: [{ effects: [{ reachGoal: 'last-orders' }] }],
        },
      ];
      const given = loadContent(copy);
      const { game, ui } = mount({ given, state: { ...newGame(given), room: 'pub' } });
      ui.shown();
      game.dispatch({ type: 'begin' });
      const panel = container.querySelector<HTMLElement>('.dialogue')!;
      const leave = panel.querySelector<HTMLButtonElement>('.dialogue-leave')!;
      expect(leave.hidden).toBe(true);

      answers.shift()!({
        line: 'Still here?',
        options: [{ text: "What's your name?" }],
        ended: false,
      });
      for (let i = 0; i < 5; i++) await Promise.resolve();

      panel.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
      // First trigger fires, but `last-orders` (which `said-goodnight` reaches) is still open!
      answers.shift()!({
        line: "It's Nina.",
        options: [{ text: 'Goodnight, Nina.' }],
        ended: false,
        fired: ['told-her-name'],
      });
      for (let i = 0; i < 5; i++) await Promise.resolve();
      expect(game.state.flags['encore-together']).toBe(true);
      expect(leave.hidden).toBe(true);

      // Saying goodnight resolves `last-orders` -> releases `stay`!
      panel.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
      answers.shift()!({
        line: 'Goodnight, kid.',
        options: [],
        ended: false,
        fired: ['said-goodnight'],
      });
      for (let i = 0; i < 5; i++) await Promise.resolve();
      expect(game.state.goals).toContain('last-orders');
      expect(leave.hidden).toBe(false);
    });
  });

  describe('evolving attitude and reactions pill', () => {
    it('shows non-neutral attitude, pulses on shift, hides on neutral, and clears on close', async () => {
      const { game, ui } = mount();
      game.dispatch({ type: 'activate', hotspot: 'door' });
      while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
      ui.shown();
      game.dispatch({ type: 'activate', hotspot: 'bartender' });
      while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
      const panel = container.querySelector<HTMLElement>('.dialogue')!;
      const pill = panel.querySelector<HTMLElement>('.dialogue-attitude')!;
      expect(pill.hidden).toBe(true);

      // Opening turn returns stored attitude from an earlier visit.
      answers.shift()!({
        line: '',
        options: [{ text: 'Sorry about earlier.' }],
        ended: false,
        attitude: 'annoyed',
      });
      for (let i = 0; i < 5; i++) await Promise.resolve();
      expect(pill.hidden).toBe(false);
      expect(pill.textContent).toBe('Annoyed');
      expect(pill.dataset.attitude).toBe('annoyed');

      // Apologizing shifts attitude to warm -> pulses `.shifted`.
      panel.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
      answers.shift()!({
        line: 'Alright, kid, water under the bridge.',
        options: [{ text: 'Thanks!' }],
        ended: false,
        attitude: 'warm',
        attitude_changed: true,
      });
      for (let i = 0; i < 5; i++) await Promise.resolve();
      expect(pill.hidden).toBe(false);
      expect(pill.textContent).toBe('Warm');
      expect(pill.dataset.attitude).toBe('warm');
      expect(pill.classList.contains('shifted')).toBe(true);

      // Returning to neutral hides the pill.
      panel.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
      answers.shift()!({
        line: 'Anyway, what do you need?',
        options: [{ text: 'Bye.', leave: true }],
        ended: false,
        attitude: 'neutral',
      });
      for (let i = 0; i < 5; i++) await Promise.resolve();
      expect(pill.hidden).toBe(true);
    });
  });

  describe("a conversation's choice", () => {
    it('offers the choice in the conversation panel, numbered, and goes on with the one picked', async () => {
      const copy = structuredClone(files);
      copy['content/conversations/hello.json'] = {
        id: 'hello',
        character: 'bartender',
        entry: 'ask',
        nodes: [
          { id: 'ask', type: 'choice', options: [{ text: 'A job?', next: 'no' }, { text: 'Bye.', next: null }] },
          { id: 'no', type: 'line', speaker: 'bartender', text: 'No jobs.', next: null },
        ],
      };
      copy['content/rooms/pub.json'].onStart = [{ effects: [{ converse: 'hello' }] }];
      const given = loadContent(copy);
      const { game, ui } = mount({ given, state: { ...newGame(given), room: 'pub' } });
      ui.shown();
      const panel = container.querySelector<HTMLElement>('.dialogue')!;
      game.dispatch({ type: 'begin' });
      expect(panel.hidden).toBe(false);
      const buttons = () => [...panel.querySelectorAll<HTMLButtonElement>('.dialogue-options button')];
      expect(buttons().map((b) => b.textContent)).toEqual(['1A job?', '2Bye.(Leave)']);
      buttons()[0]!.click();
      expect(buttons()).toEqual([]);
      expect(panel.querySelector('.dialogue-said')?.textContent).toBe('A job?');
      while (game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
      await Promise.resolve();
      expect(panel.hidden).toBe(true);
    });

    it("opens with the cat's line that led into it, said in the room as the cutscene ran", async () => {
      const copy = structuredClone(files);
      copy['content/conversations/hello.json'] = {
        id: 'hello',
        character: 'bartender',
        entry: 'reply',
        nodes: [
          { id: 'reply', type: 'line', speaker: 'bartender', text: 'Are you sure, kid?', next: 'ask' },
          { id: 'ask', type: 'choice', options: [{ text: 'Bye.', next: null }] },
        ],
      };
      copy['content/rooms/pub.json'].onStart = [
        { effects: [{ say: 'At last!' }, { say: 'I want to be a star!', to: 'bartender' }, { converse: 'hello' }] },
      ];
      const given = loadContent(copy);
      const { game, ui } = mount({ given, state: { ...newGame(given), room: 'pub' } });
      ui.shown();
      const panel = container.querySelector<HTMLElement>('.dialogue')!;
      game.dispatch({ type: 'begin' });
      expect(panel.hidden).toBe(true);
      while (game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
      expect(panel.hidden).toBe(false);
      expect([...panel.querySelectorAll('.dialogue-log li')].map((li) => li.textContent)).toEqual(['I want to be a star!']);
      expect(panel.querySelector('.dialogue-line')?.textContent).toBe('Are you sure, kid?');
    });
  });

  describe('the dialogue panel', () => {
    const OPTIONS = ['Got any work?', 'Nice pub.', 'Any good?'];
    const turn = (line: string, extra: Partial<DialogueTurn> = {}): DialogueTurn => ({
      line,
      options: OPTIONS.map((text) => ({ text })),
      ended: false,
      ...extra,
    });

    /** Walks into the pub and talks to the bartender. */
    function talk() {
      const mounted = mount();
      const { game, ui } = mounted;
      game.dispatch({ type: 'activate', hotspot: 'door' });
      while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
      ui.shown();
      game.dispatch({ type: 'activate', hotspot: 'bartender' });
      while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
      const panel = container.querySelector<HTMLElement>('[role="dialog"]')!;
      const options = () => [...panel.querySelectorAll('.dialogue-options button')].map((b) => b.textContent);
      const field = panel.querySelector('textarea')!;
      return { ...mounted, panel, options, field };
    }

    async function answer(next: DialogueTurn | null) {
      answers.shift()!(next);
      for (let i = 0; i < 5; i++) await Promise.resolve();
    }

    describe('one place for a chat (dialogue spec, "One place for a chat", "A chat\'s drawer until the player moves on")', () => {
      /** Mounts the pub with the bartender's talk led in by `lead`, and the bartender's `triggers`. */
      function pub(lead: object[], triggers: object[] = []) {
        const given = edited({
          'rooms/pub': (room) => {
            room.hotspots.find((h: { id: string }) => h.id === 'bartender').interactions = [
              { verb: 'talk', effects: [...lead, { talk: 'bartender' }] },
            ];
          },
          characters: (file) => (file.characters[0].triggers = triggers),
        });
        const mounted = mount({ given, state: { ...newGame(given), room: 'pub' } });
        const panel = container.querySelector<HTMLElement>('[role="dialog"]')!;
        const speech = container.querySelector<HTMLElement>('.speech')!;
        const log = () => [...panel.querySelectorAll('.dialogue-log li')].map((li) => li.textContent);
        const talkTo = () => {
          mounted.game.dispatch({ type: 'activate', hotspot: 'bartender' });
          while (mounted.game.state.walk) mounted.game.dispatch({ type: 'tick', dtMs: 100 });
        };
        return { ...mounted, panel, speech, log, talkTo };
      }

      it('lines that lead into a chat: the drawer opens with them, none over the speakers', async () => {
        const { game, panel, speech, log, talkTo } = pub([
          { say: 'Evening.' },
          // The cat walks up to the bar as they talk: the drawer stays.
          { move: 'player', to: { x: 600, y: 550 } },
          { say: 'What can I get you?', by: 'bartender' },
          { say: 'Two things, kid.', by: 'bartender' },
        ]);
        talkTo();
        expect(panel.hidden).toBe(false);
        expect(speech.hidden).toBe(true);
        expect(panel.querySelector('.dialogue-said')?.textContent).toBe('Evening.');
        while (game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
        expect(game.state.at).toEqual({ x: 600, y: 550 });
        expect(speech.hidden).toBe(true);
        expect(game.state.talking).toBe('bartender');
        // The last line opens the chat; the ones before it are in the log above.
        expect(log()).toEqual(['Evening.', 'What can I get you?']);
        expect(panel.querySelector('.dialogue-line')?.textContent).toBe('Two things, kid.');
        answers.shift()!(turn(''));
        for (let i = 0; i < 5; i++) await Promise.resolve();
        expect(log()).toEqual(['Evening.', 'What can I get you?']);
        expect(panel.querySelector('.dialogue-line')?.textContent).toBe('Two things, kid.');
      });

      it('an interaction that closes the chat before its talk plays in the room until the talk (dialogue spec, "An interaction that closes the chat before its talk")', () => {
        const { game, panel, speech, talkTo } = pub([
          { closeChat: true },
          { say: "That's the lot." },
          // The cat carries the glasses back to the bar: seen in the room, no drawer over it.
          { move: 'player', to: { x: 600, y: 550 } },
          { say: "Lovely. Put them there, I'll wash.", by: 'bartender' },
        ]);
        talkTo();
        while (game.state.cue && speech.hidden) game.dispatch({ type: 'tick', dtMs: 100 });
        expect(speech.hidden).toBe(false);
        expect(speech.textContent).toContain("That's the lot.");
        expect(panel.hidden).toBe(true);
        while (game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
        expect(game.state.at).toEqual({ x: 600, y: 550 });
        expect(game.state.talking).toBe('bartender');
        expect(panel.hidden).toBe(false);
      });

      it("the player has just said a line to the character: it is his first line in the chat, and the character answers it", async () => {
        const { game, panel, log, talkTo } = pub([{ say: "Hi, I'm the cat, and I want to be a star!", to: 'bartender' }]);
        talkTo();
        while (game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
        await Promise.resolve();
        expect(game.state.talking).toBe('bartender');
        expect(asked.map(({ character, reply }) => ({ character, reply }))).toEqual([
          { character: 'bartender', reply: "Hi, I'm the cat, and I want to be a star!" },
        ]);
        expect(panel.querySelector('.dialogue-said')?.textContent).toBe("Hi, I'm the cat, and I want to be a star!");
        await answer(turn('A star, eh?'));
        // Said once: up as his line, not again in the log.
        expect(log()).toEqual([]);
        expect(panel.querySelector('.dialogue-said')?.textContent).toBe("Hi, I'm the cat, and I want to be a star!");
        expect(panel.querySelector('.dialogue-line')?.textContent).toBe('A star, eh?');
      });

      it("the cat's line said to no one leading into a chat stays in the log, and the chat opens as ever", async () => {
        const { game, log, talkTo } = pub([{ say: 'Torn in four.' }]);
        talkTo();
        while (game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
        await Promise.resolve();
        expect(asked.map(({ reply }) => reply)).toEqual([null]);
        expect(log()).toEqual(['Torn in four.']);
      });

      it("a trigger's lines mid-chat follow the answer in the drawer", async () => {
        const { game, panel, speech, log, talkTo } = pub(
          [],
          [{ id: 'serve', condition: 'serve the cat', onFire: [{ effects: [{ say: 'Here you go.', by: 'bartender' }, { say: 'Thanks!' }] }] }],
        );
        talkTo();
        answers.shift()!(turn(''));
        for (let i = 0; i < 5; i++) await Promise.resolve();
        panel.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
        answers.shift()!(turn('Coming right up.', { fired: 'serve' }));
        for (let i = 0; i < 5; i++) await Promise.resolve();
        expect(speech.hidden).toBe(true);
        expect(log()).toEqual([OPTIONS[0], 'Coming right up.']);
        expect(panel.querySelector('.dialogue-line')?.textContent).toBe('Here you go.');
        while (game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
        expect(speech.hidden).toBe(true);
        expect(log()).toEqual([OPTIONS[0], 'Coming right up.', 'Here you go.']);
        expect(panel.querySelector('.dialogue-said')?.textContent).toBe('Thanks!');
      });

      // Dialogue spec, "A cutscene may close the chat" (schema 1.91).
      it("a trigger's cutscene that closes the chat: the drawer goes, and the rest is said over the speakers", async () => {
        const { game, panel, speech, talkTo } = pub(
          [],
          [
            {
              id: 'serve',
              condition: 'serve the cat',
              onFire: [{ effects: [{ say: 'Now I want cheese.', by: 'bartender' }, { wait: 1000 }, { closeChat: true }, { say: 'CHEESE!!', by: 'bartender' }] }],
            },
          ],
        );
        talkTo();
        answers.shift()!(turn(''));
        for (let i = 0; i < 5; i++) await Promise.resolve();
        panel.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
        answers.shift()!(turn('Coming right up.', { fired: 'serve' }));
        for (let i = 0; i < 5; i++) await Promise.resolve();
        expect(panel.hidden).toBe(false);
        expect(panel.querySelector('.dialogue-line')?.textContent).toBe('Now I want cheese.');
        while (game.state.cue && !panel.hidden) game.dispatch({ type: 'tick', dtMs: 100 });
        expect(panel.hidden).toBe(true);
        expect(game.state.talking).toBeUndefined();
        while (game.state.cue && speech.hidden) game.dispatch({ type: 'tick', dtMs: 100 });
        expect(speech.hidden).toBe(false);
        expect(speech.textContent).toContain('CHEESE!!');
      });

      it("a cutscene's chat that turns into a talk stays in the drawer's log", async () => {
        const { game, panel, log, talkTo } = pub([{ chat: 'bartender' }, { say: 'Evening.', by: 'bartender' }, { say: 'Hi.' }]);
        talkTo();
        while (game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
        await Promise.resolve();
        expect(game.state.talking).toBe('bartender');
        expect(panel.hidden).toBe(false);
        expect(log()).toEqual(['Evening.', 'Hi.']);
      });

      it('talking again after a chat that is over starts the new chat', async () => {
        const { game, panel, talkTo } = pub([]);
        talkTo();
        answers.shift()!(turn('Closing time.', { options: [], ended: true }));
        for (let i = 0; i < 5; i++) await Promise.resolve();
        game.dispatch({ type: 'activate', hotspot: 'bar' });
        while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
        talkTo();
        expect(game.state.talking).toBe('bartender');
        answers.shift()!(turn('Back already?'));
        for (let i = 0; i < 5; i++) await Promise.resolve();
        expect(game.state.talking).toBe('bartender');
        expect(panel.classList.contains('over')).toBe(false);
        expect(panel.querySelector('.dialogue-line')?.textContent).toBe('Back already?');
      });

      it('doing something else after a chat closes the drawer, the line over the cat', async () => {
        const { game, panel, talkTo } = pub([]);
        talkTo();
        answers.shift()!(turn('Closing time.', { options: [], ended: true }));
        for (let i = 0; i < 5; i++) await Promise.resolve();
        expect(panel.hidden).toBe(false);
        expect(panel.classList.contains('over')).toBe(true);
        // Looking at the bar from where the cat stands: nothing walks, and the look is his own.
        game.dispatch({ type: 'activate', hotspot: 'bar' });
        while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
        expect(panel.hidden).toBe(true);
        expect(container.querySelector('.speech')?.textContent).toBe('A bar.');
      });
    });

    it('opens on an item used on the character that nothing else takes, telling the character what the cat shows it', async () => {
      const { game, ui } = mount();
      game.dispatch({ type: 'activate', hotspot: 'door' });
      while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
      ui.shown();
      game.dispatch({ type: 'select', item: 'guitar' });
      game.dispatch({ type: 'activate', hotspot: 'bartender' });
      while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
      const panel = container.querySelector<HTMLElement>('[role="dialog"]')!;
      expect(panel.hidden).toBe(false);
      expect(asked).toEqual([{ character: 'bartender', reply: null, carrying: ['guitar'], showing: 'Guitar' }]);
      expect(panel.querySelector('.dialogue-said')?.textContent).toBe('(Shows: Guitar)');
      // Without the AI, the cat says why the item does nothing here, and the conversation goes on as ever.
      await answer(turn('Busy night, kid.', { options: [], ended: true, reason: 'unavailable' }));
      expect(panel.querySelector('.dialogue-said')?.textContent).toBe('Not the guitar.');
    });

    it("opens on talking to a character with three numbered ways to begin and one's own: the player speaks first", async () => {
      const { panel, options, field } = talk();
      expect(panel.hidden).toBe(false);
      expect(panel.getAttribute('aria-label')).toBe('Bartender');
      expect(asked).toEqual([{ character: 'bartender', reply: null, carrying: ['guitar'] }]);
      await answer(turn(''));
      expect(panel.querySelector<HTMLElement>('.dialogue-line')?.hidden).toBe(true);
      expect(panel.querySelector<HTMLElement>('.dialogue-said')?.hidden).toBe(true);
      expect(options()).toEqual(OPTIONS.map((text, i) => `${i + 1}${text}`));
      expect(field.closest('form')?.hidden).toBe(false);
      panel.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
      expect(panel.querySelector<HTMLElement>('.dialogue-line')?.hidden).toBe(false);
      await answer(turn('Evening.'));
      expect(panel.querySelector('.dialogue-line')?.textContent).toBe('Evening.');
    });

    it('sends a picked reply, by click or by its number, and a typed one', async () => {
      const { panel, field } = talk();
      await answer(turn('Evening.'));
      panel.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
      expect(panel.querySelector('.dialogue-said')?.textContent).toBe(OPTIONS[0]);
      await answer(turn('Maybe.'));
      panel.querySelector<HTMLButtonElement>('.dialogue-options button')!.dispatchEvent(
        new KeyboardEvent('keydown', { key: '2', bubbles: true }),
      );
      await answer(turn('It is.'));
      field.value = '  I play the kazoo. ';
      field.closest('form')!.requestSubmit();
      expect(asked.map((a) => a.reply)).toEqual([null, OPTIONS[0], OPTIONS[1], 'I play the kazoo.']);
      expect(field.value).toBe('');
    });

    it('plays a reply that shows a carried item: the cat says it as he holds the item up', async () => {
      // Requirement: Options that leave or show.
      const { game, panel, options } = talk();
      const dispatch = vi.spyOn(game, 'dispatch');
      await answer(
        turn('Evening.', {
          options: [{ text: "Here's my guitar", show: 'guitar' }, { text: "Here's my map", show: 'Map' }, { text: 'Nice pub.' }],
        }),
      );
      // The guitar is carried; the map is not, so that one is a plain reply.
      expect(options()).toEqual(["1Here's my guitar(Show: Guitar)", "2Here's my map", '3Nice pub.']);
      panel.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
      expect(dispatch).toHaveBeenCalledWith({ type: 'show', character: 'bartender', item: 'guitar' });
      expect(panel.querySelector('.dialogue-said')?.textContent).toBe("Here's my guitar");
      expect(asked.at(-1)).toEqual({ character: 'bartender', reply: "Here's my guitar", carrying: ['guitar'], showing: 'Guitar' });
    });

    it('plays a reply that leaves: the cat says it as he goes, and the conversation ends', async () => {
      // Requirement: Options that leave or show.
      const { game, panel, options } = talk();
      const left = vi.spyOn(game, 'dispatch');
      await answer(turn('Evening.', { options: [{ text: "I'm off to write my own song", leave: true }, { text: 'Nice pub.' }] }));
      expect(options()).toEqual(["1I'm off to write my own song(Leave)", '2Nice pub.']);
      panel.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
      expect(left).toHaveBeenCalledWith({ type: 'leave', line: "I'm off to write my own song" });
      expect(panel.hidden).toBe(true);
      expect(game.state.talking).toBeUndefined();
      expect(game.state.saying).toEqual({ line: "I'm off to write my own song", by: 'player' });
      expect(asked.map((a) => a.reply)).toEqual([null]);
    });

    it('limits a typed reply to 300 characters and counts them as the player types', async () => {
      const { panel, field } = talk();
      await answer(turn('Evening.'));
      const count = panel.querySelector<HTMLElement>('.dialogue-count')!;
      expect(field.maxLength).toBe(300);
      expect(count.hidden).toBe(true);
      field.value = 'I play the kazoo.';
      field.dispatchEvent(new Event('input'));
      expect(count.hidden).toBe(false);
      expect(count.textContent).toBe('17/300');
      field.closest('form')!.requestSubmit();
      expect(count.hidden).toBe(true);
    });

    it('says a typed reply on Enter, and starts a new line on Shift+Enter', async () => {
      const { field } = talk();
      await answer(turn('Evening.'));
      field.value = 'Two lines';
      const shifted = new KeyboardEvent('keydown', { key: 'Enter', shiftKey: true, bubbles: true, cancelable: true });
      field.dispatchEvent(shifted);
      expect(shifted.defaultPrevented).toBe(false);
      expect(asked.map((a) => a.reply)).toEqual([null]);
      const enter = new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true });
      field.dispatchEvent(enter);
      expect(enter.defaultPrevented).toBe(true);
      expect(asked.map((a) => a.reply)).toEqual([null, 'Two lines']);
    });

    it('types a number into the reply field without picking that option', async () => {
      const { field } = talk();
      await answer(turn('Evening.'));
      field.dispatchEvent(new KeyboardEvent('keydown', { key: '2', bubbles: true }));
      expect(asked.map((a) => a.reply)).toEqual([null]);
    });

    it('picks an option by its number once a click on the scene has taken the focus, not over another control', async () => {
      // Requirement: The conversation panel (dialogue spec): number keys pick a reply.
      const { panel, options } = talk();
      await answer(turn('Evening.'));
      expect(options().length).toBeGreaterThan(0);
      const other = document.createElement('input');
      document.body.append(other);
      other.dispatchEvent(new KeyboardEvent('keydown', { key: '1', bubbles: true }));
      expect(asked.map((a) => a.reply)).toEqual([null]);
      other.remove();
      const first = panel.querySelector('.dialogue-options button')!.textContent!.replace(/^1/, '');
      document.body.dispatchEvent(new KeyboardEvent('keydown', { key: '1', bubbles: true }));
      expect(asked.map((a) => a.reply)).toEqual([null, first]);
    });

    it('says the conversation is over only once what ended it has played out', async () => {
      // Requirement: A conversation that has ended (dialogue spec).
      const { game, panel, frame } = talk();
      await answer(turn('Evening.'));
      const now = game.state;
      const state = vi.spyOn(game, 'state', 'get').mockReturnValue({ ...now, cue: { ms: 500, effects: [], hotspot: null } });
      panel.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
      await answer(turn('Let me taste.', { options: [], ended: true }));
      const note = panel.querySelector<HTMLElement>('.dialogue-note')!;
      expect(note.hidden).toBe(true);
      state.mockReturnValue({ ...now, cue: null });
      frame();
      expect(note.hidden).toBe(false);
      expect(note.textContent).toBe(OVER_NOTE);
    });

    it('offers no more replies once the conversation ends', async () => {
      const { game, panel, options, field } = talk();
      const dispatch = vi.spyOn(game, 'dispatch');
      await answer(turn('Evening.'));
      panel.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
      await answer(turn('Fine. Start Friday.', { options: [], ended: true }));
      expect(dispatch).toHaveBeenCalledWith({ type: 'leave' });
      expect(options()).toEqual([]);
      expect(field.closest('form')?.hidden).toBe(true);
    });

    it('keeps the conversation the player walked up to open in the rules, not only on screen', () => {
      // The step that arrives comes with the conversation's start: it must not end it.
      const { game, panel } = talk();
      expect(panel.hidden).toBe(false);
      expect(game.state.talking).toBe('bartender');
    });

    it('tells the session when the character sets off a trigger, and goes on talking', async () => {
      // Dialogue spec, "Objectives and triggers": the rules decide whether it may fire.
      const { game, panel, field } = talk();
      const dispatch = vi.spyOn(game, 'dispatch');
      await answer(turn('Evening.'));
      panel.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
      await answer(turn('That guitar is broken!', { fired: 'saw-guitar' }));
      expect(dispatch).toHaveBeenCalledWith({ type: 'trigger', character: 'bartender', trigger: 'saw-guitar' });
      expect(field.closest('form')?.hidden).toBe(false);
    });

    it("never goes silent when the backend doesn't answer: a line, why, and that it's over", async () => {
      // Dialogue spec, "Never silent while a character holds what you need".
      const { game, panel, options, field } = talk();
      await answer(null);
      expect(panel.querySelector('.dialogue-line')?.textContent).toBe('Bartender seems lost in thought for a moment.');
      const note = panel.querySelector<HTMLElement>('.dialogue-note')!;
      expect(note.hidden).toBe(false);
      expect(note.textContent).toBe(`${FALLBACK_NOTES.offline} ${OVER_NOTE}`);
      expect(panel.classList.contains('over')).toBe(true);
      expect(options()).toEqual([]);
      expect(field.closest('form')?.hidden).toBe(true);
      expect(game.state.talking).toBeUndefined();
    });

    it("says the conversation is over when the character ends it, and why the AI didn't answer", async () => {
      const { panel } = talk();
      await answer(turn('Busy night, kid.', { options: [], ended: true, reason: 'budget' }));
      expect(panel.querySelector('.dialogue-line')?.textContent).toBe('Busy night, kid.');
      expect(panel.querySelector('.dialogue-note')?.textContent).toBe(`${FALLBACK_NOTES.budget} ${OVER_NOTE}`);
    });

    it('shows no note while the AI answers', async () => {
      const { panel } = talk();
      await answer(turn('Evening.'));
      expect(panel.querySelector<HTMLElement>('.dialogue-note')?.hidden).toBe(true);
      expect(panel.classList.contains('over')).toBe(false);
    });

    it('keeps the conversation open with what the character holds when the AI is out for the day', async () => {
      const { game, panel, options, field } = talk();
      vi.spyOn(game, 'offers').mockReturnValue([
        { kind: 'show', item: 'guitar', name: 'Guitar' },
        { kind: 'ask', trigger: 'serve-milk', item: 'glass-of-milk', name: 'Glass of milk' },
      ]);
      const dispatch = vi.spyOn(game, 'dispatch');
      await answer(turn('Busy night, kid.', { options: [], ended: true, reason: 'turns' }));
      expect(panel.querySelector('.dialogue-note')?.textContent).toBe(`${FALLBACK_NOTES.turns} ${OFFERS_NOTE}`);
      expect(options()).toEqual(['1Show: Guitar', '2Ask for: Glass of milk']);
      // Typing would only get the canned line again today.
      expect(field.closest('form')?.hidden).toBe(true);
      expect(game.state.talking).toBe('bartender');
      expect(dispatch).not.toHaveBeenCalledWith({ type: 'leave' });
      panel.dispatchEvent(new KeyboardEvent('keydown', { key: '2', bubbles: true }));
      expect(dispatch).toHaveBeenCalledWith({ type: 'offer', character: 'bartender', trigger: 'serve-milk' });
      // What the offer sets off is said in the drawer, folded to its card until the player moves on.
      expect(panel.hidden).toBe(false);
      expect(panel.classList.contains('over')).toBe(true);
    });

    it('lets the player try again when the AI is only out for a moment', async () => {
      const { game, panel, field } = talk();
      vi.spyOn(game, 'offers').mockReturnValue([{ kind: 'show', item: 'guitar', name: 'Guitar' }]);
      const dispatch = vi.spyOn(game, 'dispatch');
      await answer(turn('Busy night, kid.', { options: [], ended: true, reason: 'unavailable' }));
      expect(field.closest('form')?.hidden).toBe(false);
      panel.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
      expect(dispatch).toHaveBeenCalledWith({ type: 'offer', character: 'bartender', item: 'guitar' });
    });

    it('closes on Leave and on Escape, not on walking away, dropping an answer still on its way', async () => {
      const { game, panel } = talk();
      panel.querySelector<HTMLButtonElement>('.dialogue-leave')!.click();
      expect(panel.hidden).toBe(true);
      await answer(turn('Too late.'));
      // The answer is dropped: the closed panel holds nothing of the talk (nor carries it into the next).
      expect(panel.querySelector('.dialogue-line')?.textContent).toBe('');

      game.dispatch({ type: 'activate', hotspot: 'bartender' });
      game.dispatch({ type: 'tick', dtMs: 100 });
      expect(panel.hidden).toBe(false);
      panel.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
      expect(panel.hidden).toBe(true);

      // Walking away is refused while it is open (dialogue spec, "Leaving and failure").
      game.dispatch({ type: 'activate', hotspot: 'bartender' });
      game.dispatch({ type: 'tick', dtMs: 100 });
      game.dispatch({ type: 'walk', to: { x: 300, y: 580 } });
      game.dispatch({ type: 'tick', dtMs: 100 });
      expect(panel.hidden).toBe(false);
      expect(game.state.talking).toBe('bartender');
    });

    // Issue #606: after a scripted talk line (with or without `chat`), going offline shows the
    // line just said and Leave rather than "seems lost in thought… The conversation is over."
    it('keeps a scripted talk line in the panel when offline instead of showing lost in thought', async () => {
      const scriptedLine = 'First, get a musician into your band. Just the one, for now.';
      for (const effects of [
        [{ chat: 'bartender' }, { say: scriptedLine, by: 'bartender' }, { talk: 'bartender' }],
        [{ say: scriptedLine, by: 'bartender' }, { talk: 'bartender' }],
      ]) {
        container.replaceChildren();
        const given = edited({
          'rooms/pub': (room) => {
            room.hotspots.find((h: { id: string }) => h.id === 'bartender').interactions = [{ verb: 'talk', effects }];
          },
        });
        const { game, ui } = mount({ given, state: { ...newGame(given), room: 'pub' } });
        ui.shown();
        game.dispatch({ type: 'activate', hotspot: 'bartender' });
        while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
        const panel = container.querySelector<HTMLElement>('[role="dialog"]')!;
        expect(panel.hidden).toBe(false);
        expect(panel.querySelector('.dialogue-line')?.textContent).toBe(scriptedLine);

        await answer(turn('', { options: [], ended: true, reason: 'unavailable' }));
        expect(panel.hidden).toBe(false);
        expect(panel.querySelector('.dialogue-line')?.textContent).toBe(scriptedLine);
        expect(panel.querySelector('.dialogue-line')?.textContent).not.toMatch(/lost in thought/i);
        expect(panel.querySelector<HTMLElement>('.dialogue-note')?.hidden).toBe(true);
        expect(panel.querySelector<HTMLFormElement>('.dialogue-own')?.hidden).toBe(true);
        expect(panel.querySelector<HTMLButtonElement>('.dialogue-leave')?.hidden).toBe(false);
        expect(game.state.talking).toBeUndefined();

        panel.querySelector<HTMLButtonElement>('.dialogue-leave')!.click();
        expect(panel.hidden).toBe(true);
      }
    });

    it('keeps the scripted talk line above offline offers when the character holds an offer, and above online opening replies', async () => {
      const scriptedLine = 'Bring me something to play, kid.';
      const given = edited({
        'rooms/pub': (room) => {
          room.hotspots.find((h: { id: string }) => h.id === 'bartender').interactions = [
            {
              verb: 'talk',
              effects: [{ chat: 'bartender' }, { say: scriptedLine, by: 'bartender' }, { talk: 'bartender' }],
            },
          ];
        },
      });
      const { game, ui } = mount({ given, state: { ...newGame(given), room: 'pub' } });
      ui.shown();
      vi.spyOn(game, 'offers').mockReturnValue([{ kind: 'show', item: 'guitar', name: 'Guitar' }]);
      game.dispatch({ type: 'activate', hotspot: 'bartender' });
      while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
      const panel = container.querySelector<HTMLElement>('[role="dialog"]')!;
      await answer(turn('', { options: [], ended: true, reason: 'unavailable' }));
      expect(panel.querySelector('.dialogue-line')?.textContent).toBe(scriptedLine);
      expect(panel.querySelector<HTMLElement>('.dialogue-note')?.hidden).toBe(false);
      expect(panel.querySelector('.dialogue-options')?.textContent).toContain('Show: Guitar');
      panel.querySelector<HTMLButtonElement>('.dialogue-leave')!.click();

      // Online: opening turn keeps the scripted line visible above the suggested replies, and turn 2 replaces it.
      game.dispatch({ type: 'activate', hotspot: 'bartender' });
      while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
      await answer(turn('', { options: [{ text: 'Got it.' }], ended: false }));
      expect(panel.querySelector('.dialogue-line')?.textContent).toBe(scriptedLine);
      expect(panel.querySelector<HTMLElement>('.dialogue-line')?.hidden).toBe(false);
      panel.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
      await answer(turn('Good luck out there.', { options: [], ended: true }));
      expect(panel.querySelector('.dialogue-line')?.textContent).toBe('Good luck out there.');
    });

    it('leaves what the cat has on out of Show, and shows an instant photo as its own picture', async () => {
      const given = edited({
        items: (file) => {
          file.items['flyer'].photo = 'pictures/detectives-office/paw-print.webp';
        },
      });
      const { game, ui } = mount({
        given,
        state: { ...newGame(given), room: 'pub', worn: ['guitar'], inventory: { carried: ['guitar', 'flyer'], pickedUp: ['flyer'] } },
      });
      ui.shown();
      game.dispatch({ type: 'activate', hotspot: 'bartender' });
      while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
      const panel = container.querySelector<HTMLElement>('[role="dialog"]')!;
      await answer(turn('Evening.'));
      panel.querySelector<HTMLButtonElement>('.dialogue-show')!.click();
      const buttons = [...panel.querySelectorAll<HTMLButtonElement>('.dialogue-show-tray button')];
      expect(buttons.map((b) => b.textContent)).toEqual(['Flyer']);
      expect(buttons[0]!.querySelector('img')?.getAttribute('src')).toBe('/pictures/detectives-office/paw-print.webp');
    });

    it('lets the player show a carried item mid-chat via Show, firing its trigger deterministically and playing its line offline', async () => {
      const given = edited({
        characters: (file) => {
          const bartender = file.characters.find((c: { id: string }) => c.id === 'bartender');
          bartender.triggers = [
            {
              id: 'saw-guitar',
              condition: 'the cat showed you his guitar',
              when: [{ has: 'guitar' }],
              onFire: [{ effects: [{ set: 'saw-it', to: true }] }],
              line: 'Nice axe, kid.',
              useItem: 'guitar',
            },
          ];
        },
      });
      const { game, ui } = mount({
        given,
        state: { ...newGame(given), room: 'pub', inventory: { carried: ['guitar', 'flyer'], pickedUp: ['flyer'] } },
      });
      ui.shown();
      game.dispatch({ type: 'activate', hotspot: 'bartender' });
      while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
      const panel = container.querySelector<HTMLElement>('[role="dialog"]')!;
      await answer(turn('Evening.'));

      const showBtn = panel.querySelector<HTMLButtonElement>('.dialogue-show')!;
      const tray = panel.querySelector<HTMLElement>('.dialogue-show-tray')!;
      expect(showBtn.hidden).toBe(false);
      expect(tray.hidden).toBe(true);

      // Opening and closing with Escape keeps the conversation open.
      showBtn.click();
      expect(tray.hidden).toBe(false);
      panel.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
      expect(tray.hidden).toBe(true);
      expect(panel.hidden).toBe(false);

      // Showing an unrelated item does not fire any trigger, and tells the backend.
      showBtn.click();
      const itemButtons = () => [...tray.querySelectorAll<HTMLButtonElement>('button')];
      expect(itemButtons().map((b) => b.textContent)).toEqual(['Guitar', 'Flyer']);
      itemButtons()[1]!.click();
      expect(tray.hidden).toBe(true);
      expect(game.state.flags['saw-it']).toBeUndefined();
      expect(asked.at(-1)).toEqual({ character: 'bartender', reply: null, carrying: ['guitar', 'flyer'], showing: 'Flyer' });
      await answer(turn('Not my kind of flyer.'));
      expect(panel.querySelector('.dialogue-line')?.textContent).toBe('Not my kind of flyer.');

      // Showing a matching item fires deterministically even with the backend offline, playing the trigger's line.
      showBtn.click();
      itemButtons()[0]!.click();
      expect(game.state.flags['saw-it']).toBe(true);
      expect(game.state.fired).toEqual(['bartender/saw-guitar']);
      expect(asked.at(-1)).toEqual({
        character: 'bartender',
        reply: null,
        carrying: ['guitar', 'flyer'],
        showing: 'Guitar',
        fired: 'saw-guitar',
      });
      await answer(null);
      expect(panel.querySelector('.dialogue-line')?.textContent).toBe('Nice axe, kid.');
      expect(panel.querySelector('.dialogue-said')?.textContent).toBe('(Shows: Guitar)');
      expect(showBtn.hidden).toBe(true);
    });

    it('still shows the reaction when a shown item trigger ends the conversation', async () => {
      const given = edited({
        characters: (file) => {
          const bartender = file.characters.find((c: { id: string }) => c.id === 'bartender');
          bartender.triggers = [
            {
              id: 'show-door',
              condition: 'the cat showed you his guitar',
              when: [{ has: 'guitar' }],
              // Moving the player ends the active talk during `show` dispatch.
              onFire: [{ effects: [{ show: 'player', at: { x: 200, y: 580 } }] }],
              line: 'Right, out you go!',
              useItem: 'guitar',
            },
          ];
        },
      });
      const { game, ui } = mount({
        given,
        state: { ...newGame(given), room: 'pub', inventory: { carried: ['guitar'], pickedUp: [] } },
      });
      ui.shown();
      game.dispatch({ type: 'activate', hotspot: 'bartender' });
      while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
      const panel = container.querySelector<HTMLElement>('[role="dialog"]')!;
      await answer(turn('Evening.'));

      panel.querySelector<HTMLButtonElement>('.dialogue-show')!.click();
      panel.querySelector<HTMLButtonElement>('.dialogue-show-tray button')!.click();
      expect(game.state.talking).toBeUndefined();
      expect(panel.hidden).toBe(false);
      expect(asked.at(-1)).toEqual({
        character: 'bartender',
        reply: null,
        carrying: ['guitar'],
        showing: 'Guitar',
        fired: 'show-door',
      });
      await answer(null);
      expect(panel.hidden).toBe(false);
      expect(panel.querySelector('.dialogue-line')?.textContent).toBe('Right, out you go!');
      expect(panel.querySelector('.dialogue-note')?.textContent).toContain(OVER_NOTE);
    });

    it('does what using the item on the character does, when nothing they would say answers it', async () => {
      // Requirement: Never silent while a character holds what you need.
      const { game, panel } = talk();
      vi.spyOn(game, 'offers').mockReturnValue([{ kind: 'show', item: 'guitar', name: 'Guitar' }]);
      const dispatch = vi.spyOn(game, 'dispatch');
      await answer(turn('Evening.'));
      const before = asked.length;
      panel.querySelector<HTMLButtonElement>('.dialogue-show')!.click();
      panel.querySelector<HTMLButtonElement>('.dialogue-show-tray button')!.click();
      expect(dispatch).toHaveBeenCalledWith({ type: 'offer', character: 'bartender', item: 'guitar' });
      // It is played, not asked of the character.
      expect(asked).toHaveLength(before);
    });

    it('lets Show mid-chat complete an engine show-deal, sending give:<deal> and playing gives.line offline', async () => {
      const given = edited({
        characters: (file) => {
          const bartender = file.characters.find((c: { id: string }) => c.id === 'bartender');
          bartender.deals = [
            {
              id: 'show-axe',
              asks: 'proof you carry a real instrument',
              judge: 'engine',
              show: ['guitar'],
              gives: {
                effects: [{ set: 'deal-done', to: true }],
                line: 'Now that is a proper instrument — deal!',
              },
              done: 'You accepted the deal.',
            },
            {
              id: 'other-deal',
              asks: 'a word of praise from the mayor',
              requires: [{ flag: 'never-set' }],
              notYet: [{ text: 'Still waiting on the other matter.' }],
              judge: 'model',
              say: 'The mayor sends regards.',
              gives: { effects: [], line: 'Good enough.' },
            },
          ];
        },
      });
      const { game, ui } = mount({
        given,
        state: { ...newGame(given), room: 'pub', inventory: { carried: ['guitar'], pickedUp: [] } },
      });
      ui.shown();
      game.dispatch({ type: 'activate', hotspot: 'bartender' });
      while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
      const panel = container.querySelector<HTMLElement>('[role="dialog"]')!;
      await answer(turn('Evening.'));

      panel.querySelector<HTMLButtonElement>('.dialogue-show')!.click();
      panel.querySelector<HTMLButtonElement>('.dialogue-show-tray button')!.click();
      expect(game.state.flags['deal-done']).toBe(true);
      expect(game.state.fired).toContain('bartender/show-axe');
      expect(asked.at(-1)).toEqual({
        character: 'bartender',
        reply: null,
        carrying: ['guitar'],
        showing: 'Guitar',
        fired: 'give:show-axe',
      });
      // Offline: plays the deal's gives.line, NOT the other stated deal's notYet line.
      await answer(turn('Canned line.', { options: [], ended: true, reason: 'turns' }));
      expect(panel.querySelector('.dialogue-line')?.textContent).toBe('Now that is a proper instrument — deal!');
      expect(panel.querySelector('.dialogue-said')?.textContent).toBe('(Shows: Guitar)');
    });

    it("says what a show sets off after the character's line for it, in the order it plays", async () => {
      const given = edited({
        characters: (file) => {
          const bartender = file.characters.find((c: { id: string }) => c.id === 'bartender');
          bartender.triggers = [
            {
              id: 'show-map',
              condition: 'the cat showed you his guitar',
              when: [{ has: 'guitar' }],
              onFire: [{ effects: [{ say: 'Thanks! Now I can play.' }, { say: 'Not on my watch.', by: 'bartender' }] }],
              line: 'Hand it here. Lovely strings.',
              useItem: 'guitar',
            },
          ];
        },
      });
      const { game, ui } = mount({
        given,
        state: { ...newGame(given), room: 'pub', inventory: { carried: ['guitar'], pickedUp: [] } },
      });
      ui.shown();
      game.dispatch({ type: 'activate', hotspot: 'bartender' });
      while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
      const panel = container.querySelector<HTMLElement>('[role="dialog"]')!;
      await answer(turn('Evening.'));
      const talk = () =>
        [...panel.querySelectorAll<HTMLElement>('.dialogue-log li, .dialogue-said, .dialogue-line')]
          .filter((e) => !e.hidden && e.textContent)
          .map((e) => e.textContent);

      panel.querySelector<HTMLButtonElement>('.dialogue-show')!.click();
      panel.querySelector<HTMLButtonElement>('.dialogue-show-tray button')!.click();
      // The cat's thanks, and what plays after it, wait for the bartender's line.
      for (let i = 0; i < 100; i += 1) game.dispatch({ type: 'tick', dtMs: 100 });
      expect(talk()).toEqual(['Evening.', '(Shows: Guitar)', '…']);
      await answer(turn('Hand it here. Lovely strings, son.'));
      expect(talk()).toEqual([
        'Evening.',
        '(Shows: Guitar)',
        'Hand it here. Lovely strings, son.',
        'Thanks! Now I can play.',
        'Not on my watch.',
      ]);
    });

    it("ticks a goal a show reaches once the character's line for it is up, not before", async () => {
      const given = edited({
        characters: (file) => {
          const bartender = file.characters.find((c: { id: string }) => c.id === 'bartender');
          bartender.triggers = [
            {
              id: 'show-guitar',
              condition: 'the cat showed you his guitar',
              when: [{ has: 'guitar' }],
              onFire: [{ effects: [{ reachGoal: 'job' }] }],
              line: 'Hand it here. Lovely strings.',
              useItem: 'guitar',
            },
          ];
        },
      });
      localStorage.setItem(GOALS_OPEN_KEY, 'folded');
      const { game, ui } = mount({
        given,
        state: { ...newGame(given), room: 'pub', inventory: { carried: ['guitar'], pickedUp: [] } },
      });
      ui.shown();
      game.dispatch({ type: 'activate', hotspot: 'bartender' });
      while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
      const panel = container.querySelector<HTMLElement>('[role="dialog"]')!;
      await answer(turn('Evening.'));
      const header = container.querySelector<HTMLButtonElement>('.goals-toggle')!;
      const ticked = () => [...container.querySelectorAll<HTMLInputElement>('.goals-list input:checked')].length;

      panel.querySelector<HTMLButtonElement>('.dialogue-show')!.click();
      panel.querySelector<HTMLButtonElement>('.dialogue-show-tray button')!.click();
      // Reached already, but the bartender hasn't said so: the panel stays folded, nothing ticked.
      expect(game.state.goals).toContain('job');
      expect(header.getAttribute('aria-expanded')).toBe('false');
      expect(ticked()).toBe(0);
      await answer(turn('Hand it here. Lovely strings, son.'));
      // Her line is up: the panel opens for a moment, the goal ticked.
      expect(header.getAttribute('aria-expanded')).toBe('true');
      expect(ticked()).toBe(1);
    });
  });
});
