import { afterEach, describe, expect, it, vi } from 'vitest';
import { playGame, sceneView } from '../../src/app/game';
import { LINGER_MS } from '../../src/app/patrol';
import { GameSession } from '../../src/app/session';
import { type Content, newGame } from '../../src/domain';
import { FakeRenderer } from './fakes/renderer';
import { editedRoom } from './fixtures/content';

// Scenes spec, "Characters face a point" (#452): a character placed with `faces` looks at that
// point while idle, turns to the player while the player deals with it and back after, and a
// `face` effect turns it in a cutscene.

/** The fixture's pub, the bartender and busker watching the stage at (550, 480). */
const STAGE = { x: 550, y: 480 };
const watching = (edit?: (room: Record<string, any>) => void): Content =>
  editedRoom('pub', (room) => {
    for (const h of room.hotspots) if (h.target.entity) h.target.faces = STAGE;
    edit?.(room);
  });
const inPub = (content: Content) => ({ ...newGame(content), room: 'pub', at: { x: 300, y: 550 } });

describe('where a character looks, in the view', () => {
  it('gives the renderer each character’s point, none for "camera", and none once a cutscene moved it', () => {
    const content = watching((room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'bartender').target.faces = 'camera';
    });
    const session = new GameSession(content, inPub(content), { save: async () => {} });
    const entities = () => sceneView(session).entities as { hotspot: string; faces?: unknown }[];
    expect(entities().find((e) => e.hotspot === 'busker')?.faces).toEqual(STAGE);
    expect(entities().find((e) => e.hotspot === 'bartender')).not.toHaveProperty('faces');
    const moved = new GameSession(content, { ...inPub(content), placed: { 'pub/busker': { x: 200, y: 520 } } }, { save: async () => {} });
    expect((sceneView(moved).entities as { hotspot: string; faces?: unknown }[]).find((e) => e.hotspot === 'busker')).not.toHaveProperty(
      'faces',
    );
  });
});

describe('where a character looks, in play', () => {
  let container: HTMLElement;
  let renderer: FakeRenderer;
  let game: GameSession;

  afterEach(() => {
    container.remove();
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  async function start(content: Content) {
    vi.useFakeTimers();
    container = document.createElement('div');
    document.body.append(container);
    renderer = new FakeRenderer();
    game = new GameSession(content, inPub(content), { save: async () => {} });
    await playGame(container, game, renderer, { turn: () => new Promise(() => {}) });
  }
  async function frames(ms: number, each = 100) {
    for (let t = 0; t < ms; t += each) {
      renderer.step(each);
      await vi.advanceTimersByTimeAsync(0);
    }
  }
  const turns = () => renderer.calls.filter((c) => (c.method === 'setFacing' || c.method === 'face') && c.hotspot === 'busker');

  it('turns a character in a cutscene: to a point or the camera for good, to the player for now', async () => {
    await start(
      watching((room) => {
        room.hotspots.find((h: { id: string }) => h.id === 'bar').interactions.unshift({
          verb: 'look',
          effects: [
            { face: { x: 100, y: 520 }, by: 'busker' },
            { face: 'player', by: 'busker' },
            { face: 'camera', by: 'busker' },
          ],
        });
      }),
    );
    game.dispatch({ type: 'activate', hotspot: 'bar' });
    while (game.state.walk || game.state.cue) await frames(100);
    expect(turns()).toEqual([
      { method: 'setFacing', hotspot: 'busker', toward: { x: 100, y: 520 } },
      { method: 'face', hotspot: 'busker', toward: 'player' },
      { method: 'setFacing', hotspot: 'busker', toward: 'camera' },
    ]);
  });

  it('lets a character a `move` takes somewhere face the way it walked', async () => {
    await start(
      watching((room) => {
        room.hotspots.find((h: { id: string }) => h.id === 'bar').interactions.unshift({
          verb: 'look',
          effects: [{ move: 'busker', to: { x: 200, y: 520 } }],
        });
      }),
    );
    game.dispatch({ type: 'activate', hotspot: 'bar' });
    while (game.state.walk || game.state.cue) await frames(100);
    const at = renderer.calls.findIndex((c) => c.method === 'setFacing' && c.hotspot === 'busker' && c.toward === null);
    expect(at).toBeGreaterThan(-1);
    expect(renderer.calls[at + 1]).toMatchObject({ method: 'moveEntity', hotspot: 'busker' });
  });

  it('turns a character on its rounds to the player pointing at it, and lets it stand idle after, turning back', async () => {
    await start(
      watching((room) => {
        room.hotspots.find((h: { id: string }) => h.id === 'busker').target.patrol = { path: [{ x: 800, y: 520 }], pauseMs: 60_000 };
      }),
    );
    const clips = () => renderer.calls.flatMap((c) => (c.method === 'play' && c.who === 'busker' ? [c.clip] : []));
    const pointed = (hotspot: string | null) => {
      // The fake renderer picks only floor: what is under the pointer is the test's to say.
      vi.spyOn(renderer, 'pick').mockReturnValue(hotspot === null ? { kind: 'none' } : { kind: 'hotspot', hotspot });
      renderer.canvas().dispatchEvent(new MouseEvent('pointermove'));
    };
    // Pointed at while it stands at home: it turns to the player.
    pointed('busker');
    await frames(200);
    expect(renderer.calls).toContainEqual({ method: 'face', hotspot: 'busker', toward: 'player' });
    const before = clips().length;
    pointed(null);
    await frames(LINGER_MS + 200);
    // Done with: it stands idle again, which turns it back to the stage (the renderer's part).
    expect(clips().slice(before)).toContain('idle');
  });
});
