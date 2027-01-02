import {
  type Act,
  type AgoTarget,
  SOUND_KINDS,
  type SoundId,
  type SoundKind,
  type ActId,
  ANNOUNCE_BUTTONS,
  type AnnounceTarget,
  type Brief,
  type Character,
  CHAT_GIFTS,
  type ChatGift,
  type ChatStage,
  type ChatTopic,
  type CharacterId,
  type CharacterPersonality,
  CHOICE_TOKEN,
  type ChoiceOption,
  type ComposeSpot,
  type ComputedStatAmount,
  type Condition,
  type Content,
  type Conversation,
  type ConversationId,
  DEAL_JUDGES,
  PRONOUNS,
  type Deal,
  type DealChoose,
  type DealGives,
  type DealJudge,
  type DealReveal,
  type DialogueNode,
  type Effect,
  EXPRESSIONS,
  FEELINGS,
  LISTENERS,
  SONG_ASPECTS,
  type ImprovFallback,
  type Outcome,
  type Expression,
  type Facing,
  type Entity,
  type Fade,
  FADE_COLOURS,
  ACT_FILTERS,
  type ActFilter,
  type FadeColour,
  FADES,
  type FlagValue,
  type FloorPoint,
  type FloorUnits,
  formatTownTime,
  GOAL_ICONS,
  type Goal,
  type GoalIcon,
  type GoalId,
  type HeldProp,
  HIGHEST_TIES,
  type HighestTie,
  type HintAfter,
  type HintStep,
  type Hotspot,
  type HotspotId,
  type HotspotTarget,
  type Interaction,
  type Instrument,
  type InstrumentId,
  isSeatedClip,
  type Item,
  type ItemId,
  insidePolygon,
  type Knowledge,
  type KnowledgeCommon,
  type KnowledgeId,
  REFER_NAME,
  type Spread,
  MEMORIES_PER_SONG,
  type Memory,
  isSimplePolygon,
  type ObjectId,
  type Patrol,
  type PatrolClip,
  type PatrolEntry,
  type PatrolPoint,
  type PatrolPool,
  type PatrolStop,
  parseTownTime,
  type PlaceId,
  type PropState,
  type PropStateChange,
  type QueueConfig,
  type RoomCall,
  type RoomChatter,
  type RoomCreep,
  type RoomFollow,
  type RoomProp,
  type SeatId,
  type Serves,
  type ServicePoint,
  type ServiceTable,
  serviceTablePlace,
  type StopCounterpart,
  type Visit,
  PATROL_CLIPS,
  PERFORMANCES,
  GESTURES,
  INTERACT_CLIPS,
  type InteractClip,
  MOODS,
  type Mood,
  type Gesture,
  type Performance,
  PLAY_MODES,
  type PlayMode,
  type PromptOption,
  type Plays,
  type Preset,
  type Says,
  type SheetParts,
  type Watch,
  POSES,
  type Question,
  type QuestionId,
  type Ranking,
  type RankingEntry,
  type RankingId,
  type Reaction,
  type Room,
  type RoomCamera,
  type RoomId,
  type Routine,
  type RoutineSlot,
  SEATED_CLIPS,
  type SeatedClip,
  SKILL_MAX,
  SKILL_MIN,
  STAGE_CLIPS,
  type ScoreRow,
  type Stat,
  type StatId,
  type StatNotice,
  type StatOffset,
  type Trigger,
  TOWN_MAX_MINUTE,
  TOWN_MINUTES_PER_DAY,
  VERBS,
  DEFAULT_SCORE_BANDS,
  type DirectorNewsTemplates,
  type RecruitableMusician,
  type ScoreBands,
  WEEK_UNITS,
  type WeekDayConfig,
  type WeekDaySleep,
  type WeekDayEve,
  type WeekDirectorConfig,
  type WeekGate,
  type WeeksConfig,
  type WeekUnit,
  withMemories,
  withRoutineVisitors,
  errandPatrol,
  type World,
  type WorldId,
  whereaboutsNamed,
  statsNamed,
  lineupsNamed,
  SOCKET_SHAPES,
  CABLE_COLOURS,
  type CableColour,
  LIGHTINGS,
  type Lighting,
  socketsNamed,
  type SocketShape,
  type StringPin,
  eachCarryingStop,
  placeFills,
} from "../domain";
import { couldBothHold } from "./overlap";
import { PROTAGONIST } from "./protagonist";
import { readSheet, SHEET_FILE, sheetParts } from "./sheets";

/**
 * Content checked as it loads (architecture spec, "Validated content"): the shapes of
 * worlds.json, items.json, characters.json, objects.json, stats.json, acts.json,
 * rooms/<room>.json and the files a game may leave out, and that they hold together.
 * `{protagonist}` in a line or a hint reads as the protagonist's name.
 */

/** A problem in a content file: the file by its path under src/, and the field's JSON path in it. */
export interface ContentIssue {
  file: string;
  /** E.g. `hotspots[2].interactions[0].effects[0].goTo`; empty for the file as a whole. */
  field: string;
  message: string;
}

/** Each `{where:<id>}` in the strings of `value` must name a character of the game (#733). */
function checkWhereabouts(
  issues: ContentIssue[],
  file: string,
  field: string,
  value: unknown,
  characters: ReadonlySet<string>,
): void {
  if (typeof value === "string") {
    for (const id of whereaboutsNamed(value)) {
      if (!characters.has(id))
        issues.push({
          file,
          field,
          message: `{where:${id}} names no character of the game`,
        });
    }
  } else if (Array.isArray(value)) {
    value.forEach((v, i) =>
      checkWhereabouts(issues, file, `${field}[${i}]`, v, characters),
    );
  } else if (isObject(value)) {
    for (const [k, v] of Object.entries(value))
      checkWhereabouts(
        issues,
        file,
        field ? `${field}.${k}` : k,
        v,
        characters,
      );
  }
}

/** Each `{stat:<id>}` in the strings of `value` must name a stat of the game. */
function checkStatTexts(issues: ContentIssue[], file: string, field: string, value: unknown, stats: ReadonlySet<string>): void {
  if (typeof value === "string") {
    for (const id of statsNamed(value))
      if (!stats.has(id)) issues.push({ file, field, message: `{stat:${id}} names no stat of the game` });
  } else if (Array.isArray(value)) {
    value.forEach((v, i) => checkStatTexts(issues, file, `${field}[${i}]`, v, stats));
  } else if (isObject(value)) {
    for (const [k, v] of Object.entries(value)) checkStatTexts(issues, file, field ? `${field}.${k}` : k, v, stats);
  }
}

/** The ids of every socket on a patch bay (`look: "cables"`, schema 1.78) in `value`. */
function collectSockets(value: unknown, into: Set<string>): void {
  if (Array.isArray(value)) value.forEach((v) => collectSockets(v, into));
  else if (isObject(value)) {
    if (value.look === "cables" && Array.isArray(value.connect)) {
      for (const pin of value.connect)
        if (isObject(pin) && typeof pin.id === "string" && pin.socket !== undefined)
          into.add(pin.id);
    }
    for (const v of Object.values(value)) collectSockets(v, into);
  }
}

/** Each `{socket:<id>}` in the strings of `value` must name a patch bay's socket (schema 1.78). */
function checkSockets(
  issues: ContentIssue[],
  file: string,
  field: string,
  value: unknown,
  sockets: ReadonlySet<string>,
): void {
  if (typeof value === "string") {
    for (const id of socketsNamed(value)) {
      if (!sockets.has(id))
        issues.push({
          file,
          field,
          message: `{socket:${id}} names no socket of a cables board`,
        });
    }
  } else if (Array.isArray(value)) {
    value.forEach((v, i) =>
      checkSockets(issues, file, `${field}[${i}]`, v, sockets),
    );
  } else if (isObject(value)) {
    for (const [k, v] of Object.entries(value))
      checkSockets(issues, file, field ? `${field}.${k}` : k, v, sockets);
  }
}

/** Notes in `into` the first place a `talk` effect in `value` names each character, by character id. */
function collectTalks(file: string, field: string, value: unknown, into: Map<string, string>): void {
  if (Array.isArray(value)) value.forEach((v, i) => collectTalks(file, `${field}[${i}]`, v, into));
  else if (isObject(value)) {
    if (isString(value.talk) && !into.has(value.talk)) into.set(value.talk, `${file} ${field}`);
    for (const [k, v] of Object.entries(value)) collectTalks(file, field ? `${field}.${k}` : k, v, into);
  }
}

/**
 * Where each character is talked to, by character id: by a `talk` in the files, or by one the
 * engine makes, for a conversation's improv node (rules/apply.ts) or a routine visitor
 * (domain/visitors.ts), whose hotspots are in `visited`, the rooms with their visitors.
 */
function talkedTo(
  files: ContentFiles,
  conversations: Readonly<Record<string, Conversation>>,
  visited: Readonly<Record<string, Room>>,
): Map<string, string> {
  const talks = new Map<string, string>();
  for (const [path, value] of Object.entries(files)) collectTalks(path, "", value, talks);
  for (const [id, { character, nodes }] of Object.entries(conversations)) {
    if (!talks.has(character) && Object.values(nodes).some((node) => node.type === "improv"))
      talks.set(character, `content/conversations/${id}.json`);
  }
  for (const [id, { hotspots }] of Object.entries(visited)) collectTalks(ROUTINES_FILE, `(visiting ${id})`, hotspots, talks);
  return talks;
}

/** Each `{lineup:<id>}` in the strings of `value` must name a ranking of the game. */
function checkLineups(
  issues: ContentIssue[],
  file: string,
  field: string,
  value: unknown,
  rankings: ReadonlySet<string>,
): void {
  if (typeof value === "string") {
    for (const id of lineupsNamed(value)) {
      if (!rankings.has(id))
        issues.push({
          file,
          field,
          message: `{lineup:${id}} names no ranking of the game`,
        });
    }
  } else if (Array.isArray(value)) {
    value.forEach((v, i) =>
      checkLineups(issues, file, `${field}[${i}]`, v, rankings),
    );
  } else if (isObject(value)) {
    for (const [k, v] of Object.entries(value))
      checkLineups(issues, file, field ? `${field}.${k}` : k, v, rankings);
  }
}

/** Content files by their path under src/ (and the character sheets at `characters/<id>.json`), parsed. Others are ignored. */
export type ContentFiles = Readonly<Record<string, unknown>>;

export type ContentResult =
  | { content: Content; issues: []; warnings: ContentIssue[] }
  | { content: null; issues: ContentIssue[]; warnings: ContentIssue[] };

const WORLDS_FILE = "content/worlds.json";
const ITEMS_FILE = "content/items.json";
const CHARACTERS_FILE = "content/characters.json";
const OBJECTS_FILE = "content/objects.json";
const STATS_FILE = "content/stats.json";
const ACTS_FILE = "content/acts.json";
/** The player's questions and the knowledge that answers them (docs/CONVERSATIONS.md); a game may have none. */
const KNOWLEDGE_FILE = "content/knowledge.json";
/** The instruments band members can play; a game may have none. */
const INSTRUMENTS_FILE = "content/instruments.json";
/** The rankings (progress spec, "Rankings"); a game may have none. */
const RANKINGS_FILE = "content/rankings.json";
/** What happens by itself (progress spec, "Watches"); a game may have none. */
const WATCHES_FILE = "content/watches.json";
/** Game-wide facts told to every character in dialogue (dialogue spec, "The game in words"); a game may have none. */
const SAYS_FILE = "content/says.json";
/** Weekly cycle and week director (progress spec, "Weeks", "The week director", schema 1.49); a game may have none. */
const WEEKS_FILE = "content/weeks.json";
/** Daily NPC routines across rooms (scenes spec, "Town clock and daily routines", schema 1.61); a game may have none. */
const ROUTINES_FILE = "content/routines.json";
/** The characters' written chats, for Character AI "Offline" (schema 1.94); a game may have none. */
const CHATS_FILE = "content/chats.json";
/** Dev mode's playtest presets (scenes spec, "Playtest presets", schema 1.99); a game may have none. */
const PRESETS_FILE = "content/presets.json";
/** A room's id is its file name. */
const ROOM_FILE = /^content\/rooms\/([^/]+)\.json$/;
/** So is a conversation's. */
const CONVERSATION_FILE = /^content\/conversations\/([^/]+)\.json$/;

export interface ReadOptions {
  /**
   * The files are to carry the character sheets, as a bundle's do, so each character a `talk` names
   * must have one. A `#draft=` link leaves them out.
   */
  withSheets?: boolean;
}

export function validateContent(files: ContentFiles, options?: ReadOptions): ContentIssue[] {
  return readContent(files, options).issues;
}

/** The content, when the files hold together; otherwise every problem in them. Warnings never refuse content. */
export function readContent(files: ContentFiles, { withSheets = false }: ReadOptions = {}): ContentResult {
  const issues: ContentIssue[] = [];
  const warnings: ContentIssue[] = [];
  const file = (path: string) => {
    const field = new Field(issues, path, "", files[path], warnings);
    if (!field.present) field.problem("is missing");
    return field;
  };
  const roomFiles = Object.keys(files).flatMap((path) => {
    const id = ROOM_FILE.exec(path)?.[1];
    return id === undefined ? [] : [{ id: id as RoomId, field: file(path) }];
  });
  const conversationFiles = Object.keys(files).flatMap((path) => {
    const id = CONVERSATION_FILE.exec(path)?.[1];
    return id === undefined
      ? []
      : [{ id: id as ConversationId, field: file(path) }];
  });
  const sheetFiles = Object.keys(files).flatMap((path) => {
    const id = SHEET_FILE.exec(path)?.[1];
    return id === undefined ? [] : [{ id, field: file(path) }];
  });
  const worldsFile = file(WORLDS_FILE);
  const itemsFile = file(ITEMS_FILE);
  const charactersFile = file(CHARACTERS_FILE);
  const objectsFile = file(OBJECTS_FILE);
  const statsFile = file(STATS_FILE);
  const actsFile = file(ACTS_FILE);
  const knowledgeFile = new Field(
    issues,
    KNOWLEDGE_FILE,
    "",
    files[KNOWLEDGE_FILE] ?? { questions: [], knowledge: [] },
    warnings,
  );
  const instrumentsFile = new Field(
    issues,
    INSTRUMENTS_FILE,
    "",
    files[INSTRUMENTS_FILE] ?? { instruments: [] },
    warnings,
  );
  const rankingsFile = new Field(
    issues,
    RANKINGS_FILE,
    "",
    files[RANKINGS_FILE] ?? { rankings: [] },
    warnings,
  );
  const watchesFile = new Field(
    issues,
    WATCHES_FILE,
    "",
    files[WATCHES_FILE] ?? { watches: [] },
    warnings,
  );
  const saysFile = new Field(
    issues,
    SAYS_FILE,
    "",
    files[SAYS_FILE] ?? { says: [] },
    warnings,
  );
  const itemsById = itemsFile.get("items").value;
  const ids = (list: Field) =>
    new Set(
      list.elements.map((entry) => entry.get("id").value).filter(isString),
    );
  const protagonistFile = charactersFile.get("protagonist");
  const known: Known = {
    protagonist:
      protagonistFile.get("name").optional((field) => field.text()) ??
      PROTAGONIST.name,
    room: new Set(roomFiles.map((room) => room.id)),
    item: new Set(isObject(itemsById) ? Object.keys(itemsById) : []),
    world: ids(worldsFile.get("worlds")),
    character: ids(charactersFile.get("characters")),
    object: ids(objectsFile.get("objects")),
    stat: ids(statsFile.get("stats")),
    sum: new Set(
      statsFile
        .get("stats")
        .elements.filter((s) => s.get("sumOf").present)
        .map((s) => s.get("id").value)
        .filter(isString),
    ),
    act: ids(actsFile.get("acts")),
    question: ids(knowledgeFile.get("questions")),
    knowledge: ids(knowledgeFile.get("knowledge")),
    instrument: ids(instrumentsFile.get("instruments")),
    ranking: ids(rankingsFile.get("rankings")),
    entries: new Map(
      rankingsFile
        .get("rankings")
        .elements.map((r) => [
          String(r.get("id").value),
          ids(r.get("entries")),
        ]),
    ),
    goal: new Set(
      actsFile
        .get("acts")
        .elements.flatMap((act) => goalTreeIds(act.get("goals"))),
    ),
    goalAct: new Map(
      actsFile.get("acts").elements.flatMap((act) => {
        const actId = act.get("id").value;
        return isString(actId)
          ? goalTreeIds(act.get("goals")).map(
              (goalId) => [goalId, actId] as const,
            )
          : [];
      }),
    ),
    itemNames: new Map(
      isObject(itemsById)
        ? Object.entries(itemsById).flatMap(([id, entry]) =>
            isObject(entry) && isString(entry.name)
              ? [[id, entry.name] as const]
              : [],
          )
        : [],
    ),
    mover: new Set([
      "player",
      ...roomFiles.flatMap(({ field }) => placing(field)),
    ]),
    door: new Set(roomFiles.flatMap(({ field }) => doorsOf(field))),
    triggers: new Map(
      charactersFile.get("characters").elements.map((c) => [
        String(c.get("id").value),
        c
          .get("triggers")
          .elements.map((t) => t.get("id").value)
          .filter(isString),
      ]),
    ),
    plays: new Map(
      charactersFile.get("characters").elements.map((c) => [
        String(c.get("id").value),
        new Set(
          c
            .get("plays")
            .elements.map((p) => p.get("instrument").value)
            .filter(isString),
        ),
      ]),
    ),
    conversation: new Map(
      conversationFiles.map(({ id, field }) => [
        id,
        new Set(
          field
            .get("nodes")
            .elements.map((node) => node.get("id").value)
            .filter(isString),
        ),
      ]),
    ),
  };

  const worlds = readWorlds(worldsFile, known);
  const { items, start } = readItems(itemsFile, known);
  const characters: Record<string, Character> = readEntities(
    charactersFile.get("characters"),
    "character",
    (entry) => {
      const onGoal = entry.get("onGoal");
      if (onGoal.present)
        onGoal.warn("onGoal is no longer supported and is ignored");
      const playerObjective = entry
        .get("playerObjective")
        .optional((field) => field.text());
      const briefs = entry
        .get("briefs")
        .optional((field) => field.list((brief) => readBrief(brief, known)));
      const triggers = entry
        .get("triggers")
        .optional((field) => readTriggers(field, known));
      const charId = entry.get("id").value;
      const triggerIds = new Set((triggers ?? []).map((t) => t.id));
      const deals = entry
        .get("deals")
        .optional((field) =>
          readDeals(
            field,
            (isString(charId) ? charId : "") as CharacterId,
            triggerIds,
            known,
          ),
        );
      const knowledgeIds = (field: Field) =>
        field.list((k) => k.id("knowledge", known.knowledge));
      const knows = entry.get("knows").optional(knowledgeIds);
      const doesNotKnow = entry.get("doesNotKnow").optional(knowledgeIds);
      const plays = entry
        .get("plays")
        .optional((field) => readPlays(field, known));
      const stays = entry
        .get("stays")
        .optional((field) => conditions(field, known));
      const onQuit = entry
        .get("onQuit")
        .optional((field) => readEffects(field, known));
      const personality = entry
        .get("personality")
        .optional((field) => readPersonality(field, known));
      const givesHints = entry
        .get("givesHints")
        .optional((field) => field.boolean());
      // Talks in the room's own view, no close-up (schema 1.75, app/framing.ts).
      const closeUp = entry.get("closeUp").optional((field) => field.boolean());
      // What the player calls them until they hear the name (schema 1.65, domain/names.ts).
      const stranger = entry.get("stranger").optional((field) => field.text());
      // How every other character's chat refers to them (schema 1.87).
      const pronouns = entry
        .get("pronouns")
        .optional((field) => {
          const value = PRONOUNS.find((p) => p === field.value);
          if (value === undefined)
            field.problem(`must be ${PRONOUNS.map((p) => `"${p}"`).join(", ")}`);
          return value;
        });
      return {
        ...(stranger !== undefined && { stranger }),
        ...(playerObjective !== undefined && { playerObjective }),
        ...(briefs !== undefined && { briefs }),
        ...(triggers !== undefined && { triggers }),
        ...(deals !== undefined && { deals }),
        ...(knows !== undefined && { knows }),
        ...(doesNotKnow !== undefined && { doesNotKnow }),
        ...(plays !== undefined && { plays }),
        ...(stays !== undefined && { stays }),
        ...(onQuit !== undefined && { onQuit }),
        ...(personality !== undefined && { personality }),
        ...(givesHints === true && { givesHints: true as const }),
        ...(closeUp === false && { closeUp: false as const }),
        ...(pronouns !== undefined && { pronouns }),
      };
    },
  );
  const sheets: Record<string, SheetParts> = {};
  for (const { id, field } of sheetFiles) {
    const character = Object.hasOwn(characters, id)
      ? characters[id]
      : undefined;
    sheets[id] = sheetParts(
      readSheet(field, id, character, known, conditions, readHints),
    );
  }
  const protagonist = {
    name: known.protagonist,
    model: protagonistFile.get("model").text(),
  };
  const objects = readEntities(
    objectsFile.get("objects"),
    "object",
    () => ({}),
  );
  const stats = readStats(statsFile, known);
  const acts = readActs(actsFile, known);
  const { questions, knowledge } = readKnowledge(knowledgeFile, known);
  const instruments = readInstruments(instrumentsFile);
  const rankings = readRankings(rankingsFile, known);
  const watches = readWatches(watchesFile, known);
  const says = readSays(saysFile, known);
  const conversations: Record<string, Conversation> = Object.fromEntries(
    conversationFiles.map(({ id, field }) => [
      id,
      readConversation(field, id, known),
    ]),
  );
  const read = roomFiles.map(({ id, field }) => ({
    id,
    field,
    room: readRoom(field, known),
  }));
  const rooms: Record<string, Room> = Object.fromEntries(
    read.map(({ id, room }) => [id, room]),
  );
  const weeks =
    files[WEEKS_FILE] !== undefined
      ? readWeeks(
          new Field(issues, WEEKS_FILE, "", files[WEEKS_FILE], warnings),
          known,
          rooms,
        )
      : undefined;
  const routines =
    files[ROUTINES_FILE] !== undefined
      ? readRoutines(
          new Field(issues, ROUTINES_FILE, "", files[ROUTINES_FILE], warnings),
          known,
          rooms,
        )
      : undefined;
  const visited = withRoutineVisitors({
    rooms,
    characters,
    ...(routines !== undefined && { routines }),
  }).rooms;
  if (withSheets) {
    const sheetIds = new Set(sheetFiles.map(({ id }) => id));
    for (const [id, talk] of talkedTo(files, conversations, visited)) {
      if (known.character.has(id) && !sheetIds.has(id))
        issues.push({ file: `characters/${id}.json`, field: "", message: `is missing, and "${id}" is talked to in ${talk}` });
    }
  }
  const chats =
    files[CHATS_FILE] !== undefined
      ? readChats(new Field(issues, CHATS_FILE, "", files[CHATS_FILE], warnings), known)
      : undefined;
  // A preset the story has moved past is only a warning: the title screen offers it disabled,
  // saying why (scenes spec, "Presets the game can't start"), and the game still plays.
  const presetIssues: ContentIssue[] = [];
  const presets =
    files[PRESETS_FILE] !== undefined
      ? readPresets(new Field(presetIssues, PRESETS_FILE, "", files[PRESETS_FILE], warnings), known)
      : undefined;
  warnings.push(...presetIssues);
  for (const { field, room } of read) checkExits(field, room, rooms, known);
  for (const { id, field, room } of read)
    checkHands(field, room, visited[id]!.hotspots);
  for (const [i, world] of worlds.entries()) {
    const room = Object.hasOwn(rooms, world.start)
      ? rooms[world.start]
      : undefined;
    if (room && known.world.has(room.world) && room.world !== world.id) {
      worldsFile
        .get("worlds")
        .get(i)
        .get("start")
        .problem("is a room in another world");
    }
    if (world.map !== undefined) {
      const mapRoom = Object.hasOwn(rooms, world.map)
        ? rooms[world.map]
        : undefined;
      if (mapRoom && known.world.has(mapRoom.world) && mapRoom.world !== world.id) {
        worldsFile
          .get("worlds")
          .get(i)
          .get("map")
          .problem("is a room in another world");
      }
    }
  }
  // A new game starts where the first world does.
  const startRoom = worlds[0]?.start;
  if (startRoom === undefined && worldsFile.present)
    worldsFile.get("worlds").problem("must list at least one world");

  // `{where:<character>}` in any text names a character of the game (#733).
  for (const [path, value] of Object.entries(files))
    checkWhereabouts(issues, path, "", value, known.character);
  // `{stat:<id>}` in any text names a stat of the game.
  for (const [path, value] of Object.entries(files))
    checkStatTexts(issues, path, "", value, known.stat);
  // `{lineup:<ranking>}` in any text names a ranking of the game.
  for (const [path, value] of Object.entries(files))
    checkLineups(issues, path, "", value, known.ranking);
  // `{socket:<pin>}` in any text names a socket of a patch bay (schema 1.78).
  const sockets = new Set<string>();
  for (const value of Object.values(files)) collectSockets(value, sockets);
  for (const [path, value] of Object.entries(files))
    checkSockets(issues, path, "", value, sockets);

  if (issues.length > 0 || startRoom === undefined || acts.length === 0)
    return { content: null, issues, warnings };
  // A room that writes a song gets a hotspot for each of its candidates (domain/song.ts).
  return {
    content: withMemories({
      worlds,
      rooms: visited,
      items,
      characters,
      objects,
      protagonist,
      start: { room: startRoom, items: start },
      stats,
      acts,
      conversations,
      questions,
      knowledge,
      instruments,
      rankings,
      watches,
      says,
      ...(sheetFiles.length > 0 && { sheets }),
      ...(weeks !== undefined && { weeks }),
      ...(routines !== undefined && { routines }),
      ...(chats !== undefined && { chats }),
      ...(presets !== undefined && { presets }),
    }),
    issues: [],
    warnings,
  };
}

/** What a field stands for when it is wrong: never part of a returned `Content`. */
const NOWHERE: FloorPoint = { x: 0, y: 0 };

/** How each floor point read was written: `{x, z}` in metres or `{x, y}` in scene pixels. */
const FORMS = new WeakMap<FloorPoint, FloorUnits>();

/** How a floor point was written, as `Field.point` read it. */
export function unitsOf(point: FloorPoint): FloorUnits | undefined {
  return FORMS.get(point);
}

const WRITTEN: Record<FloorUnits, string> = {
  metres: "in metres ({x, z})",
  scene: "in scene pixels ({x, y})",
};

/** The ids each kind of thing has, and the protagonist's name for `{protagonist}` in content text. */
export type Known = Record<keyof Ids, ReadonlySet<string>> & {
  protagonist: string;
  /** What a `move` can move: "player", or a hotspot that places a character or object (of the room, in a room's file). */
  mover: ReadonlySet<string>;
  /** The door hotspots (`door: true`) an `enter` or `exit` goes by: the room's, in a room's file, else any room's. */
  door: ReadonlySet<string>;
  /** In a room's file, its hotspots, which a `zoom` names. */
  hotspot?: ReadonlySet<string>;
  /** In a room's file, its floor, which the player's `move` points must be on. */
  floor?: readonly FloorPoint[];
  /** In a room's file, what its floor points are in: all of them must be written that way. */
  units?: FloorUnits;
  /** The conversations, by id, each with its nodes' ids, which a `converse` names. */
  conversation: ReadonlyMap<string, ReadonlySet<string>>;
  /** The instruments each character plays, by character id, which a `join` must name. */
  plays: ReadonlyMap<string, ReadonlySet<string>>;
  /** Each character's trigger ids, which an improv node's outcomes must not reuse. */
  triggers: ReadonlyMap<string, readonly string[]>;
  /** The stats that add others up, which no effect changes (schema 1.20). */
  sum: ReadonlySet<string>;
  /** Each ranking's entry ids, which a `rank` condition names. */
  entries: ReadonlyMap<string, ReadonlySet<string>>;
  /** Which act owns each goal id, for checking a deal's `reaches` against its `when`. */
  goalAct: ReadonlyMap<string, string>;
  /** Each item's display name, by item id, for the deal qualities check (no item name in asks/notYet). */
  itemNames: ReadonlyMap<string, string>;
  /** Inside a `choose: { from: 'plays' }` deal's `gives.effects`, the character `$choice` belongs to. */
  choiceCharacter?: CharacterId;
};

/** The ids of a list of goals and of all their children. */
function goalTreeIds(goals: Field): string[] {
  return goals.elements
    .flatMap((goal) => [
      goal.get("id").value,
      ...goalTreeIds(goal.get("goals")),
    ])
    .filter(isString);
}

/** The ids of a room file's hotspots that place a character or object. */
/** The ids of a room's door hotspots (`door: true`, schema 1.40). */
function doorsOf(room: Field): string[] {
  return room
    .get("hotspots")
    .elements.filter((h) => h.get("door").value === true)
    .map((h) => h.get("id").value)
    .filter(isString);
}

function placing(room: Field): string[] {
  return room
    .get("hotspots")
    .elements.filter((h) => {
      const target = h.get("target").value;
      return isObject(target) && "entity" in target;
    })
    .map((h) => h.get("id").value)
    .filter(isString);
}

function readWorlds(file: Field, known: Known): World[] {
  const seen = new Set<string>();
  return file.get("worlds").list((world) => {
    const idField = world.get("id");
    const id = idField.text();
    if (seen.has(id)) idField.problem("is used by another world");
    seen.add(id);
    const locked = world.get("locked").optional((field) => field.text());
    const unlockWhen = world
      .get("unlockWhen")
      .optional((field) => conditions(field, known));
    if (unlockWhen !== undefined && locked === undefined)
      world.get("unlockWhen").problem("goes only with locked");
    const map = world
      .get("map")
      .optional((field) => field.id("room", known.room));
    const press = world
      .get("press")
      .optional((field) =>
        field.list((reaction) =>
          readReaction(reaction, known, ["goTo", "goBack", "enterWorld"], true),
        ),
      );
    return {
      id: id as WorldId,
      name: world.get("name").text(),
      start: world.get("start").id("room", known.room),
      ...(map !== undefined && { map }),
      ...(locked !== undefined && { locked }),
      ...(unlockWhen !== undefined && { unlockWhen }),
      ...(press !== undefined && { press }),
    };
  });
}

function readItems(
  file: Field,
  known: Known,
): { items: Record<string, Item>; start: ItemId[] } {
  return {
    items: file.get("items").record((item) => {
      const model = item.get("model").optional((field) => field.text());
      const photoField = item.get("photo");
      const photo = photoField.optional((field) => field.text());
      if (photo !== undefined && !PIN_PICTURE.test(photo)) {
        photoField.problem(
          "must be the path of a .webp under pictures/, e.g. pictures/detectives-office/paw-print.webp",
        );
      }
      const uses = item
        .get("uses")
        .optional((field) =>
          field.list((use) => ({
            item: use.get("item").id("item", known.item),
            ...readReaction(use, known),
          })),
        );
      const onUse = item
        .get("onUse")
        .optional((field) =>
          field.list((reaction) =>
            readReaction(
              reaction,
              known,
              ["goTo", "goBack", "enterWorld"],
              true,
            ),
          ),
        );
      return {
        name: item.get("name").text(),
        noUse: item.get("noUse").text(),
        ...(model !== undefined && { model }),
        ...(photo !== undefined && { photo }),
        ...(uses !== undefined && { uses }),
        ...(onUse !== undefined && { onUse }),
      };
    }),
    start: file.get("start").list((item) => item.id("item", known.item)),
  };
}

/** A list of characters or objects, by id; `more` reads what else that kind has. */
function readEntities<K extends "character" | "object", T>(
  list: Field,
  kind: K,
  more: (entry: Field) => T,
): Record<string, Entity & { id: Ids[K] } & T> {
  const seen = new Set<string>();
  const entries = list.list((entry) => {
    const idField = entry.get("id");
    const id = idField.text();
    if (seen.has(id)) idField.problem(`is used by another ${kind}`);
    seen.add(id);
    const entity = {
      id: id as Ids[K],
      name: entry.get("name").text(),
      model: entry.get("model").text(),
    };
    return [id, { ...entity, ...more(entry) }] as const;
  });
  return Object.fromEntries(entries);
}

/** An improv instruction of a character's, told to it while its conditions hold. */
function readBrief(brief: Field, known: Known): Brief {
  const when = brief.get("when").optional((field) => conditions(field, known));
  return {
    ...(when !== undefined && { when }),
    text: brief.get("text").text(),
  };
}

/** A trigger's gate-awareness line (dialogue spec, "Objectives and triggers", schema 1.46). */
function readNotYet(entry: Field, known: Known): Brief {
  if (!entry.object()) return { text: "" };
  const when = entry.get("when").optional((field) => conditions(field, known));
  const textField = entry.get("text");
  const text = textField.text();
  if (typeof textField.value === "string" && /\d/.test(text)) {
    textField.warn(
      "contains digits; describe what is needed in words, never as numbers",
    );
  }
  return { ...(when !== undefined && { when }), text };
}

/** A character's triggers (dialogue spec, "Objectives and triggers"): ids unique among them. */
function readTriggers(list: Field, known: Known): Trigger[] {
  const seen = new Set<string>();
  return list.list((trigger) => {
    const idField = trigger.get("id");
    const id = idField.text();
    if (seen.has(id))
      idField.problem("is used by another of the character's triggers");
    seen.add(id);
    const when = trigger
      .get("when")
      .optional((field) => conditions(field, known));
    const notYet = trigger
      .get("notYet")
      .optional((field) => field.list((entry) => readNotYet(entry, known)));
    const onFire = trigger
      .get("onFire")
      .list((reaction) => readReaction(reaction, known));
    const line = trigger.get("line").optional((field) => field.text());
    const useItem = trigger
      .get("useItem")
      .optional((field) => field.id("item", known.item));
    const ask = trigger.get("ask").optional((field) => field.text());
    return {
      id,
      condition: trigger.get("condition").text(),
      ...(when !== undefined && { when }),
      ...(notYet !== undefined && { notYet }),
      onFire,
      ...(line !== undefined && { line }),
      ...(useItem !== undefined && { useItem }),
      ...(ask !== undefined && { ask }),
    };
  });
}

const DEAL_ID = /^[A-Za-z0-9_-]{1,64}$/;

/**
 * A character's deals (dialogue spec, "Deals", schema 1.47):
 * - unique ids, disjoint from the character's triggers;
 * - `reaches` is a goal of an act `when` allows;
 * - `judge: 'model'` requires `say` and forbids `show`;
 * - `judge: 'engine'` requires `show` or `requires`;
 * - `choose: { from: 'plays' }` requires the character to have `plays` and allows `as: '$choice'` in `gives.effects`;
 * - `asks` and `notYet` describe qualities: never digits, never the display name of an item in `show` or `requires has`.
 */
function readDeals(
  list: Field,
  characterId: CharacterId,
  triggerIds: ReadonlySet<string>,
  known: Known,
): Deal[] {
  const seen = new Set<string>();
  const noHotspotOnly = (field: Field, effect: Effect) => {
    if (HOTSPOT_ONLY.some((kind) => kind in effect))
      field.problem("goes only in a hotspot's interactions");
  };
  return list.list((entry): Deal => {
    if (!entry.object())
      return {
        id: "",
        asks: "",
        judge: "engine",
        gives: { effects: [], line: "" },
      };
    const idField = entry.get("id");
    const id = idField.text();
    if (typeof idField.value === "string" && id && !DEAL_ID.test(id)) {
      idField.problem("must be letters, digits, - or _ (at most 64)");
    } else if (seen.has(id)) {
      idField.problem("is used by another of the character's deals");
    } else if (triggerIds.has(id)) {
      idField.problem("is used by one of the character's triggers");
    }
    seen.add(id);

    const when = entry
      .get("when")
      .optional((field) => conditions(field, known));
    const reachesField = entry.get("reaches");
    const reaches = reachesField.optional((field) =>
      field.id("goal", known.goal),
    );
    if (reaches !== undefined) {
      const goalAct = known.goalAct.get(reaches);
      if (goalAct !== undefined && !whenAllowsAct(when, goalAct)) {
        reachesField.problem(
          `is a goal of act "${goalAct}", which this deal's when does not allow`,
        );
      }
    }

    const asksField = entry.get("asks");
    const asks = named(asksField.text(), known);

    const reveal = entry.get("reveal").optional((field): DealReveal => {
      if (!field.object()) return { effects: [] };
      const revealWhen = field
        .get("when")
        .optional((w) => conditions(w, known));
      const effects = readEffects(field.get("effects"), known, noHotspotOnly);
      const line = field.get("line").optional((l) => named(l.text(), known));
      return {
        ...(revealWhen !== undefined && { when: revealWhen }),
        effects,
        ...(line !== undefined && { line }),
      };
    });

    const requires = entry
      .get("requires")
      .optional((field) => conditions(field, known));
    const notYetField = entry.get("notYet");
    const notYet = notYetField.optional((field) =>
      field.list((b) => readBrief(b, known)),
    );

    const judgeField = entry.get("judge");
    const judge = DEAL_JUDGES.find((j) => j === judgeField.value) as
      | DealJudge
      | undefined;
    if (judge === undefined)
      judgeField.problem(
        judgeField.present
          ? `must be ${DEAL_JUDGES.map((j) => `"${j}"`).join(" or ")}`
          : "is missing",
      );

    const showField = entry.get("show");
    const show = showField.optional((field) => {
      const items = field.list((item) => item.id("item", known.item));
      if (Array.isArray(field.value) && items.length === 0)
        field.problem("must list at least one item");
      return items;
    });
    if (show !== undefined && judge === "model") {
      showField.problem('goes only with judge: "engine"');
    }

    const sayField = entry.get("say");
    const say = sayField.optional((field) => named(field.text(), known));
    if (judge === "model" && say === undefined && !sayField.present) {
      sayField.problem("is required for a model-judged deal");
    }
    if (
      judge === "engine" &&
      (!show || show.length === 0) &&
      (!requires || requires.length === 0)
    ) {
      judgeField.problem(
        "an engine-judged deal must have show items or requires conditions",
      );
    }

    const chooseField = entry.get("choose");
    const choose = chooseField.optional((field): DealChoose => {
      if (!field.object()) return { from: "plays" };
      const fromField = field.get("from");
      if (fromField.value !== "plays") fromField.problem('must be "plays"');
      if ((known.plays.get(characterId)?.size ?? 0) === 0) {
        field.problem(`character "${characterId}" has no plays to choose from`);
      }
      return { from: "plays" };
    });

    const repeatField = entry.get("repeat");
    const repeat = repeatField.optional((field) => field.boolean());

    const givesField = entry.get("gives");
    let gives: DealGives = { effects: [], line: "" };
    const givesOk = givesField.object();
    if (givesOk) {
      const givesKnown: Known =
        choose !== undefined
          ? { ...known, choiceCharacter: characterId }
          : known;
      gives = {
        effects: readEffects(
          givesField.get("effects"),
          givesKnown,
          noHotspotOnly,
        ),
        line: named(givesField.get("line").text(), known),
      };
    }

    if (
      choose !== undefined &&
      givesOk &&
      !gives.effects.some((e) => "join" in e && e.as === CHOICE_TOKEN)
    ) {
      chooseField.warn('never uses "$choice" in gives.effects');
    }
    if (repeat === true && !hasRepeatGate(when, requires)) {
      repeatField.warn(
        "has no gate (requires or a non-act condition in when); it would be given every turn",
      );
    }

    const done = entry
      .get("done")
      .optional((field) => named(field.text(), known));
    const hints = entry
      .get("hints")
      .optional((field) => readHints(field, known));

    // Qualities rule (#545): asks and notYet name no item from show/requires-has and hold no digits.
    const forbiddenIds = new Set<string>([
      ...(show ?? []),
      ...requiredHasItems(requires),
    ]);
    const forbiddenNames = [...forbiddenIds]
      .map((itemId) => known.itemNames.get(itemId))
      .filter((n): n is string => n !== undefined && n.trim().length > 0);
    const checkQualities = (field: Field, text: string) => {
      if (typeof field.value !== "string") return;
      if (/\d/.test(text)) {
        field.problem(
          "must not contain digits; describe what is needed in qualities, never numbers",
        );
      }
      for (const itemName of forbiddenNames) {
        if (mentionsName(text, itemName)) {
          field.problem(
            `names item "${itemName}"; describe what is needed in qualities, never the item`,
          );
        }
      }
    };
    checkQualities(asksField, asks);
    if (notYet) {
      for (const [i, brief] of notYet.entries()) {
        checkQualities(notYetField.get(i).get("text"), brief.text);
      }
    }

    return {
      id,
      ...(reaches !== undefined && { reaches }),
      asks,
      ...(reveal !== undefined && { reveal }),
      ...(requires !== undefined && { requires }),
      ...(notYet !== undefined && { notYet }),
      judge: judge ?? "engine",
      ...(show !== undefined && { show }),
      ...(say !== undefined && { say }),
      gives,
      ...(done !== undefined && { done }),
      ...(when !== undefined && { when }),
      ...(choose !== undefined && { choose }),
      ...(repeat === true && { repeat: true as const }),
      ...(hints !== undefined && { hints }),
    };
  });
}

/**
 * A goal's or deal's hint ladder (dialogue spec, "Hints", schema 1.55, #553): each step has
 * `after: { steps?, asks? }` (non-negative integers, at least one required) and `text`. Digits in
 * `text` warn; item-name checking on non-final steps is a lint for Annie, not an engine error.
 */
function readHints(list: Field, known: Known): HintStep[] {
  const nonNegInt = (f: Field): number => {
    const value = f.number();
    if (
      typeof f.value === "number" &&
      !(Number.isInteger(value) && value >= 0)
    ) {
      f.problem("must be a whole number, 0 or more");
    }
    return value;
  };
  return list.list((entry): HintStep => {
    if (!entry.object()) return { after: {}, text: "" };
    const afterField = entry.get("after");
    let after: HintAfter = {};
    if (afterField.object()) {
      const steps = afterField.get("steps").optional(nonNegInt);
      const asks = afterField.get("asks").optional(nonNegInt);
      for (const key of Object.keys(
        afterField.value as Record<string, unknown>,
      )) {
        if (key !== "steps" && key !== "asks") {
          afterField.get(key).problem('must be "steps" or "asks"');
        }
      }
      if (!afterField.get("steps").present && !afterField.get("asks").present) {
        afterField.problem("must give steps, asks or both");
      }
      after = {
        ...(steps !== undefined && { steps }),
        ...(asks !== undefined && { asks }),
      };
    }
    const textField = entry.get("text");
    const text = named(textField.text(), known);
    if (typeof textField.value === "string" && /\d/.test(text)) {
      textField.warn("contains digits; write hints in words, never as numbers");
    }
    return { after, text };
  });
}

/** Whether a `repeat: true` deal is gated by `requires` or a non-act condition in `when`. */
function hasRepeatGate(
  when: readonly Condition[] | undefined,
  requires: readonly Condition[] | undefined,
): boolean {
  if (requires !== undefined && requires.length > 0) return true;
  return (when ?? []).some((c) => !isActOnlyCondition(c));
}

function isActOnlyCondition(condition: Condition): boolean {
  if ("act" in condition) return true;
  if ("not" in condition) return isActOnlyCondition(condition.not);
  if ("any" in condition) return condition.any.every(isActOnlyCondition);
  return false;
}

/** Whether `when` conditions allow `actId` to be active. */
function whenAllowsAct(
  when: readonly Condition[] | undefined,
  actId: string,
): boolean {
  return (when ?? []).every((c) => conditionAllowsAct(c, actId));
}

function conditionAllowsAct(condition: Condition, actId: string): boolean {
  if ("act" in condition) return condition.act === actId;
  if ("not" in condition)
    return "act" in condition.not ? condition.not.act !== actId : true;
  if ("any" in condition)
    return condition.any.some((branch) => conditionAllowsAct(branch, actId));
  return true;
}

/** Item ids positively required via `has` in `conditions` (walking `any`, skipping `not`). */
function requiredHasItems(list: readonly Condition[] | undefined): string[] {
  if (!list) return [];
  const out: string[] = [];
  const walk = (c: Condition) => {
    if ("has" in c) out.push(c.has);
    else if ("any" in c) c.any.forEach(walk);
  };
  list.forEach(walk);
  return out;
}

/** Case-insensitive whole-phrase match for an item name inside qualities prose. */
function mentionsName(text: string, name: string): boolean {
  const escaped = name.trim().replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  return new RegExp(`(?<![A-Za-z0-9])${escaped}(?![A-Za-z0-9])`, "i").test(
    text,
  );
}

/**
 * Effects that move the player, need a hotspot, open a conversation or wait for a song: a reaction
 * can't have them, but for those `allowed`.
 */
const HOTSPOT_ONLY = [
  "goTo",
  "goBack",
  "enterWorld",
  "pickUp",
  "talk",
  "compose",
  "converse",
] as const;

/** `inWorld`: the reaction's conditions may be `world` ones, as an item's `onUse` may. */
function readReaction(
  reaction: Field,
  known: Known,
  allowed: readonly (typeof HOTSPOT_ONLY)[number][] = [],
  inWorld = false,
): Reaction {
  const when = reaction
    .get("when")
    .optional((field) => conditions(field, known, inWorld));
  const check = (field: Field, effect: Effect): void => {
    if (
      HOTSPOT_ONLY.some((kind) => kind in effect && !allowed.includes(kind))
    ) {
      field.problem("goes only in a hotspot's interactions");
    }
    if ("compose" in effect && effect.onWritten) {
      effect.onWritten.forEach((child, i) =>
        check(field.get("onWritten").get(i), child),
      );
    }
    if ("connect" in effect && effect.onSolved) {
      effect.onSolved.forEach((child, i) =>
        check(field.get("onSolved").get(i), child),
      );
    }
    if ("prompt" in effect) {
      effect.options.forEach((option, o) =>
        option.effects.forEach((child, i) =>
          check(field.get("options").get(o).get("effects").get(i), child),
        ),
      );
    }
  };
  const effects = readEffects(reaction.get("effects"), known, check);
  return { ...(when !== undefined && { when }), effects };
}

/**
 * content/knowledge.json (docs/CONVERSATIONS.md, "Knowledge and the player's open questions"): the
 * questions, ids unique and none a goal's, and the knowledge items, ids unique, each answering
 * known questions or goals (schema 1.31), with effects as a reaction's.
 */
function readKnowledge(
  file: Field,
  known: Known,
): { questions: Question[]; knowledge: Record<string, Knowledge> } {
  const unique = (seen: Set<string>, kind: string) => (field: Field) => {
    const id = field.text();
    if (seen.has(id)) field.problem(`is used by another ${kind}`);
    seen.add(id);
    return id;
  };
  const questionId = unique(new Set(), "question");
  const questions = file.get("questions").list((q): Question => {
    const opensWhen = q.get("opensWhen").optional((f) => conditions(f, known));
    const closesWhen = q
      .get("closesWhen")
      .optional((f) => conditions(f, known));
    const id = questionId(q.get("id")) as QuestionId;
    // A knowledge item's `answers` names questions and goals alike (schema 1.31).
    if (known.goal.has(id))
      q.get("id").problem(
        "is a goal's id too: a knowledge item answering it would be ambiguous",
      );
    return {
      id,
      text: named(q.get("text").text(), known),
      ...(opensWhen !== undefined && { opensWhen }),
      ...(closesWhen !== undefined && { closesWhen }),
    };
  });
  const knowledgeId = unique(new Set(), "knowledge item");
  const items = file.get("knowledge").list((k): Knowledge => {
    const id = knowledgeId(k.get("id")) as KnowledgeId;
    const memory = k.get("memory").optional((f): Memory => {
      if (!f.object()) return { model: "", reminisce: "", line: "", tags: [] };
      const name = f.get("name").optional((n) => named(n.text(), known));
      const model = f.get("model").text();
      const reminisce = named(f.get("reminisce").text(), known);
      const line = named(f.get("line").text(), known);
      const tags = f.get("tags").list((t) => t.text());
      // Schema 1.109: what a song weighs, all three or none, so every memory that has them can be compared.
      const topic = f.get("topic").optional((t) => named(t.text(), known));
      const feeling = f.get("feeling").optional((v) => v.oneOf(FEELINGS));
      const listener = f.get("listener").optional((v) => v.oneOf(LISTENERS));
      const given = [topic, feeling, listener].filter((v) => v !== undefined).length;
      if (given > 0 && given < 3) f.problem("needs a topic, a feeling and a listener, or none of them");
      return {
        ...(name !== undefined && { name }),
        model,
        reminisce,
        line,
        tags,
        ...(topic !== undefined && { topic }),
        ...(feeling !== undefined && { feeling }),
        ...(listener !== undefined && { listener }),
      };
    });
    const answersField = k.get("answers");
    // A memory or a fact the player finds out by himself (schema 1.68) answers nothing.
    const answers = !answersField.present
      ? []
      : answersField.list((a): QuestionId | GoalId => {
          const answer = a.string();
          if (
            isString(a.value) &&
            !known.question.has(answer) &&
            !known.goal.has(answer)
          ) {
            a.problem(`"${answer}" is not a known question or goal`);
          }
          return answer as QuestionId | GoalId;
        });
    const commonField = k.get("common");
    let common: KnowledgeCommon | undefined;
    if (commonField.present) {
      if (typeof commonField.value === "boolean") {
        common = commonField.value;
      } else if (isObject(commonField.value)) {
        const extra = Object.keys(commonField.value).filter(
          (key) => key !== "acts",
        );
        if (extra.length > 0) {
          commonField.problem(
            `unknown field "${extra[0]}"; expected only "acts"`,
          );
        }
        const commonActsList = commonField
          .get("acts")
          .optional((f) => f.list((a) => a.id("act", known.act)));
        common = commonActsList !== undefined ? { acts: commonActsList } : {};
      } else {
        commonField.problem("must be true, false, or { acts?: ActId[] }");
      }
    }
    const actsField = k.get("acts");
    const acts = actsField.optional((f) =>
      f.list((a) => a.id("act", known.act)),
    );
    if (acts !== undefined && acts.length > 0) {
      if (typeof common === "object") {
        actsField.problem("use either common.acts or acts, not both");
      } else if (common !== true) {
        actsField.problem("goes only with common knowledge");
      }
    }
    const effects = k.get("effects").optional((f) =>
      readEffects(f, known, (e, effect) => {
        if (HOTSPOT_ONLY.some((kind) => kind in effect))
          e.problem("goes only in a hotspot's interactions");
      }),
    );
    const useItems = k
      .get("useItems")
      .optional((f) => f.list((item) => item.id("item", known.item)));
    const spread = k
      .get("spread")
      .optional((f) =>
        readSpread(f, known, common === true || typeof common === "object"),
      );
    const lineField = k.get("line");
    const line =
      memory !== undefined && !lineField.present
        ? memory.reminisce
        : answers.length === 0 && !lineField.present
          ? ""
          : named(lineField.text(), known);
    const aspect = k.get("aspect").optional((f) => f.oneOf(SONG_ASPECTS));
    const mentions = k
      .get("mentions")
      .optional((f) => f.list((word) => word.text()));
    return {
      id,
      answers,
      fact: k.get("fact").text(),
      line,
      ...(common !== undefined && { common }),
      ...(acts !== undefined && acts.length > 0 && { acts }),
      ...(effects !== undefined && effects.length > 0 && { effects }),
      ...(useItems !== undefined && useItems.length > 0 && { useItems }),
      ...(memory !== undefined && { memory }),
      ...(aspect !== undefined && { aspect }),
      ...(spread !== undefined && { spread }),
      ...(mentions !== undefined && mentions.length > 0 && { mentions }),
    };
  });
  return {
    questions,
    knowledge: Object.fromEntries(items.map((k) => [k.id, k])),
  };
}

/**
 * A knowledge item's `spread` (schema 1.58, docs/CONVERSATIONS.md "Knowledge spread around town"):
 * townsfolk listed once each, `holders` a whole number from 1 to their count, `pointers` a whole
 * number no more than the rest of them, and a `refer` line that names `{name}`. Not with `common`.
 */
function readSpread(field: Field, known: Known, common: boolean): Spread {
  if (!field.object()) return { among: [], holders: 0 };
  if (common)
    field.problem(
      "goes only with knowledge that is not common: common knowledge is everyone's already",
    );
  const seen = new Set<string>();
  const among = field.get("among").list((entry) => {
    const id = entry.id("character", known.character);
    if (seen.has(id)) entry.problem(`lists "${id}" twice`);
    seen.add(id);
    return id;
  });
  const whole = (f: Field, min: number, max: number, what: string): number => {
    const value = f.number();
    if (
      typeof f.value === "number" &&
      !(Number.isInteger(value) && value >= min && value <= max)
    ) {
      f.problem(`must be a whole number from ${min} to ${max}: ${what}`);
    }
    return value;
  };
  const holders = whole(
    field.get("holders"),
    1,
    Math.max(1, among.length),
    "how many of `among` know it",
  );
  const pointers = field
    .get("pointers")
    .optional((f) =>
      whole(
        f,
        0,
        Math.max(0, among.length - holders),
        "how many of the rest of `among` know who knows",
      ),
    );
  const refer = field.get("refer").optional((f) => {
    const text = named(f.text(), known);
    if (isString(f.value) && !text.includes(REFER_NAME))
      f.problem(`must name the character who knows as ${REFER_NAME}`);
    return text;
  });
  return {
    among,
    holders,
    ...(pointers !== undefined && { pointers }),
    ...(refer !== undefined && { refer }),
  };
}

/** content/instruments.json: the instruments band members can play, ids unique, each with the stage loop it is played with, if any. */
function readInstruments(file: Field): Record<string, Instrument> {
  const seen = new Set<string>();
  const instruments = file.get("instruments").list((instrument): Instrument => {
    const idField = instrument.get("id");
    const id = idField.text();
    if (seen.has(id)) idField.problem("is used by another instrument");
    seen.add(id);
    // The stage loop it is played with (schema 1.37): one a character model may have.
    const clipField = instrument.get("clip");
    const clip = clipField.optional((f) =>
      STAGE_CLIPS.find((c) => c === f.value),
    );
    if (clipField.present && clip === undefined)
      clipField.problem(`must be ${STAGE_CLIPS.join(" or ")}`);
    return {
      id: id as InstrumentId,
      name: instrument.get("name").text(),
      ...(clip !== undefined && { clip }),
    };
  });
  return Object.fromEntries(instruments.map((i) => [i.id, i]));
}

/** The watches: ids used once, at least one condition each, effects, and `repeat` true or false. */
function readWatches(file: Field, known: Known): Watch[] {
  const seen = new Set<string>();
  return file.get("watches").list((watch): Watch => {
    const idField = watch.get("id");
    const id = idField.text();
    if (seen.has(id)) idField.problem("is used by another watch");
    seen.add(id);
    const whenField = watch.get("when");
    const when = conditions(whenField, known);
    if (Array.isArray(whenField.value) && whenField.value.length === 0)
      whenField.problem("must have a condition to wait for");
    const repeat = watch.get("repeat").optional((field) => {
      if (typeof field.value !== "boolean")
        field.problem("must be true or false");
      return field.value === true;
    });
    return {
      id,
      when,
      effects: readEffects(watch.get("effects"), known),
      ...(repeat && { repeat }),
    };
  });
}

/**
 * content/says.json (dialogue spec, "The game in words", schema 1.44): game-wide facts told to
 * every character while every condition in `when` holds. `when` may read hidden stats; digits in
 * `text` are reported as a warning so numbers don't slip into the prompt.
 */
function readSays(file: Field, known: Known): Says[] {
  if (!file.object()) return [];
  return file.get("says").list((entry): Says => {
    if (!entry.object()) return { text: "" };
    const when = entry
      .get("when")
      .optional((field) => conditions(field, known, true));
    const textField = entry.get("text");
    const text = textField.text();
    if (typeof textField.value === "string" && /\d/.test(text)) {
      textField.warn(
        "contains digits; describe stats and scores in words, never as numbers",
      );
    }
    return { ...(when !== undefined && { when }), text };
  });
}

/** Read a routine slot time: `"HH:MM"` (`00:00`–`23:59`, or `24:00` when `allowEnd`) or an integer minute. */
function readRoutineTime(
  field: Field,
  allowEnd: boolean,
): { ok: boolean; value: number } {
  const max = allowEnd ? TOWN_MINUTES_PER_DAY : TOWN_MAX_MINUTE;
  const min = allowEnd ? 1 : 0;
  const expected = allowEnd
    ? `must be "HH:MM" (00:00–24:00) or a whole minute (${min}–${max})`
    : `must be "HH:MM" (00:00–23:59) or a whole minute (${min}–${max})`;
  if (typeof field.value === "string") {
    const parsed = parseTownTime(field.value, allowEnd);
    if (parsed !== null && parsed >= min && parsed <= max)
      return { ok: true, value: parsed };
    field.problem(expected);
    return { ok: false, value: min };
  }
  if (
    typeof field.value === "number" &&
    Number.isInteger(field.value) &&
    field.value >= min &&
    field.value <= max
  ) {
    return { ok: true, value: field.value };
  }
  field.problem(expected);
  return { ok: false, value: min };
}

/**
 * content/routines.json (scenes spec, "Town clock and daily routines", schema 1.61, #684):
 * per-character day schedules of room, optional door (`via`/`door`), optional `errand`, optional
 * `when` conditions, and optional `jitter`.
 */
function readRoutines(
  file: Field,
  known: Known,
  rooms: Readonly<Record<string, Room>>,
): Record<string, Routine> | undefined {
  if (!file.object()) return undefined;
  const seenCharacters = new Set<string>();
  const routines = file.get("routines").list((entry): Routine => {
    if (!entry.object()) return { character: "" as CharacterId, slots: [] };
    const charField = entry.get("character");
    const character = charField.id("character", known.character);
    if (isString(charField.value)) {
      if (seenCharacters.has(character))
        charField.problem("already has a routine");
      seenCharacters.add(character);
    }
    const seenSlots = new Set<string>();
    const unconditional: { from: number; to: number }[] = [];
    const slots = entry.get("slots").list((slot): RoutineSlot => {
      if (!slot.object()) return { from: 0, to: 1, room: "" as RoomId };
      const idField = slot.get("id");
      const id = idField.optional((f) => f.text());
      if (id !== undefined) {
        if (seenSlots.has(id)) idField.problem("is used by another slot");
        seenSlots.add(id);
      }
      const from = readRoutineTime(slot.get("from"), false);
      const to = readRoutineTime(slot.get("to"), true);
      if (from.ok && to.ok && to.value <= from.value) {
        slot.get("to").problem("must be later than from");
      }
      const room = slot.get("room").id("room", known.room);
      const targetRoom = Object.hasOwn(rooms, room) ? rooms[room] : undefined;
      const viaField = slot.get("via");
      const doorField = slot.get("door");
      if (viaField.present && doorField.present) {
        doorField.problem("use either via or door, not both");
      }
      const activeDoorField = viaField.present
        ? viaField
        : doorField.present
          ? doorField
          : undefined;
      let door: HotspotId | undefined;
      if (activeDoorField) {
        const doorId = activeDoorField.text();
        if (
          targetRoom &&
          isString(activeDoorField.value) &&
          !targetRoom.hotspots.some((h) => h.id === doorId && h.door)
        ) {
          activeDoorField.problem(
            `"${doorId}" is not a door hotspot (door: true) of "${room}"`,
          );
        }
        door = doorId as HotspotId;
      }
      const errand = slot.get("errand").optional((f) => f.text());
      if (
        errand !== undefined &&
        targetRoom &&
        !errandPatrol(targetRoom, errand)
      ) {
        slot
          .get("errand")
          .warn(
            `names no hotspot of "${room}" with a patrol, so the character stands by the door`,
          );
      }
      const when = slot.get("when").optional((f) => conditions(f, known));
      const jitter = slot.get("jitter").optional((f) => {
        const n = f.number();
        if (
          typeof f.value === "number" &&
          !(Number.isInteger(n) && n >= 0 && n <= TOWN_MINUTES_PER_DAY / 2)
        ) {
          f.problem(
            `must be a whole number of minutes, 0 to ${TOWN_MINUTES_PER_DAY / 2}`,
          );
        }
        return n;
      });
      if (
        (!when || when.length === 0) &&
        from.ok &&
        to.ok &&
        to.value > from.value
      ) {
        const overlap = unconditional.find(
          (u) => u.from < to.value && from.value < u.to,
        );
        if (overlap) {
          slot
            .get("from")
            .problem(
              `overlaps an earlier unconditional slot (${formatTownTime(overlap.from)}–${formatTownTime(overlap.to)})`,
            );
        }
        unconditional.push({ from: from.value, to: to.value });
      }
      return {
        ...(id !== undefined && { id }),
        from: from.value,
        to: to.value,
        room,
        ...(door !== undefined && { door }),
        ...(errand !== undefined && { errand }),
        ...(when !== undefined && { when }),
        ...(jitter !== undefined && { jitter }),
      };
    });
    return { character, slots };
  });
  return Object.fromEntries(routines.map((r) => [r.character, r]));
}

/**
 * content/chats.json (schema 1.94): each character's written chats, by character id, as stages
 * (domain/chats.ts): an id, the `when` it holds in, the note it was written from, the line it
 * opens with, and the topics the cat can pick, each a question and the character's reply, which
 * may end the conversation (`ends`, schema 1.101) and have conditions of its own (`when`)
 * and give the player something (`gives`, both schema 1.103).
 */
function readChats(file: Field, known: Known): Record<string, ChatStage[]> | undefined {
  if (!file.object()) return undefined;
  const chats = file.get("chats").record((stages): ChatStage[] => {
    if (!known.character.has(stages.path.split(".").pop() ?? "")) stages.problem("is not a known character");
    const seen = new Set<string>();
    return stages.list((stage): ChatStage => {
      if (!stage.object()) return { id: "", opening: "", topics: [] };
      const idField = stage.get("id");
      const id = idField.text();
      if (seen.has(id)) idField.problem("is used by another stage");
      seen.add(id);
      const when = stage.get("when").optional((f) => conditions(f, known));
      const note = stage.get("note").optional((f) => f.string());
      const opening = stage.get("opening").string();
      const topics = stage.get("topics").list((topic): ChatTopic => {
        if (!topic.object()) return { ask: "", reply: "" };
        const ends = topic.get("ends");
        if (ends.value !== undefined && ends.value !== true) ends.problem("must be true, or left out");
        const topicWhen = topic.get("when").optional((f) => conditions(f, known));
        const gives = topic.get("gives").optional((f) =>
          readEffects(f, known, (e, effect) => {
            if (!CHAT_GIFTS.some((kind) => kind in effect)) e.problem(`must be one of ${CHAT_GIFTS.join(", ")}`);
          }),
        ) as ChatGift[] | undefined;
        return {
          ask: topic.get("ask").text(),
          reply: topic.get("reply").text(),
          ...(ends.value === true && { ends: true }),
          ...(topicWhen !== undefined && { when: topicWhen }),
          ...(gives !== undefined && { gives }),
        };
      });
      return {
        id,
        ...(when !== undefined && { when }),
        ...(note !== undefined && { note }),
        opening,
        topics,
      };
    });
  });
  return chats;
}

/**
 * content/presets.json (schema 1.99): dev mode's playtest presets, in order: an id, a name, a line
 * on what is set up, the act it starts in, a room of the game, the acts whose startWith hold after
 * it, the conditions made to hold last, and whether the act's onStart plays first.
 */
function readPresets(file: Field, known: Known): Preset[] | undefined {
  if (!file.object()) return undefined;
  const seen = new Set<string>();
  return file.get("presets").list((preset): Preset => {
    if (!preset.object()) return { id: "", name: "", about: "", act: "" as ActId, when: [] };
    const idField = preset.get("id");
    const id = idField.text();
    if (seen.has(id)) idField.problem("is used by another preset");
    seen.add(id);
    const room = preset.get("room").optional((f) => f.id("room", known.room));
    const after = preset.get("after").optional((f) => f.list((a) => a.id("act", known.act)));
    const opening = preset.get("opening").optional((f) => {
      if (!f.boolean()) f.problem("is true or left out");
      return true as const;
    });
    return {
      id,
      name: preset.get("name").text(),
      about: preset.get("about").text(),
      act: preset.get("act").id("act", known.act),
      ...(room !== undefined && { room }),
      ...(after !== undefined && { after }),
      when: conditions(preset.get("when"), known),
      ...(opening !== undefined && { opening }),
    };
  });
}

/** What a character plays in the band: known instruments, each listed once, skills in range, raises of known stats. */
function readPlays(list: Field, known: Known): Plays[] {
  const seen = new Set<string>();
  return list.list((plays): Plays => {
    const instrumentField = plays.get("instrument");
    const instrument = instrumentField.id("instrument", known.instrument);
    if (seen.has(instrument)) instrumentField.problem("is listed twice");
    seen.add(instrument);
    const raises = plays.get("raises").optional((field) =>
      field.list((r) => {
        const stat = r.get("stat").id("stat", known.stat);
        if (known.sum.has(stat))
          r.get("stat").problem(
            `"${stat}" is the sum of other stats: raise those instead`,
          );
        return { stat, by: r.get("by").number() };
      }),
    );
    return {
      instrument,
      skill: skill(plays.get("skill")),
      ...(raises !== undefined && { raises }),
    };
  });
}

/** How well a musician plays an instrument: a whole number from SKILL_MIN to SKILL_MAX. */
function skill(field: Field): number {
  const value = field.number();
  if (
    typeof field.value === "number" &&
    !(Number.isInteger(value) && value >= SKILL_MIN && value <= SKILL_MAX)
  ) {
    field.problem(`must be a whole number from ${SKILL_MIN} to ${SKILL_MAX}`);
  }
  return value;
}

/** Light personality for a band musician read by the week director (schema 1.49, #571, #572). */
function readPersonality(
  field: Field,
  known: Known,
): CharacterPersonality | undefined {
  if (!field.object()) return undefined;
  const caresAbout = field
    .get("caresAbout")
    .optional((list) => list.list((entry) => entry.text()));
  const dislikes = field
    .get("dislikes")
    .optional((list) =>
      list.list((entry) => entry.id("character", known.character)),
    );
  const happyWhen = field
    .get("happyWhen")
    .optional((list) => conditions(list, known));
  const grumbles = field
    .get("grumbles")
    .optional((list) => list.list((entry) => named(entry.text(), known)));
  return {
    ...(caresAbout !== undefined && { caresAbout }),
    ...(dislikes !== undefined && { dislikes }),
    ...(happyWhen !== undefined && { happyWhen }),
    ...(grumbles !== undefined && { grumbles }),
  };
}

const WEEK_GATES = kindsOf<WeekGate>()(["act", "flag"]);

function readWeekGate(field: Field, known: Known): WeekGate {
  const kind = kindOf(field, WEEK_GATES);
  if (kind === "act") return { act: field.get("act").id("act", known.act) };
  return { flag: kind === "flag" ? field.get("flag").text() : "" };
}

function conditionAlwaysHoldsInWeek(
  c: Condition,
  from: WeekGate,
  until?: WeekGate,
): boolean {
  if ("act" in c) return "act" in from && c.act === from.act;
  if ("flag" in c)
    return (
      "flag" in from &&
      c.flag === from.flag &&
      (c.is === undefined || c.is === true)
    );
  if ("week" in c)
    return (c.week.atLeast ?? 0) <= 1 && c.week.atMost === undefined;
  if ("day" in c)
    return (c.day.atLeast ?? 0) === 0 && c.day.atMost === undefined;
  if ("not" in c) {
    if (!until) return false;
    if ("act" in until && "act" in c.not) return c.not.act === until.act;
    if ("flag" in until && "flag" in c.not) {
      return (
        c.not.flag === until.flag &&
        (c.not.is === undefined || c.not.is === true)
      );
    }
    return false;
  }
  if ("any" in c)
    return c.any.some((item) => conditionAlwaysHoldsInWeek(item, from, until));
  return false;
}

function alwaysHoldsDuringWeek(
  when: Condition[] | undefined,
  from: WeekGate,
  until?: WeekGate,
): boolean {
  return (
    !when ||
    when.length === 0 ||
    when.every((c) => conditionAlwaysHoldsInWeek(c, from, until))
  );
}

/**
 * content/weeks.json (progress spec, "Weeks" and "The week director", schema 1.49, #570, #571):
 * action count per week, show room + hotspot (both must exist), `from` gate, optional `until`,
 * nudge text, `onClose` reactions, and optional `director` bounds and recruitable list.
 */
function readWeeks(
  file: Field,
  known: Known,
  rooms: Readonly<Record<string, Room>>,
): WeeksConfig | undefined {
  if (!file.object()) return undefined;
  const actionsField = file.get("actions");
  const actions = actionsField.number();
  if (
    typeof actionsField.value === "number" &&
    !(Number.isInteger(actions) && actions >= 1)
  ) {
    actionsField.problem("must be a whole number, 1 or more");
  }
  const unit = file.get("unit").optional((f): WeekUnit => {
    const value = f.text() as WeekUnit;
    if (typeof f.value === "string" && !WEEK_UNITS.includes(value)) {
      f.problem(`must be ${WEEK_UNITS.map((u) => `"${u}"`).join(" or ")}`);
    }
    return value;
  });
  const showField = file.get("show");
  let showRoom = "" as RoomId;
  let showHotspot = "" as HotspotId;
  let hotspotField: Field | undefined;
  let showSpot: Hotspot | undefined;
  if (showField.object()) {
    showRoom = showField.get("room").id("room", known.room);
    hotspotField = showField.get("hotspot");
    const hotspotId = hotspotField.text();
    const room = Object.hasOwn(rooms, showRoom) ? rooms[showRoom] : undefined;
    showSpot = room?.hotspots.find((h) => h.id === hotspotId);
    if (room && isString(hotspotField.value) && !showSpot) {
      hotspotField.problem(
        `"${hotspotId}" is not a hotspot of room "${showRoom}"`,
      );
    }
    showHotspot = hotspotId as HotspotId;
  }
  const from = readWeekGate(file.get("from"), known);
  const until = file.get("until").optional((f) => readWeekGate(f, known));
  if (
    showSpot &&
    hotspotField &&
    !showSpot.interactions.some(
      (i) => i.item === undefined && alwaysHoldsDuringWeek(i.when, from, until),
    )
  ) {
    hotspotField.warn(
      'has no interaction whose "when" can always hold during a week; the week could get stuck unable to close',
    );
  }
  const nudge = file.get("nudge").optional((f) => named(f.text(), known));
  const onClose = file
    .get("onClose")
    .optional((list) =>
      list.list((reaction) =>
        readReaction(reaction, known, [
          "goTo",
          "goBack",
          "enterWorld",
          "converse",
        ]),
      ),
    );
  const day = file.get("day").optional((f) => readWeekDay(f, known, rooms));
  const director = file
    .get("director")
    .optional((f) => readWeekDirector(f, known));
  return {
    actions,
    ...(unit !== undefined && { unit }),
    show: { room: showRoom, hotspot: showHotspot },
    from,
    ...(until !== undefined && { until }),
    ...(nudge !== undefined && { nudge }),
    ...(onClose !== undefined && { onClose }),
    ...(day !== undefined && { day }),
    ...(director !== undefined && { director }),
  };
}

/** Read a reaction list for `weeks.day` (`onEnd`, `onMorning`, `startWith`): same effects as `onClose`, forbidding nested `startDay`/`endDay`. */
function readDayReactions(list: Field, known: Known): Reaction[] {
  return list.list((reaction) => {
    const parsed = readReaction(reaction, known, [
      "goTo",
      "goBack",
      "enterWorld",
      "converse",
    ]);
    const effectsField = reaction.get("effects");
    for (const [i, effect] of parsed.effects.entries()) {
      if ("endDay" in effect || "startDay" in effect || "sleep" in effect) {
        effectsField
          .get(i)
          .problem("cannot be used inside weeks.day reactions");
      }
    }
    return parsed;
  });
}

/**
 * Day-end and first-sleep sequence configuration (content/weeks.json `day`, schema 1.51, #604).
 */
function readWeekDay(
  file: Field,
  known: Known,
  rooms: Readonly<Record<string, Room>>,
): WeekDayConfig | undefined {
  if (!file.object()) return undefined;
  const endLine = file.get("endLine").optional((f) => named(f.text(), known));
  const morningLine = file
    .get("morningLine")
    .optional((f) => named(f.text(), known));
  const fadeMs = file.get("fadeMs").optional((f) => {
    const value = f.number();
    if (typeof f.value === "number" && !(value >= 0))
      f.problem("must be 0 or more");
    return value;
  });
  const sleep = file
    .get("sleep")
    .optional((f): WeekDaySleep | undefined =>
      f.object() ? readSleep(f, known, rooms) : undefined,
    );
  const eve = file.get("eve").optional((f): WeekDayEve | undefined => {
    if (!f.object()) return undefined;
    const onArrive = f
      .get("onArrive")
      .optional((list) => readDayReactions(list, known));
    return {
      ...readRoomPoint(f, known, rooms),
      ...(onArrive !== undefined && { onArrive }),
    };
  });
  const onEnd = file
    .get("onEnd")
    .optional((list) => readDayReactions(list, known));
  const onMorning = file
    .get("onMorning")
    .optional((list) => readDayReactions(list, known));
  const startWith = file
    .get("startWith")
    .optional((list) => readDayReactions(list, known));
  return {
    ...(endLine !== undefined && { endLine }),
    ...(sleep !== undefined && { sleep }),
    ...(morningLine !== undefined && { morningLine }),
    ...(fadeMs !== undefined && { fadeMs }),
    ...(onEnd !== undefined && { onEnd }),
    ...(onMorning !== undefined && { onMorning }),
    ...(startWith !== undefined && { startWith }),
    ...(eve !== undefined && { eve }),
  };
}

/** A `room` and an optional floor point `at` on its floor, as `weeks.day`'s `sleep` and `eve` (1.72) give them. */
function readRoomPoint(
  f: Field,
  known: Known,
  rooms: Readonly<Record<string, Room>>,
): WeekDaySleep {
  const room = f.get("room").id("room", known.room);
  const target = Object.hasOwn(rooms, room) ? rooms[room] : undefined;
  const at = f.get("at").optional((pointField) => {
    const point = pointField.checked((p) => p.point());
    if (point && target) {
      const written = unitsOf(point);
      if (written && written !== target.units) {
        pointField.problem(
          `is ${WRITTEN[written]}, and the floor of "${room}" is ${WRITTEN[target.units]}`,
        );
      } else if (
        isSimplePolygon(target.walkable) &&
        !insidePolygon(point, target.walkable)
      ) {
        pointField.problem(`is not on the floor of "${room}"`);
      }
    }
    return point ?? NOWHERE;
  });
  return { room, ...(at !== undefined && { at }) };
}

/** `weeks.day.sleep`: a room point, and the seat `lie` (schema 1.96) slept on there. */
function readSleep(
  f: Field,
  known: Known,
  rooms: Readonly<Record<string, Room>>,
): WeekDaySleep {
  const lie = f.get("lie").optional((field) => readSeat(field));
  return {
    ...readRoomPoint(f, known, rooms),
    ...(lie !== undefined && { lie }),
  };
}

function readWeekDirector(
  field: Field,
  known: Known,
): WeekDirectorConfig | undefined {
  if (!field.object()) return undefined;
  const ranking = field
    .get("ranking")
    .optional((f) => f.id("ranking", known.ranking));
  const rivalField = field.get("rival");
  const rival = rivalField.optional((f) => {
    const entry = f.text();
    if (ranking === undefined) {
      f.problem("goes only with ranking");
    } else {
      const entries = known.entries.get(ranking);
      if (entries && isString(f.value) && !entries.has(entry)) {
        f.problem(`"${entry}" is not an entry of the ranking "${ranking}"`);
      }
    }
    return entry;
  });
  const scores = field.get("scores").optional((list) => {
    const seen = new Set<string>();
    return list.list((entry) => {
      const id = entry.id("stat", known.stat);
      if (known.sum.has(id))
        entry.problem(
          `"${id}" is the sum of other stats: swing its parts instead`,
        );
      if (seen.has(id)) entry.problem(`lists "${id}" twice`);
      seen.add(id);
      return id;
    });
  });
  const intIn = (name: string, min: number, max = Infinity) =>
    field.get(name).optional((f) => {
      const value = f.number();
      if (
        typeof f.value === "number" &&
        !(Number.isInteger(value) && value >= min && value <= max)
      ) {
        f.problem(
          max === Infinity
            ? `must be a whole number, ${min} or more`
            : `must be a whole number from ${min} to ${max}`,
        );
      }
      return value;
    });
  const maxSwing = intIn("maxSwing", 1, 50);
  const maxLeaves = intIn("maxLeaves", 0);
  const maxJoins = intIn("maxJoins", 0);
  const maxMoves = intIn("maxMoves", 1);
  const minBand = intIn("minBand", 0);
  const ignoreSteps = intIn("ignoreSteps", 1);
  const scoreBands = field
    .get("scoreBands")
    .optional((f): ScoreBands | undefined => {
      if (!f.object()) return undefined;
      const risingField = f.get("rising");
      const strongField = f.get("strong");
      const hugeField = f.get("huge");
      const rising =
        risingField.optional((n) => n.number()) ?? DEFAULT_SCORE_BANDS.rising;
      const strong =
        strongField.optional((n) => n.number()) ?? DEFAULT_SCORE_BANDS.strong;
      const huge =
        hugeField.optional((n) => n.number()) ?? DEFAULT_SCORE_BANDS.huge;
      if (typeof risingField.value === "number" && rising <= 0)
        risingField.problem("must be greater than 0");
      if (strong <= rising) strongField.problem("must be greater than rising");
      if (huge <= strong) hugeField.problem("must be greater than strong");
      return { rising, strong, huge };
    });
  const recruitable = field.get("recruitable").optional((list) =>
    list.list((entry): RecruitableMusician => {
      if (!entry.object())
        return { character: "" as CharacterId, instrument: "" as InstrumentId };
      const character = entry.get("character").id("character", known.character);
      const instField = entry.get("instrument");
      const instrument = instField.id("instrument", known.instrument);
      const plays = known.plays.get(character);
      if (plays && known.instrument.has(instrument) && !plays.has(instrument)) {
        instField.problem(`is not an instrument "${character}" plays`);
      }
      const when = entry.get("when").optional((f) => conditions(f, known));
      return { character, instrument, ...(when !== undefined && { when }) };
    }),
  );
  const news = field
    .get("news")
    .optional((f): DirectorNewsTemplates | undefined => {
      if (!f.object()) return undefined;
      const readPool = (key: keyof DirectorNewsTemplates) =>
        f.get(key).optional((list) =>
          list.list((entry) => {
            const text = named(entry.text(), known);
            if (typeof entry.value === "string" && /\d/.test(text)) {
              entry.warn(
                "contains digits; write week news in words, never as numbers",
              );
            }
            return text;
          }),
        );
      const quiet = readPool("quiet");
      const leave = readPool("leave");
      const poach = readPool("poach");
      const join = readPool("join");
      const swingUp = readPool("swingUp");
      const swingDown = readPool("swingDown");
      return {
        ...(quiet !== undefined && { quiet }),
        ...(leave !== undefined && { leave }),
        ...(poach !== undefined && { poach }),
        ...(join !== undefined && { join }),
        ...(swingUp !== undefined && { swingUp }),
        ...(swingDown !== undefined && { swingDown }),
      };
    });
  return {
    ...(ranking !== undefined && { ranking }),
    ...(rival !== undefined && { rival }),
    ...(scores !== undefined && { scores }),
    ...(maxSwing !== undefined && { maxSwing }),
    ...(maxLeaves !== undefined && { maxLeaves }),
    ...(maxJoins !== undefined && { maxJoins }),
    ...(maxMoves !== undefined && { maxMoves }),
    ...(minBand !== undefined && { minBand }),
    ...(ignoreSteps !== undefined && { ignoreSteps }),
    ...(scoreBands !== undefined && { scoreBands }),
    ...(recruitable !== undefined && { recruitable }),
    ...(news !== undefined && { news }),
  };
}

/** A band size's bound: a whole number, 0 or more. */
function members(field: Field): number {
  const value = field.number();
  if (
    typeof field.value === "number" &&
    !(Number.isInteger(value) && value >= 0)
  ) {
    field.problem("must be a whole number, 0 or more");
  }
  return value;
}

/**
 * The stats: each with a `start` of its own, or the sum of other stats (`sumOf`, schema 1.20) and no
 * start, never part of its own sum however deep; either may be `hidden` (schema 1.19). One with a
 * start may add what the player carries (`plusCarried`, schema 1.93).
 */
function readStats(file: Field, knownIds: Known): Stat[] {
  const seen = new Set<string>();
  let noticed: string | undefined;
  const known = new Set(
    file
      .get("stats")
      .elements.map((s) => s.get("id").value)
      .filter(isString),
  );
  const stats = file.get("stats").list((stat): Stat => {
    const idField = stat.get("id");
    const id = idField.text();
    if (seen.has(id)) idField.problem("is used by another stat");
    seen.add(id);
    const hidden = stat.get("hidden").optional((field) => field.boolean());
    const notice = stat
      .get("notice")
      .optional((field) => readNotice(field, knownIds));
    if (notice !== undefined) {
      if (noticed !== undefined)
        stat
          .get("notice")
          .problem(
            `is on "${noticed}" already: only one stat says how the townsfolk notice the player`,
          );
      noticed ??= id;
    }
    const base = {
      id: id as StatId,
      name: stat.get("name").text(),
      ...(hidden !== undefined && { hidden }),
      ...(notice !== undefined && { notice }),
    };
    const sumOf = stat.get("sumOf");
    const plusCarried = stat
      .get("plusCarried")
      .optional((field) => readPlusCarried(field, knownIds));
    if (!sumOf.present) {
      return {
        ...base,
        start: stat.get("start").number(),
        ...(plusCarried !== undefined && { plusCarried }),
      };
    }
    if (plusCarried !== undefined)
      stat
        .get("plusCarried")
        .problem(
          "is left out of a stat that is the sum of other stats: give it to one of its parts",
        );
    if (stat.get("start").present)
      stat
        .get("start")
        .problem("is left out of a stat that is the sum of other stats");
    sumOf.list(() => null);
    const parts = sumOf.elements.map((part, i) => {
      const partId = part.id("stat", known);
      if (partId === id)
        part.problem("is the stat itself: a stat can't be part of its own sum");
      else if (
        sumOf.elements.findIndex((other) => other.value === partId) !== i
      )
        part.problem(`lists "${partId}" twice`);
      return partId;
    });
    if (Array.isArray(sumOf.value) && sumOf.value.length === 0)
      sumOf.problem("must list at least one stat");
    return { ...base, sumOf: parts };
  });
  // A sum that comes back to itself through another sum never adds up.
  const byId = new Map(stats.map((s) => [s.id as string, s]));
  const reaches = (from: string, to: string, path: Set<string>): boolean =>
    (byId.get(from)?.sumOf ?? []).some(
      (part) =>
        part === to ||
        (!path.has(part) && reaches(part, to, new Set([...path, part]))),
    );
  stats.forEach((stat, i) => {
    if (
      stat.sumOf?.some(
        (part) => part !== stat.id && reaches(part, stat.id, new Set([part])),
      )
    ) {
      file
        .get("stats")
        .get(i)
        .get("sumOf")
        .problem(`comes back to "${stat.id}" through another stat's sum`);
    }
  });
  return stats;
}

/**
 * A stat's `plusCarried` (schema 1.93): items by id, each with the number it adds to the stat
 * while the player carries it, e.g. its weight in kilos.
 */
function readPlusCarried(field: Field, known: Known): Record<string, number> {
  const per = field.record((amount) => amount.number());
  for (const item of Object.keys(per)) {
    if (!known.item.has(item))
      field.get(item).problem(`"${item}" is not a known item`);
  }
  return per;
}

/**
 * A stat's `notice` (schema 1.87): numbers `from` and `full`, `full` the greater, and the
 * conditions it holds while.
 */
function readNotice(field: Field, known: Known): StatNotice {
  const from = field.get("from").number();
  const full = field.get("full").number();
  if (!(full > from)) field.get("full").problem(`must be more than from (${from})`);
  const when = field.get("when").optional((w) => conditions(w, known));
  return { from, full, ...(when !== undefined && { when }) };
}

function readRankings(file: Field, known: Known): Record<string, Ranking> {
  const rankingIds = new Set<string>();
  const rankings = file.get("rankings").list((ranking): Ranking => {
    const idField = ranking.get("id");
    const id = idField.text();
    if (rankingIds.has(id)) idField.problem("is used by another ranking");
    rankingIds.add(id);
    const entryIds = new Set<string>();
    const list = ranking.get("entries");
    const entries = list.list((entry): RankingEntry => {
      const entryId = entry.get("id");
      const eid = entryId.text();
      if (entryIds.has(eid))
        entryId.problem("is used by another entry of the ranking");
      entryIds.add(eid);
      const character = entry
        .get("character")
        .optional((field) => field.id("character", known.character));
      const player = entry.get("player").optional((field) => field.boolean());
      if (player === true && character !== undefined)
        entry
          .get("character")
          .problem(
            "is left out of the player's entry: an entry is the player or a character, not both",
          );
      return {
        id: eid,
        name: named(entry.get("name").text(), known),
        ...(character !== undefined && { character }),
        ...(player === true && { player }),
        score: readScore(entry.get("score"), known),
      };
    });
    if (Array.isArray(list.value) && entries.length === 0)
      list.problem("must list at least one entry");
    if (entries.filter((entry) => entry.player).length > 1)
      list.problem("may have only one player entry");
    return {
      id: id as RankingId,
      name: named(ranking.get("name").text(), known),
      entries,
    };
  });
  return Object.fromEntries(rankings.map((ranking) => [ranking.id, ranking]));
}

/** An entry's score rows, none of which reads a ranking. */
function readScore(rows: Field, known: Known): ScoreRow[] {
  const score = rows.list((row): ScoreRow => {
    const when = row.get("when").optional((field) => conditions(field, known));
    // A score that read a ranking could read its own.
    if (when?.some(readsRank))
      row.get("when").problem("can't have a rank condition");
    const name = row
      .get("name")
      .optional((field) => named(field.text(), known));
    return {
      ...(when !== undefined && { when }),
      value: readScoreValue(row.get("value"), known),
      ...(name !== undefined && { name }),
    };
  });
  if (Array.isArray(rows.value) && score.length === 0)
    rows.problem("must list at least one score");
  return score;
}

function readScoreValue(field: Field, known: Known): ScoreRow["value"] {
  if (isObject(field.value)) {
    const plus = field.get("plus").optional((f) => f.number());
    return {
      stat: field.get("stat").id("stat", known.stat),
      ...(plus !== undefined && { plus }),
    };
  }
  if (typeof field.value === "number" && Number.isFinite(field.value))
    return field.value;
  field.problem(
    field.present ? "must be a number or { stat, plus }" : "is missing",
  );
  return 0;
}

const readsRank = (condition: Condition): boolean =>
  "rank" in condition ||
  ("not" in condition && readsRank(condition.not)) ||
  ("any" in condition && condition.any.some(readsRank));

function readActs(file: Field, known: Known): Act[] {
  const actIds = new Set<string>();
  const goalIds = new Set<string>();
  const unique = (field: Field, seen: Set<string>, kind: string): string => {
    const id = field.text();
    if (seen.has(id)) field.problem(`is used by another ${kind}`);
    seen.add(id);
    return id;
  };
  const readGoal = (goal: Field): Goal => {
    const id = unique(goal.get("id"), goalIds, "goal") as GoalId;
    const name = goal.get("name").text();
    const note = goal
      .get("note")
      .optional((field) => named(field.text(), known));
    const icon = goal.get("icon").optional((field): GoalIcon => {
      const value = field.text();
      if (
        typeof field.value === "string" &&
        !(GOAL_ICONS as readonly string[]).includes(value)
      ) {
        field.problem(`must be ${GOAL_ICONS.map((k) => `"${k}"`).join(", ")}`);
      }
      return value as GoalIcon;
    });
    const description = goal
      .get("description")
      .optional((field) => named(field.text(), known));
    const goals = goal.get("goals").optional((field) => field.list(readGoal));
    const hidden = goal.get("hidden").optional((field) => field.boolean());
    const opens = goal
      .get("opens")
      .optional((field) => field.list((entry) => entry.id("goal", known.goal)));
    if (opens) actGoals.push({ field: goal.get("opens"), opens });
    const onReach = goal
      .get("onReach")
      .optional((field) =>
        field.list((reaction) =>
          readReaction(reaction, known, [
            "goTo",
            "goBack",
            "enterWorld",
            "converse",
          ]),
        ),
      );
    const ask = goal.get("ask").optional((field): string | false => {
      if (field.value === false) return false;
      if (isString(field.value)) return named(field.text(), known);
      field.problem("must be the words to ask with, or false");
      return false;
    });
    const hints = goal
      .get("hints")
      .optional((field) => readHints(field, known));
    return {
      id,
      name,
      ...(note !== undefined && { note }),
      ...(icon !== undefined && { icon }),
      ...(description !== undefined && { description }),
      ...(goals !== undefined && { goals }),
      ...(hidden !== undefined && { hidden }),
      ...(opens !== undefined && { opens }),
      ...(onReach !== undefined && { onReach }),
      ...(ask !== undefined && { ask }),
      ...(hints !== undefined && { hints }),
    };
  };
  /** Each goal's `opens` in the act being read: they must name goals of that same act. */
  let actGoals: { field: Field; opens: GoalId[] }[] = [];
  const list = file.get("acts");
  const acts = list.list((act): Act => {
    actGoals = [];
    const goals = act.get("goals").list(readGoal);
    const inAct = new Set(goalTreeIds(act.get("goals")));
    for (const { field, opens } of actGoals) {
      opens.forEach((goal, i) => {
        if (known.goal.has(goal) && !inAct.has(goal))
          field
            .get(i)
            .problem(
              `is a goal of another act: a goal opens goals of its own act`,
            );
      });
    }
    if (Array.isArray(act.get("goals").value) && goals.length === 0)
      act.get("goals").problem("must list at least one goal");
    const next = act.get("next").optional((field) => {
      const entries = field.list((entry) => {
        const when = entry.get("when").optional((f) => conditions(f, known));
        return {
          act: entry.get("act").id("act", known.act),
          ...(when !== undefined && { when }),
        };
      });
      if (Array.isArray(field.value) && entries.length === 0)
        field.problem("must list at least one act");
      const last = entries.length - 1;
      if (entries[last]?.when !== undefined) {
        field
          .get(last)
          .get("when")
          .problem(
            "must be left out of the last entry, so finishing the act always starts one",
          );
      }
      return entries;
    });
    const startWith = act.get("startWith").optional((field) => {
      const list = conditions(field, known);
      field.elements.forEach((entry) => startable(entry));
      return list;
    });
    const start = act.get("start").optional((field) => {
      const at = field
        .get("at")
        .optional((f) => f.checked((point) => point.point()));
      return {
        room: field.get("room").id("room", known.room),
        ...(at !== undefined && { at }),
      };
    });
    // What plays as the act begins (schema 1.35): effects as a goal's onReach takes them.
    const onStart = act.get("onStart").optional((field) =>
      readEffects(field, known, (f, effect) => {
        if (
          HOTSPOT_ONLY.some(
            (kind) =>
              kind in effect &&
              !["goTo", "goBack", "enterWorld", "converse"].includes(kind),
          )
        ) {
          f.problem("goes only in a hotspot's interactions");
        }
      }),
    );
    // A look over the view while the act is played (schema 1.64).
    const filter = act.get("filter").optional((field): ActFilter => {
      const value = field.text();
      if (
        typeof field.value === "string" &&
        !(ACT_FILTERS as readonly string[]).includes(value)
      ) {
        field.problem(
          `must be ${ACT_FILTERS.map((f) => `"${f}"`).join(" or ")}`,
        );
      }
      return value as ActFilter;
    });
    return {
      id: unique(act.get("id"), actIds, "act") as ActId,
      name: act.get("name").text(),
      goals,
      ...(next !== undefined && { next }),
      ...(startWith !== undefined && { startWith }),
      ...(start !== undefined && { start }),
      ...(onStart !== undefined && { onStart }),
      ...(filter !== undefined && { filter }),
    };
  });
  if (Array.isArray(list.value) && acts.length === 0)
    list.problem("must list at least one act");
  return acts;
}

function readRoom(room: Field, everywhere: Known): Room {
  const world = room.get("world").id("world", everywhere.world);
  const model = room.get("model").text();
  const label = room.get("label").text();
  const place = room.get("place");
  const verb = place.get("verb").text();
  const name = place.get("name").text();
  const hint = named(room.get("hint").string(), everywhere);
  // The room's floor says what its points are in; every other point of the room follows it.
  const units = roomUnits(room);
  const floor = room
    .get("walkable")
    .checked((field) => field.list((point) => point.point(units)));
  if (floor && !isSimplePolygon(floor))
    room
      .get("walkable")
      .problem(
        "must be a polygon of at least 3 points whose edges do not cross",
      );
  const walkable = floor && isSimplePolygon(floor) ? floor : undefined;
  const camera = room
    .get("camera")
    .optional((field) => readCamera(field, units));
  const music = room.get("music").optional((field) => soundId(field, "music"));
  const ambience = room
    .get("ambience")
    .optional((field) => soundId(field, "ambience"));
  const lighting = room.get("lighting").optional((field) => {
    const name = field.text() as Lighting;
    if (typeof field.value === "string" && !LIGHTINGS.includes(name))
      field.problem(`must be one of ${LIGHTINGS.map((l) => `"${l}"`).join(", ")}`);
    return name;
  });
  const onFloor = (field: Field): FloorPoint => {
    const point = field.checked((f) => f.point(units));
    if (point && walkable && !insidePolygon(point, walkable))
      field.problem("is not on the room's floor");
    return point ?? NOWHERE;
  };
  const start = onFloor(room.get("start"));
  const known: Known = {
    ...everywhere,
    mover: new Set(["player", ...placing(room)]),
    door: new Set(doorsOf(room)),
    hotspot: new Set(
      room
        .get("hotspots")
        .elements.map((entry) => entry.get("id").value)
        .filter(isString),
    ),
    ...(walkable && { floor: walkable }),
    units,
  };

  const seen = new Set<string>();
  const hotspots = room.get("hotspots").list((hotspot): Hotspot => {
    const idField = hotspot.get("id");
    const id = idField.text();
    if (seen.has(id))
      idField.problem("is used by another hotspot in this room");
    seen.add(id);
    const presentWhen = hotspot
      .get("presentWhen")
      .optional((field) => conditions(field, known));
    const names = hotspot
      .get("names")
      .optional((field) =>
        field.list((entry) => ({
          when: conditions(entry.get("when"), known),
          name: entry.get("name").text(),
        })),
      );
    const board = hotspot
      .get("board")
      .optional((field) => field.id("ranking", known.ranking));
    const size = hotspot.get("size").optional(boardSize);
    if (size !== undefined && board === undefined)
      hotspot.get("size").problem("goes only with board");
    const door = hotspot.get("door").optional((field) => {
      if (field.value !== true) field.problem("must be true");
      return true as const;
    });
    const targetValue = hotspot.get("target").value;
    if (door && !(isObject(targetValue) && "node" in targetValue)) {
      hotspot
        .get("door")
        .problem(
          "is a part of the scene that opens: only a hotspot of a part of the scene (node) has one",
        );
    }
    return {
      id: id as HotspotId,
      name: hotspot.get("name").text(),
      verb: hotspot.get("verb").text(),
      target: readTarget(hotspot.get("target"), known),
      walkTo: onFloor(hotspot.get("walkTo")),
      interactions: hotspot
        .get("interactions")
        .list((interaction) => readInteraction(interaction, known)),
      ...(names !== undefined && { names }),
      ...(presentWhen !== undefined && { presentWhen }),
      ...(board !== undefined && { board }),
      ...(size !== undefined && { size }),
      ...(door !== undefined && { door }),
    };
  });

  // Validate `visit.with` group references across hotspots in this room (schema 1.60, #583).
  const placedCharacters = new Set<string>();
  for (const h of hotspots) {
    if ("entity" in h.target && known.character.has(h.target.entity))
      placedCharacters.add(h.target.entity);
  }
  const claimedCompanions = new Map<string, string>();
  const hotspotFields = room.get("hotspots").elements;
  hotspots.forEach((h, hi) => {
    if (!("entity" in h.target) || !h.target.visit?.with) return;
    const withField = hotspotFields[hi]?.get("target").get("visit").get("with");
    h.target.visit.with.forEach((charId, wi) => {
      const entryField = withField?.get(wi);
      if (known.character.has(charId) && !placedCharacters.has(charId)) {
        entryField?.problem(`"${charId}" is not placed in this room`);
      } else if (claimedCompanions.has(charId)) {
        entryField?.problem(
          `"${charId}" is already in another visit group in this room`,
        );
      } else {
        claimedCompanions.set(charId, h.id);
      }
      const companionHotspot = hotspots.find(
        (other) => "entity" in other.target && other.target.entity === charId,
      );
      if (
        companionHotspot &&
        "entity" in companionHotspot.target &&
        companionHotspot.target.visit?.with
      ) {
        entryField?.problem(`"${charId}" already has its own visit.with group`);
      }
    });
  });

  // Two hotspots that place the same character and could be present together draw it twice.
  hotspots.forEach((h, hi) => {
    if (!("entity" in h.target)) return;
    const entity = h.target.entity;
    const earlier = hotspots
      .slice(0, hi)
      .find(
        (other) =>
          "entity" in other.target &&
          other.target.entity === entity &&
          couldBothHold(other.presentWhen ?? [], h.presentWhen ?? []),
      );
    if (earlier)
      hotspotFields[hi]
        ?.get("target")
        .warn(
          `places "${entity}" as hotspot "${earlier.id}" does, and both can be present at once, which draws it twice: use one hotspot (a prompt can offer the choices), or presentWhen conditions that can't both hold`,
        );
  });

  const seatGroups = room.get("seatGroups").optional((list) =>
    list.list((group) => {
      const seats = readSeatList(group);
      return seats;
    }),
  );

  const props = room.get("props").optional((list) => {
    const unconditional = new Set<string>();
    return list.list((entry) => {
      const prop = readRoomProp(entry, known, true);
      if (prop.at && unconditional.has(prop.at))
        entry.get("at").problem(`place "${prop.at}" already has a prop`);
      if (prop.at && prop.presentWhen === undefined) unconditional.add(prop.at);
      return prop;
    });
  });

  const hints = room.get("hints").optional((field) =>
    field.list((entry) => {
      const brief = readBrief(entry, known);
      return { ...brief, text: named(brief.text, everywhere) };
    }),
  );

  // A cutscene may end by leaving the room, as an item's use may.
  const onStart = room
    .get("onStart")
    .optional((field) =>
      field.list((reaction) =>
        readReaction(reaction, known, [
          "goTo",
          "goBack",
          "enterWorld",
          "compose",
          "converse",
        ]),
      ),
    );
  const calls = room.get("calls").optional((field) =>
    field.list((entry): RoomCall => {
      const by = entry.get("by").id("character", known.character);
      const from = entry.get("from");
      const hotspot = from.text();
      if (hotspot && !hotspots.some((h) => h.id === hotspot))
        from.problem(`"${hotspot}" is no hotspot of the room`);
      const say = entry.get("say").list((line) => named(line.text(), everywhere));
      if (say.length === 0) entry.get("say").problem("must have a line");
      const every = entry.get("every").number();
      if (every < 1) entry.get("every").problem("must be at least 1 second");
      const when = entry
        .get("when")
        .optional((list) => conditions(list, known));
      return {
        by,
        from: hotspot as HotspotId,
        say,
        every,
        ...(when !== undefined && { when }),
      };
    }),
  );
  const chatter = room
    .get("chatter")
    .optional((field) => readChatter(field, known, everywhere));
  const creeps = room
    .get("creeps")
    .optional((field) =>
      field.list((entry) => readCreep(entry, hotspots, known)),
    );
  const follows = room
    .get("follows")
    .optional((field) =>
      field.list((entry) => readFollow(entry, hotspots, known, units)),
    );
  return {
    world,
    model,
    label,
    place: { verb, name },
    hint,
    ...(hints !== undefined && { hints }),
    units,
    ...(camera !== undefined && { camera }),
    ...(music !== undefined && { music }),
    ...(ambience !== undefined && { ambience }),
    ...(lighting !== undefined && { lighting }),
    start,
    walkable: floor ?? [],
    hotspots,
    ...(seatGroups !== undefined && { seatGroups }),
    ...(props !== undefined && { props }),
    ...(onStart !== undefined && { onStart }),
    ...(calls !== undefined && { calls }),
    ...(chatter !== undefined && { chatter }),
    ...(creeps !== undefined && { creeps }),
    ...(follows !== undefined && { follows }),
  };
}

/** One of a room's `follows`: one of its characters, standing still otherwise, in a room in metres. */
function readFollow(
  entry: Field,
  hotspots: readonly Hotspot[],
  known: Known,
  units: FloorUnits,
): RoomFollow {
  const field = entry.get("by");
  const by = field.text() as HotspotId;
  const target = hotspots.find((h) => h.id === by)?.target;
  if (by && !target) field.problem(`"${by}" is no hotspot of the room`);
  else if (target && (!("entity" in target) || known.object.has(target.entity)))
    field.problem(`"${by}" places no character`);
  else if (
    target &&
    "entity" in target &&
    (target.patrol || target.visit || target.serves || target.seat || target.seats || target.pose)
  )
    field.problem(
      `"${by}" is on its rounds, seated or in a pose: only one who stands still can follow`,
    );
  if (units !== "metres") entry.problem("only works in a room in metres");
  const when = entry.get("when").optional((list) => conditions(list, known));
  return { by, ...(when !== undefined && { when }) };
}

/** One of a room's `creeps`: two of its characters, the one who creeps standing still otherwise. */
function readCreep(
  entry: Field,
  hotspots: readonly Hotspot[],
  known: Known,
): RoomCreep {
  const character = (key: "by" | "upOn") => {
    const field = entry.get(key);
    const id = field.text();
    const target = hotspots.find((h) => h.id === id)?.target;
    if (id && !target) field.problem(`"${id}" is no hotspot of the room`);
    else if (
      target &&
      (!("entity" in target) || known.object.has(target.entity))
    )
      field.problem(`"${id}" places no character`);
    else if (
      key === "by" &&
      target &&
      "entity" in target &&
      (target.patrol || target.visit || target.serves || target.seat || target.seats || target.pose)
    )
      field.problem(
        `"${id}" is on its rounds, seated or in a pose: only one who stands still can creep`,
      );
    return id as HotspotId;
  };
  const by = character("by");
  const upOn = character("upOn");
  if (by && by === upOn)
    entry.get("upOn").problem("must be another character than by");
  const when = entry.get("when").optional((list) => conditions(list, known));
  return { by, upOn, ...(when !== undefined && { when }) };
}

/**
 * Each patrol's hands (#590): a `putDown` names what the character holds there, and a `putDown`
 * with nothing to put down, or a `pickUp` that would replace what it holds, is warned of. It is
 * the room's check, not the stop's: what is held comes from the stops before, and from what
 * stands where they pick up. A `once` patrol that a routine walks here has the stops after too:
 * an errand is walked round (`errandPatrol`), and a routine's own character may join part way
 * (`pathFrom`). `visited` is the room's hotspots with its routine visitors, who share the path
 * of the errand they walk.
 */
function checkHands(
  roomField: Field,
  room: Room,
  visited: readonly Hotspot[],
): void {
  const fills = placeFills(room);
  const routinePaths = new Set(
    visited.flatMap(({ routine, target }) =>
      routine !== undefined && "entity" in target && target.patrol
        ? [target.patrol.path]
        : [],
    ),
  );
  const hotspotFields = roomField.get("hotspots").elements;
  room.hotspots.forEach(({ target }, hi) => {
    const hotspotField = hotspotFields[hi];
    if (!("entity" in target) || !target.patrol || !hotspotField) return;
    const patrol = routinePaths.has(target.patrol.path)
      ? { path: target.patrol.path }
      : target.patrol;
    const path = hotspotField.get("target").get("patrol").get("path");
    eachCarryingStop(patrol, fills, ({ putDown, pickUp }, held, i, j) => {
      const field =
        j === undefined ? path.get(i) : path.get(i).get("from").get(j);
      const objects = [...held].filter((object) => object !== null);
      if (putDown !== undefined) {
        const putDownField = field.get("putDown");
        const other = objects.find((object) => object !== putDown.object);
        if (other !== undefined)
          putDownField
            .get("object")
            .problem(
              `it may be holding "${other}" here: putDown must name what it holds`,
            );
        else if (objects.length === 0)
          putDownField.warn("its hands are empty here, so it puts nothing down");
      }
      if (pickUp !== undefined && objects.length > 0)
        field
          .get("pickUp")
          .warn(
            `it may still be holding "${objects[0]}" here, which vanishes: put it down or away first`,
          );
    });
  });
}

/** A room's `chatter`: ids unique in it, each between two characters or more, who alone say its lines. */
function readChatter(
  list: Field,
  known: Known,
  everywhere: Known,
): RoomChatter[] {
  const seen = new Set<string>();
  return list.list((entry): RoomChatter => {
    const idField = entry.get("id");
    const id = idField.text();
    if (id && !DEAL_ID.test(id))
      idField.problem("must be letters, digits, - or _ (at most 64)");
    else if (id && seen.has(id))
      idField.problem("is used by another chatter of the room");
    seen.add(id);
    const betweenField = entry.get("between");
    const between: CharacterId[] = [];
    betweenField.list((field) => {
      const character = field.id("character", known.character);
      if (between.includes(character)) field.problem("is listed twice");
      between.push(character);
    });
    if (between.length < 2)
      betweenField.problem("must be two characters or more");
    const when = entry.get("when").optional((field) => conditions(field, known));
    const linesField = entry.get("lines");
    const lines = linesField.list((line) => {
      const byField = line.get("by");
      const by = byField.id("character", known.character);
      if (known.character.has(by) && !between.includes(by))
        byField.problem(`"${by}" is not in the chatter's between`);
      return { by, say: named(line.get("say").text(), everywhere) };
    });
    if (lines.length === 0) linesField.problem("must have a line");
    const once = entry.get("once").optional((field) => field.boolean());
    const everyField = entry.get("everyMs");
    const everyMs = everyField.optional((field) => field.number());
    if (everyMs !== undefined && everyMs < 1_000)
      everyField.problem("must be at least 1000 ms");
    return {
      id,
      between,
      ...(when !== undefined && { when }),
      lines,
      ...(once !== undefined && { once }),
      ...(everyMs !== undefined && { everyMs }),
    };
  });
}

const NODE_TYPES = ["line", "choice", "action", "branch", "improv"] as const;

/**
 * A conversation (docs/CONVERSATIONS.md): its character, its nodes with ids unique in it, an
 * entry and every `next` that name one of them, and its actions' effects, which may leave the
 * room or start another conversation but not pick up, talk or compose.
 */
function readConversation(
  file: Field,
  id: ConversationId,
  known: Known,
): Conversation {
  const nodeIds = known.conversation.get(id) ?? new Set<string>();
  const next = (field: Field): string | null => {
    if (field.value === null) return null;
    const to = field.text();
    if (isString(field.value) && !nodeIds.has(to))
      field.problem(`"${to}" is not a node of this conversation`);
    return to;
  };
  const seen = new Set<string>();
  const nodes = file
    .get("nodes")
    .list((node): DialogueNode => withPlay(node, readNode(node)));
  function readNode(node: Field): DialogueNode {
    const idField = node.get("id");
    const nodeId = idField.text();
    if (seen.has(nodeId))
      idField.problem("is used by another node of this conversation");
    seen.add(nodeId);
    const typeField = node.get("type");
    const type = NODE_TYPES.find((t) => t === typeField.value);
    if (!type)
      typeField.problem(
        typeField.present ? `must be ${NODE_TYPES.join(", ")}` : "is missing",
      );
    switch (type) {
      case "line": {
        const speakerField = node.get("speaker");
        const speaker = speakerField.string();
        if (
          isString(speakerField.value) &&
          speaker !== "player" &&
          !known.character.has(speaker)
        ) {
          speakerField.problem(
            `"${speaker}" is not a known character or "player"`,
          );
        }
        return {
          id: nodeId,
          type,
          speaker: speaker as CharacterId | "player",
          text: named(node.get("text").text(), known),
          next: next(node.get("next")),
          ...bodyOf(node),
        };
      }
      case "choice": {
        const options = node.get("options").list((option): ChoiceOption => {
          const when = option
            .get("when")
            .optional((field) => conditions(field, known));
          const once = option.get("once").optional((field) => field.boolean());
          return {
            text: named(option.get("text").text(), known),
            ...(when !== undefined && { when }),
            ...(once && { once: true as const }),
            next: next(option.get("next")),
          };
        });
        if (Array.isArray(node.get("options").value) && options.length === 0)
          node.get("options").problem("must have at least one option");
        return { id: nodeId, type, options };
      }
      case "action": {
        const effects = readEffects(
          node.get("effects"),
          known,
          (field, effect) => {
            if (["pickUp", "talk", "compose"].some((kind) => kind in effect))
              field.problem("goes only in a hotspot's interactions");
          },
        );
        return { id: nodeId, type, effects, next: next(node.get("next")) };
      }
      case "branch":
        return {
          id: nodeId,
          type,
          if: conditions(node.get("if"), known),
          then: next(node.get("then")),
          else: next(node.get("else")),
        };
      default: {
        const character = file.get("character").value;
        const triggers = new Set(
          file.get("character").present
            ? (known.triggers.get(isString(character) ? character : "") ?? [])
            : [],
        );
        const taken = new Set<string>();
        const outcomes = node.get("outcomes").optional((field) =>
          field.list((outcome): Outcome => {
            const idField = outcome.get("id");
            const id = idField.text();
            if (taken.has(id))
              idField.problem("is used by another outcome of this node");
            else if (triggers.has(id))
              idField.problem("is used by one of the character's triggers");
            taken.add(id);
            const requires = outcome
              .get("requires")
              .optional((f) => conditions(f, known));
            const line = outcome
              .get("line")
              .optional((f) => named(f.text(), known));
            const useItem = outcome
              .get("useItem")
              .optional((f) => f.id("item", known.item));
            const effects = readEffects(
              outcome.get("effects"),
              known,
              (f, effect) => {
                if (
                  ["pickUp", "talk", "compose"].some((kind) => kind in effect)
                )
                  f.problem("goes only in a hotspot's interactions");
              },
            );
            return {
              id,
              when: outcome.get("when").text(),
              ...(requires !== undefined && { requires }),
              ...(line !== undefined && { line }),
              ...(useItem !== undefined && { useItem }),
              effects,
              next: next(outcome.get("next")),
            };
          }),
        );
        const fallback = node
          .get("fallback")
          .optional((field): ImprovFallback => {
            const line = field
              .get("line")
              .optional((f) => named(f.text(), known));
            const effects = field.get("effects").optional((f) =>
              readEffects(f, known, (e, effect) => {
                if (
                  ["pickUp", "talk", "compose"].some((kind) => kind in effect)
                )
                  e.problem("goes only in a hotspot's interactions");
              }),
            );
            const onward = field.get("next").optional((f) => next(f));
            return {
              ...(line !== undefined && { line }),
              ...(effects !== undefined && effects.length > 0 && { effects }),
              ...(onward !== undefined && { next: onward }),
            };
          });
        return {
          id: nodeId,
          type: "improv",
          ...(outcomes !== undefined && outcomes.length > 0 && { outcomes }),
          ...(fallback !== undefined && { fallback }),
        };
      }
    }
  }
  const entry = file.get("entry");
  const entryId = entry.text();
  if (isString(entry.value) && !seen.has(entryId))
    entry.problem(`"${entryId}" is not a node of this conversation`);
  const play = readPlay(file);
  const title = file.get("title").optional((field) => field.text());
  return {
    id,
    character: file.get("character").id("character", known.character),
    ...(title !== undefined && { title }),
    entry: entryId,
    ...(play !== undefined && { play }),
    nodes: Object.fromEntries(nodes.map((n) => [n.id, n])),
  };
}

/** How a conversation, a node or a `converse` plays (docs/CONVERSATIONS.md, "Play modes"), when it says. */
function readPlay(field: Field): PlayMode | undefined {
  const play = field.get("play");
  if (!play.present) return undefined;
  const mode = PLAY_MODES.find((m) => m === play.value);
  if (mode === undefined)
    play.problem(`must be ${PLAY_MODES.map((m) => `"${m}"`).join(", ")}`);
  return mode;
}

/** The node with its own `play`, when it has one. */
function withPlay(field: Field, node: DialogueNode): DialogueNode {
  const play = readPlay(field);
  return play === undefined ? node : { ...node, play };
}

/** What a room's floor points are in: as its floor's first corner is written, else its start; scene pixels by default. */
function roomUnits(room: Field): FloorUnits {
  const first = [
    room.get("walkable").elements[0]?.value,
    room.get("start").value,
  ].find(isObject);
  return first && Object.hasOwn(first, "z") && !Object.hasOwn(first, "y")
    ? "metres"
    : "scene";
}

/** A room's `camera`: it follows the player, within bounds in metres; only a room in metres can follow. */
function readCamera(field: Field, units: FloorUnits): RoomCamera {
  if (!field.object()) return { follow: true };
  const follow = field.get("follow");
  if (follow.value !== true)
    follow.problem(
      "must be true: a room the camera does not follow leaves `camera` out",
    );
  if (units !== "metres")
    field.problem(
      "can follow the player only in a room whose floor is in metres ({x, z})",
    );
  const bounds = field.get("bounds").optional((b) => {
    if (!b.object()) return undefined;
    const minX = b.get("minX").number();
    const maxX = b.get("maxX").number();
    if (minX > maxX) b.get("maxX").problem("must not be less than minX");
    const minZ = b.get("minZ").optional((f) => f.number());
    const maxZ = b.get("maxZ").optional((f) => f.number());
    if ((minZ === undefined) !== (maxZ === undefined))
      b.problem("must give both minZ and maxZ, or neither");
    if (minZ !== undefined && maxZ !== undefined && minZ > maxZ)
      b.get("maxZ").problem("must not be less than minZ");
    return {
      minX,
      maxX,
      ...(minZ !== undefined && maxZ !== undefined && { minZ, maxZ }),
    };
  });
  return { follow: true, ...(bounds && { bounds }) };
}

const TARGETS = kindsOf<HotspotTarget>()(["entity", "node"]);

/**
 * A character or prop stands anywhere on the room's 3D floor (the asset validators check that),
 * walkable or not: a shopkeeper behind a counter, where the player can't go.
 */
function readTarget(target: Field, known: Known): HotspotTarget {
  const kind = kindOf(target, TARGETS);
  if (kind !== "entity")
    return { node: kind === "node" ? target.get("node").text() : "" };
  const entity = target.get("entity");
  const id = entity.text();
  if (
    isString(entity.value) &&
    !known.character.has(id) &&
    !known.object.has(id)
  ) {
    entity.problem(`"${id}" is not a known character or object`);
  }
  const at = target.get("at").checked((f) => f.point(known.units)) ?? NOWHERE;
  const patrol = target
    .get("patrol")
    .optional((field) => readPatrol(field, known));
  const poseField = target.get("pose");
  const pose = poseField.optional((f) => POSES.find((p) => p === f.value));
  if (poseField.present && pose === undefined)
    poseField.problem(`must be ${POSES.join(" or ")}`);
  if (pose !== undefined && known.object.has(id) && !known.character.has(id)) {
    poseField.problem(
      "is how a character rests: only a hotspot that places a character has one",
    );
  }
  const seat = target.get("seat").optional(readSeat);
  if (seat !== undefined && known.object.has(id) && !known.character.has(id)) {
    target
      .get("seat")
      .problem(
        "is where a character sits: only a hotspot that places a character has one",
      );
  } else if (
    seat !== undefined &&
    pose !== undefined &&
    pose !== "sit" &&
    !isSeatedClip(pose)
  ) {
    target.get("seat").problem(`is sat on, so not with the pose ${pose}`);
  }
  const seats = target.get("seats").optional(readSeatList);
  if (seats !== undefined && known.object.has(id) && !known.character.has(id)) {
    target
      .get("seats")
      .problem(
        "is where a character sits: only a hotspot that places a character has one",
      );
  } else if (seats !== undefined && seat !== undefined) {
    target.get("seats").problem("use either seat or seats, not both");
  } else if (
    seats !== undefined &&
    pose !== undefined &&
    pose !== "sit" &&
    !isSeatedClip(pose)
  ) {
    target.get("seats").problem(`is sat on, so not with the pose ${pose}`);
  }
  const clipField = target.get("clip");
  const clip = clipField.optional(
    (f) => SEATED_CLIPS.find((c) => c === f.value) as SeatedClip | undefined,
  );
  if (clipField.present && clip === undefined) {
    clipField.problem(`must be ${SEATED_CLIPS.join(" or ")}`);
  } else if (
    clip !== undefined &&
    known.object.has(id) &&
    !known.character.has(id)
  ) {
    clipField.problem(
      "is how a seated character acts: only a hotspot that places a character has one",
    );
  } else if (
    clip !== undefined &&
    seat === undefined &&
    seats === undefined &&
    pose !== "sit"
  ) {
    clipField.problem(
      'goes only on a seated placement (with seat, seats, or pose "sit")',
    );
  } else if (clip !== undefined && pose !== undefined && pose !== "sit") {
    clipField.problem(`cannot be combined with pose "${pose}"`);
  }
  if (
    patrol !== undefined &&
    known.object.has(id) &&
    !known.character.has(id)
  ) {
    target
      .get("patrol")
      .problem(
        "is a character's rounds: only a hotspot that places a character has one",
      );
  }
  const serves = target
    .get("serves")
    .optional((field) => readServes(field, known));
  if (
    serves !== undefined &&
    known.object.has(id) &&
    !known.character.has(id)
  ) {
    target
      .get("serves")
      .problem(
        "is how a server serves tables: only a hotspot that places a character has one",
      );
  } else if (serves !== undefined && patrol !== undefined) {
    target.get("serves").problem("replaces fixed rounds, so not with patrol");
  }
  const visit = target
    .get("visit")
    .optional((field) => readVisit(field, known, id));
  if (visit !== undefined && known.object.has(id) && !known.character.has(id)) {
    target
      .get("visit")
      .problem(
        "is a character's coming and going: only a hotspot that places a character has one",
      );
  }
  const via = target.get("via").optional((field) => readDoor(field, known));
  if (via !== undefined && known.object.has(id) && !known.character.has(id)) {
    target
      .get("via")
      .problem(
        "is the door a character comes and goes by: only a hotspot that places a character has one",
      );
  }
  // Anywhere on the room's 3D floor, as `at` is (the asset validators check that): a stage too.
  const facesField = target.get("faces");
  const faces = facesField.optional(
    (f): Facing =>
      f.value === "camera"
        ? "camera"
        : typeof f.value === "string"
          ? NOWHERE
          : (f.checked((p) => p.point(known.units)) ?? NOWHERE),
  );
  if (typeof facesField.value === "string" && facesField.value !== "camera") {
    facesField.problem('must be a floor point or "camera"');
  }
  if (faces !== undefined && known.object.has(id) && !known.character.has(id)) {
    facesField.problem(
      "is where a character looks: only a hotspot that places a character has one",
    );
  }
  // On an object, `place` is the table or shelf it stands on (schema 1.71).
  const place = target.get("place").optional(readPlace);
  const stateField = target.get("state");
  const state = stateField.optional(readPropState);
  if (
    state !== undefined &&
    !(known.object.has(id) && !known.character.has(id))
  ) {
    stateField.problem(
      "is the state an object shows: only a hotspot that places an object has one",
    );
  }
  const orders = readOrders(
    target,
    known,
    seat !== undefined || seats !== undefined || place !== undefined,
  );
  if (
    orders.orders !== undefined &&
    known.object.has(id) &&
    !known.character.has(id)
  ) {
    target
      .get("orders")
      .problem(
        "is what a customer orders: only a hotspot that places a character has one",
      );
  }
  // What a character has on (schema 1.97): its `worn_<item>` nodes, each while its `when` holds.
  const wearsField = target.get("wears");
  const wears = wearsField.optional((f) =>
    f.list((worn) => {
      const item = worn.get("item").id("item", known.item);
      const when = worn.get("when").optional((w) => conditions(w, known));
      return { item, ...(when !== undefined && { when }) };
    }),
  );
  if (wears !== undefined && !known.character.has(id))
    wearsField.problem(
      "is what a character has on: only a hotspot that places a character has one",
    );
  return {
    entity: id as CharacterId | ObjectId,
    at,
    ...(patrol !== undefined && { patrol }),
    ...(wears !== undefined && { wears }),
    ...(serves !== undefined && { serves }),
    ...(seat !== undefined && { seat }),
    ...(seats !== undefined && { seats }),
    ...(pose !== undefined && { pose }),
    ...(clip !== undefined && { clip }),
    ...(visit !== undefined && { visit }),
    ...(via !== undefined && { via }),
    ...(faces !== undefined && { faces }),
    ...(place !== undefined && { place }),
    ...(state !== undefined && { state }),
    ...(orders.orders !== undefined && { orders: orders.orders }),
    ...(orders.consumeMs !== undefined && { consumeMs: orders.consumeMs }),
  };
}

/** A line's `gesture` and `mood` (schema 1.42): what its speaker does as it says it, and how it feels. */
function bodyOf(line: Field): { gesture?: Gesture; mood?: Mood } {
  const gesture = line.get("gesture").optional((field) => {
    const name = field.text() as Gesture;
    if (typeof field.value === "string" && !GESTURES.includes(name))
      field.problem(
        `must be one of ${GESTURES.map((g) => `"${g}"`).join(", ")}`,
      );
    return name;
  });
  const mood = line.get("mood").optional((field) => {
    const name = field.text() as Mood;
    if (typeof field.value === "string" && !MOODS.includes(name))
      field.problem(`must be one of ${MOODS.map((m) => `"${m}"`).join(", ")}`);
    return name;
  });
  return {
    ...(gesture !== undefined && { gesture }),
    ...(mood !== undefined && { mood }),
  };
}

/** A door hotspot of the room (`door: true`, schema 1.40), by its id. */
function readDoor(field: Field, known: Known): HotspotId {
  const door = field.text();
  if (typeof field.value === "string" && !known.door.has(door))
    field.problem(`"${door}" is not a door hotspot (door: true) of the room`);
  return door as HotspotId;
}

/** A character's coming and going: where it comes in from, in the room's units, times of no less than 0 ms, and optional `with` group companions. */
function readVisit(
  field: Field,
  known: Known,
  selfId?: string,
): Visit | undefined {
  if (!field.object()) return undefined;
  // Where it comes in: a floor point, or a door of the room (schema 1.40).
  const via = field.get("via").optional((f) => readDoor(f, known));
  const from =
    via !== undefined
      ? field
          .get("from")
          .optional((f) => f.checked((p) => p.point(known.units)) ?? NOWHERE)
      : (field.get("from").checked((f) => f.point(known.units)) ?? NOWHERE);
  const times: { stayMs?: number; awayMs?: number } = {};
  for (const key of ["stayMs", "awayMs"] as const) {
    const ms = field.get(key).optional((f) => f.number());
    if (ms !== undefined && ms < 0)
      field.get(key).problem("must not be less than 0");
    if (ms !== undefined) times[key] = ms;
  }
  const withField = field.get("with");
  const companions = withField.optional((list) => {
    const seen = new Set<string>();
    const ids = list.list((entry) => {
      const charId = entry.id("character", known.character);
      if (selfId !== undefined && charId === selfId)
        entry.problem("cannot include the visiting character itself");
      else if (seen.has(charId)) entry.problem(`lists "${charId}" twice`);
      seen.add(charId);
      return charId;
    });
    if (Array.isArray(list.value) && ids.length === 0)
      list.problem("must list at least one character");
    return ids;
  });
  return {
    ...(from !== undefined && { from }),
    ...(via !== undefined && { via }),
    ...times,
    ...(companions !== undefined && { with: companions }),
  };
}

/** A non-empty list of unique seat ids (schema 1.60, #583). */
function readSeatList(field: Field): SeatId[] {
  const seen = new Set<string>();
  const seats = field.list((entry) => {
    const id = readSeat(entry);
    if (id && seen.has(id)) entry.problem(`lists seat "${id}" twice`);
    if (id) seen.add(id);
    return id;
  });
  if (Array.isArray(field.value) && seats.length === 0)
    field.problem("must list at least one seat");
  return seats;
}

/** One point or stop in a patrol path or pool's `from` list. */
function readPatrolPoint(point: Field, known: Known): PatrolPoint {
  return isObject(point.value) && Object.hasOwn(point.value, "at")
    ? readPatrolStop(point, known)
    : // Anywhere on the room's 3D floor, as `at` is (the asset validators check that): behind a
      // counter too, where the player can't walk.
      (point.checked((f) => f.point(known.units)) ?? NOWHERE);
}

/** A seeded `{ pick, from, heldStates? }` stop pool inside a patrol or errand (schema 1.60, #583). */
function readPatrolPool(field: Field, known: Known): PatrolPool {
  const pickField = field.get("pick");
  const pick = pickField.number();
  if (
    typeof pickField.value === "number" &&
    (!Number.isInteger(pick) || pick < 1)
  ) {
    pickField.problem("must be a whole number of at least 1");
  }
  const fromField = field.get("from");
  const from =
    fromField.checked((list) =>
      list.list((point) => readPatrolPoint(point, known)),
    ) ?? [];
  if (
    fromField.present &&
    Array.isArray(fromField.value) &&
    from.length === 0
  ) {
    fromField.problem("must have at least one stop to pick from");
  } else if (
    typeof pickField.value === "number" &&
    Number.isInteger(pick) &&
    pick > from.length &&
    from.length > 0
  ) {
    pickField.problem(
      `cannot pick ${pick} from only ${from.length} stop${from.length === 1 ? "" : "s"}`,
    );
  }
  const heldStatesField = field.get("heldStates");
  const heldStates = heldStatesField.optional((list) => {
    const states = list.list((entry) => readPropState(entry));
    if (Array.isArray(list.value) && states.length === 0)
      list.problem("must list at least one prop state");
    return states;
  });
  return { pick, from, ...(heldStates !== undefined && { heldStates }) };
}

/**
 * A character's rounds (or one-shot errand with `once: true`): at least one point, stop or
 * `{ pick, from }` pool, in the room's units, a pause of no less than 0 ms, and a clip it may play there.
 */
function readPatrol(field: Field, known: Known): Patrol | undefined {
  if (!field.object()) return undefined;
  const pathField = field.get("path");
  const path: PatrolEntry[] =
    pathField.checked((list) =>
      list.list(
        (entry): PatrolEntry =>
          isObject(entry.value) &&
          (Object.hasOwn(entry.value, "pick") ||
            Object.hasOwn(entry.value, "from"))
            ? readPatrolPool(entry, known)
            : readPatrolPoint(entry, known),
      ),
    ) ?? [];
  if (
    pathField.present &&
    Array.isArray(pathField.value) &&
    pathField.value.length === 0
  ) {
    pathField.problem("must have at least one point to walk to");
  }
  const onceField = field.get("once");
  const once = onceField.optional((f) => {
    if (f.value !== true) f.problem("must be true");
    return true as const;
  });
  const pauseMs = field.get("pauseMs").optional((f) => f.number());
  if (pauseMs !== undefined && pauseMs < 0)
    field.get("pauseMs").problem("must not be less than 0");
  const clip = readPatrolClip(field.get("clip"));
  return {
    path,
    ...(once !== undefined && { once }),
    ...(pauseMs !== undefined && { pauseMs }),
    ...(clip !== undefined && { clip }),
  };
}

/** Queue config on a patrol/errand stop (`queue: true` or `{ id?, spacing?, max?, behind?, cashier?, cashierClip? }`, schema 1.60). */
function readQueue(field: Field, known: Known): true | QueueConfig {
  if (field.value === true) return true;
  if (!field.object()) return true;
  const id = field.get("id").optional((f) => f.text());
  const spacingField = field.get("spacing");
  const spacing = spacingField.optional((f) => {
    const value = f.number();
    if (typeof f.value === "number" && !(value > 0))
      f.problem("must be more than 0");
    return value;
  });
  const maxField = field.get("max");
  const max = maxField.optional((f) => {
    const value = f.number();
    if (
      typeof f.value === "number" &&
      (!Number.isInteger(value) || value < 1)
    ) {
      f.problem("must be a whole number of at least 1");
    }
    return value;
  });
  const behindField = field.get("behind");
  const behind = behindField.optional((f) => {
    const pt = f.checked((p) => p.point(known.units)) ?? NOWHERE;
    if (Math.hypot(pt.x, pt.y) < 1e-6)
      f.problem("must be a non-zero direction");
    return pt;
  });
  const cashier = field
    .get("cashier")
    .optional((f) => f.id("character", known.character));
  const cashierClipField = field.get("cashierClip");
  const cashierClip = readPatrolClip(cashierClipField);
  if (cashierClip !== undefined && cashier === undefined) {
    cashierClipField.problem("goes only with cashier");
  }
  return {
    ...(id !== undefined && { id }),
    ...(spacing !== undefined && { spacing }),
    ...(max !== undefined && { max }),
    ...(behind !== undefined && { behind }),
    ...(cashier !== undefined && { cashier }),
    ...(cashierClip !== undefined && { cashierClip }),
  };
}

/** A stop of a character's rounds: its point, its own clip, and an object it picks up, puts down or changes state on there. */
function readPatrolStop(field: Field, known: Known): PatrolStop {
  const at = field.get("at").checked((f) => f.point(known.units)) ?? NOWHERE;
  const clip = readPatrolClip(field.get("clip"));
  // Anywhere on the room's 3D floor, as a placement's `faces` (the asset validators check that).
  const facesField = field.get("faces");
  const faces = facesField.optional(
    (f): Facing =>
      f.value === "camera"
        ? "camera"
        : typeof f.value === "string"
          ? NOWHERE
          : (f.checked((p) => p.point(known.units)) ?? NOWHERE),
  );
  if (typeof facesField.value === "string" && facesField.value !== "camera")
    facesField.problem('must be a floor point or "camera"');
  const holdField = field.get("hold");
  let hold: ObjectId | HeldProp | undefined;
  if (holdField.present) {
    if (isObject(holdField.value)) {
      const extra = Object.keys(holdField.value).filter(
        (key) => key !== "object" && key !== "state",
      );
      if (extra.length > 0)
        holdField.problem(
          `unknown field "${extra[0]}"; expected only "object" and "state"`,
        );
      const object = holdField.get("object").id("object", known.object);
      const heldState = holdField.get("state").optional(readPropState);
      hold =
        heldState !== undefined ? { object, state: heldState } : { object };
    } else {
      hold = holdField.id("object", known.object);
    }
  }
  const stateField = field.get("state");
  const state = stateField.optional(readPropState);
  if (state !== undefined) {
    if (hold === undefined) stateField.problem("goes only with hold");
    else if (typeof hold === "object" && hold.state !== undefined) {
      stateField.problem("use either hold.state or state, not both");
    }
  }
  const seat = field.get("seat").optional(readSeat);
  if (seat !== undefined && clip !== undefined && !isSeatedClip(clip)) {
    field.get("seat").problem("sits there, so not at a stop with a clip");
  }
  const seats = field.get("seats").optional(readSeatList);
  if (seats !== undefined && seat !== undefined) {
    field.get("seats").problem("use either seat or seats, not both");
  } else if (seats !== undefined && clip !== undefined && !isSeatedClip(clip)) {
    field.get("seats").problem("sits there, so not at a stop with a clip");
  }
  const pauseMsField = field.get("pauseMs");
  const pauseMs = pauseMsField.optional((f) => f.number());
  if (pauseMs !== undefined && pauseMs < 0)
    pauseMsField.problem("must not be less than 0");
  const place = field.get("place").optional(readPlace);
  const orders = readOrders(
    field,
    known,
    seat !== undefined || seats !== undefined || place !== undefined,
  );
  const putAwayField = field.get("putAway");
  if (putAwayField.present && putAwayField.value !== true)
    putAwayField.problem("must be true");
  else if (putAwayField.present && hold !== undefined) {
    putAwayField.problem(
      "puts away what it holds, so not at a stop that holds something",
    );
  }
  const putDownField = field.get("putDown");
  const putDown = putDownField.optional((f) => readRoomProp(f, known, false));
  const pickUpField = field.get("pickUp");
  const pickUp = pickUpField.optional(readPlace);
  if (
    putDown !== undefined &&
    (hold !== undefined || putAwayField.present || pickUp !== undefined)
  ) {
    putDownField.problem(
      "puts down what it holds, so not at a stop that also holds, picks up or puts away",
    );
  }
  if (pickUp !== undefined && (hold !== undefined || putAwayField.present)) {
    pickUpField.problem(
      "picks up a prop, so not at a stop that also holds or puts away",
    );
  }
  const heldStateField = field.get("heldState");
  const heldState = heldStateField.optional((f): PropState | "next" =>
    f.value === "next" ? "next" : readPropState(f),
  );
  if (
    heldState !== undefined &&
    (putAwayField.present || putDown !== undefined)
  ) {
    heldStateField.problem(
      "changes the held object state, so not at a stop that puts it away or down",
    );
  }
  const queueField = field.get("queue");
  const queue = queueField.optional((f) => readQueue(f, known));
  if (queue !== undefined && (seat !== undefined || seats !== undefined)) {
    queueField.problem("cannot be combined with seat or seats");
  }
  const counterpart = field
    .get("counterpart")
    .optional((f): StopCounterpart => {
      if (!f.object()) return { character: "" as CharacterId, clip: "take" };
      const character = f.get("character").id("character", known.character);
      const cpClipField = f.get("clip");
      const cpClip = readPatrolClip(cpClipField);
      if (!cpClipField.present) cpClipField.problem("is missing");
      return { character, clip: cpClip ?? "take" };
    });
  const propState = field.get("propState").optional((f): PropStateChange => {
    if (!f.object()) return { state: "", at: "" };
    return { state: readPropState(f.get("state")), at: readPlace(f.get("at")) };
  });
  return {
    at,
    ...(clip !== undefined && { clip }),
    ...(faces !== undefined && { faces }),
    ...(seat !== undefined && { seat }),
    ...(seats !== undefined && { seats }),
    ...(pauseMs !== undefined && { pauseMs }),
    ...(place !== undefined && { place }),
    ...(orders.orders !== undefined && { orders: orders.orders }),
    ...(orders.consumeMs !== undefined && { consumeMs: orders.consumeMs }),
    ...(hold !== undefined && { hold }),
    ...(state !== undefined && { state }),
    ...(heldState !== undefined && { heldState }),
    ...(queue !== undefined && { queue }),
    ...(counterpart !== undefined && { counterpart }),
    ...(putAwayField.value === true && { putAway: true as const }),
    ...(putDown !== undefined && { putDown }),
    ...(pickUp !== undefined && { pickUp }),
    ...(propState !== undefined && { propState }),
  };
}

/** Customer `orders` and `consumeMs` on a character placement or patrol stop (schema 1.59, #582). */
function readOrders(
  field: Field,
  known: Known,
  hasPlace: boolean,
): { orders?: ObjectId[]; consumeMs?: number } {
  const ordersField = field.get("orders");
  const orders = ordersField.optional((list) =>
    list.list((item) => item.id("object", known.object)),
  );
  if (
    ordersField.present &&
    Array.isArray(ordersField.value) &&
    ordersField.value.length === 0
  ) {
    ordersField.problem("must have at least one object id");
  }
  if (orders !== undefined && !hasPlace) {
    ordersField.problem(
      "requires seat or place so the server knows which place to serve",
    );
  }
  const consumeField = field.get("consumeMs");
  const consumeMs = consumeField.optional((f) => {
    const value = f.number();
    if (typeof f.value === "number" && !(value > 0))
      f.problem("must be more than 0");
    return value;
  });
  if (consumeMs !== undefined && orders === undefined) {
    consumeField.problem("goes only with orders");
  }
  return {
    ...(orders !== undefined && { orders }),
    ...(consumeMs !== undefined && { consumeMs }),
  };
}

/** A service station (`from` or `back`) of `serves`: a bare `PlaceId` or `{ at, place?, faces? }` (schema 1.59, #582). */
function readServicePoint(field: Field, known: Known): ServicePoint {
  if (typeof field.value === "string") return readPlace(field);
  if (!field.object()) return "";
  const at = field.get("at").checked((f) => f.point(known.units)) ?? NOWHERE;
  const place = field.get("place").optional(readPlace);
  const facesField = field.get("faces");
  const faces = facesField.optional(
    (f): Facing =>
      f.value === "camera"
        ? "camera"
        : typeof f.value === "string"
          ? NOWHERE
          : (f.checked((p) => p.point(known.units)) ?? NOWHERE),
  );
  if (typeof facesField.value === "string" && facesField.value !== "camera") {
    facesField.problem('must be a floor point or "camera"');
  }
  return {
    at,
    ...(place !== undefined && { place }),
    ...(faces !== undefined && { faces }),
  };
}

/** One entry of `serves.tables`: a bare `PlaceId` or `{ place, at, faces? }` (schema 1.59, #582). */
function readServiceTable(field: Field, known: Known): ServiceTable {
  if (typeof field.value === "string") return readPlace(field);
  if (!field.object()) return "";
  const place = readPlace(field.get("place"));
  const at = field.get("at").checked((f) => f.point(known.units)) ?? NOWHERE;
  const facesField = field.get("faces");
  const faces = facesField.optional(
    (f): Facing =>
      f.value === "camera"
        ? "camera"
        : typeof f.value === "string"
          ? NOWHERE
          : (f.checked((p) => p.point(known.units)) ?? NOWHERE),
  );
  if (typeof facesField.value === "string" && facesField.value !== "camera") {
    facesField.problem('must be a floor point or "camera"');
  }
  return {
    place,
    at,
    ...(faces !== undefined && { faces }),
  };
}

/** Table or bar service configuration (`serves`, schema 1.59, #582). */
function readServes(field: Field, known: Known): Serves | undefined {
  if (!field.object()) return undefined;
  const from = readServicePoint(field.get("from"), known);
  const tablesField = field.get("tables");
  const tables =
    tablesField.checked((list) =>
      list.list((entry) => readServiceTable(entry, known)),
    ) ?? [];
  if (
    tablesField.present &&
    Array.isArray(tablesField.value) &&
    tablesField.value.length === 0
  ) {
    tablesField.problem("must have at least one table place");
  }
  const seen = new Set<PlaceId>();
  tables.forEach((entry, i) => {
    const place = serviceTablePlace(entry);
    if (!place) return;
    if (seen.has(place)) {
      tablesField.elements[i]?.problem(
        `place "${place}" is listed more than once`,
      );
    }
    seen.add(place);
  });
  const back = field.get("back").optional((f) => readServicePoint(f, known));
  const tray = field.get("tray").optional((f) => f.id("object", known.object));
  const capacityField = field.get("capacity");
  const capacity = capacityField.optional((f) => {
    const value = f.number();
    if (
      typeof f.value === "number" &&
      (!Number.isInteger(value) || value < 1)
    ) {
      f.problem("must be a whole number of at least 1");
    }
    return value;
  });
  return {
    from,
    tables,
    ...(back !== undefined && { back }),
    ...(tray !== undefined && { tray }),
    ...(capacity !== undefined && { capacity }),
  };
}

/**
 * A seat of the room's scene, by the `<id>` of its `seat_<id>` node (schema 1.39): the asset
 * validators check the room's scene has it.
 */
function readSeat(field: Field): string {
  const seat = field.text();
  if (
    typeof field.value === "string" &&
    !/^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(seat)
  ) {
    field.problem(
      "must be the id of a seat of the scene: the <id> of its seat_<id> node",
    );
  }
  return seat;
}

/**
 * A place of the room's scene, by the `<id>` of its `place_<id>` node (schema 1.45, #581): the
 * asset validators check the room's scene has it.
 */
function readPlace(field: Field): PlaceId {
  const place = field.text();
  if (
    typeof field.value === "string" &&
    !/^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(place)
  ) {
    field.problem(
      "must be the id of a place of the scene: the <id> of its place_<id> node",
    );
  }
  return place;
}

/**
 * A prop state name, by the `<name>` of its `state_<name>` child node (schema 1.45, #581): the
 * asset validators check the object's model has it.
 */
function readPropState(field: Field): PropState {
  const state = field.text();
  if (
    typeof field.value === "string" &&
    !/^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(state)
  ) {
    field.problem(
      "must be the name of a prop state: the <name> of its state_<name> node",
    );
  }
  return state;
}

/** A prop placed on a place of a room (`Room.props` or `PatrolStop.putDown`, schema 1.45, #581; `presentWhen` schema 1.56, #598). */
function readRoomProp(
  field: Field,
  known: Known,
  allowPresentWhen = false,
): RoomProp {
  if (!field.object()) return { object: "" as ObjectId, at: "" };
  const object = field.get("object").id("object", known.object);
  const at = readPlace(field.get("at"));
  const state = field.get("state").optional(readPropState);
  const becomes = field.get("becomes").optional(readPropState);
  const afterMsField = field.get("afterMs");
  const afterMs = afterMsField.optional((f) => {
    const value = f.number();
    if (typeof f.value === "number" && !(value > 0))
      f.problem("must be more than 0");
    return value;
  });
  if (becomes !== undefined && !afterMsField.present)
    afterMsField.problem("is required with becomes");
  else if (afterMsField.present && becomes === undefined)
    afterMsField.problem("goes only with becomes");
  const presentWhenField = field.get("presentWhen");
  const presentWhen = allowPresentWhen
    ? presentWhenField.optional((f) => conditions(f, known))
    : undefined;
  if (!allowPresentWhen && presentWhenField.present) {
    presentWhenField.problem("goes only on a room's props");
  }
  return {
    object,
    at,
    ...(state !== undefined && { state }),
    ...(becomes !== undefined && { becomes }),
    ...(afterMs !== undefined && { afterMs }),
    ...(presentWhen !== undefined && { presentWhen }),
  };
}

/** A clip a character on its rounds plays at a point, when it gives one. */
function readPatrolClip(field: Field): PatrolClip | undefined {
  const clip = field.optional((f) => PATROL_CLIPS.find((c) => c === f.value));
  if (field.present && clip === undefined)
    field.problem(`must be ${PATROL_CLIPS.join(" or ")}`);
  return clip;
}

function readInteraction(interaction: Field, known: Known): Interaction {
  const verbField = interaction.get("verb");
  const verb = VERBS.find((v) => v === verbField.value);
  if (!verb)
    verbField.problem(
      verbField.present ? `must be ${VERBS.join(", ")}` : "is missing",
    );
  const item = interaction
    .get("item")
    .optional((field) => field.id("item", known.item));
  if (item !== undefined && verb !== "use")
    interaction.get("item").problem("goes only with the use verb");
  if (item === undefined && verb === "use")
    interaction.get("item").problem("is missing");
  const when = interaction
    .get("when")
    .optional((field) => conditions(field, known));
  const clip = interaction.get("clip").optional((field) => {
    const name = field.text() as InteractClip;
    if (typeof field.value === "string" && !INTERACT_CLIPS.includes(name)) {
      field.problem(
        `must be one of ${INTERACT_CLIPS.map((c) => `"${c}"`).join(", ")}`,
      );
    }
    return name;
  });
  return {
    verb: verb ?? "look",
    ...(item !== undefined && { item }),
    ...(when !== undefined && { when }),
    ...(clip !== undefined && { clip }),
    effects: readEffects(interaction.get("effects"), known),
  };
}

/** Every key of every member of the union `U`. */
type KeyOf<U> = U extends unknown ? keyof U : never;
/** The members of the union `U` with none of the keys `K`. */
type Unnamed<U, K> = U extends unknown
  ? Extract<keyof U, K> extends never
    ? U
    : never
  : never;

/**
 * `kinds`, the keys that tell the members of the union `U` apart in content JSON, checked against
 * it: while a member has none of them, the call fails to compile and names that member.
 */
function kindsOf<U>() {
  return <const K extends KeyOf<U>>(
    kinds: readonly K[],
    ..._: [Unnamed<U, K>] extends [never] ? [] : [missing: Unnamed<U, K>]
  ): readonly K[] => kinds;
}

/** The one key from `kinds` that says what a target, condition or effect is. */
function kindOf<K extends string>(
  field: Field,
  kinds: readonly K[],
): K | undefined {
  const { value } = field;
  if (!field.object() || !isObject(value)) return undefined;
  const found = kinds.filter((kind) => Object.hasOwn(value, kind));
  if (found.length === 1) return found[0];
  field.problem(`must have exactly one of ${kinds.join(", ")}`);
  return undefined;
}

/**
 * An act's `startWith` condition is one a new game can begin with: never a goal, shown, act or
 * world condition, which would move the game onto another act or need an item's use.
 */
function startable(condition: Field): void {
  if (!isObject(condition.value)) return;
  if ("not" in condition.value) return startable(condition.get("not"));
  if ("any" in condition.value) {
    condition.get("any").elements.forEach((entry) => startable(entry));
    return;
  }
  for (const kind of ["goal", "shown", "act", "world"])
    if (kind in condition.value)
      condition
        .get(kind)
        .problem(
          "can't be in an act's startWith: a game starts in this act with nothing of an act's goals",
        );
  if (
    "ago" in condition.value &&
    isObject(condition.value.ago) &&
    "shown" in condition.value.ago
  ) {
    condition
      .get("ago")
      .get("shown")
      .problem(
        "can't be in an act's startWith: a game starts in this act with nothing of an act's goals",
      );
  }
}

/** `inWorld`: `world` conditions are allowed, as only an item's `onUse` knows the world it is used in. */
function conditions(list: Field, known: Known, inWorld = false): Condition[] {
  return list.list((condition) => readCondition(condition, known, inWorld));
}

export const CONDITIONS = kindsOf<Condition>()([
  "has",
  "wearing",
  "pickedUp",
  "gathered",
  "flag",
  "stat",
  "highest",
  "act",
  "goal",
  "shown",
  "visited",
  "world",
  "known",
  "talked",
  "named",
  "inBand",
  "bandHas",
  "bandSize",
  "bandNamed",
  "songs",
  "rank",
  "ago",
  "week",
  "day",
  "showNight",
  "dayOver",
  "ran",
  "any",
  "not",
]);

const AGO_TARGETS = kindsOf<AgoTarget>()(["flag", "talked", "shown"]);

function readCondition(
  condition: Field,
  known: Known,
  inWorld: boolean,
): Condition {
  switch (kindOf(condition, CONDITIONS)) {
    case "has":
      return { has: condition.get("has").id("item", known.item) };
    case "wearing":
      return { wearing: condition.get("wearing").id("item", known.item) };
    case "pickedUp":
      return { pickedUp: condition.get("pickedUp").id("item", known.item) };
    case "gathered":
      return { gathered: condition.get("gathered").text() };
    case "flag": {
      const is = condition.get("is").optional((field) => field.flagValue());
      return {
        flag: condition.get("flag").text(),
        ...(is !== undefined && { is }),
      };
    }
    case "stat": {
      const atLeast = condition.get("atLeast");
      return {
        stat: condition.get("stat").id("stat", known.stat),
        atLeast: isObject(atLeast.value)
          ? readStatOffset(atLeast, known)
          : atLeast.number(),
      };
    }
    case "highest": {
      const highest = condition.get("highest").id("stat", known.stat);
      const among = condition.get("among");
      among.list(() => null);
      const ids = among.elements.map((field, i) => {
        const id = field.id("stat", known.stat);
        if (among.elements.findIndex((other) => other.value === id) !== i)
          field.problem(`lists "${id}" twice`);
        return id;
      });
      if (Array.isArray(among.value) && among.value.length < 2)
        among.problem("must list at least two stats to compare");
      if (Array.isArray(among.value) && !ids.includes(highest))
        among.problem(`must include "${highest}", the stat it says is highest`);
      const tie = condition.get("tie").optional((field): HighestTie => {
        const value = HIGHEST_TIES.find((t) => t === field.value);
        if (value === undefined)
          field.problem(
            `must be ${HIGHEST_TIES.map((t) => `"${t}"`).join(" or ")}`,
          );
        return value ?? "first";
      });
      return { highest, among: ids, ...(tie !== undefined && { tie }) };
    }
    case "act":
      return { act: condition.get("act").id("act", known.act) };
    case "goal":
      return { goal: condition.get("goal").id("goal", known.goal) };
    case "shown":
      return { shown: condition.get("shown").id("goal", known.goal) };
    case "visited":
      return { visited: condition.get("visited").id("room", known.room) };
    case "world": {
      const world = condition.get("world");
      if (!inWorld) world.problem("goes only in an item's onUse");
      return { world: world.id("world", known.world) };
    }
    case "known":
      return { known: condition.get("known").id("knowledge", known.knowledge) };
    case "talked":
      return {
        talked: condition.get("talked").id("character", known.character),
      };
    case "named":
      return { named: condition.get("named").id("character", known.character) };
    case "inBand":
      return {
        inBand: condition.get("inBand").id("character", known.character),
      };
    case "bandHas": {
      const level = condition.get("skill").optional(skill);
      return {
        bandHas: condition.get("bandHas").id("instrument", known.instrument),
        ...(level !== undefined && { skill: level }),
      };
    }
    case "bandSize": {
      const size = condition.get("bandSize");
      if (!size.object()) return { bandSize: {} };
      const atLeast = size.get("atLeast").optional(members);
      const atMost = size.get("atMost").optional(members);
      if (atLeast === undefined && atMost === undefined)
        size.problem("must give atLeast, atMost or both");
      else if (
        atLeast !== undefined &&
        atMost !== undefined &&
        atLeast > atMost
      ) {
        size.get("atLeast").problem("is more than atMost, so it never holds");
      }
      return {
        bandSize: {
          ...(atLeast !== undefined && { atLeast }),
          ...(atMost !== undefined && { atMost }),
        },
      };
    }
    case "bandNamed": {
      const field = condition.get("bandNamed");
      if (field.value !== true)
        field.problem(
          'must be true: use { "not": { "bandNamed": true } } for unnamed',
        );
      return { bandNamed: true };
    }
    case "songs": {
      const songs = condition.get("songs");
      if (!songs.object()) return { songs: {} };
      const atLeast = songs.get("atLeast").optional(members);
      const atMost = songs.get("atMost").optional(members);
      if (atLeast === undefined && atMost === undefined)
        songs.problem("must give atLeast, atMost or both");
      else if (
        atLeast !== undefined &&
        atMost !== undefined &&
        atLeast > atMost
      ) {
        songs.get("atLeast").problem("is more than atMost, so it never holds");
      }
      return {
        songs: {
          ...(atLeast !== undefined && { atLeast }),
          ...(atMost !== undefined && { atMost }),
        },
      };
    }
    case "rank": {
      const rank = condition.get("rank").id("ranking", known.ranking);
      const entryField = condition.get("entry");
      const entry = entryField.text();
      const entries = known.entries.get(rank);
      if (entries && isString(entryField.value) && !entries.has(entry))
        entryField.problem(
          `"${entry}" is not an entry of the ranking "${rank}"`,
        );
      const atMostField = condition.get("atMost");
      const atMost = atMostField.number();
      if (
        typeof atMostField.value === "number" &&
        !(Number.isInteger(atMost) && atMost >= 1)
      )
        atMostField.problem("must be a place: a whole number from 1");
      return { rank, entry, atMost };
    }
    case "ago": {
      const agoField = condition.get("ago");
      const targetKind = kindOf(agoField, AGO_TARGETS);
      const ago: AgoTarget =
        targetKind === "flag"
          ? { flag: agoField.get("flag").text() }
          : targetKind === "talked"
            ? {
                talked: agoField.get("talked").id("character", known.character),
              }
            : targetKind === "shown"
              ? { shown: agoField.get("shown").id("goal", known.goal) }
              : { flag: "" };
      const stepsField = condition.get("steps");
      const steps = stepsField.number();
      if (
        typeof stepsField.value === "number" &&
        !(Number.isInteger(steps) && steps >= 0)
      ) {
        stepsField.problem("must be a whole number, 0 or more");
      }
      const of = condition.get("of").optional((f): StatId | "week" | "day" => {
        if (f.value === "week") return "week";
        if (f.value === "day") return "day";
        return f.id("stat", known.stat);
      });
      return { ago, steps, ...(of !== undefined && { of }) };
    }
    case "week": {
      const week = condition.get("week");
      if (!week.object()) return { week: {} };
      const atLeast = week.get("atLeast").optional(members);
      const atMost = week.get("atMost").optional(members);
      if (atLeast === undefined && atMost === undefined)
        week.problem("must give atLeast, atMost or both");
      else if (
        atLeast !== undefined &&
        atMost !== undefined &&
        atLeast > atMost
      ) {
        week.get("atLeast").problem("is more than atMost, so it never holds");
      }
      return {
        week: {
          ...(atLeast !== undefined && { atLeast }),
          ...(atMost !== undefined && { atMost }),
        },
      };
    }
    case "day": {
      const day = condition.get("day");
      if (!day.object()) return { day: {} };
      const atLeast = day.get("atLeast").optional(members);
      const atMost = day.get("atMost").optional(members);
      if (atLeast === undefined && atMost === undefined)
        day.problem("must give atLeast, atMost or both");
      else if (
        atLeast !== undefined &&
        atMost !== undefined &&
        atLeast > atMost
      ) {
        day.get("atLeast").problem("is more than atMost, so it never holds");
      }
      return {
        day: {
          ...(atLeast !== undefined && { atLeast }),
          ...(atMost !== undefined && { atMost }),
        },
      };
    }
    case "showNight": {
      const showNight = condition.get("showNight");
      if (showNight.value !== true) showNight.problem("must be true");
      return { showNight: true };
    }
    case "dayOver": {
      const dayOver = condition.get("dayOver");
      if (dayOver.value !== true) dayOver.problem("must be true");
      return { dayOver: true };
    }
    case "ran": {
      if (!condition.path.startsWith("watches"))
        condition.problem("ran holds only as a run ends, so only a watch may wait for it");
      return { ran: condition.get("ran").id("room", known.room) };
    }
    case "any": {
      const any = condition.get("any");
      const items = conditions(any, known, inWorld);
      if (Array.isArray(any.value) && items.length === 0)
        any.problem("must list at least one condition");
      return { any: items };
    }
    case "not":
      return { not: readCondition(condition.get("not"), known, inWorld) };
    case undefined:
      return { flag: "" };
  }
}

/** Another stat plus an offset, `{ stat, plus? }` (schema 1.21). */
function readStatOffset(field: Field, known: Known): StatOffset {
  const plus = field.get("plus").optional((f) => f.number());
  for (const key of Object.keys(field.value as object))
    if (key !== "stat" && key !== "plus")
      field.get(key).problem("is not part of a stat offset");
  return {
    stat: field.get("stat").id("stat", known.stat),
    ...(plus !== undefined && { plus }),
  };
}

/** A `changeStat.by` amount: a number, or `{ stat, times?, plus?, max? }` (schema 1.54, #539). */
function readChangeStatAmount(
  field: Field,
  known: Known,
): number | ComputedStatAmount {
  if (isObject(field.value)) {
    for (const key of Object.keys(field.value)) {
      if (
        key !== "stat" &&
        key !== "times" &&
        key !== "plus" &&
        key !== "max"
      ) {
        field.get(key).problem("is not part of a stat amount");
      }
    }
    const stat = field.get("stat").id("stat", known.stat);
    const times = field.get("times").optional((f) => f.number());
    const plus = field.get("plus").optional((f) => f.number());
    const max = field.get("max").optional((f) => f.number());
    return {
      stat,
      ...(times !== undefined && { times }),
      ...(plus !== undefined && { plus }),
      ...(max !== undefined && { max }),
    };
  }
  if (typeof field.value === "number" && Number.isFinite(field.value))
    return field.value;
  field.problem(
    field.present
      ? "must be a number or { stat, times?, plus?, max? }"
      : "is missing",
  );
  return 0;
}

const EFFECTS = kindsOf<Effect>()([
  "say",
  "goTo",
  "goBack",
  "enter",
  "exit",
  "wait",
  "pickUp",
  "give",
  "take",
  "wear",
  "takeOff",
  "gather",
  "set",
  "talk",
  "chat",
  "changeStat",
  "join",
  "leave",
  "reachGoal",
  "addGoal",
  "move",
  "hide",
  "show",
  "zoom",
  "zoomOut",
  "closeChat",
  "dollyZoom",
  "pullBack",
  "fade",
  "smoke",
  "caption",
  "snap",
  "enterWorld",
  "announce",
  "expression",
  "face",
  "hold",
  "putAway",
  "compose",
  "sing",
  "converse",
  "ask",
  "learn",
  "sound",
  "music",
  "showRanking",
  "showArticle",
  "arrangeComplaints",
  "lookout",
  "gesture",
  "perform",
  "sit",
  "stand",
  "lie",
  "propState",
  "closeWeek",
  "nameBand",
  "recruitCard",
  "connect",
  "prompt",
  "startDay",
  "endDay",
  "sleep",
]);

/** How many places a chart shows: a whole number, 1 or more. */
function boardSize(field: Field): number {
  const size = field.number();
  if (typeof field.value === "number" && !(Number.isInteger(size) && size >= 1))
    field.problem("must be a whole number, 1 or more");
  return size;
}

/** A list of effects, each checked by `check` too; one that hides the player shows them again. */
function readEffects(
  list: Field,
  known: Known,
  check?: (field: Field, effect: Effect) => void,
): Effect[] {
  const effects = list.list((field) => {
    const effect = readEffect(field, known);
    check?.(field, effect);
    return effect;
  });
  const hidden = effects.reduce(
    (out, effect) => ("hide" in effect ? true : "show" in effect ? false : out),
    false,
  );
  if (hidden)
    list.problem(
      "hides the player with no `show` after it: the player would be left out of the scene",
    );
  const zoomed = effects.reduce(
    (out, effect) =>
      "zoom" in effect || "dollyZoom" in effect || "pullBack" in effect
        ? true
        : "zoomOut" in effect
          ? false
          : out,
    false,
  );
  if (zoomed)
    list.problem(
      "zooms in with no `zoomOut` after it: the camera would stay in",
    );
  return effects;
}

/**
 * A sound's id, `<kind>/<lowercase-kebab-case>`, of `kind` when one is asked for. Whether the
 * sound registry has it is for the asset validators (src/assets/sounds.ts), as for a model.
 */
function soundId(field: Field, kind?: SoundKind): SoundId {
  const id = field.text();
  const [of, name] = id.split("/", 2);
  const kinds: readonly string[] = SOUND_KINDS;
  if (typeof field.value !== "string") return id;
  if (
    !of ||
    !kinds.includes(of) ||
    !name ||
    !/^[a-z0-9]+(-[a-z0-9]+)*$/.test(name) ||
    id.split("/").length !== 2
  ) {
    field.problem(
      `must be a sound id: ${SOUND_KINDS.join(", ")}, a slash and a lowercase-kebab-case name`,
    );
  } else if (kind && of !== kind) {
    field.problem(`must be a ${kind} sound (${kind}/…), not ${of}`);
  }
  return id;
}

/** What a string board's pin id may be. */
const PIN_ID = /^[a-z0-9]+(-[a-z0-9]+)*$/;
/** A pin's photo: a .webp under public/pictures/, as the picture registry's are. */
const PIN_PICTURE = /^pictures\/[a-z0-9-]+\/[a-z0-9-]+\.webp$/;

/**
 * A `connect` string board (schema 1.66): two or more pins, ids unique, each with a name and a
 * photo; one or more links, each two different pins, no pair twice (a pin in no link is a red
 * herring: string to it always snaps); `onSolved`
 * effects as any others, but no `connect` inside them; `check` "end" or left out (schema 1.69).
 */
/**
 * A `prompt` (schema 1.73): its question, and one or more options, each a text, optional
 * conditions and its effects, which may not open another prompt.
 */
function readPrompt(effect: Field, known: Known): Effect {
  for (const key of Object.keys(effect.value as object)) {
    if (key !== "prompt" && key !== "options")
      effect.get(key).problem("is not part of a prompt");
  }
  const prompt = named(effect.get("prompt").text(), known);
  const optionsField = effect.get("options");
  const options = optionsField.list((option): PromptOption => {
    option.object();
    const text = named(option.get("text").text(), known);
    const when = option
      .get("when")
      .optional((field) => conditions(field, known));
    const effects = readEffects(option.get("effects"), known, (f, e) => {
      if ("prompt" in e)
        f.problem("cannot open another prompt inside a prompt");
    });
    return { text, ...(when !== undefined && { when }), effects };
  });
  if (Array.isArray(optionsField.value) && options.length === 0)
    optionsField.problem("must list at least one option");
  return { prompt, options };
}

/** The longest a deduction board's card may be, in characters (schema 1.74). */
const CARD_TEXT_MAX = 120;
/** The longest a pin's `says` line may be (schema 1.80). */
const PIN_SAYS_MAX = 140;

function readConnect(effect: Field, known: Known): Effect {
  for (const key of Object.keys(effect.value as object)) {
    if (
      ![
        "connect",
        "links",
        "onSolved",
        "check",
        "cards",
        "story",
        "middle",
        "look",
        "shuffle",
        "onWrong",
        "onRight",
        "chart",
      ].includes(key)
    )
      effect.get(key).problem("is not part of a connect");
  }
  // A patch bay of leads and sockets (schema 1.78) instead of photos.
  const lookField = effect.get("look");
  if (lookField.value !== undefined && lookField.value !== "cables")
    lookField.problem('must be "cables" (leads and sockets), or left out');
  const cables = lookField.value === "cables";
  const pinsField = effect.get("connect");
  const pins = pinsField.list((pin): StringPin => {
    pin.object();
    for (const key of Object.keys(isObject(pin.value) ? pin.value : {})) {
      if (
        ![
          "id",
          "name",
          "picture",
          "socket",
          "cable",
          "says",
          "when",
          "missing",
          "hunt",
        ].includes(key)
      )
        pin.get(key).problem("is not part of a pin");
    }
    const id = pin.get("id").text();
    if (typeof pin.get("id").value === "string" && !PIN_ID.test(id))
      pin.get("id").problem("must be lowercase-kebab-case");
    const name = pin.get("name").text();
    const pictureField = pin.get("picture");
    const picture =
      cables && pictureField.value === undefined
        ? undefined
        : pictureField.text();
    if (picture !== undefined && !PIN_PICTURE.test(picture)) {
      pictureField.problem(
        "must be the path of a .webp under pictures/, e.g. pictures/detectives-office/fridge.webp",
      );
    }
    const socketField = pin.get("socket");
    let socket: SocketShape | undefined;
    if (socketField.value !== undefined) {
      if (!cables)
        socketField.problem(
          'needs look "cables": only a patch bay has sockets',
        );
      else if (
        !(SOCKET_SHAPES as readonly unknown[]).includes(socketField.value)
      )
        socketField.problem(`must be one of ${SOCKET_SHAPES.join(", ")}`);
      else socket = socketField.value as SocketShape;
    }
    const cableField = pin.get("cable");
    let cable: CableColour | undefined;
    if (cableField.value !== undefined) {
      if (!cables || socket !== undefined)
        cableField.problem('is for a lead on a look "cables" board');
      else if (!(CABLE_COLOURS as readonly unknown[]).includes(cableField.value))
        cableField.problem(`must be one of ${CABLE_COLOURS.join(", ")}`);
      else cable = cableField.value as CableColour;
    }
    // What is said about it as it is picked up (schema 1.80).
    const says = pin.get("says").optional((field) => field.text());
    if (says !== undefined && says.length > PIN_SAYS_MAX)
      pin.get("says").problem(`must be at most ${PIN_SAYS_MAX} characters`);
    // Up only while its conditions hold, else an empty slot with its hunt (schema 1.95).
    const when = pin.get("when").optional((field) => conditions(field, known));
    const missing = pin.get("missing").optional((field) => named(field.text(), known));
    if (missing !== undefined && missing.length > PIN_SAYS_MAX)
      pin.get("missing").problem(`must be at most ${PIN_SAYS_MAX} characters`);
    const hunt = pin.get("hunt").optional((field) => field.id("goal", known.goal));
    for (const [name, value] of [
      ["when", when],
      ["missing", missing],
      ["hunt", hunt],
    ] as const) {
      if (value === undefined) continue;
      if (effect.get("cards").value === undefined)
        pin.get(name).problem("needs cards: only a deduction board has missing photos");
      else if (name !== "when" && when === undefined)
        pin.get(name).problem('needs "when": the conditions the photo is up under');
    }
    return {
      id,
      name,
      ...(picture !== undefined && { picture }),
      ...(socket !== undefined && { socket }),
      ...(cable !== undefined && { cable }),
      ...(says !== undefined && { says }),
      ...(when !== undefined && { when }),
      ...(missing !== undefined && { missing }),
      ...(hunt !== undefined && { hunt }),
    };
  });
  if (Array.isArray(pinsField.value) && pins.length < 2)
    pinsField.problem("must list at least two pins");
  if (
    cables &&
    Array.isArray(pinsField.value) &&
    (pins.every((p) => p.socket) || pins.every((p) => !p.socket))
  )
    pinsField.problem(
      "must have both leads and sockets (a pin with a socket shape) on a cables board",
    );
  if (cables && effect.get("cards").value !== undefined)
    lookField.problem("is not for a board with cards");
  const shuffleField = effect.get("shuffle");
  if (shuffleField.value !== undefined && shuffleField.value !== true)
    shuffleField.problem("must be true, or left out");
  else if (shuffleField.value === true && !cables)
    shuffleField.problem('needs look "cables": only a patch bay\'s sockets shuffle');
  const chartField = effect.get("chart");
  if (chartField.value !== undefined && chartField.value !== true)
    chartField.problem("must be true, or left out");
  else if (chartField.value === true && !cables)
    chartField.problem('needs look "cables": only a patch bay has a hook-up chart');
  const line = (name: "onWrong" | "onRight") => {
    const field = effect.get(name);
    const text = field.optional((f) => named(f.text(), known));
    if (text !== undefined && effect.get("cards").value !== undefined)
      field.problem(
        "needs a board judged as strings are tied, not one with cards",
      );
    return text;
  };
  const onWrong = line("onWrong");
  const onRight = line("onRight");
  pins.forEach((pin, i) => {
    if (pins.findIndex((p) => p.id === pin.id) !== i)
      pinsField.get(i).get("id").problem(`"${pin.id}" is another pin's id too`);
  });
  // A deduction board's conclusion cards (schema 1.74), each a string's other end.
  const cardsField = effect.get("cards");
  const cards = cardsField.optional((field) =>
    field.list((card) => {
      card.object();
      for (const key of Object.keys(isObject(card.value) ? card.value : {})) {
        if (key !== "id" && key !== "text" && key !== "says")
          card.get(key).problem("is not part of a card");
      }
      const id = card.get("id").text();
      if (typeof card.get("id").value === "string" && !PIN_ID.test(id))
        card.get("id").problem("must be lowercase-kebab-case");
      const text = card.get("text").text();
      if (
        typeof card.get("text").value === "string" &&
        text.length > CARD_TEXT_MAX
      )
        card.get("text").problem(`must be at most ${CARD_TEXT_MAX} characters`);
      // What the teller says as a right pair is tied (schema 1.81).
      const says = card.get("says").optional((field) => field.text());
      if (says !== undefined && says.length > PIN_SAYS_MAX)
        card.get("says").problem(`must be at most ${PIN_SAYS_MAX} characters`);
      return { id, text, ...(says !== undefined && { says }) };
    }),
  );
  if (
    cards !== undefined &&
    Array.isArray(cardsField.value) &&
    cards.length === 0
  )
    cardsField.problem("must list at least one card");
  cards?.forEach((card, i) => {
    if (
      pins.some((p) => p.id === card.id) ||
      cards.findIndex((c) => c.id === card.id) !== i
    ) {
      cardsField
        .get(i)
        .get("id")
        .problem(`"${card.id}" is another pin's or card's id too`);
    }
  });
  const cardIds = new Set((cards ?? []).map((c) => c.id));
  const ids = new Set([...pins.map((p) => p.id), ...cardIds]);
  const linksField = effect.get("links");
  const links = linksField.list((link) => {
    const ends = link.list((end) => {
      const id = end.text();
      if (typeof end.value === "string" && !ids.has(id))
        end.problem(`"${id}" is not one of the board's pins`);
      return id;
    });
    if (Array.isArray(link.value) && (ends.length !== 2 || ends[0] === ends[1]))
      link.problem("must be two different pins");
    else if (
      cards !== undefined &&
      ends.length === 2 &&
      ends.every((end) => ids.has(end)) &&
      cardIds.has(ends[0]!) === cardIds.has(ends[1]!)
    ) {
      link.problem("must be a photo and a card");
    }
    return [ends[0] ?? "", ends[1] ?? ""] as [string, string];
  });
  if (cards !== undefined && Array.isArray(linksField.value)) {
    // The player strings photos to photos, and each group they make must be all of one card's photos:
    // so every photo belongs with exactly one card, and every card with two photos or more.
    pins.forEach((pin, i) => {
      const count = links.filter((link) => link.includes(pin.id)).length;
      if (count === 0)
        pinsField
          .get(i)
          .problem(`"${pin.id}" belongs with no card: give it a link`);
      else if (count > 1)
        pinsField
          .get(i)
          .problem(
            `"${pin.id}" belongs with more than one card: a photo proves one`,
          );
    });
    cards.forEach((card, i) => {
      const count = links.filter((link) => link.includes(card.id)).length;
      if (count === 0)
        cardsField.get(i).problem(`"${card.id}" has no photo: give it a link`);
      else if (count === 1)
        cardsField
          .get(i)
          .problem(
            `"${card.id}" has one photo: a card needs two or more, strung to each other`,
          );
    });
  }
  if (Array.isArray(linksField.value) && links.length === 0)
    linksField.problem("must list at least one link");
  const key = ([a, b]: [string, string]) => [a, b].sort().join(" ");
  links.forEach((link, i) => {
    if (links.findIndex((l) => key(l) === key(link)) !== i)
      linksField.get(i).problem("ties the same two pins as another link");
  });
  const onSolved = effect.get("onSolved").optional((field) =>
    readEffects(field, known, (f, e) => {
      if ("connect" in e)
        f.problem("cannot open another string board inside onSolved");
    }),
  );
  const checkField = effect.get("check");
  if (checkField.value !== undefined && checkField.value !== "end")
    checkField.problem(
      'must be "end" (judge the strings once all are tied), or left out',
    );
  if (cards !== undefined && checkField.value !== undefined)
    checkField.problem(
      "is not needed with cards: a board with cards is judged when its story is told",
    );
  const storyField = effect.get("story");
  const story = storyField.optional((field) => {
    field.object();
    for (const key of Object.keys(isObject(field.value) ? field.value : {})) {
      if (key !== "by" && key !== "right" && key !== "wrong")
        field.get(key).problem("is not part of a story");
    }
    const by = field.get("by").id("character", known.character);
    const lines = (name: "right" | "wrong") => {
      const list = field.get(name);
      const read = list.list((line) => named(line.text(), known));
      if (Array.isArray(list.value) && read.length === 0)
        list.problem("must list at least one line");
      return read;
    };
    return { by, right: lines("right"), wrong: lines("wrong") };
  });
  // The photo in the middle of a deduction board (schema 1.74), which takes no string.
  const middleField = effect.get("middle");
  const middle = middleField.optional((field) => {
    field.object();
    for (const key of Object.keys(isObject(field.value) ? field.value : {})) {
      if (key !== "name" && key !== "picture")
        field.get(key).problem("is not part of a middle photo");
    }
    const name = field.get("name").text();
    const picture = field.get("picture").text();
    if (
      typeof field.get("picture").value === "string" &&
      !PIN_PICTURE.test(picture)
    ) {
      field
        .get("picture")
        .problem(
          "must be the path of a .webp under pictures/, e.g. pictures/detectives-office/fridge.webp",
        );
    }
    return { name, picture };
  });
  if (cards === undefined && middle !== undefined)
    middleField.problem(
      "needs cards: only a board of photos and cards has a middle photo",
    );
  if (cards !== undefined && story === undefined)
    storyField.problem(
      "is needed with cards: who tells the story the strings make",
    );
  if (cards === undefined && story !== undefined)
    storyField.problem(
      "needs cards: only a board of photos and cards tells a story",
    );
  return {
    connect: pins,
    links,
    ...(onSolved !== undefined && { onSolved }),
    ...(checkField.value === "end" &&
      cards === undefined && { check: "end" as const }),
    ...(cards !== undefined && { cards }),
    ...(story !== undefined && { story }),
    ...(cards !== undefined && middle !== undefined && { middle }),
    ...(cables && { look: "cables" as const }),
    ...(cables && shuffleField.value === true && { shuffle: true as const }),
    ...(onWrong !== undefined && { onWrong }),
    ...(onRight !== undefined && { onRight }),
    ...(cables && chartField.value === true && { chart: true as const }),
  };
}

function readEffect(effect: Field, known: Known): Effect {
  // A `say`'s own `gesture` (schema 1.42) is a part of the line, not another effect.
  const sayKinds =
    isObject(effect.value) && Object.hasOwn(effect.value, "say")
      ? EFFECTS.filter((k) => k !== "gesture")
      : EFFECTS;
  switch (kindOf(effect, sayKinds)) {
    case "say": {
      const by = effect
        .get("by")
        .optional((field) => field.id("character", known.character));
      // Who the player says it to (schema 1.89): a talk with them right after starts with it.
      const to = effect
        .get("to")
        .optional((field) => field.id("character", known.character));
      if (to !== undefined && by !== undefined)
        effect.get("to").problem('is for the player\'s own lines: leave out "by"');
      return {
        say: named(effect.get("say").text(), known),
        ...(by !== undefined && { by }),
        ...(to !== undefined && { to }),
        ...bodyOf(effect),
      };
    }
    case "goTo": {
      const at = effect
        .get("at")
        .optional((field) => field.checked((f) => f.point()));
      // A door of the room arrived in (schema 1.40), which checkExits checks.
      const via = effect
        .get("via")
        .optional((field) => field.text() as HotspotId);
      return {
        goTo: effect.get("goTo").id("room", known.room),
        ...(at !== undefined && { at }),
        ...(via !== undefined && { via }),
      };
    }
    case "enter":
    case "exit": {
      const kind = "enter" in (effect.value as object) ? "enter" : "exit";
      const who = effect.get(kind);
      const id = who.text();
      if (
        typeof who.value === "string" &&
        (id === "player" || !known.mover.has(id))
      ) {
        who.problem("must be a hotspot that places a character");
      }
      const via = readDoor(effect.get("via"), known);
      if (kind === "exit") return { exit: id as HotspotId, via };
      const to = effect
        .get("to")
        .optional(
          (field) => field.checked((f) => f.point(known.units)) ?? NOWHERE,
        );
      return { enter: id as HotspotId, via, ...(to !== undefined && { to }) };
    }
    case "goBack": {
      const goBack = effect.get("goBack");
      if (goBack.value !== true) goBack.problem("must be true");
      return { goBack: true };
    }
    case "wait": {
      const ms = effect.get("wait");
      const wait = ms.number();
      if (typeof ms.value === "number" && !(wait > 0))
        ms.problem("must be more than 0");
      return { wait };
    }
    case "pickUp":
      return { pickUp: effect.get("pickUp").id("item", known.item) };
    case "give":
      return { give: effect.get("give").id("item", known.item) };
    case "take":
      return { take: effect.get("take").id("item", known.item) };
    case "wear":
      return { wear: effect.get("wear").id("item", known.item) };
    case "takeOff":
      return { takeOff: effect.get("takeOff").id("item", known.item) };
    case "gather":
      return { gather: effect.get("gather").text() };
    case "set":
      return {
        set: effect.get("set").text(),
        to: effect.get("to").flagValue(),
      };
    case "chat":
      return { chat: effect.get("chat").id("character", known.character) };
    case "talk":
      return { talk: effect.get("talk").id("character", known.character) };
    case "changeStat": {
      const stat = effect.get("changeStat");
      const id = stat.id("stat", known.stat);
      if (known.sum.has(id))
        stat.problem(`"${id}" is the sum of other stats: change those instead`);
      return {
        changeStat: id,
        by: readChangeStatAmount(effect.get("by"), known),
      };
    }
    case "join": {
      const character = effect.get("join").id("character", known.character);
      const as = effect.get("as");
      if (as.value === CHOICE_TOKEN) {
        if (known.choiceCharacter === undefined) {
          as.problem(`"${CHOICE_TOKEN}" is not a known instrument`);
        } else if (character !== known.choiceCharacter) {
          as.problem(
            `can use "${CHOICE_TOKEN}" only when joining "${known.choiceCharacter}"`,
          );
        }
        return { join: character, as: CHOICE_TOKEN };
      }
      const instrument = as.id("instrument", known.instrument);
      const plays = known.plays.get(character);
      if (plays && known.instrument.has(instrument) && !plays.has(instrument)) {
        as.problem(`is not an instrument "${character}" plays`);
      }
      return { join: character, as: instrument };
    }
    case "leave":
      return { leave: effect.get("leave").id("character", known.character) };
    case "reachGoal":
      return { reachGoal: effect.get("reachGoal").id("goal", known.goal) };
    case "addGoal":
      return { addGoal: effect.get("addGoal").id("goal", known.goal) };
    case "move": {
      const who = effect.get("move");
      const move = who.text();
      if (typeof who.value === "string" && !known.mover.has(move)) {
        who.problem(
          'must be "player" or a hotspot that places a character or object',
        );
      }
      const point = (field: Field): FloorPoint => {
        const at = field.checked((f) => f.point(known.units));
        if (
          at &&
          move === "player" &&
          known.floor &&
          !insidePolygon(at, known.floor)
        ) {
          field.problem("is not on the room's floor");
        }
        return at ?? NOWHERE;
      };
      const to = point(effect.get("to"));
      const from = effect.get("from").optional(point);
      const run = effect.get("run").optional((field) => {
        if (field.value !== true) field.problem("must be true");
        return true as const;
      });
      return {
        move,
        to,
        ...(from !== undefined && { from }),
        ...(run && { run }),
      };
    }
    case "hide": {
      if (effect.get("hide").value !== "player")
        effect.get("hide").problem('must be "player"');
      return { hide: "player" };
    }
    case "show": {
      if (effect.get("show").value !== "player")
        effect.get("show").problem('must be "player"');
      const at = effect.get("at").optional((field) => {
        const point = field.checked((f) => f.point(known.units));
        if (point && known.floor && !insidePolygon(point, known.floor))
          field.problem("is not on the room's floor");
        return point ?? NOWHERE;
      });
      return { show: "player", ...(at !== undefined && { at }) };
    }
    case "zoom": {
      const zoom = effect.get("zoom");
      const id = zoom.text();
      // Outside a room's file (e.g. a trigger's onFire or a goal's onReach), any room's hotspot may be the one.
      if (id === "player") return { zoom: "player" };
      if (known.hotspot && id && !known.hotspot.has(id))
        zoom.problem(`is not a hotspot of this room or "player"`);
      return { zoom: id as HotspotId };
    }
    case "announce": {
      const text = effect.get("announce").text();
      const at = effect.get("at");
      const target = at.text();
      if (
        typeof at.value === "string" &&
        !(ANNOUNCE_BUTTONS as readonly string[]).includes(target) &&
        !known.world.has(target)
      ) {
        at.problem(
          `must be ${ANNOUNCE_BUTTONS.map((b) => `"${b}"`).join(", ")} or a world's id`,
        );
      }
      return { announce: text, at: target as AnnounceTarget };
    }
    case "caption":
    case "snap": {
      const snap = Object.hasOwn(effect.value as object, "snap");
      const text = effect.get(snap ? "snap" : "caption").text();
      const ms = effect.get("ms").optional((f) => {
        const value = f.number();
        if (typeof f.value === "number" && !(value > 0))
          f.problem("must be more than 0");
        return value;
      });
      const timed = ms !== undefined && { ms };
      return snap ? { snap: text, ...timed } : { caption: text, ...timed };
    }
    case "enterWorld":
      return { enterWorld: effect.get("enterWorld").id("world", known.world) };
    case "zoomOut": {
      const zoomOut = effect.get("zoomOut");
      if (zoomOut.value !== true) zoomOut.problem("must be true");
      return { zoomOut: true };
    }
    case "closeChat": {
      const closeChat = effect.get("closeChat");
      if (closeChat.value !== true) closeChat.problem("must be true");
      return { closeChat: true };
    }
    case "pullBack": {
      // The scene's camera `cam_<name>`: whether the scene has it is for the asset validators.
      const shot = effect.get("pullBack");
      const name = shot.text();
      if (typeof shot.value === "string" && !/^[a-z0-9][a-z0-9-]*$/.test(name))
        shot.problem(
          "must be lowercase letters, digits and dashes: the scene camera cam_<name>",
        );
      const ms = effect.get("ms").optional((field) => {
        const value = field.number();
        if (typeof field.value === "number" && !(value > 0))
          field.problem("must be more than 0");
        return value;
      });
      return { pullBack: name, ...(ms !== undefined && { ms }) };
    }
    case "dollyZoom": {
      const on = effect.get("dollyZoom");
      const id = on.text();
      const ms = effect.get("ms").optional((field) => {
        const value = field.number();
        if (typeof field.value === "number" && !(value > 0))
          field.problem("must be more than 0");
        return value;
      });
      const timed = ms !== undefined ? { ms } : {};
      if (id === "player") return { dollyZoom: "player", ...timed };
      if (known.hotspot && id && !known.hotspot.has(id))
        on.problem(`is not a hotspot of this room or "player"`);
      return { dollyZoom: id as HotspotId, ...timed };
    }
    case "fade": {
      const way = effect.get("fade");
      const fade = way.text() as Fade;
      if (typeof way.value === "string" && !FADES.includes(fade))
        way.problem(`must be ${FADES.map((f) => `"${f}"`).join(" or ")}`);
      const ms = effect.get("ms").optional((f) => {
        const value = f.number();
        if (typeof f.value === "number" && !(value >= 0))
          f.problem("must be 0 or more");
        return value;
      });
      const colour = effect.get("colour").optional((f) => {
        const value = f.text() as FadeColour;
        if (typeof f.value === "string" && !FADE_COLOURS.includes(value)) {
          f.problem(
            `must be ${FADE_COLOURS.map((c) => `"${c}"`).join(" or ")}`,
          );
        }
        return value;
      });
      return {
        fade,
        ...(ms !== undefined && { ms }),
        ...(colour !== undefined && { colour }),
      };
    }
    case "smoke": {
      const smoke = effect.get("smoke");
      const hotspots = smoke.list((field) => {
        const id = field.text();
        // Outside a room's file, any room's hotspot may be the one, as for a `zoom`.
        if (known.hotspot && id && !known.hotspot.has(id))
          field.problem("is not a hotspot of this room");
        return id as HotspotId;
      });
      if (Array.isArray(smoke.value) && smoke.value.length === 0)
        smoke.problem("must name at least one hotspot");
      const ms = effect.get("ms").optional((f) => {
        const value = f.number();
        if (typeof f.value === "number" && !(value > 0))
          f.problem("must be more than 0");
        return value;
      });
      return { smoke: hotspots, ...(ms !== undefined && { ms }) };
    }
    case "expression": {
      const field = effect.get("expression");
      const expression = field.text() as Expression;
      if (
        typeof field.value === "string" &&
        !EXPRESSIONS.includes(expression)
      ) {
        field.problem(
          `must be one of ${EXPRESSIONS.map((e) => `"${e}"`).join(", ")}`,
        );
      }
      const by = effect
        .get("by")
        .optional((f) => f.id("character", known.character));
      return { expression, ...(by !== undefined && { by }) };
    }
    case "face": {
      const field = effect.get("face");
      const by = effect.get("by").id("character", known.character);
      if (field.value === "player" || field.value === "camera")
        return { face: field.value, by };
      if (typeof field.value === "string") {
        field.problem('must be a floor point, "player" or "camera"');
        return { face: "camera", by };
      }
      return {
        face: field.checked((f) => f.point(known.units)) ?? NOWHERE,
        by,
      };
    }
    case "hold": {
      const by = effect
        .get("by")
        .optional((field) => field.id("character", known.character));
      const state = effect.get("state").optional(readPropState);
      return {
        hold: effect.get("hold").id("object", known.object),
        ...(by !== undefined && { by }),
        ...(state !== undefined && { state }),
      };
    }
    case "putAway": {
      const putAway = effect.get("putAway");
      if (putAway.value !== true) putAway.problem("must be true");
      const by = effect
        .get("by")
        .optional((field) => field.id("character", known.character));
      return { putAway: true, ...(by !== undefined && { by }) };
    }
    case "compose": {
      const count = effect.get("compose");
      const picks = count.number();
      const memoriesField = effect.get("memories");
      const memories = memoriesField.optional((f) => {
        if (f.value !== true)
          f.problem("must be true: leave memories out for a met-based compose");
        return f.value === true;
      });
      const whole = Number.isInteger(picks) && picks > 0;
      if (typeof count.value === "number" && !whole)
        count.problem("must be a whole number more than 0");
      else if (
        memories &&
        typeof count.value === "number" &&
        picks !== MEMORIES_PER_SONG
      ) {
        count.problem(`must be ${MEMORIES_PER_SONG} when memories is true`);
      }
      const essentialsField = effect.get("essentials");
      let essentials: (CharacterId | ObjectId)[] | undefined;
      if (memories) {
        if (essentialsField.present) {
          const list = essentialsField.list(
            (f) => f.text() as CharacterId | ObjectId,
          );
          if (list.length > 0)
            essentialsField.problem("is not used when memories is true");
        }
      } else {
        essentials = essentialsField.list((field) => {
          const id = field.text();
          if (
            isString(field.value) &&
            !known.character.has(id) &&
            !known.object.has(id)
          ) {
            field.problem(`"${id}" is not a known character or object`);
          }
          return id as CharacterId | ObjectId;
        });
        if (new Set(essentials).size !== essentials.length)
          essentialsField.problem("names a character or object twice");
        if (whole && essentialsField.present && essentials.length < picks) {
          essentialsField.problem(
            `must name at least ${picks}, one for each pick, so a song can always be written`,
          );
        }
      }
      const spots = effect.get("spots").list((field): ComposeSpot => {
        const at = field.checked((f) => f.point(known.units)) ?? NOWHERE;
        const poseField = field.get("pose");
        const pose = poseField.optional((f) =>
          POSES.find((p) => p === f.value),
        );
        if (poseField.present && pose === undefined)
          poseField.problem(`must be ${POSES.join(" or ")}`);
        return pose !== undefined ? { ...at, pose } : at;
      });
      if (whole && effect.get("spots").present && spots.length < picks) {
        effect
          .get("spots")
          .problem(`must have at least ${picks}, one for each pick`);
      }
      const quality = effect.get("quality").optional((field) => {
        const stat = field.id("stat", known.stat);
        if (known.sum.has(stat))
          field.problem(
            `"${stat}" is the sum of other stats: raise those instead`,
          );
        return stat;
      });
      if (quality !== undefined && !memories) {
        effect.get("quality").problem("goes only with memories: true");
      }
      const needMore = effect
        .get("needMore")
        .optional((field) => named(field.text(), known));
      if (needMore !== undefined && !memories) {
        effect.get("needMore").problem("goes only with memories: true");
      }
      const onWritten = effect.get("onWritten").optional((field) =>
        readEffects(field, known, (f, e) => {
          if ("compose" in e)
            f.problem("cannot nest a compose inside onWritten");
          if ("pickUp" in e) f.problem("goes only in a hotspot's interactions");
        }),
      );
      return {
        compose: picks,
        ...(essentials !== undefined && { essentials }),
        spots,
        ...(memories && { memories: true as const }),
        ...(quality !== undefined && { quality }),
        ...(needMore !== undefined && { needMore }),
        ...(onWritten !== undefined && { onWritten }),
      };
    }
    case "sing": {
      const duet = effect
        .get("with")
        .optional((field) => field.id("character", known.character));
      const along = effect
        .get("along")
        .optional((field) => field.id("character", known.character));
      const chorus = effect.get("chorus").optional((field) => field.boolean());
      if (duet !== undefined && along !== undefined)
        effect.get("along").problem("can't go with a duet's `with`");
      return {
        sing: named(effect.get("sing").text(), known),
        ...(duet !== undefined && { with: duet }),
        ...(along !== undefined && { along }),
        ...(chorus === true && { chorus: true as const }),
      };
    }
    case "showRanking": {
      for (const key of Object.keys(effect.value as object)) {
        if (key !== "showRanking" && key !== "size")
          effect.get(key).problem("is not part of a showRanking");
      }
      const size = effect.get("size").optional(boardSize);
      return {
        showRanking: effect.get("showRanking").id("ranking", known.ranking),
        ...(size !== undefined && { size }),
      };
    }
    case "showArticle": {
      const showArticle = effect.get("showArticle");
      if (showArticle.value !== true) showArticle.problem("must be true");
      return { showArticle: true };
    }
    case "arrangeComplaints": {
      const arrangeComplaints = effect.get("arrangeComplaints");
      if (arrangeComplaints.value !== true) arrangeComplaints.problem("must be true");
      return { arrangeComplaints: true };
    }
    case "lookout": {
      const lookout = effect.get("lookout");
      if (lookout.value !== true) lookout.problem("must be true");
      return { lookout: true };
    }
    case "sound":
      return { sound: soundId(effect.get("sound")) };
    case "music": {
      const field = effect.get("music");
      const music = field.value === null ? null : soundId(field, "music");
      const ms = effect.get("ms").optional((f) => {
        const value = f.number();
        if (typeof f.value === "number" && !(value >= 0))
          f.problem("must be 0 or more");
        return value;
      });
      return { music, ...(ms !== undefined && { ms }) };
    }
    case "converse": {
      const field = effect.get("converse");
      const id = field.string();
      const nodes = known.conversation.get(id);
      if (isString(field.value) && !nodes)
        field.problem(`"${id}" is not a known conversation`);
      const at = effect.get("at").optional((f) => {
        const node = f.text();
        if (nodes && isString(f.value) && !nodes.has(node))
          f.problem(`"${node}" is not a node of conversation "${id}"`);
        return node;
      });
      const play = readPlay(effect);
      const stay = effect.get("stay").optional((f) => {
        if (f.value !== true) f.problem("must be true");
        return true as const;
      });
      return {
        converse: id as ConversationId,
        ...(at !== undefined && { at }),
        ...(play !== undefined && { play }),
        ...(stay !== undefined && { stay }),
      };
    }
    case "gesture": {
      const field = effect.get("gesture");
      const gesture = field.text() as Gesture;
      if (typeof field.value === "string" && !GESTURES.includes(gesture)) {
        field.problem(
          `must be one of ${GESTURES.map((g) => `"${g}"`).join(", ")}`,
        );
      }
      const by = effect
        .get("by")
        .optional((f) => f.id("character", known.character));
      return { gesture, ...(by !== undefined && { by }) };
    }
    case "perform": {
      const field = effect.get("perform");
      let perform: Performance | null = null;
      if (field.value !== null) {
        perform = field.text() as Performance;
        if (
          typeof field.value === "string" &&
          !PERFORMANCES.includes(perform)
        ) {
          field.problem(
            `must be null or one of ${PERFORMANCES.map((p) => `"${p}"`).join(", ")}`,
          );
        }
      }
      const by = effect
        .get("by")
        .optional((f) => f.id("character", known.character));
      return { perform, ...(by !== undefined && { by }) };
    }
    case "sit": {
      const sit = readSeat(effect.get("sit"));
      const by = effect
        .get("by")
        .optional((f) => f.id("character", known.character));
      return { sit, ...(by !== undefined && { by }) };
    }
    case "lie": {
      const lie = readSeat(effect.get("lie"));
      const stay = effect
        .get("stay")
        .optional((field) => named(field.text(), known));
      const allow = effect.get("allow").optional((field) =>
        field.list((entry) => {
          const id = entry.text();
          if (
            typeof entry.value === "string" &&
            known.hotspot &&
            !known.hotspot.has(id)
          )
            entry.problem("must be a hotspot of the room");
          return id as HotspotId;
        }),
      );
      return {
        lie,
        ...(stay !== undefined && { stay }),
        ...(allow !== undefined && { allow }),
      };
    }
    case "stand": {
      const stand = effect.get("stand");
      if (stand.value !== true) stand.problem("must be true");
      const by = effect
        .get("by")
        .optional((f) => f.id("character", known.character));
      return { stand: true, ...(by !== undefined && { by }) };
    }
    case "propState":
      return {
        propState: readPropState(effect.get("propState")),
        at: readPlace(effect.get("at")),
      };
    case "closeWeek": {
      const closeWeek = effect.get("closeWeek");
      if (closeWeek.value !== true) closeWeek.problem("must be true");
      return { closeWeek: true };
    }
    case "connect":
      return readConnect(effect, known);
    case "prompt":
      return readPrompt(effect, known);
    case "nameBand": {
      const nameBand = effect.get("nameBand");
      if (nameBand.value !== true) nameBand.problem("must be true");
      return { nameBand: true };
    }
    case "recruitCard":
      return { recruitCard: effect.get("recruitCard").id("character", known.character) };
    case "startDay": {
      const startDay = effect.get("startDay");
      if (startDay.value !== true) startDay.problem("must be true");
      return { startDay: true };
    }
    case "endDay": {
      const endDay = effect.get("endDay");
      if (endDay.value !== true) endDay.problem("must be true");
      return { endDay: true };
    }
    case "sleep": {
      const sleep = effect.get("sleep");
      if (sleep.value !== true) sleep.problem("must be true");
      return { sleep: true };
    }
    case "ask":
      return { ask: effect.get("ask").id("question", known.question) };
    case "learn":
      return { learn: effect.get("learn").id("knowledge", known.knowledge) };
    case undefined:
      return { say: "" };
  }
}

/**
 * Content text with `{protagonist}` for the protagonist's name: the game's own, or with none
 * given, Tune Story's (CLAUDE.md: that name lives only in protagonist.ts).
 */
const named = (text: string, known: Known): string =>
  text.replaceAll("{protagonist}", known.protagonist);

/** A `goTo` leads to a room in the same world (except a `write` interaction opening the dream), onto its floor. */
function checkExits(
  field: Field,
  room: Room,
  rooms: Readonly<Record<string, Room>>,
  known: Known,
): void {
  for (const [i, { interactions }] of room.hotspots.entries()) {
    for (const [j, { verb, effects }] of interactions.entries()) {
      for (const [k, effect] of effects.entries()) {
        if (!("goTo" in effect)) continue;
        const to = Object.hasOwn(rooms, effect.goTo)
          ? rooms[effect.goTo]
          : undefined;
        if (!to) continue;
        const at = field
          .get("hotspots")
          .get(i)
          .get("interactions")
          .get(j)
          .get("effects")
          .get(k);
        const toDream = verb === "write" && to.world === "dream";
        if (
          !toDream &&
          known.world.has(room.world) &&
          known.world.has(to.world) &&
          to.world !== room.world
        ) {
          at.get("goTo").problem(
            "is a room in another world; worlds are entered from the switcher",
          );
        }
        const written = effect.at && unitsOf(effect.at);
        if (effect.at && written && written !== to.units) {
          at.get("at").problem(
            `is ${WRITTEN[written]}, and the floor of "${effect.goTo}" is ${WRITTEN[to.units]}`,
          );
        } else if (
          effect.at &&
          isSimplePolygon(to.walkable) &&
          !insidePolygon(effect.at, to.walkable)
        ) {
          at.get("at").problem(`is not on the floor of "${effect.goTo}"`);
        }
        if (
          effect.via !== undefined &&
          !to.hotspots.some((h) => h.id === effect.via && h.door)
        ) {
          at.get("via").problem(
            `"${effect.via}" is not a door hotspot (door: true) of "${effect.goTo}"`,
          );
        }
      }
    }
  }
}

interface Ids {
  room: RoomId;
  item: ItemId;
  world: WorldId;
  character: CharacterId;
  object: ObjectId;
  act: ActId;
  goal: GoalId;
  stat: StatId;
  question: QuestionId;
  knowledge: KnowledgeId;
  instrument: InstrumentId;
  ranking: RankingId;
}

const isObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const isString = (value: unknown): value is string => typeof value === "string";
const arrayAt = (value: unknown, i: number): unknown =>
  Array.isArray(value) ? value[i] : undefined;
const propertyOf = (value: unknown, key: string): unknown =>
  isObject(value) && Object.hasOwn(value, key) ? value[key] : undefined;

/**
 * A value in a content file and where it is. Each read reports what is wrong with the value
 * and returns a stand-in for it, so one pass finds every problem; content with any problem is
 * never returned.
 */
export class Field {
  constructor(
    private readonly issues: ContentIssue[],
    readonly file: string,
    readonly path: string,
    readonly value: unknown,
    private readonly warnings: ContentIssue[] = [],
  ) {}

  get present(): boolean {
    return this.value !== undefined;
  }

  get(key: string | number): Field {
    const value =
      typeof key === "number"
        ? arrayAt(this.value, key)
        : propertyOf(this.value, key);
    const path =
      typeof key === "number"
        ? `${this.path}[${key}]`
        : this.path
          ? `${this.path}.${key}`
          : key;
    return new Field(this.issues, this.file, path, value, this.warnings);
  }

  /** The elements, when the value is an array. */
  get elements(): Field[] {
    return Array.isArray(this.value)
      ? this.value.map((_, i) => this.get(i))
      : [];
  }

  problem(message: string): void {
    this.issues.push({ file: this.file, field: this.path, message });
  }

  /** A non-blocking advisory problem (collected in `readContent`'s `warnings`). */
  warn(message: string): void {
    this.warnings.push({ file: this.file, field: this.path, message });
  }

  /** `read`'s result, or undefined when it found a problem. */
  checked<T>(read: (field: Field) => T): T | undefined {
    const before = this.issues.length;
    const value = read(this);
    return this.issues.length === before ? value : undefined;
  }

  /** `read`'s result, or undefined when the field is left out. */
  optional<T>(read: (field: Field) => T): T | undefined {
    return this.present ? read(this) : undefined;
  }

  string(): string {
    if (isString(this.value)) return this.value;
    this.wrong("a string");
    return "";
  }

  /** A string with something in it. */
  text(): string {
    const text = this.string();
    if (isString(this.value) && !/\S/.test(text)) this.problem("is empty");
    return text;
  }

  number(): number {
    if (typeof this.value === "number" && Number.isFinite(this.value))
      return this.value;
    this.wrong("a number");
    return 0;
  }

  /**
   * A floor point, written `{x, z}` in metres or `{x, y}` in scene pixels (FloorPoint), and in
   * `units` when they are given: a room's points are all written as its floor is.
   */
  point(units?: FloorUnits): FloorPoint {
    if (!this.object() || !isObject(this.value)) return NOWHERE;
    const metres = Object.hasOwn(this.value, "z");
    if (metres && Object.hasOwn(this.value, "y")) {
      this.problem(
        "must be {x, z} in metres or {x, y} in scene pixels, not both",
      );
      return NOWHERE;
    }
    const written: FloorUnits = metres ? "metres" : "scene";
    const point = {
      x: this.get("x").number(),
      y: this.get(metres ? "z" : "y").number(),
    };
    if (units && units !== written)
      this.problem(
        `is ${WRITTEN[written]}, and this room's floor is ${WRITTEN[units]}`,
      );
    FORMS.set(point, written);
    return point;
  }

  list<T>(read: (field: Field) => T): T[] {
    if (!Array.isArray(this.value)) {
      this.wrong("a list");
      return [];
    }
    return this.elements.map(read);
  }

  /** An object by id, e.g. items by item id. */
  record<T>(read: (field: Field) => T): Record<string, T> {
    if (!this.object() || !isObject(this.value)) return {};
    return Object.fromEntries(
      Object.keys(this.value).map((key) => [key, read(this.get(key))]),
    );
  }

  /** The id of a thing of that kind that is in the content. */
  id<K extends keyof Ids>(kind: K, known: ReadonlySet<string>): Ids[K] {
    const id = this.string();
    if (isString(this.value) && !known.has(id))
      this.problem(`"${id}" is not a known ${kind}`);
    return id as Ids[K];
  }

  /** One of a few words, or undefined with a problem. */
  oneOf<T extends string>(words: readonly T[]): T | undefined {
    const value = words.find((w) => w === this.value);
    if (value === undefined) this.problem(`must be one of ${words.map((w) => `"${w}"`).join(", ")}`);
    return value;
  }
  boolean(): boolean {
    if (typeof this.value === "boolean") return this.value;
    this.wrong("true or false");
    return false;
  }

  flagValue(): FlagValue {
    const { value } = this;
    if (typeof value === "boolean" || typeof value === "string") return value;
    if (typeof value === "number" && Number.isFinite(value)) return value;
    this.wrong("true, false, a number or a string");
    return false;
  }

  object(): boolean {
    if (isObject(this.value)) return true;
    this.wrong("an object");
    return false;
  }

  private wrong(expected: string): void {
    this.problem(this.present ? `must be ${expected}` : "is missing");
  }
}
