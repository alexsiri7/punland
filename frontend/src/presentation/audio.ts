import { type SoundRegistry, soundOf } from '../assets/sounds';
import type { SoundId } from '../domain';

/**
 * What the game hears: the music and ambience under a room, one-shots over them, and the
 * player's mute. A sound is named by its id in the sound registry (src/assets/sounds.json); an id
 * the registry doesn't have, or a file that won't load, is silence, never an error.
 */
export interface SoundPlayer {
  /** The music to loop now, cross-faded over `ms` from what played; the same music carries on. */
  setMusic(id: SoundId | null, ms: number): void;
  /** The room's ambience, under the music, the same way. */
  setAmbience(id: SoundId | null, ms: number): void;
  /** A one-shot, over the rest; `volume` (default 1) scales the SFX level for subtle sounds. */
  play(id: SoundId, volume?: number): void;
  muted(): boolean;
  setMuted(muted: boolean): void;
}

/** How loud each layer plays, out of 1. */
const LEVEL = { music: 0.45, ambience: 0.35, sfx: 0.8 } as const;

/** A player that plays nothing, where the browser has no Web Audio (and in unit tests). */
export function silentPlayer(): SoundPlayer {
  let muted = false;
  return { setMusic() {}, setAmbience() {}, play() {}, muted: () => muted, setMuted: (m) => void (muted = m) };
}

/**
 * The Web Audio player for `registry`, loading files from `base` (the site's root). Browsers
 * let a page make sound only after the player's first click or key press, so until then it only
 * remembers what should play, and starts it then. While the page is hidden it pauses.
 */
export function createWebAudio(doc: Document, registry: SoundRegistry, base = '/'): SoundPlayer {
  const view = doc.defaultView as (Window & { AudioContext?: typeof AudioContext }) | null;
  const Context = view?.AudioContext;
  if (!Context) return silentPlayer();
  let ctx: AudioContext | null = null;
  let master: GainNode | null = null;
  let muted = false;
  const buffers = new Map<SoundId, Promise<AudioBuffer | null>>();
  const load = (id: SoundId): Promise<AudioBuffer | null> => {
    const sound = soundOf(registry, id);
    if (!ctx || !sound) return Promise.resolve(null);
    let buffer = buffers.get(id);
    if (!buffer) {
      const context = ctx;
      buffer = fetch(base + sound.file)
        .then((response) => (response.ok ? response.arrayBuffer() : null))
        .then((bytes) => (bytes ? context.decodeAudioData(bytes) : null))
        .catch(() => null);
      buffers.set(id, buffer);
    }
    return buffer;
  };

  /** A looping layer (music or ambience): what it should play, and what it plays. */
  const layer = (level: number) => {
    let wanted: SoundId | null = null;
    let playing: { id: SoundId; source: AudioBufferSourceNode; gain: GainNode } | null = null;
    /** Bumped by each change, so a file that loads after a later change is dropped. */
    let turn = 0;
    const start = (ms: number) => {
      const mine = ++turn;
      if (playing && playing.id !== wanted) {
        const { source, gain } = playing;
        const now = ctx!.currentTime;
        gain.gain.setValueAtTime(gain.gain.value, now);
        gain.gain.linearRampToValueAtTime(0, now + ms / 1000);
        source.stop(now + ms / 1000 + 0.05);
        playing = null;
      }
      const id = wanted;
      if (id === null || playing) return;
      void load(id).then((buffer) => {
        if (!buffer || !ctx || !master || mine !== turn) return;
        const source = ctx.createBufferSource();
        source.buffer = buffer;
        source.loop = soundOf(registry, id)?.loop ?? false;
        const gain = ctx.createGain();
        const now = ctx.currentTime;
        gain.gain.setValueAtTime(0, now);
        gain.gain.linearRampToValueAtTime(level, now + ms / 1000);
        source.connect(gain).connect(master);
        source.start();
        playing = { id, source, gain };
      });
    };
    return {
      set(id: SoundId | null, ms: number) {
        if (id === wanted) return;
        wanted = id;
        if (ctx) start(ms);
      },
      /** The context has just started: play what is wanted, straight in. */
      unlocked: () => start(0),
    };
  };
  const music = layer(LEVEL.music);
  const ambience = layer(LEVEL.ambience);

  const unlock = () => {
    if (!ctx) {
      ctx = new Context();
      master = ctx.createGain();
      master.gain.value = muted ? 0 : 1;
      master.connect(ctx.destination);
      music.unlocked();
      ambience.unlocked();
    } else if (ctx.state === 'suspended' && !doc.hidden) void ctx.resume();
  };
  doc.addEventListener('pointerdown', unlock, true);
  doc.addEventListener('keydown', unlock, true);
  doc.addEventListener('visibilitychange', () => {
    if (!ctx) return;
    void (doc.hidden ? ctx.suspend() : ctx.resume());
  });

  return {
    setMusic: (id, ms) => music.set(id, ms),
    setAmbience: (id, ms) => ambience.set(id, ms),
    play(id, volume = 1) {
      void load(id).then((buffer) => {
        if (!buffer || !ctx || !master) return;
        const source = ctx.createBufferSource();
        source.buffer = buffer;
        const gain = ctx.createGain();
        gain.gain.value = LEVEL.sfx * volume;
        source.connect(gain).connect(master);
        source.start();
      });
    },
    muted: () => muted,
    setMuted(value) {
      muted = value;
      if (ctx && master) master.gain.setTargetAtTime(muted ? 0 : 1, ctx.currentTime, 0.05);
    },
  };
}
