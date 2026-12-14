import { describe, expect, it } from 'vitest';
import { validateAssets } from '../../src/assets/validate';
import registryFile from '../../src/assets/models.json';
import soundsFile from '../../src/assets/sounds.json';
import { validateSounds } from '../../src/assets/sounds';
import { validatePinPictures } from '../../src/assets/pictures';
import { type ContentFiles, loadContent, validateContent, validateOfflineNavigability } from '../../src/content';
import { modelFiles, pictureFiles, soundFiles } from './support/files';

// The build's gate (`npm run build` runs this first): the game this commit ships, its content, its
// model registry and its model files, holds together with this commit's code. Cloudflare Pages
// builds every push to main; a build this fails is never deployed, so the site stays on the last
// commit that passed, behind but working.

const files: ContentFiles = Object.fromEntries(
  Object.entries(import.meta.glob('/src/content/**/*.json', { eager: true, import: 'default' })).map(
    ([path, data]) => [path.replace(/^\/src\//, ''), data],
  ),
);

describe('the game this build ships', () => {
  it('has content the code plays', () => {
    expect(validateContent(files)).toEqual([]);
    expect(() => loadContent()).not.toThrow();
  });

  it('has the models and model files its content needs', () => {
    expect(validateAssets(registryFile, loadContent(), modelFiles)).toEqual([]);
  });

  it('has the sounds and sound files its content needs', () => {
    expect(validateSounds(soundsFile, loadContent(), soundFiles)).toEqual([]);
  });

  it('has the photos its string boards pin up', () => {
    expect(validatePinPictures(loadContent(), pictureFiles)).toEqual([]);
  });

  it('can be navigated with offline options (no AI-only progression gates)', () => {
    expect(validateOfflineNavigability(loadContent())).toEqual([]);
  });
});
