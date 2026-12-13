import { isSaveFor, type SaveGame } from '../domain';
import type { SaveStore } from '../services/save';

export interface TitleScreenDeps {
  store: SaveStore;
  /** The game being played, by id: Continue resumes only its saves. */
  game: string;
  /** Starts the game; `save` is set when continuing one. */
  start: (save?: SaveGame) => void;
  /** Called the instant the player leaves the title screen (New game or Continue), before the game mounts. */
  onLeave?: () => void;
  /**
   * Dev mode's playtest presets (scenes spec, "Playtest presets"), offered under a Presets button
   * on the dev site and in local builds only: each starts its game, or says why this game can't.
   */
  presets?: readonly TitlePreset[];
}

export interface TitlePreset {
  name: string;
  about: string;
  /** Why this game can't start it; it is offered greyed out with the reason. */
  problem?: string;
  start: () => void;
}

/**
 * Wires the DOM title screen, once the player is signed in (./signin.ts): New game always, Continue only when a saved game of this game
 * exists, in this browser or behind the backend. A save from another game is not continued,
 * and the title screen says so.
 */
export async function initTitleScreen(root: ParentNode, deps: TitleScreenDeps): Promise<void> {
  const titleScreen = root.querySelector<HTMLElement>('#title-screen');
  const newGame = root.querySelector<HTMLButtonElement>('#new-game');
  const cont = root.querySelector<HTMLButtonElement>('#continue');
  const problem = root.querySelector<HTMLElement>('#title-problem');
  if (!titleScreen || !newGame || !cont || !problem) throw new Error('title screen markup missing');

  const hideTitle = () => {
    titleScreen.hidden = true;
  };

  newGame.addEventListener('click', async () => {
    deps.onLeave?.();
    await deps.store.clear();
    hideTitle();
    deps.start();
  });

  // Continue resumes the save that made it visible: a second read that failed would start a
  // new game, and its first autosave would overwrite the backend's copy.
  // New game shows once the player is signed in and a game is offered (index.html hides it).
  newGame.hidden = false;
  const saved = await deps.store.load();
  const save = saved && isSaveFor(saved, deps.game) ? saved : null;
  cont.hidden = save === null;
  if (saved && !save) {
    // There is one save slot, which New game clears.
    tell(problem, `The saved game is for another game (${saved.gameId}), so it can't be continued here. A new game replaces it.`);
  }

  cont.addEventListener('click', () => {
    deps.onLeave?.();
    hideTitle();
    deps.start(save ?? undefined);
  });

  if (deps.presets && deps.presets.length > 0) {
    showPresets(root, newGame, deps.presets, () => {
      deps.onLeave?.();
      hideTitle();
    });
  }
}

/**
 * A Presets button after New game, and the list it opens: each preset a button that starts it,
 * with a line on what it sets up; one this game can't start is disabled, saying why.
 */
function showPresets(root: ParentNode, after: HTMLElement, presets: readonly TitlePreset[], leave: () => void): void {
  const doc = after.ownerDocument;
  root.querySelector('#presets')?.remove();
  root.querySelector('#preset-list')?.remove();
  const toggle = doc.createElement('button');
  toggle.type = 'button';
  toggle.id = 'presets';
  toggle.textContent = 'Presets (dev)';
  toggle.setAttribute('aria-expanded', 'false');
  toggle.setAttribute('aria-controls', 'preset-list');
  after.after(toggle);
  const list = doc.createElement('ul');
  list.id = 'preset-list';
  list.className = 'title-presets';
  list.setAttribute('aria-label', 'Playtest presets');
  list.hidden = true;
  for (const preset of presets) {
    const entry = doc.createElement('li');
    const button = doc.createElement('button');
    button.type = 'button';
    button.textContent = preset.name;
    const about = doc.createElement('p');
    about.textContent = preset.problem ? `Can't start: ${preset.problem}` : preset.about;
    button.disabled = preset.problem !== undefined;
    button.addEventListener('click', () => {
      leave();
      preset.start();
    });
    entry.append(button, about);
    list.append(entry);
  }
  toggle.closest('nav')?.after(list);
  toggle.addEventListener('click', () => {
    list.hidden = !list.hidden;
    toggle.setAttribute('aria-expanded', String(!list.hidden));
    // Room for the list: the tagline steps aside while it is open.
    toggle.closest('.title-screen')?.classList.toggle('presets-open', !list.hidden);
  });
}

/** Says on the title screen why the game can't be played, listing its problems. */
export function refuseGame(root: ParentNode, problems: readonly string[], action?: { text: string; href: string }): void {
  const problem = root.querySelector<HTMLElement>('#title-problem');
  if (!problem) throw new Error('title screen markup missing');
  tell(problem, "This game can't be played:", problems);
  if (action) {
    const link = problem.ownerDocument.createElement('a');
    link.href = action.href;
    link.textContent = action.text;
    link.className = 'title-action';
    problem.append(link);
  }
}

/** Bundle text is untrusted, so it only ever goes in as text. */
function tell(problem: HTMLElement, lead: string, list: readonly string[] = []): void {
  const paragraph = problem.ownerDocument.createElement('p');
  paragraph.textContent = lead;
  const items = list.map((text) => {
    const item = problem.ownerDocument.createElement('li');
    item.textContent = text;
    return item;
  });
  const ul = problem.ownerDocument.createElement('ul');
  ul.append(...items);
  problem.replaceChildren(paragraph, ...(items.length > 0 ? [ul] : []));
  problem.hidden = false;
}
