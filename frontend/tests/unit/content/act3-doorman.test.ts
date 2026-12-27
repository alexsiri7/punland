// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type GameState, newGame } from '../../../src/domain';
import { apply } from '../../../src/rules';

// Dev-site report, 2026-12-27: Mr Badger stands right in front of the Holding Pen's stairs on Bark's night.

const content = loadContent();
const pub = content.rooms.pub!;
const at = (id: string) => (pub.hotspots.find((h) => h.id === id)!.target as { at: { x: number; y: number } }).at;

/** The pub in Act 3 on Bark's night, and what comes of going to `hotspot`. */
function goTo(hotspot: string, flags: Record<string, boolean>, carried: string[]): GameState {
  const base = newGame(content);
  let { state } = apply(
    content,
    {
      ...base,
      act: '3',
      room: 'pub',
      at: { ...pub.start },
      goals: ['find-out'],
      addedGoals: ['clear-name'],
      flags: { ...base.flags, 'crows-agreed': true, 'back-in-punland': true, 'bark-on-stage': true, ...flags },
      inventory: { ...base.inventory, carried },
    },
    { type: 'activate', hotspot },
  );
  for (let i = 0; (state.walk || state.cue) && i < 3000; i++) ({ state } = apply(content, state, { type: 'tick', dtMs: 100 }));
  return state;
}

describe('Act 3: Mr Badger blocks the stairs down to the show', () => {
  it.each([
    ['no badge', []],
    ['a badge with the wrong photo', ['backstage-pass']],
  ])('with %s Paws is stopped in front of him', (_, carried) => {
    const state = goTo('stairs', {}, carried);
    expect(state.room).toBe('pub');
    expect(state.at.y).toBeGreaterThan(at('dobermann').y + 0.8);
    expect(state.placed['pub/dobermann']).toBeUndefined();
  });

  it('with the right badge he steps aside and Paws goes down', () => {
    const state = goTo('stairs', { 'pass-photo': true }, ['backstage-pass']);
    expect(state.room).toBe('holding-pen');
    expect(state.placed['pub/dobermann']!.x).toBeGreaterThan(at('dobermann').x + 0.8);
  });

  // He stands over the stairs, so a click meant for them often lands on him.
  it('clicked himself, he checks the badge too', () => {
    expect(goTo('dobermann', { 'pass-photo': true }, ['backstage-pass']).room).toBe('holding-pen');
    const refused = goTo('dobermann', {}, ['backstage-pass']);
    expect(refused.room).toBe('pub');
    expect(refused.flags['pass-checked']).toBe(true);
  });

  it('the kitchen door beside him can still be reached', () => {
    expect(goTo('kitchen', {}, []).room).toBe('kitchen');
  });
});
