import { gameFacts } from '../../domain';
import type { Session } from '../session';
import type { DialogueBackend } from './dialogue';

export interface SongSheet {
  readonly element: HTMLElement;
}

/**
 * The song being written in the dream (worlds spec, "A song from the dream"): while a `compose`
 * waits, the picks so far and how many are still to pick; once they are in, the song is asked of
 * `backend`'s AI, and with no answer the game composes it itself (`songComposed` with null).
 */
export function createSongSheet(doc: Document, session: Session, backend: DialogueBackend): SongSheet {
  const sheet = doc.createElement('section');
  sheet.className = 'song';
  sheet.setAttribute('aria-label', 'Your song');
  sheet.hidden = true;
  const title = doc.createElement('h2');
  title.className = 'song-title';
  title.textContent = 'A song from the dream';
  const status = doc.createElement('p');
  status.className = 'song-status';
  status.setAttribute('role', 'status');
  const list = doc.createElement('ol');
  list.className = 'song-picks';
  sheet.append(title, status, list);

  const nameOf = (id: string) => (session.content.characters[id] ?? session.content.objects[id])?.name ?? id;
  const draw = () => {
    const composing = session.state.composing;
    sheet.hidden = composing === undefined;
    if (!composing) return;
    const left = composing.need - composing.picks.length;
    status.textContent = composing.asked
      ? 'Writing the song…'
      : left === composing.need
        ? `Pick ${left} to sing about.`
        : `Pick ${left} more to sing about, or one again to drop it.`;
    list.replaceChildren(
      ...Array.from({ length: composing.need }, (_, i) => {
        const entry = doc.createElement('li');
        const pick = composing.picks[i];
        entry.textContent = pick === undefined ? '…' : nameOf(pick);
        entry.classList.toggle('song-empty', pick === undefined);
        return entry;
      }),
    );
  };

  session.subscribe((event) => {
    if (event.type === 'songRequested') {
      const facts = gameFacts(session.content, session.state);
      void (backend.compose?.(event.picks, facts) ?? Promise.resolve(null))
        .catch(() => null)
        .then((lines) => {
          if (session.state.composing?.asked) session.dispatch({ type: 'songComposed', lines });
        });
    }
    draw();
  });
  draw();
  return { element: sheet };
}
