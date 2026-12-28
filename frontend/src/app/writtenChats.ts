import { ANSWER_PREFIX, CHAT_GOODBYE, CHAT_TOPICS_SHOWN, type CharacterId, type ChatStage, type ChatTopic, chatNow, chatStages, type DialogueTurn, type GameState, type Offer, REFER_PREFIX, type WrittenChats } from '../domain';
import type { DialogueBackend } from '../presentation/ui';
import { apply, triggerOf } from '../rules';
import { alike, covers, retells } from './alike';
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

/** Whether a trigger answers, or names who can answer, what several townsfolk may know (spread knowledge), not something this character is the one to ask about. */
function isGossip(content: GameSession['content'], character: string, trigger: string): boolean {
  const prefix = [ANSWER_PREFIX, REFER_PREFIX].find((p) => trigger.startsWith(p));
  if (prefix === undefined) return false;
  const id = trigger.slice(prefix.length);
  const item = Object.hasOwn(content.knowledge, id) ? content.knowledge[id] : undefined;
  if (!item?.spread || item.spread.among.length < 2) return false;
  const known: readonly string[] = (Object.hasOwn(content.characters, character) ? content.characters[character as CharacterId]?.knows : undefined) ?? [];
  return !known.includes(id);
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
    chats[character] = [...own.map((stage) => byId.get(stage.id) ?? stage), ...stages.filter((stage) => !own.some((o) => o.id === stage.id))];
  }
  return { chats };
}

/**
 * The written chats to play: the ones the engine ships, with the game's own (content/chats.json,
 * schema 1.94, which a game from Annie brings: the chats fixed in dev mode) laid over them by stage.
 */
export const gameChats = (content: GameSession['content']): (() => Promise<WrittenChats>) =>
  content.chats ? () => loadWrittenChats().then((shipped) => overlayChats(shipped, content.chats!)) : loadWrittenChats;

const HEARD_KEY = 'punland:heard';

/**
 * What was heard in each character's written chats, kept in the browser for the game under way (its
 * seed), so the questions answered don't come back once the page is loaded again (blind run
 * 2026-12-28). A new game starts with nothing heard.
 */
export function keptHeard(
  storage: Pick<Storage, 'getItem' | 'setItem'> | null,
  seed: number | undefined,
): { asked: Map<string, Set<string>>; keep: () => void } {
  const asked = new Map<string, Set<string>>();
  if (seed === undefined) return { asked, keep: () => undefined };
  try {
    const kept = JSON.parse(storage?.getItem(HEARD_KEY) ?? 'null') as { seed?: unknown; heard?: unknown } | null;
    if (kept?.seed === seed && typeof kept.heard === 'object' && kept.heard !== null) {
      for (const [character, keys] of Object.entries(kept.heard)) {
        if (Array.isArray(keys)) asked.set(`${character}/heard`, new Set(keys.filter((key) => typeof key === 'string')));
      }
    }
  } catch {
    // Blocked or spoilt storage: nothing was heard.
  }
  const keep = () => {
    const heard = [...asked].filter(([key]) => key.endsWith('/heard')).map(([key, keys]) => [key.slice(0, -'/heard'.length), [...keys]]);
    try {
      storage?.setItem(HEARD_KEY, JSON.stringify({ seed, heard: Object.fromEntries(heard) }));
    } catch {
      // Full or blocked: it is heard for this visit alone.
    }
  };
  return { asked, keep };
}

/** The dialogue with written chats when offline, which dev mode's chat editor reads and rewrites. */
export interface WrittenChatsBackend extends DialogueBackend {
  /** The written chats as they stand, with any stage fixed this visit. */
  current(): Promise<WrittenChats>;
  /** A stage edited in dev mode and saved to Annie (app/chatEdits.ts) plays from now on, without a reload. */
  rewrite(character: string, stage: ChatStage): void;
  /** Dev mode stepped back in the game: what was heard in earlier conversations is forgotten, so an undone chat plays again. */
  forget(): void;
}

/**
 * `asked` holds what was asked in each character's conversation (the story's own questions by trigger,
 * with their words under `<character>/story`, and what was heard in all of them under
 * `<character>/heard`), and `offered` the questions on its
 * buttons since its last turn; the playtest harness keeps both between its commands. `keep` is
 * called as what was heard changes, for the next visit to the page (`keptHeard`).
 */
export function writtenChats(
  session: Pick<GameSession, 'content' | 'state' | 'offers'>,
  online: DialogueBackend,
  offline: () => boolean,
  load: () => Promise<WrittenChats> = gameChats(session.content),
  asked: Map<string, Set<string>> = new Map(),
  offered: Map<string, readonly ChatTopic[]> = new Map(),
  keep: () => void = () => undefined,
): WrittenChatsBackend {
  let loaded: Promise<WrittenChats> | null = null;
  /** The questions asked and triggers set off so far in each character's conversation, which aren't offered again. */
  const done = (character: string) => {
    if (!asked.has(character)) asked.set(character, new Set());
    return asked.get(character)!;
  };
  /** The words of the story's own questions among them, kept beside them in `asked`. */
  const storyDone = (character: string) => done(`${character}/story`);
  /**
   * The questions answered so far in any conversation with the character, each with its reply: not
   * offered again on a later visit while there is something new to ask, or the reply has changed
   * (play-test 2026-12-27: the same questions came back at every visit).
   */
  const heard = (character: string) => done(`${character}/heard`);
  const heardKey = (topic: ChatTopic) => `${topic.ask}\n${topic.reply}`;
  /** The same, of this conversation alone: what was told in it is not offered again before the next, in other words neither. */
  const told = (character: string) => done(`${character}/told`);
  const toldIn = (keys: ReadonlySet<string>, topic: ChatTopic) =>
    !topic.gives &&
    [...keys].some((key) => {
      const [ask, reply] = [key.slice(0, key.indexOf('\n')), key.slice(key.indexOf('\n') + 1)];
      return retells({ ask, reply }, topic);
    });
  const hear = (character: string, topic: ChatTopic) => {
    heard(character).add(heardKey(topic));
    told(character).add(heardKey(topic));
    keep();
  };
  /**
   * What the cat can say that sets one of the character's triggers off (an answer, or a trigger
   * with `ask`) and the line it says for it: asked in the chat, like the AI's triggers, so the
   * conversation goes on after it (Alex 2026-12-16: an answer's button ended the talk).
   */
  const sayingsOf = (character: string, at: GameState) => {
    const all = session.offers(character, at).flatMap((offer) => {
      if (offer.kind !== 'say' || done(character).has(offer.trigger)) return [];
      const line = triggerOf(session.content, at, character, offer.trigger)?.line;
      return line ? [{ text: offer.text, trigger: offer.trigger, line, gossip: isGossip(session.content, character, offer.trigger) }] : [];
    });
    // Two of them can ask the same in other words (a trigger's `ask` and an open question): one is enough.
    const said = [...storyDone(character)];
    const repeats = (s: { text: string }, i: number) => [...said, ...all.slice(0, i).map(({ text }) => text)].some((text) => alike(text, s.text));
    return { open: all.filter((s, i) => !repeats(s, i)), folded: all.filter(repeats).map((s) => s.trigger) };
  };
  const sayings = (character: string) => sayingsOf(character, session.state).open;
  const optionsOf = (chats: WrittenChats, character: string, stay: boolean, at: GameState) => {
    const { content } = session;
    const topics = chatNow(chats, content, at, character)?.topics ?? [];
    const buttons = session.offers(character, at);
    // What the story answers is offered by the story when it is time, never again as a plain question;
    // a line the cat says by himself is no question at all.
    const story = storyAsks(content, at, character);
    const stored = storedLines(content);
    const open = sayingsOf(character, at).open;
    const free = topics.filter((t) => !storyAsk(story, t.ask) && stored.automatic('player', t.ask) === null && !done(character).has(t.ask) && !coveredByOffer(t.ask, buttons));
    // The same question in other words is offered once, and not again once asked: the story's before the chat's, one that gives something before one that only talks.
    const left: ChatTopic[] = [];
    // A trigger's id among them is one word, never a question.
    const asks = [...done(character)].filter((ask) => ask.includes(' '));
    for (const topic of [...free.filter((t) => t.gives), ...free.filter((t) => !t.gives)]) {
      const story = [...open.map((s) => s.text), ...storyDone(character)].some((text) => covers(text, topic.ask));
      const again = [...asks, ...left.map((t) => t.ask)].some((ask) => alike(ask, topic.ask));
      const retold = toldIn(told(character), topic) || left.some((t) => retells(t, topic));
      if (topic.gives || !(story || again || retold)) left.push(topic);
    }
    // Nor is a question he asked at an earlier visit, in other words: the same words with another reply are news.
    const before = [...heard(character)].map((key) => key.slice(0, key.indexOf('\n')));
    const asksAgain = (t: ChatTopic) => before.some((ask) => ask !== t.ask && alike(ask, t.ask));
    const fresh = left.filter((t) => t.gives || !(toldIn(heard(character), t) || asksAgain(t)));
    // With nothing new to ask, what the character says at this point of the story can be asked for
    // again, not the colour that always holds (blind run 2026-12-28: the cop told of his name and
    // the beetroot family at every visit).
    const current = new Set(chatStages(chats, content, at, character)[0]?.topics.map((t) => t.ask));
    const shown = new Set((fresh.length > 0 || open.length > 0 ? fresh : left.filter((t) => current.has(t.ask))).slice(0, CHAT_TOPICS_SHOWN));
    offered.set(character, [...shown]);
    return [
      ...open.map((s) => ({ text: s.text, ...(s.gossip && { gossip: true }) })),
      ...topics.filter((t) => shown.has(t)).map((t) => ({ text: t.ask, ...(!t.gives && { aside: true }) })),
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
  /** The state once a topic's gifts are given, which happens as its reply is said, after the turn. */
  const given = (state: GameState, character: string, topic: ChatTopic | undefined): GameState =>
    topic?.gives ? apply(session.content, state, { type: 'gifts', character, gives: topic.gives }).state : state;
  const scripted = (line: string, options: DialogueTurn['options'], ended = false): DialogueTurn => ({
    line,
    options,
    ended,
    reason: 'scripted',
  });
  /**
   * A reply, with what the cat can say next, or none when the reply ends the conversation. What he
   * can say is read `at` the state the reply leaves: what it set off or gave comes after the turn,
   * and a question it settles is not to be offered under it.
   */
  const answer = (line: string, chats: WrittenChats, character: string, stay: boolean, ends = false, at: GameState = session.state): DialogueTurn => {
    if (ends) return scripted(line, [], true);
    const folded = [...new Set([session.state, at].flatMap((state) => sayingsOf(character, state).folded))];
    return { ...scripted(line, optionsOf(chats, character, stay, at)), ...(folded.length > 0 && { folded }) };
  };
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
    forget() {
      for (const [key, questions] of asked) if (key.endsWith('/heard')) questions.clear();
      keep();
    },
    async turn(character, reply, carrying, facts, showing, fired, said, stay, onPartial) {
      if (!offline()) return online.turn(character, reply, carrying, facts, showing, fired, said, stay, onPartial);
      loaded ??= load();
      const chats = await loaded;
      const now = chatNow(chats, session.content, session.state, character) ?? { opening: '', topics: [] };
      const opening = reply === null && showing === undefined && fired === undefined;
      if (opening) {
        done(character).clear();
        storyDone(character).clear();
        told(character).clear();
      }
      // The player speaks first: the character says nothing until something is picked.
      if (opening) return { ...answer('', chats, character, stay === true), silent: true };
      // An item shown or a trigger set off: the game's own line for it plays (rules `offers`).
      if (reply === null) return answer('', chats, character, stay === true);
      const saying = sayings(character).find((s) => s.text === reply);
      if (saying) {
        const written = writtenAnswer(chats, character, saying.text, saying.trigger);
        done(character).add(saying.trigger);
        storyDone(character).add(saying.text);
        if (written) {
          done(character).add(written.ask);
          hear(character, written);
        }
        const after = given(apply(session.content, session.state, { type: 'trigger', character, trigger: saying.trigger }).state, character, written);
        return { ...answer(written?.reply ?? saying.line, chats, character, stay === true, written?.ends, after), fired: [saying.trigger], ...(written?.gives && { gives: written.gives }) };
      }
      // The reply before may have moved the story to another stage: a question still on a button is answered all the same.
      const topic = [...now.topics, ...(offered.get(character) ?? [])].find((t) => t.ask === reply);
      // The line the cat walked up with starts the chat: the opening answers it.
      if (!topic) return { ...answer(now.opening, chats, character, stay === true), opened: true };
      done(character).add(topic.ask);
      hear(character, topic);
      return { ...answer(topic.reply, chats, character, stay === true, topic.ends, given(session.state, character, topic)), ...(topic.gives && { gives: topic.gives }) };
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
