// The page shoot.mjs drives: the game's own 3D renderer, one room at a time, photographing a
// hotspot as Starchy would (Renderer.photo, the online world's photo), with nobody in the shot.
import { models } from '../../src/assets/registry';
import { loadContent } from '../../src/content';
import { newGame } from '../../src/domain';
import { GameSession } from '../../src/app/session';
import { sceneView } from '../../src/app/game';
import { Three3dRenderer } from '../../src/presentation/three3d/renderer';

const content = loadContent();
const renderer = new Three3dRenderer(models);
const ready = renderer.mount(document.getElementById('game')!);
type Inside = { gl: { setPixelRatio(r: number): void }; room: { characters: Set<string>; entities: Map<string, { visible: boolean }> } };

/** A 4:3 JPEG data URL of `hotspot` in `room`, in act 3 with `flags` set; null when it can't be taken. */
async function photo(room: string, flags: Record<string, boolean>, hotspot: string): Promise<string | null> {
  await ready;
  const inside = renderer as unknown as Inside;
  // Four times the scene's pixels, so a crop of the photo still makes a 2048 px picture.
  inside.gl.setPixelRatio(4);
  const start = content.rooms[room]?.start;
  if (!start) throw new Error(`no room "${room}"`);
  const state = { ...newGame(content, 1), room, act: '3', flags: { ...flags }, at: { ...start } };
  await renderer.show(sceneView(new GameSession(content, state, { save: () => {} })));
  for (let i = 0; i < 30; i++) await new Promise((r) => requestAnimationFrame(r));
  // Only the clue: the detectives, the band and anyone else standing about step out of the shot.
  for (const id of inside.room.characters) {
    const entity = inside.room.entities.get(id);
    if (entity) entity.visible = false;
  }
  return renderer.photo?.(hotspot, 4 / 3) ?? null;
}

Object.assign(window, { photo, ready: true });
