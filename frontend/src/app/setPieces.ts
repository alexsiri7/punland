import type { GameState } from '../domain';

/** Live unread count shown on the inbox's split-flap counter and the phone's Inbox badge (42 in Act 3 until read, else 0). */
export function inboxUnreadCount(state: GameState): number {
  return state.act === '3' && state.flags['band-quit-msgs'] && !state.flags['band-quit-read'] ? 42 : 0;
}

/**
 * Kinetic Doomscroll belt speed multiplier: brisk steady scroll normally, accelerating as Act 3's
 * clues pile up until Paws breaks into a run!
 */
export function doomScrollSpeed(state: GameState): number {
  if (state.room !== 'timeline') return 1;
  if (state.act !== '3') return 1;
  const clues =
    (state.flags['news-missing'] ? 1 : 0) +
    (state.flags['news-blood'] ? 1 : 0) +
    (state.flags['news-row'] ? 1 : 0) +
    (state.flags['news-wanted'] ? 1 : 0);
  return 1.15 + clues * 0.32;
}

/** Active Photo Studio live screen filter name, or empty string outside the Photo Studio / when unfiltered. */
export function studioFilterOf(state: GameState): string {
  if (state.room !== 'photo-booth' && state.room !== 'photo-booth-later') return '';
  if (state.flags['studio-filter-teal']) return 'teal';
  if (state.flags['studio-filter-violet']) return 'violet';
  if (state.flags['studio-filter-sepia']) return 'sepia';
  if (state.flags['studio-filter-coffee']) return 'coffee';
  return '';
}

/** Whether a feed room shows in day mode. */
export function onlineDay(state: GameState): boolean {
  return (state.room === 'feed' || state.room === 'feed-later') && Boolean(state.flags['bird-day-mode']);
}

/** Whether the band's page shows nobody: in Act 3 the band has left and the player is wanted, so its photo frames are empty. */
export function bandPageEmptied(state: Pick<GameState, 'act'>): boolean {
  return state.act === '3';
}
