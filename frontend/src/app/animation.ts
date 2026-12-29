import { type Attitude, type Expression, type Gesture, type Mood, speechMs } from '../domain';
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
  /** A character plays a clip once with its upper body (a hand-over's `give` or `take`, a line's gesture). */
  gesture?(who: string, clip: AnimationName): void;
  /** A character shows an expression on its face (a line's mood). */
  expression?(who: string, expression: Expression): void;
  /** The player ("player") or a character starts or stops saying a line: their mouth moves meanwhile. */
  talking?(who: string, talking: boolean): void;
}

/** The classic talk loops a character may say a line with (#499), one per line. */
const TALKS = ['talk', 'talk_b', 'talk_c'] as const;

/** Personality archetypes that give different characters distinct postures and actions while talking. */
export type TalkStyleName = 'deadpan' | 'grand' | 'nervous' | 'warm' | 'cool';

interface TalkStyle {
  /** Preferred talk loops (in order of hash selection; filtered to those the model supports). */
  clips: readonly AnimationName[];
  /** Talk loop used for exclamations (`!`), when supported. */
  exclaim: AnimationName;
  /** Subtle personality beat gestures used occasionally when a line has no explicit gesture/mood/beat. */
  flair: readonly AnimationName[];
}

const TALK_STYLES: Record<TalkStyleName, TalkStyle> = {
  deadpan: {
    clips: ['talk_deadpan', 'talk_deadpan', 'talk_b'],
    exclaim: 'talk_b',
    flair: ['headshake', 'bored', 'shrug'],
  },
  grand: {
    clips: ['talk_grand', 'talk_grand', 'talk_c', 'talk'],
    exclaim: 'talk_grand',
    flair: ['point', 'smug', 'clap'],
  },
  nervous: {
    clips: ['talk_nervous', 'talk_nervous', 'talk', 'talk_b'],
    exclaim: 'talk_c',
    flair: ['shrug', 'curious', 'nod'],
  },
  warm: {
    clips: ['talk_warm', 'talk_warm', 'talk_b', 'talk'],
    exclaim: 'talk_warm',
    flair: ['nod', 'wave', 'shrug'],
  },
  cool: {
    clips: ['talk_cool', 'talk_cool', 'talk_b', 'talk'],
    exclaim: 'talk_c',
    flair: ['nod', 'smug', 'shrug'],
  },
};

/** Each Punland character's talking personality archetype. */
const CHARACTER_TALK_STYLE: Readonly<Record<string, TalkStyleName>> = {
  // Protagonist: earnest newcomer cat
  player: 'nervous',
  // Deadpan / restrained locals & authority figures
  cop: 'deadpan',
  'second-crow': 'deadpan',
  landlord: 'deadpan',
  colonel: 'deadpan',
  atturnip: 'deadpan',
  dobermann: 'deadpan',
  melonia: 'deadpan',
  'kurt-cobbain': 'deadpan',
  'pub-regular-leek': 'deadpan',
  'pub-patron-celery': 'deadpan',
  'pub-patron-grey-fox': 'deadpan',
  // Grand / theatrical / pompous / showbiz
  mayor: 'grand',
  rival: 'grand',
  'song-master': 'grand',
  'gordon-ram-sey': 'grand',
  'elvis-parsley': 'grand',
  'mariah-carrot': 'grand',
  'baa-no': 'grand',
  'kim-kar-dachshund': 'grand',
  'pidge-hilton': 'grand',
  'kale-ie-jenner': 'grand',
  'pew-die-pie': 'grand',
  'charli-d-emu-lio': 'grand',
  // Nervous / earnest / quick
  husk: 'nervous',
  'bug-walker': 'nervous',
  'egg-sheeran': 'nervous',
  'cookie-badger': 'nervous',
  'coop-shopper-onion': 'nervous',
  'pub-patron-parsnip': 'nervous',
  'paws-trending': 'nervous',
  // Warm / friendly / gossipy
  bartender: 'warm',
  'shop-owner': 'warm',
  'dolly-partridge': 'warm',
  'bob-marrow': 'warm',
  'coop-worker': 'warm',
  'coop-shopper-radish': 'warm',
  'pub-regular-badger': 'warm',
  'pub-regular-fox': 'warm',
  'pub-patron-badger': 'warm',
  'pub-patron-onion': 'warm',
  'bunny-taylor': 'warm',
  starchy: 'warm',
  // Cool / laid-back / rock-and-roll
  'sheryl-caw': 'cool',
  'third-crow': 'cool',
  'frank-sinatrout': 'cool',
  'snoop-hog': 'cool',
  'tina-turnip': 'cool',
  'bruce-sproutsteen': 'cool',
  'hare-styles': 'cool',
  'jimi-hendricks': 'cool',
  'ozzy-owlsbourne': 'cool',
  'henny-lennox': 'cool',
  'cluck-berry': 'cool',
  'eggy-pop': 'cool',
  'broody-mars': 'cool',
  'baa-nksy': 'cool',
  'pub-regular-goat': 'cool',
  'pub-patron-goat': 'cool',
};

/** The talking personality style for `character`, or null for an unlisted character (uses the classic talk pool). */
export function talkStyleOf(character: string): TalkStyleName | null {
  return CHARACTER_TALK_STYLE[character] ?? null;
}

/** The clip a mood plays once with the upper body as the line starts (#499); `surprised` is the face's. */
const MOOD_CLIPS: Partial<Record<Mood, AnimationName>> = { bored: 'bored', curious: 'curious', smug: 'smug', panicked: 'panicked' };
/** Subtle fallback upper-body reaction for a character's ongoing attitude when no mood/gesture was set. */
const ATTITUDE_CLIPS: Partial<Record<Attitude, AnimationName>> = {
  cold: 'bored',
  annoyed: 'headshake',
  guarded: 'look',
  warm: 'nod',
  impressed: 'clap',
  fond: 'wave',
};
/** Subtle reaction played when returning to talk to a character who remembers an attitude toward Paws. */
const ATTITUDE_OPENING_CLIPS: Partial<Record<Attitude, AnimationName>> = {
  cold: 'bored',
  annoyed: 'bored',
  guarded: 'look',
  warm: 'wave',
  impressed: 'nod',
  fond: 'wave',
};

/** A stable hash of a line (FNV-1a), for choices that vary from line to line and play the same each time. */
export function lineHash(text: string): number {
  let hash = 2166136261;
  for (const c of text) {
    hash ^= c.codePointAt(0)!;
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

/**
 * The beat gesture a character's line gets when it gives none (#499): `nod` for one that starts
 * "Yes" or "Of course", `headshake` for "No", and for a question `shrug` three times in ten (by its
 * hash); else none.
 */
export function beatOf(line: string): Gesture | null {
  const text = line.trim();
  if (/^(yes|yeah|of course)\b/i.test(text)) return 'nod';
  if (/^no\b/i.test(text)) return 'headshake';
  if (/\?["'”’)]*$/.test(text) && lineHash(text) % 10 < 3) return 'shrug';
  return null;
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
): {
  conversationLeft(): void;
  once(): Once | null;
  /** A line the character says in an improvised chat (the AI's turn), with how it feels: said for as long as a line is up. */
  spoke(character: string, line: string, mood?: Mood | null, gesture?: Gesture | null, attitude?: Attitude | null): void;
} {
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
  /** The player holds a guitar (a `hold` effect): what they sing, they play along to. */
  let guitar = false;
  /** Whether the player sits on a seat (a `sit` effect): they rest in `sit`, talking in it, until they stand. */
  let seated = false;
  /** Whether the player lies on a seat (a `lie` effect, schema 1.63): they play `lie` for anything but a walk. */
  let lying = false;
  /** The player's line is up. */
  let talking = false;
  /** The text of the player's current line, for choosing a varied talk loop. */
  let playerLine = '';
  /** The song's picks are in and it is being written (`songRequested` until `songComposed`): the player ponders, `curious`. */
  let pondering = false;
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
      : lying
        ? 'lie'
        : once
          ? once.clip
          : ((performing === 'sing' && guitar && has('player', 'strum') ? 'strum' : performing) ??
            (talking ? talkFor('player', playerLine, 'player') : seated ? 'sit' : pondering && has('player', 'curious') ? 'curious' : 'idle'));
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
  /** Whether the model of `who` has `clip`; when the renderer can't tell, only `talk` and `listen`. */
  const has = (who: string, clip: AnimationName): boolean =>
    acting.timing ? acting.timing(who, clip) !== null : clip === 'talk' || clip === 'listen';
  /**
   * The talk loop `who` says `line` with (#499): uses the character's personality style when known
   * and supported by the model, else the classic `talk`/`talk_b`/`talk_c` pool by line hash.
   */
  const talkFor = (who: string, line: string, character?: string): AnimationName => {
    const styleName = character ? talkStyleOf(character) : null;
    const style = styleName ? TALK_STYLES[styleName] : null;
    const isExclaim = /!["'”’)]*$/.test(line.trim());
    if (style) {
      if (isExclaim && has(who, style.exclaim)) return style.exclaim;
      const styled = style.clips.filter((clip) => clip === 'talk' || has(who, clip));
      if (styled.length > 0) return styled[lineHash(line) % styled.length] ?? 'talk';
    }
    const talks = TALKS.filter((clip) => clip === 'talk' || has(who, clip));
    if (isExclaim && talks.includes('talk_c')) return 'talk_c';
    return talks[lineHash(line) % talks.length] ?? 'talk';
  };
  /** An occasional personality gesture (~1 in 4 lines) for characters with a known talk style. */
  const flairOf = (who: string, line: string, character?: string): AnimationName | null => {
    const styleName = character ? talkStyleOf(character) : null;
    if (!styleName) return null;
    const hash = lineHash(line);
    if (hash % 4 !== 0) return null;
    const flair = TALK_STYLES[styleName].flair.filter((clip) => has(who, clip));
    if (flair.length === 0) return null;
    return flair[(hash >>> 2) % flair.length] ?? null;
  };
  /** Who shows a mood on its face now, to show it no more once its line is done. */
  const faces = new Set<string>();
  /** A character's line starts: it talks, and shows what it does and how it feels (a gesture, a mood's clip, a beat, or its attitude). */
  const startLine = (
    who: string,
    line: string,
    mood?: Mood | null,
    gesture?: Gesture | null,
    attitude?: Attitude | null,
    character?: string,
  ) => {
    play(who, talkFor(who, line, character));
    acting.talking?.(who, true);
    const clip =
      gesture ??
      (mood ? MOOD_CLIPS[mood] : undefined) ??
      beatOf(line) ??
      (attitude ? ATTITUDE_CLIPS[attitude] : undefined) ??
      flairOf(who, line, character);
    if (clip) acting.gesture?.(who, clip);
    if (mood === 'surprised') {
      faces.add(who);
      acting.expression?.(who, 'surprised');
    } else if (faces.delete(who)) acting.expression?.(who, 'neutral');
  };
  /** Its line done, it listens if the player talks with it, else stands idle; its face settles. */
  const endLine = (who: string) => {
    play(who, who === talker ? 'listen' : 'idle');
    acting.talking?.(who, false);
    if (faces.delete(who)) acting.expression?.(who, 'neutral');
  };
  /** How each line said with a gesture or a mood does it, in turn, by its text and speaker. */
  const bodies: { line: string; by: string; gesture?: Gesture; mood?: Mood }[] = [];
  /** The character saying an improvised chat's line now, and when it is done. */
  let chatting: string | null = null;
  let chatTimer: ReturnType<typeof setTimeout> | undefined;
  const hotspotOf = (character: string) =>
    session.content.rooms[session.state.room]?.hotspots.find(
      (h) => 'entity' in h.target && h.memoryModel === undefined && h.target.entity === character,
    )?.id ?? null;
  const lines = createLineQueue((line) => {
    const was = talking;
    talking = line?.by === 'player';
    playerLine = talking && line ? line.text : '';
    if (talking !== was) acting.talking?.('player', talking);
    const next = line && line.by !== 'player' ? hotspotOf(line.by) : null;
    const at = line ? bodies.findIndex((b) => b.line === line.text && b.by === line.by) : -1;
    const body = at >= 0 ? bodies.splice(at, 1)[0] : undefined;
    if (speaker !== null && speaker !== next) endLine(speaker);
    if (next !== null && line) startLine(next, line.text, body?.mood, body?.gesture, undefined, line.by);
    speaker = next;
    settle();
  }, session);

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
        if (event.gesture !== undefined || event.mood !== undefined) {
          bodies.push({ line: event.line, by: event.by, ...(event.gesture !== undefined && { gesture: event.gesture }), ...(event.mood !== undefined && { mood: event.mood }) });
        }
        lines.say(event.line, event.by);
        return;
      case 'hushed':
        lines.hush();
        return;
      case 'skipped':
        lines.skip();
        return;
      case 'sat':
        // A character sitting (schema 1.76) is the renderer's; this animates the player.
        if (event.who !== undefined) return;
        seated = true;
        lying = event.lying === true;
        break;
      case 'stood':
        if (event.who !== undefined) return;
        seated = false;
        lying = false;
        break;
      case 'performed':
        if (event.who !== 'player') return;
        performing = event.perform;
        break;
      case 'held':
        if (event.who !== 'player') return;
        guitar = event.model !== null && /guitar/.test(event.model);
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
        // It listens to the player until it has a line of its own up (#499).
        if (talker !== null && talker !== speaker) play(talker, 'listen');
        return;
      }
      case 'songRequested':
        pondering = true;
        break;
      case 'songComposed':
        pondering = false;
        break;
      case 'roomChanged':
        // The new room's characters start idle.
        walking = false;
        pondering = false;
        once = null;
        interacting = null;
        talker = null;
        performing = null;
        guitar = false;
        seated = false;
        lying = false;
        break;
      default:
        return;
    }
    settle();
  });
  return {
    conversationLeft: () => {
      clearTimeout(chatTimer);
      chatting = null;
      stopTalker();
    },
    once: () => (once && once.until > Date.now() ? lastOnce : null),
    spoke(character, line, mood, gesture, attitude) {
      const who = hotspotOf(character);
      clearTimeout(chatTimer);
      if (chatting !== null && chatting !== who) endLine(chatting);
      chatting = null;
      if (who === null) return;
      if (line === '') {
        const openingClip = attitude ? ATTITUDE_OPENING_CLIPS[attitude] : undefined;
        if (openingClip) acting.gesture?.(who, openingClip);
        return;
      }
      chatting = who;
      startLine(who, line, mood, gesture, attitude, character);
      chatTimer = setTimeout(() => {
        chatting = null;
        if (who !== speaker) endLine(who);
      }, speechMs(line));
    },
  };
}
