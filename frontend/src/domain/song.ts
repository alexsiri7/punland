import { SONG_ASPECTS } from './content';
import type { CharacterId, Content, Effect, Feeling, Hotspot, HotspotId, KnowledgeId, Listener, Memory, ObjectId, Pose, SongAspect, StatId } from './content';
import type { FloorPoint } from './geometry';

/**
 * A song from the dream (worlds spec, "A song from the dream"): the characters and things the
 * player came across turn up in the dream, the player picks some of them, and a song is composed
 * from those picks, which the player sings on a stage later (`sing`).
 */

/**
 * How the player came across a character, an object or an item, weakest first: they saw it in a
 * room they were in, they held it (picked it up, were given it, held it up), or they talked to it
 * (a conversation, a cutscene's chat or a line it said).
 */
export type Encounter = 'seen' | 'held' | 'talked';

const STRENGTH: Record<Encounter, number> = { seen: 1, held: 2, talked: 3 };

/** Coming across something: how, the strongest way so far, and the room it was first met in. */
export interface Met {
  how: Encounter;
  room: string;
  /**
   * A character the player has met: a conversation with it has ended (play-test 2026-12-12, "Hello,
   * Edgar. Nice to see you again." before the first talk). Talking makes `how` talked as the talk
   * starts, for `talked` conditions; meeting is obtained only once it is over.
   */
  parted?: true;
}

/** The stronger of two encounters with the same thing. */
export function stronger(a: Encounter | undefined, b: Encounter): Encounter {
  return a !== undefined && STRENGTH[a] >= STRENGTH[b] ? a : b;
}

/** How many memories make a memory-based song (#543, #544): always exactly three, all counting equally. */
export const MEMORIES_PER_SONG = 3;
/** Default line spoken when a `memories: true` compose runs with fewer than three known memories. */
export const DEFAULT_NEED_MORE = 'I need three memories to write a song.';
/** Fixed coherence rubric range for a memory-based song (#544). */
export const SONG_SCORE_MIN = 1;
export const SONG_SCORE_MAX = 5;
/** Tunable multiplier turning a song's 1–5 coherence score into points added to `compose.quality` (#544). */
export const SONG_QUALITY_FACTOR = 7;
/** Longest memory fact or reminisce text sent to POST /song/compose. */
export const MEMORY_TEXT_MAX_CHARS = 240;

/** Where a song's lyrics and coherence score came from (#544). */
export type SongSource = 'model' | 'fallback';

/**
 * The song composed in the dream: the ids of the characters and objects (`picks`) or knowledge
 * memories (`memories`) it is about, its lines, and (for a memories song) its 1–5 coherence score
 * and whether it came from the model or the deterministic fallback.
 */
export interface Song {
  picks: string[];
  lines: string[];
  /** The three memory knowledge ids (schema 1.48); absent for legacy met-based songs. */
  memories?: string[];
  /** Coherence score, 1–5 (schema 1.48); absent for legacy met-based songs. */
  score?: number;
  /** Whether the lyrics and score came from the AI model or the offline fallback (schema 1.48). */
  source?: SongSource;
  /** Digit-free craft note explaining which memories clicked or clashed (for Song Master feedback). */
  reason?: string;
}

/** A `compose` effect, as content writes it. */
export type Compose = Extract<Effect, { compose: number }>;

/**
 * A song being written: the candidates shown, the ones picked so far, and the effects after the
 * `compose` that wait for the song. `poses` gives the rest pose (`sit`) for character candidates
 * placed on posed spots. `asked` once the picks are in and the song is being composed.
 * With `memories: true`, clicking a memory reminisces and sets `focused`, and a separate
 * "Add to the song" action toggles it in `picks`.
 */
export interface Composing {
  need: number;
  candidates: string[];
  picks: string[];
  effects: Effect[];
  hotspot: string | null;
  poses?: Readonly<Record<string, Pose>>;
  asked?: true;
  /** Memories-based compose (schema 1.48): click reminisces, separate "Add to the song" picks. */
  memories?: true;
  /** The memory last clicked to reminisce, ready to add to or remove from the song. */
  focused?: string;
  /** Career stat raised by `score * SONG_QUALITY_FACTOR` unless the same 3 memories were used before. */
  quality?: StatId;
  /** Effects that run only when the song is actually written (schema 1.50, #602). */
  onWritten?: Effect[];
}

/** One pick as the song is asked for: what it is, and what happened with it in this game, in words. */
export interface SongPick {
  id: string;
  name: string;
  kind: 'character' | 'object';
  notes: string[];
}

/** One memory sent to POST /song/compose (schema 1.48): its fact and reminisce line. */
export interface MemorySongPick {
  id: string;
  name: string;
  fact: string;
  reminisce: string;
  /** What it is about, how it felt and who it is for (schema 1.109), when the content says. */
  topic?: string;
  feeling?: Feeling;
  listener?: Listener;
}

/**
 * The most notes a pick carries, and the longest note, in characters: what POST /song/compose
 * takes (backend song.py's `Pick`). Past either, the backend refuses the whole song (422) and the
 * game falls back to its own, so a note is cut to fit, at its last whole word.
 */
export const SONG_NOTES = 6;
export const SONG_NOTE_MAX_CHARS = 160;

function fitText(text: string, max: number): string {
  if (text.length <= max) return text;
  const cut = text.slice(0, max - 1);
  const space = cut.lastIndexOf(' ');
  return `${(space > 0 ? cut.slice(0, space) : cut).replace(/[\s,;:(]+$/, '')}…`;
}

function fitNote(note: string): string {
  return fitText(note, SONG_NOTE_MAX_CHARS);
}

/** Display name of a knowledge memory item (its authored `memory.name`, else its id). */
export function memoryName(content: Content, id: string): string {
  return (Object.hasOwn(content.knowledge, id) ? content.knowledge[id]?.memory?.name : undefined) ?? id;
}

/** The id of the hotspot that stands for a candidate in a room with a `compose` effect. */
export const memoryHotspot = (entity: string): HotspotId => `memory:${entity}` as HotspotId;

/** Every effect a room has: its hotspots' interactions' and its cutscenes'. */
function roomEffects(room: Content['rooms'][string]): Effect[] {
  return [
    ...room.hotspots.flatMap((h) => h.interactions.flatMap((i) => i.effects)),
    ...(room.onStart ?? []).flatMap((r) => r.effects),
  ];
}

/** A hotspot that only leads somewhere, such as a pin on the map: nothing anyone would sing about. */
function onlyLeads(hotspot: Hotspot): boolean {
  const effects = hotspot.interactions.flatMap((i) => i.effects);
  return effects.length > 0 && effects.every((e) => 'goTo' in e || 'goBack' in e || 'enterWorld' in e);
}

/**
 * The character or object a hotspot places that the player comes across by seeing it: not a
 * song's candidate, nor one that only leads somewhere.
 */
export function memorable(hotspot: Hotspot): string | undefined {
  if (!('entity' in hotspot.target) || hotspot.memory !== undefined || onlyLeads(hotspot)) return undefined;
  return hotspot.target.entity;
}

/**
 * The characters and objects that can turn up in a dream, in content order: every object (one the
 * player held counts even if no room places it, such as a guitar held up on a stage), and the
 * characters some room places by a hotspot (not the crowd, a voice from off-screen).
 */
export function dreamable(content: Content): string[] {
  const placed = new Set<string>();
  for (const room of Object.values(content.rooms)) {
    for (const h of room.hotspots) {
      const entity = memorable(h);
      if (entity !== undefined) placed.add(entity);
    }
  }
  return [...Object.keys(content.characters).filter((id) => placed.has(id)), ...Object.keys(content.objects)];
}

/**
 * The content with, in each room that has a `compose` effect, a hotspot for every candidate that
 * could turn up there: characters/objects (and essentials) for met-based composes, and knowledge
 * items with `memory` for memories-based composes (schema 1.48). Out of the scene until the song
 * is being written: the renderer draws a room's hotspots as it shows it, so they are there from
 * the start.
 */
export function withMemories(content: Content): Content {
  const rooms = Object.fromEntries(
    Object.entries(content.rooms).map(([id, room]) => {
      const composes = roomEffects(room).filter((e): e is Compose => 'compose' in e);
      if (composes.length === 0) return [id, room];
      const spot = composes[0]!.spots[0]!;
      const at: FloorPoint = { x: spot.x, y: spot.y };
      const taken = new Set(room.hotspots.map((h) => h.id));
      const added: Hotspot[] = [];
      const metComposes = composes.filter((c) => !c.memories);
      if (metComposes.length > 0) {
        const entities = new Set([...dreamable(content), ...metComposes.flatMap((c) => c.essentials ?? [])]);
        for (const entity of entities) {
          const hid = memoryHotspot(entity);
          if (taken.has(hid)) continue;
          taken.add(hid);
          const name = (content.characters[entity] ?? content.objects[entity])?.name ?? entity;
          added.push({
            id: hid,
            name,
            verb: 'Remember',
            target: { entity: entity as CharacterId | ObjectId, at: { ...at } },
            walkTo: { ...at },
            interactions: [],
            memory: entity as CharacterId | ObjectId,
          });
        }
      }
      if (composes.some((c) => c.memories)) {
        for (const k of Object.values(content.knowledge)) {
          if (k.memory === undefined) continue;
          const hid = memoryHotspot(k.id);
          if (taken.has(hid)) continue;
          taken.add(hid);
          added.push({
            id: hid,
            name: k.memory.name ?? k.id,
            verb: 'Reminisce',
            target: { entity: k.id as unknown as ObjectId, at: { ...at } },
            walkTo: { ...at },
            interactions: [],
            memory: k.id as KnowledgeId,
            memoryModel: k.memory.model,
          });
        }
      }
      return [id, { ...room, hotspots: [...room.hotspots, ...added] }];
    }),
  );
  return { ...content, rooms };
}

/**
 * The candidates for a song in `room`: the characters and objects the player came across, strongest
 * encounter first (talked, held, seen), then in content order (`dreamable`), never `met`'s own order,
 * which a save kept by the backend loses; at most one per spot. Those that can't turn up in a dream,
 * and those already standing in the room by a hotspot of its own, are left out. Fewer than the picks
 * needed, the essentials fill up, in their order.
 */
export function songCandidates(
  content: Content,
  state: { met: Readonly<Record<string, Met>> },
  room: string,
  compose: Compose,
  standing: ReadonlySet<string> = new Set(),
): string[] {
  const memories = (content.rooms[room]?.hotspots ?? []).flatMap((h) =>
    h.memory !== undefined && h.memoryModel === undefined ? [h.memory as string] : [],
  );
  const strength = (id: string) => STRENGTH[state.met[id]!.how];
  const met = memories
    .filter((id) => Object.hasOwn(state.met, id) && !standing.has(id))
    .sort((a, b) => strength(b) - strength(a))
    .slice(0, compose.spots.length);
  for (const essential of compose.essentials ?? []) {
    if (met.length >= compose.compose) break;
    if (!met.includes(essential) && !standing.has(essential) && memories.includes(essential)) met.push(essential);
  }
  return met;
}

/**
 * The memory candidates for a `memories: true` compose in `room`: the most recently learned known
 * knowledge items that have a `memory` definition, in the order learned, up to `compose.spots.length`.
 */
export function memoryCandidates(
  content: Content,
  state: { known?: readonly string[] },
  room: string,
  compose: Compose,
): string[] {
  const there = content.rooms[room];
  const has = (id: string) =>
    there?.hotspots.some((h) => h.id === memoryHotspot(id) && h.memoryModel !== undefined) ?? false;
  const seen = new Set<string>();
  const out: string[] = [];
  for (const id of state.known ?? []) {
    if (seen.has(id) || !Object.hasOwn(content.knowledge, id)) continue;
    if (content.knowledge[id]!.memory === undefined || !has(id)) continue;
    seen.add(id);
    out.push(id);
  }
  return compose.spots.length === 0 ? [] : out.slice(-compose.spots.length);
}

/** Where the candidates stand: the compose's spots, in order. */
export function candidateSpots(compose: Compose, candidates: readonly string[]): Record<string, FloorPoint> {
  return Object.fromEntries(
    candidates.map((id, i) => {
      const { x, y } = compose.spots[i % compose.spots.length]!;
      return [id, { x, y }];
    }),
  );
}

/**
 * The rest pose for each candidate from `compose`'s spots, for characters only: objects
 * (such as a coach or guitar) always stay standing upright even if placed on a seated spot.
 */
export function candidatePoses(
  content: Content,
  compose: Compose,
  candidates: readonly string[],
): Record<string, Pose> {
  const poses: Record<string, Pose> = {};
  candidates.forEach((id, i) => {
    const isCharacter = compose.memories
      ? (content.knowledge[id]?.memory?.model.startsWith('character/') ?? false)
      : Object.hasOwn(content.characters, id);
    if (!isCharacter) return;
    const pose = compose.spots[i % compose.spots.length]?.pose;
    if (pose !== undefined) poses[id] = pose;
  });
  return poses;
}

/** A room's place name, for a note: "The Three Crows" from its UI bar's place. */
function placeName(content: Content, room: string): string | undefined {
  return Object.hasOwn(content.rooms, room) ? content.rooms[room]!.place.name : undefined;
}

/**
 * The picks as the song is asked for, with notes from this game: where each was met, how, what
 * its triggers judged, and whether the player carries it.
 */
export function songPicks(
  content: Content,
  state: {
    met: Readonly<Record<string, Met>>;
    fired: readonly string[];
    inventory: { carried: readonly string[]; pickedUp: readonly string[] };
  },
  picks: readonly string[],
): SongPick[] {
  return picks.map((id) => {
    const character = Object.hasOwn(content.characters, id) ? content.characters[id] : undefined;
    const notes: string[] = [];
    const met = Object.hasOwn(state.met, id) ? state.met[id] : undefined;
    const where = met && placeName(content, met.room);
    const how = met?.how;
    if (character) {
      if (how === 'talked') notes.push(where ? `talked with the cat at ${where}` : 'talked with the cat');
      else if (where) notes.push(`the cat saw them at ${where}`);
      for (const trigger of character.triggers ?? []) {
        if (state.fired.includes(`${id}/${trigger.id}`)) notes.push(`it happened: ${trigger.condition}`);
      }
    } else {
      if (where) notes.push(`the cat came across it at ${where}`);
      if (state.inventory.carried.includes(id)) notes.push('the cat carries it now');
      else if (state.inventory.pickedUp.includes(id) || how === 'held') notes.push('the cat held it');
    }
    return {
      id,
      name: (character ?? content.objects[id])?.name ?? id,
      kind: character ? 'character' : 'object',
      notes: notes.slice(0, SONG_NOTES).map(fitNote),
    };
  });
}

/**
 * A song from the picks without the AI: the same picks always give the same lines, a pair of
 * lines for each pick.
 */
export function fallbackSong(picks: readonly SongPick[]): string[] {
  // Mid-line, a place's "The" before a word in lower case is "the" ("the music shop", not "The
  // music shop"), while a name all in capitals keeps it ("The Three Crows").
  const where = (pick: SongPick) => {
    const place = / at (.+)$/.exec(pick.notes.find((n) => / at /.test(n)) ?? '')?.[1];
    return place?.replace(/^The (?=[a-z])/, 'the ');
  };
  const couplet = (pick: SongPick, i: number): [string, string] => {
    const place = where(pick);
    if (pick.kind === 'character') {
      // A character's "The" (The Mayor) starts a line as it is, and is "the" inside one.
      const inside = pick.name.replace(/^The /, 'the ');
      const opening = [
        `${pick.name}${place ? ` down at ${place}` : ''},`,
        `I still hear ${inside},`,
        `Oh ${inside}, you told me straight,`,
        `${pick.name} looked me in the eye,`,
      ][i % 4]!;
      const answer = [
        "said a city's not a dream you find.",
        'a voice that follows me around.',
        'that talent has to learn to wait.',
        "and I sang back: I won't say goodbye.",
      ][i % 4]!;
      return [opening, answer];
    }
    const thing = pick.name.toLowerCase();
    const opening = [
      `A ${thing}${place ? ` at ${place}` : ''},`,
      `I carry the ${thing} in my head,`,
      `Give me the ${thing} and a chord,`,
      `The ${thing} is all I've got,`,
    ][i % 4]!;
    const answer = [
      "that's how a small-town cat gets wise.",
      "it's every word I never said.",
      "and I'll sing it like I'm on tour.",
      "but it's a song, and that's a lot.",
    ][i % 4]!;
    return [opening, answer];
  };
  return picks.flatMap((pick, i) => couplet(pick, i));
}

/** What `sing` says, one line held up at a time: the song's lines in pairs, as a quoted verse. */
export function verses(lines: readonly string[]): string[] {
  const out: string[] = [];
  for (let i = 0; i < lines.length; i += 2) out.push(`"${lines.slice(i, i + 2).join(' / ')}"`);
  return out;
}

/** The three picked memories shaped for POST /song/compose (schema 1.48). */
export function memorySongPicks(content: Content, picks: readonly string[]): MemorySongPick[] {
  return picks.flatMap((id): MemorySongPick[] => {
    const k = Object.hasOwn(content.knowledge, id) ? content.knowledge[id] : undefined;
    if (!k?.memory) return [];
    return [
      {
        id,
        name: fitText(k.memory.name ?? id, 120),
        fact: fitText(k.fact, MEMORY_TEXT_MAX_CHARS),
        reminisce: fitText(k.memory.reminisce, MEMORY_TEXT_MAX_CHARS),
        ...(k.memory.topic !== undefined && { topic: fitText(k.memory.topic, 120) }),
        ...(k.memory.feeling !== undefined && { feeling: k.memory.feeling }),
        ...(k.memory.listener !== undefined && { listener: k.memory.listener }),
      },
    ];
  });
}

/** Deterministic offline lyrics from the three memories' authored `line`s (#543, #544). */
export function fallbackMemorySong(content: Content, picks: readonly string[]): string[] {
  return picks.flatMap((id) => {
    const line = Object.hasOwn(content.knowledge, id) ? content.knowledge[id]?.memory?.line : undefined;
    return line !== undefined && line.trim().length > 0 ? [line.trim()] : [];
  });
}

/**
 * Deterministic coherence score (1–5) from three memories' affinity tags (#544):
 * 1 + the number of pairs among the three that share a tag + 1 if one tag is shared by all three.
 */
export function memoryTagScore(memories: readonly { tags: readonly string[] }[]): number {
  if (memories.length !== MEMORIES_PER_SONG) return SONG_SCORE_MIN;
  const sets = memories.map((m) => new Set(m.tags.map((t) => t.trim().toLowerCase()).filter(Boolean)));
  const [a, b, c] = sets as [Set<string>, Set<string>, Set<string>];
  const shares = (x: Set<string>, y: Set<string>) => [...x].some((t) => y.has(t));
  let score = 1;
  if (shares(a, b)) score += 1;
  if (shares(a, c)) score += 1;
  if (shares(b, c)) score += 1;
  if ([...a].some((t) => b.has(t) && c.has(t))) score += 1;
  return score;
}

/** A memory with all three aspects (schema 1.109). */
type AspectMemory = Memory & Required<Pick<Memory, SongAspect>>;

const hasAspects = (memory: Memory | undefined): memory is AspectMemory =>
  memory?.topic !== undefined && memory.feeling !== undefined && memory.listener !== undefined;

/** The picked memories, when they are three and each has all three aspects; else undefined. */
function aspectMemories(content: Content, picks: readonly string[]): AspectMemory[] | undefined {
  const memories = picks.map((id) => (Object.hasOwn(content.knowledge, id) ? content.knowledge[id]!.memory : undefined));
  return memories.length === MEMORIES_PER_SONG && memories.every(hasAspects) ? memories : undefined;
}

const sameWords = (text: string): string => text.trim().toLowerCase();
const kinds = (values: readonly string[]): number => new Set(values.map(sameWords)).size;

/** How three memories go together by their aspects (schema 1.109). */
export interface SongFit {
  /** The most of the three that share a topic: 3 is one topic. */
  topic: 1 | 2 | 3;
  /** Whether each memory feels different. */
  feelings: boolean;
  /** Whether all three are for the same listener. */
  listener: boolean;
  /** 1 to 5: a point to start with, two for one topic (one for two of a topic), one for each of the others. */
  score: number;
}

/**
 * How well a song's three memories go together by what the player can see of them (worlds spec, "The
 * three aspects of a song"): one topic, a different feeling in each, one listener. Undefined for
 * memories without the aspects, which are scored as before schema 1.109.
 */
export function songFit(content: Content, picks: readonly string[]): SongFit | undefined {
  const memories = aspectMemories(content, picks);
  if (!memories) return undefined;
  const topic = (MEMORIES_PER_SONG + 1 - kinds(memories.map((m) => m.topic))) as 1 | 2 | 3;
  const feelings = kinds(memories.map((m) => m.feeling)) === MEMORIES_PER_SONG;
  const listener = kinds(memories.map((m) => m.listener)) === 1;
  return { topic, feelings, listener, score: topic + (feelings ? 1 : 0) + (listener ? 1 : 0) };
}

/** The aspects of a memory the player sees in the dream: those they learned of, and those nobody teaches. */
export function learnedAspects(content: Content, known: readonly string[] | undefined): Set<SongAspect> {
  const teachers = Object.values(content.knowledge).filter((k) => k.aspect !== undefined);
  return new Set(
    SONG_ASPECTS.filter((aspect) => {
      const items = teachers.filter((k) => k.aspect === aspect);
      return items.length === 0 || items.some((k) => (known ?? []).includes(k.id));
    }),
  );
}

const LISTENER_NAMES: Readonly<Record<Listener, string>> = { crowd: 'The crowd', someone: 'One person', me: 'Me' };

/**
 * One aspect of a memory's card in the dream, in words and as its picture, `public/pictures/song/<picture>.svg`
 * (`topic-the-guitar`); both left out while it is not learned.
 */
export interface AspectRow {
  aspect: SongAspect;
  value?: string;
  picture?: string;
}

const pictureName = (aspect: SongAspect, value: string): string =>
  `${aspect}-${value.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')}`;

/** The three aspects of a memory as the dream shows them; none for a memory without them. */
export function memoryAspects(content: Content, known: readonly string[] | undefined, id: string): AspectRow[] {
  const memory = Object.hasOwn(content.knowledge, id) ? content.knowledge[id]!.memory : undefined;
  if (!hasAspects(memory)) return [];
  const learned = learnedAspects(content, known);
  const words: Record<SongAspect, string> = {
    topic: memory.topic,
    feeling: memory.feeling[0]!.toUpperCase() + memory.feeling.slice(1),
    listener: LISTENER_NAMES[memory.listener],
  };
  return SONG_ASPECTS.map((aspect) => ({
    aspect,
    ...(learned.has(aspect) && { value: words[aspect], picture: pictureName(aspect, memory[aspect]) }),
  }));
}

/** The feeling a memory glows with in the dream, once the player has learned to notice feelings. */
export function memoryGlow(content: Content, known: readonly string[] | undefined, id: string): Feeling | undefined {
  const memory = Object.hasOwn(content.knowledge, id) ? content.knowledge[id]!.memory : undefined;
  return hasAspects(memory) && learnedAspects(content, known).has('feeling') ? memory.feeling : undefined;
}

/** The two memories of `picks` alike in `aspect`, by name, and the third; undefined when no two or all are. */
function pairAlike(content: Content, picks: readonly string[], aspect: SongAspect): { pair: [string, string]; other: string } | undefined {
  const memories = aspectMemories(content, picks);
  if (!memories || kinds(memories.map((m) => m[aspect])) !== 2) return undefined;
  const value = (i: number) => sameWords(memories[i]![aspect]);
  const other = value(0) === value(1) ? 2 : value(0) === value(2) ? 1 : 0;
  const names = picks.map((id) => `"${memoryName(content, id)}"`);
  const [a, b] = names.filter((_, i) => i !== other) as [string, string];
  return { pair: [a, b], other: names[other]! };
}

/** What holds a song together or pulls it apart, by its aspects, in a sentence or two without numbers. */
function aspectReason(content: Content, picks: readonly string[], fit: SongFit): string {
  if (fit.score === SONG_SCORE_MAX) return 'One topic, one listener, and a different feeling in each memory.';
  if (fit.topic < 3) {
    const two = pairAlike(content, picks, 'topic');
    return two
      ? `${two.pair[0]} and ${two.pair[1]} are about the same thing, and ${two.other} is about something else.`
      : 'The three memories are each about something different.';
  }
  if (!fit.feelings) {
    const two = pairAlike(content, picks, 'feeling');
    return two ? `One topic, but ${two.pair[0]} and ${two.pair[1]} feel the same.` : 'One topic, but all three memories feel the same.';
  }
  return 'One topic, but it is not clear who the song is for.';
}

/** The Song Master's word on a song by its aspects: what is weakest in it, never the memory to use instead. */
function aspectCritique(content: Content, picks: readonly string[], fit: SongFit): string {
  if (fit.score === SONG_SCORE_MAX)
    return "Now you're getting there, kid. One thing to say, somebody to say it to, and it doesn't sit still. Good bones.";
  if (fit.topic < 3) {
    const two = pairAlike(content, picks, 'topic');
    return two
      ? `${two.pair[0]} and ${two.pair[1]} live in the same house, kid. ${two.other} is the neighbour, shouting over the fence.`
      : "Three memories, three houses. That's not a song, kid, that's a street.";
  }
  if (!fit.feelings) {
    const two = pairAlike(content, picks, 'feeling');
    return two
      ? `Getting there, kid. But ${two.pair[0]} and ${two.pair[1]} pull the same face. Folk notice when a song stops moving.`
      : "One house, kid, and it's the same weather in every room.";
  }
  return "Getting there, kid. But who are you singing it to? You keep turning round halfway through.";
}

/** Whether `score` is a valid integer song coherence score in the fixed 1–5 rubric. */
export function isValidSongScore(score: unknown): score is number {
  return typeof score === 'number' && Number.isInteger(score) && score >= SONG_SCORE_MIN && score <= SONG_SCORE_MAX;
}

/** Whether two songs were built from the exact same set of memories (order-independent). */
export function sameMemories(a: readonly string[], b: readonly string[]): boolean {
  if (a.length !== b.length) return false;
  const sa = [...a].sort();
  const sb = [...b].sort();
  return sa.every((id, i) => id === sb[i]);
}

const TAG_FEELINGS: Readonly<Record<string, string>> = {
  arrival: 'starting out',
  home: 'home & roots',
  guitar: 'your guitar',
  crows: 'proving yourself',
  stage: 'the stage',
  judged: 'being judged',
  rival: 'the dog',
  kindness: 'unexpected kindness',
  bartender: 'after hours',
  quiet: 'quiet moments',
  online: 'folk online',
  band: 'the band',
  craft: 'the work',
  street: 'the High Street',
  case: 'the mystery',
  fear: 'fear',
  'song-master': 'your teacher',
  cheese: 'cheese',
  hiding: 'hiding',
  regret: 'regret',
};

/** Human-readable feeling phrase for a memory affinity tag (never a number). */
export function feelingForTag(tag: string): string {
  const key = tag.trim().toLowerCase();
  return TAG_FEELINGS[key] ?? key;
}

function memoryTagsOf(content: Content, id: string): string[] {
  const k = Object.hasOwn(content.knowledge, id) ? content.knowledge[id] : undefined;
  return (k?.memory?.tags ?? []).map((t) => t.trim().toLowerCase()).filter(Boolean);
}

/** Short poetic motif phrases for a memory, shown in the Dream UI when reminiscing. */
export function memoryFeelings(content: Content, id: string): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const tag of memoryTagsOf(content, id)) {
    const label = feelingForTag(tag);
    if (!seen.has(label)) {
      seen.add(label);
      out.push(label);
    }
  }
  return out;
}

/** Names of already-picked memories in the Dream that share a theme/feeling with `candidateId`. */
export function memoryResonance(content: Content, picks: readonly string[], candidateId: string): string[] {
  const tags = new Set(memoryTagsOf(content, candidateId));
  if (tags.size === 0) return [];
  return picks
    .filter((id) => id !== candidateId && memoryTagsOf(content, id).some((t) => tags.has(t)))
    .map((id) => memoryName(content, id));
}

export interface MemoryAnalysis {
  /** Tag shared by all three picked memories, if any. */
  commonTag?: string;
  /** Strongest pair of picked memory ids that share a tag, plus that tag. */
  bestPair?: { ids: [string, string]; tag: string };
  /** The picked memory id that doesn't share the strongest pair's tag. */
  outlier?: string;
  /** Another known (unpicked) memory id that would complete the strongest pair's theme. */
  suggestedSwap?: string;
}

/** Analyses how three picked memories connect via their affinity tags, and finds a concrete swap. */
export function analyzeSongMemories(
  content: Content,
  known: readonly string[] | undefined,
  pickedIds: readonly string[],
): MemoryAnalysis {
  if (pickedIds.length !== MEMORIES_PER_SONG) return {};
  const [a, b, c] = pickedIds as [string, string, string];
  const ta = memoryTagsOf(content, a);
  const tb = memoryTagsOf(content, b);
  const tc = memoryTagsOf(content, c);
  const sb = new Set(tb);
  const sc = new Set(tc);

  const commonTag = ta.find((t) => sb.has(t) && sc.has(t));
  if (commonTag) return { commonTag };

  const abTags = ta.filter((t) => sb.has(t));
  const acTags = ta.filter((t) => sc.has(t));
  const bcTags = tb.filter((t) => sc.has(t));

  const pickedSet = new Set(pickedIds);
  const knownMemories = (known ?? []).filter(
    (id) => !pickedSet.has(id) && Object.hasOwn(content.knowledge, id) && content.knowledge[id]?.memory !== undefined,
  );

  const pairOptions: { ids: [string, string]; outlier: string; tags: string[] }[] = [];
  if (abTags.length > 0) pairOptions.push({ ids: [a, b], outlier: c, tags: abTags });
  if (acTags.length > 0) pairOptions.push({ ids: [a, c], outlier: b, tags: acTags });
  if (bcTags.length > 0) pairOptions.push({ ids: [b, c], outlier: a, tags: bcTags });

  if (pairOptions.length > 0) {
    // Prefer a shared tag of the strongest pair that also has a concrete unpicked memory swap.
    for (const pair of pairOptions) {
      for (const tag of pair.tags) {
        const swap = knownMemories.find((id) => memoryTagsOf(content, id).includes(tag));
        if (swap) {
          return { bestPair: { ids: pair.ids, tag }, outlier: pair.outlier, suggestedSwap: swap };
        }
      }
    }
    const first = pairOptions[0]!;
    return { bestPair: { ids: first.ids, tag: first.tags[0]! }, outlier: first.outlier };
  }

  // No pair shared a tag: find a theme that at least one picked memory shares with another known memory.
  for (const id of pickedIds) {
    for (const tag of memoryTagsOf(content, id)) {
      const swap = knownMemories.find((other) => memoryTagsOf(content, other).includes(tag));
      if (swap) return { suggestedSwap: swap };
    }
  }
  return {};
}

/** Deterministic digit-free craft note when `/song/compose` is offline or omits `reason`. */
export function fallbackSongReason(
  content: Content,
  known: readonly string[] | undefined,
  pickedIds: readonly string[],
  score: number,
): string {
  const fit = songFit(content, pickedIds);
  if (fit) return aspectReason(content, pickedIds, fit);
  const analysis = analyzeSongMemories(content, known, pickedIds);
  if (analysis.commonTag) {
    const feeling = feelingForTag(analysis.commonTag);
    return `All three memories share one thread of ${feeling}.`;
  }
  if (analysis.bestPair && analysis.outlier) {
    const [m1, m2] = analysis.bestPair.ids.map((id) => memoryName(content, id));
    const out = memoryName(content, analysis.outlier);
    const feeling = feelingForTag(analysis.bestPair.tag);
    const swap = analysis.suggestedSwap
      ? ` Try swapping "${out}" for "${memoryName(content, analysis.suggestedSwap)}" next time.`
      : ` Swap "${out}" for a memory closer to ${feeling}.`;
    return `"${m1}" and "${m2}" click around ${feeling}, while "${out}" pulls away.${swap}`;
  }
  if (score <= 2) {
    const names = pickedIds.map((id) => `"${memoryName(content, id)}"`).join(', ');
    return `${names} pull in different directions—pick three memories that share one feeling.`;
  }
  return 'The memories almost belong together, though one still feels tacked on.';
}

/**
 * Concrete, in-character Song Master critique of the player's latest song (used as offline/scripted
 * fallback and as structured guidance for AI chat). Never calls a song "excellent" in Act 2.
 */
export function songMasterCritique(
  content: Content,
  state: { act?: string; known?: readonly string[]; song: Song | null },
): string {
  const song = state.song;
  if (!song || !song.memories || song.memories.length < MEMORIES_PER_SONG) {
    return "Go home, lie down and dream up three memories that live under one roof. Then we'll talk.";
  }
  const fit = songFit(content, song.memories);
  if (fit) return aspectCritique(content, song.memories, fit);
  const score = song.score ?? SONG_SCORE_MIN;
  const analysis = analyzeSongMemories(content, state.known, song.memories);
  const names = song.memories.map((id) => `"${memoryName(content, id)}"`);

  if (score >= 5) {
    const thread = analysis.commonTag ? ` around ${feelingForTag(analysis.commonTag)}` : '';
    if (state.act === '2') {
      return `Now you're getting there, kid. ${names[0]}, ${names[1]} and ${names[2]} actually live under one roof${thread}. Folk'll hum that on the bus—though I'm still waiting to hear you in it, not just the crowd.`;
    }
    return `Tight bones, kid. ${names[0]}, ${names[1]} and ${names[2]} tell one honest story${thread}.`;
  }
  if (score === 4) {
    const thread = analysis.commonTag
      ? feelingForTag(analysis.commonTag)
      : analysis.bestPair
        ? feelingForTag(analysis.bestPair.tag)
        : 'one feeling';
    return `Getting there, kid. ${names[0]}, ${names[1]} and ${names[2]} hold together around ${thread}. Next time in the dream, dig even deeper into that same feeling.`;
  }
  if (analysis.bestPair && analysis.outlier) {
    const [m1, m2] = analysis.bestPair.ids.map((id) => `"${memoryName(content, id)}"`);
    const out = `"${memoryName(content, analysis.outlier)}"`;
    const feeling = feelingForTag(analysis.bestPair.tag);
    const swapHint = analysis.suggestedSwap
      ? `Drop ${out} and try "${memoryName(content, analysis.suggestedSwap)}" beside them next time.`
      : `Drop ${out} and find a third memory about ${feeling}.`;
    return `${m1} and ${m2} belong in the same song—that's ${feeling}. ${out} wandered in from another street. ${swapHint}`;
  }
  if (song.reason) {
    return `${song.reason} Next time in the dream, build all three around one feeling, not three you found lying about.`;
  }
  return `Rhymes are the wallpaper, kid. ${names[0]}, ${names[1]} and ${names[2]} pull in three directions—pick three memories from the same feeling next time.`;
}

/** Paws's immediate gut reaction right after singing a newly composed Dream song (`{songReaction}`). */
export function dreamSongReaction(content: Content, song: Song | null): string {
  const score = song?.score;
  if (song === null || score === undefined) return "That's a tune I can take to the stage.";
  const fit = songFit(content, song.memories ?? []);
  if (fit ? fit.topic === 1 : score <= 2) return 'Hmm... I started singing about one thing and finished on another.';
  if (score <= 3) return "Not bad. Some of it fits. Some of it sounds like it's waiting for a different song.";
  if (score === 4) return "Wait... that's nearly it. One thing's still off, and I can't put my paw on it.";
  return 'Whoa. All of that clicked into one song. I can already hear the basement singing it back.';
}

/** Picks a short, singable line from the latest song for townsfolk to hum (`{songLine}`). */
export function featuredSongLine(song: Song | null, fallback = "I brought my own from home"): string {
  const lines = song?.lines?.map((l) => l.trim()).filter((l) => l.length > 0) ?? [];
  if (lines.length === 0) return fallback;
  return lines[Math.min(1, lines.length - 1)]!;
}

/** Substitutes `{songLine}`, `{songReaction}`, and `{songCritique}` in authored room/NPC lines. */
export function withSongText(
  content: Content,
  state: { act?: string; known?: readonly string[]; song: Song | null },
  text: string,
): string {
  let out = text;
  if (out.includes('{songLine}')) out = out.replaceAll('{songLine}', featuredSongLine(state.song));
  if (out.includes('{songReaction}')) out = out.replaceAll('{songReaction}', dreamSongReaction(content, state.song));
  if (out.includes('{songCritique}')) out = out.replaceAll('{songCritique}', songMasterCritique(content, state));
  return out;
}
