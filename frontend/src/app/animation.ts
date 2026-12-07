import type { AnimationName } from '../presentation/renderer';
import { createLineQueue } from '../presentation/ui/speech';
import type { GameSession } from './session';

/** How long a once-clip holds before the next clip when the renderer can't say (its model's own length): about 0.6 s. */
export const ONCE_MS = 600;

/** A once-clip the player plays: how long, and when in it the hand meets what it reaches for (ms, or null). */
export interface Once {
  clip: AnimationName;
  ms: number;
  contactMs: number | null;
}

/** What the renderer tells the animation of the models (#500); a renderer that can't tell leaves them out. */
export interface Acting {
  /** How long the clip of the player's or a character's model plays once, and its contact; null when the model hasn't it. */
  timing?(who: 'player' | string, clip: AnimationName): { ms: number; contactMs: number | null } | null;
  /** The clip the player reaches for the hotspot with, by its height; null when it can't tell. */
  reach?(hotspot: string): 'pickup' | 'reach_mid' | 'reach_high' | null;
  /** A character plays a clip once with its upper body (a hand-over's `give` or `take`). */
  gesture?(who: string, clip: AnimationName): void;
}

/**
 * The clips the characters play, from the session's events (models spec, "Character animation").
 * The player walks while walking. Standing, they act an interaction out once (#500): its `clip`,
 * else `look` for a look, and for a pickup or a use `pickup`, `reach_mid` or `reach_high` by how
 * high the hotspot is (`acting.reach`; `pickup` or `use` when it can't tell), each as long as the
 * model's clip (`acting.timing`; ONCE_MS when it can't tell; a clip the model hasn't: its
 * `pickup` or `use`, or none for a look); handed something in a conversation, they `take` it as
 * the character `give`s it, and the other way round; then `talk` while their line is up, then `idle`; while
 * they perform (a `perform` effect, or a `sing`: schema 1.38), its loop instead of `talk` or
 * `idle`, until a `perform` of null, a walk or the room changing. A
 * character talks while a line of theirs is up (lines are up in turn, as the speech line shows
 * them), and from the start of a conversation with them until the player walks, leaves the
 * room or leaves the conversation (`conversationLeft`, from the dialogue panel). `play` is called
 * only when a clip changes, the player's once a command's events are in; `who` is 'player' or a
 * hotspot id.
 */
export function animate(
  session: GameSession,
  play: (who: 'player' | string, clip: AnimationName) => void,
  acting: Acting = {},
): { conversationLeft(): void; once(): Once | null } {
  let walking = false;
  let once: { clip: AnimationName; until: number } | null = null;
  /** The once-clip started last, with its timing, while it plays. */
  let lastOnce: Once | null = null;
  /** The interaction the player acts out now (its hotspot, verb and clip), until they walk or leave. */
  let interacting: { hotspot: string; verb: string; clip?: AnimationName } | null = null;
  /** Plays `clip` once, as long as its model's clip; one the model hasn't, `fallback`, else nothing. */
  const startOnce = (clip: AnimationName, fallback?: AnimationName) => {
    let timing = acting.timing?.('player', clip);
    if (acting.timing && timing === null) {
      if (fallback === undefined) return;
      clip = fallback;
      timing = acting.timing('player', clip);
    }
    const ms = timing?.ms ?? ONCE_MS;
    once = { clip, until: Date.now() + ms };
    lastOnce = { clip, ms, contactMs: timing?.contactMs ?? null };
  };
  /** The reach for the hotspot by its height, for a pickup (`pickup` low) or a use (`use` when it can't tell). */
  const reachFor = (hotspot: string, verb: 'pickup' | 'use'): AnimationName => acting.reach?.(hotspot) ?? verb;
  /** What the player performs (a `perform` effect, a `sing`), standing, instead of idling or talking. */
  let performing: AnimationName | null = null;
  /** Whether the player sits on a seat (a `sit` effect): they rest in `sit`, talking in it, until they stand. */
  let seated = false;
  /** The player's line is up. */
  let talking = false;
  let playing: AnimationName = 'idle';
  /** The hotspot of the character the player is talking to. */
  let talker: string | null = null;
  /** The hotspot of the character whose line is up. */
  let speaker: string | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;

  const update = () => {
    clearTimeout(timer);
    const now = Date.now();
    if (once && once.until <= now) once = null;
    const clip: AnimationName = walking
      ? session.state.walk?.run
        ? 'run'
        : 'walk'
      : once
        ? once.clip
        : (performing ?? (talking ? 'talk' : seated ? 'sit' : 'idle'));
    if (clip !== playing) {
      playing = clip;
      play('player', clip);
    }
    if (!walking && once) timer = setTimeout(update, once.until - now);
  };
  // A command's events come one after another (arrived, then what the walk was for): the player's
  // clip settles once they are all in, so arriving to talk goes from walk to talk.
  let settling = false;
  const settle = () => {
    if (settling) return;
    settling = true;
    queueMicrotask(() => {
      settling = false;
      update();
    });
  };
  const stopTalker = () => {
    if (talker !== null && talker !== speaker) play(talker, 'idle');
    talker = null;
  };
  const hotspotOf = (character: string) =>
    session.content.rooms[session.state.room]?.hotspots.find(
      (h) => 'entity' in h.target && h.target.entity === character,
    )?.id ?? null;
  const lines = createLineQueue((line) => {
    talking = line?.by === 'player';
    const next = line && line.by !== 'player' ? hotspotOf(line.by) : null;
    if (next !== speaker) {
      if (speaker !== null && speaker !== talker) play(speaker, 'idle');
      if (next !== null && next !== talker) play(next, 'talk');
      speaker = next;
    }
    settle();
  });

  session.subscribe((event) => {
    switch (event.type) {
      case 'moved':
        walking = true;
        once = null;
        interacting = null;
        performing = null;
        stopTalker();
        break;
      case 'arrived':
        walking = false;
        break;
      case 'said':
        lines.say(event.line, event.by);
        return;
      case 'hushed':
        lines.hush();
        return;
      case 'skipped':
        lines.skip();
        return;
      case 'sat':
        seated = true;
        break;
      case 'stood':
        seated = false;
        break;
      case 'performed':
        if (event.who !== 'player') return;
        performing = event.perform;
        break;
      case 'interacted': {
        interacting = { hotspot: event.hotspot, verb: event.verb, ...(event.clip !== undefined && { clip: event.clip }) };
        // A look looks first; a clip the interaction names plays whatever it does (a pickup's and a
        // use's reach waits for what they pick up or use).
        if (event.clip !== undefined) startOnce(event.clip, event.verb === 'pickup' ? 'pickup' : event.verb === 'use' ? 'use' : undefined);
        else if (event.verb === 'look') startOnce('look');
        else return;
        break;
      }
      case 'pickedUp':
        if (interacting?.clip === undefined || interacting.hotspot !== event.hotspot) startOnce(reachFor(event.hotspot, 'pickup'), 'pickup');
        break;
      case 'used':
        if (interacting?.clip === undefined || interacting.hotspot !== event.hotspot) startOnce(reachFor(event.hotspot, 'use'), 'use');
        break;
      case 'itemAdded':
      case 'itemRemoved': {
        // Handed over in a conversation: the character gives it as the player takes it, or the other way.
        if (talker === null) return;
        const given = event.type === 'itemAdded';
        acting.gesture?.(talker, given ? 'give' : 'take');
        startOnce(given ? 'take' : 'give');
        break;
      }
      case 'conversationStarted': {
        stopTalker();
        talker = hotspotOf(event.character);
        if (talker !== null && talker !== speaker) play(talker, 'talk');
        return;
      }
      case 'roomChanged':
        // The new room's characters start idle.
        walking = false;
        once = null;
        interacting = null;
        talker = null;
        performing = null;
        seated = false;
        break;
      default:
        return;
    }
    settle();
  });
  return {
    conversationLeft: stopTalker,
    once: () => (once && once.until > Date.now() ? lastOnce : null),
  };
}
