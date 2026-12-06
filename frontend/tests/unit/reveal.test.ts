import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../src/app/session';
import { type CharacterId, type GameState, newGame, type Rect } from '../../src/domain';
import { mountUi } from '../../src/presentation/ui';
import { REVEAL_MS } from '../../src/presentation/ui/reveal';
import { bounds, content, editedRoom } from './fixtures/content';

describe('hotspot reveal (Space hold, H toggle, HUD button)', () => {
  let container: HTMLElement;

  beforeEach(() => {
    vi.useFakeTimers();
    localStorage.clear();
    container = document.createElement('div');
    document.body.append(container);
  });

  afterEach(() => {
    container.remove();
    vi.useRealTimers();
  });

  function mount({
    given = content,
    state = newGame(given),
    boundsOf,
  }: {
    given?: typeof content;
    state?: GameState;
    boundsOf?: (id: string) => Rect | null;
  } = {}) {
    const game = new GameSession(given, state, { save: async () => {} });
    const canvas = document.createElement('canvas');
    const frames: Array<(dtMs: number) => void> = [];
    const renderer = {
      picksHotspots: true,
      canvas: () => canvas,
      onResize: () => () => {},
      frame: (cb: (dtMs: number) => void) => {
        frames.push(cb);
        return () => {};
      },
      hotspotBounds: boundsOf ?? ((id: string) => bounds[given.rooms[game.state.room]!.model]?.[id] ?? null),
      anchor: () => ({ x: 560, y: 300 }),
      panned: () => false,
    };
    const ui = mountUi(container, game, renderer, { hover: () => {}, left: () => {} }, { turn: async () => null });
    ui.shown();
    const button = container.querySelector<HTMLButtonElement>('.reveal-toggle')!;
    const layer = container.querySelector<HTMLElement>('.hotspot-reveal')!;
    const badges = () => [...layer.querySelectorAll<HTMLElement>('.hotspot-reveal-badge')];
    const frame = () => frames.forEach((cb) => cb(16));
    return { game, ui, button, layer, badges, frame };
  }

  it('reveals badges for present hotspots while holding Space and hides on keyup', () => {
    const { button, layer, badges } = mount();
    expect(layer.hidden).toBe(true);
    expect(button.getAttribute('aria-label')).toBe('Show interactive hotspots');
    expect(button.getAttribute('aria-pressed')).toBe('false');

    const down = new KeyboardEvent('keydown', { key: ' ', code: 'Space', bubbles: true, cancelable: true });
    document.dispatchEvent(down);
    expect(down.defaultPrevented).toBe(true);
    expect(layer.hidden).toBe(false);
    expect(button.getAttribute('aria-pressed')).toBe('true');
    // Present hotspots in street are door, flyer, sign; absent hotspot echo is excluded.
    expect(badges().map((b) => b.dataset.hotspot)).toEqual(['door', 'flyer', 'sign']);
    expect(badges().map((b) => b.textContent)).toEqual(['Pub door', 'Flyer', 'Sign']);

    document.dispatchEvent(new KeyboardEvent('keyup', { key: ' ', code: 'Space', bubbles: true }));
    expect(layer.hidden).toBe(true);
    expect(badges()).toEqual([]);
    expect(button.getAttribute('aria-pressed')).toBe('false');
  });

  it('reveals for REVEAL_MS on HUD button click or H key and toggles off early on second click', () => {
    const { button, layer, badges } = mount();

    button.click();
    expect(layer.hidden).toBe(false);
    expect(badges().length).toBe(3);

    vi.advanceTimersByTime(REVEAL_MS - 100);
    expect(layer.hidden).toBe(false);
    vi.advanceTimersByTime(100);
    expect(layer.hidden).toBe(true);

    // Clicking again while open dismisses early.
    button.click();
    expect(layer.hidden).toBe(false);
    button.click();
    expect(layer.hidden).toBe(true);

    // H key toggles timed reveal; Tab is never hijacked.
    const tab = new KeyboardEvent('keydown', { key: 'Tab', code: 'Tab', bubbles: true, cancelable: true });
    document.dispatchEvent(tab);
    expect(tab.defaultPrevented).toBe(false);
    expect(layer.hidden).toBe(true);

    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'h', code: 'KeyH', bubbles: true }));
    expect(layer.hidden).toBe(false);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'h', code: 'KeyH', bubbles: true }));
    expect(layer.hidden).toBe(true);
  });

  it('clamps badge positions inside the 1280 x 640 scene frame', () => {
    const { button, badges } = mount({
      boundsOf: (id) => {
        if (id === 'door') return { x: 0, y: 0, width: 20, height: 10 };
        if (id === 'flyer') return { x: 1260, y: 625, width: 20, height: 15 };
        if (id === 'sign') return { x: 500, y: 300, width: 80, height: 40 };
        return null;
      },
    });
    button.click();
    const byId = Object.fromEntries(badges().map((b) => [b.dataset.hotspot, b]));
    // Top-left clamped to (80, 28) -> (6.25%, 3.5%)
    expect(parseFloat(byId.door!.style.left)).toBeCloseTo((100 * 80) / 1280, 2);
    expect(parseFloat(byId.door!.style.top)).toBeCloseTo((100 * 28) / 800, 2);
    // Bottom-right clamped to (1200, 612) -> (93.75%, 76.5%)
    expect(parseFloat(byId.flyer!.style.left)).toBeCloseTo((100 * 1200) / 1280, 2);
    expect(parseFloat(byId.flyer!.style.top)).toBeCloseTo((100 * 612) / 800, 2);
  });

  it('ignores Space and H while typing in text fields, and ignores Space when a button is focused', () => {
    const { layer } = mount();
    const input = document.createElement('input');
    const textarea = document.createElement('textarea');
    const otherButton = document.createElement('button');
    container.append(input, textarea, otherButton);

    input.focus();
    input.dispatchEvent(new KeyboardEvent('keydown', { key: ' ', code: 'Space', bubbles: true }));
    input.dispatchEvent(new KeyboardEvent('keydown', { key: 'h', code: 'KeyH', bubbles: true }));
    expect(layer.hidden).toBe(true);

    textarea.focus();
    textarea.dispatchEvent(new KeyboardEvent('keydown', { key: ' ', code: 'Space', bubbles: true }));
    textarea.dispatchEvent(new KeyboardEvent('keydown', { key: 'h', code: 'KeyH', bubbles: true }));
    expect(layer.hidden).toBe(true);

    otherButton.focus();
    const spaceOnButton = new KeyboardEvent('keydown', { key: ' ', code: 'Space', bubbles: true, cancelable: true });
    otherButton.dispatchEvent(spaceOnButton);
    expect(spaceOnButton.defaultPrevented).toBe(false);
    expect(layer.hidden).toBe(true);
  });

  it('hides cleanly on room change, conversation start, and cutscenes', () => {
    const given = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions = [
        { verb: 'look', effects: [{ wait: 500 }, { say: 'Waiting.' }] },
      ];
    });
    const { game, button, layer, frame } = mount({ given });

    // Hides on room change (fast-exit to pub).
    button.click();
    expect(layer.hidden).toBe(false);
    game.dispatch({ type: 'activate', hotspot: 'door', run: true });
    expect(game.state.room).toBe('pub');
    expect(layer.hidden).toBe(true);

    // Hides when entering a conversation and stays disabled while talking.
    button.click();
    expect(layer.hidden).toBe(false);
    game.dispatch({ type: 'begin', talk: 'bartender' as CharacterId });
    frame();
    expect(layer.hidden).toBe(true);
    expect(button.hasAttribute('inert')).toBe(true);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: ' ', code: 'Space', bubbles: true }));
    expect(layer.hidden).toBe(true);

    // Leaving conversation re-enables reveal; cutscene cue blocks reveal.
    game.dispatch({ type: 'leave' });
    frame();
    expect(button.hasAttribute('inert')).toBe(false);
    game.dispatch({ type: 'activate', hotspot: 'door', run: true }); // back to street
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
    expect(game.state.cue).not.toBeNull();
    button.click();
    expect(layer.hidden).toBe(true);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: ' ', code: 'Space', bubbles: true }));
    expect(layer.hidden).toBe(true);
  });
});
