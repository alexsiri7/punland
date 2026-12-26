import { bandChatters, namedIn, speechMs, type ModelId, type PostSubject, type Speaker } from '../../domain';
import type { Renderer } from '../renderer';
import type { Session } from '../session';
import { createLineQueue } from './speech';

/** The world whose looks are posts: Punland's social media. Its rooms are lit as a screen too (app/game.ts). */
export const POST_WORLD = 'online';
/** A post's photo is this much wider than it is tall. */
export const POST_ASPECT = 4 / 3;
/** How big a character's portrait (head and shoulders) is drawn for a post, in px. */
const PORTRAIT_PX = 512;
/** A group photo's width, in px, and the most its height may be: the post's frame. */
const GROUP_W = 1024;
const GROUP_H = GROUP_W / POST_ASPECT;
/** The most faces a group photo holds. */
const GROUP_MAX = 6;
/** How long a post with a message stays up after its last line or message is due to end, in ms: so the next does not close and reopen it. */
const MESSAGE_GRACE_MS = 600;

/**
 * Portraits side by side in one photo as tall as they are, overlapping a little as a group does, on
 * a clear ground; the first portrait alone where there is no canvas to draw on.
 */
async function group(doc: Document, portraits: readonly string[]): Promise<string | null> {
  if (portraits.length <= 1) return portraits[0] ?? null;
  const canvas = doc.createElement('canvas');
  let context: CanvasRenderingContext2D | null = null;
  try {
    context = canvas.getContext('2d');
  } catch {
    context = null;
  }
  if (!context) return portraits[0]!;
  const images = await Promise.all(
    portraits.map(
      (src) =>
        new Promise<HTMLImageElement | null>((resolve) => {
          const image = new (doc.defaultView ?? window).Image();
          image.onload = () => resolve(image);
          image.onerror = () => resolve(null);
          image.src = src;
        }),
    ),
  );
  const drawn = images.filter((image): image is HTMLImageElement => image !== null);
  if (drawn.length === 0) return null;
  const slot = GROUP_W / drawn.length;
  const size = Math.min(GROUP_H * 0.95, slot * 1.3);
  canvas.width = GROUP_W;
  canvas.height = Math.round(size);
  drawn.forEach((image, i) => {
    const x = slot * (i + 0.5) - size / 2;
    context!.drawImage(image, x, 0, size, size);
  });
  return canvas.toDataURL('image/png');
}

export interface PostView {
  readonly element: HTMLElement;
  /**
   * Whether a line the speaker says now is the post's, not a line over their head: the player's
   * line as its caption, or, on a look with a message, someone else's line as the message.
   */
  takes(by: Speaker): boolean;
  /** Whether a title card (a `caption` effect) shown now is the post's label, not a card over the view. */
  labels(): boolean;
}

/**
 * The post (worlds spec, "Checking things online"): in the online world, what the player looks at
 * comes up as a post, a photo of it with what they say about it as its caption, instead of the
 * player saying it over their head. The photo is the look's subject (worlds spec, "A post's photo",
 * domain/post.ts), which the `interacted` event brings: characters as portraits, several in one
 * photo, the band as its faces, its group chat as the members in it, an object drawn on its own, a part of the scene as its picture in
 * the registry or else the renderer's photo of it. On a part of the scene, a later line that names
 * someone else shows them. Each of the look's lines is the
 * caption in turn, for as long as a line over a head would be up; skipping a line skips a
 * caption, and the post goes with the last one, on `hushed`, or when the room changes. Lines
 * others say meanwhile, and lines after a look's `wait`, are said as ever.
 *
 * A look with a message (worlds spec, "A message is in its post"; the `interacted` event's
 * `message`) is read, not narrated: the message (a `caption`, or a line someone else says, which
 * is them posting it) is written in the picture, over the photo, with whoever posted it as the
 * photo; the player's own lines, before and after, are said over his head, as his reaction, and the
 * post stays up while he says them. Its caption under the photo is left empty.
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
  const frame = doc.createElement('div');
  frame.className = 'post-frame';
  const photo = doc.createElement('img');
  photo.className = 'post-photo';
  photo.alt = '';
  photo.decoding = 'async';
  /** A message, written in the picture. */
  const message = doc.createElement('p');
  message.className = 'post-message';
  message.setAttribute('aria-live', 'polite');
  message.hidden = true;
  frame.append(photo, message);
  const caption = doc.createElement('figcaption');
  caption.className = 'post-caption';
  caption.setAttribute('aria-live', 'polite');
  element.append(header, frame, caption);

  /** The hotspot a look is on, in the online world, until its lines are said (or it had none). */
  let armed: {
    hotspot: string;
    name: string;
    subject: PostSubject | undefined;
    onNode: boolean;
    /** The look carries a message: it goes in the picture, and the player's lines over his head. */
    message: boolean;
    labelled?: boolean;
  } | null = null;

  /** What the post shows now (domain/post.ts), by key, so the same subject is not drawn twice. */
  let shown: string | null = null;
  /** Each photo asked for: a newer one wins over a slower older one. */
  let asked = 0;

  /** While a post shows a `caption` effect as its label: until the label's time is up. */
  let label: ReturnType<typeof setTimeout> | undefined;

  /** Keeps the post up for `ms` more (and a little grace), and no longer: a message's, or the player's reaction to it. */
  const hold = (ms: number) => {
    clearTimeout(label);
    label = setTimeout(close, ms + MESSAGE_GRACE_MS);
  };

  /** Writes `text` in the picture, as the post's message; the caption under it stays empty. */
  const write = (text: string) => {
    message.textContent = text;
    message.hidden = false;
    // A group stands above the message, their faces clear of it (style.css, .post-group). Its
    // scrollHeight, as its box is squashed until the photo is in and gives the frame its height.
    frame.style.setProperty('--message-height', `${message.scrollHeight}px`);
    caption.textContent = '';
    caption.hidden = true;
  };

  const close = () => {
    clearTimeout(label);
    label = undefined;
    element.hidden = true;
    message.hidden = true;
    message.textContent = '';
    frame.style.removeProperty('--message-height');
    caption.hidden = false;
    caption.textContent = '';
    shown = null;
    asked += 1;
    photo.classList.remove('post-portrait', 'post-group');
    photo.removeAttribute('src');
    armed = null;
    on.post?.('');
  };

  const open = (hotspot: string, name: string, subject: PostSubject | undefined) => {
    header.textContent = name;
    element.setAttribute('aria-label', name);
    photo.hidden = true;
    photo.removeAttribute('src');
    photo.classList.remove('post-portrait', 'post-group');
    show(subject ?? null, hotspot);
    element.hidden = false;
    // Played afresh each time, so one post after another still comes up.
    element.classList.remove('post-in');
    void element.offsetWidth;
    element.classList.add('post-in');
    on.post?.(hotspot);
  };

  const put = (src: string, portrait: boolean, grouped = false) => {
    photo.src = src;
    photo.hidden = false;
    photo.classList.toggle('post-portrait', portrait);
    photo.classList.toggle('post-group', grouped);
  };

  /** The registry's picture of the hotspot's scene node, if it has one, else the renderer's photo. */
  const sceneShot = (hotspot: string): string | null => {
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

  /** The models of the characters `ids` name ("player" is the protagonist), those that have one. */
  const modelsOf = (ids: readonly string[]): ModelId[] => {
    const { content } = session;
    return ids.flatMap((id): ModelId[] => {
      if (id === 'player') return [content.protagonist.model];
      const model = Object.hasOwn(content.characters, id) ? content.characters[id]!.model : undefined;
      return model ? [model] : [];
    });
  };

  /** The band's faces: the player's, then each member's. */
  const bandModels = (): ModelId[] => [
    session.content.protagonist.model,
    ...modelsOf(session.state.band.map((member) => member.character)),
  ];

  /**
   * Shows `subject` (worlds spec, "A post's photo"): characters as portraits, a group of them as
   * one photo, the band as its faces, its group chat as the members in it, an object drawn on its own, a part of the scene as the
   * registry's picture of it or the renderer's photo. A drawing that fails falls back to the photo
   * of the hotspot, so a post is never blank.
   */
  const show = (subject: PostSubject | null, hotspot: string) => {
    const key = JSON.stringify(subject);
    if (key === shown) return;
    shown = key;
    const ask = ++asked;
    const fallback = () => {
      if (ask !== asked || element.hidden) return;
      const src = sceneShot(hotspot);
      if (src) put(src, false);
    };
    if (subject === null || 'node' in subject) {
      const src = sceneShot(hotspot);
      if (src) put(src, false);
      return;
    }
    const thumbnail = renderer.thumbnail?.bind(renderer);
    if (!thumbnail) return fallback();
    const models =
      'object' in subject
        ? []
        : ('band' in subject
            ? bandModels()
            : modelsOf('bandChat' in subject ? bandChatters(session.content, session.state) : subject.characters)
          ).slice(0, GROUP_MAX);
    const drawing =
      'object' in subject
        ? thumbnail(session.content.objects[subject.object]?.model ?? (`object/${subject.object}` as ModelId), PORTRAIT_PX, 'whole')
        : Promise.all(models.map((model) => thumbnail(model, PORTRAIT_PX, 'face'))).then((portraits) =>
            group(doc, portraits.filter((src): src is string => !!src)),
          );
    void drawing.then(
      (src) => {
        if (ask !== asked || element.hidden) return;
        if (src) put(src, true, models.length > 1);
        else fallback();
      },
      () => fallback(),
    );
  };

  const queue = createLineQueue((line) => {
    // A label up keeps the post up for its time, though no line is.
    if (!line) return label === undefined ? close() : undefined;
    caption.textContent = line.text;
    // On a part of the scene (the stories), a later line about someone else shows them; one about
    // nobody keeps the photo up. A post of a character stays on them.
    const named = namedIn(session.content, line.text);
    if (named.length > 0 && armed?.onNode) show({ characters: named }, armed.hotspot);
  }, session);

  session.subscribe((event) => {
    if (event.type === 'interacted') {
      const room = session.content.rooms[session.state.room];
      const hotspot = event.verb === 'look' && room?.world === POST_WORLD ? room.hotspots.find((h) => h.id === event.hotspot) : undefined;
      if (!hotspot) {
        if (element.hidden) armed = null;
        return;
      }
      clearTimeout(label);
      label = undefined;
      queue.hush();
      armed = { hotspot: hotspot.id, name: hotspot.name, subject: event.post, onNode: 'node' in hotspot.target, message: event.message === true };
      // A look that says nothing leaves nothing armed for whatever is said next. One with a message
      // stays armed while the player says his lines before it, over his head, until the message.
      queueMicrotask(() => {
        if (element.hidden && !armed?.message) armed = null;
      });
    } else if (event.type === 'captioned' && armed) {
      // An ad's text, a headline or a comment (a `caption` effect) is the post's message, written
      // in the picture for the caption's time; the player's lines are said over his head.
      if (element.hidden) open(armed.hotspot, armed.name, armed.subject);
      hold(event.ms);
      queue.hush();
      write(event.text);
      const named = namedIn(session.content, event.text);
      if (named.length > 0 && armed.onNode) show({ characters: named }, armed.hotspot);
      armed = { ...armed, labelled: true };
    } else if (event.type === 'said' && armed?.message && event.by !== 'player' && !event.overheard) {
      // Someone else's line in a look is them posting it: their message, in the picture, with them as the photo.
      const poster = Object.hasOwn(session.content.characters, event.by) && session.content.characters[event.by]!.model ? event.by : null;
      if (element.hidden) open(armed.hotspot, armed.name, poster ? { characters: [poster] } : armed.subject);
      else if (poster) show({ characters: [poster] }, armed.hotspot);
      hold(speechMs(event.line));
      queue.hush();
      write(event.line);
      armed = { ...armed, labelled: true };
    } else if (event.type === 'said' && armed && event.by === 'player' && (armed.message || armed.labelled)) {
      // The player's reaction to the message, said over his head: the post stays up while he says it.
      if (!element.hidden) hold(speechMs(event.line));
    } else if (event.type === 'said' && armed && event.by === 'player') {
      if (element.hidden) open(armed.hotspot, armed.name, armed.subject);
      queue.say(event.line, event.by);
    } else if (event.type === 'hushed' || event.type === 'roomChanged' || event.type === 'chatStarted') {
      queue.hush();
      close();
    } else if (event.type === 'skipped') {
      queue.skip();
    }
  });

  return {
    element,
    takes: (by) =>
      armed !== null && (armed.message ? by !== 'player' : !armed.labelled && by === 'player'),
    labels: () => armed !== null,
  };
}
