import { describe, expect, it } from 'vitest';
import { sceneView } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { loadContent, validateContent } from '../../src/content';
import { type Content, newGame } from '../../src/domain';
import { moodForRoom } from '../../src/presentation/three3d/look';
import { files } from './fixtures/content';

// The owner, 2026-12-08: the online world read as too dark. Its rooms are lit as a bright screen.
describe('room light', () => {
  const content = loadContent();
  const viewOf = (game: Content, room: string) =>
    sceneView(new GameSession(game, { ...newGame(game), room }, { save: async () => {} }));
  const viewIn = (room: string) => viewOf(content, room);

  it('lights an online room as a bright screen', () => {
    expect(viewIn('feed').light).toBe('screen');
  });

  it('leaves a street room in the indie dusk', () => {
    expect(viewIn('opening').light).toBeUndefined();
  });
});

// The owner, 2026-12-13: a room's lighting mood is a setting of the room, not a list in the
// renderer (schema 1.83 `lighting`).
describe("a room's lighting", () => {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const withLighting = (lighting: unknown): Record<string, any> => {
    const copy = structuredClone(files);
    copy['content/rooms/pub.json'].lighting = lighting;
    return copy;
  };

  it('comes from the room, and the renderer lights the room in it', () => {
    const game = loadContent(withLighting('noir'));
    const view = sceneView(new GameSession(game, { ...newGame(game), room: 'pub' }, { save: async () => {} }));
    expect(view.lighting).toBe('noir');
    expect(moodForRoom('pub', 'dusk', view.lighting)).toBe('noir');
  });

  it("falls back to the renderer's pick for the room when the room names none", () => {
    expect(loadContent().rooms.opening!.lighting).toBeUndefined();
    expect(moodForRoom('pub', 'dusk', undefined)).toBe('pub');
    expect(moodForRoom('a-new-room', 'dusk', undefined)).toBe('street');
  });

  it('is a screen in the online world, whatever the room says', () => {
    expect(moodForRoom('feed', 'screen', 'noir')).toBe('screen');
  });

  it('must be one of the moods', () => {
    expect(validateContent(withLighting('dream'))).toEqual([]);
    const problems = validateContent(withLighting('spooky')).map((p) => `${p.file} ${p.field}: ${p.message}`);
    expect(problems).toEqual([
      'content/rooms/pub.json lighting: must be one of "street", "pub", "bright-interior", "noir", "dream", "screen", "party"',
    ]);
  });
});
