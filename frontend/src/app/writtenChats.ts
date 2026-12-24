import { CHAT_GOODBYE, CHAT_TOPICS_SHOWN, type ChatStage, type ChatTopic, chatNow, type DialogueTurn, type Offer, type WrittenChats } from '../domain';
import type { DialogueBackend } from '../presentation/ui';
import { apply, triggerOf } from '../rules';
import type { GameSession } from './session';
import { storedLines } from './storedLines';
import { sameQuestion, storyAsk, storyAsks } from './storyAsks';

/** The written chats the game ships (content/chats.json), made from the character prompts: fetched as their own chunk, only offline. */
export const loadWrittenChats = (): Promise<WrittenChats> =>
  import('../content/chats.json').then((m) => m.default as WrittenChats);

/**
 * The characters' turns without the AI, when the player picks "Offline" in Settings > Character AI:
 * each character says its written lines for where the story is now (domain/chats.ts), the cat picks
 * a question, and what moves the story on stays on the game's own buttons, which a `scripted` turn
 * brings up. Songs, the week's news and the board's story fall back to the game's own too. With
 * any other choice, `online` answers.
 */
/** The words that say what a line is about: longer than three letters, lower case. */
const words = (text: string): Set<string> => new Set(text.toLowerCase().match(/[a-z']{4,}/g) ?? []);

/**
 * Whether a written question asks for what one of the game's buttons does (the button's item by
 * name, or most of its words): the button stays, the question goes, so picking it never only talks
 * about what the button would really do.
 */
export function coveredByOffer(ask: string, offers: readonly Offer[]): boolean {
  const said = ask.toLowerCase();
  const asked = words(ask);
  return offers.some((offer) => {
    if ((offer.kind === 'show' || offer.kind === 'ask') && said.includes(offer.name.toLowerCase())) return true;
    if (offer.kind !== 'say' && offer.kind !== 'deal' && offer.kind !== 'hint') return false;
    const own = [...words(offer.text)];
    return own.length > 0 && own.filter((w) => asked.has(w)).length / own.length >= 0.6;
  });
}

/**
 * Written chats laid over others: each stage of `over` takes the place of the stage with its id in
 * `base`, and the rest of `over` comes after a character's own.
 */
export function overlayChats(base: WrittenChats, over: WrittenChats['chats']): WrittenChats {
  const chats: Record<string, readonly ChatStage[]> = { ...base.chats };
  for (const [character, stages] of Object.entries(over)) {
    const own = chats[character] ?? [];
    const byId = new Map(stages.map((stage) => [stage.id, stage]));
    // A stage fixed without its own ways to begin keeps the shipped ones.
    const over = (stage: ChatStage): ChatStage => {
      const fixed = byId.get(stage.id);
      if (!fixed) return stage;
      return !fixed.openers && stage.openers ? { ...fixed, openers: stage.openers } : fixed;
    };
    chats[character] = [...own.map(over), ...stages.filter((stage) => !own.some((o) => o.id === stage.id))];
  }
  return { chats };
}

/**
 * The written chats to play: the ones the engine ships, with the game's own (content/chats.json,
 * schema 1.94, which a game from Annie brings: the chats fixed in dev mode) laid over them by stage.
 */
export const gameChats = (content: GameSession['content']): (() => Promise<WrittenChats>) =>
  content.chats ? () => loadWrittenChats().then((shipped) => overlayChats(shipped, content.chats!)) : loadWrittenChats;

/** The dialogue with written chats when offline, which dev mode's chat editor reads and rewrites. */
export interface WrittenChatsBackend extends DialogueBackend {
  /** The written chats as they stand, with any stage fixed this visit. */
  current(): Promise<WrittenChats>;
  /** A stage edited in dev mode and saved to Annie (app/chatEdits.ts) plays from now on, without a reload. */
  rewrite(character: string, stage: ChatStage): void;
}

export function writtenChats(
  session: Pick<GameSession, 'content' | 'state' | 'offers'>,
  online: DialogueBackend,
  offline: () => boolean,
  load: () => Promise<WrittenChats> = gameChats(session.content),
): WrittenChatsBackend {
  let loaded: Promise<WrittenChats> | null = null;
  /** The questions asked and triggers set off so far in each character's conversation, which aren't offered again. */
  const asked = new Map<string, Set<string>>();
  const done = (character: string) => {
    if (!asked.has(character)) asked.set(character, new Set());
    return asked.get(character)!;
  };
  /**
   * What the cat can say that sets one of the character's triggers off (an answer, or a trigger
   * with `ask`) and the line it says for it: asked in the chat, like the AI's triggers, so the
   * conversation goes on after it (Alex 2026-12-16: an answer's button ended the talk).
   */
  const sayings = (character: string) =>
    session.offers(character).flatMap((offer) => {
      if (offer.kind !== 'say' || done(character).has(offer.trigger)) return [];
      const line = triggerOf(session.content, session.state, character, offer.trigger)?.line;
      return line ? [{ text: offer.text, trigger: offer.trigger, line }] : [];
    });
  const optionsOf = (character: string, topics: readonly ChatTopic[], stay: boolean) => {
    const buttons = session.offers(character);
    // What the story answers is offered by the story when it is time, never again as a plain question;
    // a line the cat says by himself is no question at all.
    const story = storyAsks(session.content, session.state, character);
    const stored = storedLines(session.content);
    const left = topics.filter((t) => !storyAsk(story, t.ask) && stored.automatic('player', t.ask) === null && !done(character).has(t.ask) && !coveredByOffer(t.ask, buttons));
    const shown = new Set([...left.filter((t) => t.gives), ...left.filter((t) => !t.gives)].slice(0, CHAT_TOPICS_SHOWN));
    return [
      ...sayings(character).map((s) => ({ text: s.text })),
      ...left.filter((t) => shown.has(t)).map((t) => ({ text: t.ask, ...(!t.gives && { aside: true }) })),
      ...(stay ? [] : [{ text: CHAT_GOODBYE, leave: true }]),
    ];
  };
  /**
   * The character's written answer to what sets a trigger off, in place of the trigger's own line:
   * a chat fixed in dev mode keeps the whole exchange as a topic, in a stage that holds once it was
   * had, so the stages are read as things stand now and then as they stand after the trigger.
   */
  const writtenAnswer = (chats: WrittenChats, character: string, ask: string, trigger: string): ChatTopic | undefined => {
    const { content, state } = session;
    const find = (at: typeof state) => chatNow(chats, content, at, character)?.topics.find((t) => sameQuestion(t.ask, ask));
    return find(state) ?? find(apply(content, state, { type: 'trigger', character, trigger }).state);
  };
  const scripted = (line: string, options: DialogueTurn['options'], ended = false): DialogueTurn => ({
    line,
    options,
    ended,
    reason: 'scripted',
  });
  /** A reply, with what the cat can say next, or none when the reply ends the conversation. */
  const answer = (line: string, character: string, topics: readonly ChatTopic[], stay: boolean, ends = false): DialogueTurn =>
    ends ? scripted(line, [], true) : scripted(line, optionsOf(character, topics, stay));
  const wrapped: WrittenChatsBackend = {
    current: () => (loaded ??= load()),
    rewrite(character, stage) {
      const before = loaded ?? load();
      loaded = before.then(({ chats }) => {
        const stages = Object.hasOwn(chats, character) ? chats[character]! : [];
        const at = stages.findIndex((s) => s.id === stage.id);
        const next = at >= 0 ? stages.map((s, i) => (i === at ? stage : s)) : [...stages, stage];
        return { chats: { ...chats, [character]: next } };
      });
    },
    async turn(character, reply, carrying, facts, showing, fired, said, stay, onPartial) {
      if (!offline()) return online.turn(character, reply, carrying, facts, showing, fired, said, stay, onPartial);
      loaded ??= load();
      const chats = await loaded;
      const now = chatNow(chats, session.content, session.state, character) ?? { opening: '', openers: [], topics: [] };
      const opening = reply === null && showing === undefined && fired === undefined;
      if (opening) asked.set(character, new Set());
      if (opening) {
        // The player speaks first: unless a line leading in has been said, the character waits for one.
        if (said !== undefined || now.openers.length === 0) return scripted(now.opening, optionsOf(character, now.topics, stay === true));
        const starts = [
          // What moves the story on comes first: with few buttons, it is the further ways in that go.
          ...sayings(character).map((s) => ({ text: s.text })),
          ...now.openers.map((text) => ({ text, opener: true as const })),
          ...(stay === true ? [] : [{ text: CHAT_GOODBYE, leave: true }]),
        ];
        return { ...scripted('', starts), silent: true };
      }
      // An item shown or a trigger set off: the game's own line for it plays (rules `offers`).
      if (reply === null) return scripted('', optionsOf(character, now.topics, stay === true));
      const saying = sayings(character).find((s) => s.text === reply);
      if (saying) {
        const written = writtenAnswer(chats, character, saying.text, saying.trigger);
        done(character).add(saying.trigger);
        if (written) done(character).add(written.ask);
        return { ...answer(written?.reply ?? saying.line, character, now.topics, stay === true, written?.ends), fired: [saying.trigger], ...(written?.gives && { gives: written.gives }) };
      }
      const topic = now.topics.find((t) => t.ask === reply);
      // Anything else starts the chat (an opener, or the line the cat walked up with): the opening answers it.
      if (!topic) return { ...answer(now.opening, character, now.topics, stay === true), opened: true };
      done(character).add(topic.ask);
      return { ...answer(topic.reply, character, now.topics, stay === true, topic.ends), ...(topic.gives && { gives: topic.gives }) };
    },
  };
  // Without the AI the game makes its own songs, news and stories: these answer null when offline.
  if (online.compose) wrapped.compose = (...args) => (offline() ? Promise.resolve(null) : online.compose!(...args));
  if (online.directWeek) wrapped.directWeek = (...args) => (offline() ? Promise.resolve(null) : online.directWeek!(...args));
  if (online.composeMemories) {
    wrapped.composeMemories = (...args) => (offline() ? Promise.resolve(null) : online.composeMemories!(...args));
  }
  if (online.tellStory) wrapped.tellStory = (...args) => (offline() ? Promise.resolve(null) : online.tellStory!(...args));
  return wrapped;
}
