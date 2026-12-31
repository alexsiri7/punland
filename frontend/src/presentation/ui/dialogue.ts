import {
  ANSWER_PREFIX,
  type Attitude,
  characterDealNotYet,
  DEAL_GIVE_PREFIX,
  DEAL_REVEAL_PREFIX,
  type DialogueLinePreview,
  type DialogueTurn,
  type FallbackReason,
  type GameEvent,
  type GameFacts,
  gameFacts,
  heldOffers,
  matchedHintTopics,
  type MemorySongPick,
  type StoryAsk,
  nameOf,
  namesIn,
  type Offer,
  promptPlan,
  type ShowMatch,
  songMasterCritique,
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
   * character's brief may depend on. `said`, on an opening, is the line the character has just
   * said out loud leading into the talk (a cutscene's line before a `converse`): the cat's ways to
   * begin answer it, and the character remembers saying it. `stay`: the character ends this
   * conversation, not the cat (a `converse` with `stay`), so no option leaves.
   */
  turn(
    character: string,
    reply: string | null,
    carrying: readonly string[],
    facts?: GameFacts,
    showing?: string,
    fired?: string,
    said?: string,
    stay?: boolean,
    onPartial?: (preview: DialogueLinePreview) => void,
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
  composeMemories?(
    memories: readonly MemorySongPick[],
    facts: GameFacts,
  ): Promise<{ lines: string[]; score: number; reason?: string } | null>;
  /**
   * A deduction board's story told by the AI from the player's strings (schema 1.74): its lines,
   * or null when there are none, and the board's own lines are told instead.
   */
  tellStory?(ask: StoryAsk, facts: GameFacts): Promise<string[] | null>;
  /**
   * Puts a character's conversation back to what a turn's `debug.before` said it was, on the dev
   * site (app/chatUndo.ts); false when it couldn't be.
   */
  restore?(character: string, before: unknown): Promise<boolean>;
}

export interface DialoguePanel {
  readonly element: HTMLElement;
  /** The chat in the drawer now, whom with and its lines so far; null with no chat up (a dev-site report). */
  chat(): { character: string; lines: ChatLine[] } | null;
  /** A frame: the note that the conversation is over comes up once what ended it has played out. */
  update(): void;
}

/** A line of a chat as it was said in the drawer: by the player, the character, or someone else there. */
export interface ChatLine {
  /** 'player', or the id of the character who said it. */
  readonly by: string;
  readonly text: string;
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
export function backendFiredId(fired: readonly ShowMatch[]): string | undefined {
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
  signedOut: 'This game has been signed out. Sign in again from the title screen to chat.',
  turns: "That's all your improvised chat for today: characters say only their set lines until tomorrow.",
  budget: 'The improvised chat is resting for today: characters say only their set lines until tomorrow.',
  // Written chats, chosen in Settings: nothing went wrong, so nothing to say.
  scripted: '',
};
/** Reasons the next turn may well get an answer: the player can type again. */
const PASSING: readonly FallbackReason[] = ['unavailable', 'offline', 'busy'];
export const OVER_NOTE = 'The conversation is over.';
export const OFFERS_NOTE = 'You can still show or ask for what you need.';

/** An offer's button text: showing an item, asking for one, or taking a deal's offline face. */
/** The most replies offered at once (Alex 2026-12-21): more is a wall of chips to read. */
export const MAX_SUGGESTIONS = 4;

type Suggestion = readonly [string, () => void, (string | undefined)?, ('aside' | 'gossip' | 'hint' | undefined)?];

/**
 * The replies and buttons to offer, at most MAX_SUGGESTIONS, in their order. What moves the talk
 * on keeps its place first: what the character holds or a deal's face (`shows`), then a reply that
 * shows an item, then a goodbye (every turn offers one), then plain replies in the order given.
 * A hint never takes their place: one comes before the replies that only add colour (`aside`),
 * and more only fill what room is left. Of the questions half the town could answer (`gossip`), the
 * last gives way to the first reply of the character's own (`aside`), so street talk never crowds out
 * what only this character has to say.
 */
export function suggested(replies: readonly Suggestion[], shows: readonly Suggestion[]): readonly Suggestion[] {
  const all = [...replies, ...shows];
  if (all.length <= MAX_SUGGESTIONS) return all;
  const hint = shows.find((s) => s[3] === 'hint');
  const rank = (s: Suggestion, i: number) => {
    if (s[3] === 'hint') return s === hint ? 4 : 6;
    if (i >= replies.length) return 0;
    if (s[2]?.startsWith('Show:')) return 1;
    if (s[2] === 'Leave') return 2;
    return s[3] === 'aside' ? 5 : 3;
  };
  const kept = new Set(
    all
      .map((s, i) => ({ i, r: rank(s, i) }))
      .sort((a, b) => a.r - b.r || a.i - b.i)
      .slice(0, MAX_SUGGESTIONS)
      .map(({ i }) => i),
  );
  const gossip = all.flatMap((s, i) => (s[3] === 'gossip' && kept.has(i) ? [i] : []));
  const own = all.findIndex((s) => s[3] === 'aside');
  if (gossip.length > 1 && own >= 0 && !kept.has(own)) {
    kept.delete(gossip.at(-1)!);
    kept.add(own);
  }
  return all.filter((_, i) => kept.has(i));
}

export function offerText(offer: Offer): string {
  if (offer.kind === 'deal') return offer.endsDay ? `${offer.text} (ends day)` : offer.text;
  if (offer.kind === 'say' || offer.kind === 'hint') return offer.text;
  return offer.kind === 'show' ? `Show: ${offer.name}` : `Ask for: ${offer.name}`;
}

/** How picking an offline offer reads in the player's own speech bubble (not the button prefix). */
export function offerEcho(offer: Offer): string {
  if (offer.kind === 'show') return `(Shows: ${offer.name})`;
  if (offer.kind === 'ask') return `Could I have ${offer.name.toLowerCase()}?`;
  return offer.text;
}

/**
 * The conversation panel (dialogue spec): the character's line, three numbered suggested
 * replies, a box to type one's own (Enter says it, Shift+Enter starts a new line), and Leave. It opens on the session's `conversationStarted`
 * and closes when the player leaves or the room changes, dropping an answer still on its way.
 * While it is open the rules refuse the player's other input, so clicks elsewhere in the room do
 * nothing: only the panel and Leave are played. The backend answers every turn, with a canned
 * line of the character's and the reason when the AI didn't answer; a reply that
 * sets off one of the character's triggers dispatches `trigger`, and one that ends it dispatches
 * `leave` (the drawer stays as it was, the talk up with "The conversation is over." under it and
 * only Leave to pick, until they leave or walk off; `on.ended` once it goes). A turn the AI didn't answer says why
 * under the line (FALLBACK_NOTES) and offers what the character still holds for the player
 * (session `offers`: "Show: <item>", "Ask for: <item>"), keeping the conversation open while there
 * is any (dialogue spec, "Never silent while a character holds what you need"); picking one
 * dispatches `offer`, the conversation over. Number keys pick a reply, Escape
 * leaves; leaving, with Escape or Leave, dispatches `leave` and goes to `on.left`.
 */
export function createDialoguePanel(
  doc: Document,
  session: Session,
  backend: DialogueBackend,
  on: {
    left(): void;
    ended?(): void;
    turn?(character: string, turn: DialogueTurn, alreadySpoke?: boolean, playerSaid?: string): void;
    /** Fires immediately when Call 1 streams the NPC's line (before reply options finish). */
    spoke?(character: string, preview: DialogueLinePreview): void;
    /** Fires when the player speaks to `character` during a chat (not the opening greeting). */
    playerSpoke?(character: string): void;
    /** Holds what else shows progress (the goals panel) until the returned release: see `held`. */
    hold?(): () => void;
    /**
     * On the dev site, playing from Annie: the drawer's "Edit chat" opens this with the chat so far,
     * to fix its lines and keep them as the character's written chat, or, in a cutscene's exchange
     * (`cutscene`), as the stored lines it played.
     */
    editChat?(character: string, lines: readonly ChatLine[], cutscene: boolean, conversationId?: string): void;
    /** A chat or a cutscene's exchange left the drawer, with its lines: on the dev site, to edit later (app/spokenLines.ts). */
    chatOver?(character: string, lines: readonly ChatLine[], cutscene: boolean, conversationId?: string): void;
    /** Whether "Edit chat" is offered now. */
    canEditChat?(): boolean;
  },
  sound?: Pick<SoundPlayer, 'blip'>,
): DialoguePanel {
  const voice = createVoiceBurst(sound);
  const panel = doc.createElement('section');
  panel.className = 'dialogue';
  panel.setAttribute('role', 'dialog');
  panel.hidden = true;
  const name = doc.createElement('h2');
  name.className = 'dialogue-name';
  // Evolving per-NPC attitude pill shown when the character has a non-neutral feeling toward Paws.
  const attitudeBadge = doc.createElement('span');
  attitudeBadge.className = 'dialogue-attitude';
  attitudeBadge.setAttribute('role', 'status');
  attitudeBadge.hidden = true;
  const ATTITUDE_LABELS: Partial<Record<Attitude, string>> = {
    cold: 'Cold',
    annoyed: 'Annoyed',
    guarded: 'Guarded',
    warm: 'Warm',
    impressed: 'Impressed',
    fond: 'Fond',
  };
  let attitudeShiftTimer: ReturnType<typeof setTimeout> | null = null;
  const clearAttitude = () => {
    if (attitudeShiftTimer !== null) {
      clearTimeout(attitudeShiftTimer);
      attitudeShiftTimer = null;
    }
    attitudeBadge.hidden = true;
    attitudeBadge.textContent = '';
    attitudeBadge.classList.remove('shifted');
    delete attitudeBadge.dataset.attitude;
  };
  const showAttitude = (attitude?: Attitude | null, shifted = false) => {
    const label = attitude ? ATTITUDE_LABELS[attitude] : undefined;
    if (!attitude || !label) {
      clearAttitude();
      return;
    }
    const changed = shifted || (attitudeBadge.dataset.attitude !== undefined && attitudeBadge.dataset.attitude !== attitude);
    attitudeBadge.dataset.attitude = attitude;
    attitudeBadge.textContent = label;
    attitudeBadge.hidden = false;
    if (changed) {
      attitudeBadge.classList.remove('shifted');
      if (attitudeShiftTimer !== null) clearTimeout(attitudeShiftTimer);
      // Re-trigger animation cleanly across turns.
      void attitudeBadge.offsetWidth;
      attitudeBadge.classList.add('shifted');
      attitudeShiftTimer = setTimeout(() => {
        attitudeBadge.classList.remove('shifted');
        attitudeShiftTimer = null;
      }, 900);
    }
  };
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
  const ownReply = doc.createElement('form');
  ownReply.className = 'dialogue-own';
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
  ownReply.append(field, count, send);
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
  // On the dev site, playing from Annie: the chat or cutscene so far, to edit and keep (on.editChat).
  const editButton = doc.createElement('button');
  editButton.type = 'button';
  editButton.className = 'dialogue-edit';
  editButton.textContent = 'Edit chat';
  editButton.hidden = true;
  let activeConversationId: string | undefined;
  editButton.addEventListener('click', () =>
    on.editChat?.(character, transcript(), scripted, activeConversationId ?? session.state.choosing?.conversation),
  );
  actions.append(leave, showButton, editButton, sourceBadge);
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
  head.append(name, attitudeBadge, actions);
  panel.append(head, talk, options, ownReply, showTray);
  /** Keeps the newest line in sight at the foot of the talk. */
  const toFoot = () => {
    talk.scrollTop = talk.scrollHeight;
    // A drawer too short for all of it (a phone) scrolls as a whole: keep the replies in view.
    if (panel.scrollHeight > panel.clientHeight) panel.scrollTop = panel.scrollHeight;
  };
  // Replies that come up under the talk take room from it: the newest line stays in sight, unless the
  // player has scrolled back through the log.
  let atFoot = true;
  talk.addEventListener('scroll', () => (atFoot = talk.scrollHeight - talk.scrollTop - talk.clientHeight < 24), { passive: true });
  if (typeof ResizeObserver !== 'undefined') {
    const sized = new ResizeObserver(() => {
      if (atFoot) toFoot();
    });
    for (const part of [talk, log, line]) sized.observe(part);
  }
  const view = doc.defaultView;
  const prefersReducedMotion = () => view?.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true;

  // Smooth char-by-char reveal for streamed NPC lines (event: delta -> event: line -> event: done).
  const CHAR_TICK_MS = 18;
  const STREAM_BLIP_GAP_MS = 105;
  const STREAM_BLIP_MAX = 4;
  let streamTarget = '';
  let streamShown = 0;
  let streamFinalized = true;
  let streamTimer: ReturnType<typeof setInterval> | null = null;
  let streamBlips = 0;
  let streamLastBlip = 0;

  const stopStream = (commit: boolean) => {
    // Only a line still being revealed is finished here: once it is all up, the line may since hold
    // another (a scripted line, a fallback), which a stale stream must never write over: it turned every
    // line of a scripted talk after a streamed one into that streamed one in the log.
    const live = streamTimer !== null || line.classList.contains('streaming');
    if (streamTimer !== null) {
      clearInterval(streamTimer);
      streamTimer = null;
    }
    if (commit && live && streamTarget && !line.classList.contains('thinking')) {
      streamShown = streamTarget.length;
      line.textContent = streamTarget;
      line.hidden = false;
    }
    line.classList.remove('streaming');
    streamFinalized = true;
    if (!commit) {
      streamTarget = '';
      streamShown = 0;
    }
  };

  const maybeStreamBlip = (char: string) => {
    if (!sound?.blip || streamBlips >= STREAM_BLIP_MAX || !char.trim()) return;
    const now = Date.now();
    if (now - streamLastBlip < STREAM_BLIP_GAP_MS) return;
    streamLastBlip = now;
    streamBlips += 1;
    sound.blip(character);
  };

  const feedStream = (fullText: string, finalized: boolean) => {
    if (line.classList.contains('thinking')) {
      line.classList.remove('thinking');
      line.replaceChildren();
      streamShown = 0;
      streamTarget = '';
    }
    // Keep already-revealed characters intact when fullText extends them; otherwise preserve common prefix.
    const current = streamTarget.slice(0, streamShown);
    let prefix = 0;
    while (prefix < current.length && prefix < fullText.length && current[prefix] === fullText[prefix]) {
      prefix += 1;
    }
    streamShown = prefix;
    streamTarget = fullText;
    streamFinalized = finalized;
    line.hidden = fullText === '';
    if (!fullText) {
      stopStream(false);
      return;
    }
    if (prefersReducedMotion()) {
      if (streamTimer !== null) {
        clearInterval(streamTimer);
        streamTimer = null;
      }
      streamShown = fullText.length;
      line.textContent = fullText;
      line.classList.toggle('streaming', !finalized);
      toFoot();
      return;
    }
    line.classList.add('streaming');
    if (streamShown === 0) {
      streamShown = 1;
      line.textContent = fullText.slice(0, 1);
      maybeStreamBlip(fullText[0] ?? '');
      toFoot();
    } else if (streamShown >= fullText.length && finalized) {
      line.textContent = fullText;
      stopStream(true);
      toFoot();
      return;
    }
    if (streamTimer === null) {
      streamTimer = setInterval(() => {
        if (streamShown < streamTarget.length) {
          const backlog = streamTarget.length - streamShown;
          const step = backlog > 40 ? 2 : 1;
          const nextIndex = Math.min(streamTarget.length, streamShown + step);
          const revealedChar = streamTarget[nextIndex - 1] ?? '';
          streamShown = nextIndex;
          line.textContent = streamTarget.slice(0, streamShown);
          maybeStreamBlip(revealedChar);
          toFoot();
        } else if (streamFinalized) {
          stopStream(true);
        }
      }, CHAR_TICK_MS);
    }
  };

  /** Shows a three-dots animated indicator in the NPC bubble while waiting for them to respond. */
  const showThinking = () => {
    stopStream(false);
    line.classList.add('thinking');
    line.classList.remove('streaming');
    const dots = doc.createElement('span');
    dots.className = 'dialogue-thinking';
    dots.setAttribute('role', 'status');
    dots.setAttribute('aria-label', 'Thinking');
    for (let i = 0; i < 3; i += 1) {
      const dot = doc.createElement('span');
      dot.className = 'dialogue-thinking-dot';
      dot.setAttribute('aria-hidden', 'true');
      dots.append(dot);
    }
    const sr = doc.createElement('span');
    sr.className = 'dialogue-thinking-sr';
    sr.textContent = '…';
    dots.append(sr);
    line.replaceChildren(dots);
    line.hidden = false;
  };

  /** Shows a loading indicator in the reply options area while Cat Brain generates answers. */
  const showOptionsLoading = () => {
    if (options.querySelector('.dialogue-options-loading')) return;
    const item = doc.createElement('li');
    item.className = 'dialogue-options-loading';
    item.setAttribute('role', 'status');
    item.setAttribute('aria-live', 'polite');
    item.setAttribute('aria-label', 'Loading replies');
    const pill = doc.createElement('span');
    pill.className = 'dialogue-options-loading-pill';
    const spinner = doc.createElement('span');
    spinner.className = 'dialogue-spinner';
    spinner.setAttribute('aria-hidden', 'true');
    const label = doc.createElement('span');
    label.textContent = 'Loading replies';
    pill.append(spinner, label);
    item.append(pill);
    for (const width of ['9em', '7em']) {
      const skel = doc.createElement('span');
      skel.className = 'dialogue-option-skel';
      skel.setAttribute('aria-hidden', 'true');
      skel.style.width = width;
      item.append(skel);
    }
    options.replaceChildren(item);
  };

  // Clicking/tapping a line while it is still streaming reveals the full text received so far.
  line.addEventListener('click', () => {
    if (streamTimer !== null || line.classList.contains('streaming')) {
      stopStream(true);
    }
  });

  /** Moves what is up now (one's own line, then the character's) into the log, above the next exchange. */
  const archive = () => {
    stopStream(true);
    for (const [text, mine] of [
      [said, true],
      [line, false],
    ] as const) {
      if (!mine && text.classList.contains('thinking')) continue;
      const words = text.hidden ? '' : (text.textContent ?? '');
      if (!words || words === '…') continue;
      const entry = doc.createElement('li');
      entry.className = mine ? 'dialogue-log-mine' : 'dialogue-log-theirs';
      entry.textContent = words;
      entry.style.color = text.style.color;
      const spoken = lineOf(text, mine);
      entry.dataset.by = spoken.by;
      entry.dataset.text = spoken.text;
      if (text.dataset.opener) entry.dataset.opener = text.dataset.opener;
      log.append(entry);
    }
    for (const text of [said, line]) {
      delete text.dataset.by;
      delete text.dataset.text;
      delete text.dataset.opener;
    }
  };
  /**
   * Who said what is up in a slot: the one sayInDrawer named (whose line carries their name
   * before it), else the player or the character the drawer is with.
   */
  const lineOf = (slot: HTMLElement, mine: boolean): ChatLine => {
    const words = slot.textContent ?? '';
    const { by, text } = slot.dataset;
    if (by !== undefined && text !== undefined && words.endsWith(text)) return { by, text };
    return { by: mine ? 'player' : character, text: words };
  };
  /** The chat so far, in order: the log, then what is up now. */
  const transcript = (): ChatLine[] => {
    const lines: ChatLine[] = [...log.querySelectorAll<HTMLElement>('li:not([data-opener])')].map((entry) => ({
      by: entry.dataset.by ?? (entry.classList.contains('dialogue-log-mine') ? 'player' : character),
      text: entry.dataset.text ?? entry.textContent ?? '',
    }));
    for (const [slot, mine] of [
      [said, true],
      [line, false],
    ] as const) {
      if (slot.hidden || slot.dataset.opener || (!mine && slot.classList.contains('thinking'))) continue;
      const now = lineOf(slot, mine);
      if (now.text && now.text !== '…') lines.push(now);
    }
    return lines;
  };
  /**
   * A line said while the drawer is up (a cutscene's chat, the lines leading into a chat, what a
   * trigger or an offer sets off): it goes here, after the talk so far, never over the speakers.
   * Someone other than the one the drawer is with is named before their line. `heard`: it was said
   * in the room already, so it isn't voiced again.
   */
  const sayInDrawer = (text: string, by: string, heard = false) => {
    const mine = by === 'player';
    // The line the character is already saying here (a fallback's, put up by `fellBack`).
    if (!mine && !line.hidden && (streamTarget === text || line.textContent === text)) return;
    archive();
    if (!mine) {
      line.classList.remove('thinking', 'streaming');
      // This line replaces whatever streamed before it.
      streamTarget = '';
      streamShown = 0;
    }
    const slot = mine ? said : line;
    const other = !mine && (groupParticipants !== null || by !== character) && Object.hasOwn(session.content.characters, by);
    slot.textContent = other ? `${nameOf(session.content, session.state, by)}: ${text}` : text;
    slot.dataset.by = by;
    slot.dataset.text = text;
    slot.style.color = mine ? PLAYER_COLOUR : speakerColour(session.content, by);
    slot.hidden = false;
    (mine ? line : said).hidden = true;
    toFoot();
    if (!heard) voice.speak(by, text);
  };
  // On a phone, the reply box stays in sight over the on-screen keyboard: a keyboard that lies
  // over the page (iOS) lifts the panel by its height (style.css, .ui.phone), and the panel
  // scrolls the box into view as the screen shrinks.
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
  // Multiple NPC speakers in a group conversation (shown together in the header & all labelled).
  let groupParticipants: readonly string[] | null = null;
  // What the conversation calls itself (its `title`), instead of its speakers' names.
  let ownTitle: string | undefined;
  const heading = (id: string) =>
    ownTitle ?? (groupParticipants ?? [id]).map((who) => nameOf(session.content, session.state, who)).join(' · ');
  // A cutscene's chat: its lines show here, with no replies to pick, until it ends.
  let scripted = false;
  // Whether the conversation has ended (only Leave remains).
  let isOver = false;
  /**
   * Shows the note, if there is one: that the conversation is over, only once what ended it has
   * played out (`cue`), not over the lines still to come (blind run 2026-12-28).
   */
  const showNote = () => {
    note.hidden = note.textContent === '' || (isOver && session.state.cue !== null);
  };
  // Counts conversations, so an answer to one that has ended is dropped.
  let conversation = 0;

  let fellBackLine = false;
  // A conversation the character ends (a `converse` with `stay`) lets the player go once the
  // character has set off a trigger, the AI didn't answer, or the talk is over.
  let released = false;
  /** Whether the player may not leave now: no Leave, no Escape, no option that leaves. */
  const staying = () => !released && session.state.improv?.stay === true && session.state.talking === character;
  // The drawer opened for an interaction that goes on to talk or chat with `character` (its
  // `interacted` names it): the lines leading in show here, and carry into that chat.
  let leading = false;
  // A cutscene's chat ended: the drawer closes once the command's events are all in, unless a
  // chat with the same character takes it over (a `chat` then `talk`), keeping the talk so far.
  let ending = false;
  // The options of the choice up that leave, by number, and whether the cat picked one of those.
  let leaves: readonly number[] = [];
  let leaving = false;
  // While the panel itself dispatches (a trigger, an offer, a show), what that sets off is part of
  // this chat, not a new interaction of the player's.
  let dispatching = 0;
  const fromPanel = <T,>(run: () => T): T => {
    dispatching += 1;
    try {
      return run();
    } finally {
      dispatching -= 1;
    }
  };
  // Lines a show's reaction says while the character's own line for it is still to come (the AI
  // voices it, or `itemShown.line` offline): held, then said after that line, in the order they
  // play, not before it. Held from the show until that line is up, the lines that play later too.
  // The goals panel is held as long: a goal the show reached is ticked once the character says so.
  let held: { line: string; by: string }[] | null = null;
  let letGo: (() => void) | null = null;
  const holdLines = () => {
    letGo?.();
    held = [];
    letGo = on.hold?.() ?? null;
  };
  /** Holds nothing more, saying nothing held. */
  const drop = () => {
    held = null;
    const free = letGo;
    letGo = null;
    free?.();
  };
  /** Says the held lines, and holds no more. */
  const release = () => {
    const now = held ?? [];
    held = null;
    if (!panel.hidden) for (const { line: text, by } of now) sayInDrawer(text, by);
    drop();
  };
  // Last non-player line spoken in the current interaction before `conversationStarted` (#606).
  let lastSpoken: { character: string; line: string } | null = null;
  // The cat's line said to a character (a `say`'s `to`, the beet cop's "Hi, I'm ..., and I want to
  // be a star!"), the last line before a talk with them: his first line in it, which they answer.
  let lastMine: { character: string; line: string } | null = null;

  const closeTray = () => {
    if (showTray.hidden) return;
    showTray.hidden = true;
    showButton.setAttribute('aria-expanded', 'false');
  };

  const updateShowButton = () => {
    const canShow = !scripted && !isOver && showable().length > 0;
    showButton.hidden = !canShow;
    if (!canShow) closeTray();
  };

  /** What there is to hold up: not what the cat has on, unless this character has something to say to it (the disguise, to Nina). */
  const showable = () => {
    const worn = session.state.worn ?? [];
    const offered = worn.length > 0 ? (session.offers?.(character).filter((o) => o.kind === 'show').map((o) => o.item) ?? []) : [];
    return session.state.inventory.carried.filter((id) => !worn.includes(id) || offered.includes(id));
  };

  const itemName = (id: string) => (Object.hasOwn(session.content.items, id) ? session.content.items[id]!.name : id);

  const renderTray = () => {
    showList.replaceChildren(
      ...showable().map((id) => {
        const b = doc.createElement('button');
        b.type = 'button';
        const img = doc.createElement('img');
        img.alt = '';
        // An instant photo is its own picture: it has no drawn icon.
        img.src = session.content.items[id]?.photo ? `/${session.content.items[id].photo}` : `items/${id}.svg`;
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

  /** `taken`: a chat that has just started takes the drawer over, its close-up already on. */
  const close = (taken = false) => {
    // A conversation that was over held its close-up while the drawer was up.
    if (!panel.hidden && isOver && !taken) on.ended?.();
    const closingConvId = activeConversationId ?? session.state.choosing?.conversation;
    if (!panel.hidden && on.chatOver) {
      const lines = transcript();
      if (lines.length > 0) on.chatOver(character, lines, scripted, closingConvId);
    }
    activeConversationId = undefined;
    conversation += 1;
    scripted = false;
    isOver = false;
    leading = false;
    ending = false;
    leaves = [];
    leaving = false;
    stopStream(false);
    line.classList.remove('thinking', 'streaming');
    panel.classList.remove('over');
    closeTray();
    clearSource();
    clearAttitude();
    voice.stop();
    log.replaceChildren();
    // A show's own effects may close the drawer, which then opens again for its reaction.
    if (dispatching === 0) drop();
    // Nothing of this conversation carries into the next one's log.
    said.textContent = '';
    said.hidden = true;
    delete said.dataset.opener;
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

  // Showing, asking for, or taking a deal's offline face ends the conversation and plays it, what
  // it sets off said here in the drawer, which folds to its card until the player moves on.
  const pick = (offer: Offer) => {
    conversation += 1;
    closeTray();
    voice.stop();
    clearSource();
    options.replaceChildren();
    archive();
    // It is in the log now: what the offer sets off comes after the player's words, not this again.
    line.hidden = true;
    said.textContent = withBandName(offerEcho(offer), session.state.bandName);
    said.hidden = false;
    isOver = true;
    ownReply.hidden = true;
    updateShowButton();
    note.textContent = OVER_NOTE;
    panel.classList.add('over');
    fromPanel(() => dispatchOffer(offer));
    showNote();
  };
  const dispatchOffer = (offer: Offer) => {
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
  };
  // A hint keeps the chat going: the question and its answer join the talk, and the replies stay.
  const pickHint = (offer: Offer) => {
    closeTray();
    voice.stop();
    clearSource();
    archive();
    line.hidden = true;
    said.textContent = withBandName(offerEcho(offer), session.state.bandName);
    said.hidden = false;
    on.playerSpoke?.(character);
    note.hidden = true;
    fromPanel(() => dispatchOffer(offer));
    toFoot();
  };

  const answered = (
    answer: DialogueTurn | null,
    alreadyEnded = false,
    showFiredLine = false,
    openingLine?: string,
    showingItem = false,
    streamedLine?: string,
    streamedAny = false,
  ) => {
    // No turn at all is the backend out of reach.
    const turn: DialogueTurn = answer ?? { line: '', options: [], ended: true, reason: 'offline' };
    const reason = turn.reason ?? undefined;
    // Dev mode may have gone on since the chat opened.
    editButton.hidden = !(on.editChat && on.canEditChat?.());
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
    const who = name.textContent ?? '';
    const sub = (text: string) => withBandName(text, session.state.bandName);
    // Keep a scripted line the character just spoke leading into this talk when the AI didn't answer
    // or sent no opening line, rather than replacing it with "lost in thought" (#606).
    const keptScripted = openingLine !== undefined && !showFiredLine && (reason !== undefined || !turn.line);
    // A character is never silent: with no line from the backend, it is lost in thought, in so many words; without the AI, it looks at what it is shown.
    const finalLine = keptScripted
      ? sub(openingLine)
      : turn.line
        ? sub(turn.line)
        : reason && !turn.silent
          ? character === 'song-master' && session.state.act === '2' && session.state.flags['wrote-act2-song'] === true
            ? songMasterCritique(session.content, session.state)
            : showingItem && reason === 'scripted'
              ? `${who} takes a good look, and hands it back.`
              : `${who} seems lost in thought for a moment.`
          : '';
    const alreadySpoke = streamedLine !== undefined && streamedLine === finalLine;
    if (turn.attitude !== undefined) {
      showAttitude(turn.attitude, Boolean(turn.attitude_changed) && !alreadySpoke);
    }
    // The line the cat walked up with isn't one of the chat's written lines: Edit chat leaves it out.
    if (turn.opened) said.dataset.opener = 'true';
    on.turn?.(character, turn, alreadySpoke, said.hidden ? undefined : said.textContent || undefined);
    if (streamedAny && finalLine && !keptScripted && reason === undefined) {
      feedStream(finalLine, true);
    } else {
      stopStream(false);
      line.classList.remove('thinking', 'streaming');
      line.textContent = finalLine;
      // The player speaks first: the opening turn is only the ways to begin.
      line.hidden = line.textContent === '';
    }
    // What the show set off comes after the character's line for it.
    let voiced = alreadySpoke;
    if (!voiced && held && held.length > 0 && finalLine) {
      voice.speak(character, finalLine);
      if (namesIn(session.content, session.state, finalLine).length > 0) session.dispatch({ type: 'heard', line: finalLine });
      voiced = true;
    }
    release();
    // Triggers/deals the model set off (up to 3, in order, #536): the rules re-check each against the previous state.
    const fires = Array.isArray(turn.fired) ? turn.fired : turn.fired ? [turn.fired] : [];
    for (const trigger of fires) {
      const choice = turn.choices?.[trigger];
      fromPanel(() => session.dispatch({ type: 'trigger', character, trigger, ...(choice !== undefined && { choice }) }));
    }
    const { gives } = turn;
    if (reason === 'scripted' && gives) fromPanel(() => session.dispatch({ type: 'gifts', character, gives }));
    // Keep a `stay` conversation locked while this character still has an unfired trigger that
    // reaches a visible unreached goal of the current act (e.g. Act 4 bartender after
    // `told-her-name` before `said-goodnight` reaches `last-orders`).
    if (reason !== undefined || turn.ended || (fires.length > 0 && !hasRemainingStayGoal(session, character))) {
      released = true;
    }
    leave.hidden = staying();
    fellBackLine = false;
    if (reason && !alreadyEnded && !turn.silent) {
      // The improv node's own fallback, once (docs/CONVERSATIONS.md): its line, and maybe the rest
      // of the conversation, which takes the panel over.
      const asked = conversation;
      fromPanel(() => session.dispatch({ type: 'fallback', character }));
      if (asked !== conversation || session.state.talking !== character) return;
    }
    if (reason && reason !== 'scripted' && !fellBackLine && !showFiredLine && !keptScripted) {
      // While a deal is stated and not ready yet, show its holding `notYet` text rather than only the canned line.
      const notYet = characterDealNotYet(session.content, session.state, character);
      if (notYet !== undefined) {
        stopStream(false);
        line.classList.remove('thinking', 'streaming');
        line.textContent = sub(notYet);
        line.hidden = false;
      }
    }
    const spokenForVoice = streamTarget || line.textContent || '';
    if (spokenForVoice && !fellBackLine && !keptScripted && !voiced) {
      voice.speak(character, spokenForVoice);
      // A name said in an improv line is heard (schema 1.65): its stranger is called by it from now on.
      if (namesIn(session.content, session.state, spokenForVoice).length > 0) session.dispatch({ type: 'heard', line: spokenForVoice });
    }
    // Without the AI, what the character still holds for the player stays in reach (dialogue spec,
    // "Never silent while a character holds what you need"): the conversation stays open with it.
    const offered = alreadyEnded ? [] : heldOffers(turn, reason, session.offers?.(character) ?? []);
    const over = alreadyEnded || (turn.ended && offered.length === 0);
    isOver = over;
    const scriptedOver = keptScripted && !fellBackLine && !showingItem && over;
    const notes = scriptedOver
      ? []
      : [reason ? FALLBACK_NOTES[reason] : '', offered.length > 0 && reason !== 'scripted' ? OFFERS_NOTE : '', over ? OVER_NOTE : ''];
    note.textContent = notes.filter(Boolean).join(' ');
    showNote();
    panel.classList.toggle('over', over);
    ownReply.hidden = over || (reason !== undefined && !PASSING.includes(reason));
    updateShowButton();
    if (over) {
      if (session.state.talking === character) session.dispatch({ type: 'leave' });
    }
    // A reply may also leave, or hold up an item the cat carries (dialogue spec, "Options that
    // leave or show"); a show of an item no longer carried is a plain reply.
    const replies = over
      ? []
      : turn.options.map((option): Suggestion => {
          const shown = option.show === undefined ? undefined : carriedItem(option.show);
          if (shown !== undefined) return [sub(option.text), () => void showItem(shown, option.text), `Show: ${itemName(shown)}`];
          if (option.leave === true && !staying()) return [sub(option.text), () => leaveConversation(sub(option.text)), 'Leave'];
          return [sub(option.text), () => void reply(option.text), undefined, option.aside ? 'aside' : option.gossip ? 'gossip' : undefined];
        });
    // With the AI too, a deal's face stays in reach as a button (#608): "Will you join my band?"
    // asked of a musician, and Ask to join once they are ready, not left to free typing.
    // Asking while not ready yet (`reveal` / `ask`) stays inside the live conversation instead of
    // ending it; accepting (`give`) runs the deterministic deal face.
    const faces = over || reason ? [] : (session.offers?.(character) ?? []).filter((offer) => offer.kind === 'deal' && offer.joins === true);
    const pickFace = (offer: Offer) => {
      if (offer.kind === 'deal' && (offer.action === 'reveal' || offer.action === 'ask')) {
        if (offer.action === 'reveal') {
          fromPanel(() =>
            session.dispatch({ type: 'trigger', character, trigger: `${DEAL_REVEAL_PREFIX}${offer.deal}` }),
          );
        }
        void reply('Will you join my band?');
        return;
      }
      pick(offer);
    };
    const asksOf = (offer: Offer) => (offer.kind === 'hint' ? (session.state.hintAsks?.[offer.target] ?? 0) : 0);
    const shows = [
      // Hints asked least come first, so the one that fits when there's little room takes turns.
      ...[...offered]
        .sort((a, b) => asksOf(a) - asksOf(b))
        .map((offer): Suggestion => [
          sub(offerText(offer)),
          () => (offer.kind === 'hint' ? pickHint(offer) : pick(offer)),
          undefined,
          offer.kind === 'hint' ? 'hint' : undefined,
        ]),
      ...faces.map((offer): readonly [string, () => void, string?] => [sub(offerText(offer)), () => pickFace(offer)]),
    ];
    options.replaceChildren(...suggested(replies, shows).map(([text, onClick, mark], i) => button(text, onClick, i, mark)));
    field.disabled = false;
    send.disabled = false;
    showButton.disabled = false;
    leave.hidden = staying();
    toFoot();
    if (!session.state.namingBand) (options.querySelector('button') ?? (ownReply.hidden ? leave : field)).focus();
  };

  const reply = async (text: string | null, show?: ShowReaction, alreadyEnded = false, openingLine?: string, placed = false) => {
    const asked = conversation;
    closeTray();
    voice.stop();
    const shownName = show === undefined ? undefined : itemName(show.item);
    if (!placed) {
      archive();
      said.textContent = text ?? (shownName ? `(Shows: ${shownName})` : '');
      said.hidden = said.textContent === '';
    } else if (!line.hidden && line.textContent) {
      // What showing it set off is said already, after the cat held it up: the answer comes after it.
      archive();
      said.hidden = true;
    }
    line.style.color = speakerColour(session.content, character);
    streamBlips = 0;
    streamLastBlip = 0;
    const isOpening = text === null && show === undefined;
    if (!isOpening) on.playerSpoke?.(character);
    if (openingLine) {
      stopStream(false);
      line.classList.remove('thinking', 'streaming');
      line.textContent = withBandName(openingLine, session.state.bandName);
      line.hidden = false;
    } else if (isOpening) {
      stopStream(false);
      line.classList.remove('thinking', 'streaming');
      line.textContent = '';
      line.hidden = true;
    } else {
      showThinking();
    }
    note.hidden = true;
    clearSource();
    panel.classList.remove('over');
    showOptionsLoading();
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
    const objectives = { open: session.openGoals?.() ?? [], helps: session.helpsWith?.(character) ?? [], here: session.helpsHere?.() ?? [], character };
    const bandStatus =
      character === 'bartender' || character === 'shop-owner' ? session.bandStatus?.() : undefined;
    const moodOf = bandStatus
      ? (id: string) => {
          const found = bandStatus.members.find((m) => m.character === id);
          const dislikes = (session.content.characters[id]?.personality?.dislikes ?? [])
            .filter((other) => other !== id && state.band.some((m) => m.character === other))
            .map((other) => session.content.characters[other]?.name ?? other);
          return {
            mood: found?.mood ?? 'happy',
            reasons: found?.reasons ?? [],
            dislikesInBand: dislikes,
            neglected: found?.neglected ?? false,
          };
        }
      : undefined;
    const facts = gameFacts(
      session.content,
      state,
      ids(session.openQuestions?.()),
      ids(session.closedQuestions?.()),
      objectives,
      session.rankings?.(),
      moodOf,
    );
    const plan = promptPlan(session.content, state, character, facts, session.answersOf?.(character) ?? []);
    if (plan) facts.plan = plan;
    const firedId = show ? backendFiredId(show.fired) : undefined;
    const leadIn = text === null && show === undefined && openingLine ? withBandName(openingLine, state.bandName) : undefined;
    let streamedLine: string | undefined;
    let streamedAny = false;
    const onPartial = (preview: DialogueLinePreview) => {
      if (asked !== conversation || !preview.line) return;
      const spoken = withBandName(preview.line, session.state.bandName);
      const isDelta = preview.streaming === true;
      streamedAny = true;
      feedStream(spoken, !isDelta);
      showOptionsLoading();
      if (!isDelta) {
        streamedLine = spoken;
        if (preview.attitude !== undefined) showAttitude(preview.attitude, Boolean(preview.attitude_changed));
        if (streamBlips === 0) voice.speak(character, spoken);
        on.spoke?.(character, { ...preview, line: spoken });
        if (namesIn(session.content, session.state, spoken).length > 0) {
          session.dispatch({ type: 'heard', line: spoken });
        }
      }
      toFoot();
    };
    const turn = await backend.turn(
      character,
      text,
      state.inventory.carried,
      facts,
      shownName,
      firedId,
      leadIn,
      staying(),
      onPartial,
    );
    if (asked !== conversation) return;
    const offline = !turn || turn.reason !== undefined;
    // Offline with a fired reaction: play the reaction's own line in the character's voice.
    const effective =
      offline && show?.line
        ? { ...(turn ?? { line: '', options: [], ended: true, reason: 'offline' as const }), line: show.line }
        : turn;
    answered(effective, alreadyEnded, show?.line !== undefined, openingLine, show !== undefined, streamedLine, streamedAny);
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
    // The cat holds it up first: what it sets off is said after it.
    archive();
    said.textContent = text ?? `(Shows: ${itemName(itemId)})`;
    said.hidden = false;
    line.textContent = '';
    line.hidden = true;
    holdLines();
    let events: readonly GameEvent[];
    try {
      events = fromPanel(() => session.dispatch({ type: 'show', character: who, item: itemId }));
    } catch (error) {
      drop();
      throw error;
    }
    const shown = events.find(
      (e): e is Extract<GameEvent, { type: 'itemShown' }> => e.type === 'itemShown' && e.character === who,
    );
    // No line of the character's still to come: what it set off is said now.
    if (!shown || shown.line === undefined) release();
    if (!shown) return null;
    // Nothing the character says answers it, but using the item on them does something, which is
    // what its own button is for: shown from the tray, it does the same.
    const used = shown.fired.length > 0 ? undefined : session.offers?.(who).find((o) => o.kind === 'show' && o.item === itemId);
    if (used) {
      said.textContent = '';
      said.hidden = true;
      pick(used);
      return null;
    }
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
    void reply(text ?? null, reaction, endedByEffects, undefined, true);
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
      ownReply.requestSubmit();
    }
  });
  ownReply.addEventListener('submit', (event) => {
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
      } else if (!staying()) {
        leaveConversation();
      }
    } else if (event.target !== field && showTray.hidden && /^[1-9]$/.test(event.key)) {
      options.querySelectorAll('button')[Number(event.key) - 1]?.click();
    }
  });

  /** Whether the drawer is up with `id` now, so what is said there carries into a chat with them. */
  const carries = (id: string) => !panel.hidden && character === id;
  /** Keeps the talk so far up for the chat that takes the drawer over, starting afresh from it. */
  const carryOn = () => {
    conversation += 1;
    scripted = false;
    isOver = false;
    leading = false;
    ending = false;
    stopStream(true);
    line.classList.remove('thinking', 'streaming');
    closeTray();
    clearSource();
    clearAttitude();
    voice.stop();
    panel.classList.remove('over');
    note.hidden = true;
    options.replaceChildren();
  };
  const open = (id: string, item?: string, leadIn?: string, mine?: string) => {
    let openingLine = leadIn;
    if (carries(id)) {
      carryOn();
      // The cat's line that leads in is up already: it goes to the character as his first words.
      if (mine !== undefined && !said.hidden && said.textContent === mine) {
        said.textContent = '';
        said.hidden = true;
      }
      // The line that leads in is up already: it opens the chat; any other is in the log above.
      if (openingLine !== undefined && !line.hidden && line.textContent === openingLine) {
        line.textContent = '';
        line.hidden = true;
      } else openingLine = undefined;
    } else close(true);
    groupParticipants = null;
    ownTitle = undefined;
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
    ownReply.hidden = false;
    released = false;
    leave.hidden = staying();
    updateShowButton();
    editButton.hidden = !(on.editChat && on.canEditChat?.());
    if (mine !== undefined && item === undefined && openingLine === undefined) void reply(mine);
    else void reply(null, item !== undefined ? { item, fired: [] } : undefined, false, openingLine);
  };
  const script = (id: string, started = false, participants?: readonly string[], called?: string) => {
    const carried = carries(id);
    if (carried) carryOn();
    else close(started);
    scripted = true;
    editButton.hidden = !(on.editChat && on.canEditChat?.());
    character = id;
    groupParticipants = participants && participants.length > 1 ? participants : null;
    ownTitle = called;
    const title = heading(id);
    name.textContent = title;
    panel.setAttribute('aria-label', title);
    // The character's colour for its name and lines, the player's for theirs.
    const colour = speakerColour(session.content, id);
    name.style.color = groupParticipants ? PLAYER_COLOUR : colour;
    said.style.color = PLAYER_COLOUR;
    if (!carried) {
      line.style.color = colour;
      said.hidden = true;
      line.textContent = '';
      line.hidden = true;
    }
    note.hidden = true;
    options.replaceChildren();
    ownReply.hidden = true;
    leave.hidden = true;
    showButton.hidden = true;
    panel.hidden = false;
  };
  session.subscribe((event) => {
    if (held && (event.type === 'roomChanged' || event.type === 'chatStarted' || event.type === 'conversationStarted')) {
      // Another screen takes over from the show: what it said so far comes first, in order.
      release();
    }
    if (event.type === 'interacted') {
      lastSpoken = null;
      lastMine = null;
      if (dispatching > 0) return;
      if (event.talks !== undefined) {
        // An interaction that goes on to talk or chat: the drawer opens now, its lines leading in.
        if (!carries(event.talks)) script(event.talks);
        leading = true;
      } else if (!panel.hidden && session.state.talking === undefined && session.state.chat === undefined) {
        // Something new of the player's: a chat that is over makes way for it.
        close();
      }
    } else if (event.type === 'conversationStarted') {
      const opening =
        lastSpoken?.character === event.character
          ? lastSpoken.line
          : session.state.saying?.by === event.character
            ? session.state.saying.line
            : undefined;
      const mine = opening === undefined && lastMine?.character === event.character ? lastMine.line : undefined;
      lastSpoken = null;
      lastMine = null;
      open(event.character, event.item, opening, mine);
    } else if (event.type === 'itemAdded' || event.type === 'itemRemoved' || event.type === 'pickedUp') {
      if (!panel.hidden && !scripted) {
        updateShowButton();
        if (!showTray.hidden) renderTray();
      }
    } else if (event.type === 'chatStarted') {
      // The cat's line to them right before the chat, said in the room (the Arrival's "Hi, I'm ...",
      // which the cop answers): it opens the talk here, unless the drawer was up and has it already.
      const mine = lastMine?.character === event.character && !carries(event.character) ? lastMine.line : undefined;
      lastMine = null;
      script(event.character, true, event.participants, event.title);
      activeConversationId = session.state.choosing?.conversation;
      if (mine !== undefined) sayInDrawer(mine, 'player', true);
    }
    else if (event.type === 'named') {
      if (!panel.hidden && (event.character === character || groupParticipants?.includes(event.character))) {
        const title = heading(character);
        name.textContent = title;
        panel.setAttribute('aria-label', title);
      }
    }
    else if (event.type === 'chatClosed') {
      // A `closeChat`: the drawer goes, whatever it held, and the rest plays in the room.
      if (!panel.hidden) {
        close();
        on.left();
      }
    } else if (event.type === 'chatEnded') {
      if (scripted && !leading) {
        // Closed once the command's events are in, unless a chat with the same character follows.
        ending = true;
        queueMicrotask(() => {
          if (!ending) return;
          if (!leaving && on.editChat && on.canEditChat?.()) {
            // The dev site keeps the exchange up, over, to fix with "Edit chat", until the player
            // leaves it or does something else (Alex 2026-12-21); a reply that leaves has left it.
            ending = false;
            panel.classList.add('over');
            leave.hidden = false;
          } else close();
        });
      }
    } else if (event.type === 'said' && !event.overheard) {
      if (event.by !== 'player') {
        lastSpoken = { character: event.by, line: event.line };
        lastMine = null;
      } else lastMine = event.to !== undefined && !event.thought ? { character: event.to, line: event.line } : null;
      // Every line said while the drawer is up goes in it, after the talk so far (speech.ts leaves it out of the room).
      if (held) held.push({ line: event.line, by: event.by });
      else if (!panel.hidden) sayInDrawer(event.line, event.by);
    } else if (event.type === 'hushed') {
      lastSpoken = null;
      if (scripted) voice.stop();
    } else if (event.type === 'skipped' && scripted) {
      voice.stop();
    } else if (event.type === 'choiceOffered' && scripted) {
      if (session.state.choosing?.conversation) activeConversationId = session.state.choosing.conversation;
      // A conversation's choice (docs/CONVERSATIONS.md): numbered options, as replies are.
      leaves = event.leaves ?? [];
      options.replaceChildren(
        ...event.options.map((text, i) =>
          button(text, () => session.dispatch({ type: 'choose', option: i }), i, leaves.includes(i) ? 'Leave' : undefined),
        ),
      );
      options.querySelector('button')?.focus();
    } else if (event.type === 'chosen') {
      leaving = leaves.includes(event.option);
      options.replaceChildren();
    } else if (event.type === 'fellBack' && !scripted && event.line) {
      fellBackLine = true;
      stopStream(false);
      line.classList.remove('thinking', 'streaming');
      line.textContent = event.line;
      voice.speak(character, event.line);
    } else if (event.type === 'roomChanged') {
      lastSpoken = null;
      lastMine = null;
      close();
    } else if (
      event.type === 'moved' &&
      !panel.hidden &&
      session.state.chat === undefined &&
      // Lines leading into a chat, or what an offer set off, may walk the cat as they play: only a walk of his own ends them.
      ((!scripted && !isOver) || ((leading || isOver) && session.state.cue === null))
    ) {
      // Walking is refused in a conversation; an effect that moves the player still ends it. Not
      // the step that walks up to the character: it comes with the conversation's start, the
      // panel not open yet, and leaving then would end the conversation the rules just began. Nor
      // a walk that ends a chat that is over, or lines that led nowhere: the walk that closes them
      // may be the one up to the next conversation, whose start comes with it.
      const talking = !scripted && !isOver;
      close();
      if (talking && session.state.talking !== undefined) session.dispatch({ type: 'leave' });
    }
  });

  // The number keys pick a reply also once a click on the scene has taken the focus off the drawer
  // (blind run 2026-12-28); a key pressed in some other control stays that control's.
  doc.addEventListener('keydown', (event) => {
    if (event.defaultPrevented || !panel.isConnected || panel.hidden || !showTray.hidden || !/^[1-9]$/.test(event.key)) return;
    if (event.ctrlKey || event.metaKey || event.altKey || event.target !== doc.body) return;
    options.querySelectorAll('button')[Number(event.key) - 1]?.click();
  });

  return {
    element: panel,
    chat: () => (panel.hidden || character === '' ? null : { character, lines: transcript() }),
    update: () => {
      if (isOver && !panel.hidden && note.hidden) showNote();
    },
  };
}

/** True while `character` still has an unfired trigger reaching a visible unreached goal of the current act. */
function hasRemainingStayGoal(session: Session, character: string): boolean {
  const act = session.content.acts.find((a) => a.id === session.state.act);
  if (!act) return false;
  const open = new Set<string>();
  type GoalNode = { readonly id: string; readonly hidden?: boolean; readonly goals?: readonly GoalNode[] };
  const collect = (goals: readonly GoalNode[] | undefined) => {
    for (const g of goals ?? []) {
      if (!g.hidden && !session.state.goals.includes(g.id)) open.add(g.id);
      collect(g.goals);
    }
  };
  collect(act.goals);
  if (open.size === 0) return false;
  const triggers = session.content.characters[character]?.triggers ?? [];
  return triggers.some(
    (t) =>
      !session.state.fired.includes(`${character}/${t.id}`) &&
      t.onFire.some((r) => r.effects.some((e) => 'reachGoal' in e && open.has(e.reachGoal))),
  );
}
