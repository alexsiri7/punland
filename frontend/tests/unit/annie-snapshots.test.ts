import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { loadContent } from '../../src/content';
import { fromSave, type GameState } from '../../src/domain';
import { allHold } from '../../src/rules';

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
  snapshotThings(
    content: ReturnType<typeof loadContent>,
    holds: typeof allHold,
    state: GameState,
    boxes: Map<string, Box>,
    protagonist: string,
  ): { key: string; name: string; description: string; kind: string; box: Box }[];
}

const content = loadContent();
const inRoom = (room: string): GameState => fromSave({ version: 1, room, visited: [room] }, content);
const box = (x: number): Box => ({ x, y: 100, w: 50, h: 80 });

describe('the Annie snapshots', () => {
  it("send a room's hotspots on screen, in room order, with their kind and look text", async () => {
    const { snapshotThings }: Script = await import(/* @vite-ignore */ SCRIPT);
    const boxes = new Map([
      ['fame', box(500)],
      ['bartender', box(1000)],
      ['door', box(100)],
    ]);
    const fame = content.rooms.pub!.hotspots.find((h) => h.id === 'fame')!;
    // Every line of the look, such as the Wall of Fame's one per band picture.
    const look = fame.interactions
      .find((i) => i.verb === 'look')!
      .effects.flatMap((e) => ('say' in e ? [e.say] : []))
      .join(' ');

    expect(snapshotThings(content, allHold, inRoom('pub'), boxes, 'Paws Anka')).toEqual([
      { key: 'door', name: 'Street door', description: '', kind: 'scene', box: box(100) },
      { key: 'bartender', name: 'Nina', description: '', kind: 'character', box: box(1000) },
      { key: 'fame', name: fame.name, description: look, kind: 'scene', box: box(500) },
    ]);
  });

  it('describe a hotspot by the look whose conditions hold in the room as captured', async () => {
    const { snapshotThings }: Script = await import(/* @vite-ignore */ SCRIPT);
    const boxes = new Map([['intercom', box(800)]]);
    const description = (state: GameState) =>
      snapshotThings(content, allHold, state, boxes, 'Paws Anka').map((thing) => thing.description);
    const fresh = inRoom('high-street');

    expect(description(fresh)).toEqual(['A buzzer marked "S.M.". Whoever that is.']);
    expect(description({ ...fresh, flags: { 'song-lesson': true } })).toEqual([
      "Nobody's home any more.",
    ]);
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
  const postGreenroom = async () => {
    const { post } = await import(/* @vite-ignore */ SCRIPT);
    await post(annie, 'greenroom', 'greenroom', new Uint8Array(), []);
  };

  beforeEach(() => {
    vi.spyOn(console, 'log').mockImplementation(() => {});
  });
  afterEach(() => {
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
});
