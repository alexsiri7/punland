import { allHold } from './conditions';
import type { Condition, Content, Effect } from './content';
import type { GameState } from './state';

/**
 * Written chats (the Settings menu's Character AI "Offline", Alex 2026-12-15): what characters say
 * without the AI. Each character has stages, written from its prompt (the sheet, a `situation` part,
 * or a `brief` entry, whose `when` the stage keeps). A stage opens with a line and holds topics:
 * a question the cat can pick and the character's reply. Mostly colour, unless a topic `gives` something: what else moves the story
 * on stays on the game's own buttons (rules `offers`: Show, Ask for, deals, answers, hints).
 */
export interface ChatTopic {
  readonly ask: string;
  readonly reply: string;
  /** The conversation is over once this is said (schema 1.101): only Leave remains. */
  readonly ends?: true;
  /** When the cat can ask it, besides when its stage holds (schema 1.103); any time without. */
  readonly when?: readonly Condition[];
  /** What the player gets as the reply is said (schema 1.103). */
  readonly gives?: readonly ChatGift[];
}

/**
 * What a written reply can give: an item, an objective shown or reached, a fact, or a flag set,
 * such as the one that shows a place on the map.
 */
export type ChatGift = Extract<Effect, { give: unknown } | { addGoal: unknown } | { reachGoal: unknown } | { learn: unknown } | { set: string }>;
export const CHAT_GIFTS = ['give', 'addGoal', 'reachGoal', 'learn', 'set'] as const;

export interface ChatStage {
  readonly id: string;
  readonly when?: readonly Condition[];
  /** The prompt text the stage was written from, for whoever edits it (never shown in the game). */
  readonly note?: string;
  readonly opening: string;
  readonly topics: readonly ChatTopic[];
}

export interface WrittenChats {
  readonly chats: Readonly<Record<string, readonly ChatStage[]>>;
  /**
   * What the player can say first, by character and stage id (content/openers.json): the character
   * says nothing until one is picked, then answers it with that stage's opening (Alex 2026-12-24).
   */
  readonly openers?: Readonly<Record<string, Readonly<Record<string, readonly string[]>>>>;
}

/** The most topics offered at once, besides goodbye. */
export const CHAT_TOPICS_SHOWN = 4;

/** The cat's goodbye in a written chat. */
export const CHAT_GOODBYE = 'See you around.';

/**
 * The character's stages that hold now, most particular first: the one with the most conditions,
 * and of those the one written later (a later brief entry is a later point in the story).
 */
export function chatStages(chats: WrittenChats, content: Content, state: GameState, character: string): ChatStage[] {
  const stages = Object.hasOwn(chats.chats, character) ? chats.chats[character]! : [];
  return stages
    .map((stage, index) => ({ stage, index }))
    .filter(({ stage }) => allHold(content, state, stage.when))
    .sort((a, b) => (b.stage.when?.length ?? 0) - (a.stage.when?.length ?? 0) || b.index - a.index)
    .map(({ stage }) => stage);
}

/**
 * What the character can say now: its opening line and every topic whose own conditions hold, most
 * particular first, each question once.
 */
export function chatNow(
  chats: WrittenChats,
  content: Content,
  state: GameState,
  character: string,
): { opening: string; openers: readonly string[]; topics: ChatTopic[] } | null {
  const stages = chatStages(chats, content, state, character);
  if (stages.length === 0) return null;
  const seen = new Set<string>();
  const topics: ChatTopic[] = [];
  for (const stage of stages) {
    for (const topic of stage.topics) {
      if (!allHold(content, state, topic.when)) continue;
      const key = topic.ask.trim().toLowerCase();
      if (seen.has(key)) continue;
      seen.add(key);
      topics.push(topic);
    }
  }
  const openers = chats.openers?.[character]?.[stages[0]!.id] ?? [];
  return { opening: stages[0]!.opening, openers, topics };
}
