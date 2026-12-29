import type { BandStatus, Command, Content, GameEvent, GameState, Goal, Hotspot, MemberMood, Offer, Question, World } from '../domain';
import type { Holding } from './hold';

/** What is new in the online world, which the UI flashes (rules `news`). */
export interface News {
  /** The hotspots of the room the player is in that are new, or doors that lead to something new. */
  hotspots: readonly string[];
  /** The worlds, other than the player's, that hold something new. */
  worlds: readonly string[];
  /** Whether the Phone button (the world's map) leads to something new in another room. */
  phone?: boolean;
}

/** The game session presentation plays (app/session.ts): it reads the state and sends commands. */
export interface Session extends Holding {
  readonly content: Content;
  readonly state: GameState;
  dispatch(command: Command): readonly GameEvent[];
  subscribe(listener: (event: GameEvent) => void): () => void;
  isPresent(hotspot: Hotspot): boolean;
  isUnlocked(world: World): boolean;
  /** What is new in the online world now, to flash (rules `news`). */
  news?(): News;
  /** What the player can still show or ask `character` for when the AI can't answer (rules `offers`). */
  offers?(character: string): Offer[];
  /** The player's open questions, in priority order (rules `openQuestions`, docs/CONVERSATIONS.md). */
  openQuestions?(): Question[];
  /** Who the player was told knows the answer to an open question, by name (rules `referredTo`, schema 1.58). */
  referredTo?(question: string): string[];
  /** The questions closed for good: answered, or closed by the story (rules `closedQuestions`). */
  closedQuestions?(): Question[];
  /** The goals the player can ask characters about (rules `openGoals`). */
  openGoals?(): Goal[];
  /** The open goals `character` can help with (rules `helpsWith`). */
  helpsWith?(character: string): string[];
  /** The open goals something in this room can help with, deepest only (rules `helpsHere`). */
  helpsHere?(): string[];
  /** Knowledge ids `character` can give now (`rules.answers` without `answer-`, #547). */
  answersFor?(character: string): string[];
  /** Known knowledge ids on `character`'s sheet in this act (`rules.toldKnowledge`, #547). */
  toldTo?(character: string): string[];
  /** Each ranking's placed entry ids in order (rules `rankingsOf`), for `rank` conditions. */
  rankings?(): Record<string, string[]>;
  /** A band member's current mood (rules `memberMoodOf`), for in-week hints (#571). */
  memberMood?(character: string): MemberMood;
  /** The band's state for dev mode: moods and why, clocks, leavers (rules `bandStatusOf`). */
  bandStatus?(): BandStatus;
}
