import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../src/app/session';
import type { SoundRegistry } from '../../src/assets/sounds';
import { type DialogueTurn, newGame } from '../../src/domain';
import { createVoiceBurst, createWebAudio, silentPlayer, voiceProfile } from '../../src/presentation/audio';
import { type DialogueBackend, mountUi } from '../../src/presentation/ui';
import { createMuteToggle, MUTED_KEY, VOICES_KEY, VOLUME_KEYS } from '../../src/presentation/ui/mute';
import { bounds, content, editedRoom } from './fixtures/content';

interface FakeAudioParam {
  value: number;
  targets: Array<[number, number, number]>;
  setValues: Array<[number, number]>;
  ramps: Array<[number, number]>;
  setValueAtTime(v: number, t: number): void;
  linearRampToValueAtTime(v: number, t: number): void;
  setTargetAtTime(v: number, t: number, tc: number): void;
}

function fakeParam(initial = 1): FakeAudioParam {
  const param: FakeAudioParam = {
    value: initial,
    targets: [],
    setValues: [],
    ramps: [],
    setValueAtTime(v, t) {
      param.value = v;
      param.setValues.push([v, t]);
    },
    linearRampToValueAtTime(v, t) {
      param.value = v;
      param.ramps.push([v, t]);
    },
    setTargetAtTime(v, t, tc) {
      param.value = v;
      param.targets.push([v, t, tc]);
    },
  };
  return param;
}

class FakeNode {
  connectedTo: unknown[] = [];
  connect<T>(dest: T): T {
    this.connectedTo.push(dest);
    return dest;
  }
}

class FakeGainNode extends FakeNode {
  gain = fakeParam(1);
}

class FakeBufferSourceNode extends FakeNode {
  buffer: unknown = null;
  loop = false;
  started = 0;
  stopped: number[] = [];
  start() {
    this.started += 1;
  }
  stop(when = 0) {
    this.stopped.push(when);
  }
}

class FakeOscillatorNode extends FakeNode {
  type: OscillatorType = 'sine';
  frequency = fakeParam(440);
  started: number[] = [];
  stopped: number[] = [];
  start(when = 0) {
    this.started.push(when);
  }
  stop(when = 0) {
    this.stopped.push(when);
  }
}

function installFakeWebAudio() {
  const contexts: FakeAudioContext[] = [];
  class FakeAudioContext {
    currentTime = 0;
    state: AudioContextState = 'running';
    destination = { kind: 'destination' };
    gains: FakeGainNode[] = [];
    sources: FakeBufferSourceNode[] = [];
    oscillators: FakeOscillatorNode[] = [];
    constructor() {
      contexts.push(this);
    }
    createGain() {
      const node = new FakeGainNode();
      this.gains.push(node);
      return node;
    }
    createBufferSource() {
      const node = new FakeBufferSourceNode();
      this.sources.push(node);
      return node;
    }
    createOscillator() {
      const node = new FakeOscillatorNode();
      this.oscillators.push(node);
      return node;
    }
    async decodeAudioData() {
      return { duration: 10 } as AudioBuffer;
    }
    async resume() {
      this.state = 'running';
    }
    async suspend() {
      this.state = 'suspended';
    }
  }
  const win = window as unknown as { AudioContext?: unknown };
  const prevAudioContext = win.AudioContext;
  const prevFetch = globalThis.fetch;
  win.AudioContext = FakeAudioContext;
  globalThis.fetch = vi.fn(
    async () =>
      ({
        ok: true,
        arrayBuffer: async () => new ArrayBuffer(4),
      }) as Response,
  );
  return {
    contexts,
    restore() {
      win.AudioContext = prevAudioContext;
      globalThis.fetch = prevFetch;
    },
  };
}

const REGISTRY: SoundRegistry = {
  'music/theme': { id: 'music/theme', kind: 'music', file: 'sounds/music/theme.ogg', loop: true },
  'ambience/rain': { id: 'ambience/rain', kind: 'ambience', file: 'sounds/ambience/rain.ogg', loop: true },
  'sfx/pop': { id: 'sfx/pop', kind: 'sfx', file: 'sounds/sfx/pop.ogg', loop: false },
};

const flushMicrotasks = async () => {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
};

describe('per-channel audio volumes and voice blips (presentation/audio.ts)', () => {
  let fake: ReturnType<typeof installFakeWebAudio>;

  beforeEach(() => {
    fake = installFakeWebAudio();
  });

  afterEach(() => {
    fake.restore();
    vi.useRealTimers();
  });

  it('tracks clamped per-channel volumes and voicesEnabled on silentPlayer without throwing', () => {
    const player = silentPlayer();
    expect([player.volume?.('music'), player.volume?.('ambience'), player.volume?.('sfx')]).toEqual([1, 1, 1]);
    player.setVolume?.('music', 0.4);
    player.setVolume?.('ambience', -5);
    player.setVolume?.('sfx', 9);
    expect([player.volume?.('music'), player.volume?.('ambience'), player.volume?.('sfx')]).toEqual([0.4, 0, 1]);
    expect(player.voicesEnabled?.()).toBe(true);
    player.setVoicesEnabled?.(false);
    expect(player.voicesEnabled?.()).toBe(false);
    expect(() => player.blip?.('mayor')).not.toThrow();
  });

  it('scales music, ambience, and sfx channel gains live without restarting active loops', async () => {
    const player = createWebAudio(document, REGISTRY);
    // Volumes configured before unlock are applied as soon as the AudioContext unlocks.
    player.setVolume?.('music', 0.6);
    player.setVolume?.('ambience', 0.25);
    player.setMusic('music/theme', 0);
    player.setAmbience('ambience/rain', 0);

    document.dispatchEvent(new Event('pointerdown'));
    await flushMicrotasks();

    const ctx = fake.contexts[0]!;
    // Gains created on unlock: [master, musicBus, ambienceBus, sfxBus], then fade gains for music & ambience.
    const [, musicBus, ambienceBus, sfxBus] = ctx.gains;
    expect(musicBus!.gain.value).toBeCloseTo(0.6);
    expect(ambienceBus!.gain.value).toBeCloseTo(0.25);
    expect(sfxBus!.gain.value).toBeCloseTo(1);
    expect(ctx.sources).toHaveLength(2);
    expect(ctx.sources.every((s) => s.started === 1 && s.stopped.length === 0)).toBe(true);

    // Live updates adjust channel bus gain smoothly without creating or stopping buffer sources.
    ctx.currentTime = 2.5;
    player.setVolume?.('music', 0.3);
    player.setVolume?.('ambience', 0.8);
    player.setVolume?.('sfx', 0.5);

    expect(musicBus!.gain.targets.at(-1)).toEqual([0.3, 2.5, 0.03]);
    expect(ambienceBus!.gain.targets.at(-1)).toEqual([0.8, 2.5, 0.03]);
    expect(sfxBus!.gain.targets.at(-1)).toEqual([0.5, 2.5, 0.03]);
    expect(ctx.sources).toHaveLength(2);
    expect(ctx.sources.every((s) => s.stopped.length === 0)).toBe(true);

    // One-shot SFX connects through the sfx bus so sfx volume scales it live.
    player.play('sfx/pop');
    await flushMicrotasks();
    const sfxSource = ctx.sources[2]!;
    const sfxGain = sfxSource.connectedTo[0] as FakeGainNode;
    expect(sfxGain.connectedTo).toContain(sfxBus);
  });

  it('derives distinct, deterministic voice profiles for deep, mid, bright, and unknown speakers', () => {
    const mayor = voiceProfile('mayor');
    const bouncer = voiceProfile('bouncer');
    const ram = voiceProfile('gordon-ram-sey');
    const player = voiceProfile('player');
    const sheryl = voiceProfile('sheryl-caw');
    const crow = voiceProfile('crow');
    const chick = voiceProfile('little-chick');

    expect(bouncer.freq).toBeLessThan(player.freq);
    expect(ram.freq).toBeLessThan(player.freq);
    expect(mayor.freq).toBeLessThan(player.freq);
    expect(player.freq).toBeLessThan(sheryl.freq);
    expect(player.freq).toBeLessThan(crow.freq);
    expect(player.freq).toBeLessThan(chick.freq);
    expect(voiceProfile('custom-npc-42')).toEqual(voiceProfile('custom-npc-42'));
  });

  it('synthesizes rate-limited voice blips respecting mute, voicesEnabled, sfx volume, and context state', () => {
    const player = createWebAudio(document, REGISTRY);
    // Safe before unlock (no AudioContext yet).
    expect(() => player.blip?.('mayor')).not.toThrow();

    document.dispatchEvent(new Event('pointerdown'));
    const ctx = fake.contexts[0]!;
    const sfxBus = ctx.gains[3]!;

    // First blip plays through sfxBus with a short envelope and pitch bend.
    ctx.currentTime = 1.0;
    player.blip?.('sheryl-caw');
    expect(ctx.oscillators).toHaveLength(1);
    const osc = ctx.oscillators[0]!;
    expect(osc.type).toBe('triangle');
    expect(osc.frequency.setValues[0]![0]).toBeCloseTo(voiceProfile('sheryl-caw').freq);
    expect(osc.stopped[0]! - osc.started[0]!).toBeLessThan(0.08);
    expect((osc.connectedTo[0] as FakeGainNode).connectedTo).toContain(sfxBus);

    // Rate-limited: a blip immediately after (< 55ms) is skipped so bursts never buzz.
    ctx.currentTime = 1.02;
    player.blip?.('sheryl-caw');
    expect(ctx.oscillators).toHaveLength(1);

    // Respects muted, voicesEnabled, sfx volume = 0, and suspended state.
    ctx.currentTime = 1.2;
    player.setMuted(true);
    player.blip?.('mayor');
    expect(ctx.oscillators).toHaveLength(1);
    player.setMuted(false);

    player.setVoicesEnabled?.(false);
    player.blip?.('mayor');
    expect(ctx.oscillators).toHaveLength(1);
    player.setVoicesEnabled?.(true);

    player.setVolume?.('sfx', 0);
    player.blip?.('mayor');
    expect(ctx.oscillators).toHaveLength(1);
    player.setVolume?.('sfx', 0.7);

    ctx.state = 'suspended';
    player.blip?.('mayor');
    expect(ctx.oscillators).toHaveLength(1);
    ctx.state = 'running';

    // Once active and unmuted, blips play again after the rate-limit gap.
    ctx.currentTime = 1.4;
    player.blip?.('mayor');
    expect(ctx.oscillators).toHaveLength(2);
  });

  it('plays 2–4 blips scaled by line length and cancels pending blips on stop()', () => {
    vi.useFakeTimers();
    const calls: string[] = [];
    const burst = createVoiceBurst({ blip: (who) => calls.push(who) });

    burst.speak('player', 'Hi.');
    expect(calls).toEqual(['player']);
    vi.advanceTimersByTime(500);
    expect(calls).toHaveLength(2);

    calls.length = 0;
    burst.speak('mayor', 'This is a rather long statement from the Mayor of Punland herself.');
    expect(calls).toEqual(['mayor']);
    vi.advanceTimersByTime(500);
    expect(calls).toHaveLength(4);

    // Stop cancels remaining scheduled blips immediately.
    calls.length = 0;
    burst.speak('sheryl-caw', 'Come back when that guitar actually plays a note!');
    expect(calls).toEqual(['sheryl-caw']);
    burst.stop();
    vi.advanceTimersByTime(500);
    expect(calls).toEqual(['sheryl-caw']);
  });
});

describe('audio settings popover UI (presentation/ui/mute.ts)', () => {
  let root: HTMLElement;

  beforeEach(() => {
    localStorage.clear();
    root = document.createElement('div');
    document.body.append(root);
  });

  afterEach(() => {
    root.remove();
    localStorage.clear();
  });

  it('opens/closes the popover, persists channel volumes and voice blips, and closes on Escape or outside click', () => {
    const player = silentPlayer();
    const { element: muteBtn, settings } = createMuteToggle(document, player);
    root.append(muteBtn, settings);

    // Mute button behavior stays intact.
    expect(muteBtn.getAttribute('aria-label')).toBe('Mute');
    expect(muteBtn.getAttribute('aria-pressed')).toBe('false');

    const toggle = settings.querySelector<HTMLButtonElement>('.audio-settings-toggle')!;
    const popover = settings.querySelector<HTMLElement>('.audio-settings-popover')!;
    expect(toggle.getAttribute('aria-expanded')).toBe('false');
    expect(popover.hidden).toBe(true);

    // Open popover -> focuses first slider (Music).
    toggle.click();
    expect(toggle.getAttribute('aria-expanded')).toBe('true');
    expect(popover.hidden).toBe(false);
    const musicSlider = popover.querySelector<HTMLInputElement>('input[data-channel="music"]')!;
    const ambienceSlider = popover.querySelector<HTMLInputElement>('input[data-channel="ambience"]')!;
    const sfxSlider = popover.querySelector<HTMLInputElement>('input[data-channel="sfx"]')!;
    const voiceToggle = popover.querySelector<HTMLInputElement>('.audio-settings-checkbox')!;
    expect(document.activeElement).toBe(musicSlider);

    // Adjust sliders -> updates player live and persists to localStorage.
    musicSlider.value = '40';
    musicSlider.dispatchEvent(new Event('input', { bubbles: true }));
    ambienceSlider.value = '25';
    ambienceSlider.dispatchEvent(new Event('input', { bubbles: true }));
    sfxSlider.value = '75';
    sfxSlider.dispatchEvent(new Event('input', { bubbles: true }));

    expect([player.volume?.('music'), player.volume?.('ambience'), player.volume?.('sfx')]).toEqual([0.4, 0.25, 0.75]);
    expect(localStorage.getItem(VOLUME_KEYS.music)).toBe('0.4');
    expect(localStorage.getItem(VOLUME_KEYS.ambience)).toBe('0.25');
    expect(localStorage.getItem(VOLUME_KEYS.sfx)).toBe('0.75');

    // Toggle voice blips off -> updates player and persists.
    voiceToggle.checked = false;
    voiceToggle.dispatchEvent(new Event('change', { bubbles: true }));
    expect(player.voicesEnabled?.()).toBe(false);
    expect(localStorage.getItem(VOICES_KEY)).toBe('false');

    // Clicking inside the popover keeps it open.
    popover.click();
    expect(popover.hidden).toBe(false);

    // Pressing Escape closes the popover and returns focus to the toggle button.
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    expect(popover.hidden).toBe(true);
    expect(toggle.getAttribute('aria-expanded')).toBe('false');
    expect(document.activeElement).toBe(toggle);

    // Reopen and click outside -> closes popover.
    toggle.click();
    expect(popover.hidden).toBe(false);
    document.body.click();
    expect(popover.hidden).toBe(true);
    expect(toggle.getAttribute('aria-expanded')).toBe('false');

    // Reloading restores all persisted preferences onto a fresh player and UI.
    localStorage.setItem(MUTED_KEY, 'true');
    const reloaded = silentPlayer();
    const rebuilt = createMuteToggle(document, reloaded);
    expect(reloaded.muted()).toBe(true);
    expect([reloaded.volume?.('music'), reloaded.volume?.('ambience'), reloaded.volume?.('sfx')]).toEqual([0.4, 0.25, 0.75]);
    expect(reloaded.voicesEnabled?.()).toBe(false);
    expect(rebuilt.settings.querySelector<HTMLInputElement>('input[data-channel="music"]')!.value).toBe('40');
    expect(rebuilt.settings.querySelector<HTMLInputElement>('.audio-settings-checkbox')!.checked).toBe(false);
  });
});

describe('speech and dialogue voice blips integration', () => {
  let container: HTMLElement;

  beforeEach(() => {
    vi.useFakeTimers();
    localStorage.clear();
    container = document.createElement('div');
    document.body.append(container);
  });

  afterEach(() => {
    container.remove();
    vi.useRealTimers();
    localStorage.clear();
  });

  function mountWithSound(given = content) {
    const blips: string[] = [];
    const sound = {
      ...silentPlayer(),
      blip: (speaker: string) => blips.push(speaker),
    };
    const answers: ((turn: DialogueTurn | null) => void)[] = [];
    const dialogue: DialogueBackend = {
      turn: () => new Promise((resolve) => answers.push(resolve)),
    };
    const game = new GameSession(given, newGame(given), { save: async () => {} });
    const canvas = document.createElement('canvas');
    const renderer = {
      picksHotspots: false,
      canvas: () => canvas,
      onResize: () => () => {},
      frame: () => () => {},
      hotspotBounds: (id: string) => bounds[given.rooms[game.state.room]!.model]?.[id] ?? null,
      anchor: () => ({ x: 560, y: 300 }),
      panned: () => false,
    };
    const ui = mountUi(container, game, renderer, { hover: () => {}, left: () => {} }, dialogue, () => [], undefined, sound);
    ui.shown();
    return { game, ui, blips, answers };
  }

  it('plays voice blips when speech lines appear and stops them on skip', () => {
    const given = editedRoom('street', (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions[0].effects = [
        { say: 'That is a mighty fine sign standing outside the pub tonight!' },
      ];
    });
    const { game, blips } = mountWithSound(given);
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
    expect(blips).toEqual(['player']);
    game.dispatch({ type: 'skip' });
    vi.advanceTimersByTime(500);
    // Remaining blips were cancelled when the line was skipped.
    expect(blips).toEqual(['player']);
  });

  it('plays voice blips when a character replies in dialogue and stops them on Leave', async () => {
    const { game, ui, blips, answers } = mountWithSound();
    game.dispatch({ type: 'activate', hotspot: 'door' });
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
    ui.shown();
    game.dispatch({ type: 'activate', hotspot: 'bartender' });
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });

    answers.shift()!({
      line: 'Welcome to the Three Crows, kid. Grab a stool and tell me what brings you to Punland.',
      options: [{ text: 'Just looking around.', reaches_goal: false }],
      goal_reached: false,
      ended: false,
    });
    await flushMicrotasks();
    expect(blips).toEqual(['bartender']);
    vi.advanceTimersByTime(400);
    expect(blips).toEqual(['bartender', 'bartender', 'bartender', 'bartender']);

    // Next turn: dismiss early via Leave cancels any remaining scheduled blips.
    blips.length = 0;
    container.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
    answers.shift()!({
      line: 'Well, keep your ears open and your guitar tuned up for tonight.',
      options: [],
      goal_reached: false,
      ended: false,
    });
    await flushMicrotasks();
    expect(blips).toEqual(['bartender']);
    container.querySelector<HTMLButtonElement>('.dialogue-leave')!.click();
    vi.advanceTimersByTime(400);
    expect(blips).toEqual(['bartender']);
  });
});
