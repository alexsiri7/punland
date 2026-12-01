import '../presentation/fonts';
import '../presentation/style.css';
import { type CharacterId, fromSave, newGame } from '../domain';
import { BackendDialogue } from '../services/dialogue';
import { BackendSaveStore, LocalSaveStore, type SaveStore, savesFor } from '../services/save';
import { type DraftStart, readDraft, startState } from './draft';
import { type Game, builtInGame, dialogueGame, gameFromFiles, loadBundle } from './games';
import { type Begin, playGame } from './game';
import { createRenderer } from './renderers';
import { GameSession } from './session';
import { initTitleScreen, refuseGame } from './title';

/**
 * The game this page plays: the bundle `?bundle=<manifest path>` names, or with no bundle the
 * game built in. Either is checked before the title screen offers it: broken built-in content
 * fails on page load, and a bundle that fails is refused on the title screen, with no New game.
 */
async function chooseGame(newGameButton: HTMLButtonElement): Promise<Game | null> {
  const bundle = new URLSearchParams(location.search).get('bundle');
  if (bundle === null) return builtInGame();
  newGameButton.disabled = true;
  const manifestUrl = URL.parse(bundle, location.href);
  const loaded = manifestUrl
    ? await loadBundle(manifestUrl, new URL(location.href))
    : { problems: [`${bundle}: is not a valid address`] };
  if ('problems' in loaded) {
    newGameButton.hidden = true;
    refuseGame(document, loaded.problems);
    return null;
  }
  newGameButton.disabled = false;
  document.title = loaded.game.name;
  const heading = document.querySelector('#game-title');
  if (heading) heading.textContent = loaded.game.name;
  return loaded.game;
}

/** How a draft's play begins: with the cutscene or in the conversation its start names. */
function beginOf({ cutscene, talk }: DraftStart): Begin {
  return { ...(cutscene === undefined ? {} : { reaction: cutscene }), ...(talk === undefined ? {} : { talk: talk as CharacterId }) };
}

/** Saves nowhere: a draft played from Annie must never touch the player's real save. */
const NO_SAVES: SaveStore = { load: async () => null, save: async () => {}, clear: async () => {} };

/**
 * A Play from Annie (#draft= in the fragment): the draft is checked like any bundle and played
 * straight away from where it says, past the title screen and with no saves; a draft that fails
 * is refused on the title screen with its problems, as a bundle is. False when there is no draft.
 */
async function playDraft(container: HTMLElement, newGameButton: HTMLButtonElement): Promise<boolean> {
  const read = await readDraft(location.hash);
  if (read === null) return false;
  newGameButton.hidden = true;
  const refuse = (problems: string[]) => refuseGame(document, problems);
  if ('problems' in read) return (refuse(read.problems), true);
  const loaded = await gameFromFiles(read.draft.files, new URL(location.href));
  if ('problems' in loaded) return (refuse(loaded.problems), true);
  const { game } = loaded;
  const start = startState(game.content, read.draft.start);
  if ('problem' in start) return (refuse([start.problem]), true);
  document.title = `${game.name} (draft)`;
  document.querySelector<HTMLElement>('#title-screen')?.setAttribute('hidden', '');
  container.hidden = false;
  const session = new GameSession(game.content, start.state, NO_SAVES);
  await playGame(
    container,
    session,
    await createRenderer(game.registry),
    new BackendDialogue({ game: dialogueGame(game) }),
    beginOf(read.draft.start),
  );
  return true;
}

async function boot(container: HTMLElement, newGameButton: HTMLButtonElement): Promise<void> {
  if (await playDraft(container, newGameButton)) return;
  const game = await chooseGame(newGameButton);
  if (!game) return;
  const { content, registry } = game;
  const store = savesFor(game.id, new BackendSaveStore(new LocalSaveStore()));
  await initTitleScreen(document, {
    store,
    game: game.id,
    start: async (save) => {
      container.hidden = false;
      const session = new GameSession(content, save ? fromSave(save, content) : newGame(content), store);
      session.save();
      await playGame(container, session, await createRenderer(registry), new BackendDialogue({ game: dialogueGame(game) }));
    },
  });
}

const container = document.querySelector<HTMLElement>('#game');
const newGameButton = document.querySelector<HTMLButtonElement>('#new-game');
if (!container || !newGameButton) throw new Error('#game container or New game missing');
void boot(container, newGameButton);
