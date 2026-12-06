import { type SoundRegistry, soundOf } from '../assets/sounds';
import type { SoundId } from '../domain';

export type AudioChannel = 'music' | 'ambience' | 'sfx';

export interface VoiceProfile {
  /** Base oscillator frequency in Hz. */
  freq: number;
  /** End pitch ratio across the ~45ms chirp (e.g. 1.08 lifts gently). */
  bend: number;
  /** Soft waveform suited to the character. */
  wave: 'sine' | 'triangle';
}

/**
 * What the game hears: the music and ambience under a room, one-shots over them, character voice
 * blips, per-channel volumes, and the player's mute. A sound is named by its id in the sound
 * registry (src/assets/sounds.json); an id the registry doesn't have, or a file that won't load, is
 * silence, never an error.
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
  /** Per-channel volume in [0, 1] (default 1). */
  volume?(channel: AudioChannel): number;
  setVolume?(channel: AudioChannel, value: number): void;
  /** Whether pitched character voice blips play during speech and dialogue (default true). */
  voicesEnabled?(): boolean;
  setVoicesEnabled?(enabled: boolean): void;
  /** A short, soft, character-pitched synth chirp during speech or dialogue. */
  blip?(speaker: string): void;
}

/** How loud each layer plays, out of 1. */
const LEVEL = { music: 0.45, ambience: 0.35, sfx: 0.8, blip: 0.16 } as const;

/** Minimum time between voice blips (seconds) so bursts never buzz harshly. */
const MIN_BLIP_GAP_S = 0.055;
/** Length of a single voice blip envelope (seconds). */
const BLIP_DURATION_S = 0.045;
/** Subtle musical inflection cycled across consecutive blips in a burst. */
const BLIP_CADENCE = [1, 1.06, 0.96, 1.03] as const;

/** Named character voice profiles: warm/deep for larger or gruffer voices, bright/chirpy for birds. */
const NAMED_VOICES: Record<string, VoiceProfile> = {
  bouncer: { freq: 155, bend: 0.96, wave: 'triangle' },
  'gordon-ram-sey': { freq: 170, bend: 0.94, wave: 'triangle' },
  'song-master': { freq: 185, bend: 1.04, wave: 'sine' },
  mayor: { freq: 195, bend: 1.03, wave: 'triangle' },
  cop: { freq: 205, bend: 0.97, wave: 'triangle' },
  rival: { freq: 220, bend: 1.05, wave: 'triangle' },
  bartender: { freq: 235, bend: 1.04, wave: 'triangle' },
  'shop-owner': { freq: 270, bend: 1.06, wave: 'sine' },
  player: { freq: 330, bend: 1.08, wave: 'triangle' },
  protagonist: { freq: 330, bend: 1.08, wave: 'triangle' },
  paws: { freq: 330, bend: 1.08, wave: 'triangle' },
  'second-crow': { freq: 390, bend: 0.95, wave: 'triangle' },
  'edgar-caw': { freq: 390, bend: 0.95, wave: 'triangle' },
  'third-crow': { freq: 440, bend: 1.06, wave: 'triangle' },
  'russell-caw': { freq: 440, bend: 1.06, wave: 'triangle' },
  crow: { freq: 500, bend: 1.09, wave: 'triangle' },
  crowd: { freq: 495, bend: 1.08, wave: 'triangle' },
  'sheryl-caw': { freq: 525, bend: 1.1, wave: 'triangle' },
};

const FALLBACK_FREQS = [215, 245, 280, 315, 355, 405, 460, 515] as const;

function clampVolume(value: number): number {
  if (!Number.isFinite(value)) return 1;
  return Math.min(1, Math.max(0, value));
}

function hashSpeaker(speaker: string): number {
  let hash = 2166136261;
  for (let i = 0; i < speaker.length; i += 1) {
    hash ^= speaker.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

/** Deterministic pitch and timbre for a speaker id. */
export function voiceProfile(speaker: string): VoiceProfile {
  const key = speaker.trim().toLowerCase();
  const named = NAMED_VOICES[key];
  if (named) return named;
  if (/(chick|bird|caw|crow|pidge|owl|hen|cluck|egg)/.test(key)) {
    const hash = hashSpeaker(key);
    return { freq: 470 + (hash % 110), bend: 1.09, wave: hash % 2 === 0 ? 'triangle' : 'sine' };
  }
  if (/(mayor|bouncer|ram|bull|bear|boss)/.test(key)) {
    const hash = hashSpeaker(key);
    return { freq: 160 + (hash % 45), bend: 0.97, wave: 'triangle' };
  }
  const hash = hashSpeaker(key || 'voice');
  return {
    freq: FALLBACK_FREQS[hash % FALLBACK_FREQS.length]!,
    bend: hash % 3 === 0 ? 0.97 : 1.06,
    wave: hash % 2 === 0 ? 'triangle' : 'sine',
  };
}

export interface VoiceBurst {
  /** Plays a short rhythmic burst of 2–4 soft voice blips scaled gently by line length. */
  speak(speaker: string, text: string): void;
  /** Cancels any pending blips (on skip, dismiss, hush, or room change). */
  stop(): void;
}

/**
 * Schedules a brief rhythmic burst of character voice blips when a speech or dialogue line appears,
 * cancelling any previous burst so skipping or changing rooms stays crisp and never overlaps.
 */
export function createVoiceBurst(sound?: Pick<SoundPlayer, 'blip'>): VoiceBurst {
  let timers: ReturnType<typeof setTimeout>[] = [];
  const stop = () => {
    for (const timer of timers) clearTimeout(timer);
    timers = [];
  };
  return {
    speak(speaker, text) {
      stop();
      if (!sound?.blip) return;
      const trimmed = text.trim();
      if (!trimmed || trimmed === '…') return;
      const count = trimmed.length <= 16 ? 2 : trimmed.length <= 48 ? 3 : 4;
      sound.blip(speaker);
      for (let i = 1; i < count; i += 1) {
        const delayMs = i * 85;
        timers.push(
          setTimeout(() => {
            sound.blip?.(speaker);
          }, delayMs),
        );
      }
    },
    stop,
  };
}

/** A player that plays nothing, where the browser has no Web Audio (and in unit tests). */
export function silentPlayer(): SoundPlayer {
  let muted = false;
  const volumes: Record<AudioChannel, number> = { music: 1, ambience: 1, sfx: 1 };
  let voices = true;
  return {
    setMusic() {},
    setAmbience() {},
    play() {},
    muted: () => muted,
    setMuted: (m) => void (muted = m),
    volume: (channel) => volumes[channel],
    setVolume: (channel, value) => void (volumes[channel] = clampVolume(value)),
    voicesEnabled: () => voices,
    setVoicesEnabled: (enabled) => void (voices = enabled),
    blip() {},
  };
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
  let buses: Record<AudioChannel, GainNode> | null = null;
  let muted = false;
  let voices = true;
  const volumes: Record<AudioChannel, number> = { music: 1, ambience: 1, sfx: 1 };
  let lastBlipAt = -Infinity;
  let blipStep = 0;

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
  const layer = (channel: 'music' | 'ambience', level: number) => {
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
        if (!buffer || !ctx || !buses || mine !== turn) return;
        const source = ctx.createBufferSource();
        source.buffer = buffer;
        source.loop = soundOf(registry, id)?.loop ?? false;
        const gain = ctx.createGain();
        const now = ctx.currentTime;
        gain.gain.setValueAtTime(0, now);
        gain.gain.linearRampToValueAtTime(level, now + ms / 1000);
        source.connect(gain).connect(buses[channel]);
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
  const music = layer('music', LEVEL.music);
  const ambience = layer('ambience', LEVEL.ambience);

  const unlock = () => {
    if (!ctx) {
      ctx = new Context();
      master = ctx.createGain();
      master.gain.value = muted ? 0 : 1;
      master.connect(ctx.destination);
      const makeBus = (channel: AudioChannel) => {
        const bus = ctx!.createGain();
        bus.gain.value = volumes[channel];
        bus.connect(master!);
        return bus;
      };
      buses = { music: makeBus('music'), ambience: makeBus('ambience'), sfx: makeBus('sfx') };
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
        if (!buffer || !ctx || !buses) return;
        const source = ctx.createBufferSource();
        source.buffer = buffer;
        const gain = ctx.createGain();
        gain.gain.value = LEVEL.sfx * volume;
        source.connect(gain).connect(buses.sfx);
        source.start();
      });
    },
    muted: () => muted,
    setMuted(value) {
      muted = value;
      if (ctx && master) master.gain.setTargetAtTime(muted ? 0 : 1, ctx.currentTime, 0.05);
    },
    volume: (channel) => volumes[channel],
    setVolume(channel, value) {
      const clamped = clampVolume(value);
      volumes[channel] = clamped;
      if (ctx && buses) {
        const param = buses[channel].gain;
        if (typeof param.setTargetAtTime === 'function') param.setTargetAtTime(clamped, ctx.currentTime, 0.03);
        else param.value = clamped;
      }
    },
    voicesEnabled: () => voices,
    setVoicesEnabled(enabled) {
      voices = enabled;
    },
    blip(speaker) {
      if (muted || !voices || volumes.sfx <= 0 || doc.hidden) return;
      if (!ctx || !buses || ctx.state === 'suspended') return;
      if (typeof ctx.createOscillator !== 'function') return;
      const now = ctx.currentTime;
      if (now - lastBlipAt < MIN_BLIP_GAP_S) return;
      lastBlipAt = now;

      const profile = voiceProfile(speaker);
      const inflection = BLIP_CADENCE[blipStep % BLIP_CADENCE.length]!;
      blipStep = (blipStep + 1) % BLIP_CADENCE.length;
      const startFreq = profile.freq * inflection;
      const endFreq = startFreq * profile.bend;

      const osc = ctx.createOscillator();
      osc.type = profile.wave;
      osc.frequency.setValueAtTime(startFreq, now);
      osc.frequency.linearRampToValueAtTime(endFreq, now + BLIP_DURATION_S);

      const env = ctx.createGain();
      env.gain.setValueAtTime(0.0001, now);
      env.gain.linearRampToValueAtTime(LEVEL.blip, now + 0.007);
      env.gain.linearRampToValueAtTime(0.0001, now + BLIP_DURATION_S);

      osc.connect(env).connect(buses.sfx);
      osc.start(now);
      osc.stop(now + BLIP_DURATION_S + 0.008);
    },
  };
}

