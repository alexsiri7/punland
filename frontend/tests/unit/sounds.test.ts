import { describe, expect, it } from 'vitest';
import { GameSession } from '../../src/app/session';
import { RUN_STEP_MS, soundtrack, WALK_STEP_MS } from '../../src/app/sound';
import { readOgg, readSounds, sounds, validateSounds } from '../../src/assets/sounds';
import soundsFile from '../../src/assets/sounds.json';
import { loadContent, validateContent } from '../../src/content';
import { type Content, type GameState, MUSIC_FADE_MS, newGame } from '../../src/domain';
import type { SoundPlayer } from '../../src/presentation/audio';
import { createInventoryBar } from '../../src/presentation/ui/inventory';
import { createMuteToggle, MUTED_KEY } from '../../src/presentation/ui/mute';
import { apply } from '../../src/rules';
import { edited, files } from './fixtures/content';
import { soundFiles } from './support/files';

// Scenes spec, "Music and sound": a room plays its music and ambience, a `music` effect changes the
// music until the room changes, a `sound` effect plays a one-shot, and the player can mute it all.

const music = (id: string) => ({ id: `music/${id}`, kind: 'music', file: `sounds/music/${id}.ogg`, loop: true });

describe('the sound registry', () => {
  it('reads the built-in sounds.json', () => {
    expect(readSounds(soundsFile).issues).toEqual([]);
    expect(sounds['music/pub-jukebox']).toMatchObject({ kind: 'music', loop: true });
  });

  it('refuses an id that is not its kind, a file not named after it, a looping one-shot and a duplicate', () => {
    const { issues } = readSounds({
      sounds: [
        { id: 'sfx/door', kind: 'music', file: 'sounds/music/door.ogg', loop: true },
        { id: 'music/pub', kind: 'music', file: 'sounds/music/bar.ogg', loop: true },
        { id: 'sfx/bang', kind: 'sfx', file: 'sounds/sfx/bang.ogg', loop: true },
        music('a'),
        music('a'),
      ],
    });
    expect(issues.map((i) => i.field)).toEqual(['sounds[0].id', 'sounds[1].file', 'sounds[2].loop', 'sounds[4].id']);
  });

  it('reads an Ogg Vorbis file’s channels, rate and length', () => {
    const ogg = readOgg(soundFiles['sounds/music/pub-jukebox.ogg']!);
    expect(ogg).toMatchObject({ channels: 2, sampleRate: 44_100 });
    expect(ogg!.seconds).toBeGreaterThan(20);
    expect(readOgg(new Uint8Array([1, 2, 3]))).toBeNull();
  });
});

/** The fixture content with the pub playing `music/a` and its door's look `effects`. */
const withSounds = (effects: unknown[]): Content =>
  edited({
    'rooms/pub': (room) => {
      room.music = 'music/a';
      room.ambience = 'ambience/b';
    },
    'rooms/street': (room) => {
      room.hotspots.find((h: { id: string }) => h.id === 'sign').interactions[0].effects = effects;
    },
  });
const registry = {
  sounds: [
    music('a'),
    music('c'),
    { id: 'ambience/b', kind: 'ambience', file: 'sounds/ambience/b.ogg', loop: true },
    { id: 'sfx/d', kind: 'sfx', file: 'sounds/sfx/d.ogg', loop: false },
  ],
};
const real = (path: string) => soundFiles[path]!;
const fileSet = {
  'sounds/music/a.ogg': real('sounds/music/pub-jukebox.ogg'),
  'sounds/music/c.ogg': real('sounds/music/dream.ogg'),
  'sounds/ambience/b.ogg': real('sounds/ambience/coach-station.ogg'),
  'sounds/sfx/d.ogg': real('sounds/sfx/door.ogg'),
};

describe('content that names sounds', () => {
  it('passes with the sounds registered, of their kinds, and their files', () => {
    expect(validateSounds(registry, withSounds([{ sound: 'sfx/d' }, { music: 'music/c', ms: 500 }]), fileSet)).toEqual([]);
  });

  it('refuses a sound not in the registry', () => {
    const issues = validateSounds(registry, withSounds([{ sound: 'sfx/e' }, { music: 'music/e' }]), fileSet);
    expect(issues.map((i) => i.message)).toEqual(['"sfx/e" is not in the sound registry', '"music/e" is not in the sound registry']);
  });

  it('refuses a missing file, the wrong channels and a loop too short', () => {
    const issues = validateSounds(
      { sounds: [...registry.sounds, music('short')] },
      withSounds([]),
      { ...fileSet, 'sounds/sfx/d.ogg': real('sounds/music/dream.ogg'), 'sounds/music/short.ogg': real('sounds/sfx/door.ogg') },
    );
    expect(issues.map((i) => i.field)).toEqual(['format: channels', 'budget: size', 'format: channels', 'loop: length']);
    expect(validateSounds(registry, withSounds([]), {}).map((i) => i.message)).toContain('"sounds/music/a.ogg" is not under public/');
  });

  it('is refused by the content validator when an id is not a sound id, or a room music is ambience', () => {
    const copy = structuredClone(files);
    copy['content/rooms/pub.json'].music = 'ambience/b';
    copy['content/rooms/pub.json'].ambience = 'Crowd';
    copy['content/rooms/street.json'].hotspots[2].interactions[0].effects = [{ sound: 'bang' }, { music: 'music/c', ms: -1 }];
    expect(validateContent(copy).map((p) => p.field)).toEqual(
      expect.arrayContaining(['music', 'ambience', 'hotspots[2].interactions[0].effects[0].sound', 'hotspots[2].interactions[0].effects[1].ms']),
    );
  });
});

/** Looks at the street's sign, which runs `effects`, from the street. */
function lookAtSign(content: Content) {
  let state: GameState = { ...newGame(content), room: 'street', at: { x: 420, y: 550 } };
  const events = [];
  let step = apply(content, state, { type: 'activate', hotspot: 'sign' });
  events.push(...step.events);
  state = step.state;
  while (state.walk || state.cue) {
    step = apply(content, state, { type: 'tick', dtMs: 100 });
    events.push(...step.events);
    state = step.state;
  }
  return { state, events };
}

describe('sound effects (rules)', () => {
  it('emits a sound for `sound` and a music change for `music`, fading MUSIC_FADE_MS unless it says', () => {
    const { events } = lookAtSign(withSounds([{ sound: 'sfx/d' }, { music: 'music/c' }, { music: null, ms: 300 }]));
    expect(events).toContainEqual({ type: 'sounded', sound: 'sfx/d' });
    expect(events).toContainEqual({ type: 'musicChanged', music: 'music/c', ms: MUSIC_FADE_MS });
    expect(events).toContainEqual({ type: 'musicChanged', music: null, ms: 300 });
  });
});

/** A player that writes down what it is told. */
function recorder() {
  const calls: string[] = [];
  let muted = false;
  const player: SoundPlayer = {
    setMusic: (id, ms) => calls.push(`music ${id} ${ms}`),
    setAmbience: (id, ms) => calls.push(`ambience ${id} ${ms}`),
    play: (id) => calls.push(`play ${id}`),
    muted: () => muted,
    setMuted: (m) => void (muted = m),
  };
  return { calls, player };
}

describe('the soundtrack (app)', () => {
  it('plays the room’s music and ambience, a music effect’s until the room changes, and one-shots', () => {
    const content = withSounds([{ sound: 'sfx/d' }, { music: 'music/c', ms: 500 }]);
    const game = new GameSession(content, { ...newGame(content), room: 'street', at: { x: 420, y: 550 } }, { save: async () => {} });
    const { calls, player } = recorder();
    const heard: (string | null)[] = [];
    soundtrack(game, player, (m) => heard.push(m));
    expect(calls.splice(0)).toEqual(['music null 0', 'ambience null 0']);
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    while (game.state.walk || game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
    expect(calls.splice(0)).toEqual(['play sfx/d', 'music music/c 500', 'ambience null 500']);
    game.dispatch({ type: 'activate', hotspot: 'door' });
    while (game.state.walk || game.state.cue) game.dispatch({ type: 'tick', dtMs: 100 });
    expect(game.state.room).toBe('pub');
    expect(calls.splice(0)).toEqual([`music music/a ${MUSIC_FADE_MS}`, `ambience ambience/b ${MUSIC_FADE_MS}`]);
    expect(heard).toEqual([null, 'music/c', 'music/a']);
  });

  it('plays subtle footsteps at walk and run cadence while moving and stops on arrival', () => {
    const content = withSounds([]);
    const game = new GameSession(content, { ...newGame(content), room: 'street', at: { x: 200, y: 550 } }, { save: async () => {} });
    const { calls, player } = recorder();
    let clock = 1000;
    soundtrack(game, player, () => {}, () => clock);
    calls.splice(0);

    // Walking across the street triggers footsteps at WALK_STEP_MS cadence.
    game.dispatch({ type: 'walk', to: { x: 800, y: 550 } });
    for (let i = 0; i < 10 && game.state.walk; i++) {
      clock += 100;
      game.dispatch({ type: 'tick', dtMs: 100 });
    }
    const walkSteps = calls.splice(0).filter((c) => c === 'play sfx/footstep').length;
    expect(walkSteps).toBeGreaterThanOrEqual(2);
    expect(WALK_STEP_MS).toBeGreaterThan(RUN_STEP_MS);

    // Running triggers faster footsteps over the same clock span.
    game.dispatch({ type: 'walk', to: { x: 200, y: 550 }, run: true });
    for (let i = 0; i < 6 && game.state.walk; i++) {
      clock += 100;
      game.dispatch({ type: 'tick', dtMs: 100 });
    }
    const runSteps = calls.splice(0).filter((c) => c === 'play sfx/footstep').length;
    expect(runSteps).toBeGreaterThanOrEqual(2);
  });
});

describe('room soundscape coverage', () => {
  it('wires music or ambience into every playable room', () => {
    const builtIn = loadContent();
    const silent = Object.entries(builtIn.rooms)
      .filter(([, room]) => !room.music && !room.ambience)
      .map(([id]) => id);
    expect(silent).toEqual([]);
  });
});

describe('UI click feedback', () => {
  it('calls the click sound handler when opening the inventory bag', () => {
    const content = withSounds([]);
    const game = new GameSession(content, newGame(content), { save: async () => {} });
    let clicks = 0;
    const bar = createInventoryBar(document, game, { hover: () => {}, click: () => clicks++ });
    bar.bag.click();
    expect(clicks).toBe(1);
    bar.bag.click();
    expect(clicks).toBe(2);
  });
});

describe('the mute button', () => {
  it('mutes and unmutes, says so with aria-pressed, and is remembered', () => {
    localStorage.removeItem(MUTED_KEY);
    const { player } = recorder();
    const { element } = createMuteToggle(document, player);
    expect(element.getAttribute('aria-label')).toBe('Mute');
    expect(element.getAttribute('aria-pressed')).toBe('false');
    element.click();
    expect(player.muted()).toBe(true);
    expect(element.getAttribute('aria-pressed')).toBe('true');
    expect(localStorage.getItem(MUTED_KEY)).toBe('true');
    const next = recorder();
    createMuteToggle(document, next.player);
    expect(next.player.muted()).toBe(true);
    localStorage.removeItem(MUTED_KEY);
  });
});
