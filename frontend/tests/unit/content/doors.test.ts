import { describe, expect, it } from 'vitest';
import { validateAssets } from '../../../src/assets/validate';
import registryFile from '../../../src/assets/models.json';
import { type ContentFiles, loadContent, validateContent } from '../../../src/content';
import { modelFiles } from '../support/files';
import { contentFiles as files } from './files';

// Scenes spec, "Doors" (#503, schema 1.40): a door hotspot opens as the player or a character
// goes through it; exits by a door walk through it first, `goTo` comes in by one (`via`), and
// `enter`, `exit`, a visit's and a placement's `via` bring characters in and out by one.

type Json = Record<string, any>;
const OPENING = 'content/rooms/opening.json';
const MUSIC_SHOP = 'content/rooms/music-shop.json';
const COACH_STATION = 'content/rooms/coach-station.json';
function broken(path: string, edit: (file: Json) => void): ContentFiles {
  const copy = structuredClone(files);
  edit(copy[path] as Json);
  return copy;
}
const hotspot = (room: Json, id: string): Json => room.hotspots.find((h: Json) => h.id === id);

describe('doors in content', () => {
  it("reads doors, a goTo's via, and the rival's exit through the music shop's door", () => {
    expect(validateContent(files)).toEqual([]);
    const content = loadContent(files);
    expect(content.rooms.pub!.hotspots.find((h) => h.id === 'door')!.door).toBe(true);
    const into = content.rooms.opening!.hotspots.find((h) => h.id === 'door')!.interactions[0]!.effects;
    expect(into).toContainEqual(expect.objectContaining({ goTo: 'pub', via: 'door' }));
    expect(JSON.stringify(content.rooms['music-shop']!.onStart)).toContain('{"exit":"rival","via":"door"}');
  });

  it.each<[string, string, (room: Json) => void, RegExp, RegExp]>([
    ['a door that places a character', MUSIC_SHOP, (room) => (hotspot(room, 'rival').door = true), /\.door$/, /only a hotspot of a part of the scene/],
    ['a door that is not true', MUSIC_SHOP, (room) => (hotspot(room, 'door').door = 'yes'), /\.door$/, /must be true/],
    ['a goTo into a room by what is not a door of it', OPENING, (room) => (hotspot(room, 'door').interactions[0].effects.find((e: Json) => e.goTo).via = 'bar'), /\.via$/, /"bar" is not a door hotspot \(door: true\) of "pub"/],
    ['an exit by what is not a door', MUSIC_SHOP, (room) => (room.onStart[0].effects.find((e: Json) => e.exit).via = 'rival'), /\.via$/, /"rival" is not a door hotspot/],
    ['the player entering', MUSIC_SHOP, (room) => (room.onStart[0].effects.find((e: Json) => e.exit).exit = 'player'), /\.exit$/, /a hotspot that places a character/],
    ['a visit with no way in', MUSIC_SHOP, (room) => (hotspot(room, 'rival').target.visit = { stayMs: 1000 }), /visit\.from$/, /is missing/],
    ['a visit by what is not a door', MUSIC_SHOP, (room) => (hotspot(room, 'rival').target.visit = { via: 'counter' }), /visit\.via$/, /is not a door hotspot/],
  ])('refuses %s', (_, path, edit, field, message) => {
    expect(validateContent(broken(path, edit))).toContainEqual({ file: path, field: expect.stringMatching(field), message: expect.stringMatching(message) });
  });

  it("refuses a door whose part of the scene has no leaf or point behind it (asset check)", () => {
    const content = loadContent(broken(COACH_STATION, (room) => (hotspot(room, 'bench').door = true)));
    const issues = validateAssets(registryFile, content, modelFiles);
    expect(issues).toContainEqual(expect.objectContaining({ field: 'nodes: leaf_bench', message: expect.stringMatching(/for the door "bench"/) }));
    expect(issues).toContainEqual(expect.objectContaining({ field: 'nodes: spawn_bench' }));
    expect(validateAssets(registryFile, loadContent(files), modelFiles)).toEqual([]);
  });
});
