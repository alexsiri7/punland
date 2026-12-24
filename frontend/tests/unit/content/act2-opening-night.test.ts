// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type GameState, newGame } from '../../../src/domain';
import { apply, isUnlocked } from '../../../src/rules';
import { having, hotspotIn, linesOf } from './files';

// The Act 2 opening night (Alex 2026-12-21): the phone from the lost and found takes the cat online
// only the next morning.
const content = loadContent();
const online = content.worlds.find((w) => w.id === 'online')!;
const night = (more: Partial<GameState> = {}): GameState => ({
  ...newGame(content),
  act: '2',
  flags: { 'online-open': true },
  ...more,
});

describe('Act 2 opening night', () => {
  it('Online stays shut the night the cat finds the phone', () => {
    expect(isUnlocked(content, night(), online)).toBe(false);
  });

  it('Online opens the morning after, and stays open in later acts', () => {
    expect(isUnlocked(content, night({ day: 1 }), online)).toBe(true);
    expect(isUnlocked(content, night({ act: '3' }), online)).toBe(true);
  });

  it('the first morning calls out the Online button', () => {
    const watch = content.watches.find((w) => w.id === 'online-next-morning');
    expect(watch?.when).toEqual(expect.arrayContaining([{ flag: 'online-open' }, { day: { atLeast: 1 } }]));
    expect(watch?.effects).toContainEqual({ announce: expect.any(String), at: 'online' });
  });

  it.each(['stairs', 'kitchen'])('the cat stays in the pub that night: %s', (hotspot) => {
    const pub = { ...night(), room: 'pub', at: { ...content.rooms.pub!.start }, flags: { 'closing-started': true } };
    let step = apply(content, pub, { type: 'activate', hotspot });
    const said: string[] = [];
    for (let i = 0; i < 500 && (step.state.walk || step.state.cue || step.state.saying); i++) {
      for (const e of step.events) if (e.type === 'said') said.push(e.line);
      step = apply(content, step.state, { type: 'tick', dtMs: 200 });
    }
    for (const e of step.events) if (e.type === 'said') said.push(e.line);
    expect(step.state.room).toBe('pub');
    expect(said).toEqual(linesOf(having(hotspotIn(content, 'pub', hotspot).interactions, { not: { goal: 'help-close' } })));
  });
});
