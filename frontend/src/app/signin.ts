import { isSaveGame } from '../domain/save';
import { YOUR_DATA } from '../services/accountData';
import { apiBase } from '../services/api';
import {
  authConfig,
  authHeaders,
  clearNativeSignIn,
  completeSignIn,
  currentSession,
  isNativeAuth,
  type Session,
  signIn,
  signOut,
  testSignIn,
} from '../services/auth';
import { decline, declined, importLegacy, legacyGame } from '../services/player';
import { localAccountSaves } from '../services/save';
import { createYourData } from './yourData';

/**
 * The title screen's sign-in (accounts spec): nothing is played before it. Answers the session
 * once the player is signed in; null when the page stays on the title screen (not signed in,
 * sign-in not set up, or refused on the dev site), saying why.
 */
export async function signInGate(doc: Document = document): Promise<Session | null> {
  const ui = elements(doc);
  const view = doc.defaultView;
  if (!view) return null;
  const answer = await completeSignIn(view.location, view.history);
  if (answer && 'refused' in answer) {
    devOnly(ui);
    return null;
  }
  const session = answer && 'session' in answer ? answer.session : currentSession();
  if (session) {
    signedIn(ui, session, view);
    await offerImport(ui, session);
    return session;
  }
  let clientId: string | null;
  let testLogin = false;
  try {
    ({ clientId, testLogin } = await authConfig());
  } catch {
    say(ui, "Can't reach the game's server just now.", 'Please try again in a little while.');
    return null;
  }
  // Local development (the Vite dev server, never a build) against a backend that allows it.
  if (import.meta.env.DEV && testLogin) {
    ui.testSignIn.hidden = false;
    ui.testSignIn.addEventListener('click', async () => {
      if (await testSignIn('local-dev')) view.location.reload();
    });
  }
  if (clientId === null) {
    if (import.meta.env.DEV && testLogin) return null;
    say(ui, "Sign-in isn't set up yet.", 'The game opens here as soon as it is. Please come back soon.');
    return null;
  }
  if (answer && 'failed' in answer) say(ui, answer.failed);
  const id = clientId;
  ui.signIn.hidden = false;
  ui.signIn.addEventListener('click', () => {
    if (ui.signIn.disabled) return;
    ui.signIn.disabled = true;
    void signIn(id, view.location).then((result) => {
      if (result && 'session' in result) {
        view.location.reload();
        return;
      }
      ui.signIn.disabled = false;
      if (result && 'refused' in result) devOnly(ui);
      else if (result && 'failed' in result) say(ui, result.failed);
    });
  });
  return null;
}

interface Ui {
  signIn: HTMLButtonElement;
  testSignIn: HTMLButtonElement;
  signedIn: HTMLElement;
  name: HTMLElement;
  signOut: HTMLButtonElement;
  yourData: HTMLButtonElement;
  problem: HTMLElement;
  offer: HTMLElement;
  offerNote: HTMLElement;
  offerYes: HTMLButtonElement;
  offerNo: HTMLButtonElement;
}

function elements(doc: Document): Ui {
  const get = <T extends HTMLElement>(selector: string): T => {
    const element = doc.querySelector<T>(selector);
    if (!element) throw new Error(`title screen markup missing: ${selector}`);
    return element;
  };
  return {
    signIn: get<HTMLButtonElement>('#sign-in'),
    testSignIn: get<HTMLButtonElement>('#test-sign-in'),
    signedIn: get('#signed-in'),
    name: get('#signed-in-name'),
    signOut: get<HTMLButtonElement>('#sign-out'),
    yourData: get<HTMLButtonElement>('#your-data'),
    problem: get('#title-problem'),
    offer: get('#import-offer'),
    offerNote: get('#import-note'),
    offerYes: get<HTMLButtonElement>('#import-yes'),
    offerNo: get<HTMLButtonElement>('#import-no'),
  };
}

/** A message under the menu, as text (names and reasons are never markup). */
function say(ui: Ui, lead: string, more?: string): void {
  const doc = ui.problem.ownerDocument;
  const paragraphs = [lead, ...(more ? [more] : [])].map((text) => {
    const p = doc.createElement('p');
    p.textContent = text;
    return p;
  });
  ui.problem.replaceChildren(...paragraphs);
  ui.problem.hidden = false;
}

function signedIn(ui: Ui, session: Session, view: Window): void {
  ui.name.textContent = `Signed in as ${session.name}`;
  ui.signedIn.hidden = false;
  ui.signOut.addEventListener('click', () => {
    signOut();
    if (isNativeAuth()) {
      void clearNativeSignIn().finally(() => view.location.reload());
      return;
    }
    view.location.reload();
  });
  const yourData = createYourData(ui.signedIn.ownerDocument, session);
  ui.yourData.addEventListener('click', () => yourData.open());
  // The Settings menu and the privacy page link here.
  if (new URLSearchParams(view.location.search).has(YOUR_DATA)) yourData.open();
}

/** The dev site, to someone not on Annie's list of collaborators. */
function devOnly(ui: Ui): void {
  say(
    ui,
    'Dev access is for collaborators.',
    "This is the work-in-progress version of Tune Story, open to the people making it. Thanks for stopping by: the game itself is at punland.interstellarai.net.",
  );
  const doc = ui.problem.ownerDocument;
  const link = doc.createElement('a');
  link.href = 'https://punland.interstellarai.net/';
  link.className = 'title-action';
  link.textContent = 'Play Tune Story';
  ui.problem.append(link);
}

/** Whether the account has a save: the backend says there is none with a 204, so any failure is `unknown`. */
async function checkAccountSave(headers: Record<string, string>): Promise<'saved' | 'none' | 'unknown'> {
  try {
    const { status } = await fetch(`${apiBase()}/saves`, { headers, signal: AbortSignal.timeout(5000) });
    if (status === 200) return 'saved';
    return status === 204 ? 'none' : 'unknown';
  } catch {
    return 'unknown';
  }
}

/**
 * The game this browser played before sign-in: offered to the account, once (accounts spec,
 * "Bringing a game from before sign-in"), saying when it would, or might, replace the account's own game.
 */
async function offerImport(ui: Ui, session: Session): Promise<void> {
  const legacy = legacyGame();
  if (!legacy || declined(session.account)) return;
  // Held from before the waits below, so a deletion in another tab meanwhile isn't undone here.
  const local = localAccountSaves(session.account);
  const headers = authHeaders();
  const accountSave = await checkAccountSave(headers);
  ui.offerNote.hidden = accountSave === 'none';
  if (accountSave === 'unknown') {
    ui.offerNote.textContent = "We couldn't check your account: if a game is saved there, this replaces it.";
  }
  ui.offer.hidden = false;
  const yes = await new Promise<boolean>((choose) => {
    ui.offerYes.addEventListener('click', () => choose(true), { once: true });
    ui.offerNo.addEventListener('click', () => choose(false), { once: true });
    ui.offerYes.focus();
  });
  ui.offer.hidden = true;
  if (!yes) {
    decline(session.account);
    return;
  }
  ui.offerYes.disabled = true;
  const save = await importLegacy(legacy, headers);
  if (save === null) {
    say(ui, "Couldn't bring the old game in just now.", "It is still in this browser: you'll be asked again next time.");
    return;
  }
  if (isSaveGame(save)) await local.save(save);
}
