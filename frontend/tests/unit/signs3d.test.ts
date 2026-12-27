import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { BoxGeometry, Group, Mesh, MeshBasicMaterial, type PlaneGeometry } from 'three';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { readGlb } from '../../src/assets/glb';
import { SceneSigns, SIGN_NODES } from '../../src/presentation/three3d/signs';

// The scene's live signs own a canvas texture each (#1076): one left behind leaks on the GPU.

type Drawn = Mesh<PlaneGeometry, MeshBasicMaterial>;

function sceneWith(...names: string[]): Group {
  const model = new Group();
  for (const name of names) {
    const text = new Mesh(new BoxGeometry(1, 0.2, 0.02), new MeshBasicMaterial());
    text.name = name;
    model.add(text);
  }
  return model;
}

/** A feed whose photo frames' wall is behind its signs. */
function feedWithFrames(): Group {
  const model = sceneWith('follower-sub');
  model.add(new Mesh(new BoxGeometry(8, 4, 0.02), new MeshBasicMaterial()));
  return model;
}

const facesOn = (model: Group) => model.children.filter((o): o is Drawn => o.name.startsWith('page-face-'));

const drawnOn = (model: Group, name: string) => model.children.filter((o): o is Drawn => o.name === name);

/** Which of a drawn sign's GPU resources have been disposed of, as they are. */
function disposals({ geometry, material }: Drawn): string[] {
  const gone: string[] = [];
  geometry.addEventListener('dispose', () => gone.push('geometry'));
  material.addEventListener('dispose', () => gone.push('material'));
  material.map!.addEventListener('dispose', () => gone.push('texture'));
  return gone;
}

const ALL = ['geometry', 'material', 'texture'];

describe('the live signs of a scene', () => {
  let fontsLoaded: () => void;

  beforeEach(() => {
    // jsdom draws no canvas and loads no fonts.
    const context = { measureText: () => ({ width: 100 }), fillText: () => {}, fillRect: () => {}, drawImage: () => {} };
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(context as never);
    const ready = new Promise<void>((resolve) => (fontsLoaded = resolve));
    Object.defineProperty(document, 'fonts', { configurable: true, value: { ready } });
  });

  afterEach(() => {
    vi.restoreAllMocks();
    Reflect.deleteProperty(document, 'fonts');
    Reflect.deleteProperty(HTMLImageElement.prototype, 'decode');
  });

  it.each([
    ['feed', 'band'],
    ['feed', 'followers'],
    ['feed', 'likes'],
    ['inbox', 'unread'],
    ['phone-map', 'badge'],
  ] as const)('finds in the shipped %s model the text its %s sign takes the place of', (scene, sign) => {
    const file = resolve(import.meta.dirname, `../../public/models/scenes/${scene}.glb`);
    expect(readGlb(readFileSync(file)).nodes.map((node) => node.name)).toContain(SIGN_NODES[sign]);
  });

  it('disposes of what a sign was drawn with when its text is replaced', async () => {
    const model = sceneWith('band-name', 'follower-sub', 'like-count', 'unread-count', 'inbox-badge-42');
    const signs = new SceneSigns(model);
    signs.setBandName('The Strays');
    signs.setUnreadCount(42);
    await signs.setPage({ followers: 1, posts: 0 }, []);
    const names = ['band-name-text', 'unread-count-text', 'follower-text', 'like-count-text', 'inbox-badge-text'];
    const before = names.map((name) => disposals(drawnOn(model, name)[0]!));

    signs.setBandName('The Alley Cats');
    signs.setUnreadCount(0);
    await signs.setPage({ followers: 2, posts: 0 }, []);

    for (const gone of before) expect(gone.sort()).toEqual(ALL);
    for (const name of names) expect(drawnOn(model, name)).toHaveLength(1);
  });

  it('stands a sign in its place when it is drawn while the page is still being built, scaled down', async () => {
    const page = sceneWith('band-name');
    page.position.set(1.66, 0, -1.25);
    const model = new Group().add(page);
    const signs = new SceneSigns(model);
    signs.setBandName(null);
    const place = drawnOn(page, 'band-name-text')[0]!.position.clone();

    page.scale.setScalar(0.001);
    signs.setBandName('Bandy');
    expect(drawnOn(page, 'band-name-text')[0]!.position.distanceTo(place)).toBeLessThan(1e-6);

    // And when it is drawn again as the page's fonts load.
    fontsLoaded();
    await document.fonts.ready;
    expect(drawnOn(page, 'band-name-text')[0]!.position.distanceTo(place)).toBeLessThan(1e-6);
  });

  it("shows the inbox's unread count on the phone's Inbox badge", () => {
    const model = sceneWith('inbox-badge-42');
    const signs = new SceneSigns(model);
    signs.setUnreadCount(42);
    expect(signs.unreadCount).toBe('42');
    signs.setUnreadCount(0);
    expect(signs.unreadCount).toBe('0');
    expect(model.getObjectByName('inbox-badge-42')!.visible).toBe(false);
    expect(drawnOn(model, 'inbox-badge-text')).toHaveLength(1);
  });

  it('disposes of every sign with the room, and draws none once the fonts load after it', async () => {
    const model = sceneWith('band-name', 'follower-sub', 'like-count', 'unread-count', 'inbox-badge-42');
    const statics = [...model.children];
    const signs = new SceneSigns(model);
    signs.setBandName(null);
    signs.setUnreadCount(42);
    await signs.setPage({ followers: 1, posts: 0 }, []);
    const drawn = model.children.filter((o): o is Drawn => !statics.includes(o));
    expect(drawn).toHaveLength(5);
    const gone = drawn.map(disposals);

    signs.dispose();
    fontsLoaded();
    await new Promise((resolve) => setTimeout(resolve));

    for (const each of gone) expect(each.sort()).toEqual(ALL);
    expect(model.children).toEqual(statics);
  });

  /** jsdom decodes no images: every face's image is up once `decoded` is. */
  const decodeWith = (decoded: Promise<void>) =>
    Object.defineProperty(HTMLImageElement.prototype, 'decode', { configurable: true, value: () => decoded });

  it("disposes of a photo frame's face when the page is drawn without it", async () => {
    decodeWith(Promise.resolve());
    const model = feedWithFrames();
    const signs = new SceneSigns(model);
    await signs.setPage({ followers: 1, posts: 0 }, ['paws.png', 'drums.png']);
    const [paws, drums] = facesOn(model);
    const pawsGone = disposals(paws!);
    const drumsGone = disposals(drums!);

    await signs.setPage({ followers: 1, posts: 0 }, ['paws.png']);

    expect(pawsGone.sort()).toEqual(ALL);
    expect(drumsGone.sort()).toEqual(ALL);
    expect(facesOn(model).map((face) => face.name)).toEqual(['page-face-0']);
  });

  it("disposes of the photo frames' faces with the room, and shows none that loads after it", async () => {
    decodeWith(Promise.resolve());
    const model = feedWithFrames();
    const signs = new SceneSigns(model);
    await signs.setPage({ followers: 1, posts: 0 }, ['paws.png']);
    const gone = disposals(facesOn(model)[0]!);
    signs.dispose();
    expect(gone.sort()).toEqual(ALL);
    expect(facesOn(model)).toEqual([]);

    let load!: () => void;
    decodeWith(new Promise((resolve) => (load = resolve)));
    const left = feedWithFrames();
    const leftSigns = new SceneSigns(left);
    const drawing = leftSigns.setPage({ followers: 1, posts: 0 }, ['paws.png']);
    leftSigns.dispose();
    load();
    await drawing;
    expect(facesOn(left)).toEqual([]);
  });
});
