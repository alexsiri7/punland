import { afterEach, describe, expect, it, vi } from 'vitest';
import { playGame } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { validateContent } from '../../src/content';
import { newGame } from '../../src/domain';
import type { SceneEntity } from '../../src/presentation/renderer';
import { FakeRenderer } from './fakes/renderer';
import { edited, files } from './fixtures/content';

// Scenes spec, "What a character has on" (schema 1.97): a hotspot that places a character may say
// what it `wears`, its model's `worn_<item>` nodes, each while its conditions hold (a key round a
// dog's neck until the player has it).

/** The pub's busker wears the flyer, as `wears` says, and his look hands it over. */
const pubWith = (wears: unknown) =>
  edited({
    'rooms/pub': (room) => {
      const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
      busker.target.wears = wears;
      busker.interactions = [{ verb: 'look', effects: [{ give: 'flyer' }, { say: 'Have it.', by: 'busker' }] }];
    },
  });

describe('what a character has on', () => {
  let container: HTMLElement | undefined;
  afterEach(() => {
    container?.remove();
    vi.useRealTimers();
  });

  it('draws the room with what each character has on now, and follows the story as it changes', async () => {
    vi.useFakeTimers();
    const content = pubWith([{ item: 'flyer', when: [{ not: { has: 'flyer' } }] }, { item: 'string', when: [{ has: 'string' }] }]);
    container = document.createElement('div');
    document.body.append(container);
    const renderer = new FakeRenderer();
    const game = new GameSession(content, { ...newGame(content), room: 'pub', at: { x: 300, y: 550 } }, { save: async () => {} });
    await playGame(container, game, renderer, { turn: async () => null });

    const shown = renderer.calls.find((c) => c.method === 'show');
    const busker = shown?.method === 'show' ? shown.view.entities.find((e) => e.hotspot === 'busker') : undefined;
    const wears = (entity: SceneEntity | undefined) => (entity && entity.model !== undefined ? entity.wears : null);
    expect(wears(busker)).toEqual(['flyer']);
    const bartender = shown?.method === 'show' ? shown.view.entities.find((e) => e.hotspot === 'bartender') : undefined;
    expect(wears(bartender)).toBeUndefined();

    container.querySelector<HTMLButtonElement>('[aria-label="Hotspots"] button[aria-label="Busker"]')!.click();
    while (game.state.walk || game.state.cue) {
      renderer.step(100);
      await vi.advanceTimersByTimeAsync(100);
    }
    expect(game.state.inventory.carried).toContain('flyer');
    expect(renderer.calls.filter((c) => c.method === 'setWornBy')).toEqual([{ method: 'setWornBy', hotspot: 'busker', items: [] }]);
  });

  it('is only for a character, and only for items the game has', () => {
    const copy = structuredClone(files);
    const pub = copy['content/rooms/pub.json'] as { hotspots: { id: string; target: Record<string, unknown> }[] };
    pub.hotspots.find((h) => h.id === 'busker')!.target.wears = [{ item: 'hat' }];
    pub.hotspots.find((h) => h.id === 'bar')!.target = { entity: 'flyer', at: { x: 800, y: 520 }, wears: [{ item: 'flyer' }] };
    const problems = validateContent(copy).map((p) => `${p.field}: ${p.message}`);
    expect(problems.some((p) => p.includes('wears') && p.includes('hat'))).toBe(true);
    expect(problems.some((p) => p.includes('wears') && p.includes('only a hotspot that places a character'))).toBe(true);
  });

  it('loads a character that wears something with no conditions', () => {
    expect(() => pubWith([{ item: 'flyer' }])).not.toThrow();
  });
});
