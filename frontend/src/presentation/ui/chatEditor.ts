import type { ChatLine } from './dialogue';

/** Where an edited chat can be kept: one of the character's written-chat stages, or a new one. */
export interface ChatEditTarget {
  readonly id: string;
  readonly label: string;
}

/** A line as the editor hands it back: what it says now, and what it said in the chat. */
export interface EditedLine extends ChatLine {
  readonly was: string;
  /** Whether the conversation is over once it is said. */
  readonly ends?: boolean;
}

export interface ChatEditorOptions {
  /** Whom the chat was with, by name. */
  readonly title: string;
  /** The character the chat was with (its lines are kept, with the player's). */
  readonly character: string;
  /** A speaker's name, for the label of each line. */
  name(by: string): string;
  readonly lines: readonly (ChatLine & { readonly ends?: boolean })[];
  /** Where it can be kept, the first one picked; none for a cutscene. */
  readonly targets: readonly ChatEditTarget[];
  /** A cutscene's exchange: every speaker's lines are stored lines, each fixed where it is kept. */
  readonly cutscene?: boolean;
  /** Keeps the lines; answers null when kept, or what went wrong. */
  save(lines: readonly EditedLine[], target: string): Promise<string | null>;
}

/**
 * A line nobody edits: someone else's in the drawer (only the player's and the character's make a
 * written chat), or a stage direction such as "(Shows: Guitar)".
 */
export const keptAsIs = (line: ChatLine, character: string, cutscene = false): boolean =>
  (!cutscene && line.by !== 'player' && line.by !== character) || /^\(.*\)$/.test(line.text.trim());

/** Whether a line is the last of the character's answer to the player: the one that may close the conversation. */
function endsAnAnswer({ lines, character, cutscene }: ChatEditorOptions, at: number): boolean {
  if (cutscene || lines[at]!.by !== character) return false;
  if (!lines.slice(0, at).some((l) => l.by === 'player')) return false;
  const next = lines.slice(at + 1).find((l) => l.by === 'player' || l.by === character);
  return next === undefined || next.by === 'player';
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
    : 'Fix any line, or empty it to drop it. Saved lines become the written chat Offline plays.';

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

  const list = doc.createElement('ol');
  list.className = 'chat-editor-lines';
  const boxes: { line: ChatLine; box: HTMLTextAreaElement | null; ends?: HTMLInputElement }[] = options.lines.map((line, i) => {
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
    box.value = line.text;
    box.rows = Math.min(6, Math.max(2, Math.ceil(line.text.length / 48)));
    box.setAttribute('aria-label', `${options.name(line.by)}: line`);
    entry.append(box);
    list.append(entry);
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
  panel.append(heading, hint, targetLabel, list, status, buttons);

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
    const lines: EditedLine[] = boxes.flatMap(({ line, box, ends }) =>
      box === null ? [] : [{ by: line.by, text: box.value.trim(), was: line.text, ...(ends?.checked && { ends: true }) }],
    );
    save.disabled = true;
    status.textContent = 'Saving…';
    void options.save(lines, target.value).then(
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
