import { MUSIC_FADE_MS, type SoundId } from '../domain';
import type { SoundPlayer } from '../presentation/audio';
import type { GameSession } from './session';

/** Cadence for soft footsteps while walking and running, in ms. */
export const WALK_STEP_MS = 360;
export const RUN_STEP_MS = 220;
const FOOTSTEP_VOLUME = 0.35;

/**
 * What the session sounds like, told to `player`: each room's `music` and `ambience` while the
 * player is in it, a `music` effect's music in their place until the room changes (null: none),
 * each `sound` effect once, and subtle footsteps while the player walks or runs. `heard` is told
 * the music that should play now, for the #game mirror's data-music, whether or not the player
 * has the sound on.
 */
export function soundtrack(
  session: GameSession,
  player: SoundPlayer,
  heard: (music: SoundId | null) => void = () => {},
  now: () => number = () => Date.now(),
) {
  /** A `music` effect's choice, until the room changes; undefined while the room's own plays. */
  let override: SoundId | null | undefined;
  let walking = false;
  let lastStepAt: number | null = null;
  const room = (ms: number) => {
    const current = session.content.rooms[session.state.room];
    const music = override !== undefined ? override : (current?.music ?? null);
    player.setMusic(music, ms);
    player.setAmbience(current?.ambience ?? null, ms);
    heard(music);
  };
  session.subscribe((event) => {
    if (event.type === 'roomChanged') {
      override = undefined;
      walking = false;
      lastStepAt = null;
      room(MUSIC_FADE_MS);
    } else if (event.type === 'musicChanged') {
      override = event.music;
      room(event.ms);
    } else if (event.type === 'sounded') {
      player.play(event.sound);
    } else if (event.type === 'stringTied') {
      // The string board (schema 1.66): a tack pressed home, or the string snapping.
      player.play('sfx/ui-click');
    } else if (event.type === 'stringSnapped') {
      player.play('sfx/string-snap');
    } else if (event.type === 'moved') {
      if (session.state.hidden || session.state.room === 'map') return;
      const interval = session.state.walk?.run ? RUN_STEP_MS : WALK_STEP_MS;
      const t = now();
      if (!walking) {
        walking = true;
        // Start half a stride in so short walks still get a natural step without firing synchronously at t=0.
        lastStepAt = t - Math.round(interval * 0.5);
      } else if (lastStepAt !== null && t - lastStepAt >= interval) {
        lastStepAt = t;
        player.play('sfx/footstep', FOOTSTEP_VOLUME);
      }
    } else if (event.type === 'arrived') {
      walking = false;
      lastStepAt = null;
    }
  });
  room(0);
}
