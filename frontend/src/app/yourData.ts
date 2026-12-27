import { type DataProblem, deleteData, downloadData, forgetLegacy, YOUR_DATA } from '../services/accountData';
import { clearNativeSignIn, currentSession, forgetAccount, type Session } from '../services/auth';
import { legacyGame } from '../services/player';

const LIVE_SITE = 'https://punland.interstellarai.net';

export interface YourData {
  open(): void;
}

/**
 * "Your data" over the title screen (accounts spec): download a copy of everything the backend
 * keeps under `session`'s account, or delete it, whoever another tab has signed in as since. It lives on the title screen because no game runs there:
 * nothing autosaves, chats or sends play events that would bring deleted data back.
 */
export function createYourData(doc: Document, session: Session): YourData {
  const el = <K extends keyof HTMLElementTagNameMap>(tag: K, text = '', className = ''): HTMLElementTagNameMap[K] => {
    const element = doc.createElement(tag);
    element.textContent = text;
    if (className) element.className = className;
    return element;
  };
  const button = (text: string, onClick: () => void) => {
    const element = el('button', text);
    element.type = 'button';
    element.addEventListener('click', onClick);
    return element;
  };

  const view = el('dialog', '', 'your-data-view');
  const title = el('h2', 'Your data');
  title.id = 'your-data-title';
  view.setAttribute('aria-labelledby', title.id);
  const content = el('div', '', 'your-data-content');
  const status = el('p');
  status.setAttribute('role', 'status');
  view.append(content);

  const includeOld = el('input');
  includeOld.type = 'checkbox';
  let old = legacyGame();
  const oldPlayer = () => (includeOld.checked ? (old?.player ?? null) : null);

  let busy = false;
  let deleted = false;

  const show = (focus: HTMLElement, ...body: HTMLElement[]) => {
    status.textContent = '';
    content.replaceChildren(title, ...body);
    focus.focus();
  };

  const close = () => view.close();
  view.addEventListener('close', () => {
    // Escape closes a dialog whatever it is doing: what came of the deletion must still be seen.
    if (busy) view.showModal();
    else if (deleted) doc.defaultView?.location.assign('/');
  });

  /** Runs `work` with the dialog's controls off, saying `doing` meanwhile. */
  const whileBusy = async <T>(doing: string, work: () => Promise<T>): Promise<T> => {
    const focused = doc.activeElement;
    const controls = [...content.querySelectorAll<HTMLButtonElement | HTMLInputElement>('button, input')];
    busy = true;
    for (const control of controls) control.disabled = true;
    status.textContent = doing;
    const result = await work();
    busy = false;
    for (const control of controls) control.disabled = false;
    if (focused instanceof HTMLElement) focused.focus();
    return result;
  };

  const say = (problem: DataProblem, failed: string) => {
    status.textContent =
      problem === 'signed-out' ? 'Your sign-in has run out. Sign out, sign in again, then come back here.' : failed;
  };

  const download = async () => {
    const got = await whileBusy('Getting your data…', () => downloadData(session.token, oldPlayer()));
    if (typeof got === 'string') return say(got, "Couldn't get your data just now. Please try again in a minute.");
    const url = URL.createObjectURL(got);
    const link = el('a');
    link.href = url;
    link.download = `punland-data-${new Date().toISOString().slice(0, 10)}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    status.textContent = 'Your data has been downloaded.';
  };

  const erase = async () => {
    const result = await whileBusy('Deleting…', () => deleteData(session.token, oldPlayer()));
    if (result !== 'deleted') {
      return say(result, "The server didn't confirm it, so your data may still be there. Please try again in a minute.");
    }
    deleted = true;
    forgetAccount(session.account);
    if (includeOld.checked) forgetLegacy();
    void clearNativeSignIn();
    const done = button('Close', close);
    const actions = el('div', '', 'your-data-actions');
    actions.append(done);
    show(done, status, actions);
    const other = currentSession();
    status.textContent = other
      ? `The data of ${session.name} has been deleted. This browser is now signed in as ${other.name}, whose data is untouched.`
      : "Your data has been deleted, and you're signed out.";
    // The app has no tabs. A game open in one runs on, but accountHold keeps it from saving.
    if (!__APP__) {
      const whose = other ? `If ${session.name}'s game` : 'If your game';
      status.textContent += ` ${whose} is still open in another tab, it no longer saves: reload that tab.`;
    }
  };

  const confirm = () => {
    const facts = el('ul');
    facts.append(
      el('li', "Your saved game, conversations, play data and feedback are deleted. This can't be undone."),
      ...(session.site === 'dev' ? [el('li', "That includes the live site's, not only this dev site's.")] : []),
      ...(includeOld.checked ? [el('li', 'The game played in this browser before sign-in is deleted too.')] : []),
      el('li', "Today's usage counts are deleted once the day ends."),
      el('li', 'Sign out of the game on your other devices first: a copy kept there is saved again when you play.'),
    );
    const keep = button('Keep my data', overview);
    const actions = el('div', '', 'your-data-actions');
    actions.append(keep, button('Delete everything', () => void erase()));
    show(keep, el('p', 'Delete all your data?'), facts, status, actions);
  };

  const overview = () => {
    const actions = el('div', '', 'your-data-actions');
    const body: HTMLElement[] = [
      el(
        'p',
        'Under your account, the game keeps your saved game, your conversations with characters, what you did while playing, the feedback you sent and how many AI replies you used today.',
      ),
    ];
    if (old) {
      const row = el('label', '', 'your-data-check');
      row.append(includeOld, el('span', 'Include the game played in this browser before sign-in'));
      body.push(row);
    }
    let first: HTMLElement;
    if (__APP__) {
      // The app's WebView can't save a file, so the phone's browser does.
      const link = el('a', 'Download my data');
      link.href = `${LIVE_SITE}/?${YOUR_DATA}`;
      first = link;
      body.push(el('p', 'The download opens in your browser: sign in there with the same Google account.'));
    } else {
      first = button('Download my data', () => void download());
    }
    actions.append(first, button('Delete all my data…', confirm), button('Close', close));
    show(first, ...body, status, actions);
  };

  return {
    open() {
      old = legacyGame();
      includeOld.checked = false;
      if (!view.isConnected) doc.body.append(view);
      view.showModal();
      overview();
    },
  };
}
