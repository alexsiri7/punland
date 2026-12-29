import type { ChatGift } from './chats';
import { playsOf } from './band';
import { bandFeedbackFacts, type MoodLookup } from './bandFeedback';
import { isChatterKey } from './chatter';
import { cloneStamp, type Stamp } from './clock';
import { rankOf } from './conditions';
import { type CharacterId, type Content, type Gesture, type Goal, goalTree, type Mood, SKILL_MIN } from './content';
import { type DealFact, dealFacts } from './deals';
import { strangers } from './names';
import { type PromptPlan, promptPlan } from './prompt';
import { settled } from './settled';
import { fallbackSongReason, memoryName, songMasterCritique } from './song';
import { spreadOf } from './spread';
import { statValue } from './stats';
import { type GameState, isGoalShown } from './state';
import { isDayOver, weekActionsLeft } from './weeks';
import { whereIs } from './whereabouts';

/**
 * One suggested reply (dialogue spec, "Options that leave or show"): its words, and what picking it
 * also does. `leave`: the cat says it and the conversation ends. `show`: the name (or id) of an
 * item the cat carries, held up as the cat says it.
 */
export interface DialogueOption {
  text: string;
  leave?: boolean;
  show?: string;
  /** A written question that only adds colour: with more to offer than fits, it gives way first, to a hint too. */
  aside?: boolean;
  /** A question any of several townsfolk can answer (spread knowledge): with more to offer than fits, the last one gives way to what only this character talks about. */
  gossip?: boolean;
}

/** Persistent per-NPC relational attitude toward Paws across turns and return visits. */
export const ATTITUDES = ['cold', 'annoyed', 'guarded', 'neutral', 'warm', 'impressed', 'fond'] as const;
export type Attitude = (typeof ATTITUDES)[number];

/** Partial NPC line streamed while Call 1 / Call 2 are running (`streaming: true` for live token deltas). */
export interface DialogueLinePreview {
  readonly line: string;
  readonly mood?: Mood | null;
  readonly gesture?: Gesture | null;
  readonly attitude?: Attitude | null;
  readonly attitude_changed?: boolean;
  readonly streaming?: boolean;
}

/**
 * What the character holds for the player that the panel offers as buttons under a turn without the
 * AI. A written chat (`scripted`) asks a trigger by its words among the replies, so the talk goes on,
 * or has folded it into another reply that asks the same: not as a button too. A written reply that
 * ends the conversation ends it, whatever else is on offer.
 */
export function heldOffers(turn: Pick<DialogueTurn, 'options' | 'ended' | 'folded'>, reason: FallbackReason | undefined, offers: readonly Offer[]): readonly Offer[] {
  if (!reason) return [];
  if (reason !== 'scripted') return offers;
  if (turn.ended) return [];
  return offers.filter((o) => o.kind !== 'say' || !(turn.options.some(({ text }) => text === o.text) || turn.folded?.includes(o.trigger)));
}

/** One turn of a conversation, as the backend's POST /dialogue/turn answers it (#6). */
export interface DialogueTurn {
  /** What the character says. */
  line: string;
  /** The suggested replies, in the order they are offered. */
  options: DialogueOption[];
  /** The conversation is over: no more replies. */
  ended: boolean;
  /**
   * The ids of the character's triggers or deals (`reveal:<id>`, `give:<id>`) the model set off
   * this turn, in order (up to 3, #536). A single string is accepted for back-compatibility.
   */
  fired?: string | string[] | null;
  /** A written chat waiting for the player to speak first: no line, and no fallback's either. */
  silent?: true;
  /** The character's written opening, answering the line the cat walked up with. */
  opened?: true;
  /** The ids of the triggers a written chat leaves out, as what the cat would say asks what another reply does, or did (`scripted` turns only). */
  folded?: readonly string[];
  /** What a written reply gives the player (`scripted` turns only, schema 1.103). */
  gives?: readonly ChatGift[];
  /** For a fired deal with a choice (`give:<deal>`), the chosen value (e.g. instrument id), keyed by fired id (#552). */
  choices?: Record<string, string>;
  /**
   * Set when the AI did not answer this turn, and why (dialogue spec, "Never silent while a
   * character holds what you need"): `unavailable` (the model failed or gave no usable answer),
   * `turns` (the player's AI turns for the day are used up), `budget` (the day's AI budget for
   * everyone is spent), from the backend with the character's canned line; or, from the client
   * when the backend gave no turn at all, `busy` (too many requests), `signedOut` or `offline`; or
   * `scripted`: the player chose written chats over the AI (Settings, Character AI "Offline").
   */
  reason?: FallbackReason;
  /** The character's internal state this turn: sent by the backend on the dev site only, for its dev mode. */
  debug?: TurnDebug;
  /**
   * How the character shows what it feels as it says the line (dialogue spec, "NPCs show how they
   * feel"): a mood (MOODS) and a gesture (GESTURES) the model gave, when the game plays them.
   */
  mood?: Mood | null;
  gesture?: Gesture | null;
  /** Persistent relational attitude toward the cat, and whether it shifted on this turn. */
  attitude?: Attitude | null;
  attitude_changed?: boolean;
  /**
   * Dev-only provenance for which model answered this turn (issue #702).
   * Omitted in production builds and default server play; shown as a small dev-only badge on the
   * dialogue panel when a device model is selected or fell back to the server.
   */
  source?: TurnSource;
}

/** Which model answered a dialogue turn, and why a selected device model fell back to the server. */
export interface TurnSource {
  /** Short label of the model that answered (e.g. "Browser", "WebGPU Gemma", "On-device", "Server"). */
  readonly model: string;
  /** Present when a device model was selected but fell back to the server for this turn. */
  readonly fallback?: string;
}

/** What a character was told and holds in a turn (the backend's TurnDebug), for the dev site's dev mode. */
export interface TurnDebug {
  /** The brief the model was given: persona, knowledge, what it must not reveal, the facts. */
  brief: string;
  /** The triggers the model could set off this turn, and those already spent (null when the game didn't say). */
  offered: string[];
  settled: string[] | null;
  done: boolean;
  /** Whether the model answered, or the line is canned. */
  by_model: boolean;
  /** The conversation as the backend kept it before this turn, for `restore` to put back as it is. */
  before?: unknown;
}

export const FALLBACK_REASONS = ['unavailable', 'turns', 'budget', 'busy', 'signedOut', 'offline', 'scripted'] as const;
export type FallbackReason = (typeof FALLBACK_REASONS)[number];

/**
 * What the player can still do with a character when the AI can't answer (rules `offers`): show
 * it a carried item that it reacts to (a `use` of the item on it, or a trigger's `useItem`), or
 * ask for an item one of its triggers gives.
 */
export type Offer =
  | { kind: 'show'; item: string; name: string }
  | { kind: 'ask'; trigger: string; item: string; name: string }
  /** An outcome of the improv node playing, taken by its words (docs/CONVERSATIONS.md, the offline fallback). */
  | { kind: 'say'; trigger: string; text: string }
  /**
   * A deal's face (#546, #552): Ask (unrevealed), Say (model-judged ready), or Ask to join (choose).
   * A band deal (choose: plays) also has an `ask` face while stated: "Will you join my band?",
   * answered with its holding `notYet` (#608).
   */
  | { kind: 'deal'; deal: string; action: 'reveal' | 'give' | 'ask'; text: string; choice?: string; joins?: true; endsDay?: true }
  /** A hint ladder's offline face (schema 1.55, #553): "Any idea how to <goal>?". */
  | { kind: 'hint'; target: string; text: string };

/**
 * What a turn tells the backend about the player's game, for a character's lines that hold only
 * under conditions (dialogue spec, "What the character knows now"): the facts the engine's
 * conditions read, in the backend's names.
 */
export interface GameFacts {
  carrying: string[];
  /** The carried items the player wears (schema 1.36), for `wearing` conditions: a disguise characters react to. */
  wearing?: string[];
  picked_up: string[];
  gathered: string[];
  flags: Record<string, boolean | number | string>;
  stats: Record<string, number>;
  act: string;
  /** The reached goals: of the current act, and of the acts that are over (#479). */
  goals: string[];
  visited: string[];
  world: string | null;
  /** The goals of the current act that are shown, reached or not, and those reached in acts that are over, for `shown` conditions. */
  shown: string[];
  /** The characters' triggers that have fired, as `<character>/<trigger>`. */
  fired: string[];
  /** What the characters' triggers have settled (domain/settled.ts): the spent ones, and those still pending. */
  spent: string[];
  pending: string[];
  /**
   * The story so far in words, for the character's picture of the game (dialogue spec, "What the
   * character knows now"): the shown goals not reached yet, the reached ones, what the cat carries
   * and what of it he wears, by name.
   */
  story: {
    active: string[];
    reached: string[];
    carrying: string[];
    wearing?: string[];
    /** The band, in words: "<name> on <instrument>" each (play-test 2026-12-10). */
    band?: string[];
    /** Where the cat is now: the room's place name. */
    at?: string;
    /** Each ranking in words: its top three and the cat's place (play-test 2026-12-10). */
    charts?: string[];
  };
  /** The knowledge items the player was given, for `known` conditions and what the character already told him. */
  known?: string[];
  /** The characters the player has talked with (from `state.met`, schema 1.43), for `talked` conditions. */
  talked?: string[];
  /**
   * The characters the player has met (Met.parted): a talk with them is over. One talked with but
   * not met is in its first conversation, so the cat greets it as a stranger, never "again".
   */
  met?: string[];
  /** The characters whose names the player hasn't heard yet (schema 1.65, domain/names.ts); left out when none. */
  strangers?: string[];
  /** The player's open questions (rules `openQuestions`), by id, in priority order: the character's sheet has their words. */
  questions?: string[];
  /** The questions closed for good (answered, or by the story), by id: what a character knows stops being left for the cat. */
  closed?: string[];
  /**
   * The goals the player can ask about (rules `openGoals`, schema 1.31), in the act's order: by id,
   * with the name the goals panel shows, the goal's own `ask` words, if it has any, and the open
   * goal it is under, if any. A character's knowledge that answers one names it by id.
   */
  objectives?: { id: string; name: string; ask?: string; under?: string }[];
  /** Of those, the ones the character talked to can help with by its triggers (rules `helpsWith`). */
  helps?: string[];
  /** Of those, the ones something in the room the chat is in can help with, deepest only (rules `helpsHere`). */
  here?: string[];
  /**
   * Spread knowledge (schema 1.58, domain/spread.ts): the items this game made the character talked
   * to a holder of, by id, which it can give as its own, and those it points to a holder of: the
   * item and that holder, by id. The sheet has the words; the backend names the holder.
   */
  holds?: string[];
  refers?: { knowledge: string; to: string }[];
  /**
   * Where the characters with daily routines are right now (#733), by name and place in words
   * ("the Co-op", "home"), so whoever the cat chats with can say where someone is; never the
   * character talked to. Omitted without routines.
   */
  whereabouts?: { name: string; where: string }[];
  /** Who is in the band, what each plays in it and how well, for the band conditions. */
  band?: { character: string; instrument: string; skill: number }[];
  /** Plain-word rehearsal & lineup notes (who shines, who's miscast/restless, what's missing). */
  band_feedback?: string[];
  /** The band's name when the player has named it (schema 1.50, #602); omitted while unnamed. */
  band_name?: string;
  /** Number of songs actually written in this game (schema 1.50, #602), for `songs` conditions; omitted when 0. */
  songs?: number;
  /**
   * The newest song written (play-test 2026-12-12: the Song Master's advice was generic): its
   * lines, the memories it is about by name, and its 1–5 score, so a character who has heard it
   * can judge that song. Omitted before the first song.
   */
  latest_song?: LatestSong;
  /** Each ranking's placed entry ids in order (1st first), for `rank` conditions. */
  rankings?: Record<string, string[]>;
  /** Story steps taken so far (#538), for `ago` conditions. */
  steps?: number;
  /** Current week number (0 before weeks begin, 1+ while active; #570), for `week` and `ago` (`of: "week"`) conditions. */
  week?: number;
  /** Current cumulative day number (1+ once active; #604), for `day` and `ago` (`of: "day"`) conditions; omitted when 0. */
  day?: number;
  /** Actions left before the week's show is due (#570); omitted when weeks are not active. */
  weekActionsLeft?: number;
  /** Whether a day end is pending (the day's action has been taken; #604), for `dayOver` conditions; omitted when false. */
  dayOver?: boolean;
  /** Clock stamps when flags were set, characters talked to, goals shown, deals stated, and stats raised (#538, #540, #553). */
  stamps?: {
    flags?: Record<string, Stamp>;
    talked?: Record<string, Stamp>;
    shown?: Record<string, Stamp>;
    stated?: Record<string, Stamp>;
    stats?: Record<string, Stamp>;
  };
  /** Count of asks to any hint-giver per goal or deal target id (schema 1.55, #553); omitted when empty. */
  hint_asks?: Record<string, number>;
  /** Engine-derived deal states per character id (schema 1.47); omitted when no character has deals. */
  deals?: Record<string, DealFact[]>;
  /** Engine-compiled prompt plan: condition ids, trigger states, answers, told items and hints (#547). */
  plan?: PromptPlan;
}

/** The player's open goals and those the character can help with, for `gameFacts`. */
export interface Objectives {
  open?: readonly Goal[];
  helps?: readonly string[];
  /** The open goals something in the room can help with (rules `helpsHere`). */
  here?: readonly string[];
  /** The character talked to, for the spread knowledge it holds or points to in this game (schema 1.58). */
  character?: string;
  /** Knowledge ids `character` can give now (`rules.answers` ids without `answer-`, #547). */
  answers?: readonly string[];
  /** Known knowledge ids on `character`'s sheet in this act (`rules.toldKnowledge`, #547). */
  told?: readonly string[];
}

/**
 * What a turn tells the backend about `state` (GameFacts), with the player's open and closed
 * questions by id, and his open goals with those the character can help with.
 */
export function gameFacts(
  content: Content,
  state: GameState,
  questions: readonly string[] = [],
  closed: readonly string[] = [],
  objectives: Objectives = {},
  rankings: Readonly<Record<string, readonly string[]>> = {},
  moodOf?: MoodLookup,
): GameFacts {
  const act = content.acts.find((a) => a.id === state.act);
  const shown = act ? goalTree(act).filter((placed) => isGoalShown(state, placed)) : [];
  const openIds = new Set((objectives.open ?? []).map((goal) => goal.id));
  const underOpen = (goal: Goal) => {
    const above = shown.find((placed) => placed.goal.id === goal.id)?.above ?? [];
    const up = above.filter((g) => openIds.has(g.id)).at(-1);
    return up && { under: up.id };
  };
  const itemName = (id: string) => (Object.hasOwn(content.items, id) ? content.items[id]!.name : id);
  const deals = dealFacts(content, state);
  const hintAsks = Object.fromEntries(
    Object.entries(state.hintAsks ?? {}).filter(([, count]) => count > 0),
  );
  const statedStamps = Object.fromEntries(
    Object.entries(state.stamps?.stated ?? {}).map(([k, s]) => [k, cloneStamp(s)]),
  );
  const statStamps = Object.fromEntries(
    Object.entries(state.stamps?.stats ?? {}).map(([k, s]) => [k, cloneStamp(s)]),
  );
  const bandFeedback =
    objectives.character === 'bartender' || objectives.character === 'shop-owner'
      ? bandFeedbackFacts(content, state, moodOf)
      : [];
  return {
    carrying: [...state.inventory.carried],
    wearing: [...(state.worn ?? [])],
    picked_up: [...state.inventory.pickedUp],
    gathered: [...state.journey.gathered],
    flags: { ...state.flags },
    // Every stat's value now, those that add others up too, for the sheet's stat conditions.
    stats: { ...state.stats, ...Object.fromEntries(content.stats.map((stat) => [stat.id, statValue(content, state, stat.id)])) },
    act: state.act,
    // The goals of finished acts count as reached for the sheet's `goal` and `shown` conditions (#479).
    goals: [...(state.pastGoals ?? []), ...state.goals],
    visited: [...state.visited],
    world: Object.hasOwn(content.rooms, state.room) ? content.rooms[state.room]!.world : null,
    shown: [...(state.pastGoals ?? []), ...shown.map(({ goal }) => goal.id)],
    fired: state.fired.filter((key) => !isChatterKey(key)),
    ...settled(content, state),
    story: {
      active: shown.filter(({ goal }) => !state.goals.includes(goal.id)).map(({ goal }) => goal.name),
      reached: shown.filter(({ goal }) => state.goals.includes(goal.id)).map(({ goal }) => goal.name),
      carrying: state.inventory.carried.map(itemName),
      wearing: (state.worn ?? []).map(itemName),
      band: state.band.map(({ character, instrument }) => {
        const who = Object.hasOwn(content.characters, character) ? content.characters[character]!.name : character;
        const on = Object.hasOwn(content.instruments, instrument) ? content.instruments[instrument]!.name : instrument;
        return `${who} on ${on.toLowerCase()}`;
      }),
      ...(Object.hasOwn(content.rooms, state.room) && { at: content.rooms[state.room]!.place.name }),
      ...chartsInWords(content, state),
    },
    known: [...(state.known ?? [])],
    talked: Object.entries(state.met)
      .filter(([, m]) => m.how === 'talked')
      .map(([id]) => id),
    met: Object.entries(state.met)
      .filter(([, m]) => m.parted === true)
      .map(([id]) => id),
    ...(strangers(content, state).length > 0 && { strangers: strangers(content, state) }),
    questions: [...questions],
    closed: [...closed],
    objectives: (objectives.open ?? []).map((goal) => ({
      id: goal.id,
      name: goal.name,
      ...(typeof goal.ask === 'string' && { ask: goal.ask }),
      ...underOpen(goal),
    })),
    helps: [...(objectives.helps ?? [])],
    ...((objectives.here ?? []).length > 0 && { here: [...objectives.here!] }),
    ...spreadFacts(content, state, objectives.character),
    ...whereaboutsFacts(content, state, objectives.character),
    band: state.band.map(({ character, instrument }) => ({
      character,
      instrument,
      skill: playsOf(content, character, instrument)?.skill ?? SKILL_MIN,
    })),
    ...(bandFeedback.length > 0 && { band_feedback: bandFeedback }),
    ...(state.bandName !== undefined && { band_name: state.bandName }),
    ...(state.songsWritten > 0 && { songs: state.songsWritten }),
    ...latestSongFacts(content, state),
    rankings: Object.fromEntries(Object.entries(rankings).map(([id, entries]) => [id, [...entries]])),
    steps: state.steps,
    week: state.week ?? 0,
    ...((state.day ?? 0) > 0 && { day: state.day! }),
    ...(weekActionsLeft(content, state) !== undefined && { weekActionsLeft: weekActionsLeft(content, state)! }),
    ...(isDayOver(state) && { dayOver: true }),
    stamps: {
      flags: Object.fromEntries(
        Object.entries(state.stamps?.flags ?? {}).map(([k, s]) => [k, cloneStamp(s)]),
      ),
      talked: Object.fromEntries(
        Object.entries(state.stamps?.talked ?? {}).map(([id, s]) => [id, cloneStamp(s)]),
      ),
      shown: Object.fromEntries(
        Object.entries(state.stamps?.shown ?? {}).map(([k, s]) => [k, cloneStamp(s)]),
      ),
      ...(Object.keys(statedStamps).length > 0 && { stated: statedStamps }),
      ...(Object.keys(statStamps).length > 0 && { stats: statStamps }),
    },
    ...(Object.keys(hintAsks).length > 0 && { hint_asks: hintAsks }),
    ...(Object.keys(deals).length > 0 && { deals }),
    plan: promptPlan(content, state, objectives.character, {
      ...(objectives.answers !== undefined && { answers: objectives.answers }),
      ...(objectives.told !== undefined && { told: objectives.told }),
    }),
  };
}

/** How many of a ranking's top places a turn names. */
const CHART_TOP = 3;

/** Each ranking with anyone on it, in words: "<name>: #1 A, #2 B, #3 C; the cat is #7". */
function chartsInWords(content: Content, state: GameState): { charts?: string[] } {
  const charts = Object.values(content.rankings).flatMap((ranking) => {
    const placed = rankOf(content, state, ranking);
    if (placed.length === 0) return [];
    const top = placed.slice(0, CHART_TOP).map((p) => `#${p.place} ${p.entry.player ? 'the cat' : p.name}`);
    const cat = placed.find((p) => p.entry.player);
    const tail = cat && cat.place > CHART_TOP ? `; the cat is #${cat.place}` : '';
    return [`${ranking.name}: ${top.join(', ')}${tail}`];
  });
  return charts.length > 0 ? { charts } : {};
}

/** Most characters a turn says the whereabouts of (#733), to keep the prompt short. */
export const WHEREABOUTS_MAX = 24;

/** The newest song, as a turn tells it: its lines, the memories it is about, its 1–5 score, and craft notes. */
export interface LatestSong {
  lines: string[];
  about: string[];
  score?: number;
  reason?: string;
  critique?: string;
}

/** Most lines, and longest line, of the newest song a turn carries (backend facts.py). */
export const LATEST_SONG_LINES = 8;
export const LATEST_SONG_LINE_MAX = 120;

/** The newest song for the turn's facts, once a song has been written. */
function latestSongFacts(content: Content, state: GameState): { latest_song?: LatestSong } {
  const song = state.song;
  if (state.songsWritten <= 0 || song === null || song.lines.length === 0) return {};
  const lines = song.lines
    .slice(0, LATEST_SONG_LINES)
    .map((line) => line.slice(0, LATEST_SONG_LINE_MAX));
  const about = (song.memories ?? []).slice(0, 3).map((id) => memoryName(content, id).slice(0, LATEST_SONG_LINE_MAX));
  const reason =
    song.reason ??
    (song.memories && song.memories.length === 3 && song.score !== undefined
      ? fallbackSongReason(content, state.known, song.memories, song.score)
      : undefined);
  const critique =
    song.memories && song.memories.length === 3 ? songMasterCritique(content, state).slice(0, 320) : undefined;
  return {
    latest_song: {
      lines,
      about,
      ...(song.score !== undefined && { score: song.score }),
      ...(reason !== undefined && { reason: reason.slice(0, 240) }),
      ...(critique !== undefined && { critique }),
    },
  };
}

/** Where the routine characters are right now, but the one talked to (#733); nothing without routines. */
function whereaboutsFacts(content: Content, state: GameState, character: string | undefined): Pick<GameFacts, 'whereabouts'> {
  if (!content.routines) return {};
  const whereabouts = Object.keys(content.routines)
    .filter((id) => id !== character && Object.hasOwn(content.characters, id))
    .slice(0, WHEREABOUTS_MAX)
    .map((id) => ({ name: content.characters[id]!.name, where: whereIs(content, state, id) }));
  return whereabouts.length > 0 ? { whereabouts } : {};
}

/** What a turn tells the backend about the spread knowledge the character holds or points to (schema 1.58); nothing without any. */
function spreadFacts(content: Content, state: GameState, character: string | undefined): Pick<GameFacts, 'holds' | 'refers'> {
  if (character === undefined) return {};
  const holds: string[] = [];
  const refers: { knowledge: string; to: string }[] = [];
  for (const k of Object.values(content.knowledge)) {
    if (!k.spread) continue;
    const now = spreadOf(k, state.weekSeed ?? 1);
    if (now.holders.includes(character as CharacterId)) holds.push(k.id);
    else if (Object.hasOwn(now.pointers, character)) refers.push({ knowledge: k.id, to: now.pointers[character]! });
  }
  return { ...(holds.length > 0 && { holds }), ...(refers.length > 0 && { refers }) };
}
