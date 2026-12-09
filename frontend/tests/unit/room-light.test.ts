import { describe, expect, it } from 'vitest';
import { sceneView } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { loadContent } from '../../src/content';
import { newGame } from '../../src/domain';

// The owner, 2026-12-08: the online world read as too dark. Its rooms are lit as a bright screen.
describe('room light', () => {
  const content = loadContent();
  const viewIn = (room: string) => sceneView(new GameSession(content, { ...newGame(content), room }, { save: async () => {} }));

  it('lights an online room as a bright screen', () => {
    expect(viewIn('feed').light).toBe('screen');
  });

  it('leaves a street room in the indie dusk', () => {
    expect(viewIn('opening').light).toBeUndefined();
  });
});
