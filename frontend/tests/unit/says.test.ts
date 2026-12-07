// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { readContent, SUPPORTED_SCHEMA, validateContent } from '../../src/content';
import { files } from './fixtures/content';

// Dialogue spec, "The game in words" (#530, schema 1.44): game-wide `says` lines in
// content/says.json are told to every character when their `when` holds. `when` may use hidden
// stats; digits in `text` emit a validator warning, not a refusal.

type Json = Record<string, any>;

function saysFiles(says: unknown, edit?: (json: Json) => void): Json {
  const json: Json = structuredClone(files);
  json['content/stats.json'].stats.push({ id: 'score', name: 'Score', start: 0, hidden: true });
  json['content/says.json'] = says;
  edit?.(json);
  return json;
}

describe('schema 1.44', () => {
  it('supports schema 1.44', () => {
    expect(SUPPORTED_SCHEMA.major).toBe(1);
    expect(SUPPORTED_SCHEMA.minor).toBeGreaterThanOrEqual(44);
  });
});

describe('validateContent: content/says.json', () => {
  it('defaults to an empty list when content/says.json is absent', () => {
    const { content, issues, warnings } = readContent(files);
    expect(issues).toEqual([]);
    expect(warnings).toEqual([]);
    expect(content?.says).toEqual([]);
  });

  it('accepts says lines gated on visible stats, hidden stats, flags, world and omitted when', () => {
    const raw = saysFiles({
      says: [
        {
          when: [{ stat: 'score', atLeast: 600 }],
          text: "Folk on the High Street have started humming the cat's songs.",
        },
        {
          when: [{ flag: 'mystery-clue' }, { world: 'street' }, { talked: 'bartender' }],
          text: 'The town is abuzz after last night.',
        },
        {
          text: 'The Battle of the Bands is coming up.',
        },
      ],
    });
    const { content, issues, warnings } = readContent(raw);
    expect(issues).toEqual([]);
    expect(warnings).toEqual([]);
    expect(content?.says).toEqual([
      {
        when: [{ stat: 'score', atLeast: 600 }],
        text: "Folk on the High Street have started humming the cat's songs.",
      },
      {
        when: [{ flag: 'mystery-clue' }, { world: 'street' }, { talked: 'bartender' }],
        text: 'The town is abuzz after last night.',
      },
      {
        text: 'The Battle of the Bands is coming up.',
      },
    ]);
  });

  it('warns (without refusing content) when a says line text contains digits', () => {
    const raw = saysFiles({
      says: [
        {
          when: [{ stat: 'score', atLeast: 600 }],
          text: "Folk on the High Street have started humming the cat's songs.",
        },
        {
          when: [{ stat: 'score', atLeast: 600 }],
          text: 'The cat now has a buzz score of 600.',
        },
      ],
    });
    const { content, issues, warnings } = readContent(raw);
    expect(issues).toEqual([]);
    expect(content).not.toBeNull();
    expect(content?.says).toHaveLength(2);
    expect(warnings).toEqual([
      {
        file: 'content/says.json',
        field: 'says[1].text',
        message: 'contains digits; describe stats and scores in words, never as numbers',
      },
    ]);
  });

  it('refuses a non-object root, missing says list, or non-object entry', () => {
    expect(validateContent(saysFiles([]))).toContainEqual({
      file: 'content/says.json',
      field: '',
      message: 'must be an object',
    });
    expect(validateContent(saysFiles({}))).toContainEqual({
      file: 'content/says.json',
      field: 'says',
      message: 'is missing',
    });
    expect(validateContent(saysFiles({ says: 'nope' }))).toContainEqual({
      file: 'content/says.json',
      field: 'says',
      message: 'must be a list',
    });
    expect(validateContent(saysFiles({ says: ['not an object'] }))).toContainEqual({
      file: 'content/says.json',
      field: 'says[0]',
      message: 'must be an object',
    });
  });

  it('refuses empty or missing text and invalid conditions or unknown stats in when', () => {
    const raw = saysFiles({
      says: [
        { when: [{ stat: 'score', atLeast: 100 }], text: '   ' },
        { when: [{ stat: 'no-such-stat', atLeast: 10 }], text: 'Rumours fly.' },
        { when: [{ unknownCond: true }], text: 'More rumours.' },
        { when: 'not-a-list', text: 'Still more.' },
      ],
    });
    const issues = validateContent(raw);
    expect(issues).toEqual(
      expect.arrayContaining([
        { file: 'content/says.json', field: 'says[0].text', message: 'is empty' },
        { file: 'content/says.json', field: 'says[1].when[0].stat', message: '"no-such-stat" is not a known stat' },
        { file: 'content/says.json', field: 'says[3].when', message: 'must be a list' },
      ]),
    );
    expect(issues.some((i) => i.file === 'content/says.json' && i.field === 'says[2].when[0]')).toBe(true);
  });
});
