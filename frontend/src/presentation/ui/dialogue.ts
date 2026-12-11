import {
  ANSWER_PREFIX,
  characterDealNotYet,
  DEAL_GIVE_PREFIX,
  type DialogueTurn,
  type FallbackReason,
  type GameEvent,
  type GameFacts,
  gameFacts,
  matchedHintTopics,
  type MemorySongPick,
  nameOf,
  namesIn,
  type Offer,
  type ShowMatch,
  type SongPick,
  type WeekDirectorInput,
  type WeekDirectorProposal,
  withBandName,
} from '../../domain';
import { createVoiceBurst, type SoundPlayer } from '../audio';
import type { Session } from '../session';
import { PLAYER_COLOUR, speakerColour } from './colours';

/** The backend's side of a conversation (services/dialogue.ts). */
export interface DialogueBackend {
  /**
   * The character's answer to `reply`, or its opening line for null; null when there is no answer.
   * `carrying`, the items the cat carries, and `facts`, the rest of the game's state, are what the
   * character's brief may depend on.
   */
  turn(
    character: string,
    reply: string | null,
    carrying: readonly string[],
    facts?: GameFacts,
    showing?: string,
    fired?: string,
  ): Promise<DialogueTurn | null>;
  /**
   * A song composed by the AI from the picks (worlds spec, "A song from the dream"): its lines, or
   * null when there is none, and the game composes one itself. Without it, the game always does.
   */
  compose?(picks: readonly SongPick[], facts: GameFacts): Promise<string[] | null>;
  /**
   * The week director's bounded outcomes and news (progress spec, "The week director", #571):
   * returns the proposal, or null when offline/unavailable so the engine runs the seeded fallback.
   */
  directWeek?(input: WeekDirectorInput, facts: GameFacts): Promise<WeekDirectorProposal | null>;
  /**
   * A song composed and scored (1–5) by the AI from three memories (schema 1.48, #543, #544), or
   * null when unavailable or malformed, so the game falls back to authored lines and tag score.
   */
  composeMemories?(memories: readonly MemorySongPick[], facts: GameFacts): Promise<{ lines: string[]; score: number } | null>;
}

export interface DialoguePanel {
  readonly element: HTMLElement;
}

/**
 * The reaction returned explicitly by `showItem` after dispatching `{ type: 'show', ... }`: the
 * item shown, every matching trigger/answer/deal fired in order, and their joined offline line.
 */
export interface ShowReaction {
  readonly item: string;
  readonly fired: readonly ShowMatch[];
  readonly line?: string;
}

/** Maps the first backend-known match (`trigger`, `answer`, or `deal`) to `TurnRequest.fired`. */
function backendFiredId(fired: readonly ShowMatch[]): string | undefined {
  for (const match of fired) {
    if (match.kind === 'trigger') return match.id;
    if (match.kind === 'answer') return `${ANSWER_PREFIX}${match.id}`;
    if (match.kind === 'deal') return `${DEAL_GIVE_PREFIX}${match.id}`;
  }
  return undefined;
}

/** Matches the backend's limit on a reply (dialogue.py, REPLY_MAX; PUNLAND_REPLY_MAX_CHARS, 300 by default). */
const REPLY_MAX = 300;

/** Why the AI didn't answer, told to the player under the character's line (dialogue spec, "Never silent while a character holds what you need"). */
export const FALLBACK_NOTES: Record<FallbackReason, string> = {
  unavailable: "The improvised chat isn't answering just now. Talk again in a little while.",
  offline: "The game can't reach the improvised chat just now. Talk again in a little while.",
  busy: 'Lots of chatter at once. Wait a moment, then talk again.',
  signedOut: 'You have been signed out. Sign in again to chat.',
  turns: "That's all your improvised chat for today: characters say only their set lines until tomorrow.",
  budget: 'The improvised chat is resting for today: characters say only their set lines until tomorrow.',
};
/** Reasons the next turn may well get an answer: the player can type again. */
const PASSING: readonly FallbackReason[] = ['unavailable', 'offline', 'busy'];
export const OVER_NOTE = 'The conversation is over.';
export const OFFERS_NOTE = 'You can still show or ask for what you need.';

/** An offer's button text: showing an item, asking for one, or taking a deal's offline face. */
export function offerText(offer: Offer): string {
  if (offer.kind === 'say' || offer.kind === 'deal' || offer.kind === 'hint') return offer.text;
  return offer.kind === 'show' ? `Show: ${offer.name}` : `Ask for: ${offer.name}`;
}

/**
 * The conversation panel (dialogue spec): the character's line, three numbered suggested
 * replies, a box to type one's own (Enter says it, Shift+Enter starts a new line), and Leave. It opens on the session's `conversationStarted`
 * and closes when the player leaves or the room changes, dropping an answer still on its way.
 * While it is open the rules refuse the player's other input, so clicks elsewhere in the room do
 * nothing: only the panel and Leave are played. The backend answers every turn, with a canned
 * line of the character's and the reason when the AI didn't answer; a reply that
 * sets off one of the character's triggers dispatches `trigger`, and one that ends it dispatches
 * `leave` (the room is the player's again, the last line staying up until they walk, with "The
 * conversation is over." under it) and goes to `on.ended`. A turn the AI didn't answer says why
 * under the line (FALLBACK_NOTES) and offers what the character still holds for the player
 * (session `offers`: "Show: <item>", "Ask for: <item>"), keeping the conversation open while there
 * is any (dialogue spec, "Never silent while a character holds what you need"); picking one
 * dispatches `offer`, closes the panel and goes to `on.ended`. Number keys pick a reply, Escape
 * leaves; leaving, with Escape or Leave, dispatches `leave` and goes to `on.left`.
 */
export function createDialoguePanel(
  doc: Document,
  session: Session,
  backend: DialogueBackend,
  on: { left(): void; ended?(): void; turn?(character: string, turn: DialogueTurn): void },
  sound?: Pick<SoundPlayer, 'blip'>,
): DialoguePanel {
  const voice = createVoiceBurst(sound);
  const panel = doc.createElement('section');
  panel.className = 'dialogue';
  panel.setAttribute('role', 'dialog');
  panel.hidden = true;
  const name = doc.createElement('h2');
  name.className = 'dialogue-name';
  const said = doc.createElement('p');
  said.className = 'dialogue-said';
  const line = doc.createElement('p');
  line.className = 'dialogue-line';
  line.setAttribute('aria-live', 'polite');
  const options = doc.createElement('ol');
  options.className = 'dialogue-options';
  // Why the AI didn't answer, and whether the conversation is over.
  const note = doc.createElement('p');
  note.className = 'dialogue-note';
  note.setAttribute('role', 'status');
  note.hidden = true;
  const own = doc.createElement('form');
  own.className = 'dialogue-own';
  const field = doc.createElement('textarea');
  field.rows = 2;
  field.maxLength = REPLY_MAX;
  field.autocomplete = 'off';
  field.placeholder = 'Or say something of your own';
  field.setAttribute('aria-label', 'Your reply');
  // How much of the limit the reply uses, shown once the player starts typing.
  const count = doc.createElement('span');
  count.className = 'dialogue-count';
  count.setAttribute('aria-live', 'polite');
  count.hidden = true;
  const counted = () => {
    count.textContent = `${field.value.length}/${REPLY_MAX}`;
    count.hidden = field.value.length === 0;
  };
  field.addEventListener('input', counted);
  const send = doc.createElement('button');
  send.type = 'submit';
  send.textContent = 'Say';
  own.append(field, count, send);
  const actions = doc.createElement('div');
  actions.className = 'dialogue-actions';
  const leave = doc.createElement('button');
  leave.type = 'button';
  leave.className = 'dialogue-leave';
  leave.textContent = 'Leave';
  const showButton = doc.createElement('button');
  showButton.type = 'button';
  showButton.className = 'dialogue-show';
  showButton.textContent = 'Show';
  showButton.setAttribute('aria-controls', 'dialogue-show-tray');
  showButton.setAttribute('aria-expanded', 'false');
  showButton.hidden = true;
  // Dev-only badge showing which model answered this turn (and why it fell back); always hidden in production.
  const sourceBadge = doc.createElement('span');
  sourceBadge.className = 'dialogue-source';
  sourceBadge.setAttribute('role', 'status');
  sourceBadge.hidden = true;
  actions.append(leave, showButton, sourceBadge);
  const showTray = doc.createElement('div');
  showTray.className = 'dialogue-show-tray';
  showTray.id = 'dialogue-show-tray';
  showTray.setAttribute('role', 'group');
  showTray.setAttribute('aria-label', 'Show an item');
  showTray.hidden = true;
  const showList = doc.createElement('ul');
  showList.className = 'dialogue-show-items';
  showList.setAttribute('role', 'list');
  showList.setAttribute('aria-label', 'Items to show');
  showTray.append(showList);
  // The drawer (style.css .dialogue): who it is with and the buttons over the talk so far, the
  // exchanges before this one in the log, then this one, the replies to pick and one's own.
  const log = doc.createElement('ol');
  log.className = 'dialogue-log';
  log.setAttribute('aria-label', 'Said before');
  const talk = doc.createElement('div');
  talk.className = 'dialogue-talk';
  talk.append(log, said, line, note);
  const head = doc.createElement('header');
  head.className = 'dialogue-head';
  head.append(name, actions);
  panel.append(head, talk, options, own, showTray);
  /** Keeps the newest line in sight at the foot of the talk. */
  const toFoot = () => {
    talk.scrollTop = talk.scrollHeight;
  };
  /** Moves what is up now (one's own line, then the character's) into the log, above the next exchange. */
  const archive = () => {
    for (const [text, mine] of [
      [said, true],
      [line, false],
    ] as const) {
      const words = text.hidden ? '' : (text.textContent ?? '');
      if (!words || words === '…') continue;
      const entry = doc.createElement('li');
      entry.className = mine ? 'dialogue-log-mine' : 'dialogue-log-theirs';
      entry.textContent = words;
      entry.style.color = text.style.color;
      log.append(entry);
    }
  };
  // On a phone, the reply box stays in sight over the on-screen keyboard: a keyboard that lies
  // over the page (iOS) lifts the panel by its height (style.css, .ui.phone), and the panel
  // scrolls the box into view as the screen shrinks.
  const view = doc.defaultView;
  const keyboard = view?.visualViewport;
  const keepInSight = () => {
    if (view && keyboard) {
      const over = Math.max(0, view.innerHeight - keyboard.height - keyboard.offsetTop);
      panel.style.setProperty('--keyboard', `${Math.round(over)}px`);
    }
    if (doc.activeElement === field) field.scrollIntoView?.({ block: 'nearest' });
  };
  keyboard?.addEventListener('resize', keepInSight);
  view?.addEventListener('resize', keepInSight);
  field.addEventListener('focus', keepInSight);

  let character = '';
  // A cutscene's chat: its lines show here, with no replies to pick, until it ends.
  let scripted = false;
  // Whether the conversation has ended (only Leave remains).
  let isOver = false;
  // Counts conversations, so an answer to one that has ended is dropped.
  let conversation = 0;

  let fellBackLine = false;
  // Last non-player line spoken in the current interaction before `conversationStarted` (#606).
  let lastSpoken: { character: string; line: string } | null = null;

  const closeTray = () => {
    if (showTray.hidden) return;
    showTray.hidden = true;
    showButton.setAttribute('aria-expanded', 'false');
  };

  const updateShowButton = () => {
    const canShow = !scripted && !isOver && session.state.inventory.carried.length > 0;
    showButton.hidden = !canShow;
    if (!canShow) closeTray();
  };

  const itemName = (id: string) => (Object.hasOwn(session.content.items, id) ? session.content.items[id]!.name : id);

  const renderTray = () => {
    showList.replaceChildren(
      ...session.state.inventory.carried.map((id) => {
        const b = doc.createElement('button');
        b.type = 'button';
        const img = doc.createElement('img');
        img.alt = '';
        img.src = `items/${id}.svg`;
        const label = doc.createElement('span');
        label.textContent = itemName(id);
        b.append(img, label);
        b.addEventListener('click', () => showItem(id));
        const li = doc.createElement('li');
        li.append(b);
        return li;
      }),
    );
  };

  const clearSource = () => {
    sourceBadge.hidden = true;
    sourceBadge.textContent = '';
    sourceBadge.classList.remove('fallback');
    delete sourceBadge.dataset.model;
  };

  const close = () => {
    conversation += 1;
    scripted = false;
    isOver = false;
    closeTray();
    clearSource();
    voice.stop();
    log.replaceChildren();
    // Nothing of this conversation carries into the next one's log.
    said.textContent = '';
    said.hidden = true;
    line.textContent = '';
    line.hidden = true;
    panel.hidden = true;
  };

  const button = (text: string, onClick: () => void, i: number, mark?: string) => {
    const b = doc.createElement('button');
    b.type = 'button';
    const number = doc.createElement('span');
    number.className = 'dialogue-number';
    number.setAttribute('aria-hidden', 'true');
    number.textContent = String(i + 1);
    b.append(number, text);
    if (mark) {
      // What picking it also does: "(Show: Broken guitar)", "(Leave)".
      const tag = doc.createElement('span');
      tag.className = 'dialogue-mark';
      tag.textContent = `(${mark})`;
      b.append(tag);
    }
    b.addEventListener('click', onClick);
    const item = doc.createElement('li');
    item.append(b);
    return item;
  };

  // Showing, asking for, or taking a deal's offline face ends the conversation and plays it.
  const pick = (offer: Offer) => {
    close();
    if (offer.kind === 'show') session.dispatch({ type: 'offer', character, item: offer.item });
    else if (offer.kind === 'hint') session.dispatch({ type: 'offer', character, hint: offer.target });
    else if (offer.kind === 'deal') {
      session.dispatch({
        type: 'offer',
        character,
        deal: offer.deal,
        action: offer.action,
        ...(offer.choice !== undefined && { choice: offer.choice }),
      });
    } else session.dispatch({ type: 'offer', character, trigger: offer.trigger });
    on.ended?.();
  };

  const answered = (
    answer: DialogueTurn | null,
    alreadyEnded = false,
    showFiredLine = false,
    openingLine?: string,
    showingItem = false,
  ) => {
    // No turn at all is the backend out of reach.
    const turn: DialogueTurn = answer ?? { line: '', options: [], ended: true, reason: 'offline' };
    const reason = turn.reason ?? undefined;
    if (turn.source) {
      sourceBadge.textContent = turn.source.fallback
        ? `${turn.source.model} (fallback: ${turn.source.fallback})`
        : turn.source.model;
      sourceBadge.classList.toggle('fallback', Boolean(turn.source.fallback));
      sourceBadge.dataset.model = turn.source.model;
      sourceBadge.hidden = false;
    } else {
      clearSource();
    }
    on.turn?.(character, turn);
    const who = name.textContent ?? '';
    const sub = (text: string) => withBandName(text, session.state.bandName);
    // Keep a scripted line the character just spoke leading into this talk when the AI didn't answer
    // or sent no opening line, rather than replacing it with "lost in thought" (#606).
    const keptScripted = openingLine !== undefined && !showFiredLine && (reason !== undefined || !turn.line);
    // A character is never silent: with no line from the backend, it is lost in thought, in so many words.
    line.textContent = keptScripted
      ? sub(openingLine)
      : turn.line
        ? sub(turn.line)
        : reason
          ? `${who} seems lost in thought for a moment.`
          : '';
    // The player speaks first: the opening turn is only the ways to begin.
    line.hidden = line.textContent === '';
    // Triggers/deals the model set off (up to 3, in order, #536): the rules re-check each against the previous state.
    const fires = Array.isArray(turn.fired) ? turn.fired : turn.fired ? [turn.fired] : [];
    for (const trigger of fires) {
      const choice = turn.choices?.[trigger];
      session.dispatch({ type: 'trigger', character, trigger, ...(choice !== undefined && { choice }) });
    }
    fellBackLine = false;
    if (reason && !alreadyEnded) {
      // The improv node's own fallback, once (docs/CONVERSATIONS.md): its line, and maybe the rest
      // of the conversation, which takes the panel over.
      const asked = conversation;
      session.dispatch({ type: 'fallback', character });
      if (asked !== conversation || session.state.talking !== character) return;
    }
    if (reason && !fellBackLine && !showFiredLine && !keptScripted) {
      // While a deal is stated and not ready yet, show its holding `notYet` text rather than only the canned line.
      const notYet = characterDealNotYet(session.content, session.state, character);
      if (notYet !== undefined) {
        line.textContent = sub(notYet);
        line.hidden = false;
      }
    }
    if (line.textContent && !fellBackLine && !keptScripted) {
      voice.speak(character, line.textContent);
      // A name said in an improv line is heard (schema 1.65): its stranger is called by it from now on.
      if (namesIn(session.content, session.state, line.textContent).length > 0) session.dispatch({ type: 'heard', line: line.textContent });
    }
    // Without the AI, what the character still holds for the player stays in reach (dialogue spec,
    // "Never silent while a character holds what you need"): the conversation stays open with it.
    const offered = !alreadyEnded && reason ? (session.offers?.(character) ?? []) : [];
    const over = alreadyEnded || (turn.ended && offered.length === 0);
    isOver = over;
    const scriptedOver = keptScripted && !fellBackLine && !showingItem && over;
    const notes = scriptedOver
      ? []
      : [reason ? FALLBACK_NOTES[reason] : '', offered.length > 0 ? OFFERS_NOTE : '', over ? OVER_NOTE : ''];
    note.textContent = notes.filter(Boolean).join(' ');
    note.hidden = note.textContent === '';
    panel.classList.toggle('over', over);
    own.hidden = over || (reason !== undefined && !PASSING.includes(reason));
    updateShowButton();
    if (over) {
      if (session.state.talking === character) session.dispatch({ type: 'leave' });
      on.ended?.();
    }
    // A reply may also leave, or hold up an item the cat carries (dialogue spec, "Options that
    // leave or show"); a show of an item no longer carried is a plain reply.
    const replies = over
      ? []
      : turn.options.map((option): readonly [string, () => void, string?] => {
          const shown = option.show === undefined ? undefined : carriedItem(option.show);
          if (shown !== undefined) return [sub(option.text), () => void showItem(shown, option.text), `Show: ${itemName(shown)}`];
          if (option.leave === true) return [sub(option.text), () => leaveConversation(sub(option.text)), 'Leave'];
          return [sub(option.text), () => void reply(option.text)];
        });
    // With the AI too, a deal's face stays in reach as a button (#608): "Will you join my band?"
    // asked of a musician, and Ask to join once they are ready, not left to free typing.
    const faces = over || reason ? [] : (session.offers?.(character) ?? []).filter((offer) => offer.kind === 'deal' && offer.joins === true);
    const shows = [...offered, ...faces].map((offer): readonly [string, () => void, string?] => [sub(offerText(offer)), () => pick(offer)]);
    options.replaceChildren(...[...replies, ...shows].map(([text, onClick, mark], i) => button(text, onClick, i, mark)));
    field.disabled = false;
    send.disabled = false;
    showButton.disabled = false;
    toFoot();
    if (!session.state.namingBand) (options.querySelector('button') ?? (own.hidden ? leave : field)).focus();
  };

  const reply = async (text: string | null, show?: ShowReaction, alreadyEnded = false, openingLine?: string) => {
    const asked = conversation;
    closeTray();
    voice.stop();
    archive();
    const shownName = show === undefined ? undefined : itemName(show.item);
    said.textContent = text ?? (shownName ? `(Shows: ${shownName})` : '');
    said.hidden = said.textContent === '';
    line.textContent = openingLine ? withBandName(openingLine, session.state.bandName) : '…';
    line.hidden = false;
    note.hidden = true;
    clearSource();
    panel.classList.remove('over');
    options.replaceChildren();
    toFoot();
    field.disabled = true;
    send.disabled = true;
    showButton.disabled = true;
    if (text !== null && Object.hasOwn(session.content.characters, character) && session.content.characters[character]?.givesHints === true) {
      for (const target of matchedHintTopics(session.content, session.state, text)) {
        session.dispatch({ type: 'askHint', character, target });
      }
    }
    const { state } = session;
    const ids = (questions: { id: string }[] | undefined) => questions?.map((q) => q.id) ?? [];
    const objectives = { open: session.openGoals?.() ?? [], helps: session.helpsWith?.(character) ?? [], character };
    const facts = gameFacts(
      session.content,
      state,
      ids(session.openQuestions?.()),
      ids(session.closedQuestions?.()),
      objectives,
      session.rankings?.(),
    );
    const firedId = show ? backendFiredId(show.fired) : undefined;
    const turn = await backend.turn(character, text, state.inventory.carried, facts, shownName, firedId);
    if (asked !== conversation) return;
    const offline = !turn || turn.reason !== undefined;
    // Offline with a fired reaction: play the reaction's own line in the character's voice.
    const effective =
      offline && show?.line
        ? { ...(turn ?? { line: '', options: [], ended: true, reason: 'offline' as const }), line: show.line }
        : turn;
    answered(effective, alreadyEnded, show?.line !== undefined, openingLine, show !== undefined);
    // Without the AI and with nothing fired, the cat still says why the item does nothing here.
    const noUse = show === undefined || show.fired.length > 0 ? undefined : session.content.items[show.item]?.noUse;
    if (noUse && offline) {
      said.textContent = noUse;
      said.hidden = false;
    }
  };

  /** The carried item an option names, by its name or id, any case. */
  const carriedItem = (named: string): string | undefined => {
    const key = (text: string) => text.trim().toLowerCase().split(/[\s_-]+/).join(' ');
    return session.state.inventory.carried.find((id) => key(id) === key(named) || key(itemName(id)) === key(named));
  };

  /** Shows the item, the cat saying `text` as it holds it up (or nothing, from the Show tray). */
  const showItem = (itemId: string, text?: string): ShowReaction | null => {
    if (scripted || isOver || showButton.disabled) return null;
    closeTray();
    const asked = conversation;
    const who = character;
    const events = session.dispatch({ type: 'show', character: who, item: itemId });
    const shown = events.find(
      (e): e is Extract<GameEvent, { type: 'itemShown' }> => e.type === 'itemShown' && e.character === who,
    );
    if (!shown) return null;
    const reaction: ShowReaction = {
      item: itemId,
      fired: shown.fired,
      ...(shown.line !== undefined && { line: shown.line }),
    };
    // Another screen took over (a room change, scripted cutscene chat, or new conversation).
    if (events.some((e) => e.type === 'roomChanged' || e.type === 'chatStarted' || e.type === 'conversationStarted')) {
      return reaction;
    }
    // A reaction's effects may have ended this chat (e.g. moving the player or closing talk)
    // without leaving the room or starting another chat: keep the panel up to show the reaction.
    const endedByEffects = asked !== conversation || session.state.talking !== who;
    if (endedByEffects) {
      character = who;
      scripted = false;
      panel.hidden = false;
    }
    void reply(text ?? null, reaction, endedByEffects);
    return reaction;
  };

  showButton.addEventListener('click', () => {
    if (showButton.disabled || showButton.hidden) return;
    if (!showTray.hidden) {
      closeTray();
      return;
    }
    renderTray();
    showTray.hidden = false;
    showButton.setAttribute('aria-expanded', 'true');
    showList.querySelector('button')?.focus();
  });

  panel.addEventListener('pointerdown', (event) => {
    if (showTray.hidden) return;
    const target = event.target as Node | null;
    if (target && (showTray.contains(target) || showButton.contains(target))) return;
    closeTray();
  });

  // Enter says the reply, as it would in a one-line field; Shift+Enter starts a new line.
  field.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      own.requestSubmit();
    }
  });
  own.addEventListener('submit', (event) => {
    event.preventDefault();
    const text = field.value.trim();
    if (!text) return;
    field.value = '';
    counted();
    void reply(text);
  });
  /** Leaves the conversation: with Leave or Escape, or a reply that leaves, which the cat says as he goes. */
  const leaveConversation = (goodbye?: string) => {
    close();
    session.dispatch(goodbye ? { type: 'leave', line: goodbye } : { type: 'leave' });
    on.left();
  };
  leave.addEventListener('click', () => leaveConversation());
  panel.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      if (!showTray.hidden) {
        event.preventDefault();
        closeTray();
        showButton.focus();
      } else {
        leaveConversation();
      }
    } else if (event.target !== field && showTray.hidden && /^[1-9]$/.test(event.key)) {
      options.querySelectorAll('button')[Number(event.key) - 1]?.click();
    }
  });

  const open = (id: string, item?: string, openingLine?: string) => {
    close();
    character = id;
    const title = nameOf(session.content, session.state, id);
    name.textContent = title;
    panel.setAttribute('aria-label', title);
    // The character's colour for its name and lines, the player's for theirs.
    const colour = speakerColour(session.content, id);
    name.style.color = colour;
    line.style.color = colour;
    said.style.color = PLAYER_COLOUR;
    panel.hidden = false;
    own.hidden = false;
    leave.hidden = false;
    updateShowButton();
    void reply(null, item !== undefined ? { item, fired: [] } : undefined, false, openingLine);
  };
  const script = (id: string) => {
    close();
    scripted = true;
    character = id;
    const title = nameOf(session.content, session.state, id);
    name.textContent = title;
    panel.setAttribute('aria-label', title);
    // The character's colour for its name and lines, the player's for theirs.
    const colour = speakerColour(session.content, id);
    name.style.color = colour;
    line.style.color = colour;
    said.style.color = PLAYER_COLOUR;
    said.hidden = true;
    line.textContent = '';
    line.hidden = true;
    note.hidden = true;
    options.replaceChildren();
    own.hidden = true;
    leave.hidden = true;
    showButton.hidden = true;
    panel.hidden = false;
  };
  session.subscribe((event) => {
    if (event.type === 'interacted') lastSpoken = null;
    else if (event.type === 'conversationStarted') {
      const opening =
        lastSpoken?.character === event.character
          ? lastSpoken.line
          : session.state.saying?.by === event.character
            ? session.state.saying.line
            : undefined;
      lastSpoken = null;
      open(event.character, event.item, opening);
    } else if (event.type === 'itemAdded' || event.type === 'itemRemoved' || event.type === 'pickedUp') {
      if (!panel.hidden && !scripted) {
        updateShowButton();
        if (!showTray.hidden) renderTray();
      }
    } else if (event.type === 'chatStarted') script(event.character);
    else if (event.type === 'named') {
      if (event.character === character && !panel.hidden) {
        const title = nameOf(session.content, session.state, event.character);
        name.textContent = title;
        panel.setAttribute('aria-label', title);
      }
    }
    else if (event.type === 'chatEnded') {
      if (scripted) close();
    } else if (event.type === 'said') {
      if (event.by !== 'player') lastSpoken = { character: event.by, line: event.line };
      if (scripted) {
        // The character's line, and the player's above it, as in a conversation.
        const mine = event.by === 'player';
        archive();
        (mine ? said : line).textContent = event.line;
        (mine ? said : line).hidden = false;
        (mine ? line : said).hidden = true;
        toFoot();
        voice.speak(event.by, event.line);
      }
    } else if (event.type === 'hushed') {
      lastSpoken = null;
      if (scripted) voice.stop();
    } else if (event.type === 'skipped' && scripted) {
      voice.stop();
    } else if (event.type === 'choiceOffered' && scripted) {
      // A conversation's choice (docs/CONVERSATIONS.md): numbered options, as replies are.
      options.replaceChildren(
        ...event.options.map((text, i) => button(text, () => session.dispatch({ type: 'choose', option: i }), i)),
      );
      options.querySelector('button')?.focus();
    } else if (event.type === 'chosen') options.replaceChildren();
    else if (event.type === 'fellBack' && !scripted && event.line) {
      fellBackLine = true;
      line.textContent = event.line;
      voice.speak(character, event.line);
    } else if (event.type === 'roomChanged') {
      lastSpoken = null;
      close();
    } else if (event.type === 'moved' && !scripted && !panel.hidden) {
      // Walking is refused in a conversation; an effect that moves the player still ends it. Not
      // the step that walks up to the character: it comes with the conversation's start, the
      // panel not open yet, and leaving then would end the conversation the rules just began.
      close();
      if (session.state.talking !== undefined) session.dispatch({ type: 'leave' });
    }
  });

  return { element: panel };
}
