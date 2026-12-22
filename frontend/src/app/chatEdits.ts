import { type ActId, type ChatStage, type ChatTopic, chatStages, type Content, type GameState, nameOf, sameAsk, type WrittenChats } from '../domain';
import type { ChatEditTarget, ChatLine, EditedLine } from '../presentation/ui';
import { ANNIE_ORIGIN } from './annie';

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
export function editTargets(chats: WrittenChats, content: Content, state: GameState, character: string): ChatEditTarget[] {
  const act = content.acts.find((a) => a.id === state.act);
  const holding = chatStages(chats, content, state, character).map((stage) => ({
    id: stage.id,
    label: `${stage.id}${(stage.when?.length ?? 0) === 0 ? ' (any time)' : ''}${stage.note ? `: ${short(stage.note)}` : ''}`,
  }));
  return [...holding, { id: NEW_STAGE, label: `A new stage, ${act ? act.name : 'this act'} only` }];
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
 * one it was asked as (or now asks), and new topics first, so they are offered before the rest.
 */
export function withFixedChat(stage: ChatStage, chat: FixedChat): ChatStage {
  const topics = [...stage.topics];
  const added: ChatTopic[] = [];
  for (const { was, ...topic } of chat.topics) {
    const { ask } = topic;
    const at = topics.findIndex((t) => t.ask === was || t.ask === ask);
    if (at >= 0) topics[at] = topic;
    else if (!added.some((t) => t.ask === ask)) added.push(topic);
  }
  return { ...stage, opening: chat.opening ?? stage.opening, topics: [...added, ...topics] };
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

/** The chat's lines, each of the character's marked when the written chats close the conversation on it. */
function withEnds(lines: readonly ChatLine[], stages: readonly ChatStage[], character: string): (ChatLine & { ends?: boolean })[] {
  const closing = stages.flatMap((s) => s.topics).filter((t) => t.ends);
  let asked = '';
  return lines.map((line) => {
    if (line.by === 'player') asked = line.text;
    return line.by === character && closing.some((t) => sameAsk(t.ask, asked)) ? { ...line, ends: true } : line;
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
    lines: readonly (ChatLine & { ends?: boolean })[];
    targets: readonly ChatEditTarget[];
    cutscene?: boolean;
    save(lines: readonly EditedLine[], target: string): Promise<string | null>;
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
    const written = await chats();
    open(host, {
      title,
      character,
      name,
      lines: withEnds(lines, chatStages(written, content, state, character), character),
      targets: editTargets(written, content, state, character),
      save: async (edited, target) => {
        const chat = fixedChat(edited, character);
        if (chat.opening === undefined && chat.topics.length === 0) return 'Nothing to save: no line of theirs is left.';
        const stage = withFixedChat(targetStage(written, state, character, target, new Date().toISOString().slice(0, 10)), chat);
        const problem = await saveToAnnie(annie, character, stage, fetch);
        if (problem === null) rewrite(character, stage);
        return kept(edited, problem);
      },
    });
  };
}
