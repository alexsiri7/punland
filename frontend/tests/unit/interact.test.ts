import { afterEach, describe, expect, it, vi } from 'vitest';
import { type Acting, animate, ONCE_MS } from '../../src/app/animation';
import { playGame } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { type ContentFiles, loadContent, validateContent } from '../../src/content';
import { type Content, type GameState, newGame } from '../../src/domain';
import type { AnimationName } from '../../src/presentation/renderer';
import { apply } from '../../src/rules';
import { FakeRenderer } from './fakes/renderer';
import { content, edited } from './fixtures/content';

// Models spec, "Interactions fit what they reach" (#500, schema 1.41): the player acts out an
// interaction: its `clip`, else `look` for a look and a reach by height for a pickup or a use,
// each as long as the model's clip, the prop showing once the hand meets it; and hand-overs.

type Json = Record<string, any>;
const files: ContentFiles = Object.fromEntries(
  Object.entries(import.meta.glob('/src/content/**/*.json', { eager: true, import: 'default' })).map(
    ([path, data]) => [path.replace(/^\/src\//, ''), data],
  ),
);
const HIGH_STREET = 'content/rooms/high-street.json';

describe('interaction clips in content', () => {
  it('reads a knock on the flat door and the guitar given to Mr P. Ano', () => {
    expect(validateContent(files)).toEqual([]);
    const loaded = loadContent(files);
    const flat = loaded.rooms['high-street']!.hotspots.find((h) => h.id === 'flat-door')!;
    expect(flat.interactions.map((i) => i.clip)).toContain('knock');
    const owner = loaded.rooms['music-shop']!.hotspots.find((h) => h.id === 'shop-owner')!;
    expect(owner.interactions.find((i) => i.item === 'broken-guitar')?.clip).toBe('give');
  });

  it('refuses a clip that is not an interaction clip', () => {
    const copy = structuredClone(files);
    (copy[HIGH_STREET] as Json).hotspots.find((h: Json) => h.id === 'flat-door').interactions[0].clip = 'dance';
    expect(validateContent(copy)).toContainEqual({
      file: HIGH_STREET,
      field: expect.stringMatching(/^hotspots\[\d+\]\.interactions\[0\]\.clip$/),
      message: expect.stringMatching(/^must be one of "knock", "open_door", "give", "take", "reach_high", "reach_mid", "pickup", "use", "point", "look"$/),
    });
  });
});

describe('interacting (rules)', () => {
  it('tells what interaction runs, with its clip', () => {
    const given = edited({ 'rooms/street': (room) => (room.hotspots.find((h: Json) => h.id === 'sign').interactions[0].clip = 'point') });
    const state: GameState = { ...newGame(given), at: { x: 420, y: 550 } };
    let step = apply(given, state, { type: 'activate', hotspot: 'sign' });
    let events = step.events;
    for (let i = 0; i < 100 && step.state.walk; i++) {
      step = apply(given, step.state, { type: 'tick', dtMs: 100 });
      events = [...events, ...step.events];
    }
    expect(events).toContainEqual({ type: 'interacted', hotspot: 'sign', verb: 'look', clip: 'point', post: { node: 'sign' } });
  });
});

describe('acting interactions out (app)', () => {
  let container: HTMLElement;
  let renderer: FakeRenderer;
  let game: GameSession;
  afterEach(() => {
    container?.remove();
    vi.useRealTimers();
  });

  /** The player's clips as the animation plays them, with the acting `acting`. */
  function animated(given: Content, state: GameState, acting: Acting) {
    vi.useFakeTimers();
    game = new GameSession(given, state, { save: async () => {} });
    const played: { who: string; clip: AnimationName }[] = [];
    const animation = animate(game, (who, clip) => played.push({ who, clip }), acting);
    return { played, animation, mine: () => played.filter((p) => p.who === 'player').map((p) => p.clip) };
  }
  const walk = async () => {
    for (let i = 0; i < 100 && game.state.walk; i++) {
      game.dispatch({ type: 'tick', dtMs: 100 });
      await vi.advanceTimersByTimeAsync(0);
    }
  };
  const timing = (clips: Record<string, [number, number | null]>) => (_: string, clip: AnimationName) =>
    clips[clip] ? { ms: clips[clip][0], contactMs: clips[clip][1] } : null;

  it('reaches for what it picks up by its height, as long as the clip', async () => {
    const { mine, animation } = animated(content, newGame(content), {
      timing: timing({ reach_mid: [900, 400], pickup: [600, 300] }),
      reach: () => 'reach_mid',
    });
    game.dispatch({ type: 'activate', hotspot: 'flyer' });
    await walk();
    expect(mine()).toEqual(['walk', 'reach_mid']);
    expect(animation.once()).toEqual({ clip: 'reach_mid', ms: 900, contactMs: 400 });
    await vi.advanceTimersByTimeAsync(899);
    expect(mine().at(-1)).toBe('reach_mid');
    await vi.advanceTimersByTimeAsync(1);
    expect(mine().at(-1)).toBe('talk');
  });

  it("picks up with `pickup` when the model hasn't the reach, and with ONCE_MS when it can't tell", async () => {
    const { mine } = animated(content, newGame(content), { timing: timing({ pickup: [700, 300] }), reach: () => 'reach_high' });
    game.dispatch({ type: 'activate', hotspot: 'flyer' });
    await walk();
    expect(mine()).toEqual(['walk', 'pickup']);
    await vi.advanceTimersByTimeAsync(700);
    expect(mine().at(-1)).toBe('talk');
    const plain = animated(content, newGame(content), {});
    game.dispatch({ type: 'activate', hotspot: 'flyer' });
    await walk();
    expect(plain.mine()).toEqual(['walk', 'pickup']);
    await vi.advanceTimersByTimeAsync(ONCE_MS);
    expect(plain.mine().at(-1)).toBe('talk');
  });

  it("looks with `look`, not when the model hasn't it, and plays an interaction's own clip", async () => {
    const without = animated(content, newGame(content), { timing: timing({}) });
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    await walk();
    expect(without.mine()).toEqual(['walk', 'talk']);
    const given = edited({ 'rooms/street': (room) => (room.hotspots.find((h: Json) => h.id === 'sign').interactions[0].clip = 'knock') });
    const knocks = animated(given, newGame(given), { timing: timing({ knock: [1200, 500], look: [800, null] }) });
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    await walk();
    expect(knocks.mine()).toEqual(['walk', 'knock']);
  });

  it('hands over in a conversation: the character gives as the player takes, and the other way round', async () => {
    const given = edited({
      'rooms/pub': (room) =>
        room.hotspots.find((h: Json) => h.id === 'busker').interactions.unshift({ verb: 'talk', effects: [{ talk: 'busker' }, { give: 'flyer' }] }),
    });
    const gestures: [string, AnimationName][] = [];
    const { mine } = animated(given, { ...newGame(given), room: 'pub', at: { x: 400, y: 550 } }, {
      timing: timing({ take: [800, 300], give: [800, 300] }),
      gesture: (who, clip) => gestures.push([who, clip]),
    });
    game.dispatch({ type: 'activate', hotspot: 'busker' });
    await walk();
    expect(gestures).toEqual([['busker', 'give']]);
    expect(mine().at(-1)).toBe('take');
  });

  it('shows what is picked up in the hand once it meets it, until the clip is done', async () => {
    vi.useFakeTimers();
    container = document.createElement('div');
    document.body.append(container);
    renderer = new FakeRenderer();
    Object.assign(renderer, {
      clipTiming: (_: string, clip: AnimationName) => (clip === 'pickup' ? { ms: 1000, contactMs: 400 } : null),
      reach: () => 'pickup' as const,
    });
    game = new GameSession(content, newGame(content), { save: async () => {} });
    await playGame(container, game, renderer, { turn: () => new Promise(() => {}) });
    game.dispatch({ type: 'activate', hotspot: 'flyer' });
    for (let i = 0; i < 100 && game.state.walk; i++) {
      renderer.step(100);
      await vi.advanceTimersByTimeAsync(0);
    }
    const holds = () => renderer.calls.flatMap((c) => (c.method === 'hold' && c.who === 'player' ? [c.model] : []));
    expect(holds()).toEqual([]);
    await vi.advanceTimersByTimeAsync(400);
    expect(holds()).toEqual(['object/flyer']);
    await vi.advanceTimersByTimeAsync(600);
    expect(holds()).toEqual(['object/flyer', null]);
  });
});
