import type { Registry } from '../assets/registry';
import '../presentation/fonts';
import '../presentation/style.css';
import type { AnnieRef } from './chatEdits';
import { type CharacterId, fromSave, newGame } from '../domain';
import { BackendDialogue } from '../services/dialogue';
import { authHeaders } from '../services/auth';
import { AiLabApi } from '../services/aiLabApi';
import { accountSaves, type SaveStore, savesFor } from '../services/save';
import { type AnnieLink, connectUrl, readAnnieGame, rememberedAnnieLink, takeAnnieLink, TOKEN_KEY } from './annie';
import { type DraftResult, type DraftStart, readDraft, startState } from './draft';
import { type Game, builtInGame, dialogueGame, gameFromFiles, loadBundle } from './games';
import { fullscreenOnFirstTap } from '../presentation/fullscreen';
import { type Begin, playGame } from './game';
import { createRenderer, preloadRenderer } from './renderers';
import { GameSession } from './session';
import { type Player, signInGate } from './signin';
import { initTitleScreen, refuseGame } from './title';
import { playUpdate } from '../services/appUpdate';
import { offerUpdate } from './update';
import { createCharacterAi } from './characterAi';
import { devStore } from './dev';
import { presetState, presetsOf } from './presets';
import { trackPlay } from './telemetry';
import { Telemetry } from '../services/telemetry';
import type { DialogueBackend } from '../presentation/ui';

/** Who is playing: set by boot once the player has signed in, before anything is offered. */
let player: Player | null = null;
/** What a game's saves, chats and play events are sent with: nothing once the account has left. */
const playerHeaders = () => (player?.held() ? authHeaders() : {});

/** Which model answers the characters: the Settings menu's Character AI choice. */
const characterAi = createCharacterAi(undefined, { api: new AiLabApi({ headers: playerHeaders }) });

function createDialogue(options: { game: string | null; annie?: { project: string; token: string } }): DialogueBackend {
  return characterAi.wrap(new BackendDialogue({ ...options, headers: playerHeaders }), options);
}

const createTelemetry = (game: string) => new Telemetry(game, { headers: playerHeaders });

/** Live 3D dusk title backdrop, disposed before the main game renderer mounts. */
let titleBackdrop: { destroy(): void; registry: Registry } | null = null;
let titleBackdropToken = 0;

function destroyTitleBackdrop(): void {
  titleBackdropToken += 1;
  titleBackdrop?.destroy();
  titleBackdrop = null;
}

function showTitleBackdrop(registry: Registry): void {
  const titleScreen = document.querySelector<HTMLElement>('#title-screen');
  if (!titleScreen || titleScreen.hidden) return;
  if (titleBackdrop?.registry === registry) return;
  destroyTitleBackdrop();
  const token = titleBackdropToken;
  void import('../presentation/three3d/title-backdrop')
    .then(({ mountTitleBackdrop }) => {
      if (token !== titleBackdropToken || titleScreen.hidden) return;
      const mounted = mountTitleBackdrop(titleScreen, registry);
      titleBackdrop = { destroy: mounted.destroy, registry };
    })
    .catch(() => {
      // Clean fallback to the dusk background if the 3D backdrop chunk fails to load.
    });
}

/**
 * The game this page plays: the bundle `?bundle=<manifest path>` names, or with no bundle the
 * game built in. Either is checked before the title screen offers it: broken built-in content
 * fails on page load, and a bundle that fails is refused on the title screen, with no New game.
 */
async function chooseGame(newGameButton: HTMLButtonElement): Promise<Game | null> {
  if (__APP__) return builtInGame();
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

/**
 * How a draft's play begins: with the cutscene or in the conversation its start names; with
 * neither, as a new game does, the act's onStart first (schema 1.35).
 */
function beginOf({ cutscene, talk }: DraftStart): Begin {
  if (cutscene === undefined && talk === undefined) return { opening: true };
  return { ...(cutscene === undefined ? {} : { reaction: cutscene }), ...(talk === undefined ? {} : { talk: talk as CharacterId }) };
}

/** Saves nowhere: a draft played from Annie must never touch the player's real save. */
const NO_SAVES: SaveStore = { load: async () => null, save: async () => {}, clear: async () => {} };

/**
 * Plays `game` from `start`, past the title screen and with no saves (a Play from Annie), or
 * refuses it when the start is not in the game.
 */
async function playFrom(game: Game, start: DraftStart, container: HTMLElement, dialogue: DialogueBackend, annie?: AnnieRef): Promise<void> {
  destroyTitleBackdrop();
  const state = startState(game.content, start);
  if ('problem' in state) return refuseGame(document, [state.problem]);
  document.title = `${game.name} (draft)`;
  document.querySelector<HTMLElement>('#title-screen')?.setAttribute('hidden', '');
  container.hidden = false;
  const session = new GameSession(game.content, state.state, NO_SAVES);
  // Track Annie / draft playtests on dev too so the playtest log is recorded and exportable.
  const tracker = trackPlay(session, createTelemetry(game.id), 'draft');
  await playGame(container, session, await createRenderer(game.registry), dialogue, beginOf(start), devStore(), characterAi, undefined, tracker.log, annie, game.warnings);
}

/** The title screen for `game`: New game, or Continue its save. */
async function offer(game: Game, container: HTMLElement, dialogue: DialogueBackend, annie?: AnnieRef): Promise<void> {
  const { content, registry } = game;
  if (!player) throw new Error('offered a game before sign-in');
  const { session: signedIn, held, left } = player;
  // This browser's copy is the account's own, so a shared browser never shows one player's game to another.
  const store = savesFor(game.id, accountSaves(signedIn.account, { held }));
  preloadRenderer(window);
  showTitleBackdrop(registry);
  await initTitleScreen(document, {
    store,
    game: game.id,
    onLeave: destroyTitleBackdrop,
    start: async (save) => {
      // The account left this browser, or was deleted, since the page loaded: a game started now
      // would keep nothing, so load the title screen afresh.
      if (left()) return location.reload();
      destroyTitleBackdrop();
      container.hidden = false;
      const session = new GameSession(content, save ? fromSave(save, content) : newGame(content), store);
      session.save();
      // What the player does, for finding where players get stuck, and Settings' Send feedback.
      const tracker = trackPlay(session, createTelemetry(game.id), save ? 'continue' : 'new');
      // A new game begins with its act's onStart; a resumed one doesn't play it again.
      await playGame(container, session, await createRenderer(registry), dialogue, save ? {} : { opening: true }, devStore(), characterAi, tracker, tracker.log, annie, game.warnings);
    },
    ...(__DRAFTS__ && { presets: titlePresets(game, container, dialogue, annie) }),
  });
}

/**
 * Dev mode's playtest presets for `game` (scenes spec, "Playtest presets"): each starts a game set
 * up where it says, with no saves, so the player's own game is never touched.
 */
function titlePresets(game: Game, container: HTMLElement, dialogue: DialogueBackend, annie?: AnnieRef) {
  return presetsOf(game.content).map((preset) => {
    const result = presetState(game.content, preset);
    return {
      name: preset.name,
      about: preset.about,
      ...('problem' in result && { problem: result.problem }),
      start: async () => {
        if ('problem' in result) return;
        destroyTitleBackdrop();
        container.hidden = false;
        document.title = `${game.name} (preset)`;
        const session = new GameSession(game.content, result.state, NO_SAVES);
        const tracker = trackPlay(session, createTelemetry(game.id), 'preset');
        await playGame(container, session, await createRenderer(game.registry), dialogue, result.begin, devStore(), characterAi, tracker, tracker.log, annie, game.warnings);
      },
    };
  });
}

/**
 * A Play from Annie (#draft= in the fragment): the draft is checked like any bundle and played
 * straight away from where it says; a draft that fails is refused on the title screen with its
 * problems, as a bundle is.
 */
async function playDraft(read: DraftResult, container: HTMLElement): Promise<void> {
  destroyTitleBackdrop();
  if ('problems' in read) return refuseGame(document, read.problems);
  const loaded = await gameFromFiles(read.draft.files, { withSheets: false }, new URL(location.href));
  if ('problems' in loaded) return refuseGame(document, loaded.problems);
  const targetGame = dialogueGame(loaded.game);
  const builtInSheets =
    targetGame === null && loaded.game.content.sheets === undefined ? builtInGame().content.sheets : undefined;
  const game =
    builtInSheets !== undefined
      ? { ...loaded.game, content: { ...loaded.game.content, sheets: builtInSheets } }
      : loaded.game;
  await playFrom(game, read.draft.start, container, createDialogue({ game: targetGame }));
}

/**
 * The dev site playing a game straight from Annie (#annie=): read with the token this browser
 * was connected with, checked like any bundle, then played from the link's start or offered on
 * the title screen. With no token, or one Annie no longer takes, the title screen links to
 * Annie's page that connects this browser.
 */
async function playFromAnnie(
  link: AnnieLink | { problem: string },
  container: HTMLElement,
  newGameButton: HTMLButtonElement,
): Promise<void> {
  newGameButton.disabled = true;
  const refuse = (problems: string[], action?: { text: string; href: string }) => {
    newGameButton.hidden = true;
    refuseGame(document, problems, action);
  };
  if ('problem' in link) return refuse([link.problem]);
  const token = safeStorage()?.getItem(TOKEN_KEY) ?? null;
  const connect = { text: 'Connect this browser to Annie', href: connectUrl(link.project, link.start) };
  if (token === null) return refuse(['this browser is not connected to Annie yet'], connect);
  const read = await readAnnieGame(link.project, token);
  if ('problems' in read) return refuse(read.problems, read.reconnect ? connect : undefined);
  const loaded = await gameFromFiles(read.files, { withSheets: true }, new URL(location.href));
  if ('problems' in loaded) return refuse(loaded.problems);
  const dialogue = createDialogue({ game: dialogueGame(loaded.game), annie: { project: link.project, token } });
  if (link.start) {
    newGameButton.hidden = true;
    return playFrom(loaded.game, link.start, container, dialogue, { project: link.project, token });
  }
  newGameButton.disabled = false;
  document.title = `${loaded.game.name} (from Annie)`;
  showLiveFromAnnie();
  await offer(loaded.game, container, dialogue, { project: link.project, token });
}

/** A note on the title screen that this is the game as it stands in Annie now. */
function showLiveFromAnnie(): void {
  const title = document.querySelector('#title-screen');
  if (!title || title.querySelector('.title-live')) return;
  const note = document.createElement('p');
  note.className = 'title-live';
  note.textContent = 'Live from Annie';
  title.append(note);
}

function safeStorage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

async function boot(container: HTMLElement, newGameButton: HTMLButtonElement): Promise<void> {
  const searchParams = new URLSearchParams(location.search);
  // ?model=<id>: one of the built-in game's models on its own, for the snapshot job (model-view.ts).
  const model = __APP__ ? null : searchParams.get('model');
  if (model) {
    newGameButton.hidden = true;
    // Its own chunk, with the engine: the title screen loads no Three.js (renderers.ts).
    const { viewModel } = await import('../presentation/three3d/model-view');
    return viewModel(container, builtInGame().registry, model);
  }
  // An Annie link's token leaves the address before anything else, sign-in's trip to Google included.
  const annieFromHash = __APP__ ? null : takeAnnieLink(window, safeStorage());
  // Skip mounting the title backdrop on direct-play links (?room=, ?ai-lab, #draft=, or #annie= with start).
  const aiLabRequested = __DRAFTS__ && searchParams.has('ai-lab');
  const skipsTitle =
    aiLabRequested ||
    (!__APP__ &&
      (searchParams.has('room') ||
        (__DRAFTS__ && new URLSearchParams(location.hash.replace(/^#/, '')).has('draft')) ||
        (annieFromHash !== null && !('problem' in annieFromHash) && annieFromHash.start !== null)));
  if (!skipsTitle && (__APP__ || !searchParams.has('bundle'))) {
    showTitleBackdrop(builtInGame().registry);
  }
  // The Play app offers Play's newer version, if there is one (Punland Dev isn't on Play).
  if (__APP__ && !__DRAFTS__) {
    void playUpdate().then((update) => update && offerUpdate(document, update));
  }
  // Nothing is played before sign-in (accounts spec).
  player = await signInGate(document);
  if (!player) {
    newGameButton.hidden = true;
    return;
  }
  if (aiLabRequested) {
    destroyTitleBackdrop();
    newGameButton.hidden = true;
    document.querySelector<HTMLElement>('#title-screen')?.setAttribute('hidden', '');
    container.hidden = false;
    container.classList.add('ai-lab-host');
    document.title = 'AI Lab — Tune Story';
    const { mountAiLab } = await import('./aiLab');
    mountAiLab(container, builtInGame().content);
    return;
  }
  // Read again: signing in puts the address from before it back.
  const annie = __APP__ ? null : (takeAnnieLink(window, safeStorage()) ?? rememberedAnnieLink(__DEV_SITE__, location.search, safeStorage()));
  if (annie) return playFromAnnie(annie, container, newGameButton);
  const draft = !__APP__ && __DRAFTS__ ? await readDraft(location.hash) : null;
  if (draft) {
    newGameButton.hidden = true;
    return playDraft(draft, container);
  }
  const game = await chooseGame(newGameButton);
  if (!game) return;
  await offer(game, container, createDialogue({ game: dialogueGame(game) }));
}

const container = document.querySelector<HTMLElement>('#game');
const newGameButton = document.querySelector<HTMLButtonElement>('#new-game');
if (!container || !newGameButton) throw new Error('#game container or New game missing');
// On a phone the browser's bars take much of a screen held sideways: the first tap (New game,
// Continue, or the room) puts the game full screen. The native Android app runs immersive already.
if (!__APP__) fullscreenOnFirstTap(document);
void boot(container, newGameButton);
