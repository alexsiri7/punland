import { afterEach, describe, expect, it, vi } from 'vitest';
import { playGame } from '../../src/app/game';
import { STAND_MS } from '../../src/app/patrol';
import { GameSession } from '../../src/app/session';
import { validateAssets } from '../../src/assets/validate';
import registryFile from '../../src/assets/models.json';
import { type ContentFiles, loadContent, validateContent } from '../../src/content';
import { type Content, type GameState, newGame } from '../../src/domain';
import { apply, type Command, type GameEvent } from '../../src/rules';
import { FakeRenderer } from './fakes/renderer';
import { content as fixture, edited, editedRoom } from './fixtures/content';
import { modelFiles } from './support/files';

// Scenes spec, "Seats" (#502, schema 1.39): a placement or a patrol stop sits on a seat of the
// room's scene, and the player sits with a `sit` effect and stands with `stand` or a walk.

type Json = Record<string, any>;
const files: ContentFiles = Object.fromEntries(
  Object.entries(import.meta.glob('/src/content/**/*.json', { eager: true, import: 'default' })).map(
    ([path, data]) => [path.replace(/^\/src\//, ''), data],
  ),
);
const PUB = 'content/rooms/pub.json';
const COACH_STATION = 'content/rooms/coach-station.json';
function broken(path: string, edit: (file: Json) => void): ContentFiles {
  const copy = structuredClone(files);
  edit(copy[path] as Json);
  return copy;
}
const hotspot = (room: Json, id: string): Json => room.hotspots.find((h: Json) => h.id === id);

describe('seats in content', () => {
  it("reads a placement's seat, a stop's seat, and the sit and stand effects", () => {
    expect(validateContent(files)).toEqual([]);
    const pub = loadContent(files).rooms.pub!;
    const sheryl = pub.hotspots.find((h) => h.id === 'sheryl-caw')!;
    expect('entity' in sheryl.target && sheryl.target.seat).toBe('fireside_2');
    const crow = pub.hotspots.find((h) => h.id === 'third-crow')!;
    expect('entity' in crow.target && crow.target.patrol?.path.at(-1)).toMatchObject({ seat: 'stool-2' });
    const bench = loadContent(files).rooms['coach-station']!.hotspots.find((h) => h.id === 'bench')!;
    expect(bench.interactions[0]).toMatchObject({ verb: 'sit', effects: [{ sit: 'bench-1' }] });
  });

  it.each<[string, string, (room: Json) => void, RegExp, RegExp]>([
    ['a seat on an object', COACH_STATION, (room) => (hotspot(room, 'coach').target.seat = 'bench-1'), /target\.seat$/, /only a hotspot that places a character/],
    ['a seat with another pose', PUB, (room) => (hotspot(room, 'sheryl-caw').target.pose = 'lean'), /target\.seat$/, /not with the pose lean/],
    ['a seat that is not an id', PUB, (room) => (hotspot(room, 'sheryl-caw').target.seat = 'seat_banquette 2'), /target\.seat$/, /the <id> of its seat_<id> node/],
    ['a stop that sits and has a clip', PUB, (room) => (hotspot(room, 'third-crow').target.patrol.path.at(-1).clip = 'use'), /path\[2\]\.seat$/, /not at a stop with a clip/],
    ['a stand that is not true', COACH_STATION, (room) => (hotspot(room, 'bench').interactions[0].effects = [{ stand: false }]), /effects\[0\]\.stand$/, /must be true/],
  ])('refuses %s', (_, path, edit, field, message) => {
    expect(validateContent(broken(path, edit))).toContainEqual({ file: path, field: expect.stringMatching(field), message: expect.stringMatching(message) });
  });

  it("refuses a seat the room's scene hasn't (asset check)", () => {
    const content = loadContent(broken(PUB, (room) => (hotspot(room, 'sheryl-caw').target.seat = 'throne')));
    expect(validateAssets(registryFile, content, modelFiles)).toContainEqual({
      file: PUB,
      field: 'hotspots[id=sheryl-caw].target.seat',
      message: expect.stringMatching(/"throne" is not a seat of public\/models\/scenes\/pub\.glb/),
    });
    const bench = loadContent(broken(COACH_STATION, (room) => (hotspot(room, 'bench').interactions[0].effects = [{ sit: 'sofa' }])));
    expect(validateAssets(registryFile, bench, modelFiles)).toContainEqual(
      expect.objectContaining({ field: 'hotspots[id=bench].interactions[0].effects[0].sit' }),
    );
  });
});

describe('seats named by nested effects and outside the rooms (asset check)', () => {
  const CHARACTERS = 'content/characters.json';
  const nested = (effect: Json) => (json: Json) => (hotspot(json, 'bench').interactions[0].effects = [effect]);
  const throne = [{ sit: 'throne' }];
  const pins = [{ id: 'a', name: 'A', picture: 'pictures/station/a.webp' }, { id: 'b', name: 'B', picture: 'pictures/station/b.webp' }];

  it.each<[string, string, (json: Json) => void, string]>([
    ["a prompt's option", COACH_STATION, nested({ prompt: 'Sit?', options: [{ text: 'Yes', effects: throne }] }), 'hotspots[id=bench].interactions[0].effects[0].options[0].effects[0].sit'],
    ["a string board's onSolved", COACH_STATION, nested({ connect: pins, links: [['a', 'b']], onSolved: throne }), 'hotspots[id=bench].interactions[0].effects[0].onSolved[0].sit'],
    [
      "a trigger's onFire",
      CHARACTERS,
      (json) => (json.characters.find((c: Json) => c.id === 'cop').triggers = [{ id: 'sat', condition: 'the cat sat', onFire: [{ effects: throne }] }]),
      'characters[id=cop].triggers[id=sat].onFire[0].effects[0].sit',
    ],
  ])('refuses a missing seat in %s', (_, path, edit, field) => {
    const issues = validateAssets(registryFile, loadContent(broken(path, edit)), modelFiles);
    expect(issues).toEqual([{ file: path, field, message: expect.stringMatching(/"throne" is not a seat/) }]);
  });
});

// scenes spec, "Pulling the camera back": Scenario: A pull back to a camera the scene lacks
describe('a pull back in content', () => {
  it("refuses a camera the room's scene hasn't (asset check)", () => {
    const content = loadContent(
      broken(COACH_STATION, (room) => (hotspot(room, 'bench').interactions[0].effects = [{ pullBack: 'aerial' }, { zoomOut: true }])),
    );
    expect(validateAssets(registryFile, content, modelFiles)).toContainEqual({
      file: COACH_STATION,
      field: 'hotspots[id=bench].interactions[0].effects[0].pullBack',
      message: expect.stringMatching(/"aerial" is not a camera of public\/models\/scenes\/coach-station\.glb: it has no node "cam_aerial"/),
    });
  });
});

/** The fixture's bar sits the player on a seat when clicked. */
const barDoes = (effects: unknown[]) =>
  edited({
    'rooms/pub': (room) => room.hotspots.find((h: { id: string }) => h.id === 'bar').interactions.unshift({ verb: 'sit', effects }),
  });
const inPub = (given = fixture): GameState => ({ ...newGame(given), room: 'pub', at: { x: 800, y: 550 } });
function run(given: Content, state: GameState, command: Command): { state: GameState; events: GameEvent[] } {
  let step = apply(given, state, command);
  let events = step.events;
  for (let i = 0; i < 2000 && (step.state.walk || step.state.cue); i++) {
    step = apply(given, step.state, { type: 'tick', dtMs: 100 });
    events = [...events, ...step.events];
  }
  return { state: step.state, events };
}
const seatEvents = (events: GameEvent[]) => events.filter((e) => e.type === 'sat' || e.type === 'stood');

describe('the player sitting (rules)', () => {
  it('sits with a sit effect, and stands up before walking', () => {
    const given = barDoes([{ sit: 'stool-1' }]);
    const sat = run(given, inPub(given), { type: 'activate', hotspot: 'bar' });
    expect(seatEvents(sat.events)).toEqual([{ type: 'sat', seat: 'stool-1' }]);
    expect(sat.state.seated).toBe('stool-1');
    const walked = apply(given, sat.state, { type: 'walk', to: { x: 300, y: 560 } });
    expect(walked.events[0]).toEqual({ type: 'stood' });
    expect(walked.state.seated).toBeUndefined();
    expect(walked.state.walk).not.toBeNull();
  });

  it('stands with a stand effect, and on hiding or leaving the room; a stand while standing does nothing', () => {
    const given = barDoes([{ sit: 'stool-1' }, { stand: true }, { stand: true }, { sit: 'stool-1' }, { hide: 'player' }, { show: 'player' }]);
    const { state, events } = run(given, inPub(given), { type: 'activate', hotspot: 'bar' });
    expect(seatEvents(events)).toEqual([{ type: 'sat', seat: 'stool-1' }, { type: 'stood' }, { type: 'sat', seat: 'stool-1' }, { type: 'stood' }]);
    expect(state.seated).toBeUndefined();
    const left = run(given, { ...inPub(given), seated: 'stool-1' }, { type: 'activate', hotspot: 'door' });
    expect(left.state.room).toBe('street');
    expect(left.state.seated).toBeUndefined();
  });

  it('does not sit on a seat a character placed in the room sits on', () => {
    const given = edited({
      'rooms/pub': (room) => {
        room.hotspots.find((h: { id: string }) => h.id === 'busker').target.seat = 'stool-1';
        room.hotspots.find((h: { id: string }) => h.id === 'bar').interactions.unshift({ verb: 'look', effects: [{ sit: 'stool-1' }] });
      },
    });
    const { state, events } = run(given, inPub(given), { type: 'activate', hotspot: 'bar' });
    expect(seatEvents(events)).toEqual([]);
    expect(state.seated).toBeUndefined();
  });
});

describe('a character sitting (rules, schema 1.76)', () => {
  it('a sit with `by` sits that character on the seat, and a stand with `by` stands it up', () => {
    const given = barDoes([{ sit: 'stool-1', by: 'busker' }, { stand: true, by: 'busker' }]);
    const { state, events } = run(given, inPub(given), { type: 'activate', hotspot: 'bar' });
    expect(seatEvents(events)).toEqual([
      { type: 'sat', seat: 'stool-1', who: 'busker' },
      { type: 'stood', who: 'busker' },
    ]);
    // The player's own seat is untouched.
    expect(state.seated).toBeUndefined();
  });

  it('does not sit a character on the seat the player sits on', () => {
    const given = barDoes([{ sit: 'stool-1' }, { sit: 'stool-1', by: 'busker' }]);
    const { events } = run(given, inPub(given), { type: 'activate', hotspot: 'bar' });
    expect(seatEvents(events)).toEqual([{ type: 'sat', seat: 'stool-1' }]);
  });

  it('reads `by` on sit and stand, and refuses a character the game hasn\'t', () => {
    const ok = broken(COACH_STATION, (room) => (hotspot(room, 'bench').interactions[0].effects = [{ sit: 'bench-1', by: 'cop' }, { stand: true, by: 'cop' }]));
    expect(validateContent(ok)).toEqual([]);
    const bad = broken(COACH_STATION, (room) => (hotspot(room, 'bench').interactions[0].effects = [{ sit: 'bench-1', by: 'nobody' }]));
    expect(validateContent(bad)).toContainEqual({ file: COACH_STATION, field: expect.stringMatching(/effects\[0\]\.by$/), message: expect.any(String) });
  });
});

describe('sitting (app)', () => {
  let container: HTMLElement;
  let renderer: FakeRenderer;
  let game: GameSession;

  afterEach(() => {
    container.remove();
    vi.useRealTimers();
  });

  async function start(given: Content) {
    vi.useFakeTimers();
    container = document.createElement('div');
    document.body.append(container);
    renderer = new FakeRenderer();
    game = new GameSession(given, inPub(given), { save: async () => {} });
    await playGame(container, game, renderer, { turn: () => new Promise(() => {}) });
  }
  async function frames(ms: number, each = 100) {
    for (let t = 0; t < ms; t += each) {
      renderer.step(each);
      await vi.advanceTimersByTimeAsync(0);
    }
  }
  const sits = (who: string) => renderer.calls.flatMap((c) => (c.method === 'sit' && c.who === who ? [c.seat] : []));

  it("sits the player down in the renderer, plays `sit` as theirs, and stands them up to walk", async () => {
    const given = barDoes([{ sit: 'stool-1' }]);
    await start(given);
    game.dispatch({ type: 'activate', hotspot: 'bar' });
    await frames(3000);
    expect(sits('player')).toEqual(['stool-1']);
    expect(container.dataset.playerAnimation).toBe('sit');
    game.dispatch({ type: 'walk', to: { x: 300, y: 560 } });
    await frames(200);
    expect(sits('player')).toEqual(['stool-1', null]);
    expect(container.dataset.playerAnimation).toBe('walk');
  });

  it('sits a character down in the renderer with a sit `by` it (schema 1.76)', async () => {
    const given = barDoes([{ sit: 'stool-1', by: 'busker' }]);
    await start(given);
    game.dispatch({ type: 'activate', hotspot: 'bar' });
    await frames(3000);
    expect(sits('busker')).toEqual(['stool-1']);
    expect(sits('player')).toEqual([]);
    expect(container.dataset.playerAnimation).not.toBe('sit');
  });

  it('draws a placement on its seat, seated', async () => {
    const given = edited({ 'rooms/pub': (room) => (room.hotspots.find((h: { id: string }) => h.id === 'busker').target.seat = 'stool-2') });
    await start(given);
    const show = renderer.calls.find((c) => c.method === 'show');
    const busker = show?.method === 'show' ? show.view.entities.find((e) => e.hotspot === 'busker') : undefined;
    expect(busker).toMatchObject({ seat: 'stool-2', pose: 'sit' });
  });

  it('A seat on the rounds: sits down at a stop with a seat, and stands up before walking on', async () => {
    const given = editedRoom('pub', (room) => {
      const busker = room.hotspots.find((h: { id: string }) => h.id === 'busker');
      busker.target.patrol = { path: [{ at: { x: 800, y: 520 }, seat: 'stool-1' }], pauseMs: 3000 };
    });
    await start(given);
    const moves = () => renderer.calls.filter((c) => c.method === 'moveEntity' && c.hotspot === 'busker');
    while (moves().at(-1)?.method !== 'moveEntity' || (moves().at(-1) as { to: { x: number } }).to.x !== 800) await frames(100);
    await frames(100);
    expect(sits('busker')).toEqual(['stool-1']);
    // Its pause over, it stands up and walks on only once it is up.
    const before = moves().length;
    await frames(3000);
    expect(sits('busker')).toEqual(['stool-1', null]);
    const stoodAt = moves().length;
    expect(stoodAt).toBe(before);
    await frames(STAND_MS + 200);
    expect(moves().length).toBeGreaterThan(stoodAt);
  });
});
