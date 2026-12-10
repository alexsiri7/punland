import type { Content, ModelId, Speaker } from '../../domain';
import type { Renderer } from '../renderer';
import type { Session } from '../session';
import { createLineQueue } from './speech';

/** The world whose looks are posts: Punland's social media. Its rooms are lit as a screen too (app/game.ts). */
export const POST_WORLD = 'online';
/** A post's photo is this much wider than it is tall. */
export const POST_ASPECT = 4 / 3;
/** How big a character's portrait (head and shoulders) is drawn for a post, in px. */
const PORTRAIT_PX = 512;

/**
 * Who a line is about: the character whose name it says first (the longest name where two start
 * at once), so a story about Bark Anthony shows Bark Anthony. Null when it names nobody.
 */
export function subjectOf(content: Pick<Content, 'characters'>, line: string): { id: string; model: ModelId } | null {
  let best: { id: string; model: ModelId; at: number; length: number } | null = null;
  for (const [id, character] of Object.entries(content.characters)) {
    const name = character.name?.trim();
    if (!name || !character.model) continue;
    const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const found = new RegExp(`(^|[^\\p{L}\\p{N}])${escaped}(?=$|[^\\p{L}\\p{N}])`, 'iu').exec(line);
    if (!found) continue;
    const at = found.index + found[1]!.length;
    if (!best || at < best.at || (at === best.at && name.length > best.length)) {
      best = { id, model: character.model, at, length: name.length };
    }
  }
  return best && { id: best.id, model: best.model };
}

export interface PostView {
  readonly element: HTMLElement;
  /** Whether a line the speaker says now is the post's caption, not a line over their head. */
  takes(by: Speaker): boolean;
}

/**
 * The post (worlds spec, "Checking things online"): in the online world, what the player looks at
 * comes up as a post, a photo of it with what they say about it as its caption, instead of the
 * player saying it over their head. The photo is the first picture of its scene node in the
 * picture registry if it has one, else the renderer's photo of it; but while a line names a
 * character (a story about Bark Anthony), it is that character's portrait, until a line names
 * someone else. Each of the look's lines is the
 * caption in turn, for as long as a line over a head would be up; skipping a line skips a
 * caption, and the post goes with the last one, on `hushed`, or when the room changes. Lines
 * others say meanwhile, and lines after a look's `wait`, are said as ever.
 */
export function createPostView(
  doc: Document,
  session: Session,
  renderer: Partial<Pick<Renderer, 'photo' | 'thumbnail'>>,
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
    subject = null;
    asked += 1;
    photo.classList.remove('post-portrait');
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

  /** Who the photo shows now, when a line named someone; a newer line's photo wins over a slower older one. */
  let subject: string | null = null;
  let asked = 0;
  const portrait = (who: { id: string; model: ModelId }) => {
    if (who.id === subject || !renderer.thumbnail) return;
    subject = who.id;
    const ask = ++asked;
    void renderer.thumbnail(who.model, PORTRAIT_PX, 'face').then(
      (src) => {
        if (ask !== asked || element.hidden || !src) return;
        photo.src = src;
        photo.hidden = false;
        photo.classList.add('post-portrait');
      },
      () => {},
    );
  };

  const queue = createLineQueue((line) => {
    if (!line) return close();
    caption.textContent = line.text;
    // A line about someone shows them; one about nobody keeps the photo up.
    const who = subjectOf(session.content, line.text);
    if (who) portrait(who);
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
