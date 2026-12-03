import type { Content, Speaker } from '../../domain';

/** The player's lines: the UI's own warm white. */
export const PLAYER_COLOUR = '#e8e4dc';

/**
 * Light, saturated colours that read over the scene's dark outline and on the conversation bar,
 * one per character in the order the content lists them, so a character's colour never changes.
 */
export const CHARACTER_COLOURS = ['#f2b84b', '#7fd3ff', '#ff8fa3', '#9be37a', '#c3a6ff', '#ffb38a', '#6fe0c8', '#f7e26b', '#ff9de2', '#b8f2ff', '#d6f56b', '#ffcf9e'] as const;

/** The colour of `by`'s lines: the player's, or the character's by its place in the content. */
export function speakerColour(content: Pick<Content, 'characters'>, by: Speaker): string {
  if (by === 'player') return PLAYER_COLOUR;
  const index = Object.keys(content.characters).indexOf(by);
  return index < 0 ? PLAYER_COLOUR : CHARACTER_COLOURS[index % CHARACTER_COLOURS.length]!;
}
