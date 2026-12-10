import type { ModelId, Speaker } from '../../domain';
import type { Renderer } from '../renderer';
import type { Session } from '../session';
import { createLineQueue } from './speech';

/** The world whose looks are posts: Punland's social media. Its rooms are lit as a screen too (app/game.ts). */
export const POST_WORLD = 'online';
/** A post's photo is this much wider than it is tall. */
export const POST_ASPECT = 4 / 3;

export interface PostView {
  readonly element: HTMLElement;
  /** Whether a line the speaker says now is the post's caption, not a line over their head. */
  takes(by: Speaker): boolean;
}

/**
 * The post (worlds spec, "Checking things online"): in the online world, what the player looks at
 * comes up as a post, a photo of it with what they say about it as its caption, instead of the
 * player saying it over their head. The photo is the first picture of its scene node in the
 * picture registry if it has one, else the renderer's photo of it. Each of the look's lines is the
 * caption in turn, for as long as a line over a head would be up; skipping a line skips a
 * caption, and the post goes with the last one, on `hushed`, or when the room changes. Lines
 * others say meanwhile, and lines after a look's `wait`, are said as ever.
 */
export function createPostView(
  doc: Document,
  session: Session,
  renderer: Partial<Pick<Renderer, 'photo'>>,
  picturesOf: (scene: ModelId, node: string) => readonly string[] = () => [],
  on: { post?(hotspot: string): void } = {},
): PostView {
  const element = doc.createElement('figure');
  element.className = 'post';
  element.hidden = true;
  const header = doc.createElement('p');
  header.className = 'post-name';
  const photo = doc.createElement('img');
  photo.className = 'post-photo';
  photo.alt = '';
  photo.decoding = 'async';
  const caption = doc.createElement('figcaption');
  caption.className = 'post-caption';
  caption.setAttribute('aria-live', 'polite');
  element.append(header, photo, caption);

  /** The hotspot a look is on, in the online world, until its lines are said (or it had none). */
  let armed: { hotspot: string; name: string } | null = null;

  const close = () => {
    element.hidden = true;
    photo.removeAttribute('src');
    armed = null;
    on.post?.('');
  };

  const open = (hotspot: string, name: string) => {
    header.textContent = name;
    element.setAttribute('aria-label', name);
    const src = photoOf(hotspot);
    photo.hidden = src === null;
    if (src === null) photo.removeAttribute('src');
    else photo.src = src;
    element.hidden = false;
    // Played afresh each time, so one post after another still comes up.
    element.classList.remove('post-in');
    void element.offsetWidth;
    element.classList.add('post-in');
    on.post?.(hotspot);
  };

  /** The registry's picture of the hotspot's scene node, if it has one, else the renderer's photo. */
  const photoOf = (hotspot: string): string | null => {
    const room = session.content.rooms[session.state.room];
    const target = room?.hotspots.find((h) => h.id === hotspot)?.target;
    const picture = room && target && 'node' in target ? picturesOf(room.model, target.node)[0] : undefined;
    if (picture) return `/${picture}`;
    try {
      return renderer.photo?.(hotspot, POST_ASPECT) ?? null;
    } catch {
      return null;
    }
  };

  const queue = createLineQueue((line) => {
    if (!line) return close();
    caption.textContent = line.text;
  });

  session.subscribe((event) => {
    if (event.type === 'interacted') {
      const room = session.content.rooms[session.state.room];
      const hotspot = event.verb === 'look' && room?.world === POST_WORLD ? room.hotspots.find((h) => h.id === event.hotspot) : undefined;
      if (!hotspot) {
        if (element.hidden) armed = null;
        return;
      }
      queue.hush();
      armed = { hotspot: hotspot.id, name: hotspot.name };
      // A look that says nothing leaves nothing armed for whatever is said next.
      queueMicrotask(() => {
        if (element.hidden) armed = null;
      });
    } else if (event.type === 'said' && armed && event.by === 'player') {
      if (element.hidden) open(armed.hotspot, armed.name);
      queue.say(event.line, event.by);
    } else if (event.type === 'hushed' || event.type === 'roomChanged' || event.type === 'chatStarted') {
      queue.hush();
      close();
    } else if (event.type === 'skipped') {
      queue.skip();
    }
  });

  return { element, takes: (by) => armed !== null && by === 'player' };
}
