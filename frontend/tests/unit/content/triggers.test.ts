// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type GameState, newGame } from '../../../src/domain';
import { apply, type GameEvent } from '../../../src/rules';
import { triggerIn } from './files';

// Dialogue spec, "Objectives and triggers": a character sets off a trigger in a conversation
// when it judges its condition met; the rules run it only if it is the character's, its
// conditions hold and it has not fired before.

const fired = (events: GameEvent[]) => events.filter((e) => e.type === 'triggerFired');

describe('showing an item in a conversation (show command)', () => {
  it('fires Sheryl Caw saw-working-guitar deterministically in Tune Story content', () => {
    const story = loadContent();
    const start: GameState = {
      ...newGame(story),
      room: 'pub',
      act: '1',
      talking: 'sheryl-caw',
      inventory: { carried: ['guitar', 'map'], pickedUp: ['map'] },
    };
    const { state, events } = apply(story, start, { type: 'show', character: 'sheryl-caw', item: 'guitar' });
    expect(events).toContainEqual({
      type: 'itemShown',
      character: 'sheryl-caw',
      item: 'guitar',
      fired: [{ kind: 'trigger', id: 'saw-working-guitar' }],
      line: triggerIn(story, 'sheryl-caw', 'saw-working-guitar').line,
    });
    expect(fired(events)).toEqual([{ type: 'triggerFired', character: 'sheryl-caw', trigger: 'saw-working-guitar' }]);
    expect(state.goals).toContain('working-guitar');
  });
});
