import { describe, expect, it } from 'vitest';
import { GameSession } from '../../../src/app/session';
import { type HotspotId, newGame, type RoomId } from '../../../src/domain';
import { createDialoguePanel } from '../../../src/presentation/ui/dialogue';
import { loadContent } from '../../../src/content';

// Dev-site report 2026-12-29: the beet cop's "I'll move along." had no leave mark, and the drawer stayed up.
const shipped = loadContent();

describe("a written chat's reply that ends it", () => {
  const opened = () => {
    const session = new GameSession(shipped, { ...newGame(shipped), act: 'crows', room: 'coach-station' as RoomId, flags: { arrived: true, coach: 'gone' } }, { save: async () => {} });
    // As on the dev site, which keeps an exchange that is over up, to edit.
    const panel = createDialoguePanel(document, session, { turn: async () => null as never }, { left: () => {}, editChat: async () => undefined, canEditChat: () => true } as never);
    const settle = async (until: () => boolean) => {
      for (let i = 0; i < 2000 && !until(); i++) session.dispatch({ type: 'tick', dtMs: 50 });
      await Promise.resolve();
    };
    const buttons = () => [...panel.element.querySelectorAll<HTMLButtonElement>('.dialogue-options button')];
    return { session, el: panel.element, settle, buttons };
  };

  it('is marked to leave, and closes the drawer once the cat has said it', async () => {
    const { session, el, settle, buttons } = opened();
    session.dispatch({ type: 'activate', hotspot: 'cop' as HotspotId });
    await settle(() => buttons().length > 0);
    const marked = buttons().filter((b) => b.querySelector('.dialogue-mark')?.textContent === '(Leave)');
    expect(marked).toHaveLength(1);
    expect(marked[0]).toBe(buttons().at(-1));
    marked[0]!.click();
    expect(el.hidden).toBe(false);
    await settle(() => session.state.cue === null && session.state.chat === undefined);
    expect(el.hidden).toBe(true);
  });
});
