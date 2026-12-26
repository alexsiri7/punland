import { BoxGeometry, Group, Mesh, MeshBasicMaterial, type PlaneGeometry } from 'three';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { SceneSigns } from '../../src/presentation/three3d/signs';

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
    const context = { measureText: () => ({ width: 100 }), fillText: () => {} };
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue(context as never);
    const ready = new Promise<void>((resolve) => (fontsLoaded = resolve));
    Object.defineProperty(document, 'fonts', { configurable: true, value: { ready } });
  });

  afterEach(() => {
    vi.restoreAllMocks();
    Reflect.deleteProperty(document, 'fonts');
  });

  it('disposes of what a sign was drawn with when its text is replaced', async () => {
    const model = sceneWith('band-name', 'follower-sub', 'like-count', 'unread-count');
    const signs = new SceneSigns(model);
    signs.setBandName('The Strays');
    signs.setUnreadCount(42);
    await signs.setPage({ followers: 1, posts: 0 }, []);
    const names = ['band-name-text', 'unread-count-text', 'follower-text', 'like-count-text'];
    const before = names.map((name) => disposals(drawnOn(model, name)[0]!));

    signs.setBandName('The Alley Cats');
    signs.setUnreadCount(0);
    await signs.setPage({ followers: 2, posts: 0 }, []);

    for (const gone of before) expect(gone.sort()).toEqual(ALL);
    for (const name of names) expect(drawnOn(model, name)).toHaveLength(1);
  });

  it('disposes of every sign with the room, and draws none once the fonts load after it', async () => {
    const model = sceneWith('band-name', 'follower-sub', 'like-count', 'unread-count');
    const statics = [...model.children];
    const signs = new SceneSigns(model);
    signs.setBandName(null);
    signs.setUnreadCount(42);
    await signs.setPage({ followers: 1, posts: 0 }, []);
    const drawn = model.children.filter((o): o is Drawn => !statics.includes(o));
    expect(drawn).toHaveLength(4);
    const gone = drawn.map(disposals);

    signs.dispose();
    fontsLoaded();
    await new Promise((resolve) => setTimeout(resolve));

    for (const each of gone) expect(each.sort()).toEqual(ALL);
    expect(model.children).toEqual(statics);
  });
});
