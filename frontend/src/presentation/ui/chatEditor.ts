import type { ChatGift, Condition, Effect } from '../../domain';
import type { ChatLine } from './dialogue';

/** Where an edited chat can be kept: one of the character's written-chat stages, or a new one. */
export interface ChatEditTarget {
  readonly id: string;
  readonly label: string;
  /** When it plays; left out where that isn't the editor's to set. */
  readonly when?: readonly Condition[];
}

/** A condition or gift as it is picked: its kind, and what that kind asks for. */
export interface Picked<T> {
  readonly kind: string;
  readonly thing?: string;
  readonly number?: number;
  readonly nested?: readonly T[];
}

/** How a condition, or what an option gives, is picked and told (app/chatConditions.ts). */
export interface Picker<T> {
  readonly kinds: readonly {
    readonly id: string;
    readonly label: string;
    /** What it can be about; none for a kind with nothing to pick from. */
    readonly things?: readonly { readonly id: string; readonly name: string }[];
    /** A whole number it takes, 0 or more unless `any`. */
    readonly number?: { readonly label: string; readonly optional?: true; readonly any?: true };
    /** It holds a list of its own: "one of these". */
    readonly nested?: true;
  }[];
  /** What was picked for one the picker can make; null for any other, which is told in words. */
  read(value: T): Picked<T> | null;
  make(pick: Picked<T>): T;
  describe(value: T): string;
  /** Whether a condition holds at this point in the game. */
  holds?(value: T): boolean;
}

/** A list the story keeps, of what something it does requires or gives; `key` says which when it is changed. */
export type StoryRuleList = { readonly key: string; readonly label: string } & ({ readonly conditions: readonly Condition[] } | { readonly effects: readonly Effect[] });

/** Something the story does in a chat, with all it requires and gives. */
export interface StoryRules {
  /** What it is, in words. */
  readonly title: string;
  /** What else it takes, that is no list. */
  readonly notes: readonly string[];
  readonly lists: readonly StoryRuleList[];
}

/** A list of the story's as the editor changed it. */
export interface ChangedRule {
  readonly key: string;
  readonly now: readonly Condition[] | readonly Effect[];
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
  /** What the player's line set off in the story, where it is something the story keeps. */
  readonly story?: StoryRules;
  /** The player picked it from the game's own buttons, which close the conversation. */
  readonly button?: boolean;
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

/** What can be picked: conditions, what a written option gives, and what the story gives. */
export interface EditorPickers {
  readonly conditions: Picker<Condition>;
  readonly gifts: Picker<ChatGift>;
  readonly effects: Picker<Effect>;
  /** Whether an effect gives or changes something, not only plays (a line, a move). */
  changes(effect: Effect): boolean;
}

/** What was edited besides the chat's lines. */
export interface MoreEdits {
  /** The options that weren't asked, those changed. */
  readonly others?: readonly EditedOption[];
  /** When the stage it is kept as plays, only when that was changed. */
  readonly stageWhen?: readonly Condition[];
  readonly rules?: readonly ChangedRule[];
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
  readonly pickers?: EditorPickers;
  /** What else the story does in chats with the character. */
  readonly story?: readonly StoryRules[];
  /** Keeps the lines, and all else that was changed; answers null when kept, or what went wrong. */
  save(lines: readonly EditedLine[], target: string, more: MoreEdits): Promise<string | null>;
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

/** A row of a list: what it was as the editor opened, if it was there, and what it is now; null while not all is picked. */
interface Row<T> {
  readonly was: T | null;
  read(): T | null;
}

/** A list of conditions or gifts, each picked from lists: its kind, then what it is about. */
function pickList<T>(doc: Document, picker: Picker<T>, what: string, start: readonly T[], emptied: () => void) {
  const rows = doc.createElement('ul');
  const list: Row<T>[] = [];
  const add = (value: T | null) => {
    const row = doc.createElement('li');
    const now = doc.createElement('span');
    now.className = 'chat-editor-now';
    const tell = (v: T | null) => {
      now.textContent = v === null || !picker.holds ? '' : picker.holds(v) ? 'true now' : 'not true now';
    };
    const drop = () => {
      list.splice(list.indexOf(entry), 1);
      row.remove();
      if (list.length === 0) emptied();
    };
    const pick = value === null ? { kind: picker.kinds[0]!.id } : picker.read(value);
    let entry: Row<T>;
    if (pick === null) {
      const words = doc.createElement('span');
      words.textContent = picker.describe(value!);
      row.append(words);
      entry = { was: value, read: () => value };
    } else {
      const kind = doc.createElement('select');
      kind.setAttribute('aria-label', what);
      fillSelect(kind, picker.kinds.map(({ id, label }) => ({ value: id, text: label })));
      kind.value = pick.kind;
      const about = doc.createElement('span');
      about.className = 'chat-editor-about';
      // Read as it was until something in the row is changed.
      let changed = value === null;
      let make: () => T | null = () => null;
      const read = () => (changed ? make() : value);
      const change = () => {
        changed = true;
        tell(read());
      };
      const fill = (chosen: Picked<T>) => {
        const { things, number, nested } = picker.kinds.find(({ id }) => id === kind.value)!;
        about.replaceChildren();
        let thing: HTMLSelectElement | undefined;
        if (things) {
          thing = doc.createElement('select');
          thing.className = 'chat-editor-thing';
          thing.setAttribute('aria-label', `${what}: which`);
          const at = chosen.thing ?? '';
          fillSelect(thing, [
            { value: '', text: 'Choose…' },
            ...things.map(({ id, name }) => ({ value: id, text: name })),
            // One the game no longer has stays as it is until it is changed.
            ...(at !== '' && !things.some(({ id }) => id === at) ? [{ value: at, text: at }] : []),
          ]);
          thing.value = at;
          thing.addEventListener('change', change);
          about.append(thing);
        }
        let count: HTMLInputElement | undefined;
        if (number) {
          count = doc.createElement('input');
          count.type = 'number';
          count.step = '1';
          if (!number.any) count.min = '0';
          // One it needs is asked for as a thing is.
          count.className = number.optional ? 'chat-editor-number' : 'chat-editor-number chat-editor-thing';
          count.setAttribute('aria-label', `${what}: ${number.label}`);
          count.title = number.label;
          count.value = chosen.number === undefined ? '' : String(chosen.number);
          count.addEventListener('input', change);
          about.append(count);
        }
        const inner = nested && pickList(doc, picker, what, chosen.nested ?? [], drop);
        if (inner) {
          if (inner.size() === 0) inner.add(null);
          const or = doc.createElement('button');
          or.type = 'button';
          or.textContent = 'Or…';
          or.addEventListener('click', () => {
            inner.add(null);
            change();
          });
          inner.rows.addEventListener('change', change);
          inner.rows.addEventListener('input', change);
          inner.rows.addEventListener('click', change);
          about.append(inner.rows, or);
        }
        row.classList.toggle('chat-editor-nested', nested === true);
        make = () => {
          if (thing?.value === '' || (count && !number!.optional && count.value === '')) return null;
          const held = inner?.read();
          if (held?.length === 0) return null;
          return picker.make({
            kind: kind.value,
            ...(thing && { thing: thing.value }),
            ...(count && count.value !== '' && { number: Math.trunc(Number(count.value)) }),
            ...(held && { nested: held }),
          });
        };
      };
      fill(pick);
      entry = { was: value, read };
      kind.addEventListener('change', () => {
        // The same thing under another kind ("he has" to "he doesn't have") stays picked.
        const thing = about.querySelector<HTMLSelectElement>(':scope > select')?.value;
        const count = about.querySelector<HTMLInputElement>(':scope > input')?.value ?? '';
        const { things, nested: holds } = picker.kinds.find(({ id }) => id === kind.value)!;
        const now = holds && row.classList.contains('chat-editor-nested') ? read() : null;
        const nested = now === null ? undefined : picker.read(now)?.nested;
        fill({
          kind: kind.value,
          ...(thing !== undefined && things?.some(({ id }) => id === thing) && { thing }),
          ...(count !== '' && { number: Number(count) }),
          ...(nested && { nested }),
        });
        change();
      });
      row.append(kind, about);
    }
    tell(value);
    const remove = doc.createElement('button');
    remove.type = 'button';
    remove.textContent = '×';
    remove.setAttribute('aria-label', `Remove this ${what.toLowerCase()}`);
    remove.addEventListener('click', drop);
    row.append(now, remove);
    rows.append(row);
    list.push(entry);
  };
  start.forEach(add);
  return { rows, add, size: () => list.length, all: (): readonly Row<T>[] => list, read: (): T[] => list.map((entry) => entry.read()).filter((v): v is T & {} => v !== null) };
}

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

/** What is set under an option. */
interface OptionEditor {
  readonly element: HTMLElement;
  read(): { when?: OptionWhen; gives: readonly ChatGift[]; changes: OptionChanges; rules: readonly ChangedRule[] };
}

const textButton = (doc: Document, text: string): HTMLButtonElement => {
  const button = doc.createElement('button');
  button.type = 'button';
  button.textContent = text;
  return button;
};

/** What ends what happens in the room or the act: what is given comes before it. */
const LEAVING = ['reachGoal', 'goTo', 'goBack', 'enterWorld', 'talk', 'converse', 'endDay', 'closeChat'];

/**
 * The effects with what they give as edited, each in its place; those that only play stay as they
 * are, and one added goes before anything that ends the act, the day or the chat.
 */
export function withGifts(effects: readonly Effect[], changes: (effect: Effect) => boolean, rows: readonly Row<Effect>[]): Effect[] {
  const kept = effects.flatMap((effect) => {
    if (!changes(effect)) return [effect];
    const now = rows.find((row) => row.was === effect)?.read();
    return now ? [now] : [];
  });
  const added = rows.flatMap((row) => (row.was === null ? [row.read()] : [])).filter((effect) => effect !== null);
  const [last, first] = [added.filter((e) => 'closeChat' in e), added.filter((e) => !('closeChat' in e))];
  const at = kept.findIndex((effect) => LEAVING.some((key) => key in effect));
  return [...(at < 0 ? [...kept, ...first] : [...kept.slice(0, at), ...first, ...kept.slice(at)]), ...last];
}

/** All the story requires and gives for something it does, each list to change. */
function rulesEditor(doc: Document, pickers: EditorPickers, { notes, lists }: StoryRules, name: string): { readonly element: HTMLElement; read(): ChangedRule[] } {
  const element = doc.createElement('div');
  element.className = 'chat-editor-when chat-editor-rules';
  const read = lists.map((list) => {
    const label = doc.createElement('h4');
    label.textContent = list.label;
    const part = doc.createElement('section');
    part.setAttribute('aria-label', `${list.label}: ${name}`);
    element.append(part);
    const none = doc.createElement('p');
    const tell = (size: number) => {
      none.textContent = 'conditions' in list ? 'Nothing: any time.' : 'Nothing.';
      none.hidden = size > 0;
    };
    const show = <T,>(picker: Picker<T>, what: string, start: readonly T[], more: string) => {
      const rows = pickList(doc, picker, what, start, () => tell(0));
      const add = textButton(doc, more);
      add.addEventListener('click', () => {
        rows.add(null);
        tell(rows.size());
      });
      part.append(label, none, rows.rows, add);
      tell(rows.size());
      return rows;
    };
    if ('conditions' in list) {
      const rows = show(pickers.conditions, 'Condition', list.conditions, 'And…');
      return () => ({ key: list.key, was: list.conditions, now: rows.read() });
    }
    const rows = show(pickers.effects, 'Gives', list.effects.filter(pickers.changes), 'Gives…');
    return () => ({ key: list.key, was: list.effects, now: withGifts(list.effects, pickers.changes, rows.all()) });
  });
  if (notes.length > 0) {
    const also = doc.createElement('p');
    also.className = 'chat-editor-fixed';
    also.textContent = notes.join(' ');
    element.append(also);
  }
  return { element, read: () => read.map((list) => list()).flatMap(({ key, was, now }) => (same(was, now) ? [] : [{ key, now }])) };
}

/**
 * Under an option: when it shows (any time, only while conditions hold, or never; `story` when the
 * story decides, with all it requires and gives) and what picking it gives.
 */
function optionEditor(
  doc: Document,
  pickers: EditorPickers,
  ask: string,
  { when: start, gives: given = [], story, button: fromButton }: Pick<EditableLine, 'when' | 'gives' | 'story' | 'button'>,
): OptionEditor {
  const element = doc.createElement('div');
  element.className = 'chat-editor-when';
  const button = (text: string) => textButton(doc, text);
  let readWhen: (() => OptionWhen) | undefined;
  let rules: ReturnType<typeof rulesEditor> | undefined;
  if (start === 'story') {
    const words = doc.createElement('p');
    words.className = 'chat-editor-fixed';
    words.textContent = story
      ? `The story does this: ${story.title}. A change is saved where the game keeps it.${fromButton ? ' It closes the conversation, as the game’s own buttons always do.' : ''}`
      : 'The story decides when this one shows.';
    element.append(words);
    if (story) {
      rules = rulesEditor(doc, pickers, story, ask);
      element.append(rules.element);
    }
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
  // The story's own gifts are in its lists; a written answer to it may give more.
  if (!rules || given.length > 0) element.append(gifts.rows, give);
  return {
    element,
    read: () => {
      const when = readWhen?.();
      const gives = gifts.read();
      return {
        ...(when !== undefined && { when }),
        gives,
        rules: rules?.read() ?? [],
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
  // When the stage it is kept as plays: that stage's conditions, or the new one's.
  const context = doc.createElement('div');
  context.className = 'chat-editor-when chat-editor-context';
  let stage: ReturnType<typeof rulesEditor> | undefined;
  const tellContext = () => {
    const when = options.targets.find((t) => t.id === target.value)?.when;
    stage = when && options.pickers && rulesEditor(doc, options.pickers, { title: '', notes: [], lists: [{ key: 'stage', label: 'This chat plays when', conditions: when }] }, 'the chat');
    context.replaceChildren(...(stage ? [stage.element] : []));
    context.hidden = stage === undefined;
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
      // "(Shows: Guitar)" is no line to fix, but what it sets off can be changed.
      if (!options.pickers || !line.story) return { line, box: null };
      const option = optionEditor(doc, options.pickers, line.text, line);
      entry.append(option.element);
      return { line, box: null, option };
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

  // What else the story does here, each opened to see: there can be many.
  const story = doc.createElement('details');
  story.className = 'chat-editor-others chat-editor-story';
  const storySummary = doc.createElement('summary');
  storySummary.textContent = `What the story does in chats with ${options.title} (${options.story?.length ?? 0})`;
  const storyList = doc.createElement('ul');
  const storyEdits: ReturnType<typeof rulesEditor>[] = [];
  for (const moment of options.pickers ? (options.story ?? []) : []) {
    const entry = doc.createElement('li');
    const one = doc.createElement('details');
    const what = doc.createElement('summary');
    what.textContent = moment.title;
    one.append(what);
    one.addEventListener('toggle', () => {
      if (!one.open || one.childElementCount > 1) return;
      const edited = rulesEditor(doc, options.pickers!, moment, moment.title);
      storyEdits.push(edited);
      one.append(edited.element);
    });
    entry.append(one);
    storyList.append(entry);
  }
  story.append(storySummary, storyList);
  story.hidden = storyList.childElementCount === 0;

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
  panel.append(heading, hint, targetLabel, context, list, others, story, status, buttons);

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
    const open = [...panel.querySelectorAll<HTMLSelectElement | HTMLInputElement>('.chat-editor-thing')].find((s) => s.value === '' && !s.closest('[hidden]'));
    if (open) {
      status.textContent = 'Not saved yet: pick or fill in what is still empty, or remove it with ×.';
      for (let around = open.closest('details'); around; around = around.parentElement!.closest('details')) around.open = true;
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
    const [stageWhen] = stage?.read() ?? [];
    const more: MoreEdits = {
      others: otherEdits.map(({ ask, edited }) => ({ ask, ...edited.read().changes })),
      ...(stageWhen && { stageWhen: stageWhen.now as readonly Condition[] }),
      rules: [...boxes.flatMap(({ option }) => option?.read().rules ?? []), ...storyEdits.flatMap((edited) => edited.read())],
    };
    void options.save(lines, target.value, more).then(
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
