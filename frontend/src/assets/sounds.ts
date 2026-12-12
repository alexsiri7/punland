import { type Content, type Effect, SOUND_KINDS, type SoundId, type SoundKind } from '../domain';
import type { AssetIssue } from './registry';
import file from './sounds.json';

/**
 * The sound registry (src/assets/sounds.json): every sound the game plays, by id, and its file
 * under public/, checked against the sound asset contract (docs/ARCHITECTURE.md, section 9).
 * The art/sound/ scripts make the files; content names them by id (a room's `music` and
 * `ambience`, the `sound` and `music` effects).
 */

export const SOUNDS_FILE = 'assets/sounds.json';

export interface Sound {
  id: SoundId;
  kind: SoundKind;
  /** Its path under public/: sounds/<kind>/<name>.ogg. */
  file: string;
  /** Whether it plays round and round (music and ambience that loop seamlessly) or once. */
  loop: boolean;
}

export type SoundRegistry = Readonly<Record<SoundId, Sound>>;

/** The sound files under public/, by path. */
export type SoundFiles = Readonly<Record<string, Uint8Array>>;

/** The most a file of each kind may weigh, in bytes. */
export const SOUND_BUDGET: Record<SoundKind, number> = { music: 1_500_000, ambience: 600_000, sfx: 60_000 };

/** Channels for each kind: music and ambience in stereo, a one-shot in mono. */
const CHANNELS: Record<SoundKind, number> = { music: 2, ambience: 2, sfx: 1 };
const SAMPLE_RATE = 44_100;
/** The shortest a loop may be, in seconds, so it doesn't repeat to the ear. */
const SHORTEST_LOOP = 20;

/** The registry in sounds.json, by sound id, with the problems in its shape. */
export function readSounds(json: unknown): { sounds: SoundRegistry; issues: AssetIssue[] } {
  const issues: AssetIssue[] = [];
  const problem = (field: string, message: string) => issues.push({ file: SOUNDS_FILE, field, message });
  const sounds: Record<SoundId, Sound> = {};
  const list = isObject(json) ? json.sounds : undefined;
  if (!Array.isArray(list)) {
    problem('sounds', 'must be a list');
    return { sounds, issues };
  }
  const kinds: readonly unknown[] = SOUND_KINDS;
  for (const [i, entry] of list.entries()) {
    const at = `sounds[${i}]`;
    if (!isObject(entry)) {
      problem(at, 'must be an object');
      continue;
    }
    const { id, kind, file, loop } = entry;
    if (typeof id !== 'string' || !id) problem(`${at}.id`, 'must be a sound id');
    if (!kinds.includes(kind)) problem(`${at}.kind`, `must be ${SOUND_KINDS.join(', ')}`);
    if (typeof file !== 'string' || !file.endsWith('.ogg')) problem(`${at}.file`, 'must be the path of an .ogg under public/');
    if (typeof loop !== 'boolean') problem(`${at}.loop`, 'must be true or false');
    if (typeof id !== 'string' || !kinds.includes(kind) || typeof file !== 'string' || typeof loop !== 'boolean') continue;
    const sound: Sound = { id, kind: kind as SoundKind, file, loop };
    const expected = `sounds/${sound.kind}/${id.slice(`${sound.kind}/`.length)}.ogg`;
    if (!id.startsWith(`${sound.kind}/`) || !/^[a-z0-9]+(-[a-z0-9]+)*$/.test(id.slice(`${sound.kind}/`.length))) {
      problem(`${at}.id`, `must be ${sound.kind}/<lowercase-kebab-case>`);
    } else if (file !== expected) {
      problem(`${at}.file`, `must be "${expected}", after the sound id`);
    }
    if (sound.kind === 'sfx' && loop) problem(`${at}.loop`, 'a one-shot (sfx) never loops');
    if (Object.hasOwn(sounds, id)) problem(`${at}.id`, 'is used by another sound');
    else sounds[id] = sound;
  }
  return { sounds, issues };
}

/** Every sound of the game built in (src/assets/sounds.json), checked as it loads. */
export const sounds: SoundRegistry = loadSounds(file);

/** The sound `id`, if `registry` has it. */
export function soundOf(registry: SoundRegistry, id: SoundId): Sound | null {
  return Object.hasOwn(registry, id) ? registry[id]! : null;
}

/**
 * Every problem in sounds.json (`json`, parsed) and in how `content` uses it: each sound the
 * content names is in the registry, of the kind its place needs, and each sound's file is in
 * `files` and keeps the contract: Ogg Vorbis at 44.1 kHz, stereo music and ambience, mono
 * one-shots, within its kind's budget, and a loop at least SHORTEST_LOOP seconds long.
 */
export function validateSounds(json: unknown, content: Content, files: SoundFiles): AssetIssue[] {
  const { sounds: registry, issues } = readSounds(json);
  const named = (id: SoundId, kind: SoundKind | null, file: string, field: string) => {
    const sound = soundOf(registry, id);
    if (!sound) issues.push({ file, field, message: `"${id}" is not in the sound registry` });
    else if (kind && sound.kind !== kind) issues.push({ file, field, message: `"${id}" is ${sound.kind}, not ${kind}` });
  };
  for (const [id, room] of Object.entries(content.rooms)) {
    const at = `content/rooms/${id}.json`;
    if (room.music !== undefined) named(room.music, 'music', at, 'music');
    if (room.ambience !== undefined) named(room.ambience, 'ambience', at, 'ambience');
    room.hotspots.forEach((hotspot, h) =>
      hotspot.interactions.forEach((interaction, i) =>
        effectSounds(interaction.effects, `hotspots[${h}].interactions[${i}].effects`, (id, kind, field) => named(id, kind, at, field)),
      ),
    );
    room.onStart?.forEach((reaction, r) =>
      effectSounds(reaction.effects, `onStart[${r}].effects`, (id, kind, field) => named(id, kind, at, field)),
    );
  }
  for (const [id, item] of Object.entries(content.items)) {
    item.uses?.forEach((use, u) =>
      effectSounds(use.effects, `items.${id}.uses[${u}].effects`, (soundId, kind, field) =>
        named(soundId, kind, 'content/items.json', field),
      ),
    );
    item.onUse?.forEach((reaction, r) =>
      effectSounds(reaction.effects, `items.${id}.onUse[${r}].effects`, (soundId, kind, field) =>
        named(soundId, kind, 'content/items.json', field),
      ),
    );
  }
  for (const sound of Object.values(registry)) issues.push(...soundFileIssues(sound, files));
  return issues;
}

function effectSounds(effects: readonly Effect[], at: string, named: (id: SoundId, kind: SoundKind | null, field: string) => void) {
  effects.forEach((effect, e) => {
    if ('sound' in effect) named(effect.sound, null, `${at}[${e}].sound`);
    if ('music' in effect && effect.music !== null) named(effect.music, 'music', `${at}[${e}].music`);
    if ('connect' in effect && effect.onSolved) effectSounds(effect.onSolved, `${at}[${e}].onSolved`, named);
    if ('prompt' in effect) effect.options.forEach((o, n) => effectSounds(o.effects, `${at}[${e}].options[${n}].effects`, named));
  });
}

function soundFileIssues(sound: Sound, files: SoundFiles): AssetIssue[] {
  const field = `sounds[id=${sound.id}].file`;
  const bytes = Object.hasOwn(files, sound.file) ? files[sound.file] : undefined;
  if (!bytes) return [{ file: SOUNDS_FILE, field, message: `"${sound.file}" is not under public/` }];
  const at = `public/${sound.file}`;
  const ogg = readOgg(bytes);
  if (!ogg) return [{ file: at, field: 'format', message: 'is not Ogg Vorbis' }];
  const issues: AssetIssue[] = [];
  if (ogg.sampleRate !== SAMPLE_RATE) issues.push({ file: at, field: 'format: sample rate', message: `is ${ogg.sampleRate} Hz, not ${SAMPLE_RATE}` });
  if (ogg.channels !== CHANNELS[sound.kind]) {
    issues.push({ file: at, field: 'format: channels', message: `has ${ogg.channels}, a ${sound.kind} sound has ${CHANNELS[sound.kind]}` });
  }
  if (bytes.length > SOUND_BUDGET[sound.kind]) {
    issues.push({ file: at, field: 'budget: size', message: `is ${bytes.length} bytes, over the ${sound.kind} budget of ${SOUND_BUDGET[sound.kind]}` });
  }
  if (sound.loop && ogg.seconds < SHORTEST_LOOP) {
    issues.push({ file: at, field: 'loop: length', message: `loops after ${ogg.seconds.toFixed(1)} s, under ${SHORTEST_LOOP} s` });
  }
  return issues;
}

/**
 * An Ogg Vorbis file's channels, sample rate and length, from its first page's identification
 * header and its last page's granule position; null for anything else.
 */
export function readOgg(bytes: Uint8Array): { channels: number; sampleRate: number; seconds: number } | null {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const capture = (at: number) => at + 4 <= bytes.length && bytes[at] === 0x4f && bytes[at + 1] === 0x67 && bytes[at + 2] === 0x67 && bytes[at + 3] === 0x53;
  if (!capture(0) || bytes.length < 58) return null;
  const segments = bytes[26]!;
  const header = 27 + segments;
  // The identification header: packet type 1, "vorbis", version, channels, sample rate.
  const vorbis = [0x01, 0x76, 0x6f, 0x72, 0x62, 0x69, 0x73];
  if (header + 16 > bytes.length || vorbis.some((b, i) => bytes[header + i] !== b)) return null;
  const channels = bytes[header + 11]!;
  const sampleRate = view.getUint32(header + 12, true);
  let last = -1;
  for (let at = bytes.length - 27; at >= 0; at--) {
    if (capture(at)) {
      last = at;
      break;
    }
  }
  if (last < 0 || sampleRate === 0) return null;
  const granule = view.getUint32(last + 6, true) + view.getUint32(last + 10, true) * 2 ** 32;
  return { channels, sampleRate, seconds: granule / sampleRate };
}

function loadSounds(json: unknown): SoundRegistry {
  const { sounds: registry, issues } = readSounds(json);
  if (issues.length === 0) return registry;
  const problems = issues.map(({ file, field, message }) => `  ${file} ${field}: ${message}`);
  throw new Error(`The sound registry doesn't hold together:\n${problems.join('\n')}`);
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
