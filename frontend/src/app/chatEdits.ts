import { type ActId, type ChatStage, type ChatTopic, chatStages, type Content, type GameState, nameOf, type WrittenChats } from '../domain';
import type { ChatEditTarget, ChatLine, EditedLine } from '../presentation/ui';
import { ANNIE_ORIGIN } from './annie';

/**
 * Fixing a chat in dev mode (scenes spec, "Dev mode", "Fixing a chat", Alex 2026-12-16): on the dev
 * site, playing a game from Annie, the chat drawer's "Edit chat" lists the chat just had; the lines
 * as fixed are kept in Annie as the character's written chat (content/chats.json, schema 1.93) for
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
  const topics: { ask: string; was: string; reply: string[] }[] = [];
  for (const line of lines) {
    if (line.text === '') continue;
    if (line.by === 'player') topics.push({ ask: line.text, was: line.was, reply: [] });
    else if (line.by === character) (topics.at(-1)?.reply ?? opening).push(line.text);
  }
  return {
    ...(opening.length > 0 && { opening: opening.join(' ') }),
    topics: topics.filter((t) => t.reply.length > 0).map((t) => ({ ask: t.ask, was: t.was, reply: t.reply.join(' ') })),
  };
}

/**
 * The stage with the fixed chat in it: its opening, if the chat had one; each topic in place of the
 * one it was asked as (or now asks), and new topics first, so they are offered before the rest.
 */
export function withFixedChat(stage: ChatStage, chat: FixedChat): ChatStage {
  const topics = [...stage.topics];
  const added: ChatTopic[] = [];
  for (const { ask, was, reply } of chat.topics) {
    const at = topics.findIndex((t) => t.ask === was || t.ask === ask);
    if (at >= 0) topics[at] = { ask, reply };
    else if (!added.some((t) => t.ask === ask)) added.push({ ask, reply });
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

/** Keeps a character's stage in the Annie project; answers null when kept, or why not. */
export async function saveToAnnie(
  annie: AnnieRef,
  character: string,
  stage: ChatStage,
  fetch: typeof globalThis.fetch = globalThis.fetch.bind(globalThis),
): Promise<string | null> {
  let res: Response;
  try {
    res = await fetch(
      `${ANNIE_ORIGIN}/api/projects/${encodeURIComponent(annie.project)}/game/chats/${encodeURIComponent(character)}`,
      {
        method: 'POST',
        headers: { Authorization: `Bearer ${annie.token}`, 'Content-Type': 'application/json' },
        body: JSON.stringify({ stage }),
      },
    );
  } catch {
    return 'Not saved: Annie could not be reached.';
  }
  if (res.ok) return null;
  if (res.status === 401 || res.status === 403)
    return "Not saved: this browser's Annie token can only read the game. Connect it again from Annie (the game's Dev site page), then try again.";
  const body: unknown = await res.json().catch(() => null);
  const error = typeof body === 'object' && body !== null && typeof (body as { error?: unknown }).error === 'string' ? (body as { error: string }).error : '';
  return `Not saved: ${error || `Annie answered ${res.status}`}.`;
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
    lines: readonly ChatLine[];
    targets: readonly ChatEditTarget[];
    save(lines: readonly EditedLine[], target: string): Promise<string | null>;
  }) => void,
  fetch?: typeof globalThis.fetch,
): (character: string, lines: readonly ChatLine[], host: HTMLElement) => Promise<void> {
  return async (character, lines, host) => {
    const { content, state, chats } = read();
    const written = await chats();
    open(host, {
      title: nameOf(content, state, character),
      character,
      name: (by) => (by === 'player' ? content.protagonist.name : nameOf(content, state, by)),
      lines,
      targets: editTargets(written, content, state, character),
      save: async (edited, target) => {
        const chat = fixedChat(edited, character);
        if (chat.opening === undefined && chat.topics.length === 0) return 'Nothing to save: no line of theirs is left.';
        const stage = withFixedChat(targetStage(written, state, character, target, new Date().toISOString().slice(0, 10)), chat);
        const problem = await saveToAnnie(annie, character, stage, fetch);
        if (problem === null) rewrite(character, stage);
        return problem;
      },
    });
  };
}
