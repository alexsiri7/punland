import { MUSIC_FADE_MS, type SoundId } from '../domain';
import type { SoundPlayer } from '../presentation/audio';
import type { GameSession } from './session';

/**
 * What the session sounds like, told to `player`: each room's `music` and `ambience` while the
 * player is in it, a `music` effect's music in their place until the room changes (null: none),
 * and each `sound` effect once. `heard` is told the music that should play now, for the #game
 * mirror's data-music, whether or not the player has the sound on.
 */
export function soundtrack(session: GameSession, player: SoundPlayer, heard: (music: SoundId | null) => void = () => {}) {
  /** A `music` effect's choice, until the room changes; undefined while the room's own plays. */
  let override: SoundId | null | undefined;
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
      room(MUSIC_FADE_MS);
    } else if (event.type === 'musicChanged') {
      override = event.music;
      room(event.ms);
    } else if (event.type === 'sounded') player.play(event.sound);
  });
  room(0);
}
