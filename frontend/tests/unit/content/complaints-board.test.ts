import { describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../../src/app/session';
import { loadContent } from '../../../src/content';
import {
  COMPLAINT_SLIPS,
  COMPLAINTS_LYRICS_REWARD,
  COMPLAINTS_PUNCHLINE,
  COMPLAINTS_SOLVED_LINES,
  type Command,
  evaluateComplaintVerse,
  type GameEvent,
  type GameState,
  isTownClockPaused,
  newGame,
  type RoomId,
  statValue,
} from '../../../src/domain';
import { createComplaintsBoardView } from '../../../src/presentation/ui/complaintsBoard';
import { apply } from '../../../src/rules';

const content = loadContent();

function act2Lobby(more: Partial<GameState> = {}): GameState {
  const base = newGame(content);
  return {
    ...base,
    act: '2',
    day: 2,
    room: 'gutter-lobby' as RoomId,
    at: { ...content.rooms['gutter-lobby']!.start },
    visited: [...new Set([...base.visited, 'gutter-lobby'])],
    ...more,
  };
}

function play(state: GameState, commands: readonly Command[]) {
  const events: GameEvent[] = [];
  const said: string[] = [];
  const take = (step: { state: GameState; events: GameEvent[] }) => {
    events.push(...step.events);
    for (const e of step.events) if (e.type === 'said') said.push(e.line);
    state = step.state;
  };
  for (const command of commands) {
    take(apply(content, state, command));
    for (let i = 0; (state.walk || state.cue) && i < 4000; i++) {
      take(apply(content, state, { type: 'tick', dtMs: 50 }));
    }
  }
  return { state, events, said };
}

describe('evaluateComplaintVerse (domain/complaints.ts)', () => {
  it('defines all 6 complaint slips from gutter-lobby', () => {
    expect(COMPLAINT_SLIPS.map((s) => s.id)).toEqual([
      'flat-2',
      'flat-1',
      'flat-5',
      'boiler-room',
      'flat-3',
      'flat-6',
    ]);
  });

  it('returns empty state when no slips are placed', () => {
    const res = evaluateComplaintVerse([null, null, null]);
    expect(res.status).toBe('empty');
    expect(res.solved).toBe(false);
    expect(res.qualityLevel).toBe(0);
    expect(res.rhymeMatch).toEqual(['none', 'none', 'none']);
    expect(res.vibeLabel).toMatch(/pick 3/i);
  });

  it('returns incomplete state for 1 or 2 slips with rhyme highlights', () => {
    const one = evaluateComplaintVerse(['flat-2', null, null]);
    expect(one.status).toBe('incomplete');
    expect(one.rhymeMatch).toEqual(['match', 'none', 'none']);
    expect(one.solved).toBe(false);

    const twoMatch = evaluateComplaintVerse(['flat-2', 'flat-5', null]);
    expect(twoMatch.status).toBe('incomplete');
    expect(twoMatch.rhymeMatch).toEqual(['match', 'match', 'none']);
    expect(twoMatch.vibeLabel).toMatch(/nice rhyme/i);

    const twoClash = evaluateComplaintVerse(['flat-1', 'boiler-room', null]);
    expect(twoClash.status).toBe('incomplete');
    expect(twoClash.rhymeMatch).toEqual(['clash', 'clash', 'none']);
    expect(twoClash.vibeLabel).toMatch(/needs a rhyme/i);
  });

  it('returns clunky when 0 or 1 lines share the -ee rhyme', () => {
    const none = evaluateComplaintVerse(['flat-1', 'boiler-room', 'flat-6']);
    expect(none.status).toBe('clunky');
    expect(none.qualityLevel).toBe(1);
    expect(none.rhymeMatch).toEqual(['clash', 'clash', 'clash']);
    expect(none.vibeLabel).toMatch(/clunks/i);
    expect(none.solved).toBe(false);

    const single = evaluateComplaintVerse(['flat-2', 'flat-1', 'boiler-room']);
    expect(single.status).toBe('clunky');
    expect(single.rhymeMatch).toEqual(['match', 'clash', 'clash']);
  });

  it('returns mixed-rhyme and calls out the clashing word when 2 of 3 rhyme', () => {
    const res = evaluateComplaintVerse(['flat-2', 'flat-1', 'flat-5']);
    expect(res.status).toBe('mixed-rhyme');
    expect(res.qualityLevel).toBe(2);
    expect(res.rhymeMatch).toEqual(['match', 'clash', 'match']);
    expect(res.vibeLabel).toMatch(/one line clashes/i);
    expect(res.feedback).toMatch(/boot/i);
    expect(res.solved).toBe(false);
  });

  it('returns out-of-order with specific narrative critique when all 3 rhyme but order is wrong', () => {
    const flat3First = evaluateComplaintVerse(['flat-3', 'flat-2', 'flat-5']);
    expect(flat3First.status).toBe('out-of-order');
    expect(flat3First.qualityLevel).toBe(3);
    expect(flat3First.rhymeMatch).toEqual(['match', 'match', 'match']);
    expect(flat3First.vibeLabel).toMatch(/wrong order/i);
    expect(flat3First.feedback).toMatch(/Flat 3.*Flat 2/i);
    expect(flat3First.solved).toBe(false);

    const flat5Early = evaluateComplaintVerse(['flat-2', 'flat-5', 'flat-3']);
    expect(flat5Early.status).toBe('out-of-order');
    expect(flat5Early.feedback).toMatch(/Flat 5.*both of you/i);
    expect(flat5Early.solved).toBe(false);
  });

  it('returns hit and solved: true only for [flat-2, flat-3, flat-5]', () => {
    const res = evaluateComplaintVerse(['flat-2', 'flat-3', 'flat-5']);
    expect(res.status).toBe('hit');
    expect(res.qualityLevel).toBe(4);
    expect(res.rhymeMatch).toEqual(['match', 'match', 'match']);
    expect(res.vibeLabel).toMatch(/hit verse/i);
    expect(res.feedback).toBe('');
    expect(res.solved).toBe(true);
  });
});

describe('Complaints corkboard rules (apply.ts)', () => {
  it('opens the corkboard in Act 2, pauses the town clock, and blocks room input while open', () => {
    const { state, events } = play(act2Lobby(), [{ type: 'activate', hotspot: 'complaints' }]);
    expect(state.complaintsBoard).toBeDefined();
    expect(events.some((e) => e.type === 'complaintsBoardShown')).toBe(true);
    expect(isTownClockPaused(state)).toBe(true);

    // Room input is ignored while open.
    const walked = apply(content, state, { type: 'walk', to: { x: 0, y: -1 } });
    expect(walked.state).toBe(state);
    expect(walked.events).toEqual([]);
  });

  it('rejects unsolved submissions and closes cleanly on closeComplaintsBoard', () => {
    const opened = play(act2Lobby(), [{ type: 'activate', hotspot: 'complaints' }]).state;
    const wrong = apply(content, opened, {
      type: 'solveComplaintsBoard',
      slots: ['flat-3', 'flat-2', 'flat-5'],
    });
    expect(wrong.state).toBe(opened);
    expect(wrong.events).toEqual([]);

    const closed = apply(content, opened, { type: 'closeComplaintsBoard' });
    expect(closed.state.complaintsBoard).toBeUndefined();
    expect(closed.events).toEqual([{ type: 'complaintsBoardClosed', solved: false }]);
  });

  it('awards +250 lyrics, sets flags, and plays the singing celebration on solve', () => {
    const start = act2Lobby();
    const opened = play(start, [{ type: 'activate', hotspot: 'complaints' }]).state;
    const { state, events, said } = play(opened, [
      { type: 'solveComplaintsBoard', slots: ['flat-2', 'flat-3', 'flat-5'] },
    ]);

    expect(state.complaintsBoard).toBeUndefined();
    expect(events.some((e) => e.type === 'complaintsBoardSolved')).toBe(true);
    expect(events.some((e) => e.type === 'complaintsBoardClosed' && e.solved)).toBe(true);
    expect(state.flags['verse-right']).toBe(true);
    expect(state.flags['complaints-sung']).toBe(true);
    expect(state.flags['pinned-flat-2']).toBe(true);
    expect(state.flags['pinned-flat-3']).toBe(true);
    expect(state.flags['pinned-flat-5']).toBe(true);
    expect(statValue(content, state, 'lyrics') - statValue(content, start, 'lyrics')).toBe(
      COMPLAINTS_LYRICS_REWARD,
    );
    expect(said).toEqual([...COMPLAINTS_SOLVED_LINES]);
  });
});

describe('ComplaintsBoardView DOM & pointer interactions', () => {
  function mountOpenBoard() {
    const session = new GameSession(content, act2Lobby(), { save: async () => {} });
    const click = vi.fn();
    const view = createComplaintsBoardView(document, session, { click });
    document.body.append(view.element);
    session.dispatch({ type: 'openComplaintsBoard' });
    return { session, view, click };
  }

  it('renders 6 slips, 3 empty slots, fixed punchline, and updates live feedback on click', () => {
    const { view } = mountOpenBoard();
    expect(view.open()).toBe(true);
    expect(view.element.querySelectorAll('[data-board-slip]')).toHaveLength(6);
    expect(view.element.querySelectorAll('[data-slot]')).toHaveLength(3);
    expect(view.element.textContent).toContain(COMPLAINTS_PUNCHLINE);

    // Click 3 slips with one clashing rhyme: flat-2, flat-1, flat-5.
    view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-2"]')!.click();
    view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-1"]')!.click();
    view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-5"]')!.click();

    const pill = view.element.querySelector('.complaints-vibe-pill')!;
    expect(pill.textContent).toMatch(/one line clashes/i);

    const marks = [...view.element.querySelectorAll<HTMLElement>('.complaints-rhyme-word')];
    expect(marks.map((m) => [m.textContent, m.dataset.rhyme])).toEqual([
      ['tea', 'match'],
      ['boot', 'clash'],
      ['be', 'match'],
    ]);

    view.element.remove();
  });

  it('keeps slips intact and shows critique when Try singing it is clicked on an unsolved verse', () => {
    const { session, view } = mountOpenBoard();
    // Place in wrong order: flat-3, flat-2, flat-5.
    view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-3"]')!.click();
    view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-2"]')!.click();
    view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-5"]')!.click();

    const singBtn = view.element.querySelector<HTMLButtonElement>('.complaints-sing')!;
    singBtn.click();

    // Board stays open and slips are NOT reset.
    expect(view.open()).toBe(true);
    expect(session.state.complaintsBoard).toBeDefined();
    expect(view.element.querySelectorAll('[data-slot-slip]')).toHaveLength(3);
    const critique = view.element.querySelector<HTMLElement>('.complaints-critique')!;
    expect(critique.hidden).toBe(false);
    expect(critique.textContent).toMatch(/Flat 3.*Flat 2/i);

    // Swap Line 1 (flat-3) and Line 2 (flat-2) by clicking both slots.
    view.element.querySelector<HTMLButtonElement>('[data-slot="0"] .complaints-slot-btn')!.click();
    view.element.querySelector<HTMLButtonElement>('[data-slot="1"] .complaints-slot-btn')!.click();

    expect(view.element.querySelector('.complaints-vibe-pill')!.textContent).toMatch(/hit verse/i);
    // The right verse gets no box of words under it.
    expect(critique.hidden).toBe(true);

    // Now singing solves and closes the board!
    singBtn.click();
    expect(view.open()).toBe(false);
    expect(session.state.flags['verse-right']).toBe(true);
    expect(session.state.flags['complaints-sung']).toBe(true);

    view.element.remove();
  });

  it('supports removing individual slips, clearing the strip, and Escape / Leave dismissal', () => {
    const { session, view } = mountOpenBoard();
    view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-2"]')!.click();
    view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-3"]')!.click();
    expect(view.element.querySelectorAll('[data-slot-slip]')).toHaveLength(2);

    // Remove Line 1.
    view.element.querySelector<HTMLButtonElement>('[data-remove-slot="0"]')!.click();
    expect(view.element.querySelectorAll('[data-slot-slip]')).toHaveLength(1);
    expect(
      view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-2"]')!.disabled,
    ).toBe(false);

    // Clear strip.
    view.element.querySelector<HTMLButtonElement>('.complaints-clear')!.click();
    expect(view.element.querySelectorAll('[data-slot-slip]')).toHaveLength(0);

    // Escape closes the board.
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    expect(view.open()).toBe(false);
    expect(session.state.complaintsBoard).toBeUndefined();

    view.element.remove();
  });

  it('supports pointer drag-and-drop from board to slot, slot to slot swap, and slot back to board', () => {
    const { view } = mountOpenBoard();
    const slip2 = view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-2"]')!;
    const slot1 = view.element.querySelector<HTMLElement>('[data-slot="1"]')!;
    const cork = view.element.querySelector<HTMLElement>('.complaints-cork')!;

    // jsdom does not implement layout hit-testing, so mock elementFromPoint for the drop target.
    const originalElementFromPoint = document.elementFromPoint;
    let hitTarget: Element | null = slot1;
    document.elementFromPoint = () => hitTarget;

    try {
      // 1. Drag flat-2 from board onto Line 2 (slot 1).
      slip2.dispatchEvent(
        new MouseEvent('pointerdown', { button: 0, clientX: 10, clientY: 10, bubbles: true }),
      );
      document.dispatchEvent(
        new MouseEvent('pointermove', { clientX: 40, clientY: 40, bubbles: true }),
      );
      document.dispatchEvent(
        new MouseEvent('pointerup', { clientX: 40, clientY: 40, bubbles: true }),
      );

      expect(
        view.element.querySelector('[data-slot="1"] [data-slot-slip]')?.getAttribute('data-slot-slip'),
      ).toBe('flat-2');

      // 2. Drag flat-2 from slot 1 to slot 0.
      const slot0 = view.element.querySelector<HTMLElement>('[data-slot="0"]')!;
      hitTarget = slot0;
      const placedSlip = view.element.querySelector<HTMLElement>('[data-slot="1"] [data-slot-slip]')!;
      placedSlip.dispatchEvent(
        new MouseEvent('pointerdown', { button: 0, clientX: 20, clientY: 20, bubbles: true }),
      );
      document.dispatchEvent(
        new MouseEvent('pointermove', { clientX: 60, clientY: 60, bubbles: true }),
      );
      document.dispatchEvent(
        new MouseEvent('pointerup', { clientX: 60, clientY: 60, bubbles: true }),
      );

      expect(
        view.element.querySelector('[data-slot="0"] [data-slot-slip]')?.getAttribute('data-slot-slip'),
      ).toBe('flat-2');
      expect(view.element.querySelector('[data-slot="1"] [data-slot-slip]')).toBeNull();

      // 3. Drag flat-2 from slot 0 back onto the corkboard to remove it.
      hitTarget = cork;
      const movedSlip = view.element.querySelector<HTMLElement>('[data-slot="0"] [data-slot-slip]')!;
      movedSlip.dispatchEvent(
        new MouseEvent('pointerdown', { button: 0, clientX: 20, clientY: 20, bubbles: true }),
      );
      document.dispatchEvent(
        new MouseEvent('pointermove', { clientX: 80, clientY: 20, bubbles: true }),
      );
      document.dispatchEvent(
        new MouseEvent('pointerup', { clientX: 80, clientY: 20, bubbles: true }),
      );

      expect(view.element.querySelectorAll('[data-slot-slip]')).toHaveLength(0);
    } finally {
      document.elementFromPoint = originalElementFromPoint;
      view.element.remove();
    }
  });
});
