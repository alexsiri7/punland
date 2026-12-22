/** Where an entry of the log goes: the step, and what goes to it (app/rewind.ts); none for what can't be gone to. */
export interface LoggedStep {
  readonly step?: number;
  readonly go?: () => void;
}

/** A line the game said, for dev mode's Lines log. */
export interface LoggedLine extends LoggedStep {
  /** Who said it, by name ("Title card" for a caption). */
  readonly who: string;
  /** The line as the player saw it. */
  readonly text: string;
  /** The line as the game stores it, with any `{band}` not filled in; null when no stored line says it, left out where none can be edited. */
  readonly stored?: string | null;
}

/** A chat in the log. */
export interface LoggedChat {
  /** Says `text` for the chat from now on, and moves it to the top when `up`, to go to `to`. */
  update(text: string, up?: boolean, to?: LoggedStep): void;
}

export interface LineLog {
  readonly element: HTMLElement;
  /** Puts a line at the top; one already in the log moves up instead. */
  add(line: LoggedLine): void;
  /** Puts a room or a cutscene's beat at the top; it leaves the log once it can't be gone to. */
  addBeat(beat: LoggedLine): void;
  /** Puts a chat that is over at the top, `to` having it again and `edit` opening its editor. */
  addChat(who: string, text: string, to: LoggedStep, edit?: () => void): LoggedChat;
  /** What can still be gone to, and the step gone to. */
  mark(has: (step: number) => boolean, here: number | null): void;
}

/** How many lines the log keeps. */
export const LINES_KEPT = 200;

/**
 * Dev mode's Lines log (scenes spec, "Dev mode", "Fixing a spoken line", Alex 2026-12-22): every
 * line said outside a chat, newest first, each stored one with an Edit button that turns it into a
 * box, and among them each chat once it is over, with an Edit chat button, and the rooms and a cutscene's
 * other beats. What can be gone to has a Go button, and a chat Replay. `save` keeps the line as fixed; it answers null when kept, or why not.
 */
export function createLineLog(doc: Document, save: (was: string, text: string) => Promise<string | null>): LineLog {
  const element = doc.createElement('section');
  element.className = 'dev-lines';
  element.setAttribute('aria-label', 'Dev: lines');
  const heading = doc.createElement('h3');
  heading.textContent = 'Lines';
  const empty = doc.createElement('p');
  empty.className = 'dev-lines-hint';
  empty.textContent = 'Lines said and chats had show here, newest first. Go takes the game to one.';
  const list = doc.createElement('ol');
  element.append(heading, empty, list);
  // Keys typed in a box are the editor's, not the game's.
  element.addEventListener('keydown', (event) => {
    if ((event.target as HTMLElement).tagName === 'TEXTAREA') event.stopPropagation();
  });

  interface Entry {
    line: LoggedLine;
    readonly item: HTMLLIElement;
    editing: boolean;
    readonly kind: 'line' | 'chat' | 'beat';
    /** A chat's: opens its editor. */
    readonly edit?: () => void;
  }
  let entries: Entry[] = [];

  const button = (text: string, press: () => void) => {
    const b = doc.createElement('button');
    b.type = 'button';
    b.className = 'dev-log-btn';
    b.textContent = text;
    b.addEventListener('click', press);
    return b;
  };

  const show = (entry: Entry, note = '') => {
    entry.editing = false;
    const who = doc.createElement('span');
    who.className = 'dev-lines-who';
    who.textContent = entry.line.who;
    const text = doc.createElement('p');
    text.textContent = entry.line.text;
    const buttons = doc.createElement('div');
    buttons.className = 'dev-lines-buttons';
    entry.item.className = entry.kind === 'beat' ? 'dev-lines-beat' : '';
    entry.item.removeAttribute('title');
    // A beat is one row, short: there is much of it.
    if (entry.kind === 'beat') entry.item.replaceChildren(text, buttons);
    else entry.item.replaceChildren(who, buttons, text);
    const { go } = entry.line;
    if (go) {
      const name = entry.kind === 'chat' ? 'Replay' : 'Go';
      const to = button(name, go);
      to.setAttribute('aria-label', entry.kind === 'chat' ? `Replay: ${entry.line.who}` : `Go to: ${entry.line.text}`);
      to.title = entry.kind === 'chat' ? 'Undo this chat and all since, and start it again' : 'Take the game to this, and hold it there';
      buttons.append(to);
    }
    if (entry.edit) {
      const edit = button('Edit chat', entry.edit);
      edit.setAttribute('aria-label', `Edit chat: ${entry.line.who}`);
      buttons.append(edit);
    } else if (entry.kind !== 'line' || entry.line.stored === undefined) {
      // Nothing to edit.
    } else if (entry.line.stored === null) {
      entry.item.className = 'dev-lines-unstored';
      entry.item.title = 'Put together as you play: no stored line to edit';
    } else {
      const edit = button('Edit', () => open(entry));
      edit.setAttribute('aria-label', `Edit line: ${entry.line.text}`);
      buttons.append(edit);
    }
    if (note) {
      const status = doc.createElement('p');
      status.className = 'dev-lines-hint';
      status.setAttribute('role', 'status');
      status.textContent = note;
      entry.item.append(status);
    }
  };

  const open = (entry: Entry) => {
    const was = entry.line.stored;
    if (was === null || was === undefined) return;
    entry.editing = true;
    const who = doc.createElement('span');
    who.className = 'dev-lines-who';
    who.textContent = entry.line.who;
    const box = doc.createElement('textarea');
    box.value = was;
    box.rows = Math.min(8, Math.max(2, Math.ceil(was.length / 40)));
    box.setAttribute('aria-label', `${entry.line.who}: line`);
    const status = doc.createElement('p');
    status.className = 'dev-lines-hint';
    status.setAttribute('role', 'status');
    if (/\{[^{}]+\}/.test(was)) status.textContent = 'Keep the parts in {brackets}: the game fills them in.';
    const cancel = () => {
      show(entry);
      entry.item.querySelector('button')?.focus();
    };
    const keep = button('Save to Annie', () => {
      const text = box.value.trim();
      if (text === was.trim()) return cancel();
      if (text === '') {
        status.textContent = 'Not saved: write a line first.';
        return;
      }
      keep.disabled = true;
      status.textContent = 'Saving…';
      void save(was, text)
        .catch(() => 'Not saved: something went wrong.')
        .then((problem) => {
          keep.disabled = false;
          if (problem !== null) {
            status.textContent = problem;
            return;
          }
          // Every entry of the same stored line says the fix now; one being edited keeps its box.
          for (const other of entries) {
            if (other.line.stored !== was) continue;
            other.line = { ...other.line, text, stored: text };
            if (other === entry) show(other, 'Saved to Annie.');
            else if (other.editing) open(other);
            else show(other);
          }
        });
    });
    box.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') cancel();
      else if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) keep.click();
    });
    const buttons = doc.createElement('div');
    buttons.className = 'dev-lines-buttons';
    buttons.append(keep, button('Cancel', cancel));
    entry.item.replaceChildren(who, box, status, buttons);
    box.focus();
  };

  const put = (entry: Entry) => {
    empty.hidden = true;
    entries = [entry, ...entries.filter((e) => e !== entry)];
    show(entry);
    list.prepend(entry.item);
    const oldest = entries.length > LINES_KEPT ? [...entries].reverse().find((e) => !e.editing) : undefined;
    if (oldest) {
      entries = entries.filter((e) => e !== oldest);
      oldest.item.remove();
    }
  };

  return {
    element,
    addBeat(line) {
      put({ line, item: doc.createElement('li'), editing: false, kind: 'beat' });
    },
    mark(has, here) {
      for (const entry of [...entries]) {
        const { step } = entry.line;
        if (step === undefined) continue;
        if (!has(step)) {
          if (entry.kind === 'beat') {
            entries = entries.filter((e) => e !== entry);
            entry.item.remove();
            continue;
          }
          const { step: _, go: __, ...line } = entry.line;
          entry.line = line;
          if (!entry.editing) show(entry);
        }
        if (here !== null && step === here) entry.item.setAttribute('aria-current', 'step');
        else entry.item.removeAttribute('aria-current');
      }
    },
    addChat(who, text, to, edit) {
      const entry: Entry = { line: { who, text, ...to }, item: doc.createElement('li'), editing: false, kind: 'chat', ...(edit && { edit }) };
      put(entry);
      return {
        update(words, up = false, step = entry.line) {
          entry.line = { who, text: words, ...(step.step !== undefined && { step: step.step }), ...(step.go && { go: step.go }) };
          if (up) put(entry);
          else show(entry);
        },
      };
    },
    add(line) {
      const same = entries.find((e) => e.kind === 'line' && e.line.who === line.who && e.line.text === line.text);
      // A line being edited stays where it is.
      if (same?.editing) {
        same.line = { ...line, stored: same.line.stored ?? null };
        return;
      }
      if (same) {
        same.line = line;
        put(same);
      } else put({ line, item: doc.createElement('li'), editing: false, kind: 'line' });
    },
  };
}
