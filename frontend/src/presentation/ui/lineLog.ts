/** A line the game said, for dev mode's Lines log. */
export interface LoggedLine {
  /** Who said it, by name ("Title card" for a caption). */
  readonly who: string;
  /** The line as the player saw it. */
  readonly text: string;
  /** The line as the game stores it, with any `{band}` not filled in; null when no stored line says it. */
  readonly stored: string | null;
}

/** A chat in the log. */
export interface LoggedChat {
  /** Says `text` for the chat from now on, and moves it to the top when `up`. */
  update(text: string, up?: boolean): void;
}

export interface LineLog {
  readonly element: HTMLElement;
  /** Puts a line at the top; one already in the log moves up instead. */
  add(line: LoggedLine): void;
  /** Puts a chat that is over at the top, `edit` opening its editor. */
  addChat(who: string, text: string, edit: () => void): LoggedChat;
}

/** How many lines the log keeps. */
export const LINES_KEPT = 100;

/**
 * Dev mode's Lines log (scenes spec, "Dev mode", "Fixing a spoken line", Alex 2026-12-22): every
 * line said outside a chat, newest first, each stored one with an Edit button that turns it into a
 * box, and among them each chat once it is over, with an Edit chat button. `save` keeps the line as fixed; it answers null when kept, or why not.
 */
export function createLineLog(doc: Document, save: (was: string, text: string) => Promise<string | null>): LineLog {
  const element = doc.createElement('section');
  element.className = 'dev-lines';
  element.setAttribute('aria-label', 'Dev: lines');
  const heading = doc.createElement('h3');
  heading.textContent = 'Lines';
  const empty = doc.createElement('p');
  empty.className = 'dev-lines-hint';
  empty.textContent = 'Lines said and chats had show here, newest first.';
  const list = doc.createElement('ol');
  element.append(heading, empty, list);
  // Keys typed here are the editor's, not the game's.
  element.addEventListener('keydown', (event) => event.stopPropagation());

  interface Entry {
    line: LoggedLine;
    readonly item: HTMLLIElement;
    editing: boolean;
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
    entry.item.replaceChildren(who, text);
    if (entry.edit) {
      const edit = button('Edit chat', entry.edit);
      edit.setAttribute('aria-label', `Edit chat: ${entry.line.who}`);
      who.after(edit);
    } else if (entry.line.stored === null) {
      entry.item.className = 'dev-lines-unstored';
      entry.item.title = 'Put together as you play: no stored line to edit';
    } else {
      const edit = button('Edit', () => open(entry));
      edit.setAttribute('aria-label', `Edit line: ${entry.line.text}`);
      who.after(edit);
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
    if (was === null) return;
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
    addChat(who, text, edit) {
      const entry: Entry = { line: { who, text, stored: null }, item: doc.createElement('li'), editing: false, edit };
      put(entry);
      return {
        update(words, up = false) {
          entry.line = { ...entry.line, text: words };
          if (up) put(entry);
          else show(entry);
        },
      };
    },
    add(line) {
      const same = entries.find((e) => !e.edit && e.line.who === line.who && e.line.text === line.text);
      // A line being edited stays where it is.
      if (same?.editing) return;
      if (same) {
        same.line = line;
        put(same);
      } else put({ line, item: doc.createElement('li'), editing: false });
    },
  };
}
