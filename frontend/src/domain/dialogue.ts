import { playsOf } from './band';
import { cloneStamp, type Stamp } from './clock';
import { type Content, type Gesture, type Goal, goalTree, type Mood, SKILL_MIN } from './content';
import { settled } from './settled';
import { statValue } from './stats';
import { type GameState, isGoalShown } from './state';
import { weekActionsLeft } from './weeks';

/** One turn of a conversation, as the backend's POST /dialogue/turn answers it (#6). */
export interface DialogueTurn {
  /** What the character says. */
  line: string;
  /** The suggested replies, in the order they are offered. */
  options: { text: string; reaches_goal: boolean }[];
  goal_reached: boolean;
  /** The conversation is over: no more replies. */
  ended: boolean;
  /** The id of the character's trigger the model set off this turn, if any (dialogue spec, "Objectives and triggers"). */
  fired?: string | null;
  /**
   * Set when the AI did not answer this turn, and why (dialogue spec, "Never silent while a
   * character holds what you need"): `unavailable` (the model failed or gave no usable answer),
   * `turns` (the player's AI turns for the day are used up), `budget` (the day's AI budget for
   * everyone is spent), from the backend with the character's canned line; or, from the client
   * when the backend gave no turn at all, `busy` (too many requests), `signedOut` or `offline`.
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
}

/** What a character was told and holds in a turn (the backend's TurnDebug), for the dev site's dev mode. */
export interface TurnDebug {
  /** The brief the model was given: persona, goal, knowledge, what it must not reveal, the facts. */
  brief: string;
  goal_open: boolean;
  goal_reached: boolean;
  /** The player's replies toward the goal so far, and how many replies that reach it are offered now. */
  attempts: number;
  reaching: number;
  conceding: boolean;
  /** The triggers the model could set off this turn, and those already spent (null when the game didn't say). */
  offered: string[];
  settled: string[] | null;
  done: boolean;
  /** Whether the model answered, or the line is scripted. */
  by_model: boolean;
}

export const FALLBACK_REASONS = ['unavailable', 'turns', 'budget', 'busy', 'signedOut', 'offline'] as const;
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
  | { kind: 'say'; trigger: string; text: string };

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
  story: { active: string[]; reached: string[]; carrying: string[]; wearing?: string[] };
  /** The knowledge items the player was given, for `known` conditions and what the character already told him. */
  known?: string[];
  /** The characters the player has talked with (from `state.met`, schema 1.43), for `talked` conditions. */
  talked?: string[];
  /** The player's open questions (rules `openQuestions`), by id, in priority order: the character's sheet has their words. */
  questions?: string[];
  /** The questions closed for good (answered, or by the story), by id: what a character knows stops being left for the cat. */
  closed?: string[];
  /**
   * The goals the player can ask about (rules `openGoals`, schema 1.31), in the act's order: by id,
   * with the name the goals panel shows and the goal's own `ask` words, if it has any. A
   * character's knowledge that answers one names it by id.
   */
  objectives?: { id: string; name: string; ask?: string }[];
  /** Of those, the ones the character talked to can help with by its triggers (rules `helpsWith`). */
  helps?: string[];
  /** Who is in the band, what each plays in it and how well, for the band conditions. */
  band?: { character: string; instrument: string; skill: number }[];
  /** Each ranking's placed entry ids in order (1st first), for `rank` conditions. */
  rankings?: Record<string, string[]>;
  /** Story steps taken so far (#538), for `ago` conditions. */
  steps?: number;
  /** Current week number (0 before weeks begin, 1+ while active; #570), for `week` and `ago` (`of: "week"`) conditions. */
  week?: number;
  /** Actions left before the week's show is due (#570); omitted when weeks are not active. */
  weekActionsLeft?: number;
  /** Clock stamps when flags were set, characters talked to, and goals shown (#538), for `ago` conditions. */
  stamps?: {
    flags?: Record<string, Stamp>;
    talked?: Record<string, Stamp>;
    shown?: Record<string, Stamp>;
  };
}

/** The player's open goals and those the character can help with, for `gameFacts`. */
export interface Objectives {
  open?: readonly Goal[];
  helps?: readonly string[];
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
): GameFacts {
  const act = content.acts.find((a) => a.id === state.act);
  const shown = act ? goalTree(act).filter((placed) => isGoalShown(state, placed)) : [];
  const itemName = (id: string) => (Object.hasOwn(content.items, id) ? content.items[id]!.name : id);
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
    fired: [...state.fired],
    ...settled(content, state),
    story: {
      active: shown.filter(({ goal }) => !state.goals.includes(goal.id)).map(({ goal }) => goal.name),
      reached: shown.filter(({ goal }) => state.goals.includes(goal.id)).map(({ goal }) => goal.name),
      carrying: state.inventory.carried.map(itemName),
      wearing: (state.worn ?? []).map(itemName),
    },
    known: [...(state.known ?? [])],
    talked: Object.entries(state.met)
      .filter(([, m]) => m.how === 'talked')
      .map(([id]) => id),
    questions: [...questions],
    closed: [...closed],
    objectives: (objectives.open ?? []).map((goal) => ({
      id: goal.id,
      name: goal.name,
      ...(typeof goal.ask === 'string' && { ask: goal.ask }),
    })),
    helps: [...(objectives.helps ?? [])],
    band: state.band.map(({ character, instrument }) => ({
      character,
      instrument,
      skill: playsOf(content, character, instrument)?.skill ?? SKILL_MIN,
    })),
    rankings: Object.fromEntries(Object.entries(rankings).map(([id, entries]) => [id, [...entries]])),
    steps: state.steps,
    week: state.week ?? 0,
    ...(weekActionsLeft(content, state) !== undefined && { weekActionsLeft: weekActionsLeft(content, state)! }),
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
    },
  };
}
