import { withBandName } from '../../domain';
import type { Session } from '../session';

export interface BoardView {
  readonly element: HTMLElement;
  /** Whether a chart is open: the room behind it takes no input. */
  open(): boolean;
}

/**
 * A ranking's chart (progress spec, "Ranking boards"): a board hotspot or a `showRanking` effect
 * opens it over the scene, a gig-poster list of places, the player's own line picked out in gold.
 * Close or Escape closes it, and a cutscene's effects after it go on.
 */
export function createBoardView(doc: Document, session: Session): BoardView {
  const element = doc.createElement('div');
  element.className = 'board-view';
  element.hidden = true;
  element.setAttribute('role', 'dialog');
  element.setAttribute('aria-modal', 'true');
  const sheet = doc.createElement('div');
  sheet.className = 'board-sheet';
  const title = doc.createElement('h2');
  title.className = 'board-title';
  title.id = 'board-title';
  element.setAttribute('aria-labelledby', title.id);
  const list = doc.createElement('ol');
  list.className = 'board-places';
  const close = doc.createElement('button');
  close.type = 'button';
  close.className = 'board-close';
  close.textContent = 'Close';
  sheet.append(title, list, close);
  element.append(sheet);

  const shut = () => {
    if (session.state.board) session.dispatch({ type: 'closeBoard' });
  };
  close.addEventListener('click', shut);
  // Nothing behind it takes a click or a key.
  element.addEventListener('click', (event) => event.stopPropagation());
  element.addEventListener('pointerdown', (event) => event.stopPropagation());
  doc.addEventListener(
    'keydown',
    (event) => {
      if (element.hidden || event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      shut();
    },
    true,
  );

  const render = () => {
    const board = session.state.board;
    if (!board) {
      element.hidden = true;
      list.replaceChildren();
      return;
    }
    title.textContent = withBandName(board.name, session.state.bandName);
    list.replaceChildren(
      ...board.places.map(({ place, name, player }) => {
        const row = doc.createElement('li');
        row.className = 'board-place';
        if (player) row.setAttribute('aria-current', 'true');
        const at = doc.createElement('span');
        at.className = 'board-at';
        at.textContent = String(place);
        const who = doc.createElement('span');
        who.className = 'board-name';
        who.textContent = withBandName(name, session.state.bandName);
        row.append(at, who);
        return row;
      }),
    );
    const opening = element.hidden;
    element.hidden = false;
    if (opening) close.focus();
  };
  session.subscribe((event) => {
    if (event.type === 'boardShown' || event.type === 'boardClosed') render();
  });
  render();

  return { element, open: () => !element.hidden };
}
