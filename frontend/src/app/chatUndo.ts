import type { DialogueBackend } from '../presentation/ui';

/**
 * Undoing chats in dev mode (scenes spec, "Undoing a chat on the dev site", Alex 2026-12-22): the
 * backend keeps each character's side of its conversations, so stepping back to before a chat also
 * has it put back there, or the character would remember what was undone.
 */
export interface ChatUndo {
  /** How many turns the game has had so far: what `undo` goes to. */
  asked(): number;
  /**
   * Goes to when the game had had `asked` turns, back or, until the next turn, forward again. The
   * characters forget the turns since as the next one is asked for, which waits for it.
   */
  undo(asked: number): void;
}

/** `dialogue`, keeping what each turn's `debug.before` (the dev site's) says it changed. */
export function undoable(dialogue: DialogueBackend): { dialogue: DialogueBackend; chats: ChatUndo } {
  /** The turns not undone, each with the conversation as it was before it, null while the backend didn't say. */
  const turns: { character: string; before: Promise<unknown> }[] = [];
  /** How many of them the game has had, where it was gone back to and no turn asked for since; else null. */
  let had: number | null = null;
  /** The undoing under way, which the next turn waits for. */
  let forgetting: Promise<void> | null = null;

  const forget = (asked: number): void => {
    const undone = turns.splice(asked);
    if (undone.length === 0 || !dialogue.restore) return;
    const earlier = forgetting;
    const now = (async () => {
      await earlier;
      // A turn still on its way is stored once it is answered, so all are waited for.
      const befores = await Promise.all(undone.map((turn) => turn.before));
      const first = new Map<string, unknown>();
      undone.forEach(({ character }, i) => {
        if (befores[i] !== null && !first.has(character)) first.set(character, befores[i]);
      });
      await Promise.all([...first].map(([character, before]) => dialogue.restore!(character, before)));
    })();
    forgetting = now;
    void now.then(() => {
      if (forgetting === now) forgetting = null;
    });
  };

  const wrapped = Object.create(dialogue) as DialogueBackend;
  wrapped.turn = (...args) => {
    if (had !== null) forget(had);
    had = null;
    const answer = forgetting ? forgetting.then(() => dialogue.turn(...args)) : dialogue.turn(...args);
    turns.push({
      character: args[0],
      before: answer.then(
        (turn) => turn?.debug?.before ?? null,
        () => null,
      ),
    });
    return answer;
  };

  return {
    dialogue: wrapped,
    chats: {
      asked: () => had ?? turns.length,
      undo(asked) {
        had = asked;
      },
    },
  };
}
