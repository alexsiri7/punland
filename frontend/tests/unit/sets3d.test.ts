import { FrontSide, Mesh, Raycaster, Vector2 } from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { describe, expect, it } from 'vitest';
import registry from '../../src/assets/models.json';
import characters from '../../src/content/characters.json';
import type { ModelId } from '../../src/domain';
import type { Models } from '../../src/presentation/three3d/models';
import { CUT_MS, Room } from '../../src/presentation/three3d/room';
import { modelFiles } from './support/files';

// A set beyond the frame (models spec, #232): an interior's scene model is a closed set, so a
// conversation's close-up, which looks across the room from behind the player's head, sees walls
// all round and never past the set into the sky. Each interior's close-ups, with the room's real
// models, are checked by rays across the part of the frame over the conversation panel.

/** The interiors, by room id: every character placed in each has a close-up. */
const INTERIORS = ['pub', 'music-shop', 'holding-pen', 'mayors-office', 'flat', 'bathroom'];
/** How far a ray may go before it has met the set: past every room's far wall. */
const REACH = 40;
/** The share of rays that may pass the set: through a window, where the evening sky shows. */
const THROUGH_WINDOWS = 0.03;

/** A floor point as content writes it: `{x, z}` in metres or `{x, y}` in scene pixels. */
type Written = { x: number; y: number } | { x: number; z: number };

interface RoomContent {
  model: ModelId;
  start: Written;
  hotspots: { id: string; walkTo: Written; target: { entity?: string; at?: Written } }[];
}

/** A written floor point as the renderer takes it. */
const floor = (p: Written) => ('z' in p ? { x: p.x, y: p.z } : { x: p.x, y: p.y });

const rooms = import.meta.glob<RoomContent>('/src/content/rooms/*.json', { eager: true, import: 'default' });
const files = Object.fromEntries(registry.models.map((m) => [m.id, m.model3d.file]));
const modelOf = Object.fromEntries(characters.characters.map((c) => [c.id, c.model as ModelId]));

/** The game's models, from their real files, drawn front faces only as the renderer draws them. */
const realModels = {
  async instance(id: ModelId) {
    const bytes = modelFiles[files[id]!]!;
    const gltf = await new GLTFLoader().parseAsync(bytes.slice().buffer, '');
    gltf.scene.traverse((object) => {
      if (object instanceof Mesh) for (const material of [object.material].flat()) material.side = FrontSide;
    });
    return gltf.scene;
  },
} as unknown as Models;

/** The share of rays across the close-up, over the conversation panel, that meet nothing near. */
function missed(room: Room): number {
  const raycaster = new Raycaster();
  raycaster.far = REACH;
  let misses = 0;
  let rays = 0;
  // The conversation panel covers the scene's foot from its 480th row of 640.
  for (let i = 0; i <= 32; i++)
    for (let j = 0; j <= 12; j++) {
      raycaster.setFromCamera(new Vector2((2 * i) / 32 - 1, 1 - (1.5 * j) / 12), room.view);
      rays++;
      if (raycaster.intersectObject(room.scene)[0] === undefined) misses++;
    }
  return misses / rays;
}

describe('a closed set', () => {
  for (const id of INTERIORS) {
    const content = rooms[`/src/content/rooms/${id}.json`]!;
    for (const hotspot of content.hotspots.filter((h) => h.target.entity && h.target.entity in modelOf))
      it(`shows no sky in the close-up on ${hotspot.target.entity} in the ${id}`, async () => {
        const room = await Room.build(
          {
            room: id,
            model: content.model,
            units: 'z' in content.start ? 'metres' : 'scene',
            entities: [{ hotspot: hotspot.id, model: modelOf[hotspot.target.entity!]!, at: floor(hotspot.target.at!), visible: true }],
            player: { model: 'character/protagonist' as ModelId, at: floor(hotspot.walkTo), visible: true },
          },
          realModels,
        );
        room.setCloseUp(hotspot.id);
        room.animate(CUT_MS);
        expect(missed(room)).toBeLessThanOrEqual(THROUGH_WINDOWS);
      });
  }
});
