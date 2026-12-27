import { describe, expect, it } from 'vitest';
import type { Content, GameEvent, GameState } from '../../src/domain';
import type { Session } from '../../src/presentation/session';
import { bandChatters, namedIn, postSubject } from '../../src/domain';
import { createPostView } from '../../src/presentation/ui/post';

// worlds spec, "A post's photo": a post shows who or what it is about.
const content = {
  protagonist: { name: 'Paws', model: 'character/protagonist' },
  objects: { lamp: { name: 'Lamp', model: 'object/lamp' } },
  characters: {
    rival: { name: 'Bark Anthony', model: 'character/rival' },
    'song-master': { name: 'Song Master', model: 'character/song-master' },
    bob: { name: 'Bob', model: 'character/bob' },
    'bob-marrow': { name: 'Bob Marrow', model: 'character/bob-marrow' },
    starchy: { name: 'Starchy', model: 'character/starchy' },
    husk: { name: 'Husk', model: 'character/husk' },
    ruby: { name: 'Ruby Radish', model: 'character/extra-radish' },
    wanted: { name: 'The wanted cat', model: 'character/protagonist' },
    bartender: { name: 'Nina', stranger: 'Bartender', model: 'character/bartender' },
  },
} as unknown as Pick<Content, 'characters' | 'objects' | 'protagonist'>;

const says = (...lines: string[]) => ({ effects: lines.map((say) => ({ say })) });

describe('namedIn', () => {
  it('finds the characters a line names, in order', () => {
    expect(namedIn(content, 'CHARTS: Bark Anthony, Number One, twelve weeks running.')).toEqual(['rival']);
    expect(namedIn(content, 'An ad: STARCHY & HUSK, PRIVATE DETECTIVES.')).toEqual(['starchy', 'husk']);
  });
  it('takes the longest name where two start at once', () => {
    expect(namedIn(content, 'Bob Marrow and the Song Master')).toEqual(['bob-marrow', 'song-master']);
  });
  it('knows an online handle', () => {
    expect(namedIn(content, 'Fan mail, from @RubyRadish: "u were SO good!!"')).toEqual(['ruby']);
  });
  it('knows a character by what the player calls it before its name', () => {
    expect(namedIn(content, 'A message, from the bartender at The Three Crows.')).toEqual(['bartender']);
  });
  it('knows a name in a hashtag', () => {
    expect(namedIn(content, 'Still #FindTheSongMaster. Still nobody.')).toEqual(['song-master']);
  });
  it('names nobody inside another word', () => {
    expect(namedIn(content, 'A thread. Bobbing along.')).toEqual([]);
  });
});

describe('postSubject', () => {
  const node = { target: { node: 'suggested' } } as never;
  it('is whoever the first line that names anyone names, though the look opens on nobody', () => {
    const ad = says("'Suggested for you.' For once, it's right.", 'An ad: STARCHY & HUSK, PRIVATE DETECTIVES.', 'Talk to us.');
    expect(postSubject(content, node, ad as never)).toEqual({ characters: ['starchy', 'husk'] });
  });
  it('is the band when a line is about the band', () => {
    expect(postSubject(content, node, says('Number two in Punland. Only one act left above us now.') as never)).toEqual({ band: true });
    expect(postSubject(content, node, says("{band}'s page.") as never)).toEqual({ band: true });
  });
  it('is the character, object or part of the scene looked at, when the lines name nobody', () => {
    const lines = says('A lamp that will not stop sneezing.');
    expect(postSubject(content, { target: { entity: 'husk', at: { x: 0, z: 0 } } } as never, lines as never)).toEqual({ characters: ['husk'] });
    expect(postSubject(content, { target: { entity: 'lamp', at: { x: 0, z: 0 } } } as never, lines as never)).toEqual({ object: 'lamp' });
    expect(postSubject(content, { target: { entity: 'wanted', at: { x: 0, z: 0 } } } as never, lines as never)).toEqual({ characters: ['player'] });
    expect(postSubject(content, node, lines as never)).toEqual({ node: 'suggested' });
  });
  it('is never just what holds the message: a look naming nobody is about what its spot is about in that act', () => {
    const story = { verb: 'look', when: [{ act: '3' }], effects: [{ say: "The oldest story: the Song Master's flat, empty." }] };
    const again = { verb: 'look', when: [{ act: '3' }], effects: [{ say: 'The stories keep spinning round to that red stain.' }] };
    const idle = { verb: 'look', effects: [{ say: 'A rack of stories, spinning round.' }] };
    const stories = { target: { node: 'stories' }, interactions: [story, again, idle] } as never;
    expect(postSubject(content, stories, again as never)).toEqual({ characters: ['song-master'] });
    // With no act and nothing else to go by, what is there.
    expect(postSubject(content, stories, idle as never)).toEqual({ node: 'stories' });
  });
  it('is the character looked at, with whoever its line names with it, before anyone else named', () => {
    const husk = { target: { entity: 'husk', at: { x: 0, z: 0 } } } as never;
    expect(postSubject(content, husk, says('Husk, the bigger half of Starchy & Husk.') as never)).toEqual({ characters: ['husk', 'starchy'] });
    expect(postSubject(content, husk, says('He reposted us. Bark Anthony is cross.') as never)).toEqual({ characters: ['husk'] });
    const wanted = { target: { entity: 'wanted', at: { x: 0, z: 0 } } } as never;
    expect(postSubject(content, wanted, says('WANTED: the cat who stormed out on the Song Master.') as never)).toEqual({ characters: ['player'] });
  });
});

describe('bandChatters', () => {
  const takes = (id: string) => ({ id: `takes-${id}`, when: [], effects: [{ leave: id }, { set: `took-${id}`, to: true }] });
  const watches = { watches: [takes('ruby'), takes('bob'), takes('husk')] } as never;
  it('is the members of the band', () => {
    const state = { band: [{ character: 'bob', instrument: 'drums' }], flags: { 'took-ruby': true } };
    expect(bandChatters(watches, state as never)).toEqual(['bob']);
  });
  it('is those the story took out of the band, once nobody is in it', () => {
    expect(bandChatters(watches, { band: [], flags: { 'took-bob': true, 'took-husk': true } } as never)).toEqual(['bob', 'husk']);
    expect(bandChatters(watches, { band: [], flags: {} } as never)).toEqual([]);
  });
});

describe('the post view', () => {
  function online(state: object = { room: 'timeline' }) {
    const listeners: ((event: GameEvent) => void)[] = [];
    const session = {
      content: {
        ...content,
        rooms: {
          timeline: { world: 'online', model: 'scene/timeline', hotspots: [{ id: 'stories', name: 'Stories', target: { node: 'stories' } }] },
          feed: { world: 'online', model: 'scene/feed', hotspots: [{ id: 'likes', name: 'Likes', target: { node: 'likes' } }] },
        },
      },
      state: state as unknown as GameState,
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
    return { view, send, photos };
  }

  it('opens on its subject, then whoever a later line names, kept while later lines name nobody', async () => {
    const { view, send } = online();
    const img = () => view.element.querySelector('img')!.getAttribute('src');
    send({ type: 'interacted', hotspot: 'stories', verb: 'look', post: { characters: ['song-master'] } });
    expect(view.takes('player')).toBe(true);
    // A look's lines all come at once, and are captions in turn.
    send({ type: 'said', line: 'Stories, spinning round.', by: 'player' });
    send({ type: 'said', line: 'CHARTS: Bark Anthony, Number One.', by: 'player' });
    send({ type: 'said', line: 'And a photo of his new band.', by: 'player' });
    expect(view.element.hidden).toBe(false);
    await new Promise((r) => setTimeout(r, 0));
    // Never the room around the stories: the one they are about, from the first line.
    expect(img()).toBe('data:portrait/character/song-master');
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

  it('shows the part of the scene for a look about nothing else', () => {
    const { view, send } = online();
    send({ type: 'interacted', hotspot: 'stories', verb: 'look', post: { node: 'stories' } });
    send({ type: 'said', line: 'A rack of stories, spinning round.', by: 'player' });
    expect(view.element.querySelector('img')!.getAttribute('src')).toBe('data:prop/stories');
  });

  it("shows the band's faces in a post on its page, and in Act 3 the thing looked at instead: nobody is left on it", async () => {
    const band = [{ character: 'bob', instrument: 'ukulele' }];
    const look = async (act: string) => {
      const { send, photos } = online({ room: 'feed', act, band });
      send({ type: 'interacted', hotspot: 'likes', verb: 'look', post: { band: true } });
      send({ type: 'said', line: 'A few people sharing us around.', by: 'player' });
      await new Promise((r) => setTimeout(r, 0));
      return photos;
    };
    expect(await look('2')).toEqual(['character/protagonist', 'character/bob']);
    expect(await look('3')).toEqual([]);
  });
});

describe('a message in its post', () => {
  // worlds spec, "A message is in its post".
  function online() {
    const listeners: ((event: GameEvent) => void)[] = [];
    const session = {
      content: {
        ...content,
        rooms: {
          timeline: {
            world: 'online',
            model: 'scene/timeline',
            hotspots: [
              { id: 'suggested', name: 'Suggested for you', target: { node: 'suggested' } },
              { id: 'pigeonholes', name: 'Pigeonholes', target: { node: 'pigeonholes' } },
            ],
          },
        },
      },
      state: { room: 'timeline', band: [] } as unknown as GameState,
      dispatch: () => [],
      subscribe: (l: (event: GameEvent) => void) => {
        listeners.push(l);
        return () => {};
      },
      isPresent: () => true,
      isUnlocked: () => true,
    } as unknown as Session;
    const send = (event: GameEvent) => listeners.forEach((l) => l(event));
    const view = createPostView(document, session, { photo: (h) => `data:prop/${h}`, thumbnail: async (m) => `data:portrait/${m}` });
    const written = () => view.element.querySelector<HTMLElement>('.post-message')!;
    return { view, send, written };
  }

  it("writes an ad's text in the picture, leaves the caption empty, and lets the player's lines be said over his head", async () => {
    const { view, send, written } = online();
    send({ type: 'interacted', hotspot: 'suggested', verb: 'look', post: { characters: ['starchy', 'husk'] }, message: true });
    send({ type: 'captioned', text: 'STARCHY & HUSK, PRIVATE DETECTIVES.', ms: 50 });
    expect(view.element.hidden).toBe(false);
    expect(view.labels()).toBe(true);
    expect(written().hidden).toBe(false);
    expect(written().textContent).toBe('STARCHY & HUSK, PRIVATE DETECTIVES.');
    expect(view.element.querySelector('figcaption')!.textContent).toBe('');
    // The player's reaction is his own line, not the post's; the post stays up while he says it.
    expect(view.takes('player')).toBe(false);
    send({ type: 'said', line: 'They might as well have put my face on it.', by: 'player' });
    await new Promise((r) => setTimeout(r, 80));
    expect(view.element.hidden).toBe(false);
    send({ type: 'hushed' });
    expect(view.element.hidden).toBe(true);
  });

  it("shows a message someone sent with them as the photo, not said aloud; the player's lines before it are his own", async () => {
    const { view, send, written } = online();
    send({ type: 'interacted', hotspot: 'pigeonholes', verb: 'look', post: { characters: ['bartender'] }, message: true });
    expect(view.takes('player')).toBe(false);
    send({ type: 'said', line: 'A message in my pigeonhole.', by: 'player' });
    await Promise.resolve();
    // Nothing yet: the player says his line over his head first.
    expect(view.element.hidden).toBe(true);
    expect(view.takes('bartender')).toBe(true);
    send({ type: 'said', line: "Kid. Your milk's waiting.", by: 'bartender' });
    expect(view.element.hidden).toBe(false);
    expect(written().textContent).toBe("Kid. Your milk's waiting.");
    await new Promise((r) => setTimeout(r, 0));
    expect(view.element.querySelector('img')!.getAttribute('src')).toBe('data:portrait/character/bartender');
  });

  it("draws the band's group chat as exactly the members who left, without the player or whoever he names", async () => {
    const listeners: ((event: GameEvent) => void)[] = [];
    const drawn: string[] = [];
    const takes = (id: string) => ({ id: `takes-${id}`, when: [], effects: [{ leave: id }, { set: `took-${id}`, to: true }] });
    const session = {
      content: {
        ...content,
        watches: [takes('ruby'), takes('bob'), takes('husk')],
        rooms: { inbox: { world: 'online', model: 'scene/inbox', hotspots: [{ id: 'unread', name: 'Unread', target: { node: 'unread' } }] } },
      },
      state: { room: 'inbox', band: [], flags: { 'took-bob': true, 'took-husk': true } } as unknown as GameState,
      dispatch: () => [],
      subscribe: (l: (event: GameEvent) => void) => {
        listeners.push(l);
        return () => {};
      },
      isPresent: () => true,
      isUnlocked: () => true,
    } as unknown as Session;
    const send = (event: GameEvent) => listeners.forEach((l) => l(event));
    createPostView(document, session, {
      photo: () => null,
      thumbnail: async (model) => {
        drawn.push(model);
        return `data:portrait/${model}`;
      },
    });
    send({ type: 'interacted', hotspot: 'unread', verb: 'look', post: { bandChat: true }, message: true });
    send({ type: 'captioned', text: 'Sorry, mate.', ms: 50 });
    send({ type: 'said', line: "And they've all joined... Bark Anthony.", by: 'player' });
    await new Promise((r) => setTimeout(r, 0));
    expect(drawn).toEqual(['character/bob', 'character/husk']);
    send({ type: 'hushed' });
  });
});
