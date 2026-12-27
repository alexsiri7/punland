import { gameFacts, memoryAspects, memoryFeelings, memoryName, memoryResonance, nameOf as nameOfCharacter, type SongAspect } from '../../domain';
import type { Session } from '../session';
import type { DialogueBackend } from './dialogue';

/** What each aspect of a memory asks (worlds spec, "The three aspects of a song"). */
const ASPECT_LABELS: Readonly<Record<SongAspect, string>> = { topic: 'About', feeling: 'Feels', listener: 'For' };

export interface SongSheet {
  readonly element: HTMLElement;
}

/**
 * The song being written in the dream (worlds spec, "A song from the dream"): while a `compose`
 * waits, the picks so far and how many are still to pick; in memories mode (schema 1.48, #543),
 * clicking a memory in the dream reminisces and focuses it here with a separate "Add to the song"
 * / "Remove from the song" button. Once the picks are in, the song is asked of `backend`'s AI, and
 * with no valid answer the game composes it itself (`songComposed` with null).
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
  const focus = doc.createElement('div');
  focus.className = 'song-focus';
  focus.hidden = true;
  const focusName = doc.createElement('p');
  focusName.className = 'song-focus-name';
  const focusMotif = doc.createElement('p');
  focusMotif.className = 'song-focus-motif';
  focusMotif.hidden = true;
  const aspects = doc.createElement('ul');
  aspects.className = 'song-aspects';
  const action = doc.createElement('button');
  action.type = 'button';
  action.className = 'song-action';
  action.addEventListener('click', () => {
    const focused = session.state.composing?.focused;
    if (focused !== undefined) session.dispatch({ type: 'songPick', memory: focused });
  });
  focus.append(focusName, focusMotif, aspects, action);
  sheet.append(title, status, list, focus);

  const nameOf = (id: string, memories: boolean) =>
    memories
      ? memoryName(session.content, id)
      : Object.hasOwn(session.content.characters, id)
        ? nameOfCharacter(session.content, session.state, id)
        : (session.content.objects[id]?.name ?? id);

  const draw = () => {
    const composing = session.state.composing;
    sheet.hidden = composing === undefined;
    if (!composing) return;
    const memories = Boolean(composing.memories);
    sheet.classList.toggle('song-memories', memories);
    const left = composing.need - composing.picks.length;
    if (composing.asked) {
      status.textContent = 'Writing the song…';
    } else if (memories) {
      status.textContent =
        left === composing.need
          ? `Click a memory to reminisce. Add ${left} to the song.`
          : `Add ${left} more to the song, or remove one.`;
    } else {
      status.textContent =
        left === composing.need
          ? `Pick ${left} to sing about.`
          : `Pick ${left} more to sing about, or one again to drop it.`;
    }
    list.replaceChildren(
      ...Array.from({ length: composing.need }, (_, i) => {
        const entry = doc.createElement('li');
        const pick = composing.picks[i];
        if (pick === undefined) {
          entry.textContent = '…';
          entry.classList.add('song-empty');
          return entry;
        }
        const label = nameOf(pick, memories);
        if (memories && !composing.asked) {
          const row = doc.createElement('span');
          row.className = 'song-pick-row';
          const text = doc.createElement('span');
          text.className = 'song-pick-name';
          text.textContent = label;
          const remove = doc.createElement('button');
          remove.type = 'button';
          remove.className = 'song-remove';
          remove.textContent = '×';
          remove.setAttribute('aria-label', `Remove ${label} from the song`);
          remove.addEventListener('click', () => session.dispatch({ type: 'songPick', memory: pick }));
          row.append(text, remove);
          entry.append(row);
        } else {
          entry.textContent = label;
        }
        return entry;
      }),
    );
    const focused =
      memories && !composing.asked && composing.focused !== undefined && composing.candidates.includes(composing.focused)
        ? composing.focused
        : undefined;
    focus.hidden = focused === undefined;
    if (focused !== undefined) {
      const picked = composing.picks.includes(focused);
      focusName.textContent = nameOf(focused, true);
      // What the player has learned to weigh in a memory (schema 1.109), a picture each, and a "?" for the rest.
      const rows = memoryAspects(session.content, session.state.known, focused);
      aspects.hidden = rows.length === 0;
      aspects.replaceChildren(
        ...rows.map(({ aspect, value, picture }) => {
          const tile = doc.createElement('li');
          tile.className = 'song-aspect';
          tile.dataset.aspect = aspect;
          // Its name comes up under the pointer, or on a tap, which focuses it.
          tile.tabIndex = 0;
          tile.dataset.name = `${ASPECT_LABELS[aspect]}: ${value ?? '?'}`;
          if (value === undefined || picture === undefined) {
            tile.classList.add('song-aspect-unknown');
            tile.textContent = '?';
            tile.setAttribute('aria-label', `${ASPECT_LABELS[aspect]}: not sure yet`);
            return tile;
          }
          const img = doc.createElement('img');
          img.src = `pictures/song/${picture}.svg`;
          img.alt = `${ASPECT_LABELS[aspect]}: ${value}`;
          img.draggable = false;
          // A topic new in the story and not drawn yet: its words stand in for the picture.
          img.addEventListener('error', () => tile.replaceChildren(value), { once: true });
          tile.append(img);
          return tile;
        }),
      );
      const feelings = memoryFeelings(session.content, focused);
      const resonates = picked ? [] : memoryResonance(session.content, composing.picks, focused);
      if (rows.length > 0) {
        focusMotif.textContent = '';
        focusMotif.hidden = true;
      } else if (resonates.length > 0 && resonates.length === composing.picks.length) {
        focusMotif.textContent = `Clicks with ${resonates.join(' & ')}`;
        focusMotif.classList.add('song-focus-resonates');
        focusMotif.hidden = false;
      } else if (resonates.length > 0) {
        focusMotif.textContent = `Only echoes ${resonates.join(' & ')}`;
        focusMotif.classList.remove('song-focus-resonates');
        focusMotif.hidden = false;
      } else if (feelings.length > 0) {
        focusMotif.textContent = `Feeling: ${feelings.slice(0, 2).join(' · ')}`;
        focusMotif.classList.remove('song-focus-resonates');
        focusMotif.hidden = false;
      } else {
        focusMotif.textContent = '';
        focusMotif.hidden = true;
      }
      action.textContent = picked ? 'Remove from the song' : 'Add to the song';
      action.classList.toggle('song-action-remove', picked);
    }
  };

  session.subscribe((event) => {
    if (event.type === 'songRequested') {
      const facts = gameFacts(session.content, session.state);
      if (event.memories !== undefined) {
        void (backend.composeMemories?.(event.memories, facts) ?? Promise.resolve(null))
          .catch(() => null)
          .then((result) => {
            if (session.state.composing?.asked) {
              session.dispatch({
                type: 'songComposed',
                lines: result?.lines ?? null,
                score: result?.score ?? null,
                reason: result?.reason ?? null,
              });
            }
          });
      } else {
        void (backend.compose?.(event.picks, facts) ?? Promise.resolve(null))
          .catch(() => null)
          .then((lines) => {
            if (session.state.composing?.asked) session.dispatch({ type: 'songComposed', lines });
          });
      }
    }
    draw();
  });
  draw();
  return { element: sheet };
}
