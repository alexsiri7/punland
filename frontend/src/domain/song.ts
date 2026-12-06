import type { CharacterId, Content, Effect, Hotspot, HotspotId, ObjectId, Pose } from './content';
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
}

/** The stronger of two encounters with the same thing. */
export function stronger(a: Encounter | undefined, b: Encounter): Encounter {
  return a !== undefined && STRENGTH[a] >= STRENGTH[b] ? a : b;
}

/** The song composed in the dream: the ids of the characters and objects it is about, and its lines. */
export interface Song {
  picks: string[];
  lines: string[];
}

/** A `compose` effect, as content writes it. */
export type Compose = Extract<Effect, { compose: number }>;

/**
 * A song being written: the candidates shown, the ones picked so far, and the effects after the
 * `compose` that wait for the song. `poses` gives the rest pose (`sit`) for character candidates
 * placed on posed spots. `asked` once the picks are in and the song is being composed.
 */
export interface Composing {
  need: number;
  candidates: string[];
  picks: string[];
  effects: Effect[];
  hotspot: string | null;
  poses?: Readonly<Record<string, Pose>>;
  asked?: true;
}

/** One pick as the song is asked for: what it is, and what happened with it in this game, in words. */
export interface SongPick {
  id: string;
  name: string;
  kind: 'character' | 'object';
  notes: string[];
}

/**
 * The most notes a pick carries, and the longest note, in characters: what POST /song/compose
 * takes (backend song.py's `Pick`). Past either, the backend refuses the whole song (422) and the
 * game falls back to its own, so a note is cut to fit, at its last whole word.
 */
export const SONG_NOTES = 6;
export const SONG_NOTE_MAX_CHARS = 160;

function fitNote(note: string): string {
  if (note.length <= SONG_NOTE_MAX_CHARS) return note;
  const cut = note.slice(0, SONG_NOTE_MAX_CHARS - 1);
  const space = cut.lastIndexOf(' ');
  return `${(space > 0 ? cut.slice(0, space) : cut).replace(/[\s,;:(]+$/, '')}…`;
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
  return effects.length > 0 && effects.every((e) => 'goTo' in e || 'goBack' in e);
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
 * The content with, in each room that has a `compose` effect, a hotspot for every character and
 * object that could turn up there (its essentials too), out of the scene until the song is being
 * written: the renderer draws a room's hotspots as it shows it, so they are there from the start.
 */
export function withMemories(content: Content): Content {
  const rooms = Object.fromEntries(
    Object.entries(content.rooms).map(([id, room]) => {
      const composes = roomEffects(room).filter((e): e is Compose => 'compose' in e);
      if (composes.length === 0) return [id, room];
      const entities = new Set([...dreamable(content), ...composes.flatMap((c) => c.essentials)]);
      const spot = composes[0]!.spots[0]!;
      const at: FloorPoint = { x: spot.x, y: spot.y };
      const taken = new Set(room.hotspots.map((h) => h.id));
      const memories = [...entities]
        .filter((entity) => !taken.has(memoryHotspot(entity)))
        .map((entity): Hotspot => {
          const name = (content.characters[entity] ?? content.objects[entity])?.name ?? entity;
          return {
            id: memoryHotspot(entity),
            name,
            verb: 'Remember',
            target: { entity: entity as CharacterId | ObjectId, at: { ...at } },
            walkTo: { ...at },
            interactions: [],
            memory: entity as CharacterId | ObjectId,
          };
        });
      return [id, { ...room, hotspots: [...room.hotspots, ...memories] }];
    }),
  );
  return { ...content, rooms };
}

/** What the player came across, as the candidates read it: an item stands for the object of the same id. */
function asEntity(content: Content, id: string): string | undefined {
  if (Object.hasOwn(content.characters, id) || Object.hasOwn(content.objects, id)) return id;
  return undefined;
}

/**
 * The candidates for a song in `room`: the characters and objects the player came across, strongest
 * encounter first (talked, held, seen), then in the order they were first met; at most one per
 * spot. Those that can't turn up in a dream (`dreamable`), and those already standing in the room
 * by a hotspot of its own, are left out. Fewer than the picks needed, the essentials
 * fill up, in their order.
 */
export function songCandidates(
  content: Content,
  state: { met: Readonly<Record<string, Met>> },
  room: string,
  compose: Compose,
  standing: ReadonlySet<string> = new Set(),
): string[] {
  const there = content.rooms[room];
  const has = (id: string) => there?.hotspots.some((h) => h.id === memoryHotspot(id)) ?? false;
  const best = new Map<string, { how: Encounter; order: number }>();
  for (const [order, [id, { how }]] of Object.entries(state.met).entries()) {
    const entity = asEntity(content, id);
    if (entity === undefined || standing.has(entity) || !has(entity)) continue;
    const was = best.get(entity);
    best.set(entity, { how: stronger(was?.how, how), order: was?.order ?? order });
  }
  const met = [...best.entries()]
    .sort(([, a], [, b]) => STRENGTH[b.how] - STRENGTH[a.how] || a.order - b.order)
    .map(([id]) => id)
    .slice(0, compose.spots.length);
  for (const essential of compose.essentials) {
    if (met.length >= compose.compose) break;
    if (!met.includes(essential) && !standing.has(essential) && has(essential)) met.push(essential);
  }
  return met;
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
    if (!Object.hasOwn(content.characters, id)) return;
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
