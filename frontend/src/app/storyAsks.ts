import { type ActId, allHold, type CharacterId, type Content, type Effect, type GameState, goalAsk, goalTree, hintAskPrompt, isGoalShown } from '../domain';
import { offerEcho } from '../presentation/ui';
import { canGive, triggersOf } from '../rules';
import { storedLines } from './storedLines';

/** What the player says that the story answers, not a written chat, with the effects of it. */
export interface StoryAsk {
  readonly ask: string;
  readonly effects: readonly Effect[];
  /** The line as the game stores it, its `{protagonist}` not filled in; null when the game makes the question from an objective's or item's name. */
  readonly stored: string | null;
}

/** A question as the game stores it: without the "Ask: " or "Say: " its button has. */
export const withoutButton = (ask: string): string => ask.trim().replace(/^(ask|say):\s*/i, '');

/** A question as it is compared: whatever its case, and without its button's "Ask: ". */
const plain = (ask: string): string => withoutButton(ask).toLowerCase();

/** Whether two questions are the same one, one of them maybe with its button's "Ask: ". */
export const sameQuestion = (a: string, b: string): boolean => plain(a) === plain(b);

/**
 * What the player says to the character that the story answers: its triggers, the story's questions
 * and objectives (one answered already too), and what he says to it in a scene. A chat kept from
 * dev mode has them among its lines, but they are never a written option of their own: the story
 * offers them when it is time. A hint asked for is one too, except while its objective is open.
 */
export function storyAsks(content: Content, state: GameState, character: string): StoryAsk[] {
  const goals = content.acts.flatMap((act) => goalTree(act).flatMap(({ goal }) => (goal.ask === false ? [] : [{ id: goal.id as string, ask: goalAsk(goal), stored: typeof goal.ask === 'string' ? goal.ask : null, act: act.id as ActId }])));
  const topics = [...content.questions.map(({ id, text }) => ({ id: id as string, ask: text, stored: text, act: state.act })), ...goals].map(({ id, ask, stored, act }) => {
    const answer = Object.values(content.knowledge).find((k) => (k.answers as readonly string[]).includes(id) && canGive(content, character, k, act, state));
    return { ask, stored, effects: answer ? [{ learn: answer.id }] : [] };
  });
  // A trigger's question may be one of the topics', with its button's "Ask: ".
  const live = triggersOf(content, state, character).flatMap(({ ask, onFire }) => {
    if (ask === undefined) return [];
    const topic = storyAsk(topics, ask);
    return [{ ask, stored: topic ? topic.stored : ask, effects: onFire.find(({ when }) => allHold(content, state, when))?.effects ?? [] }];
  });
  const hints = content.acts.flatMap((act) =>
    goalTree(act)
      .filter((placed) => act.id !== state.act || state.goals.includes(placed.goal.id) || !isGoalShown(state, placed))
      .map(({ goal }) => ({ ask: hintAskPrompt(goal.name), stored: null, effects: [] })),
  );
  const said = storedLines(content).saidTo(character).map((say) => ({ ask: say.replaceAll('{protagonist}', content.protagonist.name), stored: say, effects: [] }));
  // "Ask for: Glass of milk" is a button of the game's, made from the item.
  const askedFor = (Object.hasOwn(content.characters, character) ? (content.characters[character as CharacterId]?.triggers ?? []) : [])
    .filter(({ ask }) => ask === undefined)
    .flatMap(({ onFire }) => onFire.flatMap(({ effects }) => effects))
    .flatMap((e) => ('give' in e && Object.hasOwn(content.items, e.give) ? [{ ask: offerEcho({ kind: 'ask', trigger: '', item: e.give, name: content.items[e.give]!.name }), stored: null, effects: [] }] : []));
  return [...live, ...topics, ...hints, ...said, ...askedFor];
}

export const storyAsk = (asks: readonly StoryAsk[], ask: string): StoryAsk | undefined => asks.find((a) => sameQuestion(a.ask, ask));
