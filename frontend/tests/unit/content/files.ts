import type { ContentFiles } from '../../../src/content';

/** Every content file under src/ (section 2: content/ and the assets/ registry), by its path under src/. */
export const contentFiles: ContentFiles = Object.fromEntries(
  Object.entries(
    import.meta.glob(['/src/content/**/*.json', '/src/assets/**/*.json'], { eager: true, import: 'default' }),
  ).map(([path, data]) => [path.replace(/^\/src\//, ''), data]),
);
