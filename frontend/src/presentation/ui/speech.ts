import { type Speaker, speechMs } from '../../domain';
import { createVoiceBurst, type SoundPlayer } from '../audio';
import { type Holding, playTimeout } from '../hold';
import type { Renderer, ScenePoint } from '../renderer';
import type { Session } from '../session';
import { SCENE_HEIGHT, SCENE_WIDTH, UI_BAR_HEIGHT } from '../theme';
import { speakerColour } from './colours';

export interface SpokenLine {
  text: string;
  by: Speaker;
  /** Only thought, not said (a `think`): shown as a thought. */
  thought?: boolean;
  /** Up until it is hushed or skipped, however long that takes (a `spoken` prompt's). */
  stays?: boolean;
}

export interface LineQueue {
  /** Shows the line for speechMs(text), once the lines said before it have had their turn. */
  say(text: string, by: Speaker, thought?: boolean, stays?: boolean): void;
  /** Ends the line up and drops the ones waiting. */
  hush(): void;
  /** Ends the line up, and shows the next one waiting now. */
  skip(): void;
}

/**
 * Lines said one after another, as in a cutscene: each is up for its time, then the next.
 * `show` gets each line as it comes up, with the one waiting after it if any, and null once none is.
 * While `game` is held (hold.ts), the line up stays up.
 */
export function createLineQueue(show: (line: SpokenLine | null, next?: SpokenLine) => void, game: Holding = {}): LineQueue {
  const waiting: SpokenLine[] = [];
  let up = false;
  let cancel = () => {};
  const next = () => {
    cancel = () => {};
    const line = waiting.shift();
    up = line !== undefined;
    show(line ?? null, waiting[0]);
    if (line && !line.stays) cancel = playTimeout(game, next, speechMs(line.text));
  };
  return {
    say(text, by, thought, stays) {
      waiting.push({ text, by, ...(thought && { thought }), ...(stays && { stays }) });
      if (!up) next();
    },
    hush() {
      cancel();
      waiting.length = 0;
      up = false;
      show(null);
    },
    skip() {
      if (!up) return;
      cancel();
      next();
    },
  };
}

export interface Speech {
  readonly element: HTMLElement;
  /** The renderer has drawn the session's room: the line up goes, and lines said from now on show over their speakers. */
  shown(): void;
}

/** How long each of the cat's thoughts stays up while he writes the song, in ms. */
export const PONDER_MS = 1_800;

/** How far a line moves off its speaker's head to stand clear of the goals or the worlds, in scene px. */
const BESIDE_MAX = 320;

/** What the cat thinks of while he writes the song: a hum, then each of the picks in turn, then the tune. */
export function ponderThoughts(event: { picks: readonly { name: string }[]; memories?: readonly { name: string }[] }): string[] {
  const picks = (event.memories ?? event.picks).map((pick) => `${pick.name}…`);
  return ['Hmm…', ...picks, '♪ La la… no…', 'Hmm… nearly…'];
}

/** Where a line from off-screen goes: its foot low in the middle of the scene, over the UI bar. */
export const OFF_SCREEN: ScenePoint = { x: SCENE_WIDTH / 2, y: SCENE_HEIGHT - 24 };

/**
 * The speech line over the room: the session's lines, in turn, each with its foot at its
 * speaker's head and kept 16 scene px inside the scene. A line said while no room is drawn (once
 * the session changes room, until the new one is shown) is not shown; `hushed` drops them all.
 * The line follows its speaker's head every frame.
 */
export function createSpeech(
  doc: Document,
  session: Session,
  renderer: Pick<Renderer, 'anchor' | 'frame' | 'hotspotBounds'>,
  /**
   * The UI lying over the scene: what is over its top (the goals, the worlds) and, on a phone held
   * sideways (the overlay's `.phone`), the strip over its foot. A line keeps clear of both.
   */
  hud: () => { over: readonly Element[]; strip: Element | null } = () => ({ over: [], strip: null }),
  /** Optional sound player for pitched character voice blips when lines appear. */
  sound?: Pick<SoundPlayer, 'blip'>,
  /**
   * Whether a line the speaker says now goes elsewhere, not over their head: in the chat drawer while
   * it is up (ui/dialogue.ts), or an online post's caption (ui/post.ts).
   */
  elsewhere: (by: Speaker) => boolean = () => false,
): Speech {
  const element = doc.createElement('p');
  element.className = 'speech';
  element.hidden = true;
  const voice = createVoiceBurst(sound);
  let current: SpokenLine | null = null;
  let drawn = false;
  /** Whether the line follows its speaker every frame; from the first room shown, once the renderer is mounted. */
  let following = false;
  /** The line's half width and height in scene px, with the margin: measured once per line. */
  let size = { half: 0, height: 0 };
  /** The middle of the part of the room the character's voice comes from (`Room.calls`), if any: past the view's edge while the camera is elsewhere. */
  const callFrom = (by: Speaker): ScenePoint | null => {
    const call = session.content.rooms[session.state.room]?.calls?.find((c) => c.by === by);
    const part = call && renderer.hotspotBounds(call.from);
    return part ? { x: part.x + part.width / 2, y: part.y + part.height / 2 } : null;
  };
  /**
   * Over the speaker's head: the player's, or a character's in the room, or over the part of the
   * scene its hotspot of the speaker's id is on (a crowd). A character the room doesn't place is a
   * voice from off-screen: low in the middle of the scene, on the camera's side, unless the room
   * says which part of it the voice comes from (`calls`).
   */
  const headOf = (by: Speaker): { at: ScenePoint; hotspot: string | null } => {
    const room = session.content.rooms[session.state.room];
    const hotspot =
      by === 'player'
        ? undefined
        : room?.hotspots.find((h) => 'entity' in h.target && h.memoryModel === undefined && h.target.entity === by && session.isPresent(h));
    if (hotspot && 'entity' in hotspot.target) {
      return { at: renderer.anchor(hotspot.id, 'head') ?? hotspot.target.at, hotspot: hotspot.id };
    }
    // A voice that is a part of the scene (the crowd in the Holding Pen): over the hotspot of its name.
    const part = by === 'player' ? undefined : room?.hotspots.find((h) => h.id === by && 'node' in h.target && session.isPresent(h));
    if (part) return { at: renderer.anchor(part.id, 'head') ?? OFF_SCREEN, hotspot: part.id };
    // Someone out of sight whose voice comes from a part of the room (`Room.calls`): in the middle of
    // it, or at the view's edge on its side while the camera is elsewhere.
    const from = callFrom(by);
    if (from) return { at: from, hotspot: null };
    if (by !== 'player') return { at: OFF_SCREEN, hotspot: null };
    return { at: renderer.anchor('player', 'head') ?? session.state.at, hotspot: 'player' };
  };
  /** The hotspot (or "player") the camera is zoomed in on, if any. */
  let zoomedOn: string | null = null;
  /**
   * Where the line goes. While the camera is in on something else and the speaker is out of the
   * shot (the cat, looking closely at a thing), it goes low in the middle, as a voice from off-screen.
   */
  const locate = (by: Speaker): ScenePoint => {
    const { at, hotspot } = headOf(by);
    const inShot = at.x >= 0 && at.x <= SCENE_WIDTH && at.y >= 0 && at.y <= SCENE_HEIGHT;
    return zoomedOn !== null && zoomedOn !== hotspot && !inShot ? OFF_SCREEN : at;
  };
  /**
   * The HUD in scene px, measured as each line comes up: the parts over the scene's top (their
   * left, right and bottom) and, on a phone, the top of the strip over its foot.
   */
  let clear: { over: { left: number; right: number; bottom: number }[]; floor: number; phone: boolean } | null = null;
  const measure = (s: number) => {
    const root = element.parentElement;
    clear = null;
    if (!root) return;
    const phone = root.classList.contains('phone');
    const origin = root.getBoundingClientRect();
    const { over, strip } = hud();
    const shown = (e: Element) => e.isConnected && !(e as HTMLElement).hidden && e.getClientRects().length > 0;
    clear = {
      over: over.filter(shown).map((e) => {
        const r = e.getBoundingClientRect();
        return { left: (r.left - origin.left) / s, right: (r.right - origin.left) / s, bottom: (r.bottom - origin.top) / s };
      }),
      phone,
      floor: phone && strip && shown(strip) ? (strip.getBoundingClientRect().top - origin.top) / s - 8 : SCENE_HEIGHT,
    };
  };
  const place = (at: ScenePoint) => {
    let x = Math.min(Math.max(at.x, size.half), SCENE_WIDTH - size.half);
    // A voice from a part of the room out of view: an arrow says which way.
    const calls = current !== null && element.classList.contains('speech-call');
    element.classList.toggle('speech-from-left', calls && at.x < 0);
    element.classList.toggle('speech-from-right', calls && at.x > SCENE_WIDTH);
    let y = Math.max(size.height, at.y);
    if (clear) {
      // A line that would lie under the goals or the worlds at the top moves beside them where it
      // fits (blind run 2026-12-28), else it goes low in the middle, on a phone as a subtitle over
      // the strip; and no line lies on the strip.
      const top = y - size.height;
      const covers = (at: number) => clear!.over.filter((r) => r.bottom > top && r.left < at + size.half && r.right > at - size.half);
      if (!clear.phone) {
        for (const r of covers(x)) {
          const beside = r.left + r.right < SCENE_WIDTH ? r.right + size.half : r.left - size.half;
          if (Math.abs(beside - x) <= BESIDE_MAX && beside >= size.half && beside <= SCENE_WIDTH - size.half) x = beside;
        }
      }
      const under = covers(x).length > 0;
      if (under || y > clear.floor) {
        y = clear.floor;
        if (under) x = SCENE_WIDTH / 2;
      }
    }
    element.style.left = `${(100 * x) / SCENE_WIDTH}%`;
    element.style.top = `${(100 * y) / (SCENE_HEIGHT + UI_BAR_HEIGHT)}%`;
  };
  /**
   * While the song is being written (`songRequested` until `songComposed`): the cat's thoughts over
   * his head, in turn, each PONDER_MS, so the player sees him at work. A line said meanwhile goes first.
   */
  let ponder: { thoughts: string[]; i: number; timer: ReturnType<typeof setTimeout> } | null = null;
  /** A line of the queue is up (not a ponder thought). */
  let lineUp = false;
  const ponderNext = () => {
    if (!ponder) return;
    if (!lineUp && drawn) {
      show({ text: ponder.thoughts[ponder.i % ponder.thoughts.length]!, by: 'player', thought: true }, false);
      ponder.i += 1;
    }
    ponder.timer = setTimeout(ponderNext, PONDER_MS);
  };
  const stopPondering = () => {
    if (!ponder) return;
    clearTimeout(ponder.timer);
    ponder = null;
    element.classList.remove('speech-pondering');
    if (!lineUp) show(null, false);
  };
  const show = (line: SpokenLine | null, queued: boolean) => {
    if (queued) lineUp = line !== null;
    current = line;
    element.hidden = line === null;
    if (!line) {
      voice.stop();
      return;
    }
    element.textContent = line.text;
    element.classList.toggle('speech-thought', line.thought === true);
    // A voice from a part of the room comes up out of it, small to full size.
    element.classList.remove('speech-call');
    if (callFrom(line.by)) {
      void element.offsetWidth;
      element.classList.add('speech-call');
    }
    // Each thought fades in and out on its own: the animation starts over with it.
    element.classList.remove('speech-pondering');
    if (!queued) {
      void element.offsetWidth;
      element.classList.add('speech-pondering');
    }
    // Each speaker's own colour, so it's clear who is talking.
    element.style.color = speakerColour(session.content, line.by);
    const parent = element.offsetParent;
    const s = parent ? parent.clientWidth / SCENE_WIDTH : 1;
    size = { half: element.offsetWidth / s / 2 + 16, height: element.offsetHeight / s + 16 };
    measure(s);
    place(locate(line.by));
    // A thought is not said aloud: no voice.
    if (!line.thought) voice.speak(line.by, line.text);
  };
  const queue = createLineQueue((line) => {
    // Its lines done, a cat still writing the song goes back to pondering.
    if (line === null && ponder) {
      lineUp = false;
      clearTimeout(ponder.timer);
      ponderNext();
      return;
    }
    show(line, true);
  }, session);
  /** A `spoken` prompt's line is up: it stays until the player's click answers it. */
  let staying = false;
  /** Shows the open `spoken` prompt's line, if there is one: also as a room is first drawn, when the prompt opened before that. */
  const stay = () => {
    const { prompting } = session.state;
    if (!prompting?.spoken) return;
    queue.hush();
    staying = true;
    show({ text: prompting.text, by: 'player' }, true);
  };
  session.subscribe((event) => {
    if (event.type === 'said' && drawn && !event.stays && !elsewhere(event.by)) queue.say(event.line, event.by, event.thought);
    else if (event.type === 'hushed') queue.hush();
    else if (event.type === 'skipped') queue.skip();
    else if (event.type === 'prompted') {
      if (drawn) stay();
    } else if (event.type === 'answered' && staying) {
      staying = false;
      show(null, true);
    } else if (event.type === 'songRequested') {
      stopPondering();
      ponder = { thoughts: ponderThoughts(event), i: 0, timer: setTimeout(() => undefined, 0) };
      ponderNext();
    } else if (event.type === 'songComposed') stopPondering();
    else if (event.type === 'zoomed') zoomedOn = event.hotspot;
    else if (event.type === 'roomChanged') {
      stopPondering();
      zoomedOn = null;
      staying = false;
      drawn = false;
      voice.stop();
    }
  });
  return {
    element,
    shown() {
      drawn = true;
      if (!following) {
        following = true;
        renderer.frame(() => {
          if (drawn && current) place(locate(current.by));
        });
      }
      queue.hush();
      stay();
    },
  };
}
