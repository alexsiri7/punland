import { describe, expect, it } from 'vitest';
import { type ContentFiles, loadContent, readContent, SHEETS_FILE, SUPPORTED_SCHEMA, validateContent } from '../../../src/content';
import { sameConditions, sheetConditions } from '../../../src/content/sheets';
import { commonActs, isCommonKnowledge } from '../../../src/domain';
import { contentFiles } from './files';

// Character sheet validation (#524): every packaged backend sheet's `when`s are parsed by
// validate.ts's own condition reader, and every trigger (ids, `condition` wording and `when`
// conditions) matches frontend/src/content/characters.json.

const packagedSheets: Record<string, unknown> = Object.fromEntries(
  Object.entries(
    import.meta.glob('../../../../backend/src/punland_api/content/characters/*.json', { eager: true, import: 'default' }),
  ).map(([path, data]) => [`characters/${path.replace(/^.*\/(.+\.json)$/, '$1')}`, data]),
);

const allFiles: ContentFiles = { ...contentFiles, ...packagedSheets };

type Json = Record<string, any>;

/** A character's triggers on its packaged sheet, in order: the story's, so read rather than named. */
const sheetTriggers = (character: string): { id: string }[] => (allFiles[`characters/${character}.json`] as { triggers: { id: string }[] }).triggers;

function withEdit(path: string, edit: (file: Json) => void): ContentFiles {
  const copy = structuredClone(allFiles) as Record<string, Json>;
  edit(copy[path]!);
  return copy;
}

describe('packaged character sheets', () => {
  it('all parse cleanly with the TS condition reader and match characters.json', () => {
    expect(Object.keys(packagedSheets).length).toBeGreaterThan(0);
    const { issues, warnings } = readContent(allFiles, { withSheets: true });
    expect(issues).toEqual([]);
    expect(warnings.filter(({ file }) => file.startsWith('characters/'))).toEqual([]);
  });

  it('cover every character that has triggers in characters.json', () => {
    const content = loadContent(contentFiles);
    const sheetIds = new Set(Object.keys(packagedSheets).map((p) => p.replace(/^characters\/(.+)\.json$/, '$1')));
    const withTriggers = Object.values(content.characters)
      .filter((c) => (c.triggers?.length ?? 0) > 0)
      .map((c) => c.id);
    expect(withTriggers.length).toBeGreaterThan(0);
    for (const id of withTriggers) {
      expect(sheetIds.has(id), `${id} has triggers in characters.json but no packaged sheet`).toBe(true);
    }
  });

  it("have the briefs of characters.json, which are what the AI is told", () => {
    // Raw data, not loadContent: the sheet writes a brief's `text` as `line`, and an empty `when` for none.
    const { characters } = contentFiles['content/characters.json'] as {
      characters: { id: string; briefs?: { when?: unknown[]; text: string }[] }[];
    };
    for (const [path, raw] of Object.entries(packagedSheets)) {
      const id = path.replace(/^characters\/(.+)\.json$/, '$1');
      const briefs = characters.find((c) => c.id === id)?.briefs ?? [];
      const sheet = raw as { brief?: { when?: unknown[]; line: string }[] };
      expect(
        (sheet.brief ?? []).map(({ line, when }) => ({ line, when: when ?? [] })),
        `${id} briefs`,
      ).toEqual(briefs.map(({ text, when }) => ({ line: text, when: when ?? [] })));
    }
  });

  it("have trigger ids, conditions and whens equal to characters.json's", () => {
    const content = loadContent(contentFiles);
    for (const [path, raw] of Object.entries(packagedSheets)) {
      const id = path.replace(/^characters\/(.+)\.json$/, '$1');
      const character = content.characters[id];
      expect(character, `${path} has no matching character in characters.json`).toBeDefined();
      const sheet = raw as Json;
      const sheetTriggers = (sheet.triggers ?? []) as { id: string; condition: string; when?: any[] }[];
      const charTriggers = character!.triggers ?? [];
      expect(
        sheetTriggers.map((t) => t.id),
        `${id} trigger ids`,
      ).toEqual(charTriggers.map((t) => t.id));
      for (const [i, charTrigger] of charTriggers.entries()) {
        const sheetTrigger = sheetTriggers[i]!;
        expect(sheetTrigger.condition, `${id} trigger ${charTrigger.id} condition`).toBe(charTrigger.condition);
        expect(
          sameConditions(sheetTrigger.when, charTrigger.when),
          `${id} trigger ${charTrigger.id} when`,
        ).toBe(true);
      }
    }
  });

  it('matches frontend/src/content/sheets.json (regenerate with npx vitest run tests/unit/content/sheets.test.ts -u)', async () => {
    const expected: Record<string, unknown> = {};
    for (const path of Object.keys(packagedSheets).sort()) {
      const id = path.replace(/^characters\/(.+)\.json$/, '$1');
      const conds = sheetConditions(packagedSheets[path] as never);
      if (conds) expected[id] = conds;
    }
    await expect(`${JSON.stringify(expected, null, 2)}\n`).toMatchFileSnapshot('../../../src/content/sheets.json');
  });

  it('have the knowledge ids and acts of knowledge.json and characters.json', () => {
    const content = loadContent(contentFiles);
    for (const [path, raw] of Object.entries(packagedSheets)) {
      const id = path.replace(/^characters\/(.+)\.json$/, '$1');
      const character = content.characters[id]!;
      const own = new Set<string>(character.knows ?? []);
      const doesNotKnow = new Set<string>(character.doesNotKnow ?? []);
      const expected = Object.values(content.knowledge)
        .filter(
          (k) =>
            k.answers.length > 0 &&
            (own.has(k.id) ||
              (k.spread?.among ?? []).includes(character.id) ||
              (isCommonKnowledge(k) && !doesNotKnow.has(k.id))),
        )
        .map((k) => ({
          id: k.id,
          acts: own.has(k.id) ? [] : isCommonKnowledge(k) && !doesNotKnow.has(k.id) ? [...(commonActs(k) ?? [])].sort() : [],
        }))
        .sort((a, b) => a.id.localeCompare(b.id));
      const sheet = raw as { knowledge?: { id: string; acts?: string[] }[] };
      const actual = (sheet.knowledge ?? [])
        .map((k) => ({ id: k.id, acts: [...new Set(k.acts ?? [])].sort() }))
        .sort((a, b) => a.id.localeCompare(b.id));
      expect(actual, `${id} knowledge`).toEqual(expected);
    }
  });

  it('validates content/sheets.json and lets characters/<id>.json override it', () => {
    const bad = structuredClone(contentFiles) as Record<string, Json>;
    bad[SHEETS_FILE] = {
      ghost: { situation: [[{ act: '1' }]] },
      cop: { bogusList: [[{ act: '1' }]], brief: [[{ has: 'no-such-item' }]] },
    };
    expect(validateContent(bad)).toEqual([
      { file: SHEETS_FILE, field: 'ghost', message: '"ghost" is not a known character' },
      { file: SHEETS_FILE, field: 'cop.bogusList', message: 'is not a sheet condition list' },
      { file: SHEETS_FILE, field: 'cop.brief[0][0].has', message: '"no-such-item" is not a known item' },
    ]);

    const overridden = withEdit('characters/cop.json', (sheet) => {
      sheet.situation = [{ when: [{ act: '2' }], text: 'Override.' }];
    });
    const res = readContent(overridden);
    expect(res.issues).toEqual([]);
    expect(res.content?.sheets?.cop?.situation).toEqual([[{ act: '2' }]]);
  });
});

describe('sheet ↔ characters.json consistency and broken fixtures', () => {
  it('fails when a sheet trigger is missing from characters.json', () => {
    const broken = withEdit('characters/bartender.json', (sheet) => {
      sheet.triggers.push({
        id: 'extra-sheet-trigger',
        condition: 'the cat said a secret word',
        when: [{ flag: 'secret' }],
        line: 'Shh.',
      });
    });
    expect(validateContent(broken)).toEqual([
      {
        file: 'characters/bartender.json',
        field: `triggers[${sheetTriggers('bartender').length}].id`,
        message: '"extra-sheet-trigger" is not a trigger of "bartender" in content/characters.json',
      },
    ]);
  });

  it('fails when a characters.json trigger is missing from the sheet', () => {
    const broken = withEdit('characters/bartender.json', (sheet) => {
      sheet.triggers.pop();
    });
    expect(validateContent(broken)).toEqual([
      {
        file: 'characters/bartender.json',
        field: 'triggers',
        message: `is missing trigger "${sheetTriggers('bartender').at(-1)!.id}" from content/characters.json`,
      },
    ]);
  });

  it('fails when a character has triggers in characters.json and the sheet omits triggers altogether', () => {
    const broken = withEdit('characters/mayor.json', (sheet) => {
      delete sheet.triggers;
    });
    expect(validateContent(broken)).toEqual([
      {
        file: 'characters/mayor.json',
        field: 'triggers',
        message: 'is missing trigger "asked-for-key" from content/characters.json',
      },
      {
        file: 'characters/mayor.json',
        field: 'triggers',
        message: 'is missing trigger "gave-mane" from content/characters.json',
      },
    ]);
  });

  it("fails when a sheet trigger's when differs from characters.json", () => {
    const broken = withEdit('characters/sheryl-caw.json', (sheet) => {
      sheet.triggers[0].when = [{ has: 'guitar' }];
    });
    expect(validateContent(broken)).toEqual([
      {
        file: 'characters/sheryl-caw.json',
        field: 'triggers[0].when',
        message: `does not match trigger "${sheetTriggers('sheryl-caw')[0]!.id}" in content/characters.json`,
      },
    ]);
  });

  it("fails when a sheet trigger's condition wording differs from characters.json", () => {
    const broken = withEdit('characters/sheryl-caw.json', (sheet) => {
      sheet.triggers[0].condition = 'something completely different';
    });
    expect(validateContent(broken)).toEqual([
      {
        file: 'characters/sheryl-caw.json',
        field: 'triggers[0].condition',
        message: `does not match trigger "${sheetTriggers('sheryl-caw')[0]!.id}" in content/characters.json`,
      },
    ]);
  });

  it('fails on malformed when conditions in brief, must_say, triggers and goals', () => {
    const badBrief = withEdit('characters/cop.json', (sheet) => {
      sheet.brief[0].when.push({ bogus: 'x' });
    });
    expect(validateContent(badBrief)).toEqual([
      {
        file: 'characters/cop.json',
        field: 'brief[0].when[4]',
        message: expect.stringMatching(/must have exactly one of/),
      },
    ]);

    const badMustSay = withEdit('characters/cop.json', (sheet) => {
      sheet.must_say[0].when = [{ has: 'no-such-item' }];
    });
    expect(validateContent(badMustSay)).toEqual([
      {
        file: 'characters/cop.json',
        field: 'must_say[0].when[0].has',
        message: '"no-such-item" is not a known item',
      },
    ]);

    const badTrigger = withEdit('characters/mayor.json', (sheet) => {
      sheet.triggers[0].when = [{ act: '99' }];
    });
    expect(validateContent(badTrigger)).toEqual([
      {
        file: 'characters/mayor.json',
        field: 'triggers[0].when[0].act',
        message: '"99" is not a known act',
      },
    ]);

    const badGoal = withEdit('characters/cop.json', (sheet) => {
      sheet.goals[0].when = 'not-a-list';
    });
    expect(validateContent(badGoal)).toEqual([
      {
        file: 'characters/cop.json',
        field: 'goals[0].when',
        message: 'must be a list',
      },
    ]);
  });

  it('allows world conditions in brief and must_say while rejecting unknown world ids', () => {
    const ok = withEdit('characters/cop.json', (sheet) => {
      sheet.brief[0].when.push({ world: 'street' });
    });
    expect(validateContent(ok)).toEqual([]);

    const bad = withEdit('characters/cop.json', (sheet) => {
      sheet.brief[0].when.push({ world: 'mars' });
    });
    expect(validateContent(bad)).toEqual([
      {
        file: 'characters/cop.json',
        field: 'brief[0].when[4].world',
        message: '"mars" is not a known world',
      },
    ]);
  });

  it('ignores a stray legacy goal on a character sheet with a warning so old bundles still load', () => {
    const withGoal = withEdit('characters/cop.json', (sheet) => {
      sheet.goal = 'let the cat past';
    });
    const result = readContent(withGoal);
    expect(result.issues).toEqual([]);
    expect(result.content).not.toBeNull();
    expect(result.warnings).toContainEqual(
      expect.objectContaining({
        file: 'characters/cop.json',
        field: 'goal',
        message: expect.stringMatching(/ignored/i),
      }),
    );
  });

  it('refuses a talkable character without a sheet, even one with no triggers (#573)', () => {
    const { 'characters/cop.json': _, ...withoutCop } = allFiles;
    expect(validateContent(withoutCop, { withSheets: true })).toEqual([
      { file: 'characters/cop.json', field: '', message: expect.stringMatching(/is missing.*content\/rooms\/\S+ hotspots\[\d+\]/) },
    ]);
  });

  it('warns of a key no sheet has, such as a misspelled brief (#573)', () => {
    const misspelled = withEdit('characters/cop.json', (sheet) => {
      sheet.brefi = sheet.brief;
      delete sheet.brief;
    });
    const { issues, warnings } = readContent(misspelled, { withSheets: true });
    expect(issues).toEqual([]);
    expect(warnings).toContainEqual({ file: 'characters/cop.json', field: 'brefi', message: expect.any(String) });
  });

  /** The game with an usher nobody talks to, and no sheet for them. */
  const withUsher = (edit: (files: Record<string, Json>) => void = () => {}): ContentFiles => {
    const files = structuredClone(allFiles) as Record<string, Json>;
    files['content/characters.json']!.characters.push({ id: 'usher', name: 'Usher', model: 'character/bartender' });
    edit(files);
    return files;
  };
  const missingUsher = (where: string) => [{ file: 'characters/usher.json', field: '', message: expect.stringContaining(where) }];

  it('takes a character without a sheet who is never talked to', () => {
    expect(validateContent(withUsher(), { withSheets: true })).toEqual([]);
  });

  it('refuses a character without a sheet who is talked to only on a routine visit (#573)', () => {
    const visiting = withUsher((files) => {
      files['content/routines.json']!.routines.push({ character: 'usher', slots: [{ from: '09:00', to: '10:00', room: 'pub' }] });
    });
    expect(validateContent(visiting, { withSheets: true })).toEqual(missingUsher('content/routines.json (visiting pub)'));
  });

  it('refuses a character without a sheet who is talked to only in an improv conversation (#573)', () => {
    const improvising = withUsher((files) => {
      files['content/conversations/usher.json'] = { character: 'usher', entry: 'chat', nodes: [{ id: 'chat', type: 'improv' }] };
    });
    expect(validateContent(improvising, { withSheets: true })).toEqual(missingUsher('content/conversations/usher.json'));
  });

  it('warns of a key no entry of a sheet has, whichever list it is in (#573)', () => {
    const entries: Record<string, Json> = {
      situation: { text: 'x' },
      knowsText: { text: 'x' },
      mustNotReveal: { text: 'x' },
      must_say: { line: 'x' },
      brief: { line: 'x' },
      goals: { line: 'x' },
      triggers: { id: 'x', condition: 'x', notYet: [{ text: 'x', wehn: [] }] },
      knowledge: { id: 'x', answers: [], fact: 'x', line: 'x' },
      questions: { id: 'x', text: 'x' },
      deals: {
        id: 'y',
        asks: 'x',
        line: 'x',
        notYet: [{ text: 'x', wehn: [] }],
        hints: [{ text: 'x', wehn: [], after: { steps: 1 } }],
        gives: { line: 'x', wehn: [] },
        reveal: { lnie: 'x' },
      },
    };
    const misspelled = withEdit('characters/cop.json', (sheet) => {
      for (const [list, entry] of Object.entries(entries)) sheet[list] = [{ ...entry, wehn: [] }];
    });
    const fields = readContent(misspelled).warnings.filter(({ file }) => file === 'characters/cop.json').map(({ field }) => field);
    expect(fields.sort()).toEqual(
      [
        ...Object.keys(entries).map((list) => `${list}[0].wehn`),
        'triggers[0].notYet[0].wehn',
        'deals[0].notYet[0].wehn',
        'deals[0].hints[0].wehn',
        'deals[0].gives.wehn',
        'deals[0].reveal.lnie',
      ].sort(),
    );
  });

  it('refuses a misspelled key in a sheet deal that would cost the character its sheet (#573)', () => {
    const copy = structuredClone(allFiles) as Record<string, Json>;
    const character = copy['content/characters.json']!.characters.find((c: Json) => c.deals?.length && !c.deals[0].choose);
    const { id, asks, gives, reveal, notYet, done } = character.deals[0];
    const deal = { id, asks, line: gives.line, reveal_line: reveal?.line, notYet, done };
    const file = `characters/${character.id}.json`;
    const problemsWith = (extra: Json) => {
      copy[file]!.deals = [{ ...deal, ...extra }];
      return validateContent(copy).map((issue) => `${issue.file} ${issue.field}`);
    };
    expect(problemsWith({ gives: { line: 'x' }, hints: [{ text: 'x', after: { steps: 1 } }] })).toEqual([]);
    expect(problemsWith({ gives: { lien: 'x' } })).toEqual([`${file} deals[0].gives.line`]);
    expect(problemsWith({ hints: [{ text: 'x', after: { steps: 1, step: 2 } }] })).toEqual([`${file} deals[0].hints[0].after.step`]);
  });

  it('takes the keys of a sheet entry that only the backend reads', () => {
    const backendKeys = withEdit('characters/cop.json', (sheet) => {
      sheet.triggers = [{ id: 'x', condition: 'x', useItem: 'x' }];
      sheet.deals = [{ id: 'y', asks: 'x', line: 'x', show: [], reveal: { when: [], effects: [], line: 'x' }, gives: { effects: [], line: 'x' }, reaches: 'x' }];
    });
    expect(readContent(backendKeys).warnings.filter(({ file }) => file === 'characters/cop.json')).toEqual([]);
  });

  it('rejects unknown character sheet files, unknown unless_carrying items and bad knowledge/question ids', () => {
    const unknownChar: ContentFiles = {
      ...allFiles,
      'characters/ghost.json': { name: 'Ghost', sheet: 'Boo.', canned: 'Boo.' },
    };
    expect(validateContent(unknownChar)).toEqual([
      { file: 'characters/ghost.json', field: '', message: '"ghost" is not a known character' },
    ]);

    const badItem = withEdit('characters/cop.json', (sheet) => {
      sheet.must_say[0].unless_carrying = 'compass';
    });
    expect(validateContent(badItem)).toEqual([
      {
        file: 'characters/cop.json',
        field: 'must_say[0].unless_carrying',
        message: '"compass" is not a known item',
      },
    ]);

    const badKnowledge = withEdit('characters/cop.json', (sheet) => {
      sheet.knowledge[0].id = 'unknown-fact';
      sheet.knowledge[0].answers = ['unknown-question'];
      sheet.questions[0].id = 'unknown-question';
    });
    expect(validateContent(badKnowledge)).toEqual([
      {
        file: 'characters/cop.json',
        field: 'knowledge[0].id',
        message: '"unknown-fact" is not a known knowledge',
      },
      {
        file: 'characters/cop.json',
        field: 'knowledge[0].answers[0]',
        message: '"unknown-question" is not a known question or goal',
      },
      {
        file: 'characters/cop.json',
        field: 'questions[0].id',
        message: '"unknown-question" is not a known question',
      },
    ]);
  });

  it('validates trigger notYet on sheets and checks consistency with characters.json', () => {
    const copy = structuredClone(allFiles) as Record<string, Json>;
    const notYet = [
      { when: [{ has: 'broken-guitar' }], text: 'He has not brought a guitar that plays yet.' },
      { text: 'He is not ready for the stage yet.' },
    ];
    const sherylChar = copy['content/characters.json']!.characters.find((c: Json) => c.id === 'sheryl-caw');
    sherylChar.triggers[1].notYet = structuredClone(notYet);
    copy['characters/sheryl-caw.json']!.triggers[1].notYet = structuredClone(notYet);
    expect(validateContent(copy)).toEqual([]);

    // Text mismatch between sheet and characters.json is refused.
    const drifted = structuredClone(copy);
    drifted['characters/sheryl-caw.json']!.triggers[1].notYet[0].text = 'Different text.';
    expect(validateContent(drifted)).toEqual([
      {
        file: 'characters/sheryl-caw.json',
        field: 'triggers[1].notYet',
        message: `does not match trigger "${sheetTriggers('sheryl-caw')[1]!.id}" in content/characters.json`,
      },
    ]);

    // Missing notYet in sheet when characters.json has it is refused.
    const missing = structuredClone(copy);
    delete missing['characters/sheryl-caw.json']!.triggers[1].notYet;
    expect(validateContent(missing)).toEqual([
      {
        file: 'characters/sheryl-caw.json',
        field: 'triggers[1].notYet',
        message: `does not match trigger "${sheetTriggers('sheryl-caw')[1]!.id}" in content/characters.json`,
      },
    ]);

    // Malformed when inside sheet notYet is refused with the condition error (no duplicate mismatch).
    const badWhen = structuredClone(copy);
    badWhen['characters/sheryl-caw.json']!.triggers[1].notYet[0].when = [{ has: 'kazoo' }];
    expect(validateContent(badWhen)).toEqual([
      {
        file: 'characters/sheryl-caw.json',
        field: 'triggers[1].notYet[0].when[0].has',
        message: '"kazoo" is not a known item',
      },
    ]);

    // Digits in sheet notYet text emit a non-blocking warning.
    const withDigits = structuredClone(copy);
    withDigits['content/characters.json']!.characters.find((c: Json) => c.id === 'sheryl-caw').triggers[1].notYet[1].text =
      'Wait until 400 fans know him.';
    withDigits['characters/sheryl-caw.json']!.triggers[1].notYet[1].text = 'Wait until 400 fans know him.';
    const res = readContent(withDigits);
    expect(res.issues).toEqual([]);
    expect(res.warnings).toContainEqual({
      file: 'characters/sheryl-caw.json',
      field: 'triggers[1].notYet[1].text',
      message: 'contains digits; describe what is needed in words, never as numbers',
    });
  });

  it('supports schema 1.53 in SUPPORTED_SCHEMA', () => {
    expect(SUPPORTED_SCHEMA.major).toBe(1);
    expect(SUPPORTED_SCHEMA.minor).toBeGreaterThanOrEqual(53);
  });

  it('validates act-aware situation, knowsText, mustNotReveal and knowledge.acts on sheets (#532)', () => {
    const valid = withEdit('characters/cop.json', (sheet) => {
      sheet.situation = [
        { when: [{ act: '1' }], text: 'You are on a stakeout on the High Street.' },
        { when: [{ act: '2' }, { world: 'street' }], text: 'You are checking the inbox.' },
        { text: 'You always wear your badge.' },
      ];
      sheet.knowsText = [
        { when: [{ act: '1' }], text: 'The music lot go to The Three Crows.' },
        { when: [{ flag: 'crows-marked' }], text: 'The cat already has the pub on his map.' },
      ];
      sheet.mustNotReveal = [
        { when: [{ act: '1' }], text: 'the way to The Three Crows in words' },
      ];
      sheet.knowledge[0].acts = ['1'];
    });
    expect(validateContent(valid)).toEqual([]);

    const badWhen = withEdit('characters/cop.json', (sheet) => {
      sheet.situation = [{ when: [{ act: '99' }], text: 'Somewhere unknown.' }];
      sheet.knowsText = [{ when: [{ bogus: true }], text: 'Bad condition.' }];
      sheet.mustNotReveal = [{ when: [{ has: 'no-such-item' }], text: 'Secret.' }];
    });
    expect(validateContent(badWhen)).toEqual([
      { file: 'characters/cop.json', field: 'situation[0].when[0].act', message: '"99" is not a known act' },
      {
        file: 'characters/cop.json',
        field: 'knowsText[0].when[0]',
        message: expect.stringMatching(/must have exactly one of/),
      },
      {
        file: 'characters/cop.json',
        field: 'mustNotReveal[0].when[0].has',
        message: '"no-such-item" is not a known item',
      },
    ]);

    const badShapes = withEdit('characters/cop.json', (sheet) => {
      sheet.situation = 'not-a-list';
      sheet.knowsText = [{ text: '   ' }];
      sheet.mustNotReveal = [{}];
      sheet.knowledge[0].acts = ['99'];
    });
    expect(validateContent(badShapes)).toEqual([
      { file: 'characters/cop.json', field: 'situation', message: 'must be a list' },
      { file: 'characters/cop.json', field: 'knowsText[0].text', message: 'is empty' },
      { file: 'characters/cop.json', field: 'mustNotReveal[0].text', message: 'is missing' },
      { file: 'characters/cop.json', field: 'knowledge[0].acts[0]', message: '"99" is not a known act' },
    ]);
  });

  it('refuses sheet knowledge ids or acts that disagree with knowledge.json and characters.json', () => {
    const wrongActs = withEdit('characters/cop.json', (sheet) => {
      sheet.knowledge[0].acts = ['2'];
    });
    expect(validateContent(wrongActs)).toEqual([
      {
        file: 'characters/cop.json',
        field: 'knowledge[0].acts',
        message: 'does not match common-knowledge acts for "shop-strings" in content/knowledge.json',
      },
    ]);

    const missingKnowledge = withEdit('characters/cop.json', (sheet) => {
      sheet.knowledge.shift();
    });
    expect(validateContent(missingKnowledge)).toEqual([
      {
        file: 'characters/cop.json',
        field: 'knowledge',
        message: 'is missing knowledge "shop-strings" from content/knowledge.json',
      },
    ]);

    const extraKnowledge = withEdit('characters/bartender.json', (sheet) => {
      sheet.knowledge.push({
        id: 'crows-pub',
        answers: ['where-musicians'],
        fact: 'Not hers.',
        line: 'Not hers.',
        own: true,
      });
    });
    expect(validateContent(extraKnowledge)).toEqual([
      {
        file: 'characters/bartender.json',
        field: `knowledge[${(allFiles['characters/bartender.json'] as { knowledge: unknown[] }).knowledge.length}].id`,
        message: '"crows-pub" is not knowledge "bartender" can give in content/knowledge.json and content/characters.json',
      },
    ]);
  });

  it('compiles shop-owner and mayor Act 1 trigger plans in every order', async () => {
    const { newGame, promptPlan } = await import('../../../src/domain');
    const content = readContent(allFiles).content!;
    const base = newGame(content);
    const openFor = (character: string, patch: Partial<typeof base>) =>
      (promptPlan(content, { ...base, act: '1', ...patch }, character).triggers ?? [])
        .filter((t) => t.state === 'open')
        .map((t) => t.id);

    const shopCases: [string[], Record<string, boolean | string>, string[]][] = [
      [['broken-guitar', 'map'], {}, ['took-guitar']],
      [['map', 'repair-ticket'], { 'guitar-at-shop': true }, ['gave-guitar-back']],
      [['map', 'repair-ticket', 'mane-string'], { 'guitar-at-shop': true }, ['strung-guitar']],
      [['broken-guitar', 'map', 'mane-string'], {}, ['strung-guitar']],
      [['broken-guitar', 'map', 'mane-string'], { 'guitar-at-shop': 'back' }, ['strung-guitar']],
      [
        ['map', 'repair-ticket', 'ingredient-money'],
        { 'guitar-at-shop': true, 'guitar-strung': true },
        ['mended-guitar'],
      ],
      [['guitar', 'map'], { 'guitar-at-shop': false }, []],
    ];
    for (const [carried, flags, expected] of shopCases) {
      expect(
        openFor('shop-owner', {
          inventory: { carried, pickedUp: carried },
          flags,
          stats: { ...base.stats, money: 20 },
        }),
      ).toEqual(expected);
    }

    expect(
      openFor('mayor', { inventory: { carried: ['broken-guitar', 'map'], pickedUp: [] } }),
    ).toEqual(['asked-for-key']);
    expect(
      openFor('mayor', { inventory: { carried: ['map', 'gutter-lane-key'], pickedUp: [] } }),
    ).toEqual(['gave-mane']);
    expect(
      openFor('mayor', {
        inventory: { carried: ['map', 'gutter-lane-key', 'mayors-approval'], pickedUp: [] },
        flags: { 'mane-given': true },
      }),
    ).toEqual([]);
  });
});
