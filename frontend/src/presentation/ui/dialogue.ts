import { type DialogueTurn, type GameFacts, gameFacts, type SongPick } from '../../domain';
import type { Session } from '../session';
import { PLAYER_COLOUR, speakerColour } from './colours';

/** The backend's side of a conversation (services/dialogue.ts). */
export interface DialogueBackend {
  /**
   * The character's answer to `reply`, or its opening line for null; null when there is no answer.
   * `carrying`, the items the cat carries, and `facts`, the rest of the game's state, are what the
   * character's brief may depend on.
   */
  turn(character: string, reply: string | null, carrying: readonly string[], facts?: GameFacts): Promise<DialogueTurn | null>;
  /**
   * A song composed by the AI from the picks (worlds spec, "A song from the dream"): its lines, or
   * null when there is none, and the game composes one itself. Without it, the game always does.
   */
  compose?(picks: readonly SongPick[], facts: GameFacts): Promise<string[] | null>;
}

export interface DialoguePanel {
  readonly element: HTMLElement;
}

/** Matches the backend's limit on a reply (dialogue.py, REPLY_MAX; PUNLAND_REPLY_MAX_CHARS, 300 by default). */
const REPLY_MAX = 300;

/**
 * The conversation panel (dialogue spec): the character's line, three numbered suggested
 * replies, a box to type one's own (Enter says it, Shift+Enter starts a new line), and Leave. It opens on the session's `conversationStarted`
 * and closes when the player leaves or the room changes, dropping an answer still on its way.
 * While it is open the rules refuse the player's other input, so clicks elsewhere in the room do
 * nothing: only the panel and Leave are played. The backend answers every turn, with a canned
 * line of the character's when the AI is unavailable or the turn limit is reached; a reply that
 * sets off one of the character's triggers dispatches `trigger`, one that
 * reaches the conversation's goal dispatches `dialogueResult`, and one that ends it dispatches
 * `leave` (the room is the player's again, the last line staying up until they walk) and goes to
 * `on.ended`. Keys 1 to 3 pick a reply, Escape leaves; leaving, with Escape or Leave, dispatches
 * `leave` and goes to `on.left`.
 */
export function createDialoguePanel(
  doc: Document,
  session: Session,
  backend: DialogueBackend,
  on: { left(): void; ended?(): void },
): DialoguePanel {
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
  const leave = doc.createElement('button');
  leave.type = 'button';
  leave.className = 'dialogue-leave';
  leave.textContent = 'Leave';
  panel.append(name, said, line, options, own, leave);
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
  // Counts conversations, so an answer to one that has ended is dropped.
  let conversation = 0;

  const close = () => {
    conversation += 1;
    scripted = false;
    panel.hidden = true;
  };

  const answered = (turn: DialogueTurn | null) => {
    line.textContent = turn?.line ?? `${name.textContent} doesn't answer.`;
    // The player speaks first: the opening turn is only the ways to begin.
    line.hidden = line.textContent === '';
    // A trigger the model set off: the rules run it only if it may fire now.
    if (turn?.fired) session.dispatch({ type: 'trigger', character, trigger: turn.fired });
    if (turn?.goal_reached) session.dispatch({ type: 'dialogueResult', character, goalReached: true });
    const over = !turn || turn.ended;
    own.hidden = over;
    if (over) {
      session.dispatch({ type: 'leave' });
      on.ended?.();
    }
    options.replaceChildren(
      ...(over ? [] : turn.options).map((option, i) => {
        const button = doc.createElement('button');
        button.type = 'button';
        const number = doc.createElement('span');
        number.className = 'dialogue-number';
        number.setAttribute('aria-hidden', 'true');
        number.textContent = String(i + 1);
        button.append(number, option.text);
        button.addEventListener('click', () => void reply(option.text));
        const item = doc.createElement('li');
        item.append(button);
        return item;
      }),
    );
    field.disabled = false;
    send.disabled = false;
    (options.querySelector('button') ?? (over ? leave : field)).focus();
  };

  const reply = async (text: string | null) => {
    const asked = conversation;
    said.textContent = text ?? '';
    said.hidden = text === null;
    line.textContent = '…';
    line.hidden = false;
    options.replaceChildren();
    field.disabled = true;
    send.disabled = true;
    const { state } = session;
    const facts = gameFacts(session.content, state);
    const turn = await backend.turn(character, text, state.inventory.carried, facts);
    if (asked === conversation) answered(turn);
  };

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
  const leaveConversation = () => {
    close();
    session.dispatch({ type: 'leave' });
    on.left();
  };
  leave.addEventListener('click', leaveConversation);
  panel.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') leaveConversation();
    else if (event.target !== field && /^[1-3]$/.test(event.key)) {
      options.querySelectorAll('button')[Number(event.key) - 1]?.click();
    }
  });

  const open = (id: string) => {
    close();
    character = id;
    const title = session.content.characters[id]?.name ?? id;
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
    void reply(null);
  };
  const script = (id: string) => {
    close();
    scripted = true;
    character = id;
    const title = session.content.characters[id]?.name ?? id;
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
    options.replaceChildren();
    own.hidden = true;
    leave.hidden = true;
    panel.hidden = false;
  };
  session.subscribe((event) => {
    if (event.type === 'conversationStarted') open(event.character);
    else if (event.type === 'chatStarted') script(event.character);
    else if (event.type === 'chatEnded') {
      if (scripted) close();
    } else if (event.type === 'said' && scripted) {
      // The character's line, and the player's above it, as in a conversation.
      const mine = event.by === 'player';
      (mine ? said : line).textContent = event.line;
      (mine ? said : line).hidden = false;
      if (!mine) said.hidden = true;
    } else if (event.type === 'roomChanged') close();
    else if (event.type === 'moved' && !scripted && !panel.hidden) {
      // Walking is refused in a conversation; an effect that moves the player still ends it. Not
      // the step that walks up to the character: it comes with the conversation's start, the
      // panel not open yet, and leaving then would end the conversation the rules just began.
      close();
      if (session.state.talking !== undefined) session.dispatch({ type: 'leave' });
    }
  });

  return { element: panel };
}
