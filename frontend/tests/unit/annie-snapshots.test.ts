import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';
import { type Content, fromSave, type GameState } from '../../src/domain';
import { allHold } from '../../src/rules';
import { edited } from './fixtures/content';

// scripts/annie-snapshots.mjs posts each room of a deploy to Annie with its things (#130): a
// thing's key, kind and look text are what Annie outlines and shows.

const SCRIPT = '../../scripts/annie-snapshots.mjs';
interface Box {
  x: number;
  y: number;
  w: number;
  h: number;
}
interface Script {
  post(
    annie: { url: string; token: string; project: string; build: string },
    room: string,
    slug: string,
    png: Uint8Array,
    things: object[],
  ): Promise<void>;
  snapshotThings(
    content: Content,
    holds: typeof allHold,
    state: GameState,
    boxes: Map<string, Box>,
    protagonist: string,
  ): { key: string; name: string; description: string; kind: string; box: Box }[];
}

const content = edited({
  'rooms/pub': (room) => {
    room.hotspots.find((h: { id: string }) => h.id === 'bar').interactions[0].effects = [
      { say: 'A long bar.' },
      { wait: 100 },
      { say: 'Sticky, too.' },
    ];
  },
  'rooms/street': (room) => {
    room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions = [
      { verb: 'look', when: [{ flag: 'closed' }], effects: [{ say: 'Closed for good.' }] },
      { verb: 'look', effects: [{ say: 'Open late.' }] },
    ];
  },
});
const inRoom = (room: string): GameState => fromSave({ version: 1, room, visited: [room] }, content);
const box = (x: number): Box => ({ x, y: 100, w: 50, h: 80 });

describe('the Annie snapshots', () => {
  it("send a room's hotspots on screen, in room order, with their kind and look text", async () => {
    const { snapshotThings }: Script = await import(/* @vite-ignore */ SCRIPT);
    const boxes = new Map([
      ['bar', box(500)],
      ['bartender', box(1000)],
      ['door', box(100)],
    ]);
    // Every line of the look, not only its first.
    expect(snapshotThings(content, allHold, inRoom('pub'), boxes, 'Paws Anka')).toEqual([
      { key: 'door', name: 'Street door', description: '', kind: 'scene', box: box(100) },
      { key: 'bar', name: 'Bar', description: 'A long bar. Sticky, too.', kind: 'scene', box: box(500) },
      { key: 'bartender', name: 'Bartender', description: '', kind: 'character', box: box(1000) },
    ]);
  });

  it('describe a hotspot by the look whose conditions hold in the room as captured', async () => {
    const { snapshotThings }: Script = await import(/* @vite-ignore */ SCRIPT);
    const boxes = new Map([['sign', box(800)]]);
    const description = (state: GameState) =>
      snapshotThings(content, allHold, state, boxes, 'Paws Anka').map((thing) => thing.description);
    const fresh = inRoom('street');

    expect(description(fresh)).toEqual(['Open late.']);
    expect(description({ ...fresh, flags: { closed: true } })).toEqual(['Closed for good.']);
  });
});

describe('model ids', () => {
  it("lists every model in the game's registry, for a render of each", async () => {
    const { modelIds } = await import(SCRIPT);
    const ids: string[] = modelIds('.');
    expect(ids).toContain('character/rival');
    expect(ids.every((id) => /^(character|object|scene)\/[a-z0-9-]+$/.test(id))).toBe(true);
  });
});

describe('posting a room', () => {
  const annie = { url: 'https://annie.test', token: 't', project: 'p', build: 'b' };
  const answer = (status: number, body: object) =>
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status })));
  let post: Script['post'];
  const postGreenroom = () => post(annie, 'greenroom', 'greenroom', new Uint8Array(), []);

  // Not in each test: one that fakes the timers would run them before the import is done.
  beforeAll(async () => {
    ({ post } = await import(/* @vite-ignore */ SCRIPT));
  });
  beforeEach(() => {
    vi.spyOn(console, 'log').mockImplementation(() => {});
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('only warns about a room Annie has no location for yet', async () => {
    answer(404, { error: 'Unknown location', knownSlugs: ['pub'] });
    await postGreenroom();
    expect(console.log).toHaveBeenCalledExactlyOnceWith(expect.stringMatching(/^::warning::.*greenroom/));
  });

  it('fails when Annie does not know the project', async () => {
    answer(404, { error: 'Project not found' });
    await expect(postGreenroom()).rejects.toThrow();
  });

  it('gets through when Annie fails once and then answers', async () => {
    vi.useFakeTimers();
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(new Response('Bad gateway', { status: 502 }))
      .mockResolvedValueOnce(new Response('{}', { status: 201 }));
    vi.stubGlobal('fetch', fetch);
    const posted = expect(postGreenroom()).resolves.toBeUndefined();
    await vi.runAllTimersAsync();
    await posted;
    expect(fetch).toHaveBeenCalledTimes(2);
  });

  it('fails when Annie keeps failing', async () => {
    vi.useFakeTimers();
    answer(502, {});
    const posted = expect(postGreenroom()).rejects.toThrow('502');
    await vi.runAllTimersAsync();
    await posted;
  });
});
