import { describe, expect, it } from 'vitest';
import { builtInGame, dialogueGame } from '../../../src/app/games';

describe('the built-in game', () => {
  it('is Tune Story, whose saves a Tune Story bundle continues', () => {
    expect(builtInGame()).toMatchObject({ id: 'tune-story', name: 'Tune Story' });
  });

  it("is the one game whose characters' sheets the backend keeps itself", () => {
    expect(dialogueGame(builtInGame())).toBeNull();
  });
});
