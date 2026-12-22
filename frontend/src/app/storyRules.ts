import {
  type Act,
  ANSWER_PREFIX,
  type Character,
  type Condition,
  type Content,
  type Deal,
  type Effect,
  firedKey,
  type GameState,
  type Goal,
  goalAsk,
  goalTree,
  type Hotspot,
  isCommonKnowledge,
  isJoinDeal,
  type Knowledge,
  type Outcome,
  type Trigger,
} from '../domain';
import type { StoryRules } from '../presentation/ui';
import { offerEcho } from '../presentation/ui';
import { allHold, canGive, JOIN_QUESTION, REVEAL_QUESTION } from '../rules';

/**
 * What the story itself requires and gives in a character's chats, read from where the game stores
 * it, for Edit chat to show and change (scenes spec, "Fixing a chat", Alex 2026-12-22): the
 * character's triggers and deals, the facts it can tell, the outcomes of its improvised
 * conversations, and what its hotspots do.
 */

/** A step to a list in an object: a field, a place in a list, or the one with an id. */
type Step = string | number | { readonly id: string };

/** Where a list of conditions or effects is stored: an object of the game, and the way to the list in it. */
export interface RuleRef {
  readonly kind: 'character' | 'conversation' | 'knowledge' | 'question' | 'room';
  readonly id: string;
  readonly path: readonly Step[];
}

/** Something the story does in the character's chats. */
export interface StoryMoment extends StoryRules {
  /** What the player says that sets it off, as the chat has it. */
  readonly asks: readonly string[];
  /** What the chat has for the game's own buttons that set it off ("Ask for: Glass of milk"), each closing the conversation. */
  readonly buttons: readonly string[];
  /** What the character says as it happens, as stored. */
  readonly lines: readonly string[];
  /** As the game keeps that it has happened; none for what it keeps no track of. */
  readonly fired?: string;
}

/** A list's key in the editor: where it is stored, in one word. */
const keyOf = (ref: RuleRef): string => JSON.stringify(ref);
export const refOf = (key: string): RuleRef => JSON.parse(key) as RuleRef;

const requires = (ref: RuleRef, conditions: readonly Condition[] | undefined, label = 'Requires') => ({ key: keyOf(ref), label, conditions: conditions ?? [] });
const gives = (ref: RuleRef, effects: readonly Effect[] | undefined, label = 'Gives') => ({ key: keyOf(ref), label, effects: effects ?? [] });

const characterOf = (content: Content, id: string): Character | undefined => (Object.hasOwn(content.characters, id) ? (content.characters as Record<string, Character>)[id] : undefined);
const itemName = (content: Content, item: string): string => (Object.hasOwn(content.items, item) ? content.items[item]!.name : item);
const either = (names: readonly string[]): string => names.join(' or ');
const present = (lines: readonly (string | undefined)[]): string[] => lines.filter((line): line is string => line !== undefined && line !== '');
const shownAs = (content: Content, item: string): string => offerEcho({ kind: 'show', item, name: itemName(content, item) });

/** What the player says asking for what `effects` give, when the game makes the question from the item. */
const askedFor = (content: Content, effects: readonly Effect[]): string[] =>
  effects.flatMap((e) => ('give' in e ? [offerEcho({ kind: 'ask', trigger: '', item: e.give, name: itemName(content, e.give) })] : []));

/** One of the character's own triggers. */
function triggerMoment(content: Content, character: string, trigger: Trigger): StoryMoment {
  const at = (...path: Step[]): RuleRef => ({ kind: 'character', id: character, path: ['triggers', { id: trigger.id }, ...path] });
  const ways = trigger.onFire.length;
  return {
    title: trigger.condition,
    asks: present([trigger.ask]),
    buttons: [
      ...(trigger.ask !== undefined ? [] : trigger.onFire.flatMap(({ effects }) => askedFor(content, effects))),
      ...(trigger.useItem !== undefined ? [shownAs(content, trigger.useItem)] : []),
    ],
    lines: present([trigger.line]),
    fired: firedKey(character, trigger.id),
    notes: ['Happens once in a game.', ...(trigger.useItem !== undefined ? [`Showing ${itemName(content, trigger.useItem)} sets it off too.`] : [])],
    lists: [
      requires(at('when'), trigger.when),
      ...trigger.onFire.flatMap(({ when, effects }, i) => {
        const which = ways > 1 ? ` (${i + 1} of ${ways}, the first that fits)` : '';
        return [
          ...(ways > 1 || when !== undefined ? [requires(at('onFire', i, 'when'), when, `Gives this${which} only when`)] : []),
          gives(at('onFire', i, 'effects'), effects, `Gives${which}`),
        ];
      }),
    ],
  };
}

/** An outcome of one of the character's improvised conversations. */
function outcomeMoment(content: Content, character: string, conversation: string, node: string, outcome: Outcome): StoryMoment {
  const at = (field: string): RuleRef => ({ kind: 'conversation', id: conversation, path: ['nodes', { id: node }, 'outcomes', { id: outcome.id }, field] });
  return {
    title: outcome.when,
    asks: [outcome.line ?? outcome.when],
    buttons: [...askedFor(content, outcome.effects), ...(outcome.useItem !== undefined ? [shownAs(content, outcome.useItem)] : [])],
    lines: present([outcome.line]),
    fired: firedKey(character, outcome.id),
    notes: ['Happens once in a game.', ...(outcome.next !== null ? ['The conversation then goes on by itself.'] : [])],
    lists: [requires(at('requires'), outcome.requires), gives(at('effects'), outcome.effects)],
  };
}

/** One of the character's deals: telling the player what it takes, and giving it. */
function dealMoments(content: Content, character: string, deal: Deal): StoryMoment[] {
  const at = (...path: Step[]): RuleRef => ({ kind: 'character', id: character, path: ['deals', { id: deal.id }, ...path] });
  const joins = isJoinDeal(deal) && !deal.show?.length;
  const items = deal.show ?? [];
  const instruments = (characterOf(content, character)?.plays ?? []).map(({ instrument }) => content.instruments[instrument]?.name ?? instrument);
  const giving: StoryMoment = {
    title: `Deal: ${deal.asks}`,
    asks: [],
    buttons: [
      ...items.map((item) => shownAs(content, item)),
      ...(joins ? instruments.flatMap((name) => [`Ask to join: on ${name.toLowerCase()}`, `Ask to switch: to ${name.toLowerCase()}`]) : []),
      deal.say !== undefined ? `Say: ${deal.say}` : `Ask: ${deal.asks}`,
    ],
    lines: present([deal.gives.line]),
    fired: firedKey(character, deal.id),
    notes: [
      ...(items.length > 0 ? [`He has to show ${either(items.map((item) => itemName(content, item)))}.`] : []),
      ...(deal.repeat ? [] : ['Happens once in a game.']),
    ],
    lists: [requires(at('when'), deal.when, 'On offer only when'), requires(at('requires'), deal.requires), gives(at('gives', 'effects'), deal.gives.effects)],
  };
  const { reveal } = deal;
  if (!reveal) return [giving];
  return [
    giving,
    {
      title: `Saying what the deal takes: ${deal.asks}`,
      asks: [],
      buttons: [joins ? JOIN_QUESTION : REVEAL_QUESTION],
      lines: present([reveal.line ?? deal.asks]),
      notes: [],
      lists: [requires(at('reveal', 'when'), reveal.when), gives(at('reveal', 'effects'), reveal.effects)],
    },
  ];
}

type Topic = { readonly question: Content['questions'][number] } | { readonly goal: Goal; readonly act: Act };

/** A fact the character can tell, for the questions and objectives it answers. */
function factMoment(content: Content, character: Character | undefined, id: string, fact: Knowledge): StoryMoment {
  const topics: Topic[] = fact.answers.flatMap((answered): Topic[] => {
    const question = content.questions.find((q) => (q.id as string) === answered);
    if (question) return [{ question }];
    return content.acts.flatMap((act) => goalTree(act).flatMap(({ goal }) => (goal.id === answered ? [{ goal, act }] : [])));
  });
  return {
    title: `Tells him: ${fact.fact}`,
    asks: topics.map((topic) => ('question' in topic ? `Ask: ${topic.question.text}` : goalAsk(topic.goal))),
    buttons: [],
    lines: present([fact.line]),
    fired: firedKey(id, `${ANSWER_PREFIX}${fact.id}`),
    notes: [
      'He doesn’t know it yet.',
      ...topics.map((topic) => ('question' in topic ? `The question “${topic.question.text}” is open.` : `Or the objective “${topic.goal.name}” (${topic.act.name}) is on his list and not done.`)),
      ...(character?.knows?.includes(fact.id) || !isCommonKnowledge(fact) ? [] : ['Anyone in town can tell him this.']),
    ],
    lists: [
      ...topics.flatMap((topic) =>
        'question' in topic
          ? [
              requires({ kind: 'question', id: topic.question.id, path: ['opensWhen'] }, topic.question.opensWhen, `“${topic.question.text}” opens by itself when`),
              requires({ kind: 'question', id: topic.question.id, path: ['closesWhen'] }, topic.question.closesWhen, `“${topic.question.text}” closes when`),
            ]
          : [],
      ),
      gives({ kind: 'knowledge', id: fact.id, path: ['effects'] }, fact.effects, 'Gives, besides the fact'),
    ],
  };
}

const says = (effects: readonly Effect[]): Extract<Effect, { say: string }>[] => effects.filter((e): e is Extract<Effect, { say: string }> => 'say' in e);

/** What one of the character's hotspots does, or a hotspot where the player says something to it. */
function hotspotMoments(content: Content, character: string, room: string, hotspot: Hotspot, changes: (effect: Effect) => boolean): StoryMoment[] {
  const theirs = 'entity' in hotspot.target && hotspot.target.entity === character;
  const place = content.rooms[room]!.place.name;
  return hotspot.interactions.flatMap(({ verb, item, when, effects }, i) => {
    const asked = says(effects).filter(({ to }) => to === character);
    if (asked.length === 0 && !(theirs && effects.some(changes))) return [];
    const at = (field: string): RuleRef => ({ kind: 'room', id: room, path: ['hotspots', { id: hotspot.id }, 'interactions', i, field] });
    const act = item !== undefined ? `using ${itemName(content, item)} on` : verb === 'look' ? 'looking at' : verb === 'talk' ? 'talking to' : 'using';
    return [
      {
        title: `In ${place}, ${act} ${hotspot.name ?? characterOf(content, character)?.name ?? hotspot.id}`,
        asks: asked.map(({ say }) => say.replaceAll('{protagonist}', content.protagonist.name)),
        buttons: theirs && item !== undefined ? [shownAs(content, item)] : [],
        lines: says(effects).filter(({ by }) => by === character).map(({ say }) => say),
        notes: [],
        lists: [requires(at('when'), when), gives(at('effects'), effects)],
      },
    ];
  });
}

/** What the character's own triggers, improvised conversations and deals do. */
function ownMoments(content: Content, character: string): StoryMoment[] {
  const own = characterOf(content, character);
  return [
    ...(own?.triggers ?? []).map((trigger) => triggerMoment(content, character, trigger)),
    ...Object.values(content.conversations)
      .filter((c) => c.character === character)
      .flatMap((c) => Object.values(c.nodes).flatMap((node) => (node.type === 'improv' ? (node.outcomes ?? []).map((o) => outcomeMoment(content, character, c.id, node.id, o)) : []))),
    ...(own?.deals ?? []).flatMap((deal) => dealMoments(content, character, deal)),
  ];
}

/** Everything the story does in the character's chats; `changes` tells what an effect gives from what only plays. */
export function storyMoments(content: Content, state: GameState, character: string, changes: (effect: Effect) => boolean): StoryMoment[] {
  const own = characterOf(content, character);
  return [
    ...ownMoments(content, character),
    ...Object.values(content.knowledge)
      .filter((fact) => fact.answers.length > 0 && canGive(content, character, fact, undefined, state))
      .map((fact) => factMoment(content, own, character, fact)),
    ...Object.entries(content.rooms).flatMap(([room, { hotspots }]) => hotspots.flatMap((hotspot) => hotspotMoments(content, character, room, hotspot, changes))),
  ];
}

/**
 * Which of the moments the player's line set off: of those it could be, the one that happened
 * last, else the first that can happen now, else the first.
 */
export function momentOf(content: Content, state: GameState, moments: readonly StoryMoment[], isAsk: (ask: string) => boolean): StoryMoment | undefined {
  const could = moments.filter((m) => [...m.asks, ...m.buttons].some(isAsk));
  const happened = (m: StoryMoment) => (m.fired === undefined ? -1 : state.fired.lastIndexOf(m.fired));
  const last = could.reduce<StoryMoment | undefined>((a, b) => (happened(b) > (a ? happened(a) : -1) ? b : a), undefined);
  return last ?? could.find((m) => m.lists.every((list) => !('conditions' in list) || allHold(content, state, [...list.conditions]))) ?? could[0];
}

/** The object that holds a list, and the field it is in; null when the content has no such place. */
function holderOf(content: Content, { kind, id, path }: RuleRef): { holder: Record<string, unknown>; field: string } | null {
  const objects = { character: content.characters, conversation: content.conversations, knowledge: content.knowledge, room: content.rooms };
  let at: unknown = kind === 'question' ? content.questions.find((q) => q.id === id) : (objects[kind] as Record<string, unknown>)[id];
  for (const step of path.slice(0, -1)) {
    if (typeof at !== 'object' || at === null) return null;
    if (typeof step !== 'object') at = (at as Record<string | number, unknown>)[step];
    else at = Array.isArray(at) ? at.find((v: { id?: unknown }) => v.id === step.id) : (at as Record<string, unknown>)[step.id];
  }
  return typeof at === 'object' && at !== null ? { holder: at as Record<string, unknown>, field: path.at(-1) as string } : null;
}

/** A list as the content being played has it; null for none. */
export function ruleAt(content: Content, ref: RuleRef): readonly unknown[] | null {
  const found = holderOf(content, ref);
  return found ? ((found.holder[found.field] as readonly unknown[] | undefined) ?? null) : null;
}

/**
 * A list as the game's file writes it, which is how Annie stores it: a floor point of a room in
 * metres is `{x, z}` there, and read in as `{x, y}`. A character's effects name no room, so it is
 * metres once every room is (Annie refuses a list that isn't as it holds it).
 */
export function asStored(content: Content, list: readonly unknown[]): readonly unknown[] {
  if (!Object.values(content.rooms).every(({ units }) => units === 'metres')) return list;
  const written = (value: unknown): unknown => {
    if (Array.isArray(value)) return value.map(written);
    if (typeof value !== 'object' || value === null) return value;
    const { x, y } = value as { x?: unknown; y?: unknown };
    if (typeof x === 'number' && typeof y === 'number' && Object.keys(value).length === 2) return { x, z: y };
    return Object.fromEntries(Object.entries(value).map(([key, held]) => [key, written(held)]));
  };
  return list.map(written);
}

/** Puts a list in place in the content being played, as Annie now stores it. */
export function setRule(content: Content, ref: RuleRef, now: readonly unknown[]): void {
  const found = holderOf(content, ref);
  if (!found) return;
  const { holder, field } = found;
  if (now.length === 0 && field !== 'effects') delete holder[field];
  else holder[field] = now;
}
