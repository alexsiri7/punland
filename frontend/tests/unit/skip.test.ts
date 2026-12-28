import { describe, expect, it } from 'vitest';
import { apply } from '../../src/rules';
import { newGame, type Command, type Content, type GameEvent, type GameState } from '../../src/domain';
import type { Session } from '../../src/presentation/session';
import { createSkipButton } from '../../src/presentation/ui/skip';
import { editedRoom } from './fixtures/content';

// The Skip button over a cutscene (presentation/ui/skip.ts; scenes spec, "Skipping a cutscene").

function sessionOf(content: Content, start: GameState) {
  const session: Session & { state: GameState } = {
    content,
    state: start,
    dispatch: (command: Command): readonly GameEvent[] => {
      const step = apply(content, session.state, command);
      session.state = step.state;
      return step.events;
    },
    subscribe: () => () => {},
    isPresent: () => true,
    isUnlocked: () => true,
  };
  return session;
}

describe('the Skip button', () => {
  const scene = [{ wait: 500 }, { say: 'Hear that?' }, { move: 'flyer', to: { x: 300, y: 520 } }, { say: 'Gone.' }, { set: 'met', to: true }];
  const given = editedRoom('street', (room) => {
    room.onStart = [{ when: [{ not: { flag: 'met' } }], effects: scene }];
  });

  it('shows while a cutscene plays, and skips all of it, up to where the player has a say', () => {
    const session = sessionOf(given, newGame(given));
    const skip = createSkipButton(document, session);
    skip.update();
    expect(skip.element.hidden).toBe(true);
    session.dispatch({ type: 'begin' });
    skip.update();
    expect(skip.element.hidden).toBe(false);
    expect(skip.element.dataset.beside).toBeUndefined();
    skip.element.click();
    expect(session.state.cue).toBeNull();
    expect(session.state.flags).toMatchObject({ met: true });
    expect(session.state.placed['street/flyer']).toEqual({ x: 300, y: 520 });
    expect(skip.element.hidden).toBe(true);
  });

  it('stands left of the conversation drawer while it is open', () => {
    const session = sessionOf(given, newGame(given));
    const skip = createSkipButton(document, session);
    session.state = { ...session.state, cue: { ms: 500, effects: [], hotspot: null }, chat: 'busker' };
    skip.update();
    expect(skip.element.dataset.beside).toBe('drawer');
  });

  it('stands left of a drawer still up after its chat, while what that set off plays', () => {
    const session = sessionOf(given, newGame(given));
    const skip = createSkipButton(document, session, () => true);
    session.state = { ...session.state, cue: { ms: 500, effects: [], hotspot: null } };
    skip.update();
    expect(skip.element.dataset.beside).toBe('drawer');
  });
});
