import { describe, expect, it } from 'vitest';

// The tests of the real story are in content/. Every other unit test, and what those share, runs on
// fixtures/, so a story edit fails only the tests about the story (#74, #525).

/** What reads the live story: the built-in content, or its JSON files imported or globbed. */
const READS_STORY = [
  /\bloadContent\(\s*\)/,
  /\breadBuiltIn\(\s*\)/,
  /\bbuiltInGame\(\s*\)/,
  /\b(?:from|import)\s*\(?\s*['"`][^'"`]*\/src\/content\/[^'"`]*\.json['"`]/,
  /\bimport\.meta\.glob(?:<[^(]*>)?\([^)]*\/src\/content\/[^)]*\.json/,
];
const readsStory = (source: string): boolean => READS_STORY.some((read) => read.test(source));

const sources = import.meta.glob<string>(['./**/*.ts', '!./content/**', '!./story-free.test.ts'], {
  eager: true,
  query: '?raw',
  import: 'default',
});

describe('unit tests outside content/', () => {
  it('never read the live story', () => {
    expect(Object.keys(sources)).toContain('./fixtures/content.ts');
    expect(Object.entries(sources).flatMap(([file, source]) => (readsStory(source) ? [file] : []))).toEqual([]);
  });

  it.each([
    'const content = loadContent();',
    'const { content } = readBuiltIn();',
    'const game = builtInGame();',
    "import pub from '../../src/content/rooms/pub.json';",
    "const { default: acts } = await import('../../src/content/acts.json');",
    "import.meta.glob<Room>('/src/content/rooms/*.json', { eager: true })",
    "import.meta.glob(['/src/assets/*.json', '/src/content/**/*.json'], { eager: true })",
  ])('would be caught by: %s', (source) => {
    expect(readsStory(source)).toBe(true);
  });
});
