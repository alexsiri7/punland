import { describe, expect, it } from 'vitest';
import { readGlb } from '../../../src/assets/glb';
import { roomsToMetres } from '../../../src/assets/metres';
import registryFile from '../../../src/assets/models.json';
import { validateAssets } from '../../../src/assets/validate';
import { readContent } from '../../../src/content';
import { modelFiles } from '../support/files';

// Moving content to metres (issue #233, architecture spec "Floor points in metres"): the
// converter takes every room of today's content to metres, the converted content holds together
// and lands on each scene's floor, each point is drawn where it was (within 2 scene px), and
// nothing but the floor points changes.

const all = import.meta.glob<unknown>('/src/content/**/*.json', { eager: true, import: 'default' });
const files = Object.fromEntries(Object.entries(all).map(([path, data]) => [path.replace(/^\/src\//, ''), data]));
const rooms = Object.fromEntries(
  Object.entries(files)
    .filter(([path]) => path.startsWith('content/rooms/'))
    .map(([path, data]) => [path.replace(/^content\/rooms\/(.*)\.json$/, '$1'), data as Record<string, unknown>]),
);
const fileOf = Object.fromEntries(registryFile.models.map((m) => [m.id, m.model3d.file]));
const glbOf = (room: string) => {
  const bytes = modelFiles[fileOf[rooms[room]?.model as string] ?? ''];
  return bytes ? readGlb(bytes) : null;
};

/** The room with every floor point taken out, to compare the rest. */
function withoutPoints(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(withoutPoints);
  if (typeof value !== 'object' || value === null) return value;
  const keys = Object.keys(value);
  if (keys.includes('x') && (keys.includes('y') || keys.includes('z')) && keys.length === 2) return 'point';
  return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, withoutPoints(v)]));
}

describe("today's content in metres", () => {
  const result = roomsToMetres(rooms, glbOf);

  it('converts every point', () => {
    expect(result.problems).toEqual([]);
  });

  it('draws each point within 2 scene px of where it was', () => {
    const far = result.points.filter((p) => !(p.error <= 2)).map((p) => `${p.room} ${p.field}: ${p.error.toFixed(2)} px`);
    expect(far).toEqual([]);
  });

  it('changes nothing but the floor points, and converting again changes nothing', () => {
    for (const [id, room] of Object.entries(rooms)) expect(withoutPoints(result.rooms[id]), id).toEqual(withoutPoints(room));
    const again = roomsToMetres(result.rooms, glbOf);
    expect(again.points).toEqual([]);
    expect(again.rooms).toEqual(result.rooms);
  });

  it('holds together, every room in metres, on its scene floor', () => {
    const converted = { ...files };
    for (const [id, room] of Object.entries(result.rooms)) converted[`content/rooms/${id}.json`] = room;
    const { content, issues } = readContent(converted);
    expect(issues).toEqual([]);
    if (!content) return;
    expect(Object.values(content.rooms).every((room) => room.units === 'metres')).toBe(true);
    expect(validateAssets(registryFile, content, modelFiles)).toEqual([]);
  });
});
