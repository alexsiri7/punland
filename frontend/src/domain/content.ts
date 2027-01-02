import type { FloorPoint, FloorUnits } from "./geometry";
import type { ChatStage } from "./chats";
import type { WeeksConfig } from "./weeks";

/**
 * Ids of things that are in the content. Only the content validators (src/content/validate.ts)
 * make them, so an id in a `Content` names something that exists. Lookups by id take any
 * string: commands and saves hand ids in unchecked.
 */
export type RoomId = string & { readonly __brand: "RoomId" };
export type ItemId = string & { readonly __brand: "ItemId" };
export type WorldId = string & { readonly __brand: "WorldId" };
export type HotspotId = string & { readonly __brand: "HotspotId" };
/** A character's id is also the id of its sheet, here (src/content/characters) and in the backend (backend/src/punland_api/content/characters). */
export type CharacterId = string & { readonly __brand: "CharacterId" };
export type ObjectId = string & { readonly __brand: "ObjectId" };
export type ActId = string & { readonly __brand: "ActId" };
/** Unique across all acts, nested goals included. */
export type GoalId = string & { readonly __brand: "GoalId" };
export type StatId = string & { readonly __brand: "StatId" };
/** A conversation's id is its file's name, content/conversations/<id>.json. */
export type ConversationId = string & { readonly __brand: "ConversationId" };
/** A question the player can have (content/knowledge.json, docs/CONVERSATIONS.md "Knowledge and the player's open questions"). */
export type QuestionId = string & { readonly __brand: "QuestionId" };
/** A knowledge item: an answer a character can give (content/knowledge.json). */
export type KnowledgeId = string & { readonly __brand: "KnowledgeId" };
/** An instrument a band member can play (content/instruments.json). */
export type InstrumentId = string & { readonly __brand: "InstrumentId" };
/** A ranking (content/rankings.json), e.g. the charts. */
export type RankingId = string & { readonly __brand: "RankingId" };
/**
 * A model's id in the model registry (src/assets/models.json), e.g. `character/bartender`: how a
 * room, character or object looks. Unbranded: the content can't see the registry, so the asset
 * validators (src/assets/validate.ts) check that each one is there.
 */
export type ModelId = string;

/**
 * A sound's id in the sound registry (src/assets/sounds.json), e.g. `music/pub-jukebox`: its
 * kind (`music`, `ambience` or `sfx`), a slash and its name. Unbranded, like a model id: the
 * asset validators check that each one the content names is there.
 */
export type SoundId = string;

/** The kinds of sound there are: a room's music, its background sound, and short one-shots. */
export const SOUND_KINDS = ["music", "ambience", "sfx"] as const;
export type SoundKind = (typeof SOUND_KINDS)[number];

/**
 * The game's content as the rules read it (progress spec, "Story as content"): the shapes of
 * the data files in src/content/, which checks and loads them (loadContent()).
 */
export interface Content {
  /** In the world switcher's order. */
  worlds: readonly World[];
  /** By room id. */
  rooms: Readonly<Record<string, Room>>;
  /** By item id. */
  items: Readonly<Record<string, Item>>;
  /** By character id. */
  characters: Readonly<Record<string, Character>>;
  /** The watches, in the file's order (content/watches.json; none without one). */
  watches: readonly Watch[];
  /** Game-wide facts told to every character when their conditions hold (content/says.json; none without one). */
  says: readonly Says[];
  /**
   * What the character sheets' parts wait on, by character id: `promptPlan` works out which apply.
   * None from a `#draft=` link, which carries no sheets.
   */
  sheets?: Readonly<Record<string, SheetParts>>;
  /** By object id. */
  objects: Readonly<Record<string, Prop>>;
  /** The protagonist's display data; the name is characters.json's, or else content/protagonist.ts's. */
  protagonist: Entity;
  /** Where a new game starts, and what it carries. */
  start: { room: RoomId; items: readonly ItemId[] };
  /** The career stats, in display order. */
  stats: readonly Stat[];
  /** The first is where a new game starts. */
  acts: readonly Act[];
  /** By conversation id (docs/CONVERSATIONS.md). */
  conversations: Readonly<Record<string, Conversation>>;
  /** The questions the player can have, in priority order (content/knowledge.json; none without one). */
  questions: readonly Question[];
  /** The knowledge items, by id, in the file's order. */
  knowledge: Readonly<Record<string, Knowledge>>;
  /** The instruments band members can play, by id, in the file's order (content/instruments.json; none without one). */
  instruments: Readonly<Record<string, Instrument>>;
  /** By ranking id (content/rankings.json; none without one). */
  rankings: Readonly<Record<string, Ranking>>;
  /** Weekly cycle and week director (content/weeks.json, schema 1.49, #570, #571); none without one. */
  weeks?: WeeksConfig;
  /** Daily NPC routines by character id (content/routines.json, schema 1.61, #684); none without one. */
  routines?: Readonly<Record<string, Routine>>;
  /**
   * The characters' written chats by character id (content/chats.json, schema 1.94): what they say
   * without the AI, in the Settings menu's Character AI "Offline"; none without one.
   */
  chats?: Readonly<Record<string, readonly ChatStage[]>>;
  /**
   * Playtest presets (content/presets.json, schema 1.99; scenes spec, "Playtest presets"): ready-made
   * games dev mode offers on the title screen, in the file's order; none without one.
   */
  presets?: readonly Preset[];
}

/**
 * A playtest preset: a ready-made game to start from, on the dev site and in local builds, like a
 * save made at that point. It starts in `act`, as a Play from Annie of that act does (its
 * startWith, every goal of the acts before it reached), in `room` or the act's own start room; then
 * the startWith of each act in `after` holds, in order, and last every condition in `when` (rules
 * `meeting`). With `opening` the act's onStart plays first; otherwise the room's cutscene whose
 * conditions hold, if any, as on arriving.
 */
export interface Preset {
  id: string;
  name: string;
  /** One line on what is set up and what to try. */
  about: string;
  act: ActId;
  room?: RoomId;
  after?: readonly ActId[];
  when: readonly Condition[];
  opening?: true;
}

/**
 * The stage loops a character model may have (asset contract, "Animations"): what a band member
 * plays an instrument with, an instrument's `clip`.
 */
export const STAGE_CLIPS = [
  "strum",
  "sing",
  "drum",
  "keys",
  "trumpet",
  "bass",
  "tambourine",
  "bongos",
] as const;
export type StageClip = (typeof STAGE_CLIPS)[number];

/** An instrument a band member can play. */
export interface Instrument {
  id: InstrumentId;
  name: string;
  /** The stage loop a band member on it plays in the pose `play` (schema 1.37); none: they stand idle. */
  clip?: StageClip;
}

/** The skills a musician can have on an instrument: 1 can just about keep a beat, 5 is brilliant. */
export const SKILL_MIN = 1;
export const SKILL_MAX = 5;

/**
 * An instrument a character can play in the band, how well (SKILL_MIN to SKILL_MAX), and what each
 * stat gains by `by` while they are in the band playing it, taken back when they leave.
 */
export interface Plays {
  instrument: InstrumentId;
  skill: number;
  raises?: { stat: StatId; by: number }[];
}

/**
 * Scores in order, highest first (progress spec, "Rankings"), such as the charts the player climbs:
 * each entry is placed by its score, a tie going to the entry listed first.
 */
export interface Ranking {
  id: RankingId;
  name: string;
  entries: RankingEntry[];
}

export interface RankingEntry {
  /** Unique in its ranking. */
  id: string;
  name: string;
  /** The character the entry stands for, if any. */
  character?: CharacterId;
  /** The entry is the player: its place is the one a `rankChanged` follows. At most one per ranking. */
  player?: true;
  /** Its score is the first row whose conditions hold; while none holds it is off the chart. */
  score: ScoreRow[];
}

export interface ScoreRow {
  when?: Condition[];
  /** A fixed score, or a stat's value plus `plus`. */
  value: number | StatOffset;
  /** Overrides the entry's `name` while this row is the one in force (schema 1.54, #541). */
  name?: string;
}

/**
 * A question the player can have (docs/CONVERSATIONS.md, "Knowledge and the player's open
 * questions"), e.g. "Where do I find the Mayor?". It is open while `opensWhen` holds, or since an
 * `ask` opened it, until a knowledge item that answers it is known or `closesWhen` holds. With no
 * `opensWhen`, only an `ask` opens it.
 */
export interface Question {
  id: QuestionId;
  text: string;
  opensWhen?: Condition[];
  closesWhen?: Condition[];
}

/**
 * Something a character can tell the player (docs/CONVERSATIONS.md): it answers its questions.
 * A character gives it when it is in its `knows`, or when it is `common` and not in its
 * `doesNotKnow`. Given (by the model, an offer without the AI, one of its `useItems`, or a `learn`), it
 * is known for good, the questions it answers close, and its effects run.
 */
/**
 * A memory of something that happened around town (worlds spec, "A song from the dream", schema
 * 1.48, #543, #544): once its knowledge item is known, `model` appears in the dream during a
 * memories `compose`. Clicking it makes the player say `reminisce`; "Add to the song" puts it in
 * the song. `line` is its authored lyric line for the offline song, and `tags` are affinity tags
 * used by the offline coherence score.
 */
export interface Memory {
  /** Display name shown on hover and in the song sheet; falls back to the knowledge item's id when left out. */
  name?: string;
  /** Its 3D model in the model registry (object or character), shown at a dream spot. */
  model: ModelId;
  /** What the player says on clicking the memory in the dream. */
  reminisce: string;
  /** Authored lyric line used by the deterministic offline (no-AI) song. */
  line: string;
  /** Authored affinity tags (e.g. "crows", "rejection", "home") used by the offline coherence score. */
  tags: string[];
  /** What it is about, in a few words (schema 1.109): "The guitar". The best songs keep to one topic. */
  topic?: string;
  /** How it felt (schema 1.109). The best songs have a different feeling in each memory. */
  feeling?: Feeling;
  /** Who a song of it is for (schema 1.109). The best songs are for one listener. */
  listener?: Listener;
}

/** How a memory felt (schema 1.109); each has its glow in the dream (presentation/theme.ts). */
export const FEELINGS = ["hopeful", "touched", "nervous", "angry", "cheeky", "proud", "afraid", "sad"] as const;
export type Feeling = (typeof FEELINGS)[number];

/** Who a song is for (schema 1.109): everybody listening, one person, or the singer himself. */
export const LISTENERS = ["crowd", "someone", "me"] as const;
export type Listener = (typeof LISTENERS)[number];

/** What the player learns to weigh in a memory (schema 1.109), each shown in the dream once learned. */
export const SONG_ASPECTS = ["topic", "feeling", "listener"] as const;
export type SongAspect = (typeof SONG_ASPECTS)[number];

/**
 * Common-knowledge setting on a knowledge item: `true` (all acts, or limited by `Knowledge.acts`),
 * `false` (not common), or `{ acts?: ActId[] }` (common only in those acts; schema 1.53, #532).
 */
export type KnowledgeCommon = boolean | { acts?: ActId[] };

export interface Knowledge {
  id: KnowledgeId;
  /**
   * The questions it answers, and the goals (schema 1.31): a goal it answers is a topic the
   * character can help with while the goal is open. No question shares a goal's id. None for a
   * fact the player finds out by himself (schema 1.68): a `learn` effect gives it.
   */
  answers: (QuestionId | GoalId)[];
  /** What the model is told it may say. For the backend, which has it in the character's sheet. */
  fact: string;
  /** What the character says giving it without the model's words; empty for a fact that answers nothing. */
  line: string;
  /**
   * The words that give it away (schema 1.68), e.g. "cheese" for "The Song Master wants cheese":
   * a line, name or chat sheet that says one of them is meant for a player who knows it. For
   * checking content, as Annie's lint does; the game itself doesn't read them.
   */
  mentions?: string[];
  /** Whether every character (unless in its `doesNotKnow`) can give this item; may take `{ acts?: ActId[] }` (schema 1.53, #532). */
  common?: KnowledgeCommon;
  /** When `common` is `true`, limits common knowledge to these acts (schema 1.53, #532). */
  acts?: ActId[];
  effects?: Effect[];
  /**
   * Using one of these items on a character with the item in its own `knows`, while it answers an
   * open question, gives it, as a trigger's `useItem` does: the first one carried (a hint that comes with the
   * broken guitar or, once that is at the shop, its repair ticket).
   */
  useItems?: ItemId[];
  /** When set, this knowledge item is a dream memory that can be woven into a song (schema 1.48). */
  memory?: Memory;
  /**
   * Knowing this, the player sees this aspect of each memory in the dream (schema 1.109). An aspect
   * no knowledge item teaches is always seen.
   */
  aspect?: SongAspect;
  /**
   * Knowledge spread around town at random (schema 1.58, docs/CONVERSATIONS.md "Knowledge spread
   * around town"): besides the characters with it in their `knows`, a few of `among` hold it, picked
   * at random for each game, and a few of the rest know who does and point the player to them.
   */
  spread?: Spread;
}

/** Whether a knowledge item is common knowledge (either `common: true` or `common: { acts? }`). */
export function isCommonKnowledge(knowledge: Knowledge): boolean {
  return (
    knowledge.common === true ||
    (typeof knowledge.common === "object" && knowledge.common !== null)
  );
}

/** The acts a common knowledge item is limited to, or `undefined` when it applies in every act. */
export function commonActs(knowledge: Knowledge): readonly ActId[] | undefined {
  if (typeof knowledge.common === "object" && knowledge.common !== null) {
    return knowledge.common.acts && knowledge.common.acts.length > 0
      ? knowledge.common.acts
      : undefined;
  }
  if (knowledge.common === true) {
    return knowledge.acts && knowledge.acts.length > 0
      ? knowledge.acts
      : undefined;
  }
  return undefined;
}

/**
 * Who in town may know a knowledge item (schema 1.58). Each game picks, from its seed, `holders` of
 * `among` who can give it as if it were in their `knows`, then `pointers` of the rest who can't but
 * know one of those who can: asked, they name them (a `refer-<knowledge>` trigger). The others
 * shrug, as any character without the answer does.
 */
export interface Spread {
  /** The townsfolk who might know, e.g. the people on the street. Each listed once. */
  among: CharacterId[];
  /** How many of them know it in a game: at least 1, at most all of them. */
  holders: number;
  /** How many of the rest know who knows (none when left out). */
  pointers?: number;
  /**
   * What a pointer says without the AI, `{name}` the character who knows and `{where}` where they
   * are to be found (the name of a room they stand in). Left out, DEFAULT_REFER.
   */
  refer?: string;
}

/** The placeholder in a spread's `refer` for the character who knows. */
export const REFER_NAME = "{name}";
/** The placeholder in a spread's `refer` for where that character is to be found. */
export const REFER_WHERE = "{where}";
/** What a pointer says without the AI, when the spread has no `refer` of its own. */
export const DEFAULT_REFER =
  "Couldn't tell you myself. But {name} might know. Try {where}.";

/** A character's trigger that gives a knowledge item, while it answers an open question or goal: `answer-<knowledge>`. */
export const ANSWER_PREFIX = "answer-";
/** A pointer's trigger that names who knows a spread knowledge item it can't give: `refer-<knowledge>`. */
export const REFER_PREFIX = "refer-";

/**
 * A conversation (docs/CONVERSATIONS.md, dialogue spec "Conversations as graphs"): a graph of
 * nodes from `entry`, played with `character` in the conversation panel. A `converse` effect
 * starts it.
 */
export interface Conversation {
  id: ConversationId;
  character: CharacterId;
  /** What the conversation panel is headed, for a talk with several characters at once (schema 1.111): "The Three Crows". Left out, their names. */
  title?: string;
  /** The node it starts at. */
  entry: string;
  /** How it plays unless a `converse` or a node says otherwise; `chat` when left out. */
  play?: PlayMode;
  /** By node id. */
  nodes: Readonly<Record<string, DialogueNode>>;
}

/**
 * How a conversation plays (docs/CONVERSATIONS.md, "Play modes"): `chat` in the conversation
 * panel, close up; `room` with its lines spoken over the speakers in the room, the last one not held;
 * `cutscene` the same, every line held while it is said, so the player waits. In the room and in a
 * cutscene a choice opens the panel for that node only; an improv node always plays in it.
 */
export const PLAY_MODES = ["chat", "room", "cutscene"] as const;
export type PlayMode = (typeof PLAY_MODES)[number];

/** Where a conversation goes next: a node of the same conversation, or null for its end. */
export type NodeNext = string | null;

/** One node of a conversation. */
export type DialogueNode =
  /** A line, by the character or the player ("player"), held up while it is said. */
  | {
      id: string;
      type: "line";
      speaker: CharacterId | "player";
      text: string;
      next: NodeNext;
      play?: PlayMode;
      /** What the speaker does as it says it, and how it feels (schema 1.42), as a `say` has. */
      gesture?: Gesture;
      mood?: Mood;
    }
  /** The player picks one of the options whose conditions hold; with none, the conversation ends. */
  | { id: string; type: "choice"; options: ChoiceOption[]; play?: PlayMode }
  /** Effects, run as an interaction's are, then on. */
  | {
      id: string;
      type: "action";
      effects: Effect[];
      next: NodeNext;
      play?: PlayMode;
    }
  /** On to `then` while every condition holds, else to `else`. */
  | {
      id: string;
      type: "branch";
      if: Condition[];
      then: NodeNext;
      else: NodeNext;
      play?: PlayMode;
    }
  /**
   * The character improvises with the player (a `talk`), with its brief, triggers and goal, and
   * this node's `outcomes` as triggers of its own. Its persona and the rest are the backend's (its
   * character sheet). The conversation ends there, unless an outcome taken goes on to its `next`.
   */
  | {
      id: string;
      type: "improv";
      outcomes?: Outcome[];
      fallback?: ImprovFallback;
      play?: PlayMode;
    };

/**
 * What an improv node does when the AI can't answer (docs/CONVERSATIONS.md, the offline fallback),
 * once a conversation: the character says `line`, the effects run, and the conversation goes on at
 * `next`; with no `next`, the improvisation stays open, offering the node's outcomes as choices.
 */
export interface ImprovFallback {
  line?: string;
  effects?: Effect[];
  next?: NodeNext;
}

/**
 * Where an improv node can lead (docs/CONVERSATIONS.md, "Improv nodes and their outcomes"): a
 * trigger of the character's while the node plays, which the model sets off when it judges `when`
 * met, or the player takes without the AI (its `useItem`, or an offer). Its effects run, then the
 * conversation goes on at `next`; null leaves the improvisation going.
 */
export interface Outcome {
  /** Unique among the node's outcomes and the character's triggers. */
  id: string;
  /** In plain words, what the character judges, e.g. "the cat has asked for a job". */
  when: string;
  /** The engine's own conditions: offered, and taken, only while they hold. */
  requires?: Condition[];
  /** What the character says as it is taken without the model's words. */
  line?: string;
  useItem?: ItemId;
  effects: Effect[];
  next: NodeNext;
}

/** An improv node's outcome as the character's trigger it acts as while the node plays. */
export function outcomeTrigger(
  conversation: string,
  outcome: Outcome,
): Trigger {
  const next: Effect[] =
    outcome.next === null
      ? []
      : [{ converse: conversation as ConversationId, at: outcome.next }];
  return {
    id: outcome.id,
    condition: outcome.when,
    ...(outcome.requires !== undefined && { when: outcome.requires }),
    onFire: [{ effects: [...outcome.effects, ...next] }],
    ...(outcome.line !== undefined && { line: outcome.line }),
    ...(outcome.useItem !== undefined && { useItem: outcome.useItem }),
  };
}

export interface ChoiceOption {
  text: string;
  when?: Condition[];
  /** When true, once the player picks this option it will not be offered again. */
  once?: true;
  next: NodeNext;
}

/**
 * A career stat (progress spec, "Career stats"), e.g. followers: a number of its own, which effects
 * change, or the sum of other stats (`sumOf`, schema 1.20), which follows them and is never saved.
 */
export type Stat = StoredStat | ComputedStat;

interface StatBase {
  id: StatId;
  name: string;
  /** Works as any other stat, but the player never sees it (schema 1.19). */
  hidden?: boolean;
  /** Townsfolk start to notice the player as this stat climbs (schema 1.85). */
  notice?: StatNotice;
}

/**
 * How the townsfolk notice the player by a stat, his fame (schema 1.85): below `from` no one turns
 * to look at him as he walks by; at `full` and above everyone does; in between, a share that grows
 * with the stat. Only while every condition in `when` holds (a disguise, an act where nobody knows
 * him); otherwise no one does. A game with no stat that has `notice` has everyone look.
 */
export interface StatNotice {
  from: number;
  full: number;
  when?: readonly Condition[];
}

export interface StoredStat extends StatBase {
  /** Its value in a new game. */
  start: number;
  sumOf?: undefined;
  /**
   * Adds, for each item the player carries now, that item's number (schema 1.93), e.g. a weight
   * that goes up with what he has in his bag: `{ pumpkin: 4, 'milk-bottle': 2 }`. Only the stat's
   * own value is saved and changed by effects; what is carried is added whenever it is read.
   */
  plusCarried?: Readonly<Record<string, number>>;
}

export interface ComputedStat extends StatBase {
  start?: undefined;
  plusCarried?: undefined;
  /** The stats it adds up, now: never itself, directly or through another. */
  sumOf: readonly StatId[];
}

/** Another stat's value plus an offset: `{ stat: 'dog', plus: 1 }` is one more than the dog's (schema 1.21). */
export interface StatOffset {
  stat: StatId;
  plus?: number;
}

/**
 * A computed `changeStat.by` amount (progress spec, "Career stats", schema 1.54, #539):
 * `stat × (times ?? 1) + (plus ?? 0)`, capped at `max` when given. A `sumOf` stat may be the source.
 */
export interface ComputedStatAmount {
  stat: StatId;
  times?: number;
  plus?: number;
  max?: number;
}

/** How a `highest` condition breaks ties among equal top stats (schema 1.54, #540). */
export const HIGHEST_TIES = ["first", "recent"] as const;
export type HighestTie = (typeof HIGHEST_TIES)[number];

/** A part of the story (progress spec, "Acts"): it ends when all its top-level goals are reached. */
export interface Act {
  id: ActId;
  /** Shown over its goals. */
  name: string;
  /** Its goal tree, in the order the panel lists it. */
  goals: Goal[];
  /**
   * The act that starts when this one ends: the first whose conditions all hold. The last
   * entry has none, so one always does. A final act leaves it out.
   */
  next?: { act: ActId; when?: Condition[] }[];
  /**
   * What a game started in this act begins with (schema 1.30): a stand-in for having played the
   * acts before it, met as a draft's start meets a cutscene's conditions. Only a new game started
   * in this act uses it (Annie's "Play from this act"); an act reached in play ignores it. No goal,
   * shown, act or world conditions.
   */
  startWith?: Condition[];
  /**
   * Where a game started in this act begins (schema 1.34): a room, at `at` or else the room's own
   * start. Only a new game started in this act uses it, when nothing else names a room; an act
   * reached in play ignores it.
   */
  start?: { room: RoomId; at?: FloorPoint };
  /**
   * What plays the moment the act begins (schema 1.35): reached in play, after the rest of the
   * effects that began it (the rest of the cutscene that reached the last goal of the act before);
   * in a new game started in this act, first, before the room's own onStart. Each line is held up
   * while it is said. As a goal's `onReach`: it may `goTo`, `goBack` or `converse`; no `pickUp`,
   * `talk` or `compose`.
   */
  onStart?: Effect[];
  /**
   * A look over the whole view while this act is played (schema 1.64): "glitter" (bright, with
   * sparkles drifting over the scene) or "sepia" (an old photograph). For an ending told some
   * time later. Left out, none.
   */
  filter?: ActFilter;
}

/** The looks an act may lay over the view (schema 1.64). */
export const ACT_FILTERS = ["glitter", "sepia"] as const;
export type ActFilter = (typeof ACT_FILTERS)[number];

/** Visual icon categories for objectives in the goals panel (presentation/ui/goalIcons.ts). */
export const GOAL_ICONS = [
  "flag",
  "star",
  "music",
  "guitar",
  "stage",
  "band",
  "map",
  "chat",
  "ask",
  "gear",
  "key",
  "clue",
  "online",
  "ticket",
  "heart",
] as const;
export type GoalIcon = (typeof GOAL_ICONS)[number];

/**
 * An objective (progress spec, "Goals as a tree"). A goal with `goals` is reached the moment
 * its last child is, hidden children included, or by a `reachGoal` of its own.
 */
export interface Goal {
  id: GoalId;
  /** Shown in the act's goal list. */
  name: string;
  /**
   * Optional short handwritten-style sub-note from Paws shown underneath the goal title in the
   * Objectives panel (e.g. "get someone into the band?").
   */
  note?: string;
  /**
   * Optional visual icon category shown beside the goal in the objectives panel; when left out,
   * the UI picks one from the goal's id and name.
   */
  icon?: GoalIcon;
  /**
   * What the goal is about, in a sentence or two (schema 1.88, progress spec, "What a goal is
   * about"): shown when the player points at the goal in the panel, or clicks or taps it. Never the
   * solution: hints come from its `hints`.
   */
  description?: string;
  /** Its children, at any depth; the panel is laid out for 3 levels. */
  goals?: Goal[];
  /** Not shown, nor its children, until an `addGoal` or `reachGoal` adds it. */
  hidden?: boolean;
  /** Goals of the same act it opens once reached: each is added, as an `addGoal` would. */
  opens?: GoalId[];
  /**
   * What reaching the goal does, written once on the goal (progress spec, "What reaching a goal
   * does"): however it is reached (an interaction, an item, a trigger in a conversation or by its
   * item, a conversation's goal, a cutscene, or its last child reached), the effects of the first
   * reaction whose conditions hold run right after the effect that reached it, before the rest of
   * that effect's list, each line held up while it is said. The reaction is chosen as the goal is
   * reached, before a next act starts. It may `goTo` or `goBack`, which ends a conversation; no
   * `pickUp`, `talk` or `compose`.
   */
  onReach?: Reaction[];
  /**
   * How the player asks characters about it while it is shown and not reached (schema 1.31,
   * docs/CONVERSATIONS.md): left out, the name as a question ("How do I convince Russell Caw?");
   * a string, those words; `false`, never
   * (a parent goal, or one nobody could help with).
   */
  ask?: string | false;
  /**
   * Hint ladder for this goal (dialogue spec, "Hints", schema 1.55, #553): steps unlocked after
   * story steps since the goal appeared or repeated asks to hint-givers.
   */
  hints?: HintStep[];
}

/** When a hint step unlocks: story steps since shown and/or asks to any hint-giver (#553). */
export interface HintAfter {
  /** Story steps (actions taken) since the goal or deal appeared (#538, #553). */
  steps?: number;
  /** Number of asks about the goal/deal put to any hint-giver (#553). */
  asks?: number;
}

/** One step in a goal's or deal's hint ladder (dialogue spec, "Hints", schema 1.55, #553). */
export interface HintStep {
  after: HintAfter;
  text: string;
}

/**
 * The player's words asking a character about an open goal: its `ask`, else its name as a question
 * ("Convince Russell Caw" -> "How do I convince Russell Caw?"; play-test 2026-12-10: "Ask about:
 * <goal>" didn't sound like anyone talking).
 */
export function goalAsk(goal: Goal): string {
  if (typeof goal.ask === "string") return goal.ask;
  let name = goal.name.trim().replace(/[.!?]+$/, "");
  if (/^[A-Z][a-z]/.test(name)) name = name[0]!.toLowerCase() + name.slice(1);
  return `How do I ${name}?`;
}

/**
 * Whether the goal's children are one question put to several characters (all with the same `ask`,
 * in words): any of them will do, so the player is shown the goal itself and not one line each.
 */
export function asksOneQuestion(goal: Goal): boolean {
  const [first, ...rest] = goal.goals ?? [];
  return first !== undefined && rest.length > 0 && typeof first.ask === 'string' && rest.every((child) => child.ask === first.ask);
}

/** A goal in its act's tree, with the goals above it, top first. */
export interface PlacedGoal {
  goal: Goal;
  above: readonly Goal[];
}

/** The act's goals and all their children, depth first, in data order. */
export function goalTree(act: Act): PlacedGoal[] {
  const walk = (goals: readonly Goal[], above: readonly Goal[]): PlacedGoal[] =>
    goals.flatMap((goal) => [
      { goal, above },
      ...walk(goal.goals ?? [], [...above, goal]),
    ]);
  return walk(act.goals, []);
}

/**
 * The acts before `act` on its path (schema 1.35): the way from the first act to it by `next`, the
 * shortest, an earlier listed `next` first on a tie. Empty for the first act, and for an act no
 * `next` leads to.
 */
export function actsBefore(content: Pick<Content, "acts">, act: string): Act[] {
  const first = content.acts[0];
  if (!first || first.id === act) return [];
  const from = new Map<string, Act>();
  const queue: Act[] = [first];
  const seen = new Set([first.id]);
  while (queue.length > 0) {
    const at = queue.shift()!;
    for (const { act: id } of at.next ?? []) {
      const next = content.acts.find((a) => a.id === id);
      if (!next || seen.has(id)) continue;
      seen.add(id);
      from.set(id, at);
      if (id === act) {
        const path: Act[] = [];
        for (let back = from.get(id); back; back = from.get(back.id))
          path.unshift(back);
        return path;
      }
      queue.push(next);
    }
  }
  return [];
}

/**
 * Every goal of the acts before `act` on its path (actsBefore), nested ones too: what a game
 * started in `act` has reached already (progress spec, "Goals of finished acts").
 */
export function goalsBefore(
  content: Pick<Content, "acts">,
  act: string,
): string[] {
  return actsBefore(content, act).flatMap((a) =>
    goalTree(a).map(({ goal }) => goal.id),
  );
}

/** The acts that are over: those the current act can be reached from by `next`, and not the other way. */
export function actsOver(
  content: Pick<Content, "acts">,
  current: string,
): Set<string> {
  const after = (from: string): Set<string> => {
    const seen = new Set<string>();
    const queue = [from];
    while (queue.length > 0) {
      const id = queue.shift();
      const act = content.acts.find((a) => a.id === id);
      for (const { act: next } of act?.next ?? []) {
        if (!seen.has(next)) {
          seen.add(next);
          queue.push(next);
        }
      }
    }
    return seen;
  };
  const ahead = after(current);
  return new Set(
    content.acts
      .filter(
        (a) => a.id !== current && !ahead.has(a.id) && after(a.id).has(current),
      )
      .map((a) => a.id),
  );
}

/** Effects that run when something happens, if every condition in `when` holds. */
export interface Reaction {
  when?: Condition[];
  effects: Effect[];
}

export interface World {
  id: WorldId;
  /** Accessible name, shown on the world switcher. */
  name: string;
  /** The room the player arrives in the first time they enter the world. */
  start: RoomId;
  /** Optional map/home-screen room opened by the Phone/Map shortcut while in this world (e.g. `phone-map` in Online). */
  map?: RoomId;
  /** Why the world can't be entered yet; an unlocked world leaves it out. */
  locked?: string;
  /** With `locked`, the world opens once all of these hold; without them a locked world stays locked. */
  unlockWhen?: Condition[];
  /**
   * Pressing the world's button in the world switcher (schema 1.63): the first reaction whose
   * conditions hold runs instead of going in, as a hotspot's interaction would (a line the player
   * says first, a flag that lets the next press in). With none holding, the button goes in.
   */
  press?: Reaction[];
}

/**
 * The map/home-screen room for a world (e.g. `phone-map` in Online): returns explicit `world.map`
 * when present, or falls back to `world.start` when a non-street world starts on `phone-map` so
 * live Annie exports work before Annie's world schema carries `map`.
 */
export function worldMapOf(content: Content, world: World): RoomId | undefined {
  if (world.map !== undefined) return world.map;
  if (world.id !== 'street' && world.start === 'phone-map' && Object.hasOwn(content.rooms, 'phone-map')) {
    return world.start;
  }
  return undefined;
}

/** A reusable thing a room can place (content/characters.json, content/objects.json). */
export interface Entity {
  /** Accessible name. */
  name: string;
  /** E.g. `character/bartender`. */
  model: ModelId;
}

export interface Character extends Entity {
  id: CharacterId;
  /**
   * What the player calls the character until its name is said in a line they hear (scenes spec,
   * "Strangers until they say their name", schema 1.65), e.g. "Glamorous crow". Without it the
   * player knows the name from the start (domain/names.ts).
   */
  stranger?: string;
  /**
   * What the player is trying to do, as the character is told it in a conversation (dialogue
   * spec, "Objectives and triggers"), e.g. "get a slot to play on your stage". For the backend.
   */
  playerObjective?: string;
  /**
   * The character's improv instructions by situation: each is told to the character while all its
   * conditions hold, so the conversation changes as the story does. For the backend.
   */
  briefs?: Brief[];
  /** What the character may set off in a conversation, once each. */
  triggers?: Trigger[];
  /**
   * The character's deals (dialogue spec, "Deals", schema 1.47): what it asks, what it gives and
   * what it needs first. Deal state is derived from the game and the goal it reaches.
   */
  deals?: Deal[];
  /** The knowledge items the character can give, besides the common ones (docs/CONVERSATIONS.md, "The NPC model"). */
  knows?: KnowledgeId[];
  /** Common knowledge items the character can't give, e.g. a dog who knows nothing of Punland. */
  doesNotKnow?: KnowledgeId[];
  /** The instruments the character can play in the band, each listed once. */
  plays?: Plays[];
  /** A band member's terms: while in the band, once these stop holding they leave it (progress spec, "Watches"). */
  stays?: Condition[];
  /** What happens when they leave over their terms, after anything playing ends. */
  onQuit?: Effect[];
  /** Light personality read by the week director (schema 1.49, #571, #572). */
  personality?: CharacterPersonality;
  /** Whether this character gives hints from open goals' and deals' hint ladders (schema 1.55, #553). */
  givesHints?: true;
  /**
   * `false`: talking with this character keeps the room's own view, with no close-up (schema 1.75):
   * a companion who goes everywhere with the player and talks often, where a close-up each time
   * breaks the flow (owner 2026-12-12, Starchy and Husk in Act 3). The two still turn to each other.
   */
  closeUp?: false;
  /**
   * How the character is referred to (schema 1.87): `he`, `she` or `they`. Every other
   * character's chat is told it whenever it mentions them, so nobody guesses their gender
   * (owner 2026-12-13: a chat called Nina the bartender "he"). For the backend.
   */
  pronouns?: Pronouns;
}

/** A character's pronouns (schema 1.87): he/him, she/her or they/them. */
export const PRONOUNS = ["he", "she", "they"] as const;
export type Pronouns = (typeof PRONOUNS)[number];

/** Light personality for a band musician read by the week director (schema 1.49, #571, #572). */
export interface CharacterPersonality {
  /** 1–3 qualities they care about (e.g. "being on stage", "money", "looking good"). */
  caresAbout?: string[];
  /** Characters they dislike sharing a band with. */
  dislikes?: CharacterId[];
  /** Optional conditions that keep the member happy; when unmet they are unhappy. */
  happyWhen?: Condition[];
  /** Optional in-week grumble lines when unhappy (no digits). */
  grumbles?: string[];
}

/**
 * Something that happens by itself (progress spec, "Watches"): once its conditions come to hold
 * after a change, its effects run, after anything playing ends; once a game unless `repeat`.
 */
export interface Watch {
  id: string;
  when: Condition[];
  effects: Effect[];
  repeat?: boolean;
}

/** An improv instruction a character is given while every condition in `when` holds. */
export interface Brief {
  when?: Condition[];
  text: string;
}

/**
 * A game-wide fact of the world told to every character while every condition in `when` holds
 * (content/says.json, dialogue spec "The game in words", schema 1.44): `when` may read hidden
 * stats; `text` should hold no numbers.
 */
export interface Says {
  when?: Condition[];
  text: string;
}

/** The conditions an entry waits on; the entry applies while they all hold. */
export type Conditions = readonly Condition[];

/**
 * What a character sheet's parts wait on (dialogue spec, "The game says what applies"), without
 * their words, which only the backend uses. An entry that waits on nothing always applies and is
 * left out, but for a trigger or a `notYet`.
 */
export interface SheetParts {
  situation: readonly Conditions[];
  knows: readonly Conditions[];
  mustNotReveal: readonly Conditions[];
  /** With an entry's `unless_carrying` as one more condition. */
  mustSay: readonly Conditions[];
  briefs: readonly Conditions[];
  goals: readonly Conditions[];
  triggers: readonly { id: string; when: Conditions; notYet: readonly Conditions[] }[];
  /** `acts`: when set, common knowledge applies only in those acts; the character's own always does. */
  knowledge: readonly { id: string; own: boolean; acts?: readonly string[] }[];
}

/**
 * Something a character sets off in a conversation when it judges `condition` met (dialogue
 * spec, "Objectives and triggers"): the backend offers the model the triggers whose `when` holds,
 * and the rules check a fired one again before its reactions run. Each fires once a game.
 */
export interface Trigger {
  /** Unique among the character's triggers. */
  id: string;
  /** In plain words, what the character judges in the conversation, e.g. "the cat has shown you his guitar and it is broken". */
  condition: string;
  /** The engine's own conditions: the trigger is offered, and may fire, only while they all hold. */
  when?: Condition[];
  /**
   * While `when` doesn't hold, the first entry whose own `when` holds is told to the character so
   * it refuses in character and never promises what the game won't do (dialogue spec, "Objectives
   * and triggers", schema 1.46). For the backend.
   */
  notYet?: Brief[];
  /**
   * When it fires, the effects of the first reaction whose conditions hold run. No `goTo`,
   * `goBack`, `pickUp` or `talk`.
   */
  onFire: Reaction[];
  /** What the character says as it fires, in its own words in a conversation, as written when it fires without one. */
  line?: string;
  /**
   * The way forward without the AI: using this item on the character fires the trigger too, the
   * character saying `line`, when none of its hotspot's own interactions takes the item.
   */
  useItem?: ItemId;
  /**
   * The player's offline offer text for this trigger (schema 1.90): shown as an option in the
   * dialogue panel when the AI cannot answer, or populated automatically on synthesized
   * `answer-<knowledge>` / `refer-<knowledge>` triggers.
   */
  ask?: string;
}

/** How a fired trigger is kept in `GameState.fired`: `<character>/<trigger>`. */
export function firedKey(character: string, trigger: string): string {
  return `${character}/${trigger}`;
}

/** Who decides whether a deal is fulfilled: engine (showing/facts) or model (persuasion/trust). */
export const DEAL_JUDGES = ["engine", "model"] as const;
export type DealJudge = (typeof DEAL_JUDGES)[number];

/** Placeholder instrument token in a `choose: { from: 'plays' }` deal's `join` effect (schema 1.47). */
export const CHOICE_TOKEN = "$choice" as const;

export interface DealReveal {
  when?: Condition[];
  effects: Effect[];
  /** Optional line the character says when revealed without the AI; falls back to `deal.asks`. */
  line?: string;
}

export interface DealGives {
  effects: Effect[];
  line: string;
}

export interface DealChoose {
  from: "plays";
}

/**
 * One authored NPC deal (dialogue spec, "Deals", schema 1.47): the single source of truth for its
 * state, offered tools, offline faces and settledness.
 */
export interface Deal {
  /** Unique among the character's deals and triggers. */
  id: string;
  /** The goal it gives: deal state follows goal state. */
  reaches?: GoalId;
  /** What the character wants, in qualities — never an item name from `show`/`requires` or a number. */
  asks: string;
  /** Stating the deal (e.g. adding hidden goals); omitted = no reveal step. */
  reveal?: DealReveal;
  /** Engine truth for "ready". */
  requires?: Condition[];
  /** Why not ready yet, in qualities — never an item name from `show`/`requires` or a number. */
  notYet?: Brief[];
  /** `'model'` only for persuasion/trust; `'engine'` for showing or facts. */
  judge: DealJudge;
  /** Items that complete an engine-judged deal (Show in chat / offline Show / use item in room). */
  show?: ItemId[];
  /** Offline player line for a `judge: 'model'` deal. */
  say?: string;
  /** Effects run when given, and the authored line. */
  gives: DealGives;
  /** What the character remembers afterwards, shown in "Already settled". */
  done?: string;
  /** The deal exists only while these hold (e.g. act). */
  when?: Condition[];
  /** Lets the player choose an instrument from the character's `plays` (`as: '$choice'` in `gives.effects`). */
  choose?: DealChoose;
  /** Repeatable deal: after giving, does not move to `done` (once by default). */
  repeat?: true;
  /** Hint ladder for this deal (dialogue spec, "Hints", schema 1.55, #553). */
  hints?: HintStep[];
}

/** A reusable prop, e.g. the Song Master's flyer. */
export interface Prop extends Entity {
  id: ObjectId;
}

export interface Item {
  /** Accessible name, shown on hover. */
  name: string;
  /** What the cat says on using the item on a hotspot that doesn't accept it. */
  noUse: string;
  /**
   * Its 3D object model in the model registry, e.g. `object/flyer` (schema 1.32): when left out,
   * the inventory tries `object/<id>` and falls back to `public/items/<id>.svg`.
   */
  model?: ModelId;
  /**
   * The item is an instant photo (schema 1.98): the picture on it, a `.webp` under pictures/, e.g.
   * pictures/detectives-office/paw-print.webp. When it goes into the bag the print is shown over
   * the game, developing, and the bag shows it, and its inspector, in place of a 3D model.
   */
  photo?: string;
  /** What using other items on this one does. */
  uses?: ItemUse[];
  /**
   * Using the item on its own (inventory spec, "Using the map"): the effects of the first reaction
   * whose conditions hold run. Only `goTo` and `goBack` of the hotspot-only effects. With none, the
   * item is selected instead.
   */
  onUse?: Reaction[];
}

/**
 * Using `item` on the item that has this use, or that item on `item`: the effects run if every
 * condition in `when` holds. No `goTo`, `goBack`, `pickUp` or `talk`: those go only in a hotspot's interactions.
 */
export interface ItemUse {
  item: ItemId;
  when?: Condition[];
  effects: Effect[];
}

export const VERBS = [
  "look",
  "use",
  "talk",
  "pickup",
  "go",
  "sit",
  "write",
] as const;

/** A verb an interaction answers to; `use` with an `item` is "use X on Y". */
export type Verb = (typeof VERBS)[number];

/** What a hotspot does for one verb: if every condition in `when` holds, its effects run in order. */
/**
 * The clips an interaction may have the player play as it runs (schema 1.41), in place of the one
 * the engine picks (`look` for a look; for a pickup or a use, `pickup`, `reach_mid` or
 * `reach_high` by how high the hotspot is): a knock on a door, a hand-over, a point.
 */
export const INTERACT_CLIPS = [
  "knock",
  "open_door",
  "give",
  "take",
  "reach_high",
  "reach_mid",
  "pickup",
  "use",
  "point",
  "look",
] as const;
export type InteractClip = (typeof INTERACT_CLIPS)[number];

export interface Interaction {
  verb: Verb;
  /** The item used on the hotspot; only with the `use` verb. */
  item?: ItemId;
  when?: Condition[];
  effects: Effect[];
  /** The clip the player plays once as it runs (schema 1.41), in place of the one the engine picks. */
  clip?: InteractClip;
}

/** A flag's value in `GameState.flags`. */
export type FlagValue = boolean | number | string;

/** What an `ago` condition measures time since (schema 1.49, #538). */
export type AgoTarget =
  | { flag: string }
  | { talked: CharacterId }
  | { shown: GoalId };

/** Something about the game that holds or not. */
export type Condition =
  /** The item is in the inventory. */
  | { has: ItemId }
  /** The item was picked up at some point, even if it has gone since. */
  | { pickedUp: ItemId }
  /** The player wears the item (a `wear` effect put it on, schema 1.36): a disguise others react to. */
  | { wearing: ItemId }
  /** The dream has this material (worlds spec, "Things cross worlds"). */
  | { gathered: string }
  /** The flag is `is`, true when left out. */
  | { flag: string; is?: FlagValue }
  /** The stat is at least `atLeast`: a number, or another stat plus an offset (schema 1.21). */
  | { stat: StatId; atLeast: number | StatOffset }
  /**
   * The stat is at least each other stat of `among` (schema 1.22). On a tie, with `tie: 'first'`
   * (default) the one listed first in `among` wins; with `tie: 'recent'` (schema 1.54, #540) the
   * one raised most recently wins (or the first listed if none was ever raised).
   */
  | { highest: StatId; among: readonly StatId[]; tie?: HighestTie }
  /** The act is being played. */
  | { act: ActId }
  /** The goal of the current act is reached. */
  | { goal: GoalId }
  /** The goal of the current act is reached, or it and every goal above it is not hidden or was added. */
  | { shown: GoalId }
  /** The player has been in the room. */
  | { visited: RoomId }
  /** The player is in a room of the world. */
  | { world: WorldId }
  /** The knowledge item is known: a character gave it. */
  | { known: KnowledgeId }
  /** The player has talked with the character (a conversation, a cutscene's chat, a trigger fired by them, schema 1.43). */
  | { talked: CharacterId }
  /**
   * The player knows the character's name (schema 1.70): it has no `stranger` description, or a
   * line he heard said it. A name is a fact he obtains, as a `known` one is.
   */
  | { named: CharacterId }
  /** The character is in the band. */
  | { inBand: CharacterId }
  /** Someone in the band plays the instrument, at `skill` or better when given. */
  | { bandHas: InstrumentId; skill?: number }
  /** The band has at least `atLeast` and at most `atMost` members, the protagonist not counted; one or both given. */
  | { bandSize: { atLeast?: number; atMost?: number } }
  /** The player has named the band (schema 1.50, #602). */
  | { bandNamed: true }
  /** At least `atLeast` and/or at most `atMost` songs have been written (schema 1.50, #602). */
  | { songs: { atLeast?: number; atMost?: number } }
  /** The ranking's entry is placed `atMost` or better: 1 is the top. */
  | { rank: RankingId; entry: string; atMost: number }
  /**
   * That event (`flag` set, `talked` to character, or `shown` goal) happened at least `steps` ago,
   * counted in story steps (actions), or on `of` (a counter stat, `"week"`, or `"day"`, schema 1.49 / 1.51, #538, #604).
   */
  | { ago: AgoTarget; steps: number; of?: StatId | "week" | "day" }
  /** The current week is at least `atLeast` and/or at most `atMost` (schema 1.49, #570). */
  | { week: { atLeast?: number; atMost?: number } }
  /** The cumulative day counter is at least `atLeast` and/or at most `atMost` (schema 1.51, #604). */
  | { day: { atLeast?: number; atMost?: number } }
  /** True when the week's actions/days are used up and the show is due, until the show closes the week (schema 1.51, #604). */
  | { showNight: true }
  /** True while a day end is pending (the day's action has been taken; schema 1.51, #604). */
  | { dayOver: true }
  /**
   * The player has just run (a double click, or Shift with the arrow keys) in this room, more than a
   * step or two, to wherever (schema 1.105): true only as the run ends, so only a watch may have it.
   */
  | { ran: RoomId }
  /** At least one of the conditions holds (OR, schema 1.43). */
  | { any: readonly Condition[] }
  | { not: Condition };

/** The buttons an `announce` can call out besides the worlds' (a world's id calls out its button). */
export const ANNOUNCE_BUTTONS = ["bag", "goals"] as const;
export type AnnounceTarget = (typeof ANNOUNCE_BUTTONS)[number] | WorldId;

/** One thing an interaction does. */
export type Effect =
  /**
   * The player says the line, or the character `by`. `to` (schema 1.89): the character the player
   * says it to; when a conversation with that character starts right after, the line is the
   * player's first in it and the character answers it (the beet cop's "Hi, I'm ..., and I want to
   * be a star!").
   */
  | { say: string; by?: CharacterId; to?: CharacterId; gesture?: Gesture; mood?: Mood }
  /**
   * Into another room of the same world: at `at`, or that room's `start`. `via` (schema 1.40): a
   * door hotspot of the room arrived in, which the player comes in through, from behind it to `at`
   * (its `walkTo` when no `at`). Gone out by a door hotspot's own interaction, the player opens it
   * and walks through it first.
   */
  | { goTo: RoomId; at?: FloorPoint; via?: HotspotId }
  /** Back to the room, and the spot, the player last left by a `goTo` or `goBack`. */
  | { goBack: true }
  /**
   * The effects after this one run once `ms` have passed; until then the player has no control
   * (a cutscene's beat, CANON "Systems: Cutscenes").
   */
  | { wait: number; beat?: true }
  /** The item goes into the inventory, and counts as picked up for good. */
  | { pickUp: ItemId }
  /** The item goes into the inventory. */
  | { give: ItemId }
  /** The item goes out of the inventory, and comes off if the player wore it. */
  | { take: ItemId }
  /**
   * The player puts on the item, which they must carry (schema 1.36): their model's `worn_<item>`
   * nodes are drawn from now on, and `wearing` holds, until a `takeOff`, or the item leaving the
   * inventory. Nothing happens if they don't carry it.
   */
  | { wear: ItemId }
  /** The player takes off the item they wear; nothing happens if they don't wear it. */
  | { takeOff: ItemId }
  /** The dream gets this material. */
  | { gather: string }
  | { set: string; to: FlagValue }
  /** A conversation with the character: the dialogue panel takes over. */
  | { talk: CharacterId }
  /** A cutscene's lines from here on go between the player and the character, in the conversation panel, close up. */
  | { chat: CharacterId }
  /**
   * The conversation plays, from its entry or the node `at`, as `play` says (else as it says
   * itself: in the conversation panel with its character by default); the effects after this one
   * wait until it ends. A node's own `play` changes the mode from that node on. With `stay`
   * (schema 1.84) the character ends an improvised conversation, not the player: no Leave and no
   * option that leaves, until the character sets off one of its triggers or the talk is over.
   */
  | { converse: ConversationId; at?: string; play?: PlayMode; stay?: true }
  /** The question is open from now on, until it is answered or closed (docs/CONVERSATIONS.md). */
  | { ask: QuestionId }
  /** The knowledge item is known: the questions it answers close, and its effects run now. */
  | { learn: KnowledgeId }
  /**
   * The ranking's chart opens (progress spec, "Ranking boards", schema 1.26): its top `size` places
   * (10 when left out) by name, the player's highlighted. The effects after it wait until it closes.
   * Content writes only `showRanking`; a board hotspot's look gives its `size`.
   */
  | { showRanking: RankingId; size?: number }
  /** Opens Billy Gruff's chewed magazine clipping checklist; effects after it wait until it closes. */
  | { showArticle: true }
  /** Opens the Gutter Lane complaints corkboard lyric-arranger; effects after it wait until it closes or is solved. */
  | { arrangeComplaints: true }
  /** Opens the map-view lookout minigame for Baa-nksy (schema 1.113); effects after it wait until it resolves or is cancelled. */
  | { lookout: true }
  /** Adds `by` (a fixed number, or a computed amount from another stat, schema 1.54) to the stat; may be negative. */
  | { changeStat: StatId; by: number | ComputedStatAmount }
  /**
   * The character joins the band playing `as`, an instrument they play (or `$choice` inside a
   * `choose: { from: 'plays' }` deal's `gives.effects`, schema 1.47), and what it raises is added
   * to the stats; one in the band already changes instrument.
   */
  | { join: CharacterId; as: InstrumentId | typeof CHOICE_TOKEN }
  /** The character leaves the band, and what they raised is taken back. */
  | { leave: CharacterId }
  /**
   * The goal is reached, if it is the current act's, and added first if it was hidden. A parent
   * whose children are now all reached is reached too, and so on up. Reaching the act's last
   * top-level goal ends the act and starts the next at once, so effects after this one run in the
   * new act.
   */
  | { reachGoal: GoalId }
  /** The hidden goal of the current act is shown, with the hidden goals above it. */
  | { addGoal: GoalId }
  /**
   * A character or object a hotspot of the current room places, or the player ("player"), moves
   * to `to`, put at `from` first when given. The effects after it run once it gets there.
   * Points are scene points: a placed entity's may be off-screen, to come into or leave the frame;
   * the player's are on the floor. Where an entity ends up is kept, and saved. `run` (the player,
   * schema 1.63; a character too, schema 1.86): they run there, as a double click runs, in half the time.
   */
  | { move: string; to: FloorPoint; from?: FloorPoint; run?: true }
  /**
   * A character placed in the room walks in through the door hotspot `via` (schema 1.40): from
   * behind it, through it as it opens, to `to` (where it is placed when left out). It is present
   * from then for the rest of the visit, so long as its `presentWhen` holds.
   */
  | { enter: HotspotId; via: HotspotId; to?: FloorPoint }
  /**
   * A character placed in the room walks out through the door hotspot `via` (schema 1.40): to the
   * door's `walkTo`, then through it as it opens, and is away for the rest of the visit.
   */
  | { exit: HotspotId; via: HotspotId }
  /**
   * The player leaves the scene (`hide`) or comes back into it (`show`), at `at` when given: for a
   * cutscene, such as the cat stepping off a coach. A `hide` is followed by a `show` in the same
   * effects, so the player is never left out of the scene.
   */
  | { hide: "player" }
  | { show: "player"; at?: FloorPoint }
  /**
   * The camera moves in on a hotspot of the current room (a part of the scene, or a placed
   * character or object) or on the player ("player"), looking the way the room's camera does
   * (or round the player or a character who hides a thing), until a `zoomOut` or the room changes: for a cutscene's close look, such as the Wall of Fame,
   * or someone's song on a stage.
   */
  | { zoom: HotspotId | "player" }
  /**
   * A dolly zoom (the "Vertigo" or "Jaws" shot) on the face of the player ("player") or of what a
   * hotspot of the current room places: the camera starts close on the face with a wide lens, then
   * over `ms` (DOLLY_MS when not given) backs away while the lens narrows, so the face keeps its
   * size and the room behind it stretches. It is held until a `zoomOut` or the room changes, as a
   * `zoom` is: for a moment of realisation.
   */
  | { dollyZoom: HotspotId | "player"; ms?: number }
  /**
   * The camera pulls back from where it is to the scene's camera `cam_<pullBack>` (schema 1.77),
   * easing over `ms` (PULL_BACK_MS when not given), and is held there until a `zoomOut` or the room
   * changes: for a reveal, such as the band's stage turning out to be the end of a whole stadium.
   * The effects after it run at once; a `wait` holds the cutscene on the shot.
   */
  | { pullBack: string; ms?: number }
  /** The camera goes back to the room's own view (after a `zoom`, a `dollyZoom` or a `pullBack`). */
  | { zoomOut: true }
  /**
   * The chat closes (schema 1.91): the conversation with whoever the player is talking to ends and
   * the drawer goes, so what follows plays in the room, its lines over the speakers' heads (Gordon's
   * munchies, then his dash for the cheese). Nothing when no chat is up.
   */
  | { closeChat: true }
  /**
   * The view fades to `colour` (black when left out) and stays so (`out`), or fades back (`in`),
   * over `ms` (FADE_MS when left out); the effects after it run once it is done, so `fade out`,
   * `goTo`, `fade in` is a smooth room change. A view still faded when the cutscene ends fades back in.
   */
  | { fade: Fade; ms?: number; colour?: FadeColour }
  /**
   * A cloud of smoke and spray (schema 1.107) billows up over these hotspots of the room, one after
   * the other, and hides them within `ms` (SMOKE_MS when left out). The effects after it run once
   * they are hidden, so a change of what is there happens unseen; then the cloud clears by itself,
   * over SMOKE_CLEAR_MS. Baa-nksy turns his mural into Paws in one, and is gone as it clears.
   */
  | { smoke: HotspotId[]; ms?: number }
  /**
   * A short call-out on a button, which flashes: something new the player can do now, such as
   * "Now you can dream!" on the Dream world's button. `at` is the button: "bag" (the inventory),
   * "goals" (the goals panel's header) or a world's id (its button in the world switcher).
   */
  | { announce: string; at: AnnounceTarget }
  /**
   * A title card (schema 1.62): `caption` in large letters in the middle of the view, over a
   * `fade`, for `ms` (CAPTION_MS when left out); the effects after it run once it is gone. For a
   * jump in time, such as "Three months later.".
   */
  | { caption: string; ms?: number }
  /**
   * A photo (schema 1.106): the view flashes, and an instant print of everyone in the room, as they
   * stand at that moment, comes up and develops with `snap` written under it, for `ms` (PRINT_MS
   * when left out); the effects after it run once it is put away. Unlike an item's `photo` it
   * isn't kept: a band posing for the camera.
   */
  | { snap: string; ms?: number }
  /**
   * The player goes into the world `enterWorld` (schema 1.62), as its button in the world
   * switcher takes them: where they left it, or its start the first time. The room arrived in
   * plays its cutscene after the rest of these effects.
   */
  | { enterWorld: WorldId }
  /**
   * The player's face, or that of the character `by` (placed by a hotspot of the current room),
   * shows an expression (EXPRESSIONS) until another `expression` for them or the room changes:
   * `surprised` opens the eyes wide, shrinks the pupils, raises the brows and opens the mouth;
   * `neutral` is the model's own face.
   */
  | { expression: Expression; by?: CharacterId }
  /**
   * The character `by` (placed by a hotspot of the current room) turns to look at a floor point
   * (in the room's units), at the player ("player") or at the camera ("camera"): for a cutscene,
   * such as a crowd turning to the stage. A point or "camera" is where it looks while idle from
   * then on, as its placement's `faces` is, until another `face` for it or the room changes;
   * "player" turns it once, and it goes back to where it looks after.
   */
  | { face: FloorPoint | "player" | "camera"; by: CharacterId }
  /**
   * The player, or the character `by` (placed by a hotspot of the current room), holds the object
   * in front of them, ready to play, until a `putAway` or the room changes: the object's model goes
   * where its `anchor_grip` says, and a thing the holder carries that the object stands for (a
   * `carried_<name>` node, such as the cat's guitar on his back) is hidden while it is held.
   * Optional `state` picks the object's `state_<name>` variant (schema 1.56, #598).
   */
  | { hold: ObjectId; by?: CharacterId; state?: PropState }
  /** The player, or the character `by`, puts away what they hold. */
  | { putAway: true; by?: CharacterId }
  /**
   * The player writes a song (worlds spec, "A song from the dream"):
   * - Legacy (met-based): the characters and objects they came across turn up at `spots`, the
   *   strongest encounters first (talked to, held, seen), and they pick `compose` of them; with
   *   fewer than that met, `essentials` fill up, in order.
   * - Memories (`memories: true`, schema 1.48, #543, #544): the known memory knowledge items
   *   (`Knowledge.memory`) stand at `spots`. Clicking one makes the player reminisce; "Add to the
   *   song" adds it to the song. Once exactly 3 memories are added, the song is composed and
   *   scored (1–5) for coherence, and `score × factor` is added to `quality` unless the exact
   *   same three memories were used in an earlier song.
   * The effects after this one run once the song is composed, by the AI or, without it, by the
   * game. Only in a room's file, where a `wait` may go.
   */
  | {
      compose: number;
      essentials?: (CharacterId | ObjectId)[];
      spots: ComposeSpot[];
      memories?: true;
      quality?: StatId;
      /** What the player says if fewer than `compose` memories are known (`memories: true`). */
      needMore?: string;
      /** Effects that run only when a song is actually written (schema 1.50, #602). */
      onWritten?: Effect[];
    }
  /**
   * The player sings the song composed by a `compose`, two lines at a time, each held up while it
   * is said; in a game with no song composed (one saved before songs were), they say `sing` instead.
   * With `with` (schema 1.82) it is a duet: the player and that character (placed in the room)
   * take a line each in turn, the player first, both performing `sing` throughout.
   * With `along` (schema 1.92) that character sings along: placed in the room it performs `sing`,
   * and a part of the scene named after it (the stadium's crowd) sways and sings; either keeps on
   * after the lines until a `perform` of null for it or the room changes. With `chorus` only the
   * song's last verse is sung (`sing` when no song is composed), and with `along` too it is that
   * character's lines: the crowd sings it back while the player sings on.
   */
  | { sing: string; with?: CharacterId; along?: CharacterId; chorus?: true }
  /** A sound plays once, and the effects after it don't wait for it: a door, a cheer, a string snapping. */
  | { sound: SoundId }
  /**
   * The music changes to `music` (a `music/…` sound), fading over `ms` (MUSIC_FADE_MS when left
   * out), until the player leaves the room; null fades it out. Not looped when its file isn't.
   */
  | { music: SoundId | null; ms?: number }
  /**
   * The player, or the character `by` (placed by a hotspot of the current room), plays a gesture
   * once (GESTURES, schema 1.38) with the upper body, over whatever its legs do (standing, walking
   * or seated), then goes back to what it played: a nod, a shrug, a clap. A model without the clip
   * does nothing. The effects after it don't wait for it.
   */
  | { gesture: Gesture; by?: CharacterId }
  /**
   * The player, or the character `by`, performs (PERFORMANCES, schema 1.38): the loop plays
   * wherever it would stand idle or talk, holding what it holds (an instrument in its hands), until
   * a `perform` of null for it, a `move` of it, or the room changes. A model without the clip
   * stands idle.
   */
  | { perform: Performance | null; by?: CharacterId }
  /**
   * The player sits on a seat of the current room's scene (its `seat_<id>` node, schema 1.39),
   * from where they stand (an interaction's walk takes them to its hotspot first): they step to
   * the seat's front edge, turn their back to it, sit down (`sit_down`) and rest in `sit`, until
   * a `stand`, a walk, a `move` or `hide` of them, or a room change. Nothing happens on a seat a
   * character placed in the room sits on. With `by` (schema 1.76) a character placed in the room
   * sits there instead, from where it stands (a `move` or `enter` takes it to the seat's front
   * first): it steps onto the seat and sits down, until a `stand` or a `move` of it. Presentation,
   * like a gesture: not saved.
   */
  | { sit: SeatId; by?: CharacterId }
  /**
   * The player stands up from the seat they sit on (`stand_up`); nothing happens if they don't
   * sit. With `by` (schema 1.76), that character stands up from the seat a `sit` put it on.
   */
  | { stand: true; by?: CharacterId }
  /**
   * The player lies on a seat of the current room's scene (its `seat_<id>` node, schema 1.63), at
   * once, where they are drawn on it resting in `lie` (`sit` for a model without it): a bed for a
   * cutscene's start. While they lie, a click on the floor or on a hotspot not in `allow` keeps
   * them there and they say `stay` (nothing without it), and a hotspot in `allow` runs its
   * interaction where they lie, without walking to it. A `stand`, a `move` of them, or a room
   * change gets them up.
   */
  | { lie: SeatId; stay?: string; allow?: HotspotId[] }
  /**
   * Sets the state of the prop standing on the room scene's `place_<at>` node (schema 1.45, #581):
   * shows its `state_<propState>` variant. Presentation only; not saved.
   */
  | { propState: PropState; at: PlaceId }
  /**
   * Closes the current week right away (schema 1.49, #570): runs the week's results step
   * (content `onClose` reactions and week director), saves them, shows the week's news, and
   * advances to the next week.
   */
  | { closeWeek: true }
  /**
   * Opens the band-name prompt (schema 1.50, #602): effects after it wait until the player saves
   * a valid band name or cancels.
   */
  | { nameBand: true }
  /**
   * Opens the compact in-world musician recruitment card (schema 1.110) in Greenroom Park for `recruitCard`,
   * showing their 3D face portrait, instruments, qualitative requirement pills, and one-click
   * Recruit button when their join deal is ready.
   */
  | { recruitCard: CharacterId }
  /**
   * Begins day 1 (schema 1.51, #604): after the current reaction or conversation finishes (while
   * weeks are active and day is still 0), sets `day` to 1 without counting toward the week, and
   * plays the first sleep sequence (`weeks.day.startWith`, fade, sleep spot, morning).
   */
  | { startDay: true }
  /**
   * Ends the current day (schema 1.51, #604): after the current reaction or conversation finishes
   * (while weeks are active), increments `day`, counts one action toward the week when `weeks.unit`
   * is `"days"`, and plays the day-end sequence (`weeks.day`).
   */
  | { endDay: true }
  /**
   * Ends the eve before show night (schema 1.72): while the player plays `weeks.day.eve`, the day's
   * end waits; this lets it go on, after the current reaction or conversation finishes, with the
   * day-end sequence's `onEnd`, sleep and morning (no `endLine`, which the eve already said).
   * Anywhere else it does nothing.
   */
  | { sleep: true }
  /**
   * The string board (schema 1.66): the `connect` pins, each a photo, over the whole view, and
   * the player ties red string between two of them at a time. A pair that `links` names stays
   * tied; any other pair's string snaps and falls. Once every link is tied the board is solved,
   * and as it closes `onSolved` runs, then the effects after this one. Closed unsolved (Leave or
   * Escape), only the effects after this one run. No line says which pins go together.
   * With `check: "end"` (schema 1.69) no string snaps while the player ties them: each pin takes
   * one string (tying it again moves it), and only once there are as many strings as links are
   * they judged, all at once: every one a link, solved; otherwise every string snaps.
   *
   * With `cards` (schema 1.74) the board is a deduction: the cards are conclusions in words, which
   * the player works out, so they are never shown: the story tells them. Strings run from photo
   * to photo (tying a strung pair again unties it), tying the photos into groups, and every `links`
   * pair is a photo and the one card it proves; a card has two photos or more. Nothing snaps: once
   * every photo is strung the player asks for the `story`, which its teller tells from the groups,
   * by the AI or, without it, from its `right` or `wrong` lines. It is right when each group is
   * exactly one card's photos: then it is solved; told wrong, every string comes
   * off and the player starts again. A `middle` photo
   * hangs in the middle of the board with no string.
   *
   * With `look: "cables"` (schema 1.78) the board is a patch bay, not photos: the pins with a
   * `socket` shape are sockets on the amps along the bottom, marked only with that shape, and the
   * rest are leads hanging from a rail, each a cable ending in a plug with its name on tape. The
   * player plugs a lead into a socket; the rules are the same (a lead to a lead never ties).
   * No pin needs a picture there, and none on any other board may have a `socket`.
   *
   * With `shuffle` the sockets' shapes are shuffled for each game (domain/sockets.ts): the links
   * stay pin to pin, so a lead's socket shows a different shape every playthrough, and
   * `{socket:<pin id>}` in a line (the manual's chart) reads as the shape it shows this game.
   *
   * `onWrong` (schema 1.78) is the player's line each time strings snap, said on the board:
   * With `check: "end"` a patch bay is judged once every lead is in (schema 1.79), however many
   * links it has, so one that can't be solved (no manual) still waits for all of them. A lead's
   * `cable` is its colour, and `chart` (schema 1.79) pins the hook-up chart beside the sockets: a
   * sheet of paper with, for each link, its lead's colour in its socket's shape as shown this game.
   *
   * "Ouch! That wasn't it. I'll try again." `onRight`, the line as a right pair is tied ("That's
   * it!"). Neither on a deduction board, where nothing is judged as it is tied.
   */
  | {
      connect: StringPin[];
      links: [string, string][];
      onSolved?: Effect[];
      check?: "end";
      cards?: StringCard[];
      story?: BoardStory;
      middle?: BoardMiddle;
      look?: "cables";
      shuffle?: true;
      onWrong?: string;
      onRight?: string;
      chart?: true;
    }
  /**
   * A question put to the player (schema 1.73), such as "Should we do a photo shoot?": `prompt`
   * over the view with a button for each option whose `when` holds as it opens. The player picks
   * one (Escape picks the last, so put "Not now" last); its effects run, then the effects after
   * this one. With no option that holds, nothing opens and the rest runs at once.
   * Written with one option only, it is no question: the cat says `prompt`, with no card, and the
   * line stays up until a click anywhere picks the option (climbing out of the cheese sack).
   */
  | { prompt: string; options: PromptOption[] };

/** One answer to a `prompt` (schema 1.73): its button's text, when it is offered, and what it does. */
export interface PromptOption {
  text: string;
  when?: Condition[];
  effects: Effect[];
}

/** A pin on a `connect` string board (schema 1.66): its id, its name (the photo's label) and its photo. */
export interface StringPin {
  id: string;
  /** What the photo shows, under it and for a screen reader: "A carton of Beet It!". */
  name: string;
  /**
   * The photo's path under public/, a `.webp` under pictures/ (assets/pictures.ts). Every pin on a
   * board of photos has one; on a `look: "cables"` board (schema 1.78) none needs one.
   */
  picture?: string;
  /** On a `look: "cables"` board (schema 1.78): this pin is a socket, marked with this shape. */
  socket?: SocketShape;
  /** On a `look: "cables"` board (schema 1.79): this lead's cable colour. */
  cable?: CableColour;
  /**
   * What is said about the photo each time the player picks it up (schema 1.80): by the board's
   * story teller, else the player. A plain description, "A broken glass on the floor."
   */
  says?: string;
  /**
   * On a deduction board (schema 1.95): the pin is up only while these hold, as the board opens.
   * Otherwise it is missing: an empty slot with `missing` pencilled in it, no string runs to it,
   * and the story can't be told until it is found, so putting the case on the board shows the
   * player what to hunt for (Alex 2026-12-16).
   */
  when?: Condition[];
  /** What is pencilled in the empty slot while the pin is missing (schema 1.95): "Whose paw?". */
  missing?: string;
  /** The goal the board adds while the pin is missing (schema 1.95): the hunt for it. */
  hunt?: GoalId;
}

/** The colours a patch bay's lead may be (schema 1.79), each a palette colour (theme.ts). */
/**
 * A room's `lighting` (schema 1.83): the mood its scene is lit in. Left out, the renderer picks one
 * for the room (the street's indie dusk for a room it doesn't know); the online world is always `screen`.
 */
export const LIGHTINGS = ["street", "pub", "bright-interior", "noir", "dream", "screen", "party"] as const;
export type Lighting = (typeof LIGHTINGS)[number];

export const CABLE_COLOURS = ["red", "yellow", "green", "violet", "amber", "grey"] as const;
export type CableColour = (typeof CABLE_COLOURS)[number];

/** The shapes a socket on a `look: "cables"` board may be marked with (schema 1.78). */
export const SOCKET_SHAPES = ["triangle", "square", "circle", "star", "diamond", "hexagon"] as const;
export type SocketShape = (typeof SOCKET_SHAPES)[number];

/** A conclusion card on a `connect` board with `cards` (schema 1.74): its id and its words. */
export interface StringCard {
  id: string;
  /** The conclusion, as the board shows it: "Bark has him locked up somewhere." */
  text: string;
  /**
   * What the board's teller says as the player ties two photos that prove this card (schema 1.81),
   * once none of the card's photos is missing, so a right pair gets an answer before the whole
   * story is told: "Glass and juice. No blood, then."
   */
  says?: string;
}

/**
 * A deduction board's photo in the middle (schema 1.74), such as the suspect's: no string runs to
 * or from it, and the photos sit either side of it.
 */
export interface BoardMiddle {
  /** What the photo shows, under it and for a screen reader: "Bark Anthony". */
  name: string;
  /** The photo's path under public/, a `.webp` under pictures/ (assets/pictures.ts). */
  picture: string;
}

/**
 * Who tells a deduction board's story once every photo is strung (schema 1.74), and what they say
 * when the AI can't: `right` when every string is a link, `wrong` otherwise (which must not give
 * the answer away).
 */
export interface BoardStory {
  by: CharacterId;
  right: string[];
  wrong: string[];
}

/**
 * A seat of a room's scene model: the `<id>` of its `seat_<id>` node (asset contract), an empty at
 * the front-centre edge of the seat's surface, at seat height, +Z the way a sitter faces.
 */
export type SeatId = string;

/**
 * A place of a room's scene model where a prop can stand (schema 1.45, #581): the `<id>` of its
 * `place_<id>` empty node (asset contract), at the resting surface of a table, counter or shelf.
 */
export type PlaceId = string;

/**
 * A state variant of an object model (schema 1.45, #581): the `<name>` of its `state_<name>` child
 * node (e.g. `full`, `half`, `empty`). Exactly one is shown; the first is the default.
 */
export type PropState = string;

/** One thing a placed character has on (`wears`, schema 1.97): its `worn_<item>` node, while `when` holds. */
export interface Worn {
  item: ItemId;
  when?: Condition[];
}

/**
 * A prop placed on a `place_<at>` node of a room's scene (schema 1.45, #581): either when the room
 * is entered (`Room.props`) or left there by a patrol stop (`PatrolStop.putDown`). Presentation
 * only, never saved, resetting on room re-entry.
 */
export interface RoomProp {
  object: ObjectId;
  at: PlaceId;
  /** The `state_<name>` variant shown at first; the model's first `state_*` child when left out. */
  state?: PropState;
  /** State the prop changes to by itself after `afterMs` (passing through `half` halfway if the model has `state_half`). */
  becomes?: PropState;
  /** Time in ms until the prop becomes `becomes`; required with `becomes`, must be more than 0. */
  afterMs?: number;
  /** The prop is placed in the room only while all of these hold; always, when left out (schema 1.56, #598). */
  presentWhen?: Condition[];
}

/** A held object at a patrol stop, optionally with an explicit `state_<name>` variant (schema 1.56, #598). */
export interface HeldProp {
  object: ObjectId;
  state?: PropState;
}

/** A patrol stop's state change on a prop standing at `place_<at>` (schema 1.45, #581). */
export interface PropStateChange {
  state: PropState;
  at: PlaceId;
}

/**
 * How a character feels as it says a line (schema 1.42, dialogue spec "NPCs show how they feel"):
 * `bored`, `curious`, `smug` and `panicked` play their clip once with its upper body as the line
 * starts; `surprised` shows on its face for the line; `neutral` shows nothing.
 */
export const MOODS = [
  "neutral",
  "bored",
  "curious",
  "smug",
  "panicked",
  "surprised",
] as const;
export type Mood = (typeof MOODS)[number];

/**
 * The gestures a `gesture` effect plays once with the upper body (schema 1.38): clips of the asset
 * contract that a model may have.
 */
export const GESTURES = [
  "nod",
  "headshake",
  "shrug",
  "point",
  "wave",
  "clap",
  "look",
  "bored",
  "curious",
  "smug",
  "panicked",
  "give",
  "take",
] as const;
export type Gesture = (typeof GESTURES)[number];

/**
 * The loops a `perform` effect plays (schema 1.38): the stage loops of the asset contract, and the
 * dances (`dance`, `disco`, `twist`, schema 1.100), which any biped does without a clip of its own.
 */
export const PERFORMANCES = [
  "strum",
  "sing",
  "drum",
  "keys",
  "trumpet",
  "bass",
  "tambourine",
  "bongos",
  "dance",
  "disco",
  "twist",
] as const;
export type Performance = (typeof PERFORMANCES)[number];

/** How long music takes to fade from one piece to the next, unless a `music` effect says. */
export const MUSIC_FADE_MS = 1000;

/** The faces an `expression` effect can put on: `neutral` is the model's own. */
export const EXPRESSIONS = ["neutral", "surprised"] as const;
export type Expression = (typeof EXPRESSIONS)[number];

/** Which way a `fade` effect goes: out to its colour, or back in to the view. */
export const FADES = ["out", "in"] as const;
export type Fade = (typeof FADES)[number];

/** The colours a `fade` effect can fade the view to. */
export const FADE_COLOURS = ["black", "white"] as const;
export type FadeColour = (typeof FADE_COLOURS)[number];

/** How long a `fade` takes when its effect gives no `ms`. */
export const FADE_MS = 1000;

/** How long a `snap`'s print stays up when its `ms` is left out (schema 1.106). */
export const PRINT_MS = 3000;

/** How long a `smoke` cloud takes to hide what it covers when its effect gives no `ms` (schema 1.107). */
export const SMOKE_MS = 2000;

/** How long a `smoke` cloud takes to clear again (schema 1.107). */
export const SMOKE_CLEAR_MS = 1600;

/** How long a `caption` stays up when its `ms` is left out (schema 1.62). */
export const CAPTION_MS = 2500;

/**
 * How long going through a door takes (schema 1.40): from behind it, as it opens, to its hotspot's
 * `walkTo`, or from there through it and out of sight.
 */
export const DOOR_MS = 1500;

/** How long a `dollyZoom` takes when its effect gives no `ms`. */
export const DOLLY_MS = 3000;

/**
 * The pause after a beat of a cutscene or reaction (a sound, a gesture, a pose, a camera move) before
 * the next thing seen or heard, so beats read one at a time rather than all at once. A `wait` that
 * content puts there instead takes its place.
 */
export const BEAT_MS = 700;

/** How long a `pullBack` takes when its effect gives no `ms`. */
export const PULL_BACK_MS = 8000;

/** What a hotspot is in the scene: a placed character or object, or a part of the scene itself. */
export type HotspotTarget =
  /**
   * `at`: the floor point the entity stands on. `patrol`: a character's rounds, which it walks
   * whenever nobody is dealing with it. `pose`: how a character rests wherever it would stand
   * idle, such as sitting on the seat behind `at`. `visit`: a character that comes and goes, not
   * always in the room. `faces`: where a character looks while it stands idle (scenes spec,
   * "Characters face a point"), a floor point on the room's 3D floor, or the camera ("camera",
   * as when left out).
   */
  | {
      entity: CharacterId | ObjectId;
      at: FloorPoint;
      patrol?: Patrol;
      /**
       * Table or bar service config (schema 1.59, #582): instead of fixed patrol rounds, this
       * server picks open customer orders from `from` to `tables`, else clears empties to `back`,
       * else stands at `at`.
       */
      serves?: Serves;
      pose?: Pose;
      /**
       * The seat of the room's scene it sits on (schema 1.39), with `pose: sit`, a seated clip
       * (`eat`, `drink`, `chat`, `laugh`, schema 1.56), or no pose: it is drawn on the seat,
       * turned the way the seat faces, its hips at the seat's height; `at` stays where it stands
       * for the rules (its footprint), normally the seat's front.
       */
      seat?: SeatId;
      /**
       * Candidate seats of the room's scene (schema 1.60, #583): claims an unclaimed seat on
       * arrival (or adjacent seats for a `visit.with` group); cannot be combined with `seat`.
       */
      seats?: SeatId[];
      /**
       * Seated upper-body loop played over `sit` while resting on a seat or with `pose: sit`
       * (schema 1.56, #598): `eat`, `drink`, `chat` or `laugh`.
       */
      clip?: SeatedClip;
      visit?: Visit;
      /**
       * A door hotspot of the room (schema 1.40): when its `presentWhen` comes to hold while the
       * room is shown, the character walks in through it, and when it stops holding, out.
       */
      via?: HotspotId;
      faces?: Facing;
      /**
       * Table or bar place paired with this character's seat or leaning spot (schema 1.59, #582);
       * defaults to `seat` (`seat_<id>` -> `place_<id>`) when omitted on a seated character.
       * On an object (schema 1.71): the object is drawn standing on the scene's `place_<id>`, a
       * glass on a table, say, instead of on the floor at `at`, which stays where the player
       * walks to and the rules place it.
       */
      place?: PlaceId;
      /**
       * The `state_<name>` an object shows (schema 1.71), as a prop's `state`: `empty` for an empty
       * pint, say. Left out, its first. Only on an object.
       */
      state?: PropState;
      /**
       * What a character has on (schema 1.97): its model's `worn_<item>` nodes are drawn only while
       * the `when` of the entry naming that item holds (always, without one), so a key can hang
       * round a dog's neck in one act and be gone once it is taken. A character's `worn_` nodes no
       * entry names are never drawn. Only on a character.
       */
      wears?: readonly Worn[];
      /**
       * Objects this customer orders once seated or leaning at the bar (schema 1.59, #582), e.g.
       * `["pint", "plate-of-chips"]`.
       */
      orders?: ObjectId[];
      /**
       * Time in ms for each ordered prop to go `full -> half -> empty` (schema 1.59, #582).
       */
      consumeMs?: number;
    }
  /** A part of the scene, such as a door or a board. */
  | { node: string };

/**
 * A character's rounds of its room (scenes spec, "Characters walk their rounds"): from where it
 * stands (`at`) it walks through each point of `path` in turn and back to `at`, round the floor's
 * dents and the characters and props that stand still, standing idle at each point for `pauseMs`
 * (PATROL_PAUSE_MS when left out), and again. It stops, turns to the player and waits while the
 * player goes to it, talks to it, or it has a line up, and walks on afterwards.
 */
export interface Patrol {
  /**
   * Floor points, stops, or seeded `{ pick, from }` pools (schema 1.60, #583) in the room's units.
   * Between points on the walkable floor it walks round the dents; to and from one off it (behind
   * a counter) it goes straight.
   */
  path: PatrolEntry[];
  /**
   * Errand mode (schema 1.60, #583): walk the stops once per visit instead of looping, then leave
   * (for a visitor) or stand idle at the final stop.
   */
  once?: true;
  pauseMs?: number;
  /**
   * What it does at each point while it stands there, as a clip of the asset contract
   * (PATROL_CLIPS), at each point that gives none of its own: `use` to tidy a shelf, say, `pickup`
   * to pick something up, or a gesture (GESTURES, with its upper body), now and then, standing
   * idle between goes; or a loop (`lean`, on a counter) the whole time it stands there. It turns to
   * the back of the room (where shelves and counters are) for it, or where its stop `faces`. It only
   * stands idle, as it arrived, when left out.
   */
  clip?: PatrolClip;
}

/**
 * Where a placed character looks while it stands idle: a floor point in the room's units, or the
 * camera ("camera"), as every character does unless told otherwise.
 */
export type Facing = FloorPoint | "camera";

/** A point of a character's rounds: a bare floor point, or a stop. */
export type PatrolPoint = FloorPoint | PatrolStop;

/**
 * A seeded stop pool inside a patrol or errand (schema 1.60, #583): deterministically picks `pick`
 * distinct stops from `from` per visit (seeded from the clock, no `Math.random`).
 */
export interface PatrolPool {
  pick: number;
  from: PatrolPoint[];
  /** Optional held-prop state progression applied to the picked stops in order (e.g. `['some', 'full']`). */
  heldStates?: PropState[];
}

/** One entry in `Patrol.path`: a bare point, a stop, or a seeded stop pool. */
export type PatrolEntry = PatrolPoint | PatrolPool;

/** Single-occupancy queue configuration on a patrol/errand stop (schema 1.60, #583). */
export interface QueueConfig {
  /** Optional queue id to share one line across stops; defaults to the stop's floor coordinates. */
  id?: string;
  /** Minimum spacing between queued characters in metres on the floor (defaults to `KEEP_APART_M`). */
  spacing?: number;
  /** Maximum characters in the queue (front + waiting); unlimited when left out. */
  max?: number;
  /** Optional floor direction vector the line extends along behind the front stop. */
  behind?: FloorPoint;
  /** Optional cashier/attendant character id who responds when the front shopper arrives. */
  cashier?: CharacterId;
  /** Clip the cashier plays in response (defaults to `'take'`). */
  cashierClip?: PatrolClip;
}

/** A responder character who plays a clip when a character arrives at a stop (schema 1.60, #583). */
export interface StopCounterpart {
  character: CharacterId;
  clip: PatrolClip;
}

/** Whether a `PatrolEntry` is a seeded `{ pick, from }` stop pool. */
export function isPatrolPool(entry: PatrolEntry): entry is PatrolPool {
  return "pick" in entry && "from" in entry;
}

/**
 * A point of a character's rounds where it does something of its own: plays its own `clip` there
 * instead of the patrol's, turned to where it `faces` (schema 1.38: a floor point anywhere on the
 * room's 3D floor, or the camera; the back of the room when left out), and on arriving picks up an
 * object to carry (`hold`, a plate at the kitchen hatch, say) or puts down what its rounds gave it
 * (`putAway`), not both.
 */
export interface PatrolStop {
  at: FloorPoint;
  clip?: PatrolClip;
  faces?: Facing;
  /**
   * A seat of the room's scene it sits on while it stands at the stop (schema 1.39): arriving at
   * `at` (the seat's front), it sits down (`sit_down`) and rests in `sit` (or plays a seated
   * `clip` — `eat`, `drink`, `chat`, `laugh` — over `sit`, schema 1.56); walking on, it stands
   * up first (`stand_up`). Not with a non-seated `clip`.
   */
  seat?: SeatId;
  /**
   * Candidate seats of the room's scene (schema 1.60, #583): claims an unclaimed seat at this
   * stop; cannot be combined with `seat` or a non-seated `clip`.
   */
  seats?: SeatId[];
  /** Per-stop pause duration in ms, overriding `patrol.pauseMs` (schema 1.60, #583). */
  pauseMs?: number;
  /**
   * Updates the `state_<name>` variant of the object currently held by this character (schema
   * 1.60, #583), e.g. `'some'` or `'full'`, or `'next'` to step to the next state node.
   */
  heldState?: PropState | "next";
  /**
   * Single-occupancy queue at this stop (schema 1.60, #583): taken one at a time while others
   * wait in line behind it spaced by `KEEP_APART_M` and facing it.
   */
  queue?: true | QueueConfig;
  /** Optional responder character who plays a clip (e.g. cashier `take`) when this stop is reached (schema 1.60, #583). */
  counterpart?: StopCounterpart;
  /**
   * Table or bar place paired with this stop's seat or leaning spot (schema 1.59, #582); defaults
   * to `seat` (`seat_<id>` -> `place_<id>`) when omitted on a seated stop.
   */
  place?: PlaceId;
  /** Objects this customer orders on arriving at this stop (schema 1.59, #582). */
  orders?: ObjectId[];
  /** Time in ms for each ordered prop to go `full -> half -> empty` (schema 1.59, #582). */
  consumeMs?: number;
  /**
   * Object held on arrival: an object id, or `{ object, state? }` to pick a `state_<name>`
   * variant (schema 1.56, #598).
   */
  hold?: ObjectId | HeldProp;
  /** Optional `state_<name>` variant for a string `hold` (schema 1.56, #598); use either this or `hold: { object, state }`. */
  state?: PropState;
  putAway?: true;
  /**
   * Leaves the held object standing on the room scene's `place_<at>` node (schema 1.45, #581)
   * instead of making it vanish as `putAway` does. Its `object` is what the character holds there;
   * with empty hands it does nothing (#590).
   */
  putDown?: RoomProp;
  /**
   * Picks up whatever prop stands on `place_<id>` into its hands (schema 1.45, #581). Anything
   * still in its hands vanishes; with nothing on the place, it keeps what it holds (#590).
   */
  pickUp?: PlaceId;
  /** Sets the state of the prop standing on `place_<at>` (schema 1.45, #581). */
  propState?: PropStateChange;
}

/**
 * A service station (`from` or `back`) in a server's `serves` config (schema 1.59, #582): either a
 * bare `PlaceId` (resolved from the scene's `place_<id>` node) or an explicit floor stop.
 */
export type ServicePoint = PlaceId | ServiceStop;

export interface ServiceStop {
  at: FloorPoint;
  place?: PlaceId;
  faces?: Facing;
}

/**
 * One table or bar place a server looks after (schema 1.59, #582): a bare `PlaceId`, or a place
 * paired with the floor point where the server stands to serve and clear it.
 */
export type ServiceTable = PlaceId | TableStop;

export interface TableStop {
  place: PlaceId;
  at: FloorPoint;
  faces?: Facing;
}

/**
 * Table or bar service config on a server character (schema 1.59, #582): instead of fixed rounds,
 * the server deterministically picks open customer orders from `from` to `tables`, else clears
 * empties from `tables` to `back`, else stands at its idle spot (`at`).
 */
export interface Serves {
  /** Hatch or bar station where orders are picked up. */
  from: ServicePoint;
  /** Table or bar places (`place_<id>` nodes) served by this character. */
  tables: ServiceTable[];
  /** Station where empties are returned; defaults to `from` when omitted. */
  back?: ServicePoint;
  /** Optional tray object id (e.g. `tray`, model `object/tray`) carried on service trips. */
  tray?: ObjectId;
  /** Maximum items carried per trip (defaults to 2 with `tray`, 1 without). */
  capacity?: number;
}

/** The `PlaceId` named by a `ServicePoint`, if any. */
export function servicePointPlace(point: ServicePoint): PlaceId | undefined {
  return typeof point === "string" ? point : point.place;
}

/** The explicit floor point of a `ServicePoint`, if any. */
export function servicePointAt(point: ServicePoint): FloorPoint | undefined {
  return typeof point === "string" ? undefined : point.at;
}

/** The explicit facing of a `ServicePoint`, if any. */
export function servicePointFaces(point: ServicePoint): Facing | undefined {
  return typeof point === "string" ? undefined : point.faces;
}

/** The `PlaceId` of a `ServiceTable` entry. */
export function serviceTablePlace(table: ServiceTable): PlaceId {
  return typeof table === "string" ? table : table.place;
}

/** The explicit floor point of a `ServiceTable` entry, if any. */
export function serviceTableAt(table: ServiceTable): FloorPoint | undefined {
  return typeof table === "string" ? undefined : table.at;
}

/** The explicit facing of a `ServiceTable` entry, if any. */
export function serviceTableFaces(table: ServiceTable): Facing | undefined {
  return typeof table === "string" ? undefined : table.faces;
}

/** Maps a customer's seat or explicit `place` to its table/bar `PlaceId` (`seat_<id>` -> `place_<id>`). */
export function seatPlace(seat?: SeatId, place?: PlaceId): PlaceId | undefined {
  return place ?? seat;
}

/** A character that comes and goes (scenes spec, "Townsfolk come and go"): it walks in from `from`
 * (a door, on the room's 3D floor) to where it stands, stays about `stayMs` (VISIT_STAY_MS when
 * left out), walking its rounds if it has a patrol, walks back out to `from`, and is away about
 * `awayMs` (VISIT_AWAY_MS) before it comes again. It never leaves while the player deals with it.
 * For townsfolk, not for a character the story needs: while it is away, nothing in the room is it.
 */
export interface Visit {
  /** Where it comes in and goes out, on the floor: a doorless room's way in. */
  from?: FloorPoint;
  /**
   * The door hotspot it comes in and goes out by (schema 1.40), in place of `from`: it comes from
   * behind the door as it opens, by the door's `walkTo`, and goes out the same way.
   */
  via?: HotspotId;
  stayMs?: number;
  awayMs?: number;
  /**
   * Companion characters who arrive and leave together with this character as a group (schema
   * 1.60, #583): seated at adjacent table seats or bar spots, facing each other with idle chatter.
   */
  with?: CharacterId[];
}

/**
 * Seated upper-body loops a character may play while seated on a placement or patrol stop
 * (schema 1.56, #598): clips from #589 (`eat`, `drink`, `chat`, `laugh`), falling back to `idle`
 * (or `sit`) when a model lacks them.
 */
export const SEATED_CLIPS = ["eat", "drink", "chat", "laugh"] as const;
export type SeatedClip = (typeof SEATED_CLIPS)[number];

/** Whether `clip` is one of the seated upper-body loops (`eat`, `drink`, `chat`, `laugh`). */
export function isSeatedClip(clip: string | undefined): clip is SeatedClip {
  return (
    clip !== undefined && (SEATED_CLIPS as readonly string[]).includes(clip)
  );
}

/**
 * How a character may rest instead of standing idle (scenes spec, "Sitting and poses"), a looping
 * clip of its model: `sit`, on a seat about as high as its hips' bottom, its front edge at the
 * character's `at`; a seated clip (`eat`, `drink`, `chat`, `laugh`, schema 1.56) played over `sit`;
 * `play` (schema 1.37), on stage, the `clip` of the instrument it plays in the
 * band, standing idle while it is not in the band or its instrument has none, and, in the real
 * world, until a show is on (app/stage.ts); `lean` (schema
 * 1.38), its forearms on a counter about 1 m high in front of it (the bar); or one of the stage
 * loops (PERFORMANCES, schema 1.38), playing whether or not it is in the band. Seated, it talks
 * in its seat (`talk` over its upper body, #496); otherwise it stands to talk. It goes back to its
 * pose after; a model without the clip stands idle.
 */
export const POSES = [
  "sit",
  "play",
  "lean",
  ...SEATED_CLIPS,
  ...PERFORMANCES,
] as const;
export type Pose = (typeof POSES)[number];

/** Whether `pose` is a seated resting pose (`sit` or one of `SEATED_CLIPS`). */
export function isSeatedPose(pose: string | undefined): boolean {
  return pose === "sit" || isSeatedClip(pose);
}

/** A spot where a song candidate turns up during `compose`, optionally resting in a pose (`sit`). */
export type ComposeSpot = FloorPoint & { pose?: Pose };

/**
 * The clips a character on its rounds may busy itself with at each point: once-clips (`use`,
 * `pickup`), the gestures (schema 1.38), `lean` (a standing loop), and the seated loops
 * (`eat`, `drink`, `chat`, `laugh`, schema 1.56).
 */
export const PATROL_CLIPS = [
  "use",
  "pickup",
  "lean",
  ...SEATED_CLIPS,
  ...GESTURES,
] as const;
export type PatrolClip = (typeof PATROL_CLIPS)[number];

/** Normalizes a patrol stop's `hold` (object id or `{ object, state? }`, plus optional sibling `state`). */
export function heldOf(
  stop: Pick<PatrolStop, "hold" | "state">,
): HeldProp | undefined {
  if (stop.hold === undefined) return undefined;
  if (typeof stop.hold === "string") {
    return stop.state !== undefined
      ? { object: stop.hold, state: stop.state }
      : { object: stop.hold };
  }
  const state = stop.hold.state ?? stop.state;
  return state !== undefined
    ? { object: stop.hold.object, state }
    : { object: stop.hold.object };
}

/** A hotspot's name while all of `when` holds (schema 1.67, `Hotspot.names`). */
export interface HotspotName {
  when: Condition[];
  name: string;
}

export interface Hotspot {
  /** Unique in its room. */
  id: HotspotId;
  /** Accessible name, shown on hover. */
  name: string;
  /**
   * What the player calls it at points in the story (schema 1.67): the first entry whose `when`
   * holds names it, else `name`. So a thing is called only what the player could know it as by
   * now, e.g. a plain "Door" until he learns whose it is.
   */
  names?: HotspotName[];
  /** Shown before the name in the UI bar's action line on hover, e.g. "Go in". */
  verb: string;
  target: HotspotTarget;
  /** Where the player walks to before an interaction runs; inside the walkable area. */
  walkTo: FloorPoint;
  /**
   * A door (schema 1.40), on a hotspot of a part of the scene (`node`) that has a `leaf_<node>`,
   * which swings open, and a `spawn_<node>` behind it: whoever goes through it opens it, and a
   * `goTo` in its own interactions walks the player through it before the room changes.
   */
  door?: true;
  /**
   * Activating the hotspot runs its first interaction without an `item` whose conditions hold;
   * with an item selected, the first `use` interaction for that item whose conditions hold, or
   * else the item's `noUse` line. Empty on a part of the scene (`node`), it is only drawn while
   * present (`isScenery`): a click on it is for what is behind it.
   */
  interactions: Interaction[];
  /** The hotspot is in its room only while all of these hold; always, when left out. */
  presentWhen?: Condition[];
  /** Looking at it opens this ranking's chart, after its own look (schema 1.26). */
  board?: RankingId;
  /** How many places its chart shows: 10 when left out. */
  size?: number;
  /**
   * Made by the game, never written in content: the hotspot stands for this character or object
   * as a candidate for a song (`compose`), or this knowledge item as a dream memory (`memories: true`),
   * there only while it is one.
   */
  memory?: CharacterId | ObjectId | KnowledgeId;
  /**
   * Made by the game for a knowledge memory (`Knowledge.memory`, schema 1.48): the 3D model id
   * drawn at the dream spot.
   */
  memoryModel?: ModelId;
  /**
   * Made by the game, never written in content (#685): the hotspot places a character with a daily
   * routine, in this room, so it is there only while the routine puts the character here.
   */
  routine?: RoomId;
}

/**
 * Whether a hotspot only has its part of the scene drawn, with nothing to do on it: a photo pinned
 * to a board. It is no target of its own, so a click on it goes to the hotspot behind it.
 */
export function isScenery(hotspot: Hotspot): boolean {
  return 'node' in hotspot.target && hotspot.interactions.length === 0 && hotspot.board === undefined;
}

/**
 * A room bigger than one view (issue #233): the camera follows the player, panning from
 * `cam_main` along the ground (its height, tilt and lens kept), with its position kept within
 * `bounds`. Only a room in metres can follow.
 */
export interface RoomCamera {
  follow: true;
  /**
   * Where the camera may go, in metres on the ground plane: its x between minX and maxX, and its
   * z between minZ and maxZ (where `cam_main` stands when left out, so it pans only across).
   * The floor's own width when left out.
   */
  bounds?: { minX: number; maxX: number; minZ?: number; maxZ?: number };
}

export interface Room {
  /** The world the room is in. */
  world: WorldId;
  /** Its scene model, e.g. `scene/opening`: the room's art and its hotspots' hit areas. */
  model: ModelId;
  /** UI bar location label, e.g. "PUNLAND · HIGH STREET". */
  label: string;
  /** UI bar action line when nothing is hovered. */
  place: { verb: string; name: string };
  hint: string;
  /** Conditional hints; the first whose `when` holds overrides `hint`. */
  hints?: Brief[];
  /**
   * What the room's floor points are in, by how its file writes them: `{x, z}` in metres on the
   * scene's ground plane, or `{x, y}` in the scene pixels of its `cam_main` (read while content
   * moves to metres, issue #233). Every point of the room is in these, and so is an exit's `at` into it.
   */
  units: FloorUnits;
  /** How the camera frames the room; the fixed `cam_main` when left out. */
  camera?: RoomCamera;
  /**
   * The music that plays while the player is in the room (a `music/…` sound), looped; it fades
   * into the next room's, and plays on through rooms that have the same. None: silence.
   */
  music?: SoundId;
  /** The room's background sound (an `ambience/…` sound), looped under its music. */
  ambience?: SoundId;
  /** The mood its scene is lit in (schema 1.83); left out, the renderer's own pick for the room. */
  lighting?: Lighting;
  /** Where the player stands on arriving, unless the exit says otherwise. */
  start: FloorPoint;
  /** The floor, a polygon whose edges don't cross: the player walks in straight lines inside it, round its dents. */
  walkable: FloorPoint[];
  hotspots: Hotspot[];
  /**
   * Groups of adjacent seats (a table's seats or neighbouring bar stools, schema 1.60, #583) that
   * `visit.with` groups can claim together.
   */
  seatGroups?: SeatId[][];
  /**
   * Props standing on `place_<id>` nodes of the room's scene when entered (schema 1.45, #581):
   * presentation only (not saved; reset on room re-entry).
   */
  props?: RoomProp[];
  /**
   * A cutscene: once the room is shown at the start of a play, and each time the player comes in, the effects of the first reaction
   * whose conditions hold run, each line followed by a `wait` while it is up (`speechMs`). It may end by leaving the
   * room (`goTo`, `goBack`), but has no `pickUp` or `talk`.
   */
  onStart?: Reaction[];
  /** Voices calling now and then from a part of the room while the player is about in it (schema 1.102). */
  calls?: RoomCall[];
  /** What characters of the room say to each other, for the player to overhear (schema 1.104). */
  chatter?: RoomChatter[];
  /** Characters creeping up on the one the player is talking to (schema 1.108). */
  creeps?: RoomCreep[];
  /** Characters of the room walking along with the player (schema 1.112). */
  follows?: RoomFollow[];
}

/**
 * While its `when` holds, a character of the room walks along with the player a few steps behind,
 * and is there beside them each time they come in; after that it walks back to its spot (schema
 * 1.112, scenes spec "Walking along with the player"). To have it come along into another room,
 * place it there too, with `enter` in that room's cutscene. Only for show: no rule goes by it.
 */
export interface RoomFollow {
  /** The hotspot of the character who follows: one who stands still in the room otherwise. */
  by: HotspotId;
  when?: Condition[];
}

/**
 * While the player talks with the character of one hotspot, the character of another creeps up
 * behind its back. As it gets close the one talking turns round, and it strolls on past as if
 * nothing were the matter, then tries again from the other side, over and over until the chat ends
 * (schema 1.108, scenes spec "Creeping up during a chat"). Only for show: no rule goes by it.
 */
export interface RoomCreep {
  /** The hotspot of the character who creeps: one who stands still in the room otherwise. */
  by: HotspotId;
  /** The hotspot of the character crept up on. */
  upOn: HotspotId;
  when?: Condition[];
}

/**
 * A voice calling over and over from a hotspot of the room, by a character the room doesn't place
 * (someone down the back alley going "Pspsps"), until its `when` no longer holds (schema 1.102).
 * Any other line of that character in the room, such as a cutscene's, comes from there too.
 */
export interface RoomCall {
  by: CharacterId;
  /** The hotspot it comes from: its lines come up in the middle of it, or at the view's edge on its side. */
  from: HotspotId;
  /** What it calls, taken in turn. */
  say: string[];
  /** Seconds of play between two calls. */
  every: number;
  when?: Condition[];
}

/**
 * A short exchange between characters placed in the room, which the player overhears as he comes
 * by (schema 1.104, scenes spec "Overheard chatter"): written lines, no choices or effects.
 */
export interface RoomChatter {
  /** Unique in the room. */
  id: string;
  /** Who takes part: two or more, all in the room and near each other for it to play. */
  between: CharacterId[];
  when?: Condition[];
  /** Said in order, each by one of `between`. */
  lines: { by: CharacterId; say: string }[];
  /** Heard to its end, it is not heard again in this game. */
  once?: boolean;
  /** Play from its end to its next start, in ms; CHATTER_EVERY_MS when left out. */
  everyMs?: number;
}

/**
 * One scheduled window in a character's daily routine (`content/routines.json`, schema 1.61, #684).
 * Active when every condition in `when` holds and the town clock falls in `[from, to)` (shifted
 * deterministically by up to `±jitter` minutes when `jitter` is given).
 */
export interface RoutineSlot {
  /** Optional stable slot id (unique per character when given); defaults to `slot-<index>`. */
  id?: string;
  /** Start minute of the day (0–1439), parsed from `"HH:MM"` or an integer minute. */
  from: number;
  /** End minute of the day (1–1440), strictly greater than `from`. */
  to: number;
  /** The room the character is in during this slot. */
  room: RoomId;
  /** Optional door hotspot (`door: true`) of `room` used to enter and exit for this slot. */
  door?: HotspotId;
  /** Optional errand id the character runs while in `room` (e.g. `"coop-shop"`). */
  errand?: string;
  /** Optional conditions; the slot is eligible only while all hold. */
  when?: Condition[];
  /**
   * Optional deterministic timing jitter in minutes (`>= 0`, default 0): shifts `[from, to)` by
   * a deterministic integer offset in `[-jitter, +jitter]` seeded from `(weekSeed, day, character, slotId)`.
   */
  jitter?: number;
}

/** A character's daily routine across rooms (`content/routines.json`, schema 1.61, #684). */
export interface Routine {
  character: CharacterId;
  slots: readonly RoutineSlot[];
}
