import { afterEach, describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../src/app/session';
import { loadContent } from '../../src/content';
import { fromSave, newGame, toSave } from '../../src/domain';
import type { DialogueBackend } from '../../src/presentation/ui/dialogue';
import { createProgress } from '../../src/presentation/ui/progress';
import { createWeekResultsView } from '../../src/presentation/ui/weekResults';
import { files } from './fixtures/content';

type Json = Record<string, any>;

function makeContent() {
  const json: Json = structuredClone(files);
  json['content/stats.json'].stats.push({ id: 'music', name: 'Music', start: 50 });
  const sign = json['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'sign');
  sign.interactions = [{ verb: 'look', effects: [{ say: 'Action.' }] }];
  json['content/rooms/street.json'].hotspots.push({
    id: 'stage',
    name: 'Show Stage',
    verb: 'Play',
    target: { node: 'stage' },
    walkTo: { x: 200, y: 520 },
    interactions: [{ verb: 'look', effects: [{ say: 'Show!' }] }],
  });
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

    // 2 actions -> show due
    session.dispatch({ type: 'activate', hotspot: 'sign' });
    arrive(session);
    expect(weekEl.textContent).toBe('Week 1 · 1 action left');

    session.dispatch({ type: 'activate', hotspot: 'sign' });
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
});
