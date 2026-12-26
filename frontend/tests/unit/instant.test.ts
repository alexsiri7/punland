import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Command, Content, GameEvent, GameState } from '../../src/domain';
import type { Session } from '../../src/presentation/session';
import { createInstantPrint } from '../../src/presentation/ui/instant';
import { loadContent } from '../../src/content';
import { validatePinPictures } from '../../src/assets/pictures';
import { pictureFiles } from './support/files';

// Instant photos (schema 1.98, presentation/ui/instant.ts): an item with a `photo` is shown over
// the game as a print when it goes into the bag (Starchy's camera clicks in Act 3), and again
// when the player inspects it.

function fakeSession() {
  const listeners: ((event: GameEvent) => void)[] = [];
  const session: Session = {
    content: {
      items: {
        'photo-paw-print': { name: 'Photo: the paw print', noUse: '', photo: 'pictures/detectives-office/paw-print.webp' },
        guitar: { name: 'Guitar', noUse: '' },
      },
    } as unknown as Content,
    state: { room: 'flat' } as unknown as GameState,
    dispatch: () => [],
    subscribe: (listener) => {
      listeners.push(listener);
      return () => {};
    },
    isPresent: () => true,
    isUnlocked: () => true,
  };
  const send = (event: GameEvent) => listeners.forEach((l) => l(event));
  return { session, send };
}

// scenes spec, "A photo taken in a cutscene" (schema 1.106).
describe("a snap's print", () => {
  afterEach(() => {
    vi.useRealTimers();
    document.body.replaceChildren();
  });

  const mount = (photo: string | null) => {
    const { session, send } = fakeSession();
    const sent: Command[] = [];
    const cued = { ...session, state: { room: 'photo-booth', cue: { ms: 3000 } } as unknown as GameState };
    cued.dispatch = (command) => {
      sent.push(command);
      return [];
    };
    const print = createInstantPrint(document, cued, {}, { groupPhoto: () => photo });
    document.body.append(print.element);
    return { print, send, sent };
  };

  it('shows everyone in the room, and goes by itself when its time is up', () => {
    vi.useFakeTimers();
    const { print, send, sent } = mount('data:image/jpeg;base64,AAAA');
    send({ type: 'snapped', text: 'The Strays', ms: 3000 });
    expect(print.open()).toBe(true);
    expect(print.element.querySelector('img')?.getAttribute('src')).toBe('data:image/jpeg;base64,AAAA');
    expect(print.element.querySelector('figcaption')?.textContent).toBe('The Strays');
    // It isn't kept: nothing to put in the bag.
    expect(print.element.querySelector<HTMLElement>('.instant-keep')!.hidden).toBe(true);
    vi.advanceTimersByTime(3000);
    expect(print.open()).toBe(false);
    expect(sent).toEqual([]);
  });

  it('goes on with the cutscene on a click or Escape, and goes when the wait is skipped', () => {
    const { print, send, sent } = mount('data:image/jpeg;base64,AAAA');
    send({ type: 'snapped', text: 'The Strays', ms: 3000 });
    print.element.click();
    expect(print.open()).toBe(false);
    expect(sent).toEqual([{ type: 'skip' }]);

    send({ type: 'snapped', text: 'The Strays', ms: 3000 });
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    expect(print.open()).toBe(false);
    expect(sent.splice(0)).toEqual([{ type: 'skip' }, { type: 'skip' }]);

    send({ type: 'snapped', text: 'The Strays', ms: 3000 });
    send({ type: 'skipped', hurried: true });
    expect(print.open()).toBe(false);
    expect(sent).toEqual([]);
  });

  it('shows no print when there is no picture to take', () => {
    const { print, send } = mount(null);
    send({ type: 'snapped', text: 'The Strays', ms: 3000 });
    expect(print.open()).toBe(false);
  });
});

describe('instant photos', () => {
  afterEach(() => document.body.replaceChildren());

  it('shows the print, developing, when a photo goes into the bag, and puts it away on a click', () => {
    const { session, send } = fakeSession();
    const shown: string[] = [];
    const print = createInstantPrint(document, session, { photo: (file) => shown.push(file) });
    document.body.append(print.element);

    send({ type: 'itemAdded', item: 'guitar' });
    expect(print.open()).toBe(false);

    send({ type: 'itemAdded', item: 'photo-paw-print' });
    expect(print.open()).toBe(true);
    expect(print.element.classList.contains('developing')).toBe(true);
    expect(print.element.querySelector('img')?.getAttribute('src')).toBe('/pictures/detectives-office/paw-print.webp');
    expect(print.element.querySelector('figcaption')?.textContent).toBe('Photo: the paw print');

    print.element.querySelector<HTMLButtonElement>('.instant-keep')!.click();
    expect(print.open()).toBe(false);
    expect(shown).toEqual(['pictures/detectives-office/paw-print.webp', '']);
  });

  it('shows a print again, developed, from the bag, and closes on Escape', () => {
    const { session } = fakeSession();
    const print = createInstantPrint(document, session);
    document.body.append(print.element);
    print.show('photo-paw-print');
    expect(print.open()).toBe(true);
    expect(print.element.classList.contains('developing')).toBe(false);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    expect(print.open()).toBe(false);
  });

  it('puts the print away when the room changes', () => {
    const { session, send } = fakeSession();
    const print = createInstantPrint(document, session);
    send({ type: 'itemAdded', item: 'photo-paw-print' });
    send({ type: 'roomChanged', room: 'street' } as GameEvent);
    expect(print.open()).toBe(false);
  });

  it("gives a print for each of Starchy's camera clicks in Act 3", () => {
    const content = loadContent();
    const gives = (room: string) =>
      JSON.stringify(content.rooms[room]).match(/"give":"photo-[a-z-]+"/g)?.map((g) => g.slice(8, -1)) ?? [];
    expect(gives('flat')).toEqual(['photo-old-page', 'photo-paw-print']);
    expect(gives('bark-flat')).toEqual(['photo-fridge', 'photo-cuffs', 'photo-notepad', 'photo-bark-print']);
    expect(validatePinPictures(content, pictureFiles)).toEqual([]);
  });

  it('reports a photo that is not under public/', () => {
    const content = loadContent();
    const broken = {
      ...content,
      items: { ...content.items, 'photo-x': { name: 'X', noUse: '', photo: 'pictures/nowhere/x.webp' } },
    } as Content;
    expect(validatePinPictures(broken, pictureFiles)).toContainEqual(
      expect.objectContaining({ field: 'items.photo-x.photo' }),
    );
  });
});
