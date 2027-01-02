import { picturesOf } from '../assets/pictures';
import { keptHeard, writtenChats } from './writtenChats';
import { safeLocalStorage } from '../services/storage';
import { type AnnieRef, chatEditing, saveConversationToAnnie, saveLineToAnnie } from './chatEdits';
import { conditionPicker, giftPicker } from './chatConditions';
import { reportButton } from './report';
import { OFFLINE_CHATS } from './characterAi';
import { sounds } from '../assets/sounds';
import {
  allHold,
  BAND_STAGE_ROOM,
  bandPageEmptied,
  type CharacterId,
  type Content,
  type Conversation,
  DOOR_MS,
  type GameState,
  type Hotspot,
  type Expression,
  type FloorPoint,
  isTownClockPaused,
  memoryGlow,
  isVisitingHotspot,
  type ModelId,
  nameOf,
  orderedStagePerformers,
  pageLikes,
  type Pose,
  placedAt,
  PROTAGONIST_STAGE_ID,
  resolveStagePositions,
  STAGE_SPOT_COORDS,
  stageCoords,
  stageClip,
  statValue,
  isScenery,
  RUN_SCALE,
  WALK_PACE,
  easedMs,
  groundLength,
  NPC_PACE,
} from '../domain';
import { hiddenOnBegin, offlineConversationId } from '../rules';
import { createWebAudio } from '../presentation/audio';
import type { AnimationName, BandPage, Renderer, SceneEntity, SceneView } from '../presentation/renderer';
import { feelingGlow, SCENE_WIDTH } from '../presentation/theme';
import { type CharacterAiStore, type DevStore, type DialogueBackend, type ChatLine, type FeedbackSender, mountUi, openChatEditor, openConversationGraphEditor, type PlayLog, warningList } from '../presentation/ui';
import { animate, ONCE_MS } from './animation';
import { frameShots } from './framing';
import { createMirror } from './mirror';
import { notice } from './notice';
import { calling } from './calls';
import { overhearing } from './chatter';
import { thinking } from './think';
import { patrols } from './patrol';
import { undoable } from './chatUndo';
import { createRewind, rewindButtons } from './rewind';
import type { GameSession } from './session';
import { creeping } from './creep';
import { followers } from './follow';
import { doomScrollSpeed, inboxUnreadCount, onlineDay, studioFilterOf } from './setPieces';
import { soundtrack } from './sound';
import { lineLog } from './spokenLines';
import { stageBand, waitsForShow } from './stage';

export { doomScrollSpeed, inboxUnreadCount, studioFilterOf };

/** Two taps on a touch screen within this long and this near (CSS px) are a double tap, which runs. */
const DOUBLE_TAP = { ms: 300, px: 24 } as const;

/**
 * How a play begins when not as usual (a Play from Annie): with the room's onStart reaction
 * `reaction` whatever its conditions, or in a conversation with the character `talk`; and, for a
 * new game, `opening`: the act's onStart plays first (schema 1.35).
 */
export interface Begin {
  reaction?: number;
  talk?: CharacterId;
  opening?: true;
}

/**
 * The clip a character in `pose` plays instead of standing idle: `sit` itself, and for `play` the
 * stage loop of the instrument they play in the band (none while they are not in it, or for an
 * instrument without one).
 */
function restClip(session: GameSession, character: string, pose: Pose | undefined): AnimationName | undefined {
  return pose === 'play' ? stageClip(session.content, session.state.band, character) : pose;
}

/** The colour of the light round a memory in the dream: how it felt, once the player notices feelings (schema 1.109). */
function glowOf(session: GameSession, h: Hotspot): string | undefined {
  const feeling = h.memoryModel !== undefined ? memoryGlow(session.content, session.state.known, h.memory!) : undefined;
  return feeling && feelingGlow[feeling];
}

/** What the renderer draws for the session's state: its room, the room's hotspots and the player. */
export function sceneView(session: GameSession, beforeBegin = false, begin: Begin = {}): SceneView {
  const { content, state } = session;
  if (state.lookout && content.rooms.map) {
    const mapRoom = content.rooms.map;
    const lookout = state.lookout;
    return {
      room: 'map',
      model: mapRoom.model,
      units: mapRoom.units,
      ...(mapRoom.camera && { camera: mapRoom.camera }),
      ...(mapRoom.lighting && { lighting: mapRoom.lighting }),
      walkable: mapRoom.walkable,
      entities: [
        ...mapRoom.hotspots.map((h): SceneEntity => ({
          hotspot: h.id,
          node: 'entity' in h.target ? h.id : h.target.node,
          visible: true,
          scenery: true,
        })),
        {
          hotspot: 'lookout-baa',
          model: 'character/baa-nksy',
          at: lookout.baa.at,
          visible: lookout.baa.visible,
          faces: lookout.baa.faces,
          pose: lookout.baa.running ? 'run' : 'idle',
        },
        {
          hotspot: 'lookout-cop',
          model: 'character/cop',
          at: lookout.cop.at,
          visible: true,
          faces: lookout.cop.faces,
          pose: lookout.cop.moving ? 'walk' : 'idle',
        },
      ],
      player: {
        model: content.protagonist.model,
        at: lookout.paws.at,
        visible: true,
        carries: [...state.inventory.carried],
        wears: [...(state.worn ?? [])],
      },
      ...(state.bandName !== undefined && { bandName: state.bandName }),
      page: bandPage(session),
      unreadCount: inboxUnreadCount(state),
    };
  }
  const current = content.rooms[state.room];
  if (!current) throw new Error(`room "${state.room}" is not in the content`);
  const onStage =
    state.room === BAND_STAGE_ROOM ? stageCoords(state.band, state.bandPositions) : null;
  return {
    room: state.room,
    model: current.model,
    units: current.units,
    ...(current.camera && { camera: current.camera }),
    ...(current.world === 'online' && { light: 'screen' as const }),
    ...(current.lighting && { lighting: current.lighting }),
    walkable: current.walkable,
    entities: current.hotspots.map((h): SceneEntity => {
      const { target } = h;
      const visible = session.isPresent(h);
      if (!('entity' in target)) return { hotspot: h.id, node: target.node, visible, ...(isScenery(h) && { scenery: true as const }) };
      const model = h.memoryModel ?? (content.characters[target.entity] ?? content.objects[target.entity])?.model;
      if (!model) throw new Error(`entity "${target.entity}" is not in the content`);
      const at =
        onStage && Object.hasOwn(onStage, target.entity)
          ? onStage[target.entity]!
          : placedAt(state, state.room, h.id, target.at);
      const isMemoryCharacter =
        h.memory !== undefined &&
        (h.memoryModel !== undefined
          ? h.memoryModel.startsWith('character/')
          : Object.hasOwn(content.characters, target.entity));
      const glow = glowOf(session, h);
      const memoryPose = isMemoryCharacter ? state.composing?.poses?.[h.memory!] : undefined;
      // The band on a stage stands idle until a show is on (app/stage.ts).
      const pose = waitsForShow(current, h) ? undefined : restClip(session, target.entity, target.pose ?? memoryPose);
      // Moved by a cutscene, it faces the way it walked there, not its `faces`.
      const moved = Object.hasOwn(state.placed, `${state.room}/${h.id}`);
      const faces = target.faces !== undefined && target.faces !== 'camera' && !moved ? target.faces : undefined;
      // A song's candidate in a dream is drawn no bigger than the player, a coach too.
      // On a seat of the scene (schema 1.39), unless a `move` took it from there: seated on it,
      // optionally playing a seated clip (`eat`, `drink`, `chat`, `laugh`, schema 1.56). Visiting
      // characters (including `visit.with` companions) sit via `app/patrol.ts` once present so
      // away visitors never start seated.
      const visiting = isVisitingHotspot(current, h);
      const seat = target.seat !== undefined && !moved && !visiting ? target.seat : undefined;
      const seatedClip = !moved && !visiting ? target.clip : undefined;
      const restPose = seatedClip ?? (seat !== undefined ? (pose ?? ('sit' as const)) : pose);
      // An object on a place of the scene (schema 1.71): a glass on a table, unless a `move` took it.
      const isObject = !Object.hasOwn(content.characters, target.entity);
      const place = isObject && target.place !== undefined && !moved ? target.place : undefined;
      return {
        hotspot: h.id,
        model,
        at,
        visible,
        ...(h.memory !== undefined && { fit: true as const }),
        ...(glow !== undefined && { glow }),
        ...(restPose !== undefined && { pose: restPose }),
        ...(seat !== undefined && { seat }),
        ...(faces && seat === undefined && { faces }),
        ...(place !== undefined && { place }),
        ...(isObject && target.state !== undefined && { state: target.state }),
        ...(!isObject && target.wears !== undefined && { wears: wornBy(content, state, h) }),
      };
    }),
    player: {
      model: content.protagonist.model,
      at: state.at,
      visible: !state.hidden && !(beforeBegin && begin.talk === undefined && hiddenOnBegin(content, state, begin.reaction, begin.opening)),
      carries: [...state.inventory.carried],
      wears: [...(state.worn ?? [])],
    },
    ...(state.bandName !== undefined && { bandName: state.bandName }),
    page: bandPage(session),
    unreadCount: inboxUnreadCount(state),
    ...(state.room === 'timeline' && { doomSpeed: doomScrollSpeed(state) }),
  };
}

/**
 * What the character a hotspot places has on now (its `wears`, schema 1.97): the items whose
 * `when` holds; none for a hotspot that says nothing of it.
 */
export function wornBy(content: Content, state: GameState, hotspot: Hotspot): string[] {
  const { target } = hotspot;
  if (!('entity' in target) || target.wears === undefined) return [];
  return target.wears.filter((worn) => allHold(content, state, worn.when)).map((worn) => worn.item);
}

/** How often a still pointer looks again at what moves on under it (the feed's belt). */
const REPOINT_MS = 120;

/** The feed scene's photo frames: four (art/blender/feed.py). */
export const PAGE_FACES = 4;

/**
 * The band's page as the feed scene shows it (#608): the followers, its posts (the songs written,
 * plus the content's `posts` stat where it has one: a band photo shoot is a post), and the faces of the band, the player's first and then each member's, as many as fit,
 * the player's in the outfit they wear now. Nobody is on it in Act 3 (`bandPageEmptied`).
 */
export function bandPage(session: Pick<GameSession, 'content' | 'state'>): BandPage {
  const { content, state } = session;
  const followers = statValue(content, state, 'followers');
  const modelOf = (id: string): ModelId | undefined => {
    if (id === PROTAGONIST_STAGE_ID) return content.protagonist.model;
    return Object.hasOwn(content.characters, id) ? content.characters[id]!.model : undefined;
  };
  const faces = state.bandPositions
    ? orderedStagePerformers(state.band, state.bandPositions)
        .flatMap((id) => {
          const model = modelOf(id);
          return model ? [model] : [];
        })
        .slice(0, PAGE_FACES)
    : [
        content.protagonist.model,
        ...state.band.flatMap(({ character }): ModelId[] => {
          const model = modelOf(character);
          return model ? [model] : [];
        }),
      ].slice(0, PAGE_FACES);
  const posts = state.songsWritten + statValue(content, state, 'posts');
  return {
    followers,
    posts,
    likes: pageLikes(followers, posts),
    faces: bandPageEmptied(state) ? [] : faces,
    wears: [...(state.worn ?? [])],
  };
}

/**
 * Plays the session in `container`: `renderer` draws it, the DOM UI (presentation/ui) lies over
 * it and the #game mirror follows it. The renderer is told what to draw from the session's
 * events, the clips its characters play included, its canvas's clicks become commands and its
 * pointer the hovered hotspot through `renderer.pick`, and its frames tick the walk and a
 * cutscene's waits. Once the first room is shown, the session begins (the room's cutscene, if it
 * has one), and the promise resolves.
 */
export async function playGame(
  container: HTMLElement,
  session: GameSession,
  renderer: Renderer,
  dialogue: DialogueBackend,
  /** How to begin when not as usual: a Play from Annie of a cutscene or a conversation. */
  begin: Begin = {},
  /** Dev mode's store, where there is a dev mode (app/dev.ts). */
  devStore?: DevStore,
  /** The Character AI store (when set to OFFLINE_CHATS, all chats run deterministically without AI). */
  characterAi?: CharacterAiStore,
  /** Sends the player's feedback from the Settings menu (app/telemetry.ts); none in drafts. */
  feedback?: FeedbackSender,
  /** Playtest log observer & exporter (app/telemetry.ts). */
  playLog?: PlayLog,
  /** The Annie project the game is played from on the dev site, where dev mode's chat editor keeps fixed chats. */
  annie?: AnnieRef,
  /** What the validator warns the story's author of (app/games.ts), which dev mode lists. */
  warnings: readonly string[] = [],
): Promise<void> {
  const mirror = createMirror(container, session);
  // Before the animation's subscription: a character on its rounds stops before it is told to talk.
  /** Whom the player talks or has lines with, once the shots are set up below. */
  let partner: () => string | null = () => null;
  const rounds = patrols(session, renderer, undefined, () => partner());
  // Those who walk along with the player, a few steps behind.
  const along = followers(session, renderer, (hotspot) => rounds.where(hotspot));
  let doomWatched: string | null = null;
  const syncDoomWatch = () => {
    if (!doomWatched) return;
    const walkingToIt = session.state.walk?.then?.hotspot === doomWatched;
    const busy = session.state.cue !== null;
    if (session.state.room !== 'timeline' || (!walkingToIt && !busy)) {
      doomWatched = null;
      renderer.setDoomWatch?.(null);
    }
  };
  session.watchCommands(syncDoomWatch);
  session.locate = (hotspot, run) => {
    const met = along.where(hotspot) ?? rounds.meet(hotspot);
    if (met) return met;
    // The feed's belt never stops: the player walks to where the station will be, not where it is.
    const pace = WALK_PACE * (run ? RUN_SCALE : 1);
    const moving = renderer.movingHotspotAt?.(hotspot, { at: session.state.at, pace }) ?? null;
    if (moving) {
      doomWatched = hotspot;
      renderer.setDoomWatch?.(hotspot);
    }
    return moving;
  };
  session.bystanders = (except) => [...rounds.bystanders(except), ...along.others(except)];
  // Over their rounds, the characters notice the player (#731); with reduced motion, glances only.
  const reducedMotion = container.ownerDocument.defaultView?.matchMedia?.('(prefers-reduced-motion: reduce)');
  const noticing = notice(
    session,
    renderer,
    {
      ...rounds,
      // One creeping up on another is where that has it, on its way.
      where: (hotspot) => creeps.where(hotspot) ?? along.where(hotspot) ?? rounds.where(hotspot),
      activity: (hotspot) => (creeps.where(hotspot) ? { walking: !creeps.held(hotspot), hands: false, idle: false } : along.walking(hotspot) ? { walking: true, hands: false, idle: false } : (rounds.activity?.(hotspot) ?? null)),
    },
    () => reducedMotion?.matches ?? false,
    () => partner(),
  );
  // While the player talks with one of the room's characters, another creeps up behind it.
  const creeps = creeping(session, renderer, {
    where: (hotspot) => along.where(hotspot) ?? rounds.where(hotspot),
    looking: (toward) => noticing.chatting(toward),
    still: () => reducedMotion?.matches ?? false,
  });
  // Left standing about, the cat thinks of what to do next; anything the player does starts the wait over.
  const thoughts = thinking(session, () => mirror.saying());
  // Voices calling now and then from a part of the room.
  const calls = calling(session, () => mirror.saying());
  for (const type of ['pointerdown', 'keydown', 'wheel'] as const) container.addEventListener(type, () => thoughts.input(), { capture: true, passive: true });
  const animation = animate(
    session,
    (who, clip) => {
      renderer.play(who, clip);
      if (who === 'player') mirror.playerAnimation(clip);
    },
    {
      ...(renderer.clipTiming && { timing: (who: string, clip: AnimationName) => renderer.clipTiming!(who, clip) }),
      ...(renderer.reach && { reach: (hotspot: string) => renderer.reach!(hotspot) }),
      ...(renderer.gesture && { gesture: (who: string, clip: AnimationName) => renderer.gesture!(who, clip) }),
      expression: (who: string, expression: Expression) => renderer.setExpression(who, expression),
      talking: (who: string, talking: boolean) => renderer.setTalking?.(who, talking),
    },
  );
  // Characters of the room talking to each other; after the animation, whose `idle` ends a line cut short.
  const chatter = overhearing(session, renderer, rounds, noticing, {
    saying: () => mirror.saying(),
    unheard: (by) => (ui.locked?.() ?? false) || ui.elsewhere(by),
    still: () => reducedMotion?.matches ?? false,
  });
  const shots = frameShots(
    session,
    (hotspot, group) => {
      renderer.setCloseUp(hotspot, group);
      // data-close-up: the hotspot the room is drawn close up on, for tests to wait on.
      container.dataset.closeUp = hotspot ?? '';
    },
    (hotspot, toward) => renderer.face(hotspot, toward),
  );
  partner = shots.with;
  let explicitPlayerHold = false;
  let transientHoldTimer: ReturnType<typeof setTimeout> | undefined;
  const clearTransientHold = () => {
    clearTimeout(transientHoldTimer);
    transientHoldTimer = undefined;
  };
  // What the player picks up shows in their hand once it meets it (the clip's contact, #500), what
  // they use from the start, and both until the clip is done.
  const showTransientHold = (item: string, picked: boolean) => {
    if (explicitPlayerHold) return;
    clearTransientHold();
    const model = session.content.items[item]?.model ?? `object/${item}`;
    const once = animation.once();
    const contactMs = picked ? (once?.contactMs ?? 0) : 0;
    const endMs = Math.max(once?.ms ?? ONCE_MS, contactMs + 1);
    const hide = () => {
      transientHoldTimer = setTimeout(() => {
        transientHoldTimer = undefined;
        if (!explicitPlayerHold) renderer.hold('player', null);
      }, endMs - contactMs);
    };
    if (contactMs <= 0) {
      renderer.hold('player', model);
      hide();
      return;
    }
    transientHoldTimer = setTimeout(() => {
      if (explicitPlayerHold) return;
      renderer.hold('player', model);
      hide();
    }, contactMs);
  };
  // The band's page follows the followers, the songs and who is in the band (#608).
  let page = JSON.stringify(bandPage(session));
  let pageMade = Boolean(session.state.flags['page-made']);
  let unread = inboxUnreadCount(session.state);
  let doom = doomScrollSpeed(session.state);
  const syncStudioFilter = () => {
    const filter = studioFilterOf(session.state);
    if (filter) container.dataset.studioFilter = filter;
    else delete container.dataset.studioFilter;
  };
  let dayMode = Boolean(session.state.flags['bird-day-mode']);
  const syncDayMode = () => {
    const nextDay = onlineDay(session.state);
    if (nextDay) container.dataset.onlineDay = 'true';
    else delete container.dataset.onlineDay;
    if (nextDay !== dayMode) {
      dayMode = nextDay;
      renderer.setDayMode?.(nextDay);
    }
  };
  syncStudioFilter();
  syncDayMode();
  renderer.setDayMode?.(dayMode);
  session.subscribe((event) => {
    if (event.type === 'roomChanged') {
      pageMade = Boolean(session.state.flags['page-made']);
      dayMode = !dayMode;
      syncDayMode();
    } else {
      const nowMade = Boolean(session.state.flags['page-made']);
      if (!pageMade && nowMade && session.state.room === 'feed') {
        renderer.playPageBuild?.();
      }
      pageMade = nowMade;
      syncDayMode();
    }
    const now = bandPage(session);
    const key = JSON.stringify(now);
    if (key !== page) {
      page = key;
      renderer.setPage?.(now);
    }
    const nextUnread = inboxUnreadCount(session.state);
    if (nextUnread !== unread) {
      unread = nextUnread;
      renderer.setUnreadCount?.(nextUnread);
    }
    const nextDoom = doomScrollSpeed(session.state);
    if (nextDoom !== doom) {
      doom = nextDoom;
      renderer.setDoomSpeed?.(nextDoom);
    }
    syncDoomWatch();
    syncStudioFilter();
  });
  session.subscribe((event) => {
    if (event.type === 'zoomed') renderer.setZoom(event.hotspot, event.dolly);
    if (event.type === 'pulledBack') renderer.setPullBack(event.shot, event.ms);
    else if (event.type === 'smoked') renderer.smoke?.(event.hotspots, event.ms);
    else if (event.type === 'expressed') renderer.setExpression(event.who, event.expression);
    else if (event.type === 'gestured') renderer.gesture?.(event.who, event.gesture);
    // The player's performing is the animator's (app/animation.ts), which plays it.
    else if (event.type === 'performed' && event.who !== 'player') renderer.perform?.(event.who, event.perform);
    else if (event.type === 'sat') renderer.sit?.(event.who ?? 'player', event.seat, event.lying);
    else if (event.type === 'stood') renderer.sit?.(event.who ?? 'player', null);
    else if (event.type === 'faced') {
      if (event.toward === 'player') renderer.face(event.who, 'player');
      else renderer.setFacing(event.who, event.toward);
    } else if (event.type === 'held') {
      if (event.who === 'player') {
        clearTransientHold();
        explicitPlayerHold = event.model !== null;
      }
      renderer.hold(event.who, event.model, event.state);
    } else if (event.type === 'roomChanged') {
      clearTransientHold();
      explicitPlayerHold = false;
    } else if (event.type === 'pickedUp' || event.type === 'used') {
      showTransientHold(event.item, event.type === 'pickedUp');
      if (event.type === 'pickedUp') renderer.setCarried(session.state.inventory.carried);
    }
    // What is on the player's back follows the inventory: mending the guitar puts the mended one there.
    else if (event.type === 'itemAdded' || event.type === 'itemRemoved') {
      renderer.setCarried(session.state.inventory.carried);
    }
    // What the player wears: a disguise's `worn_<item>` nodes.
    else if (event.type === 'wore' || event.type === 'tookOff') {
      renderer.setWorn(event.worn);
    }
  // The feed scene's `band-name` banner shows the player's band name (schema 1.50).
    else if (event.type === 'bandNamed') {
      renderer.setBandName?.(event.name);
    }
    // Physical 3D Band Stage: bandmates walk between spots and switch live instrument animations!
    if (session.state.room === BAND_STAGE_ROOM) {
      if (event.type === 'bandPositionChanged') {
        const nextPositions = resolveStagePositions(session.state.band, session.state.bandPositions);
        const moveActor = (id: string) => {
          const toSlot = nextPositions[id];
          if (!toSlot) return;
          const to = STAGE_SPOT_COORDS[toSlot];
          if (id === PROTAGONIST_STAGE_ID) {
            queueMicrotask(() => {
              if (session.state.room === BAND_STAGE_ROOM) session.dispatch({ type: 'walk', to });
            });
            return;
          }
          const fromSlot = lastStagePositions[id];
          const from = fromSlot ? STAGE_SPOT_COORDS[fromSlot] : to;
          const ms = Math.max(320, easedMs(groundLength(from, [to]), NPC_PACE));
          renderer.moveEntity(id, from, to, ms);
          renderer.setFacing(id, 'camera');
        };
        moveActor(event.member);
        if (event.swapped) moveActor(event.swapped);
        lastStagePositions = nextPositions;
      } else if (event.type === 'joinedBand') {
        const clip = stageClip(session.content, session.state.band, event.character);
        renderer.perform?.(event.character, clip ?? null);
        renderer.play(event.character, clip ?? 'idle');
        renderer.setExpression(event.character, 'neutral');
        renderer.gesture?.(event.character, 'nod');
        lastStagePositions = resolveStagePositions(session.state.band, session.state.bandPositions);
      } else if (event.type === 'bandInstrumentRejected') {
        renderer.setExpression(event.character, 'surprised');
        renderer.gesture?.(event.character, 'headshake');
      } else if (event.type === 'leftBand') {
        lastStagePositions = resolveStagePositions(session.state.band, session.state.bandPositions);
      }
    }
    if (event.type === 'roomChanged') {
      lastStagePositions = resolveStagePositions(session.state.band, session.state.bandPositions);
    }
    // What the room's characters have on follows the story (schema 1.97): the key gone from round his neck.
    if (event.type !== 'roomChanged') updateWorn();
  });
  let lastStagePositions = resolveStagePositions(session.state.band, session.state.bandPositions);
  /** What each character with `wears` had on when last told to the renderer, by hotspot. */
  let worn = new Map<string, string>();
  const updateWorn = () => {
    const room = session.content.rooms[session.state.room];
    const now = new Map<string, string>();
    for (const h of room?.hotspots ?? []) {
      if (!('entity' in h.target) || h.target.wears === undefined) continue;
      const items = wornBy(session.content, session.state, h);
      const key = items.join(',');
      now.set(h.id, key);
      if (worn.get(h.id) !== key) renderer.setWornBy?.(h.id, items);
    }
    worn = now;
  };
  session.subscribe((event) => {
    // A room is drawn with what its characters have on then.
    if (event.type === 'roomChanged') worn = new Map();
  });
  // The room's music and ambience, and the effects' sounds; a bundle's ids play from the built-in registry.
  const sound = createWebAudio(container.ownerDocument, sounds);
  soundtrack(session, sound, (music) => {
    // data-music: the music that should play now, for tests to wait on.
    container.dataset.music = music ?? '';
  });
  const left = () => {
    animation.conversationLeft();
    shots.conversationLeft();
  };
  // All real-game chats run deterministically from written conversation trees/chats (OFFLINE_CHATS);
  // unit tests passing no characterAi still exercise mock DialogueBackends.
  session.offline = () => characterAi?.selected() === OFFLINE_CHATS;
  // Dev mode's step back undoes chats too, on the backend as well (app/chatUndo.ts).
  const undo = devStore ? undoable(dialogue) : null;
  const heard = keptHeard(safeLocalStorage(), session.state.weekSeed);
  const baseChats = writtenChats(session, undo?.dialogue ?? dialogue, () => characterAi?.selected() === OFFLINE_CHATS, undefined, heard.asked, undefined, heard.keep);
  // Character chats run deterministically without AI; song composition, week direction, and story
  // narration still use the backend when available.
  const chats = {
    ...baseChats,
    ...(dialogue.compose && { compose: (...args: Parameters<NonNullable<DialogueBackend['compose']>>) => dialogue.compose!(...args) }),
    ...(dialogue.composeMemories && { composeMemories: (...args: Parameters<NonNullable<DialogueBackend['composeMemories']>>) => dialogue.composeMemories!(...args) }),
    ...(dialogue.directWeek && { directWeek: (...args: Parameters<NonNullable<DialogueBackend['directWeek']>>) => dialogue.directWeek!(...args) }),
    ...(dialogue.tellStory && { tellStory: (...args: Parameters<NonNullable<DialogueBackend['tellStory']>>) => dialogue.tellStory!(...args) }),
  };
  // The dev site, playing from Annie: "Edit chat" opens the Graph Conversation Tree Editor for
  // conversation trees (all offline chats and scripted trees), falling back to the line editor for cutscenes/legacy chats.
  const legacyEditChat =
    annie && devStore
      ? chatEditing(
          () => ({ content: session.content, state: session.state, chats: chats.current }),
          annie,
          chats.rewrite,
          (host, options) => openChatEditor(host.ownerDocument, host, options),
        )
      : undefined;
  /** When the room last asked for is drawn. */
  let drawn: Promise<void> = Promise.resolve();
  // Dev mode: go back through what just played, and hold it there (app/rewind.ts), from the list of it.
  const rewind = devStore ? createRewind(session, () => drawn, undo ? {
    asked: undo.chats.asked,
    undo: (asked) => {
      undo.chats.undo(asked);
      chats.forget();
    },
  } : undefined) : null;
  const editChat =
    annie && devStore
      ? async (
          character: string,
          chatLines: readonly ChatLine[],
          host: HTMLElement,
          cutscene = false,
          past?: Parameters<NonNullable<typeof legacyEditChat>>[4],
          conversationId?: string,
        ) => {
          const convId =
            conversationId ?? (!cutscene && session.offline() ? (offlineConversationId(session.content, character) ?? undefined) : undefined);
          const conv = convId && Object.hasOwn(session.content.conversations, convId) ? session.content.conversations[convId] : undefined;
          const isTree = conv && !Object.values(conv.nodes).some((n) => n.type === 'improv');
          if (isTree) {
            const atState = past?.state ?? session.state;
            const chatStep = rewind?.chat() ?? null;
            openConversationGraphEditor(host.ownerDocument, host, {
              title: nameOf(session.content, atState, character),
              content: session.content,
              state: atState,
              conversation: conv,
              playedLines: chatLines.map((l) => l.text),
              playedTranscript: chatLines,
              conditionPicker: conditionPicker(session.content, atState),
              effectPicker: giftPicker(session.content).story,
              name: (by) => (by === 'player' ? session.content.protagonist.name : nameOf(session.content, atState, by)),
              save: async (updated: Conversation) => {
                const problem = await saveConversationToAnnie(annie, updated);
                if (problem === null) {
                  (session.content.conversations as Record<string, Conversation>)[updated.id] = updated;
                }
                return problem;
              },
              saveExternalLine: (was, text) => saveLineToAnnie(annie, was, text),
              ...(rewind && chatStep !== null && { replay: () => void rewind.rechat(chatStep) }),
            });
            return;
          }
          await legacyEditChat?.(character, chatLines, host, cutscene, past);
        }
      : undefined;
  // The dev column logs the lines said and the chats had, each one there to go to and, playing from Annie, to fix.
  const lines = rewind ? lineLog(container.ownerDocument, session, rewind, annie, editChat) : undefined;
  const ui = mountUi(
    container,
    session,
    renderer,
    // One the character ended keeps its close-up until the drawer goes, then the room's view.
    {
      hover: mirror.hover,
      left,
      ended: shots.conversationLeft,
      // The character says its improvised line with its body (#499): a talk loop, its mood, gesture, and attitude.
      turn: (character, turn) => animation.spoke(character, turn.line, turn.mood, turn.gesture, turn.attitude),
      playerSpoke: (character) => creeps.spoke(character),
      // data-picture: the picture the picture view shows, for tests to wait on.
      picture: (file) => {
        container.dataset.picture = file;
      },
      // data-photo: the instant photo showing, for tests to wait on.
      photo: (file) => {
        container.dataset.photo = file;
      },
      ...(lines && { chatOver: lines.chatOver }),
      ...(editChat && {
        editChat: (character: string, lines: readonly ChatLine[], host: HTMLElement, cutscene: boolean, conversationId?: string) =>
          void editChat(character, lines, host, cutscene, undefined, conversationId),
      }),
    },
    chats,
    picturesOf,
    devStore,
    sound,
    undefined,
    feedback,
    playLog,
  );
  await renderer.mount(container);
  if (lines) ui.devSection?.(lines.element, 'Lines');
  if (warnings.length > 0) ui.devSection?.(warningList(container.ownerDocument, warnings), 'Warnings');
  // Dev mode, playing from Annie: the dev column's Report sends a screenshot and what is wrong to Annie.
  if (annie)
    ui.devTool?.(
      reportButton(container.ownerDocument, {
        annie,
        renderer,
        container,
        game: () => ({ content: session.content, state: session.state }),
        chat: () => ui.chatNow?.() ?? null,
        log: playLog,
      }),
    );

  const steps = rewind
    ? rewindButtons(container.ownerDocument, session, rewind, {
        freeze: (frozen) => renderer.freeze?.(frozen),
        keys: () => devStore?.on() ?? false,
      })
    : null;
  if (steps) {
    ui.devTool?.(steps.element);
    renderer.frame(() => steps.frame());
  }

  // Only the latest room drawn takes input: one asked for since replaces it.
  let latest = 0;
  // Into a room through a door (schema 1.40): drawn coming in through it once the room is shown.
  let arriving: { door: string; path: FloorPoint[] } | null = null;
  let lookoutReady = false;
  let lookoutRestoring = false;
  let lookoutCopClip: 'walk' | 'idle' | '' = '';
  let lookoutBaaClip: 'run' | 'idle' | '' = '';
  let lookoutBaaShown = true;
  const show = async (beforeBegin = false) => {
    const showing = ++latest;
    const view = sceneView(session, beforeBegin, begin);
    await renderer.show(view);
    if (showing !== latest) return;
    if (session.state.lookout) {
      const lo = session.state.lookout;
      lookoutReady = true;
      lookoutRestoring = false;
      lookoutCopClip = lo.cop.moving ? 'walk' : 'idle';
      lookoutBaaClip = lo.baa.running ? 'run' : 'idle';
      lookoutBaaShown = lo.baa.visible;
      renderer.turnToward?.('player', lo.paws.faces);
      renderer.turnToward?.('lookout-baa', lo.baa.faces);
      renderer.turnToward?.('lookout-cop', lo.cop.faces);
      renderer.play('lookout-cop', lookoutCopClip);
      renderer.play('lookout-baa', lookoutBaaClip);
      ui.shown();
      mirror.shown();
      return;
    }
    lookoutReady = false;
    lookoutRestoring = false;
    // Sync any hotspot whose presence changed while the room was loading.
    const current = session.content.rooms[session.state.room];
    if (current) {
      const initial = new Map(view.entities.map((e) => [e.hotspot, e.visible]));
      for (const h of current.hotspots) {
        const now = session.isPresent(h);
        if (initial.get(h.id) !== now) renderer.setVisible(h.id, now);
      }
    }
    band.shown();
    if (arriving) renderer.through?.('player', arriving.door, 'in', arriving.path, DOOR_MS);
    arriving = null;
    rounds.shown();
    along.shown();
    noticing.shown();
    ui.shown();
    mirror.shown();
  };
  let last: FloorPoint = session.state.at;
  session.subscribe((event) => {
    if (event.type === 'moved') {
      renderer.setPlayer(event.at, event.at.x < last.x ? 'left' : 'right');
      last = event.at;
    } else if (event.type === 'roomChanged') {
      last = session.state.at;
      arriving = null;
      drawn = show();
    } else if (event.type === 'lookoutStarted') {
      lookoutReady = false;
      lookoutRestoring = false;
      lookoutCopClip = '';
      lookoutBaaClip = '';
      lookoutBaaShown = true;
      drawn = show();
    } else if (event.type === 'lookoutClosed') {
      lookoutReady = false;
      lookoutRestoring = true;
      last = session.state.at;
      arriving = null;
      drawn = show();
    } else if (event.type === 'learned' && session.content.knowledge[event.knowledge]?.aspect === 'feeling') {
      // Taught to notice feelings with the memories already in view: each lights up now.
      for (const h of session.content.rooms[session.state.room]?.hotspots ?? []) {
        const glow = glowOf(session, h);
        if (glow !== undefined) renderer.setGlow(h.id, glow);
      }
    } else if (event.type === 'wentThrough') {
      if (event.who === 'player' && event.way === 'in') arriving = { door: event.door, path: [event.front, session.state.at] };
      else renderer.through?.(event.who, event.door, event.way, event.way === 'in' ? [event.front] : [], DOOR_MS);
    } else if (event.type === 'turned') {
      // Arrived at what he came to deal with, the cat faces it before he picks it up, looks, uses or talks.
      renderer.face('player', event.hotspot);
    } else if (event.type === 'skipped' && event.hurried) {
      // A cutscene's wait skipped: whoever was on their way there is there now.
      renderer.hurry?.();
    } else if (event.type === 'entityMoved') {
      // Where a `move` leaves it, it faces the way it walked, not its `faces`.
      renderer.setFacing(event.hotspot, null);
      // One creeping up on another, or walking along with the player, sets off from where it is, not from its spot.
      const crept = creeps.release(event.hotspot) ?? along.release(event.hotspot);
      const from = crept ?? event.from;
      const ms = crept ? easedMs(groundLength(crept, [...(event.via ?? []), event.to]), NPC_PACE * (event.run ? RUN_SCALE : 1)) : event.ms;
      renderer.moveEntity(event.hotspot, from, event.to, ms, event.via, event.run);
    } else if (event.type === 'hotspotShown' || event.type === 'hotspotHidden') {
      renderer.setVisible(event.hotspot, event.type === 'hotspotShown');
      const hotspot = session.content.rooms[session.state.room]?.hotspots.find((h) => h.id === event.hotspot);
      // A character placed with a door (schema 1.40) comes in and goes out through it as its
      // `presentWhen` changes (not one coming in or out already: the renderer keeps to that).
      const door = hotspot && 'entity' in hotspot.target && hotspot.target.via !== undefined
        ? session.content.rooms[session.state.room]?.hotspots.find((h) => h.id === (hotspot.target as { via: string }).via && h.door)
        : undefined;
      if (hotspot && 'entity' in hotspot.target && door) {
        const at = session.state.placed[`${session.state.room}/${hotspot.id}`] ?? hotspot.target.at;
        if (event.type === 'hotspotShown') renderer.through?.(hotspot.id, door.id, 'in', [door.walkTo, at], DOOR_MS);
        else renderer.through?.(hotspot.id, door.id, 'out', [door.walkTo], DOOR_MS);
      }
      const isMemoryCharacter =
        hotspot?.memory !== undefined &&
        (hotspot.memoryModel !== undefined
          ? hotspot.memoryModel.startsWith('character/')
          : Object.hasOwn(session.content.characters, hotspot.memory));
      if (isMemoryCharacter) {
        const pose =
          event.type === 'hotspotShown' ? restClip(session, hotspot.memory!, session.state.composing?.poses?.[hotspot.memory!]) : undefined;
        renderer.play(event.hotspot, pose ?? 'idle');
      }
    } else if (event.type === 'playerShown' || event.type === 'playerHidden') {
      renderer.setVisible('player', event.type === 'playerShown');
    }
  });

  // The band plays only while a show is on; after the subscriptions above, whose `perform` and moves it goes by.
  const band = stageBand(session, renderer, () => reducedMotion?.matches ?? false);
  session.subscribe((event) => band.event(event));

  const canvas = renderer.canvas();
  /** The hotspot currently hovered under the pointer on the canvas, preferred on ambiguous clicks. */
  let hoveredHotspot: string | null = null;
  session.subscribe((event) => {
    if (event.type === 'roomChanged') hoveredHotspot = null;
  });
  // The canvas is drawn at one scale across and down, and on a phone it can be shorter than the
  // whole 1280 x 800 frame (presentation/layout.ts), so both go by its width.
  const pick = (event: MouseEvent, prefer?: string | null, floor = true) => {
    const box = canvas.getBoundingClientRect();
    const moving = new Set([...rounds.moving(), ...along.moving()]);
    const options =
      moving.size > 0 || prefer || !floor
        ? { ...(moving.size > 0 && { moving }), ...(prefer && { prefer }), ...(!floor && { floor: false }) }
        : undefined;
    return renderer.pick(
      {
        x: ((event.clientX - box.left) * SCENE_WIDTH) / box.width,
        y: ((event.clientY - box.top) * SCENE_WIDTH) / box.width,
      },
      options,
    );
  };
  /** In a conversation, cutscene chat, band-name prompt or a `prompt`, the room takes no canvas clicks. */
  const talking = () =>
    session.state.talking !== undefined ||
    session.state.chat !== undefined ||
    session.state.namingBand !== undefined ||
    session.state.arrangingBand !== undefined ||
    session.state.article !== undefined ||
    session.state.complaintsBoard !== undefined ||
    session.state.lookout !== undefined ||
    session.state.prompting !== undefined;
  /** The last tap on a touch screen that walked or activated, for a double tap to run. */
  let lastTap: { time: number; x: number; y: number } | null = null;
  /** Whether the last pointer down came from a touch: the browser's dblclick after it is not the player's. */
  let touched = false;
  canvas.addEventListener('pointerdown', (event) => {
    touched = event.pointerType === 'touch';
    let run = false;
    if (touched) {
      // A tap while a line is up skips it, as "." does, also in a cutscene, and does nothing else;
      // not one he only overhears, which doesn't keep him from walking on.
      if (mirror.saying() && session.state.saying?.overheard === undefined) {
        lastTap = null;
        session.dispatch({ type: 'skip' });
        return;
      }
      // Two taps close in time and place run there, as a double click does.
      const tap = { time: event.timeStamp, x: event.clientX, y: event.clientY };
      run =
        lastTap !== null &&
        tap.time - lastTap.time <= DOUBLE_TAP.ms &&
        Math.hypot(tap.x - lastTap.x, tap.y - lastTap.y) <= DOUBLE_TAP.px;
      lastTap = run ? null : tap;
    }
    if (talking()) return;
    const picked = pick(event, touched ? null : hoveredHotspot);
    if (picked.kind === 'bandName') {
      if (touched) ui.pointedBandName?.();
      renderer.setHover?.(null);
      session.dispatch({ type: 'openBandName' });
    } else if (picked.kind === 'hotspot') {
      // A touch screen has no hover: the tapped hotspot is named while the cat goes to it.
      if (touched) {
        ui.pointed(picked.hotspot);
        renderer.setHover?.(picked.hotspot);
      }
      session.dispatch({ type: 'activate', hotspot: picked.hotspot, ...(run ? { run } : {}) });
    } else if (picked.kind === 'floor') {
      renderer.setHover?.(null);
      session.dispatch({ type: 'walk', to: picked.at, ...(run ? { run } : {}) });
      if (session.state.walk) renderer.showWalkTarget?.(session.state.walk.target, run);
      ui.walked();
    }
  });
  // A double click runs there: the first click already walks, the double click picks again, running.
  canvas.addEventListener('dblclick', (event) => {
    if (touched || talking()) return;
    const picked = pick(event, hoveredHotspot);
    if (picked.kind === 'bandName') session.dispatch({ type: 'openBandName' });
    else if (picked.kind === 'hotspot') session.dispatch({ type: 'activate', hotspot: picked.hotspot, run: true });
    else if (picked.kind === 'floor') {
      session.dispatch({ type: 'walk', to: picked.at, run: true });
      if (session.state.walk) renderer.showWalkTarget?.(session.state.walk.target, true);
    }
  });
  // "." skips the line up, unless the player is typing.
  canvas.ownerDocument.addEventListener('keydown', (event) => {
    const target = event.target as HTMLElement | null;
    if (event.key !== '.' || event.ctrlKey || event.metaKey || event.altKey) return;
    if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.isContentEditable)) return;
    session.dispatch({ type: 'skip' });
  });
  // The arrow keys walk the cat the way they point on screen, Shift to run, unless the player is
  // typing or something over the room holds the input. Only a key going down or up dispatches,
  // so holding one costs nothing a frame; letting go of them all stops him.
  const ARROWS: Record<string, FloorPoint> = {
    ArrowLeft: { x: -1, y: 0 },
    ArrowRight: { x: 1, y: 0 },
    ArrowUp: { x: 0, y: -1 },
    ArrowDown: { x: 0, y: 1 },
  };
  const held = new Set<string>();
  const steer = (run: boolean) => {
    let x = 0;
    let y = 0;
    for (const key of held) [x, y] = [x + ARROWS[key]!.x, y + ARROWS[key]!.y];
    session.dispatch({ type: 'walkToward', toward: { x, y }, ...(run && (x !== 0 || y !== 0) ? { run } : {}) });
  };
  const typing = (target: EventTarget | null) => {
    const element = target as HTMLElement | null;
    return !!element && (element.tagName === 'INPUT' || element.tagName === 'TEXTAREA' || element.tagName === 'SELECT' || element.isContentEditable);
  };
  canvas.ownerDocument.addEventListener('keydown', (event) => {
    if (!Object.hasOwn(ARROWS, event.key) || event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.defaultPrevented || typing(event.target) || talking() || ui.locked?.()) return;
    event.preventDefault();
    if (event.repeat && held.has(event.key)) return;
    held.add(event.key);
    renderer.setHover?.(null);
    ui.walked();
    steer(event.shiftKey);
  });
  canvas.ownerDocument.addEventListener('keyup', (event) => {
    if (!held.delete(event.key)) return;
    steer(event.shiftKey);
  });
  // Keys let go of while the page is not looked at never come up: nothing is held any more.
  const letGo = () => {
    if (held.size === 0) return;
    held.clear();
    steer(false);
  };
  canvas.ownerDocument.defaultView?.addEventListener('blur', letGo);
  session.subscribe((event) => {
    if (event.type === 'roomChanged') held.clear();
  });
  /** The mouse over the canvas where it last moved, for what scrolls past under it while it is still. */
  let resting: PointerEvent | null = null;
  let restedMs = 0;
  const pointAt = (event: PointerEvent) => {
    const picked = talking() ? ({ kind: 'none' } as const) : pick(event, undefined, false);
    if (picked.kind === 'bandName') {
      hoveredHotspot = null;
      ui.pointedBandName?.();
      renderer.setHover?.(null);
      rounds.hovered(null);
      noticing.hovered(null);
      canvas.style.cursor = 'pointer';
      return;
    }
    hoveredHotspot = picked.kind === 'hotspot' ? picked.hotspot : null;
    ui.pointed(hoveredHotspot);
    renderer.setHover?.(hoveredHotspot);
    // A character on its rounds stops under the pointer, to be clicked.
    rounds.hovered(hoveredHotspot);
    noticing.hovered(hoveredHotspot);
    canvas.style.cursor = hoveredHotspot !== null ? 'pointer' : '';
  };
  // A finger lifting off leaves the canvas: the tapped hotspot stays named.
  canvas.addEventListener('pointermove', (event) => {
    if (event.pointerType === 'touch') return;
    resting = event;
    restedMs = 0;
    pointAt(event);
  });
  canvas.addEventListener('pointerleave', (event) => {
    if (event.pointerType !== 'touch') {
      resting = null;
      hoveredHotspot = null;
      ui.pointed(null);
      renderer.setHover?.(null);
      rounds.hovered(null);
      noticing.hovered(null);
    }
  });
  renderer.frame((dtMs) => {
    // While Baa-nksy's 3D map-view lookout runs, only the lookout tick drives the scene.
    if (session.state.lookout) {
      if (lookoutReady && !ui.paused() && !session.paused) {
        const prev = session.state.lookout;
        session.dispatch({ type: 'tick', dtMs });
        const next = session.state.lookout;
        if (next) {
          renderer.moveEntity('lookout-cop', prev.cop.at, next.cop.at, 0);
          const copClip = next.cop.moving ? 'walk' : 'idle';
          if (copClip !== lookoutCopClip) {
            renderer.play('lookout-cop', copClip);
            lookoutCopClip = copClip;
          }
          if (!next.cop.moving) renderer.turnToward?.('lookout-cop', next.cop.faces);
          if (next.baa.visible) {
            renderer.moveEntity('lookout-baa', prev.baa.at, next.baa.at, 0);
            const baaClip = next.baa.running ? 'run' : 'idle';
            if (baaClip !== lookoutBaaClip) {
              renderer.play('lookout-baa', baaClip);
              lookoutBaaClip = baaClip;
            }
          } else if (lookoutBaaShown) {
            renderer.setVisible('lookout-baa', false);
            lookoutBaaShown = false;
          }
        }
      }
      shots.frame();
      mirror.cue(session.state.cue !== null);
      mirror.motion(renderer.motion?.('player') ?? null);
      mirror.drawn(renderer.drawn?.() ?? null);
      container.classList.toggle('busy', session.state.cue !== null || session.state.hidden);
      return;
    }
    // While a phone held upright is asked to be turned sideways, the game waits.
    if ((session.state.walk || session.state.cue || !isTownClockPaused(session.state)) && !ui.paused() && !session.paused && !lookoutRestoring) {
      const others = session.state.walk && !session.state.cue ? rounds.walkers(session.state.walk.then?.hotspot) : undefined;
      session.dispatch({ type: 'tick', dtMs, ...(others && others.length > 0 ? { others } : {}) });
    }
    if (!ui.paused() && !session.paused) {
      rounds.frame(dtMs);
      along.frame(dtMs);
      creeps.frame(dtMs);
      noticing.frame(dtMs);
      band.frame(dtMs);
      // First, so that neither a thought nor a call comes in between two of its lines.
      chatter.frame(dtMs);
      thoughts.frame(dtMs);
      calls.frame(dtMs);
    }
    // On the feed's belt the hotspots move on under a still pointer: it points at what is there now.
    restedMs += dtMs;
    if (resting && restedMs >= REPOINT_MS && !ui.paused() && !session.paused) {
      restedMs = 0;
      const scrolling = session.content.rooms[session.state.room]?.hotspots.some((h) => renderer.movingHotspotAt?.(h.id));
      if (scrolling) pointAt(resting);
    }
    shots.frame();
    mirror.cue(session.state.cue !== null);
    mirror.motion(renderer.motion?.('player') ?? null);
    mirror.drawn(renderer.drawn?.() ?? null);
    // While a cutscene holds the player's input, the pointer is an hourglass over the whole game.
    container.classList.toggle('busy', session.state.cue !== null || session.state.hidden);
  });

  // Lines said before a room is drawn are dropped, so a cutscene can't start sooner.
  await show(true);
  session.dispatch({ type: 'begin', ...begin });
  mirror.cue(session.state.cue !== null);
}
