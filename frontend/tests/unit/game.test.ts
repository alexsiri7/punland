import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { playGame } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { BEAT_MS, newGame, speechMs } from '../../src/domain';
import { FakeRenderer } from './fakes/renderer';
import { content, editedRoom } from './fixtures/content';

// The app plays the session through the Renderer interface (docs/ARCHITECTURE.md, section 5),
// whichever renderer draws it: here a fake one, checked through the #game mirror.

describe('the game, drawn by a renderer', () => {
  let container: HTMLElement;
  let renderer: FakeRenderer;
  let game: GameSession;

  beforeEach(async () => {
    vi.useFakeTimers();
    container = document.createElement('div');
    document.body.append(container);
    renderer = new FakeRenderer();
    game = new GameSession(content, newGame(content), { save: async () => {} });
    await playGame(container, game, renderer, { turn: async () => null });
  });

  afterEach(() => {
    container.remove();
    vi.useRealTimers();
  });

  /** Runs frames until the walk is over, and lets a room the walk led to be shown. */
  async function walk() {
    while (game.state.walk) renderer.step(100);
    await vi.advanceTimersByTimeAsync(0);
  }

  const button = (name: string) =>
    container.querySelector<HTMLButtonElement>(`[aria-label="Hotspots"] button[aria-label="${name}"]`)!;
  const click = (x: number, y: number) =>
    renderer.canvas().dispatchEvent(new MouseEvent('pointerdown', { clientX: x, clientY: y }));

  it('plays street, pub and street again, and the mirror follows', async () => {
    expect([container.dataset.scene, container.dataset.player]).toEqual(['street', '100,550']);

    click(900, 585);
    await walk();
    expect([container.dataset.scene, container.dataset.player]).toEqual(['street', '900,585']);

    button('Pub door').click();
    await walk();
    expect([container.dataset.scene, container.dataset.player]).toEqual(['pub', '300,550']);

    button('Street door').click();
    await walk();
    expect([container.dataset.scene, container.dataset.player]).toEqual(['street', '510,560']);
    expect(renderer.shown()).toEqual(['street', 'pub', 'street']);
  });

  it('turns the player to face the flyer once he has walked to it, before he picks it up', async () => {
    button('Flyer').click();
    await walk();
    expect(game.state.inventory.carried).toContain('flyer');
    const faced = renderer.calls.findIndex((c) => c.method === 'face' && c.hotspot === 'player' && c.toward === 'flyer');
    expect(faced).toBeGreaterThan(-1);
    // After the last step of the walk, which turns him the way he walked.
    const lastStep = renderer.calls.map((c) => c.method).lastIndexOf('setPlayer');
    expect(faced).toBeGreaterThan(lastStep);
  });

  it('shows the renderer the room from the content and the state, with the protagonist as the player', () => {
    expect(renderer.calls[0]).toEqual({ method: 'mount' });
    expect(renderer.calls[1]).toEqual({
      method: 'show',
      view: {
        room: 'street',
        model: 'scene/street',
        units: 'scene',
        walkable: content.rooms.street!.walkable,
        entities: [
          { hotspot: 'door', node: 'door', visible: true },
          { hotspot: 'flyer', model: 'object/flyer', at: { x: 200, y: 520 }, visible: true },
          { hotspot: 'sign', node: 'sign', visible: true },
          { hotspot: 'echo', node: 'echo', visible: false },
        ],
        player: { model: 'character/protagonist', at: { x: 100, y: 550 }, visible: true, carries: ['guitar'], wears: [] },
        page: { followers: 0, posts: 0, likes: 0, faces: ['character/protagonist'], wears: [] },
        unreadCount: 0,
      },
    });
  });

  it("tells the renderer what the player carries as it changes, for what is on the player's back", async () => {
    button('Flyer').click();
    await walk();
    expect(renderer.calls.filter((c) => c.method === 'setCarried')).toEqual([{ method: 'setCarried', items: ['guitar', 'flyer'] }]);
  });

  it('places the hotspot buttons at their bounds and speech at the head', async () => {
    const door = button('Pub door');
    expect([door.style.left, door.style.top, door.style.width, door.style.height]).toEqual([
      '35%',
      '25%',
      '10%',
      '40%',
    ]);
    expect(door.dataset.hotspot).toBe('door');
    expect(container.dataset.cue).toBe('off');
    button('Sign').click();
    await walk();
    const speech = container.querySelector<HTMLElement>('.speech')!;
    expect(speech.hidden).toBe(false);
    expect(speech.style.top).toBe(`${(100 * (game.state.at.y - 200)) / 800}%`);
  });

  it("moves the speaker's mouth while their line is up, and shuts it after", async () => {
    const talking = () => renderer.calls.filter((c) => c.method === 'setTalking');
    button('Sign').click();
    await walk();
    expect(talking().at(-1)).toEqual({ method: 'setTalking', who: 'player', talking: true });
    await vi.advanceTimersByTimeAsync(20_000);
    expect(talking().at(-1)).toEqual({ method: 'setTalking', who: 'player', talking: false });
  });

  it('takes no click in the UI bar, and hides a hotspot once it is gone', async () => {
    click(900, 700);
    expect(game.state.walk).toBeNull();
    button('Flyer').click();
    await walk();
    expect(renderer.calls).toContainEqual({ method: 'setVisible', hotspot: 'flyer', visible: false });
    expect(button('Flyer')).toBeNull();
  });

  it('tells the renderer what the player wears as it changes, for their worn_<item> nodes (#483)', async () => {
    const given = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions = [
        { verb: 'look', effects: [{ wear: 'guitar' }, { say: 'Dashing.' }, { takeOff: 'guitar' }] },
      ];
    });
    container.remove();
    container = document.createElement('div');
    document.body.append(container);
    renderer = new FakeRenderer();
    game = new GameSession(given, newGame(given), { save: async () => {} });
    await playGame(container, game, renderer, { turn: async () => null });
    button('Sign').click();
    await walk();
    renderer.step(BEAT_MS);
    await vi.advanceTimersByTimeAsync(10_000);
    expect(renderer.calls.filter((c) => c.method === 'setWorn')).toEqual([
      { method: 'setWorn', items: ['guitar'] },
      { method: 'setWorn', items: [] },
    ]);
  });

  it('keeps the line and the conversation of an interaction that brings a hotspot into the room', async () => {
    const given = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'door').presentWhen = [{ flag: 'lit' }];
      room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions = [
        { verb: 'look', effects: [{ say: 'The door!' }, { set: 'lit', to: true }, { talk: 'bartender' }] },
      ];
    });
    container.remove();
    container = document.createElement('div');
    document.body.append(container);
    renderer = new FakeRenderer();
    game = new GameSession(given, newGame(given), { save: async () => {} });
    await playGame(container, game, renderer, { turn: () => new Promise(() => {}) });
    expect(button('Pub door')).toBeNull();

    button('Sign').click();
    await walk();
    expect(renderer.calls).toContainEqual({ method: 'setVisible', hotspot: 'door', visible: true });
    expect(renderer.shown()).toEqual(['street']);
    expect(button('Pub door')).not.toBeNull();
    expect(container.dataset.say).toBe('The door!');
    // The line leads into the chat: it is in the chat drawer, not over the cat.
    expect(container.querySelector<HTMLElement>('.speech')!.hidden).toBe(true);
    const drawer = container.querySelector<HTMLElement>('[aria-label="Bartender"]')!;
    expect(drawer.hidden).toBe(false);
    expect(drawer.querySelector('.dialogue-log')?.textContent).toBe('The door!');
  });

  it("plays the first room's cutscene once it is drawn, its frames ticking its waits", async () => {
    const given = editedRoom('street', (room) => {
      room.onStart = [{ effects: [{ wait: 150 }, { say: 'Here at last.' }] }];
    });
    container.remove();
    container = document.createElement('div');
    document.body.append(container);
    renderer = new FakeRenderer();
    game = new GameSession(given, newGame(given), { save: async () => {} });
    await playGame(container, game, renderer, { turn: async () => null });
    expect(game.state.cue).not.toBeNull();
    expect(container.dataset.cue).toBe('on');

    renderer.step(100);
    expect(container.dataset.say).toBe('');
    renderer.step(100);
    expect(container.dataset.say).toBe('Here at last.');
    expect(game.state.cue).not.toBeNull();
    renderer.step(speechMs('Here at last.'));
    expect(game.state.cue).toBeNull();
    expect(container.dataset.cue).toBe('off');
  });

  it('takes input only once the latest room asked for is drawn', async () => {
    const drawn: Array<() => void> = [];
    renderer.show = () => new Promise((resolve) => drawn.push(resolve));
    game.dispatch({ type: 'activate', hotspot: 'door' });
    await walk();
    game.dispatch({ type: 'activate', hotspot: 'door' });
    await walk();
    expect([game.state.room, drawn.length]).toEqual(['street', 2]);

    drawn[0]!();
    await vi.advanceTimersByTimeAsync(0);
    expect(button('Pub door')).toBeNull();

    drawn[1]!();
    await vi.advanceTimersByTimeAsync(0);
    expect(button('Pub door')).not.toBeNull();
    expect([container.dataset.scene, container.dataset.player]).toEqual(['street', '510,560']);
  });

  it('hovers and activates the hotspot a renderer that picks hotspots finds on its canvas', async () => {
    renderer.pick = (screen) => (screen.x < 100 ? { kind: 'hotspot', hotspot: 'sign' } : { kind: 'none' });
    const canvas = renderer.canvas();
    const pointer = (type: string, x: number) =>
      canvas.dispatchEvent(new MouseEvent(type, { clientX: x, clientY: 400 }));

    pointer('pointermove', 50);
    expect(container.dataset.hover).toBe('Sign');
    pointer('pointermove', 500);
    expect(container.dataset.hover).toBe('');
    pointer('pointermove', 50);
    pointer('pointerleave', 50);
    expect(container.dataset.hover).toBe('');

    pointer('pointerdown', 50);
    await walk();
    expect(container.dataset.say).toMatch(/\S/);
  });

  it('fast-exits immediately on double-clicking a door hotspot on the canvas', async () => {
    renderer.pick = () => ({ kind: 'hotspot', hotspot: 'door' });
    renderer.canvas().dispatchEvent(new MouseEvent('dblclick', { clientX: 400, clientY: 300 }));
    await vi.advanceTimersByTimeAsync(0);
    expect(game.state.walk).toBeNull();
    expect(container.dataset.scene).toBe('pub');
  });

  it('passes moving patrollers and the hovered hotspot preference when picking canvas clicks (#596)', async () => {
    const given = editedRoom('street', (room) => {
      room.hotspots.push({
        id: 'busker',
        name: 'Busker',
        verb: 'Talk to',
        target: { entity: 'bartender', at: { x: 400, y: 520 }, patrol: { path: [{ x: 600, y: 520 }], pauseMs: 100 } },
        walkTo: { x: 350, y: 550 },
        interactions: [{ verb: 'talk', effects: [{ say: 'Hey!' }] }],
      });
    });
    container.remove();
    container = document.createElement('div');
    document.body.append(container);
    renderer = new FakeRenderer();
    game = new GameSession(given, newGame(given), { save: async () => {} });
    await playGame(container, game, renderer, { turn: async () => null });

    // Advance past pauseMs so the patroller is walking its leg.
    for (let i = 0; i < 6; i++) renderer.step(50);

    const seen: Array<{ moving?: string[]; prefer?: string | null }> = [];
    renderer.pick = (_screen, options) => {
      seen.push({
        ...(options?.moving && { moving: [...options.moving] }),
        ...(options?.prefer !== undefined && { prefer: options.prefer }),
      });
      return { kind: 'hotspot', hotspot: 'sign' };
    };

    const canvas = renderer.canvas();
    canvas.dispatchEvent(new MouseEvent('pointermove', { clientX: 50, clientY: 400 }));
    canvas.dispatchEvent(new MouseEvent('pointerdown', { clientX: 50, clientY: 400 }));
    expect(seen).toEqual([
      { moving: ['busker'] },
      { moving: ['busker'], prefer: 'sign' },
    ]);
  });

  it('shows the walk-target ring at the clamped walkable destination when clicking off the path', () => {
    const rings: Array<{ at: { x: number; y: number }; run: boolean }> = [];
    Object.assign(renderer, {
      showWalkTarget: (at: { x: number; y: number }, run = false) => rings.push({ at, run }),
    });
    // Street walkable y spans 500..640; clicking high up at y = 100 clamps to the back edge (y = 500).
    renderer.pick = () => ({ kind: 'floor', at: { x: 500, y: 100 } });
    renderer.canvas().dispatchEvent(new MouseEvent('pointerdown', { clientX: 500, clientY: 100 }));
    expect(game.state.walk?.target).toEqual({ x: 500, y: 500 });
    expect(rings).toEqual([{ at: { x: 500, y: 500 }, run: false }]);
  });
});
