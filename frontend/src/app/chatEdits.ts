import { type ActId, type ChatGift, type ChatStage, type ChatTopic, chatStages, type Condition, type Content, type Effect, type GameState, nameOf, type WrittenChats } from '../domain';
import type { ChatEditTarget, ChatLine, EditableLine, EditableOption, EditedLine, EditedOption, OptionChanges, Picker } from '../presentation/ui';
import { ANNIE_ORIGIN } from './annie';
import { type StoredLines, storedLines } from './storedLines';
import { sameQuestion, type StoryAsk, storyAsk, storyAsks, withoutButton } from './storyAsks';
import { conditionPicker, giftPicker, stageContext } from './chatConditions';

/**
 * Fixing a chat in dev mode (scenes spec, "Dev mode", "Fixing a chat", Alex 2026-12-16): on the dev
 * site, playing a game from Annie, the chat drawer's "Edit chat" lists the chat just had; the lines
 * as fixed are kept in Annie as the character's written chat (content/chats.json, schema 1.94) for
 * where the story is now, which Character AI "Offline" then plays word for word.
 */

/** The Annie project the game is played from, and this browser's token for it. */
export interface AnnieRef {
  readonly project: string;
  readonly token: string;
}

/** The target that keeps the chat as a new stage, for the act being played only. */
export const NEW_STAGE = '+new';

/** Where a chat with `character` can be kept now: its stages that hold, most particular first, then a new one. */
export function editTargets(chats: WrittenChats, content: Content, state: GameState, character: string, picker: Picker<Condition> = conditionPicker(content, state)): ChatEditTarget[] {
  const act = content.acts.find((a) => a.id === state.act);
  const holding = chatStages(chats, content, state, character).map((stage) => ({
    id: stage.id,
    label: `${stage.id}${(stage.when?.length ?? 0) === 0 ? ' (any time)' : ''}${stage.note ? `: ${short(stage.note)}` : ''}`,
    context: stageContext(picker, stage.when),
  }));
  return [...holding, { id: NEW_STAGE, label: `A new stage, ${act ? act.name : 'this act'} only`, context: stageContext(picker, [{ act: state.act as ActId }]) }];
}

const short = (text: string): string => (text.length > 60 ? `${text.slice(0, 57).trimEnd()}…` : text);

/** The chat as a written chat: the character's first lines open it, each of the player's lines asks, and the character's lines after it reply. */
export interface FixedChat {
  readonly opening?: string;
  readonly topics: readonly (ChatTopic & { readonly was: string })[];
}

export function fixedChat(lines: readonly EditedLine[], character: string): FixedChat {
  const opening: string[] = [];
  const topics: { ask: string; was: string; reply: string[]; ends?: true }[] = [];
  for (const line of lines) {
    if (line.ends && topics.length > 0) topics.at(-1)!.ends = true;
    if (line.text === '') continue;
    if (line.by === 'player') topics.push({ ask: line.text, was: line.was, reply: [] });
    else if (line.by === character) (topics.at(-1)?.reply ?? opening).push(line.text);
  }
  return {
    ...(opening.length > 0 && { opening: opening.join(' ') }),
    topics: topics.filter((t) => t.reply.length > 0).map((t) => ({ ask: t.ask, was: t.was, reply: t.reply.join(' '), ...(t.ends && { ends: t.ends }) })),
  };
}

/**
 * The stage with the fixed chat in it: its opening, if the chat had one; each topic in place of the
 * one it was asked as (or now asks), keeping when that shows and what it gives, and new topics first, so they are
 * offered before the rest.
 */
export function withFixedChat(stage: ChatStage, chat: FixedChat): ChatStage {
  const topics = [...stage.topics];
  const added: ChatTopic[] = [];
  for (const { was, ...topic } of chat.topics) {
    const { ask } = topic;
    const at = topics.findIndex((t) => sameQuestion(t.ask, was) || sameQuestion(t.ask, ask));
    if (at >= 0) topics[at] = { ...topic, ...(topics[at]!.when && { when: topics[at]!.when }), ...(topics[at]!.gives && { gives: topics[at]!.gives }) };
    else if (!added.some((t) => t.ask === ask)) added.push(topic);
  }
  return { ...stage, opening: chat.opening ?? stage.opening, topics: [...added, ...topics] };
}

/** The stage with the options asked as `ask` changed: when it shows (gone with `never`) and what it gives; the same stage when it has none. */
export function withOption(stage: ChatStage, ask: string, { when, gives }: OptionChanges): ChatStage {
  if ((when === undefined && gives === undefined) || !stage.topics.some((t) => sameQuestion(t.ask, ask))) return stage;
  return {
    ...stage,
    topics: stage.topics.flatMap((topic) => {
      if (!sameQuestion(topic.ask, ask)) return [topic];
      if (when === 'never') return [];
      const { when: whenWas, gives: gaveWas, ...rest } = topic;
      const [shows, given] = [when ?? whenWas ?? [], gives ?? gaveWas ?? []];
      return [{ ...rest, ...(shows.length > 0 && { when: shows }), ...(given.length > 0 && { gives: given }) }];
    }),
  };
}

/**
 * The stages an edit changes, the target first when it does: the target with the chat's lines and
 * how each of its options stands, and every other stage that holds now and offers an option that
 * was changed, so the option isn't offered the old way from there.
 */
export function editedStages(target: ChatStage, holding: readonly ChatStage[], lines: readonly EditedLine[], others: readonly EditedOption[], character: string): ChatStage[] {
  const chat = fixedChat(lines, character);
  const mine = lines.filter((line) => line.by === 'player');
  let fixed = chat.opening === undefined && chat.topics.length === 0 ? target : withFixedChat(target, chat);
  for (const { text, was, when, gives } of mine) fixed = withOption(fixed, text || was, { ...(when && { when }), ...(gives && { gives }) });
  const changes: EditedOption[] = [...mine.map((line) => ({ ask: line.was, ...line.changes })), ...others];
  const change = (stage: ChatStage) => changes.reduce((s, option) => withOption(s, option.ask, option), stage);
  const rest = holding.filter((stage) => stage.id !== target.id).map((stage) => ({ stage, now: change(stage) }));
  const kept = change(fixed);
  return [...(kept === target ? [] : [kept]), ...rest.filter(({ stage, now }) => now !== stage).map(({ now }) => now)];
}

/** The chat's lines, with how each of the player's stands: as the written chats say, or the story when it answers. */
function withOptions(lines: readonly EditableLine[], topics: readonly ChatTopic[], story: readonly StoryAsk[], tell: (effects: readonly Effect[]) => string[]): EditableLine[] {
  return lines.map((line) => {
    if (line.by !== 'player' || line.automatic !== undefined) return line;
    const topic = topics.find((t) => sameQuestion(t.ask, line.text));
    const moment = storyAsk(story, line.text);
    return { ...line, gives: topic?.gives ?? [], ...(moment ? { when: 'story', story: tell(moment.effects) } : { when: topic?.when ?? [] }) };
  });
}

/** The written questions of the stages that hold that the chat didn't ask, each once, shown now or not. */
function otherOptions(lines: readonly ChatLine[], topics: readonly ChatTopic[], story: readonly StoryAsk[]): EditableOption[] {
  const said = lines.filter((line) => line.by === 'player').map((line) => line.text);
  return topics
    .filter((topic, i) => !said.some((ask) => sameQuestion(ask, topic.ask)) && !storyAsk(story, topic.ask) && topics.findIndex((t) => sameQuestion(t.ask, topic.ask)) === i)
    .map(({ ask, when, gives }) => ({ ask, when: when ?? [], gives: gives ?? [] }));
}

/** The stage a target names, or a new one for the act being played (an id the character has no stage by). */
export function targetStage(chats: WrittenChats, state: GameState, character: string, target: string, today: string): ChatStage {
  const stages = Object.hasOwn(chats.chats, character) ? chats.chats[character]! : [];
  const found = target === NEW_STAGE ? undefined : stages.find((s) => s.id === target);
  if (found) return found;
  let n = 1;
  while (stages.some((s) => s.id === `fixed-${n}`)) n += 1;
  return {
    id: `fixed-${n}`,
    when: [{ act: state.act as ActId }],
    note: `Fixed in dev mode from a chat, ${today}.`,
    opening: '',
    topics: [],
  };
}

/** Posts to the Annie project's game; answers null when Annie took it, or why not. */
async function postToAnnie(annie: AnnieRef, path: string, body: unknown, fetch: typeof globalThis.fetch): Promise<string | null> {
  let res: Response;
  try {
    res = await fetch(`${ANNIE_ORIGIN}/api/projects/${encodeURIComponent(annie.project)}/game/${path}`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${annie.token}`, 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  } catch {
    return 'Not saved: Annie could not be reached.';
  }
  if (res.ok) return null;
  if (res.status === 401 || res.status === 403)
    return "Not saved: this browser's Annie token can't save here. Connect it again from Annie (the game's Dev site page), then try again.";
  const answer: unknown = await res.json().catch(() => null);
  const error = typeof answer === 'object' && answer !== null && typeof (answer as { error?: unknown }).error === 'string' ? (answer as { error: string }).error : '';
  return `Not saved: ${error || `Annie answered ${res.status}`}.`;
}

/** Keeps a character's stage in the Annie project; answers null when kept, or why not. */
export const saveToAnnie = (
  annie: AnnieRef,
  character: string,
  stage: ChatStage,
  fetch: typeof globalThis.fetch = globalThis.fetch.bind(globalThis),
): Promise<string | null> => postToAnnie(annie, `chats/${encodeURIComponent(character)}`, { stage }, fetch);

/** Fixes one stored line in the Annie project, wherever it is said word for word; answers null when fixed, or why not. */
export const saveLineToAnnie = (
  annie: AnnieRef,
  was: string,
  text: string,
  fetch: typeof globalThis.fetch = globalThis.fetch.bind(globalThis),
): Promise<string | null> => postToAnnie(annie, 'lines', { was, text }, fetch);

/**
 * Keeps a cutscene's fixed lines in the Annie project (POST /game/lines): each line edited says the
 * fix wherever the game stores it word for word. Answers null when all are kept, or why not.
 */
export async function saveLinesToAnnie(
  annie: AnnieRef,
  lines: readonly EditedLine[],
  fetch: typeof globalThis.fetch = globalThis.fetch.bind(globalThis),
): Promise<string | null> {
  const fixed = lines.filter((line) => line.text !== '' && line.text !== line.was.trim());
  if (fixed.length === 0) return 'Nothing to save: no line was changed.';
  const problems: string[] = [];
  for (const line of fixed) {
    const problem = await saveLineToAnnie(annie, line.was, line.text, fetch);
    if (problem !== null) problems.push(`“${short(line.was)}”: ${problem}`);
  }
  return problems.length === 0 ? null : problems.join(' ');
}

/** The chat's lines, those the game said by itself with what it stores for them: a scripted line of either, or of someone else there. */
const withAutomatic = (lines: readonly ChatLine[], stored: StoredLines, story: readonly StoryAsk[]): EditableLine[] =>
  lines.map((line) => {
    const automatic = line.by === 'player' && storyAsk(story, line.text) ? null : stored.automatic(line.by, line.text);
    return automatic === null ? line : { ...line, automatic };
  });

/**
 * The edited lines the game stores itself, as it stores them: those it said by itself, and the
 * player's own that the story answers, without their button's "Ask: ". Only those changed; a
 * question made from an objective's name is no stored line, and is told in `problems`.
 */
export function storedFixes(edited: readonly EditedLine[], story: readonly StoryAsk[]): { fixes: EditedLine[]; problems: string[] } {
  const fixes: EditedLine[] = [];
  const problems: string[] = [];
  for (const line of edited) {
    if (line.automatic !== undefined) {
      if (line.text === '') problems.push(`“${short(line.was)}”: Not removed: the game says this line by itself, so it can be reworded here, not dropped.`);
      else if (line.text !== line.automatic.trim()) fixes.push({ by: line.by, text: line.text, was: line.automatic });
      continue;
    }
    const moment = line.by === 'player' && line.text !== '' ? storyAsk(story, line.was) : undefined;
    const text = withoutButton(line.text);
    if (!moment || text === '' || text === withoutButton(line.was)) continue;
    if (moment.stored === null) problems.push(`“${short(line.was)}”: Not saved: the game makes this question from its objective's name. Change the objective in Annie.`);
    else fixes.push({ by: line.by, text, was: moment.stored });
  }
  return { fixes, problems };
}

/** The chat's lines, each of the character's marked when the written chats close the conversation on it. */
function withEnds(lines: readonly EditableLine[], stages: readonly ChatStage[], character: string): EditableLine[] {
  const closing = stages.flatMap((s) => s.topics).filter((t) => t.ends);
  let asked = '';
  return lines.map((line) => {
    if (line.automatic !== undefined) return line;
    if (line.by === 'player') asked = line.text;
    return line.by === character && closing.some((t) => sameQuestion(t.ask, asked)) ? { ...line, ends: true } : line;
  });
}

/** For a chat edited once it is over (app/spokenLines.ts). */
export interface PastChat {
  /** The game as the chat ended: the stages that held then are where it can be kept. */
  readonly state: GameState;
  /** Told the chat's lines as fixed once Annie kept them. */
  saved(lines: readonly ChatLine[]): void;
}

/** The chat's lines with the fixes in: a line emptied is gone, one that wasn't there to edit stays. */
export function withFixes(lines: readonly ChatLine[], edited: readonly EditedLine[]): ChatLine[] {
  const left = [...edited];
  return lines.flatMap((line) => {
    const at = left.findIndex((e) => e.by === line.by && e.was === line.text);
    if (at < 0) return [line];
    const [fix] = left.splice(at, 1);
    // A line the game says by itself is edited as it is stored: left alone, it stays as it was said.
    if (fix!.automatic !== undefined && (fix!.text === '' || fix!.text === fix!.automatic.trim())) return [line];
    return fix!.text === '' ? [] : [{ by: line.by, text: fix!.text }];
  });
}

/** What "Edit chat" opens with: whom it was with, the names of who spoke, and where it can go. */
export function chatEditing(
  read: () => { content: Content; state: GameState; chats: () => Promise<WrittenChats> },
  annie: AnnieRef,
  rewrite: (character: string, stage: ChatStage) => void,
  open: (host: HTMLElement, options: {
    title: string;
    character: string;
    name(by: string): string;
    lines: readonly EditableLine[];
    targets: readonly ChatEditTarget[];
    cutscene?: boolean;
    others?: readonly EditableOption[];
    pickers?: { conditions: Picker<Condition>; gifts: Picker<ChatGift> };
    save(lines: readonly EditedLine[], target: string, others?: readonly EditedOption[]): Promise<string | null>;
  }) => void,
  fetch?: typeof globalThis.fetch,
): (character: string, lines: readonly ChatLine[], host: HTMLElement, cutscene?: boolean, past?: PastChat) => Promise<void> {
  return async (character, lines, host, cutscene = false, past) => {
    const { content, state: now, chats } = read();
    const state = past?.state ?? now;
    /** Tells the log of the chat once its fixes are kept. */
    const kept = (edited: readonly EditedLine[], problem: string | null) => {
      if (problem === null) past?.saved(withFixes(lines, edited));
      return problem;
    };
    const title = nameOf(content, state, character);
    const name = (by: string) => (by === 'player' ? content.protagonist.name : nameOf(content, state, by));
    if (cutscene) {
      // A cutscene's lines are the game's stored lines: each fixed one is fixed where Annie keeps it.
      open(host, { title, character, name, lines, targets: [], cutscene: true, save: async (edited) => kept(edited, await saveLinesToAnnie(annie, edited, fetch)) });
      return;
    }
    const all = await chats();
    const picker = conditionPicker(content, state);
    const holding = chatStages(all, content, state, character);
    const gifts = giftPicker(content);
    const topics = holding.flatMap((stage) => stage.topics);
    const story = storyAsks(content, state, character);
    const stored = storedLines(content);
    const chat = withAutomatic(lines, stored, story);
    open(host, {
      title,
      character,
      name,
      lines: withOptions(withEnds(chat, holding, character), topics, story, gifts.effects),
      targets: editTargets(all, content, state, character, picker),
      others: otherOptions(lines, topics.filter((t) => stored.automatic('player', t.ask) === null), story),
      pickers: { conditions: picker, gifts },
      save: async (edited, target, others = []) => {
        const latest = await chats();
        // The lines the game says by itself are no part of the written chat, nor a question in it.
        const written = edited.filter((line) => line.automatic === undefined);
        const { fixes, problems } = storedFixes(edited, story);
        const stages = editedStages(
          targetStage(latest, state, character, target, new Date().toISOString().slice(0, 10)),
          chatStages(latest, content, state, character),
          written,
          others,
          character,
        );
        if (stages.length === 0 && fixes.length === 0 && problems.length === 0) return 'Nothing to save: no line of theirs is left, and no option was changed.';
        for (const stage of stages) {
          const problem = await saveToAnnie(annie, character, stage, fetch);
          if (problem !== null) return problem;
          rewrite(character, stage);
        }
        // Fixed where the game keeps them, and in the game being played.
        for (const fix of fixes) {
          const problem = await saveLinesToAnnie(annie, [fix], fetch);
          if (problem === null) stored.fix(fix.was, fix.text);
          else problems.push(problem);
        }
        if (problems.length === 0) return kept(edited, null);
        return `${stages.length > 0 ? 'The rest of the chat is saved. ' : ''}${problems.join(' ')}`;
      },
    });
  };
}
