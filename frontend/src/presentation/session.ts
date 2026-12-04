import type { Command, Content, GameEvent, GameState, Hotspot, Offer, World } from '../domain';

/** The game session presentation plays (app/session.ts): it reads the state and sends commands. */
export interface Session {
  readonly content: Content;
  readonly state: GameState;
  dispatch(command: Command): void;
  subscribe(listener: (event: GameEvent) => void): () => void;
  isPresent(hotspot: Hotspot): boolean;
  isUnlocked(world: World): boolean;
  /** What the player can still show or ask `character` for when the AI can't answer (rules `offers`). */
  offers?(character: string): Offer[];
}
