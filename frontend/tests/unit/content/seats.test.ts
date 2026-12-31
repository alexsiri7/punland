import { describe, expect, it } from 'vitest';
import { validateAssets } from '../../../src/assets/validate';
import registryFile from '../../../src/assets/models.json';
import { type ContentFiles, loadContent, validateContent } from '../../../src/content';
import { modelFiles } from '../support/files';
import { contentFiles as files } from './files';

// Scenes spec, "Seats" (#502, schema 1.39): a placement or a patrol stop sits on a seat of the
// room's scene, and the player sits with a `sit` effect and stands with `stand` or a walk.

type Json = Record<string, any>;
const PUB = 'content/rooms/pub.json';
const COACH_STATION = 'content/rooms/coach-station.json';
function broken(path: string, edit: (file: Json) => void): ContentFiles {
  const copy = structuredClone(files);
  edit(copy[path] as Json);
  return copy;
}
const hotspot = (room: Json, id: string): Json => room.hotspots.find((h: Json) => h.id === id);

describe('seats in content', () => {
  it("reads a placement's seat, a stop's seat, and the sit and stand effects", () => {
    expect(validateContent(files)).toEqual([]);
    const pub = loadContent(files).rooms.pub!;
    const sheryl = pub.hotspots.find((h) => h.id === 'sheryl-caw')!;
    expect('entity' in sheryl.target && sheryl.target.seat).toBe('banquette-3');
    const crow = pub.hotspots.find((h) => h.id === 'third-crow')!;
    expect('entity' in crow.target && crow.target.seat).toBe('stool-5');
    const bench = loadContent(files).rooms['coach-station']!.hotspots.find((h) => h.id === 'bench')!;
    expect(bench.interactions[0]).toMatchObject({ verb: 'sit', effects: [{ sit: 'bench-1' }] });
  });

  it.each<[string, string, (room: Json) => void, RegExp, RegExp]>([
    ['a seat on an object', COACH_STATION, (room) => (hotspot(room, 'coach').target.seat = 'bench-1'), /target\.seat$/, /only a hotspot that places a character/],
    ['a seat with another pose', PUB, (room) => (hotspot(room, 'sheryl-caw').target.pose = 'lean'), /target\.seat$/, /not with the pose lean/],
    ['a seat that is not an id', PUB, (room) => (hotspot(room, 'sheryl-caw').target.seat = 'seat_banquette 2'), /target\.seat$/, /the <id> of its seat_<id> node/],
    ['a stop that sits and has a clip', PUB, (room) => {
      const target = hotspot(room, 'third-crow').target;
      delete target.seat;
      delete target.pose;
      target.patrol = { path: [{ x: 1.2, z: -0.6 }, { x: 0.6, z: -1.2 }, { at: { x: -0.05, z: -0.55 }, seat: 'stool-2', clip: 'use' }], pauseMs: 4200 };
    }, /path\[2\]\.seat$/, /not at a stop with a clip/],
    ['a stand that is not true', COACH_STATION, (room) => (hotspot(room, 'bench').interactions[0].effects = [{ stand: false }]), /effects\[0\]\.stand$/, /must be true/],
  ])('refuses %s', (_, path, edit, field, message) => {
    expect(validateContent(broken(path, edit))).toContainEqual({ file: path, field: expect.stringMatching(field), message: expect.stringMatching(message) });
  });

  it("refuses a seat the room's scene hasn't (asset check)", () => {
    const content = loadContent(broken(PUB, (room) => (hotspot(room, 'sheryl-caw').target.seat = 'throne')));
    expect(validateAssets(registryFile, content, modelFiles)).toContainEqual({
      file: PUB,
      field: 'hotspots[id=sheryl-caw].target.seat',
      message: expect.stringMatching(/"throne" is not a seat of public\/models\/scenes\/pub\.glb/),
    });
    const bench = loadContent(broken(COACH_STATION, (room) => (hotspot(room, 'bench').interactions[0].effects = [{ sit: 'sofa' }])));
    expect(validateAssets(registryFile, bench, modelFiles)).toContainEqual(
      expect.objectContaining({ field: 'hotspots[id=bench].interactions[0].effects[0].sit' }),
    );
  });
});

describe('seats named by nested effects and outside the rooms (asset check)', () => {
  const CHARACTERS = 'content/characters.json';
  const nested = (effect: Json) => (json: Json) => (hotspot(json, 'bench').interactions[0].effects = [effect]);
  const throne = [{ sit: 'throne' }];
  const pins = [{ id: 'a', name: 'A', picture: 'pictures/station/a.webp' }, { id: 'b', name: 'B', picture: 'pictures/station/b.webp' }];

  it.each<[string, string, (json: Json) => void, string]>([
    ["a prompt's option", COACH_STATION, nested({ prompt: 'Sit?', options: [{ text: 'Yes', effects: throne }] }), 'hotspots[id=bench].interactions[0].effects[0].options[0].effects[0].sit'],
    ["a string board's onSolved", COACH_STATION, nested({ connect: pins, links: [['a', 'b']], onSolved: throne }), 'hotspots[id=bench].interactions[0].effects[0].onSolved[0].sit'],
    [
      "a trigger's onFire",
      CHARACTERS,
      (json) => (json.characters.find((c: Json) => c.id === 'cop').triggers.find((t: Json) => t.id === 'cop-photo').onFire = [{ effects: throne }]),
      'characters[id=cop].triggers[id=cop-photo].onFire[0].effects[0].sit',
    ],
  ])('refuses a missing seat in %s', (_, path, edit, field) => {
    const issues = validateAssets(registryFile, loadContent(broken(path, edit)), modelFiles);
    expect(issues).toEqual([{ file: path, field, message: expect.stringMatching(/"throne" is not a seat/) }]);
  });
});

// scenes spec, "Pulling the camera back": Scenario: A pull back to a camera the scene lacks
describe('a pull back in content', () => {
  it("refuses a camera the room's scene hasn't (asset check)", () => {
    const content = loadContent(
      broken(COACH_STATION, (room) => (hotspot(room, 'bench').interactions[0].effects = [{ pullBack: 'aerial' }, { zoomOut: true }])),
    );
    expect(validateAssets(registryFile, content, modelFiles)).toContainEqual({
      file: COACH_STATION,
      field: 'hotspots[id=bench].interactions[0].effects[0].pullBack',
      message: expect.stringMatching(/"aerial" is not a camera of public\/models\/scenes\/coach-station\.glb: it has no node "cam_aerial"/),
    });
  });
});

describe('a character sitting (rules, schema 1.76)', () => {
  it('reads `by` on sit and stand, and refuses a character the game hasn\'t', () => {
    const ok = broken(COACH_STATION, (room) => (hotspot(room, 'bench').interactions[0].effects = [{ sit: 'bench-1', by: 'cop' }, { stand: true, by: 'cop' }]));
    expect(validateContent(ok)).toEqual([]);
    const bad = broken(COACH_STATION, (room) => (hotspot(room, 'bench').interactions[0].effects = [{ sit: 'bench-1', by: 'nobody' }]));
    expect(validateContent(bad)).toContainEqual({ file: COACH_STATION, field: expect.stringMatching(/effects\[0\]\.by$/), message: expect.any(String) });
  });
});
