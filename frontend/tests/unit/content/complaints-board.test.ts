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
  it('defines all 8 complaint slips including the Flat 4 decoy and hallway slip', () => {
    expect(COMPLAINT_SLIPS.map((s) => s.id)).toEqual([
      'flat-2',
      'flat-1',
      'flat-5',
      'boiler-room',
      'flat-4',
      'hallway',
      'flat-3',
      'flat-6',
    ]);
  });

  it('returns empty state with neutral count and no premature feedback', () => {
    const res = evaluateComplaintVerse([null, null, null]);
    expect(res.status).toBe('empty');
    expect(res.solved).toBe(false);
    expect(res.vibeLabel).toBe('0 / 3 lines');
    expect(res.feedback).toBe('');
  });

  it('returns incomplete state with neutral count for 1 or 2 slips', () => {
    const one = evaluateComplaintVerse(['flat-2', null, null]);
    expect(one.status).toBe('incomplete');
    expect(one.vibeLabel).toBe('1 / 3 lines');
    expect(one.solved).toBe(false);

    const twoMatch = evaluateComplaintVerse(['flat-2', 'flat-5', null]);
    expect(twoMatch.status).toBe('incomplete');
    expect(twoMatch.vibeLabel).toBe('2 / 3 lines');

    const twoClash = evaluateComplaintVerse(['flat-1', 'boiler-room', null]);
    expect(twoClash.status).toBe('incomplete');
    expect(twoClash.vibeLabel).toBe('2 / 3 lines');
  });

  it('returns clunky when 0 or 1 lines share the -ee rhyme without naming specific slips', () => {
    const none = evaluateComplaintVerse(['flat-1', 'boiler-room', 'hallway']);
    expect(none.status).toBe('clunky');
    expect(none.vibeLabel).toBe('3 / 3 lines');
    expect(none.feedback).toBeTruthy();
    expect(none.solved).toBe(false);

    const single = evaluateComplaintVerse(['flat-2', 'flat-1', 'boiler-room']);
    expect(single.status).toBe('clunky');
    expect(single.feedback).not.toMatch(/boot|tea/i);
  });

  it('returns mixed-rhyme without spoiling which specific word clashes', () => {
    const res = evaluateComplaintVerse(['flat-2', 'flat-1', 'flat-5']);
    expect(res.status).toBe('mixed-rhyme');
    expect(res.vibeLabel).toBe('3 / 3 lines');
    expect(res.feedback).toBeTruthy();
    expect(res.feedback).not.toMatch(/boot|flat 1/i);
    expect(res.solved).toBe(false);
  });

  it('returns wrong-story when 3 lines rhyme using the Flat 4 decoy', () => {
    const res = evaluateComplaintVerse(['flat-2', 'flat-4', 'flat-5']);
    expect(res.status).toBe('wrong-story');
    expect(res.eeCount).toBe(3);
    expect(res.feedback).toMatch(/one story/i);
    expect(res.solved).toBe(false);
  });

  it('returns out-of-order without telling the player which flat belongs first', () => {
    const flat3First = evaluateComplaintVerse(['flat-3', 'flat-2', 'flat-5']);
    expect(flat3First.status).toBe('out-of-order');
    expect(flat3First.feedback).toMatch(/out of order/i);
    expect(flat3First.feedback).not.toMatch(/Flat 3|Flat 2|Flat 5/i);
    expect(flat3First.solved).toBe(false);

    const flat5Early = evaluateComplaintVerse(['flat-2', 'flat-5', 'flat-3']);
    expect(flat5Early.status).toBe('out-of-order');
    expect(flat5Early.solved).toBe(false);
  });

  it('returns hit and solved: true only for [flat-2, flat-3, flat-5]', () => {
    const res = evaluateComplaintVerse(['flat-2', 'flat-3', 'flat-5']);
    expect(res.status).toBe('hit');
    expect(res.vibeLabel).toBe('3 / 3 lines');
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

  it('renders 8 slips, 3 empty slots, fixed punchline, and withholds rhyme/quality feedback before trying to sing', () => {
    const { view } = mountOpenBoard();
    expect(view.open()).toBe(true);
    expect(view.element.querySelectorAll('[data-board-slip]')).toHaveLength(8);
    expect(view.element.querySelectorAll('[data-slot]')).toHaveLength(3);
    expect(view.element.textContent).toContain(COMPLAINTS_PUNCHLINE);

    view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-2"]')!.click();
    view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-1"]')!.click();
    view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-5"]')!.click();

    expect(view.element.querySelector('.complaints-meter')).toBeNull();
    expect(view.element.querySelector('.complaints-rhyme-word')).toBeNull();
    expect(view.element.querySelector('.complaints-vibe-pill')!.textContent).toBe('3 / 3 lines');
    expect(view.element.querySelector<HTMLElement>('.complaints-critique')!.hidden).toBe(true);

    view.element.remove();
  });

  it('shows subtle critique only after Try singing it, and hides it again when edited', () => {
    const { session, view } = mountOpenBoard();
    view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-3"]')!.click();
    view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-2"]')!.click();
    view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-5"]')!.click();

    const critique = view.element.querySelector<HTMLElement>('.complaints-critique')!;
    const singBtn = view.element.querySelector<HTMLButtonElement>('.complaints-sing')!;
    expect(critique.hidden).toBe(true);

    singBtn.click();
    expect(view.open()).toBe(true);
    expect(session.state.complaintsBoard).toBeDefined();
    expect(view.element.querySelectorAll('[data-slot-slip]')).toHaveLength(3);
    expect(critique.hidden).toBe(false);
    expect(critique.textContent).toMatch(/out of order/i);

    // Swap Line 1 (flat-3) and Line 2 (flat-2) by clicking both slots — feedback clears until next try.
    view.element.querySelector<HTMLButtonElement>('[data-slot="0"] .complaints-slot-btn')!.click();
    view.element.querySelector<HTMLButtonElement>('[data-slot="1"] .complaints-slot-btn')!.click();
    expect(critique.hidden).toBe(true);
    expect(singBtn.classList.contains('is-ready')).toBe(false);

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

    view.element.querySelector<HTMLButtonElement>('[data-remove-slot="0"]')!.click();
    expect(view.element.querySelectorAll('[data-slot-slip]')).toHaveLength(1);
    expect(
      view.element.querySelector<HTMLButtonElement>('[data-board-slip="flat-2"]')!.disabled,
    ).toBe(false);

    view.element.querySelector<HTMLButtonElement>('.complaints-clear')!.click();
    expect(view.element.querySelectorAll('[data-slot-slip]')).toHaveLength(0);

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

    const originalElementFromPoint = document.elementFromPoint;
    let hitTarget: Element | null = slot1;
    document.elementFromPoint = () => hitTarget;

    try {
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
