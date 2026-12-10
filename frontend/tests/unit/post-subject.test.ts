import { describe, expect, it } from 'vitest';
import type { Content, GameEvent, GameState } from '../../src/domain';
import type { Session } from '../../src/presentation/session';
import { createPostView, subjectOf } from '../../src/presentation/ui/post';

// worlds spec, "A post's photo": a line about a character shows that character.
const content = {
  characters: {
    rival: { name: 'Bark Anthony', model: 'character/rival' },
    'song-master': { name: 'Song Master', model: 'character/song-master' },
    bob: { name: 'Bob', model: 'character/bob' },
    'bob-marrow': { name: 'Bob Marrow', model: 'character/bob-marrow' },
  },
} as unknown as Pick<Content, 'characters'>;

describe('subjectOf', () => {
  it('finds the character a line names', () => {
    expect(subjectOf(content, 'CHARTS: Bark Anthony, Number One, twelve weeks running.')?.id).toBe('rival');
  });
  it('takes the first named, and the longest name where two start at once', () => {
    expect(subjectOf(content, 'Bob Marrow and the Song Master')?.id).toBe('bob-marrow');
    expect(subjectOf(content, 'the song master left, Bark Anthony stayed')?.id).toBe('song-master');
  });
  it('names nobody inside another word', () => {
    expect(subjectOf(content, 'A thread. Bobbing along.')).toBeNull();
  });
});

describe('the post view', () => {
  function online() {
    const listeners: ((event: GameEvent) => void)[] = [];
    const session = {
      content: {
        ...content,
        rooms: { timeline: { world: 'online', model: 'scene/timeline', hotspots: [{ id: 'stories', name: 'Stories', target: { node: 'stories' } }] } },
      },
      state: { room: 'timeline' } as unknown as GameState,
      dispatch: () => [],
      subscribe: (l: (event: GameEvent) => void) => {
        listeners.push(l);
        return () => {};
      },
      isPresent: () => true,
      isUnlocked: () => true,
    } as unknown as Session;
    const send = (event: GameEvent) => listeners.forEach((l) => l(event));
    const photos: string[] = [];
    const view = createPostView(document, session, {
      photo: (hotspot) => `data:prop/${hotspot}`,
      thumbnail: async (model) => {
        photos.push(model);
        return `data:portrait/${model}`;
      },
    });
    document.body.append(view.element);
    return { view, send };
  }

  it('shows the prop, then whoever a line names, kept while later lines name nobody', async () => {
    const { view, send } = online();
    const img = () => view.element.querySelector('img')!.getAttribute('src');
    send({ type: 'interacted', hotspot: 'stories', verb: 'look' });
    expect(view.takes('player')).toBe(true);
    // A look's lines all come at once, and are captions in turn.
    send({ type: 'said', line: 'Stories, spinning round.', by: 'player' });
    send({ type: 'said', line: 'CHARTS: Bark Anthony, Number One.', by: 'player' });
    send({ type: 'said', line: 'And a photo of his new band.', by: 'player' });
    expect(view.element.hidden).toBe(false);
    expect(img()).toBe('data:prop/stories');
    send({ type: 'skipped' });
    await new Promise((r) => setTimeout(r, 0));
    expect(img()).toBe('data:portrait/character/rival');
    send({ type: 'skipped' });
    await new Promise((r) => setTimeout(r, 0));
    expect(img()).toBe('data:portrait/character/rival');
    expect(view.element.querySelector('figcaption')!.textContent).toBe('And a photo of his new band.');
    send({ type: 'hushed' });
    expect(view.element.hidden).toBe(true);
  });
});
