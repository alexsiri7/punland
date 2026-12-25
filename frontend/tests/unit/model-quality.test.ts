import { describe, expect, it } from 'vitest';
import quality from '../../../art/quality.json';
import { readGlb } from '../../src/assets/glb';
import registry from '../../src/assets/models.json';
import { readBytes } from './support/files';

// docs/design/MODEL_QUALITY.md: every model that ships has been looked at against the quality bar
// (status passed, with its previews), or shipped before the bar and waits on its quality pass
// issue (status pending). A new model is added as passed, so its PR carries its previews.

const NODE_FS = 'node:fs';
const fs: { existsSync(path: string): boolean; readdirSync(path: string): string[] } = await import(
  /* @vite-ignore */ NODE_FS
);
/** The repository's root, from this file's path. */
const ROOT = decodeURIComponent(new URL(import.meta.url).pathname).replace(/frontend\/tests\/unit\/model-quality\.test\.ts$/, '');

/** The fewest triangles a passed character may have: fewer is the blocky look the bar rules out. */
const CHARACTER_FLOOR = 2500;

interface Entry {
  status: string;
  issue?: number;
  date?: string;
  previews?: string;
}

const entries = quality.models as Record<string, Entry>;
const shipped = registry.models.filter((model) => !model.model3d.placeholder);

function triangles(file: string): number {
  const glb = readGlb(readBytes(`public/${file}`));
  // What a character can wear is not its own.
  const worn = new Set(glb.nodes.filter((node) => node.name.startsWith('worn_')).map((node) => node.mesh));
  return glb.meshes.filter((_, mesh) => !worn.has(mesh)).flat().reduce((sum, primitive) => sum + (primitive.mode === 4 ? primitive.vertices / 3 : 0), 0);
}

describe('the model quality record (art/quality.json)', () => {
  it('has an entry for every shipped model', () => {
    expect(shipped.map((model) => model.id).filter((id) => !(id in entries))).toEqual([]);
  });

  it('names only models the registry has', () => {
    const ids = new Set(registry.models.map((model) => model.id));
    expect(Object.keys(entries).filter((id) => !ids.has(id))).toEqual([]);
  });

  it('gives a pending model its quality pass issue, and a passed one its date and previews', () => {
    const wrong = Object.entries(entries).flatMap(([id, entry]) => {
      if (entry.status === 'pending') return Number.isInteger(entry.issue) && entry.issue! > 0 ? [] : [`${id}: pending without an issue`];
      if (entry.status !== 'passed') return [`${id}: status ${entry.status}`];
      if (!/^\d{4}-\d{2}-\d{2}$/.test(entry.date ?? '')) return [`${id}: passed without a date`];
      const folder = ROOT + (entry.previews ?? '');
      if (!entry.previews || !fs.existsSync(folder) || !fs.readdirSync(folder).some((name) => name.endsWith('.png')))
        return [`${id}: passed without previews (${entry.previews ?? 'none'})`];
      return [];
    });
    expect(wrong).toEqual([]);
  });

  it('passes no character under the triangle floor', () => {
    const thin = shipped
      .filter((model) => model.kind === 'character' && entries[model.id]?.status === 'passed')
      .map((model) => [model.id, triangles(model.model3d.file)] as const)
      .filter(([, count]) => count < CHARACTER_FLOOR);
    expect(thin).toEqual([]);
  });
});
