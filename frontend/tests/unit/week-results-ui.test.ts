import { afterEach, describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../src/app/session';
import { loadContent } from '../../src/content';
import { type Content, fromSave, newGame, partId, toSave } from '../../src/domain';
import type { DialogueBackend } from '../../src/presentation/ui/dialogue';
import { createProgress } from '../../src/presentation/ui/progress';
import { createWeekResultsView } from '../../src/presentation/ui/weekResults';
import { files } from './fixtures/content';

type Json = Record<string, any>;

function makeContent() {
  const json: Json = structuredClone(files);
  json['content/stats.json'].stats.push({ id: 'music', name: 'Music', start: 50 });
  const sign = json['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'sign');
  sign.interactions = [{ verb: 'look', effects: [{ say: 'Just scenery.' }] }];
  json['content/rooms/street.json'].hotspots.push(
    {
      id: 'busk',
      name: 'Busk corner',
      verb: 'Busk',
      target: { node: 'busk' },
      walkTo: { x: 180, y: 520 },
      interactions: [{ verb: 'look', effects: [{ say: 'Busked!' }, { changeStat: 'fame', by: 1 }] }],
    },
    {
      id: 'stage',
      name: 'Show Stage',
      verb: 'Play',
      target: { node: 'stage' },
      walkTo: { x: 200, y: 520 },
      interactions: [{ verb: 'look', effects: [{ say: 'Show!' }, { changeStat: 'fame', by: 5 }] }],
    },
  );
  json['content/weeks.json'] = {
    actions: 2,
    show: { room: 'street', hotspot: 'stage' },
    from: { act: json['content/acts.json'].acts[0].id },
    nudge: 'Showtime at the stage!',
    director: {
      scores: ['music'],
      maxSwing: 10,
      maxLeaves: 1,
      maxJoins: 1,
      maxMoves: 2,
      minBand: 0,
    },
  };
  return loadContent(json);
}

function arrive(session: GameSession) {
  for (let i = 0; i < 2000 && (session.state.walk || session.state.cue); i++) {
    session.dispatch({ type: 'tick', dtMs: 50 });
  }
}

describe('week results UI and goals week status (#570, #571)', () => {
  afterEach(() => document.body.replaceChildren());

  it('shows actions left, nudges when due, opens Week Results dialog, and dismisses cleanly', async () => {
    const content = makeContent();
    const saved: unknown[] = [];
    const session = new GameSession(content, newGame(content), { save: async (s) => void saved.push(s) });
    const directWeek = vi.fn().mockResolvedValue({
      moves: [{ kind: 'swing', stat: 'music', by: 8 }],
      news: ['The crowd loved your set.'],
    });
    const backend: DialogueBackend = { turn: async () => null, directWeek };

    const progress = createProgress(document, session);
    const view = createWeekResultsView(document, session, backend);
    document.body.append(progress.goals, view.element);

    const weekEl = progress.goals.querySelector('.goals-week')!;
    expect(weekEl.textContent).toBe('Week 1 · 2 actions left');
    expect(view.open()).toBe(false);

    // Looking at scenery does not burn an action.
    session.dispatch({ type: 'activate', hotspot: 'sign' });
    arrive(session);
    expect(weekEl.textContent).toBe('Week 1 · 2 actions left');

    // 2 busking actions -> show due
    session.dispatch({ type: 'activate', hotspot: 'busk' });
    arrive(session);
    expect(weekEl.textContent).toBe('Week 1 · 1 action left');

    session.dispatch({ type: 'activate', hotspot: 'busk' });
    arrive(session);
    expect(weekEl.textContent).toBe('Week 1 · Show due!');
    expect(weekEl.classList.contains('goals-week-due')).toBe(true);
    expect(progress.goals.textContent).toContain('Showtime at the stage!');

    // Play the show -> calls director and opens Week 1 Results
    session.dispatch({ type: 'activate', hotspot: 'stage' });
    arrive(session);
    await vi.waitFor(() => expect(view.element.querySelector('.week-results-item')?.textContent).toBe('The crowd loved your set.'));
    expect(directWeek).toHaveBeenCalledTimes(1);
    expect(view.open()).toBe(true);
    expect(view.element.querySelector('.week-results-title')?.textContent).toBe('Week 1 Results');
    expect(session.state.stats.music).toBe(58);
    expect(session.state.week).toBe(2);

    // Reloading before dismissal re-shows the saved news WITHOUT calling directWeek again!
    const snapshot = { ...toSave(session.state, content), savedAt: '2026-12-07T00:00:00.000Z' };
    const reloaded = new GameSession(content, fromSave(snapshot, content), { save: async () => {} });
    const directWeek2 = vi.fn();
    const view2 = createWeekResultsView(document, reloaded, { turn: async () => null, directWeek: directWeek2 });
    document.body.append(view2.element);
    expect(view2.open()).toBe(true);
    expect(view2.element.querySelector('.week-results-item')?.textContent).toBe('The crowd loved your set.');
    expect(directWeek2).not.toHaveBeenCalled();

    // Clicking Start Week 2 closes the dialog
    view.element.querySelector<HTMLButtonElement>('.week-results-close')!.click();
    expect(view.open()).toBe(false);
    expect(weekEl.textContent).toBe('Week 2 · 2 actions left');
  });

  it("asks the director with the world's lines that hold now, and only those", async () => {
    // Dialogue spec, "The game says what applies": a plan without them would leave the backend with none.
    const content: Content = {
      ...makeContent(),
      says: [
        { text: 'It is pouring.', when: [{ flag: 'raining' }] },
        { text: 'It is dry.', when: [{ not: { flag: 'raining' } }] },
      ],
    };
    const raining = { ...newGame(content), flags: { raining: true } };
    const session = new GameSession(content, raining, { save: async () => {} });
    const directWeek = vi.fn().mockResolvedValue(null);
    createWeekResultsView(document, session, { turn: async () => null, directWeek });
    session.dispatch({ type: 'activate', hotspot: 'stage' });
    arrive(session);
    expect(directWeek).toHaveBeenCalledTimes(1);
    expect(directWeek.mock.calls[0]![1].plan).toEqual({ says: [partId([{ flag: 'raining' }])] });
  });

  it('resumes asking the director on reload without re-running show effects', async () => {
    const content = makeContent();
    const pending = new Promise<null>(() => {}); // never resolves before "reload"
    const session = new GameSession(content, newGame(content, 42), { save: async () => {} });
    const view = createWeekResultsView(document, session, { turn: async () => null, directWeek: () => pending });
    document.body.append(view.element);

    // Play the show -> fame +5, enters asking state.
    session.dispatch({ type: 'activate', hotspot: 'stage' });
    arrive(session);
    expect(session.state.weekClosing?.status).toBe('asking');
    expect(session.state.stats.fame).toBe(5);
    expect(view.open()).toBe(true);

    // Reload mid-flight: new session from saved asking state, mounted with a working backend.
    const snapshot = { ...toSave(session.state, content), savedAt: '2026-12-07T00:00:00.000Z' };
    const reloaded = new GameSession(content, fromSave(snapshot, content), { save: async () => {} });
    const retryDirector = vi.fn().mockResolvedValue({
      moves: [{ kind: 'swing', stat: 'music', by: 6 }],
      news: ['Recovered smoothly after reload.'],
    });
    const view2 = createWeekResultsView(document, reloaded, { turn: async () => null, directWeek: retryDirector });
    document.body.append(view2.element);

    await vi.waitFor(() =>
      expect(view2.element.querySelector('.week-results-item')?.textContent).toBe('Recovered smoothly after reload.'),
    );
    expect(retryDirector).toHaveBeenCalledTimes(1);
    expect(reloaded.state.week).toBe(2);
    expect(reloaded.state.stats.fame).toBe(5); // show's +5 fame was NOT applied a second time
    expect(reloaded.state.stats.music).toBe(56);
  });

  it('updates the week action counter when showing an item in chat', () => {
    const json: Json = structuredClone(files);
    json['content/rooms/street.json'].hotspots.push(
      {
        id: 'busker-spot',
        name: 'Busker',
        verb: 'Talk to',
        target: { entity: 'busker', at: { x: 180, y: 520 } },
        walkTo: { x: 160, y: 520 },
        interactions: [{ verb: 'talk', effects: [{ talk: 'busker' }] }],
      },
      {
        id: 'stage',
        name: 'Show Stage',
        verb: 'Play',
        target: { node: 'stage' },
        walkTo: { x: 200, y: 520 },
        interactions: [{ verb: 'look', effects: [{ say: 'Show!' }] }],
      },
    );
    json['content/weeks.json'] = {
      actions: 3,
      show: { room: 'street', hotspot: 'stage' },
      from: { act: json['content/acts.json'].acts[0].id },
      nudge: 'Showtime!',
    };
    const content = loadContent(json);
    const session = new GameSession(content, newGame(content), { save: async () => {} });
    const progress = createProgress(document, session);
    document.body.append(progress.goals);

    const weekEl = progress.goals.querySelector('.goals-week')!;
    expect(weekEl.textContent).toBe('Week 1 · 3 actions left');

    session.dispatch({ type: 'activate', hotspot: 'busker-spot' });
    arrive(session);
    expect(weekEl.textContent).toBe('Week 1 · 2 actions left');

    session.dispatch({ type: 'show', character: 'busker', item: 'guitar' });
    expect(weekEl.textContent).toBe('Week 1 · 1 action left');
  });
});
