import { describe, expect, it } from 'vitest';
import index from '../../public/models/index.json';
import { readGlb } from '../../src/assets/glb';
import states from '../../src/assets/states.json';
import { modelFiles } from './support/files';

// public/models/index.json, served as /models/index.json, is the list of model files the game
// ships, by their path under public/: Annie checks a model's `file` against it before export
// (#414), since Annie never holds the model files. A glb added or removed under public/models/
// must change the list with it.

describe('the model index', () => {
  it('lists every glb under public/models/, sorted', () => {
    expect(index.files).toEqual(Object.keys(modelFiles).sort());
  });
});

// src/assets/states.json is the `state_<name>` nodes of each object model, which the renderer
// answers from without waiting for the file (#590). A model with states needs its line there.
describe('the model states', () => {
  it('lists the state_ nodes of every object model that has them, sorted', () => {
    const inFiles = Object.entries(modelFiles)
      .filter(([file]) => file.startsWith('models/objects/'))
      .map(([file, bytes]) => [file, readGlb(bytes).nodes.flatMap(({ name }) => /^state_(.+)$/.exec(name)?.[1] ?? []).sort()] as const)
      .filter(([, names]) => names.length > 0);
    expect(states).toEqual(Object.fromEntries(inFiles));
  });
});
