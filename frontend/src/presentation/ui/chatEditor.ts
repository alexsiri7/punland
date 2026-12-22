import type { ChatGift, Condition } from '../../domain';
import type { ChatLine } from './dialogue';

/** Where an edited chat can be kept: one of the character's written-chat stages, or a new one. */
export interface ChatEditTarget {
  readonly id: string;
  readonly label: string;
  /** When it plays, in words. */
  readonly context?: string;
}

/** How a condition, or what an option gives, is picked and told (app/chatConditions.ts). */
export interface Picker<T> {
  readonly kinds: readonly { readonly id: string; readonly label: string; readonly things: readonly { readonly id: string; readonly name: string }[] }[];
  /** The kind and thing of one the picker can make; null for any other, which is told in words. */
  read(value: T): { kind: string; thing: string } | null;
  make(kind: string, thing: string): T;
  describe(value: T): string;
  /** Whether a condition holds at this point in the game. */
  holds?(value: T): boolean;
}

/** When an option shows: while all of these hold (none: any time), or never. */
export type OptionWhen = readonly Condition[] | 'never';

/** A line the editor opens with. */
export interface EditableLine extends ChatLine {
  /** Whether the conversation is over once it is said. */
  readonly ends?: boolean;
  /**
   * The line as the game stores it, when the game says it by itself (a scripted line that something
   * in the chat sets off): fixed there, never part of the written chat.
   */
  readonly automatic?: string;
  /** The player's line: when it is offered, or `story` when the story decides that. */
  readonly when?: readonly Condition[] | 'story';
  /** The player's line: what its written answer gives, besides `story`. */
  readonly gives?: readonly ChatGift[];
  /** What the story gives for the player's line, in words, when it sets one of its moments off. */
  readonly story?: readonly string[];
}

/** A question the character has a written answer to that wasn't asked in this chat. */
export interface EditableOption {
  readonly ask: string;
  readonly when: readonly Condition[];
  readonly gives: readonly ChatGift[];
}

/** What the editor set for an option, each only when it was changed. */
export interface OptionChanges {
  readonly when?: OptionWhen;
  readonly gives?: readonly ChatGift[];
}

/** An option that wasn't asked, as the editor hands it back. */
export interface EditedOption extends OptionChanges {
  readonly ask: string;
}

/** A line as the editor hands it back: what it says now, and what it said in the chat. */
export interface EditedLine extends ChatLine {
  readonly was: string;
  /** What the game stores for a line it says by itself, which `text` rewrites. */
  readonly automatic?: string;
  /** Whether the conversation is over once it is said. */
  readonly ends?: boolean;
  /** The player's line: when it is offered and what it gives, as they stand; left out when not the editor's to set. */
  readonly when?: OptionWhen;
  readonly gives?: readonly ChatGift[];
  /** Which of the two were changed in the editor. */
  readonly changes?: OptionChanges;
}

export interface ChatEditorOptions {
  /** Whom the chat was with, by name. */
  readonly title: string;
  /** The character the chat was with (its lines are kept, with the player's). */
  readonly character: string;
  /** A speaker's name, for the label of each line. */
  name(by: string): string;
  readonly lines: readonly EditableLine[];
  /** Where it can be kept, the first one picked; none for a cutscene. */
  readonly targets: readonly ChatEditTarget[];
  /** A cutscene's exchange: every speaker's lines are stored lines, each fixed where it is kept. */
  readonly cutscene?: boolean;
  /** The other questions the player could be offered here, to say when each shows. */
  readonly others?: readonly EditableOption[];
  /** What conditions can be picked, and what an option can give; without it neither is shown. */
  readonly pickers?: { readonly conditions: Picker<Condition>; readonly gifts: Picker<ChatGift> };
  /** Keeps the lines, and the other options changed; answers null when kept, or what went wrong. */
  save(lines: readonly EditedLine[], target: string, others: readonly EditedOption[]): Promise<string | null>;
}

/**
 * A line nobody edits: someone else's in the drawer (only the player's and the character's make a
 * written chat), or a stage direction such as "(Shows: Guitar)".
 */
export const keptAsIs = (line: EditableLine, character: string, cutscene = false): boolean =>
  (!cutscene && line.automatic === undefined && line.by !== 'player' && line.by !== character) || /^\(.*\)$/.test(line.text.trim());

/** Whether a line is the last of the character's answer to the player: the one that may close the conversation. */
function endsAnAnswer({ lines, character, cutscene }: ChatEditorOptions, at: number): boolean {
  if (cutscene || lines[at]!.by !== character || lines[at]!.automatic !== undefined) return false;
  if (!lines.slice(0, at).some((l) => l.by === 'player')) return false;
  const next = lines.slice(at + 1).find((l) => l.automatic === undefined && (l.by === 'player' || l.by === character));
  return next === undefined || next.by === 'player';
}

const fillSelect = (into: HTMLSelectElement, options: readonly { value: string; text: string }[]) =>
  into.replaceChildren(
    ...options.map(({ value, text }) => {
      const option = into.ownerDocument.createElement('option');
      option.value = value;
      option.textContent = text;
      return option;
    }),
  );

/** A list of conditions or gifts, each picked from lists: its kind, then what it is about. */
function pickList<T>(doc: Document, picker: Picker<T>, what: string, start: readonly T[], emptied: () => void) {
  const rows = doc.createElement('ul');
  const list: { read(): T | null }[] = [];
  const add = (value: T | null) => {
    const row = doc.createElement('li');
    const now = doc.createElement('span');
    now.className = 'chat-editor-now';
    const tell = (v: T | null) => {
      now.textContent = v === null || !picker.holds ? '' : picker.holds(v) ? 'true now' : 'not true now';
    };
    const pick = value === null ? { kind: picker.kinds[0]!.id, thing: '' } : picker.read(value);
    let entry: { read(): T | null };
    if (pick === null) {
      const words = doc.createElement('span');
      words.textContent = picker.describe(value!);
      row.append(words);
      entry = { read: () => value };
    } else {
      const kind = doc.createElement('select');
      kind.setAttribute('aria-label', what);
      fillSelect(kind, picker.kinds.map(({ id, label }) => ({ value: id, text: label })));
      kind.value = pick.kind;
      const thing = doc.createElement('select');
      thing.className = 'chat-editor-thing';
      thing.setAttribute('aria-label', `${what}: which`);
      const fill = (chosen: string) => {
        const things = picker.kinds.find(({ id }) => id === kind.value)!.things;
        fillSelect(thing, [
          { value: '', text: 'Choose…' },
          ...things.map(({ id, name }) => ({ value: id, text: name })),
          // One the game no longer has stays as it is until it is changed.
          ...(chosen !== '' && !things.some(({ id }) => id === chosen) ? [{ value: chosen, text: chosen }] : []),
        ]);
        thing.value = chosen;
      };
      fill(pick.thing);
      entry = { read: () => (thing.value === '' ? null : picker.make(kind.value, thing.value)) };
      kind.addEventListener('change', () => {
        // The same thing under another kind ("he has" to "he doesn't have") stays picked.
        fill(picker.kinds.find(({ id }) => id === kind.value)!.things.some(({ id }) => id === thing.value) ? thing.value : '');
        tell(entry.read());
      });
      thing.addEventListener('change', () => tell(entry.read()));
      row.append(kind, thing);
    }
    tell(value);
    const remove = doc.createElement('button');
    remove.type = 'button';
    remove.textContent = '×';
    remove.setAttribute('aria-label', `Remove this ${what.toLowerCase()}`);
    remove.addEventListener('click', () => {
      list.splice(list.indexOf(entry), 1);
      row.remove();
      if (list.length === 0) emptied();
    });
    row.append(now, remove);
    rows.append(row);
    list.push(entry);
  };
  start.forEach(add);
  return { rows, add, size: () => list.length, read: (): T[] => list.map((entry) => entry.read()).filter((v): v is T & {} => v !== null) };
}

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/** What is set under an option. */
interface OptionEditor {
  readonly element: HTMLElement;
  read(): { when?: OptionWhen; gives: readonly ChatGift[]; changes: OptionChanges };
}

/**
 * Under an option: when it shows (any time, only while conditions hold, or never; `story` when the
 * story decides, with what it gives in words) and what picking it gives.
 */
function optionEditor(
  doc: Document,
  pickers: NonNullable<ChatEditorOptions['pickers']>,
  ask: string,
  { when: start, gives: given = [], story = [] }: Pick<EditableLine, 'when' | 'gives' | 'story'>,
): OptionEditor {
  const element = doc.createElement('div');
  element.className = 'chat-editor-when';
  const button = (text: string) => {
    const b = doc.createElement('button');
    b.type = 'button';
    b.textContent = text;
    return b;
  };
  let readWhen: (() => OptionWhen) | undefined;
  if (start === 'story') {
    const words = doc.createElement('p');
    words.className = 'chat-editor-fixed';
    words.textContent = `The story decides when this one shows${story.length > 0 ? `, and it gives: ${story.join('; ')}` : ''}.`;
    element.append(words);
  } else {
    const mode = doc.createElement('select');
    mode.setAttribute('aria-label', `When “${ask}” shows`);
    fillSelect(mode, [
      { value: 'always', text: 'Shows any time' },
      { value: 'when', text: 'Shows only when…' },
      { value: 'never', text: 'Never shows (remove it)' },
    ]);
    const list = pickList(doc, pickers.conditions, 'Condition', start ?? [], () => {
      mode.value = 'always';
      sync();
    });
    const and = button('And…');
    const sync = () => {
      const only = mode.value === 'when';
      if (only && list.size() === 0) list.add(null);
      list.rows.hidden = !only;
      and.hidden = !only;
    };
    mode.value = list.size() > 0 ? 'when' : 'always';
    mode.addEventListener('change', sync);
    and.addEventListener('click', () => list.add(null));
    sync();
    element.append(mode, list.rows, and);
    readWhen = () => (mode.value === 'never' ? 'never' : mode.value === 'always' ? [] : list.read());
  }
  const gifts = pickList(doc, pickers.gifts, 'Gives', given, () => {});
  const give = button('Gives…');
  give.setAttribute('aria-label', `Add what “${ask}” gives`);
  give.addEventListener('click', () => gifts.add(null));
  element.append(gifts.rows, give);
  return {
    element,
    read: () => {
      const when = readWhen?.();
      const gives = gifts.read();
      return {
        ...(when !== undefined && { when }),
        gives,
        changes: { ...(when !== undefined && !same(when, start ?? []) && { when }), ...(!same(gives, given) && { gives }) },
      };
    },
  };
}

/**
 * Dev mode's chat editor (scenes spec, "Dev mode", "Fixing a chat"): every line of the chat just
 * had, the player's and the character's, each in a box to rewrite or empty to drop, and where to
 * keep them, then "Save to Annie". Escape or Cancel closes it with nothing kept.
 */
export function openChatEditor(doc: Document, host: HTMLElement, options: ChatEditorOptions): { close(): void } {
  const panel = doc.createElement('section');
  panel.className = 'chat-editor';
  panel.setAttribute('role', 'dialog');
  panel.setAttribute('aria-label', `Edit chat with ${options.title}`);
  const heading = doc.createElement('h2');
  heading.textContent = `Edit chat with ${options.title}`;
  const hint = doc.createElement('p');
  hint.className = 'chat-editor-hint';
  hint.textContent = options.cutscene
    ? 'Fix any line. Each one fixed is saved where the game keeps it, and plays from the next load.'
    : 'Fix any line, or empty it to drop it, and say when each option shows and what it gives. Saved lines become the written chat Offline plays.';

  const targetLabel = doc.createElement('label');
  targetLabel.className = 'chat-editor-target';
  targetLabel.append('Save as ');
  const target = doc.createElement('select');
  for (const t of options.targets) {
    const option = doc.createElement('option');
    option.value = t.id;
    option.textContent = t.label;
    target.append(option);
  }
  targetLabel.append(target);
  targetLabel.hidden = options.targets.length === 0;
  const context = doc.createElement('p');
  context.className = 'chat-editor-hint chat-editor-context';
  const tellContext = () => {
    const chosen = options.targets.find((t) => t.id === target.value)?.context;
    context.textContent = chosen === undefined ? '' : `Plays when: ${chosen}`;
    context.hidden = chosen === undefined;
  };
  target.addEventListener('change', tellContext);
  tellContext();

  const list = doc.createElement('ol');
  list.className = 'chat-editor-lines';
  const boxes: { line: EditableLine; box: HTMLTextAreaElement | null; ends?: HTMLInputElement; option?: OptionEditor }[] = options.lines.map((line, i) => {
    const entry = doc.createElement('li');
    entry.className = line.by === 'player' ? 'chat-editor-mine' : 'chat-editor-theirs';
    const who = doc.createElement('span');
    who.className = 'chat-editor-who';
    who.textContent = options.name(line.by);
    entry.append(who);
    if (keptAsIs(line, options.character, options.cutscene)) {
      const text = doc.createElement('p');
      text.className = 'chat-editor-fixed';
      text.textContent = line.text;
      entry.append(text);
      list.append(entry);
      return { line, box: null };
    }
    const box = doc.createElement('textarea');
    box.value = line.automatic ?? line.text;
    box.rows = Math.min(6, Math.max(2, Math.ceil(line.text.length / 48)));
    box.setAttribute('aria-label', `${options.name(line.by)}: line`);
    entry.append(box);
    list.append(entry);
    if (line.automatic !== undefined) {
      const note = doc.createElement('p');
      note.className = 'chat-editor-hint';
      note.textContent = 'Said by the game by itself. A fix is saved where the game keeps the line, so it says it in every chat.';
      entry.append(note);
      return { line, box };
    }
    if (line.by === 'player' && options.pickers && line.when) {
      const option = optionEditor(doc, options.pickers, line.text, line);
      entry.append(option.element);
      return { line, box, option };
    }
    if (!endsAnAnswer(options, i)) return { line, box };
    const endsLabel = doc.createElement('label');
    endsLabel.className = 'chat-editor-ends';
    const ends = doc.createElement('input');
    ends.type = 'checkbox';
    ends.checked = line.ends === true;
    endsLabel.append(ends, ' Closes the conversation');
    entry.append(endsLabel);
    return { line, box, ends };
  });

  const others = doc.createElement('details');
  others.className = 'chat-editor-others';
  const summary = doc.createElement('summary');
  summary.textContent = `Other options here (${options.others?.length ?? 0})`;
  const otherList = doc.createElement('ul');
  const otherEdits = (options.pickers ? (options.others ?? []) : []).map((option) => {
    const entry = doc.createElement('li');
    const ask = doc.createElement('p');
    ask.textContent = option.ask;
    const edited = optionEditor(doc, options.pickers!, option.ask, option);
    entry.append(ask, edited.element);
    otherList.append(entry);
    return { ask: option.ask, edited };
  });
  others.append(summary, otherList);
  others.hidden = otherEdits.length === 0;

  const status = doc.createElement('p');
  status.className = 'chat-editor-status';
  status.setAttribute('role', 'status');
  const buttons = doc.createElement('div');
  buttons.className = 'chat-editor-buttons';
  const save = doc.createElement('button');
  save.type = 'button';
  save.className = 'chat-editor-save';
  save.textContent = 'Save to Annie';
  const cancel = doc.createElement('button');
  cancel.type = 'button';
  cancel.textContent = 'Cancel';
  buttons.append(save, cancel);
  panel.append(heading, hint, targetLabel, context, list, others, status, buttons);

  const close = () => {
    doc.removeEventListener('keydown', onKey, true);
    panel.remove();
  };
  const onKey = (event: KeyboardEvent) => {
    if (event.key !== 'Escape') return;
    event.stopPropagation();
    close();
  };
  doc.addEventListener('keydown', onKey, true);
  // Keys typed here are the editor's, not the game's (number keys pick replies in the drawer).
  panel.addEventListener('keydown', (event) => event.stopPropagation());
  cancel.addEventListener('click', close);
  save.addEventListener('click', () => {
    // A condition or gift still on "Choose…" would be lost: ask for it first.
    const open = [...panel.querySelectorAll<HTMLSelectElement>('select.chat-editor-thing')].find((s) => s.value === '' && !s.closest('[hidden]'));
    if (open) {
      status.textContent = 'Not saved yet: pick what goes in “Choose…”, or remove it with ×.';
      if (others.contains(open)) others.open = true;
      open.focus();
      return;
    }
    const lines: EditedLine[] = boxes.flatMap(({ line, box, ends, option }) => {
      if (box === null) return [];
      const { when, gives, changes } = option?.read() ?? {};
      return [{ by: line.by, text: box.value.trim(), was: line.text, ...(line.automatic !== undefined && { automatic: line.automatic }), ...(ends?.checked && { ends: true }), ...(when !== undefined && { when }), ...(gives && { gives }), ...(changes && { changes }) }];
    });
    save.disabled = true;
    status.textContent = 'Saving…';
    void options.save(lines, target.value, otherEdits.map(({ ask, edited }) => ({ ask, ...edited.read().changes }))).then(
      (problem) => {
        save.disabled = false;
        if (problem === null) {
          status.textContent = 'Saved to Annie.';
          cancel.textContent = 'Close';
        } else status.textContent = problem;
      },
      () => {
        save.disabled = false;
        status.textContent = 'Not saved: something went wrong.';
      },
    );
  });
  host.append(panel);
  (boxes.find((b) => b.box)?.box ?? save).focus();
  return { close };
}
