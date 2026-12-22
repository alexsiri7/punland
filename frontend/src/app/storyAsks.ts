import { type ActId, allHold, type Content, type Effect, type GameState, goalAsk, goalTree, hintAskPrompt, isGoalShown } from '../domain';
import { canGive, triggersOf } from '../rules';

/** What the player says that the story answers, not a written chat, with the effects of it. */
export interface StoryAsk {
  readonly ask: string;
  readonly effects: readonly Effect[];
}

/** A question as it is compared: whatever its case, and without an offer's "Ask: ". */
const plain = (ask: string): string => ask.trim().replace(/^(ask|say):\s*/i, '').toLowerCase();

const spoken = new WeakMap<Content, Map<string, string[]>>();

/** What the player says to each character in the rooms' scenes (`say` with `to`), by character. */
function saidTo(content: Content, character: string): readonly string[] {
  let lines = spoken.get(content);
  if (!lines) {
    lines = new Map();
    const read = (value: unknown): void => {
      if (typeof value !== 'object' || value === null) return;
      const { say, to } = value as { say?: unknown; to?: unknown };
      if (typeof say === 'string' && typeof to === 'string') {
        lines!.set(to, [...(lines!.get(to) ?? []), say.replaceAll('{protagonist}', content.protagonist.name)]);
      }
      Object.values(value).forEach(read);
    };
    read(content.rooms);
    spoken.set(content, lines);
  }
  return lines.get(character) ?? [];
}

/**
 * What the player says to the character that the story answers: its triggers, the story's questions
 * and objectives (one answered already too), and what he says to it in a scene. A chat kept from
 * dev mode has them among its lines, but they are never a written option of their own: the story
 * offers them when it is time. A hint asked for is one too, except while its objective is open.
 */
export function storyAsks(content: Content, state: GameState, character: string): StoryAsk[] {
  const live = triggersOf(content, state, character).flatMap((t) =>
    t.ask === undefined ? [] : [{ ask: t.ask, effects: t.onFire.find(({ when }) => allHold(content, state, when))?.effects ?? [] }],
  );
  const goals = content.acts.flatMap((act) => goalTree(act).flatMap(({ goal }) => (goal.ask === false ? [] : [{ id: goal.id as string, ask: goalAsk(goal), act: act.id as ActId }])));
  const topics = [...content.questions.map(({ id, text }) => ({ id: id as string, ask: text, act: state.act })), ...goals].map(({ id, ask, act }) => {
    const answer = Object.values(content.knowledge).find((k) => (k.answers as readonly string[]).includes(id) && canGive(content, character, k, act, state));
    return { ask, effects: answer ? [{ learn: answer.id }] : [] };
  });
  const hints = content.acts.flatMap((act) =>
    goalTree(act)
      .filter((placed) => act.id !== state.act || state.goals.includes(placed.goal.id) || !isGoalShown(state, placed))
      .map(({ goal }) => ({ ask: hintAskPrompt(goal.name), effects: [] })),
  );
  return [...live, ...topics, ...hints, ...saidTo(content, character).map((ask) => ({ ask, effects: [] }))];
}

export const storyAsk = (asks: readonly StoryAsk[], ask: string): StoryAsk | undefined => asks.find((a) => plain(a.ask) === plain(ask));
