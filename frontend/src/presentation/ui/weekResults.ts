import { gameFacts, saysInForce, type WeekDirectorInput, withBandName } from '../../domain';
import type { Session } from '../session';
import type { DialogueBackend } from './dialogue';

export interface WeekResultsView {
  readonly element: HTMLElement;
  /** Whether the week's results dialog (asking or showing) is open: the room behind it takes no input. */
  open(): boolean;
}

/**
 * The week's results screen (progress spec, "Weeks" and "The week director", schema 1.49, #570, #571):
 * when a show closes the week, asks the backend's week director for bounded outcomes (or falls back
 * offline immediately when unavailable), and shows the saved week's news in a modal dialog over the
 * scene. Continue or Escape dismisses it and starts the next week.
 */
export function createWeekResultsView(
  doc: Document,
  session: Session,
  backend: DialogueBackend,
): WeekResultsView {
  const element = doc.createElement('div');
  element.className = 'week-results-view';
  element.hidden = true;
  element.setAttribute('role', 'dialog');
  element.setAttribute('aria-modal', 'true');

  const sheet = doc.createElement('div');
  sheet.className = 'week-results-sheet';

  const title = doc.createElement('h2');
  title.className = 'week-results-title';
  title.id = 'week-results-title';
  element.setAttribute('aria-labelledby', title.id);

  const status = doc.createElement('p');
  status.className = 'week-results-status';
  status.setAttribute('role', 'status');

  const recap = doc.createElement('ul');
  recap.className = 'week-results-recap';
  recap.hidden = true;

  const list = doc.createElement('ul');
  list.className = 'week-results-news';

  const body = doc.createElement('div');
  body.className = 'week-results-body';
  body.append(recap, list);

  const close = doc.createElement('button');
  close.type = 'button';
  close.className = 'week-results-close';
  close.textContent = 'Continue';

  sheet.append(title, status, body, close);
  element.append(sheet);

  const dismiss = () => {
    if (session.state.weekClosing?.status === 'showing') {
      session.dispatch({ type: 'dismissWeekResults' });
    }
  };
  close.addEventListener('click', dismiss);
  // Nothing behind it takes a click or a key.
  element.addEventListener('click', (event) => event.stopPropagation());
  element.addEventListener('pointerdown', (event) => event.stopPropagation());
  doc.addEventListener(
    'keydown',
    (event) => {
      if (element.hidden || event.key !== 'Escape') return;
      if (session.state.weekClosing?.status !== 'showing') return;
      event.preventDefault();
      event.stopPropagation();
      dismiss();
    },
    true,
  );

  const render = () => {
    const closing = session.state.weekClosing;
    if (!closing) {
      element.hidden = true;
      recap.replaceChildren();
      recap.hidden = true;
      list.replaceChildren();
      status.hidden = true;
      return;
    }
    const opening = element.hidden;
    element.hidden = false;
    title.textContent = `Week ${closing.week} Results`;
    if (closing.status === 'asking') {
      status.textContent = "Tallying the week's news…";
      status.hidden = false;
      recap.replaceChildren();
      recap.hidden = true;
      list.replaceChildren();
      close.hidden = true;
      return;
    }
    status.hidden = true;
    close.hidden = false;
    close.textContent = `Start Week ${closing.week + 1}`;
    const beats = closing.result.recap ?? [];
    if (beats.length > 0) {
      recap.replaceChildren(
        ...beats.map((line) => {
          const item = doc.createElement('li');
          item.className = 'week-results-recap-item';
          item.textContent = withBandName(line, session.state.bandName);
          return item;
        }),
      );
      recap.hidden = false;
    } else {
      recap.replaceChildren();
      recap.hidden = true;
    }
    list.replaceChildren(
      ...closing.result.news.map((line) => {
        const item = doc.createElement('li');
        item.className = 'week-results-item';
        item.textContent = withBandName(line, session.state.bandName);
        return item;
      }),
    );
    if (opening || !close.hidden) close.focus();
  };

  const requestDirector = (week: number, input: WeekDirectorInput) => {
    const facts = gameFacts(session.content, session.state);
    facts.plan = { says: saysInForce(session.content, session.state, facts.world) };
    void (backend.directWeek?.(input, facts) ?? Promise.resolve(null))
      .catch(() => null)
      .then((proposal) => {
        if (session.state.weekClosing?.status === 'asking' && session.state.weekClosing.week === week) {
          session.dispatch({ type: 'weekDirected', week, proposal });
        }
      });
  };

  session.subscribe((event) => {
    if (event.type === 'weekDirectorRequested') {
      render();
      requestDirector(event.week, event.input);
      return;
    }
    if (event.type === 'weekClosed' || event.type === 'weekResultsDismissed') {
      render();
    }
  });
  render();
  // Resumed from a save made while waiting on the director: retry the director (or fall back offline).
  if (session.state.weekClosing?.status === 'asking') {
    requestDirector(session.state.weekClosing.week, session.state.weekClosing.input);
  }

  return { element, open: () => !element.hidden };
}
