import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { picturesOf, readPictures } from '../../src/assets/pictures';
import picturesJson from '../../src/assets/pictures.json';
import type { Command, Content, GameEvent, GameState } from '../../src/domain';
import type { Session } from '../../src/presentation/session';
import { createPictureView } from '../../src/presentation/ui/picture';
import { loadContent } from '../../src/content';
import { readBytes } from './support/files';

// The picture view (presentation/ui/picture.ts) and the picture registry (assets/pictures.ts):
// a zoom on the Wall of Fame opens its band pictures, one per line, until the zoom ends or the
// player leaves it.

/** A session in the pub that records what is dispatched, and sends the events it is given. */
function fakeSession(cue: { line: boolean } | null = { line: true }) {
  const listeners: ((event: GameEvent) => void)[] = [];
  const dispatched: Command[] = [];
  const state = { room: 'pub', cue } as unknown as GameState;
  const session: Session = {
    content: {
      rooms: {
        pub: {
          model: 'scene/pub',
          hotspots: [
            { id: 'fame', name: 'Wall of Fame', target: { node: 'fame' } },
            { id: 'stage', name: 'Stage', target: { node: 'stage' } },
          ],
        },
      },
    } as unknown as Content,
    state,
    dispatch: (command) => {
      dispatched.push(command);
      // Each skip ends a line; the last one reaches the zoomOut.
      if (command.type === 'skip' && dispatched.length >= 3) {
        (state as { cue: unknown }).cue = null;
        send({ type: 'zoomed', hotspot: null });
      }
      return [];
    },
    subscribe: (listener) => {
      listeners.push(listener);
      return () => {};
    },
    isPresent: () => true,
    isUnlocked: () => true,
  };
  const send = (event: GameEvent) => listeners.forEach((l) => l(event));
  return { session, send, dispatched };
}

const PICTURES = ['pictures/pub/a.webp', 'pictures/pub/b.webp'];

describe('the picture view', () => {
  let shown: string[];
  beforeEach(() => {
    shown = [];
  });
  afterEach(() => {
    document.body.replaceChildren();
  });

  function mount(cue: { line: boolean } | null = { line: true }) {
    const fake = fakeSession(cue);
    const view = createPictureView(
      document,
      fake.session,
      (scene, node) => (scene === 'scene/pub' && node === 'fame' ? PICTURES : []),
      { picture: (file) => shown.push(file) },
    );
    document.body.append(view.element);
    const image = () => view.element.querySelector('img:last-of-type')?.getAttribute('src');
    const caption = () => view.element.querySelector('.picture-caption');
    return { ...fake, view, image, caption };
  }

  it('opens on a zoom on a hotspot whose scene node has pictures, and closes on the zoomOut', () => {
    const { view, send, image } = mount();
    expect(view.open()).toBe(false);
    send({ type: 'zoomed', hotspot: 'fame' });
    expect(view.open()).toBe(true);
    expect(view.element.hidden).toBe(false);
    expect(view.element.getAttribute('aria-label')).toBe('Wall of Fame');
    expect(image()).toBe('/pictures/pub/a.webp');
    send({ type: 'zoomed', hotspot: null });
    expect(view.open()).toBe(false);
    expect(shown).toEqual(['pictures/pub/a.webp', '']);
  });

  it('stays shut for a zoom on a hotspot without pictures: the camera moves in alone', () => {
    const { view, send } = mount();
    send({ type: 'zoomed', hotspot: 'stage' });
    expect(view.open()).toBe(false);
  });

  it('shows one picture for each line said, the line as its caption, and keeps the last', () => {
    const { send, image, caption } = mount();
    send({ type: 'zoomed', hotspot: 'fame' });
    expect(caption()?.hasAttribute('hidden')).toBe(true);
    send({ type: 'said', line: 'First band.', by: 'player' });
    expect(image()).toBe('/pictures/pub/a.webp');
    expect(caption()?.textContent).toBe('First band.');
    send({ type: 'said', line: 'Second band.', by: 'player' });
    expect(image()).toBe('/pictures/pub/b.webp');
    send({ type: 'said', line: 'And another.', by: 'player' });
    expect(image()).toBe('/pictures/pub/b.webp');
    expect(caption()?.textContent).toBe('And another.');
  });

  it('keeps the picture before in sight until the next one has loaded', () => {
    const { view, send, caption } = mount();
    send({ type: 'zoomed', hotspot: 'fame' });
    send({ type: 'said', line: 'First band.', by: 'player' });
    // jsdom fetches no pictures: each has loaded once the test says so.
    view.element.querySelector('img')!.dispatchEvent(new Event('load'));
    send({ type: 'said', line: 'Second band.', by: 'player' });
    const [first, second] = Array.from(view.element.querySelectorAll('img'));
    expect(first!.style.visibility).toBe('');
    expect(second!.style.visibility).toBe('hidden');
    second!.dispatchEvent(new Event('load'));
    expect(second!.style.visibility).toBe('');
    expect(caption()?.textContent).toBe('Second band.');
  });

  it.each([
    ['a click', (el: HTMLElement) => el.click()],
    ['Escape', () => document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))],
    ['Leave', (el: HTMLElement) => el.querySelector<HTMLButtonElement>('.picture-leave')!.click()],
  ])('closes on %s, skipping the lines up to the zoomOut', (_, close) => {
    const { view, send, dispatched } = mount();
    send({ type: 'zoomed', hotspot: 'fame' });
    close(view.element);
    expect(view.open()).toBe(false);
    expect(dispatched).toEqual([{ type: 'skip' }, { type: 'skip' }, { type: 'skip' }]);
  });

  it('ignores Escape while shut, and closes on a room change', () => {
    const { view, send, dispatched } = mount();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    expect(dispatched).toEqual([]);
    send({ type: 'zoomed', hotspot: 'fame' });
    send({ type: 'roomChanged', room: 'opening' } as GameEvent);
    expect(view.open()).toBe(false);
  });

  it("keeps a click from reaching what's behind it", () => {
    const { view, send } = mount(null);
    const behind: string[] = [];
    document.body.addEventListener('click', () => behind.push('click'));
    document.body.addEventListener('pointerdown', () => behind.push('pointerdown'));
    send({ type: 'zoomed', hotspot: 'fame' });
    view.element.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }));
    view.element.click();
    expect(behind).toEqual([]);
    expect(view.open()).toBe(false);
  });
});

describe('the picture registry', () => {
  it('holds together', () => {
    expect(readPictures(picturesJson).problems).toEqual([]);
    expect(readPictures({ pictures: [{ scene: 'pub', node: 'Fame', files: ['x.png'] }] }).problems).toEqual([
      'pictures[0].scene: must be a scene model id',
      'pictures[0].node: must be a node name',
      'pictures[0].files[0]: must be the path of a .webp under public/pictures/',
    ]);
  });

  it("gives the Wall of Fame its band pictures, each a WebP under public/ no more than 2048 px across and light enough for a phone", () => {
    const files = picturesOf('scene/pub' as never, 'fame');
    expect(files.length).toBe(4);
    for (const file of files) {
      const bytes = readBytes(`public/${file}`);
      expect(bytes, file).not.toBeNull();
      const text = (from: number, to: number) => String.fromCharCode(...bytes!.slice(from, to));
      expect(text(0, 4) + text(8, 12), file).toBe('RIFFWEBP');
      expect(bytes!.length, file).toBeLessThan(600 * 1024);
      const { width, height } = webpSize(bytes!);
      expect(Math.max(width, height), file).toBe(2048);
    }
  });

  it("is reached by the pub's Wall of Fame: its look zooms on it and zooms out again", () => {
    const fame = loadContent().rooms.pub!.hotspots.find((h) => h.id === 'fame')!;
    expect(fame.target).toEqual({ node: 'fame' });
    const effects = fame.interactions.find((i) => i.verb === 'look')!.effects;
    expect(effects[0]).toEqual({ zoom: 'fame' });
    expect(effects.at(-1)).toEqual({ zoomOut: true });
    expect(effects.filter((e) => 'say' in e).length).toBe(picturesOf('scene/pub' as never, 'fame').length);
  });
});

/** A WebP's width and height, from its VP8X, VP8 or VP8L header. */
function webpSize(bytes: Uint8Array): { width: number; height: number } {
  const chunk = String.fromCharCode(...bytes.slice(12, 16));
  const u24 = (at: number) => bytes[at]! | (bytes[at + 1]! << 8) | (bytes[at + 2]! << 16);
  if (chunk === 'VP8X') return { width: u24(24) + 1, height: u24(27) + 1 };
  if (chunk === 'VP8 ') {
    return { width: (bytes[26]! | (bytes[27]! << 8)) & 0x3fff, height: (bytes[28]! | (bytes[29]! << 8)) & 0x3fff };
  }
  const b = bytes.slice(21, 25);
  return { width: 1 + (((b[1]! & 0x3f) << 8) | b[0]!), height: 1 + (((b[3]! & 0xf) << 10) | (b[2]! << 2) | (b[1]! >> 6)) };
}
