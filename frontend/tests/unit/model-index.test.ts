import { describe, expect, it } from 'vitest';
import index from '../../public/models/index.json';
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
