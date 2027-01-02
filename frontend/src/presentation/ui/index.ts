import {
  COP_EYE_BLINK_MS,
  type DialogueTurn,
  DOOR_MS,
  formatBandSub,
  type HintTarget,
  hintTargetOf,
  type Hotspot,
  hotspotName,
  isScenery,
  type ModelId,
  type Room,
  type Speaker,
  statValue,
  withBandName,
} from '../../domain';
import type { SoundPlayer } from '../audio';
import type { Renderer } from '../renderer';
import type { Session } from '../session';
import { SCENE_HEIGHT, SCENE_WIDTH, UI_BAR_HEIGHT } from '../theme';
import { createArticleView } from './article';
import { createBandLineupView } from './bandLineup';
import { createBandNamePrompt } from './bandName';
import { type Callouts, createCallouts } from './callout';
import { createComplaintsBoardView } from './complaintsBoard';
import { createLookoutView } from './lookout';
import { createCreditsView } from './credits';
import { createDevTools, type DevStore, type PlayLog } from './dev';
import type { CharacterAiStore } from './characterAi';
import { type ChatLine, createDialoguePanel, type DialogueBackend } from './dialogue';
import { createFade } from './fade';
import { createCaption } from './caption';
import { createSkipButton } from './skip';
import { createFullscreenToggle } from './fullscreen';
import { createHangoutView } from './hangout';
import { createHotspotLayer } from './hotspots';
import { createItemInspector } from './inspector';
import { createInventoryBar, type InventoryBar } from './inventory';
import { createMuteToggle } from './mute';
import { createFeedbackView, type FeedbackSender } from './feedback';
import { createOverlay } from './overlay';
import { createBoardView } from './board';
import { createPromptView } from './prompt';
import { createStringsView } from './strings';
import { createPictureView } from './picture';
import { createInstantPrint } from './instant';
import { createPostView } from './post';
import { createProgress, type Progress } from './progress';
import { createHotspotReveal } from './reveal';
import { createScrollHints } from './scrollHints';
import { createSongSheet } from './song';
import { createSpeech } from './speech';
import { createTurnPrompt } from './turn';
import { createUiBar } from './uiBar';
import { createWeekResultsView } from './weekResults';
import { createWorldSwitcher, type WorldSwitcher } from './worlds';

export { type ChatLine, type DialogueBackend, offerEcho } from './dialogue';
export { type ChangedRule, type ChatEditTarget, type EditorPickers, type MoreEdits, type Picked, type StoryRuleList, type StoryRules, type EditableLine, type EditableOption, type EditedLine, type EditedOption, type OptionChanges, type OptionWhen, type Picker, keptAsIs, openChatEditor } from './chatEditor';
export { openConversationGraphEditor, type ConversationGraphEditorOptions } from './conversationGraphEditor';
export { buildConversationGraph, serializeConversationForAnnie } from './conversationGraph';
export { createLineLog, type LineLog, type LoggedChat, type LoggedLine } from './lineLog';
export { composeShot, openReport } from './report';
export { warningList } from './dev';
export type { DevStore, DialogueTurnLog, EyeHintLog, PlayLog, ThoughtLog } from './dev';
export type { CharacterAiOption, CharacterAiStore } from './characterAi';
export type { FeedbackOutcome, FeedbackSender } from './feedback';

export interface Ui {
  /** The renderer has drawn the session's room and takes input there: lay the room's controls over it. */
  shown(): void;
  /** The player clicked the room's floor: nothing is hovered any more. */
  walked(): void;
  /** The chat in the drawer now, whom with and its lines so far; null with none up (a dev-site report, app/report.ts). */
  chatNow?(): { character: string; lines: readonly ChatLine[] } | null;
  /** The pointer is over a hotspot the renderer picked on its canvas, or over none; on a touch screen, the hotspot tapped. */
  pointed(hotspot: string | null): void;
  /** The pointer is over the feed's `[BAND NAME]` banner on the canvas. */
  pointedBandName?(): void;
  /** Whether the game waits for the player now: a phone held upright, asked to be turned sideways. */
  paused(): boolean;
  /** Whether something over the room holds the player's input: a conversation, a picture, a chart, the inspector, a prompt or the credits. */
  locked?(): boolean;
  /** Whether a line the speaker says now shows elsewhere than over their head, if at all: in the chat's drawer, or an online post. */
  elsewhere(by: Speaker): boolean;
  /** Adds a control to dev mode's column beside the game (ui/dev.ts `addTool`); none where there is no dev mode. */
  devTool?(tool: HTMLElement): void;
  /** Adds a part to dev mode's column, in a tab of that name; none where there is no dev mode. */
  devSection?(section: HTMLElement, name: string): void;
}

/**
 * All of the game's text and controls, as DOM over the canvas (docs/ARCHITECTURE.md, section 5):
 * the UI bar, the career stats, the act's goals and the news of them, the inventory (a bag that opens a panel), the view
 * faded by a `fade`, the speech line, the dialogue panel, which talks to `dialogue`, and the picture view of `picturesOf`, each following the session itself, and
 * the room's controls (its hotspot buttons and the world switcher) while the room is drawn, and
 * a full-screen button where the browser can put the page full screen. A new
 * part is created here and appended to the overlay's root. The overlay lines up with the
 * renderer's canvas. A phone held upright is asked to be turned sideways, over the whole
 * `container`. The name of the hotspot under the pointer goes to `on.hover`, and the player leaving a
 * conversation (Leave or Escape) to `on.left`, the drawer of one the character ended going to `on.ended`.
 */
export function mountUi(
  container: HTMLElement,
  session: Session,
  renderer: Pick<
    Renderer,
    | 'picksHotspots'
    | 'canvas'
    | 'onResize'
    | 'hotspotBounds'
    | 'bandNameBounds'
    | 'anchor'
    | 'frame'
    | 'panned'
    | 'panRoom'
    | 'thumbnail'
    | 'inspect'
    | 'photo'
    | 'groupPhoto'
  >,
  on: {
    hover(name: string): void;
    left(): void;
    ended?(): void;
    picture?(file: string): void;
    /** The instant photo showing (its picture's path, or 'snap' for a `snap` effect's), '' once it is put away. */
    photo?(file: string): void;
    turn?(character: string, turn: DialogueTurn): void;
    /** The player spoke to `character` during a chat (not the opening greeting). */
    playerSpoke?(character: string): void;
    /** The dev site's "Edit chat" in the drawer (app/chatEdits.ts), given where to put the editor; none, no such button. */
    editChat?(character: string, lines: readonly ChatLine[], host: HTMLElement, cutscene: boolean, conversationId?: string): void;
    /** On the dev site: a chat left the drawer, given where to put the editor should it be edited later. */
    chatOver?(character: string, lines: readonly ChatLine[], host: HTMLElement, cutscene: boolean, conversationId?: string): void;
  },
  dialogue: DialogueBackend,
  /** The pictures of a scene's node (assets/pictures.ts), which a `zoom` on its hotspot opens. */
  picturesOf: (scene: ModelId, node: string) => readonly string[] = () => [],
  /** Dev mode's store, on the dev site and in local builds; none elsewhere, where there is no dev mode. */
  devStore?: DevStore,
  /** The game's sound, for the mute button, audio settings, UI clicks and voice blips; none, no controls. */
  sound?: Pick<SoundPlayer, 'muted' | 'setMuted' | 'volume' | 'setVolume' | 'voicesEnabled' | 'setVoicesEnabled' | 'blip'> &
    Partial<Pick<SoundPlayer, 'play'>>,
  /** Which model answers the characters, chosen in the Settings menu; none, no Character AI choice there. */
  characterAi?: CharacterAiStore,
  /** Sends the player's feedback (Settings, Send feedback); none, no Feedback section. */
  feedback?: FeedbackSender,
  /** Playtest log observer & exporter (app/telemetry.ts): tracks Eye hints, thoughts, and dev turns. */
  playLog?: PlayLog,
): Ui {
  const doc = container.ownerDocument;
  const uiClick = () => sound?.play?.('sfx/ui-click', 0.45);
  const overlay = createOverlay(container);
  const bar = createUiBar(doc, session, on);
  const thumbnail = renderer.thumbnail ? (model: ModelId, size: number) => renderer.thumbnail!(model, size) : undefined;
  const inspector = createItemInspector(doc, session, renderer, { click: uiClick });
  const instant = createInstantPrint(doc, session, { click: uiClick, ...(on.photo && { photo: on.photo }) }, renderer);
  const inventory = createInventoryBar(
    doc,
    session,
    {
      hover: (id) => bar.hoverItem(id),
      click: uiClick,
      // An instant photo is looked at as the print; anything else turns on the 3D inspector.
      inspect: (id) =>
        session.content.items[id]?.photo ? instant.show(id, inventory.bag) : inspector.show(id, inventory.bag),
    },
    thumbnail,
  );
  const progress = createProgress(doc, session);
  const post = createPostView(doc, session, renderer, picturesOf);
  const hangout = createHangoutView(doc, session, renderer, { click: uiClick });
  /** The chat drawer, made after the speech line, which asks whether it is up. */
  let drawer: HTMLElement | null = null;
  // Every line said while the chat drawer is up shows in it, not over the speakers.
  const elsewhere = (by: Speaker) => (drawer !== null && !drawer.hidden) || post.takes(by) || hangout.takes(by);
  const speech = createSpeech(
    doc,
    session,
    renderer,
    () => ({
      over: [progress.goals, ...overlay.root.querySelectorAll('.worlds')],
      strip: bar.element,
    }),
    sound,
    elsewhere,
  );
  const dev = devStore ? createDevTools(doc, session, devStore, playLog) : null;
  const { editChat, chatOver, ...events } = on;
  const conversation = createDialoguePanel(
    doc,
    session,
    dialogue,
    {
      ...events,
      turn: (character, turn, alreadySpoke, playerSaid) => {
        dev?.turn(character, turn);
        const fired = Array.isArray(turn.fired) ? turn.fired : turn.fired ? [turn.fired] : undefined;
        playLog?.recordTurn({
          character,
          ...(playerSaid && { player: playerSaid }),
          line: turn.line,
          options: turn.options.map((o) => o.text),
          questions: (session.openQuestions?.() ?? []).map((q) => q.id),
          ...(turn.debug?.offered && { offered: turn.debug.offered }),
          ...(fired && { fired }),
          ended: turn.ended,
          ...(turn.reason && { reason: turn.reason }),
          ...(turn.source && { source: turn.source.model }),
        });
        if (!alreadySpoke) on.turn?.(character, turn);
      },
      spoke: (character, preview) => {
        on.turn?.(character, {
          line: preview.line,
          options: [],
          ended: false,
          ...(preview.mood !== undefined && { mood: preview.mood }),
          ...(preview.gesture !== undefined && { gesture: preview.gesture }),
          ...(preview.attitude !== undefined && { attitude: preview.attitude }),
          ...(preview.attitude_changed && { attitude_changed: true }),
        });
      },
      playerSpoke: (character) => on.playerSpoke?.(character),
      hold: () => progress.hold(),
      ...(chatOver && {
        chatOver: (character: string, lines: readonly ChatLine[], cutscene: boolean, conversationId?: string) =>
          chatOver(character, lines, overlay.root, cutscene, conversationId),
      }),
      ...(editChat && {
        editChat: (character: string, lines: readonly ChatLine[], cutscene: boolean, conversationId?: string) =>
          editChat(character, lines, overlay.root, cutscene, conversationId),
        // Always, on the dev site playing from Annie (Alex 2026-12-21), with dev mode on or off.
        canEditChat: () => true,
      }),
    },
    sound,
  );
  drawer = conversation.element;
  const fullscreen = createFullscreenToggle(doc);
  const report = feedback && sound ? createFeedbackView(doc, feedback) : null;
  const mute = sound ? createMuteToggle(doc, sound, characterAi, report ?? undefined) : null;
  let activeHint: HintTarget | null = null;
  let eyeHintDepth = 0;
  let hintFromEye = false;
  let copBlinkTimer: ReturnType<typeof setTimeout> | undefined;
  let lastTalking = session.state.talking;

  const syncControlBlink = () => {
    inventory.map?.classList.toggle('hint-blink', activeHint?.kind === 'map');
    inventory.bag.classList.toggle('hint-blink', activeHint?.kind === 'bag');
    for (const btn of overlay.root.querySelectorAll<HTMLElement>('.worlds button')) {
      btn.classList.toggle('hint-blink', activeHint?.kind === 'world' && btn.dataset.world === activeHint.id);
    }
  };

  const clearHintBlink = () => {
    activeHint = null;
    reveal.blinkHotspot(null);
    scrollHints.blink(null);
    syncControlBlink();
  };

  const applyHintTarget = (target: HintTarget | null) => {
    clearHintBlink();
    activeHint = target;
    if (target?.kind === 'hotspot') reveal.blinkHotspot(target.id);
    syncControlBlink();
  };

  const cancelCopBlink = () => {
    clearTimeout(copBlinkTimer);
    copBlinkTimer = undefined;
  };

  const reveal = createHotspotReveal(doc, session, renderer, () => {
    cancelCopBlink();
    hintFromEye = true;
    const events = session.dispatch({ type: 'think', n: eyeHintDepth });
    hintFromEye = false;
    eyeHintDepth += 1;
    const target = hintTargetOf(session.content, session.state) ?? null;
    applyHintTarget(target);
    const thoughtEvent = events.find((e) => e.type === 'said' && e.thought);
    playLog?.recordEyeHint({
      room: session.state.room,
      ...(target && { targetKind: target.kind }),
      ...(target && 'id' in target && { targetId: target.id }),
      ...(thoughtEvent && thoughtEvent.type === 'said' && { text: thoughtEvent.line }),
      goals: (session.openGoals?.() ?? []).map((g) => g.id),
    });
  });
  const scrollHints = createScrollHints(doc, session, renderer);
  inventory.map?.addEventListener('click', () => {
    if (activeHint?.kind === 'map') clearHintBlink();
  });
  inventory.bag.addEventListener('click', () => {
    if (activeHint?.kind === 'bag') clearHintBlink();
  });
  const picture = createPictureView(doc, session, picturesOf, on);
  const board = createBoardView(doc, session);
  const article = createArticleView(doc, session, { click: uiClick });
  const complaintsBoard = createComplaintsBoardView(doc, session, { click: uiClick });
  const lookout = createLookoutView(doc, session, { click: uiClick });
  const prompt = createPromptView(doc, session);
  const strings = createStringsView(doc, session, undefined, dialogue);
  const weekResults = createWeekResultsView(doc, session, dialogue);
  const bandName = createBandNamePrompt(doc, session);
  const bandLineup = createBandLineupView(doc, session, renderer, { click: uiClick });
  const credits = createCreditsView(doc, session);
  const song = createSongSheet(doc, session, dialogue);
  const callouts = createCallouts(doc, () => overlay.root);
  const skip = createSkipButton(doc, session, () => !conversation.element.hidden);
  // A cutscene starts and ends between frames as well as on the session's events.
  renderer.frame(() => {
    skip.update();
    conversation.update();
    lookout.update();
  });
  overlay.root.append(
    progress.goals,
    progress.news,
    bar.element,
    progress.stats,
    song.element,
    inventory.element,
    reveal.element,
    reveal.beacon,
    scrollHints.element,
    // Under the speech line and the conversation panel, which cover it on a phone.
    fullscreen.element,
    ...(mute ? [mute.element, mute.settings] : []),
    reveal.button,
    bandLineup.element,
    createFade(doc, session),
    // Over the fade, under the lines said.
    createCaption(doc, session, () => post.labels()),
    post.element,
    // An instant photo coming out of the camera: under the lines said, which show over it.
    instant.element,
    speech.element,
    conversation.element,
    callouts.element,
    // Over the drawer and the lines said, under the views that take every click while open.
    skip.element,
    // Over everything else: while it is open, nothing behind it takes a click.
    picture.element,
    board.element,
    article.element,
    complaintsBoard.element,
    lookout.element,
    prompt.element,
    strings.element,
    weekResults.element,
    bandName.element,
    hangout.element,
    ...(report ? [report.element] : []),
    inspector.element,
    credits.element,
    ...(dev ? [dev.element] : []),
  );
  if (dev) {
    // Dev mode's column lies beside the game, in the page, not over the scene: one per page.
    container.parentElement?.querySelector(':scope > .dev-column')?.remove();
    container.after(dev.column);
  }
  followNews(session, progress, inventory, reveal.button, callouts, overlay.root);
  // Over the whole game, not only the canvas, which is a thin band on a phone held upright.
  const turn = createTurnPrompt(doc);
  container.append(turn.element);
  /** The shown room's controls; none from a room change until the new room is shown. */
  let controls: RoomControls | null = null;
  /** The hotspot the pointer is over on the canvas, while the renderer picks hotspots. */
  let pointedAt: string | null = null;
  const checkCopTalkEnded = () => {
    const prevTalking = lastTalking;
    lastTalking = session.state.talking;
    if (
      prevTalking === 'cop' &&
      session.state.talking === undefined &&
      session.state.room === 'coach-station' &&
      !session.state.inventory.pickedUp.includes('map') &&
      (session.state.act === 'star' || session.state.act === 'crows')
    ) {
      cancelCopBlink();
      copBlinkTimer = setTimeout(() => {
        copBlinkTimer = undefined;
        if (
          session.state.room === 'coach-station' &&
          !session.state.inventory.pickedUp.includes('map') &&
          !isLocked()
        ) {
          reveal.blinkEye(true);
        }
      }, COP_EYE_BLINK_MS);
    }
  };

  session.subscribe((event) => {
    checkCopTalkEnded();

    if (event.type === 'roomChanged') {
      controls?.destroy();
      controls = null;
      pointedAt = null;
      cancelCopBlink();
      reveal.blinkEye(false);
      clearHintBlink();
      eyeHintDepth = 0;
      return;
    }

    if (event.type === 'said' && event.thought && !hintFromEye) {
      // Automatic idle hint: blink the Eye button AND blink the hinted target.
      reveal.blinkEye(true);
      const target = hintTargetOf(session.content, session.state) ?? null;
      applyHintTarget(target);
      playLog?.recordThought({
        room: session.state.room,
        ...(target && { targetKind: target.kind }),
        ...(target && 'id' in target && { targetId: target.id }),
        text: event.line,
      });
      return;
    }

    if (
      event.type === 'pickedUp' ||
      event.type === 'itemAdded' ||
      event.type === 'goalReached' ||
      event.type === 'conversationStarted' ||
      event.type === 'chatStarted'
    ) {
      cancelCopBlink();
      reveal.blinkEye(false);
      clearHintBlink();
      eyeHintDepth = 0;
    }
  });
  // In a conversation, or a cutscene's chat, the room's buttons, the inventory and the worlds
  // can't be reached, by pointer or keyboard: only the conversation panel and Leave are played.
  // Nor while the picture view, a ranking's chart, a prompt, the string board, the 3D item inspector, or the finale credits overlay is open.
  const isLocked = () =>
    session.state.talking !== undefined ||
    session.state.chat !== undefined ||
    picture.open() ||
    instant.open() ||
    board.open() ||
    article.open() ||
    complaintsBoard.open() ||
    lookout.open() ||
    prompt.open() ||
    strings.open() ||
    weekResults.open() ||
    bandName.open() ||
    bandLineup.open() ||
    hangout.open() ||
    (report?.isOpen() ?? false) ||
    inspector.open() ||
    credits.open();
  renderer.frame(() => {
    checkCopTalkEnded();
    const naming = bandName.open();
    const locked = isLocked();
    overlay.root.classList.toggle('in-lookout', lookout.open());
    conversation.element.toggleAttribute('inert', naming);
    inventory.element.toggleAttribute('inert', locked);
    bandLineup.element.toggleAttribute('inert', locked);
    if (locked) inventory.close();
    controls?.lock(locked);
    reveal.lock(locked);
    reveal.frame();
    scrollHints.lock(locked);
    scrollHints.blink(reveal.offscreenHintSide());
    scrollHints.frame();
    syncControlBlink();
    dev?.frame();
  });

  return {
    ...(dev && { devTool: (tool: HTMLElement) => dev.addTool(tool), devSection: (section: HTMLElement, name: string) => dev.addSection(section, name) }),
    shown() {
      const current = session.state.lookout
        ? (session.content.rooms.map ?? session.content.rooms[session.state.room])
        : session.content.rooms[session.state.room];
      if (!current) throw new Error(`room "${session.state.room}" is not in the content`);
      overlay.follow(renderer);
      speech.shown();
      bar.show(current);
      if (session.state.lookout) {
        controls?.destroy();
        controls = null;
        return;
      }
      controls = createRoomControls(doc, session, renderer, current, inventory.element, {
        hover: (h) => bar.hover(h),
        hoverBandName: () => bar.hoverBandName(),
        click: uiClick,
      });
    },
    walked() {
      pointedAt = null;
      bar.hover(null);
    },
    pointed(hotspot) {
      if (!controls || hotspot === pointedAt) return;
      pointedAt = hotspot;
      const current = session.content.rooms[session.state.room];
      bar.hover(current?.hotspots.find((h) => h.id === hotspot) ?? null);
    },
    pointedBandName() {
      if (!controls || pointedAt === '__band_name__') return;
      pointedAt = '__band_name__';
      bar.hoverBandName();
    },
    paused: () => turn.showing(),
    locked: isLocked,
    elsewhere,
    chatNow: () => conversation.chat(),
  };
}

/**
 * Something new for the player, shown where they look (progress spec, "News in the goals panel"
 * and "Calling out something new"): an item that goes into the bag is a ticked "Got: <item>" under
 * the goals and the bag glows; a place that comes onto the map (a hotspot of a room an item's use
 * goes to, such as the Map, that wasn't there before) is "New on the map: <place>", the bag glows
 * and the item that opens it is marked new. An `announce` calls out its button, once the command's
 * events are all in (a world it names is unlocked by then, and its button made again).
 */
function followNews(
  session: Session,
  progress: Pick<Progress, 'note' | 'goals'>,
  inventory: Pick<InventoryBar, 'flash' | 'bag'>,
  revealButton: HTMLElement,
  callouts: Callouts,
  root: HTMLElement,
): void {
  const { content } = session;
  const itemName = (id: string) => content.items[id]?.name ?? id;
  /** The rooms an item's use goes to (the Map), with the item. */
  const maps = Object.entries(content.items).flatMap(([item, def]) =>
    (def.onUse ?? []).flatMap((reaction) =>
      reaction.effects.flatMap((effect) => ('goTo' in effect && content.rooms[effect.goTo] ? [{ item, room: content.rooms[effect.goTo]! }] : [])),
    ),
  );
  const onMaps = () =>
    new Set(maps.flatMap(({ room }) => room.hotspots.filter((h) => h.presentWhen && session.isPresent(h)).map((h) => h.id)));
  let marked = onMaps();
  let pending = false;
  const after = () => {
    pending = false;
    const now = onMaps();
    for (const { item, room } of maps) {
      for (const h of room.hotspots) {
        if (!now.has(h.id) || marked.has(h.id)) continue;
        progress.note(`New on the map: ${h.name}`);
        inventory.flash(session.state.inventory.carried.includes(item) ? item : undefined);
      }
    }
    marked = now;
  };
  session.subscribe((event) => {
    if (event.type === 'pickedUp' || event.type === 'itemAdded') progress.note(`Got: ${itemName(event.item)}`);
    if (event.type === 'announced') {
      const { text, at } = event;
      setTimeout(() => {
        const button =
          at === 'bag'
            ? inventory.bag
            : at === 'goals'
              ? progress.goals.querySelector<HTMLElement>('.goals-toggle')
              : at === 'reveal'
                ? revealButton
                : ([...root.querySelectorAll<HTMLElement>('.worlds button')].find((b) => b.dataset.world === at) ?? null);
        if (button) callouts.show(button, text);
      });
    }
    if (!pending) {
      pending = true;
      queueMicrotask(after);
    }
  });
}

interface RoomControls {
  /** Whether the controls can't be reached (`inert`), as in a conversation. */
  lock(locked: boolean): void;
  /** Takes the controls away and stops following the session. */
  destroy(): void;
}

/**
 * The controls of a room the renderer has drawn: a button for each hotspot in it, at its bounds,
 * and the world switcher. In the order a keyboard reaches them: the hotspots, then `inventory`,
 * then the worlds. A hotspot that comes into the room or leaves it gets or loses its button, and
 * the switcher is made again when a world unlocks. A hotspot's button follows it while a `move`
 * takes it somewhere or its character walks its rounds, and every button follows the room while the camera pans after the player. The hotspot under the pointer or focus goes to `on.hover`.
 */
function createRoomControls(
  doc: Document,
  session: Session,
  renderer: Pick<Renderer, 'hotspotBounds' | 'bandNameBounds' | 'picksHotspots' | 'frame' | 'panned'>,
  room: Room,
  inventory: HTMLElement,
  on: { hover(h: Hotspot | null): void; hoverBandName?(): void; click?(): void },
): RoomControls {
  const hotspots = createHotspotLayer(
    doc,
    room.hotspots.filter((h) => session.isPresent(h) && !isScenery(h)),
    (h) => renderer.hotspotBounds(h.id),
    renderer.picksHotspots,
    {
      hover: (h) => on.hover(h),
      activate: (h, run) => session.dispatch({ type: 'activate', hotspot: h.id, ...(run ? { run } : {}) }),
    },
    (h) => hotspotName(session.content, session.state, h),
  );
  // Accessible button over the feed's `[BAND NAME]` sign when present in the scene (schema 1.50).
  const bannerHeight = SCENE_HEIGHT + UI_BAR_HEIGHT;
  let bannerButton: HTMLButtonElement | null = null;
  const syncBannerLabel = () => {
    if (!bannerButton) return;
    const current = session.state.bandName;
    bannerButton.setAttribute('aria-label', current ? `Rename band: ${current}` : 'Name band');
    bannerButton.dataset.bannerText = withBandName('{band}', current);
    bannerButton.dataset.bannerSub = formatBandSub(
      statValue(session.content, session.state, 'followers'),
      session.state.songsWritten,
    );
  };
  const placeBanner = () => {
    const rect = renderer.bandNameBounds?.() ?? null;
    if (!rect) {
      bannerButton?.remove();
      bannerButton = null;
      return;
    }
    if (!bannerButton) {
      bannerButton = doc.createElement('button');
      bannerButton.type = 'button';
      bannerButton.dataset.bandBanner = 'true';
      bannerButton.addEventListener('pointerenter', () => on.hoverBandName?.());
      bannerButton.addEventListener('focus', () => on.hoverBandName?.());
      bannerButton.addEventListener('pointerleave', () => on.hover(null));
      bannerButton.addEventListener('blur', () => on.hover(null));
      bannerButton.addEventListener('click', () => {
        on.click?.();
        session.dispatch({ type: 'openBandName' });
      });
      hotspots.element.append(bannerButton);
      syncBannerLabel();
    }
    bannerButton.style.left = `${(100 * rect.x) / SCENE_WIDTH}%`;
    bannerButton.style.top = `${(100 * rect.y) / bannerHeight}%`;
    bannerButton.style.width = `${(100 * rect.width) / SCENE_WIDTH}%`;
    bannerButton.style.height = `${(100 * rect.height) / bannerHeight}%`;
  };
  placeBanner();
  inventory.before(hotspots.element);
  let switcher: WorldSwitcher | null = null;
  const showWorlds = () => {
    switcher?.destroy();
    switcher = createWorldSwitcher(doc, session.content.worlds, room.world, (w) => session.isUnlocked(w), {
      enter: (w) => {
        on.click?.();
        session.dispatch({ type: 'enterWorld', world: w.id });
      },
    });
    inventory.after(switcher.element);
    markNews();
  };
  /** Flashes what is new in the online world, and the doors and worlds that lead to it (rules `news`). */
  let marking = false;
  const markNews = () => {
    const now = session.news?.();
    hotspots.mark(new Set(now?.hotspots ?? []));
    switcher?.mark(new Set(now?.worlds ?? []));
    // The Phone button (the world's map, in the inventory bar) flashes for news elsewhere online.
    inventory.querySelector('.inventory-map')?.toggleAttribute('data-new', now?.phone === true);
  };
  showWorlds();

  /** The hotspots a `move` is taking somewhere, and how much longer it takes, in ms. */
  const moving = new Map<string, number>();
  /** Newly shown hotspots waiting for their bounds to be known and settled on the next frame. */
  const settling = new Map<string, number>();
  /** The hotspots of characters on their rounds, serving tables or coming and going, which may be anywhere any frame. */
  const rounds = room.hotspots.filter((h) => 'entity' in h.target && (h.target.patrol || h.target.visit || h.target.serves)).map((h) => h.id);
  /** Re-place all buttons once the room has drawn its first frame or finished an entering cutscene / talk. */
  let placeAfterEnter = true;
  let wasInCue = session.state.cue !== null;
  let wasTalking = session.state.talking !== undefined || session.state.chat !== undefined;
  // A move a frame's tick starts counts that frame here, not in the renderer: one more frame catches up.
  const unframe = renderer.frame((dtMs) => {
    const inCue = session.state.cue !== null;
    const inTalk = session.state.talking !== undefined || session.state.chat !== undefined;
    if ((wasInCue && !inCue) || (wasTalking && !inTalk)) placeAfterEnter = true;
    wasInCue = inCue;
    wasTalking = inTalk;
    // A camera following the player, cutting back, or a room finishing entry moves every button with the room.
    if (renderer.panned() || placeAfterEnter) {
      placeAfterEnter = false;
      hotspots.placeAll();
      placeBanner();
    } else {
      if (hotspots.hasPending()) hotspots.placePending();
      for (const hotspot of rounds) hotspots.place(hotspot);
    }
    for (const [hotspot, left] of settling) {
      if (hotspots.place(hotspot)) {
        if (left <= 1) settling.delete(hotspot);
        else settling.set(hotspot, left - 1);
      }
    }
    for (const [hotspot, left] of moving) {
      hotspots.place(hotspot);
      if (left <= 0) moving.delete(hotspot);
      else moving.set(hotspot, left - dtMs);
    }
  });
  const unsubscribe = session.subscribe((event) => {
    // Once per batch of events: a command's events come together. The buttons are named again
    // then too: a name heard, or a hotspot's `names` that now hold (a fact found out, schema 1.68).
    if (!marking) {
      marking = true;
      queueMicrotask(() => {
        marking = false;
        markNews();
        hotspots.relabel();
      });
    }
    if (event.type === 'entityMoved') {
      moving.set(event.hotspot, event.ms);
    } else if (event.type === 'hotspotShown') {
      const shown = room.hotspots.find((h) => h.id === event.hotspot);
      if (shown && !isScenery(shown)) {
        const placed = hotspots.add(shown);
        // Place again once its model/node bounds are known and on the next frame.
        settling.set(event.hotspot, placed ? 1 : 2);
        if ('entity' in shown.target && shown.target.via !== undefined) {
          moving.set(event.hotspot, Math.max(moving.get(event.hotspot) ?? 0, DOOR_MS + 4000));
        }
      }
    } else if (event.type === 'hotspotHidden') {
      settling.delete(event.hotspot);
      moving.delete(event.hotspot);
      hotspots.remove(event.hotspot);
    } else if (event.type === 'songPicked') {
      hotspots.press(event.hotspot, event.picked);
    } else if (event.type === 'worldUnlocked') {
      showWorlds();
    } else if (event.type === 'bandNamed' || event.type === 'statChanged' || event.type === 'songComposed') {
      syncBannerLabel();
    }
  });
  return {
    lock(locked) {
      hotspots.element.toggleAttribute('inert', locked);
      switcher?.element.toggleAttribute('inert', locked);
    },
    destroy() {
      unsubscribe();
      unframe();
      hotspots.destroy();
      switcher?.destroy();
    },
  };
}
