import {
  type ActId,
  type Brief,
  type Character,
  type CharacterId,
  type Condition,
  type DealGives,
  type DealReveal,
  type GoalId,
  type HintStep,
  type InstrumentId,
  type ItemId,
  type Knowledge,
  knowledgeActsFor,
  type KnowledgeId,
  type QuestionId,
  SHEET_CONDITION_LISTS,
  type SheetConditionList,
  type SheetConditions,
} from '../domain';
import type { Field, Known } from './validate';

/**
 * Character sheets (`backend/src/punland_api/content/characters/<id>.json`, or `characters/<id>.json`
 * in a bundle) checked with `validate.ts`'s own condition reader (#524).
 *
 * A sheet is a projection derived from validated content, not a separate source of truth for game
 * rules: every `when` is parsed as a real `Condition[]` against the game's ids, and every trigger
 * matches `content/characters.json` (ids, `condition` text, `when` conditions and `notYet` entries).
 */

/** A character sheet's path in a bundle, or passed to `readContent`; its id is its file name. */
export const SHEET_FILE = /^characters\/([^/]+)\.json$/;

/** Derived sheet conditions file in validated frontend content (`content/sheets.json`, #547). */
export const SHEETS_FILE = 'content/sheets.json';

/** Valid trigger / knowledge id, matching `TRIGGER_ID` in `backend/src/punland_api/characters.py`. */
const SHEET_ID = /^[A-Za-z0-9_-]{1,64}$/;

export interface SheetMustSay {
  line: string;
  unless_carrying?: ItemId;
  when?: Condition[];
}

export interface SheetBrief {
  line: string;
  when?: Condition[];
}

export interface SheetTrigger {
  id: string;
  condition: string;
  when?: Condition[];
  notYet?: Brief[];
  line?: string;
}

export interface SheetGoal {
  line: string;
  when?: Condition[];
}

export interface SheetKnowledge {
  id: KnowledgeId;
  answers: (QuestionId | GoalId)[];
  fact: string;
  line: string;
  own?: boolean;
  acts?: ActId[];
  /**
   * Spread knowledge (schema 1.58): the character is one of the item's `among`, and gives it only in
   * a game that made it a holder (the turn's `holds`); otherwise it may point to one (`refers`).
   */
  spread?: boolean;
}

export interface SheetQuestion {
  id: QuestionId;
  text: string;
}

/**
 * Optional deal entry on a character sheet. Authors write deals once in `content/characters.json`
 * (which the backend reads directly); a sheet does not need to repeat them. When present, a sheet
 * deal uses the same `notYet: [{ when?, text }]` shape as triggers.
 */
export interface SheetDeal {
  id: string;
  asks: string;
  line: string;
  reveal_line?: string;
  notYet?: Brief[];
  done?: string;
  choices?: InstrumentId[];
  hints?: HintStep[];
}

export interface CharacterSheet {
  id: CharacterId;
  name: string;
  sheet: string;
  canned: string;
  givesHints?: boolean;
  situation?: Brief[];
  knowsText?: Brief[];
  mustNotReveal?: Brief[];
  must_say?: SheetMustSay[];
  brief?: SheetBrief[];
  player_objective?: string;
  triggers?: SheetTrigger[];
  deals?: SheetDeal[];
  goals?: SheetGoal[];
  knowledge?: SheetKnowledge[];
  questions?: SheetQuestion[];
}

/** Every key a sheet may have: what `readSheet` reads, what only the backend does, and the retired `goal`. */
const SHEET_KEYS = {
  name: true,
  sheet: true,
  canned: true,
  givesHints: true,
  situation: true,
  knowsText: true,
  mustNotReveal: true,
  must_say: true,
  brief: true,
  player_objective: true,
  triggers: true,
  deals: true,
  goals: true,
  knowledge: true,
  questions: true,
  pronouns: true,
  stranger: true,
  goal: true,
} satisfies Keys<Omit<CharacterSheet, 'id'>, 'pronouns' | 'stranger' | 'goal'>;

const TEXT_KEYS = { when: true, text: true } satisfies Keys<Brief>;
const LINE_KEYS = { line: true, when: true } satisfies Keys<SheetBrief> & Keys<SheetGoal>;
const MUST_SAY_KEYS = { line: true, unless_carrying: true, when: true } satisfies Keys<SheetMustSay>;
const TRIGGER_KEYS = {
  id: true,
  condition: true,
  when: true,
  notYet: true,
  line: true,
  useItem: true,
} satisfies Keys<SheetTrigger, 'useItem'>;
const KNOWLEDGE_KEYS = {
  id: true,
  answers: true,
  fact: true,
  line: true,
  own: true,
  acts: true,
  spread: true,
} satisfies Keys<SheetKnowledge>;
const QUESTION_KEYS = { id: true, text: true } satisfies Keys<SheetQuestion>;
/** `not_yet` is refused by its own check. */
const DEAL_KEYS = {
  id: true,
  asks: true,
  line: true,
  reveal_line: true,
  notYet: true,
  done: true,
  choices: true,
  hints: true,
  show: true,
  reveal: true,
  gives: true,
  reaches: true,
  not_yet: true,
} satisfies Keys<SheetDeal, 'show' | 'reveal' | 'gives' | 'reaches' | 'not_yet'>;
const HINT_KEYS = { after: true, text: true } satisfies Keys<HintStep>;
const GIVES_KEYS = { effects: true, line: true } satisfies Keys<DealGives>;
const REVEAL_KEYS = { when: true, effects: true, line: true } satisfies Keys<DealReveal>;

/** Every key of `T`, and the `More` that only the backend reads or that have a check of their own. */
type Keys<T, More extends string = never> = Record<keyof T | More, true>;

/** Whether `field` is an object, warning of each key it has that isn't in `keys`. */
function objectOf(field: Field, keys: Readonly<Record<string, true>>): boolean {
  if (!field.object()) return false;
  warnUnknownKeys(field, keys);
  return true;
}

/**
 * Warns of each key of the object `field` that isn't in `keys`. A warning, not a problem: a bundle
 * of a newer minor schema version may have keys this engine doesn't know.
 */
function warnUnknownKeys(field: Field, keys: Readonly<Record<string, true>>): void {
  if (!isRecord(field.value)) return;
  for (const key of Object.keys(field.value)) {
    if (!Object.hasOwn(keys, key)) field.get(key).warn('is not a key a character sheet has here, and is ignored');
  }
}

/** The condition reader from `validate.ts`, passed in so `sheets.ts` shares its exact rules. */
export type ReadConditions = (list: Field, known: Known, inWorld?: boolean) => Condition[];

/** The hint ladder reader from `validate.ts`, passed in like `ReadConditions`. */
export type ReadHints = (list: Field, known: Known) => HintStep[];

/**
 * Reads one character sheet, checking its shape, every `when` condition, item/knowledge/question
 * references, and trigger consistency with the matching entry in `content/characters.json`.
 */
export function readSheet(
  file: Field,
  id: string,
  character: Character | undefined,
  knowledgeById: Readonly<Record<string, Knowledge>>,
  known: Known,
  readConditions: ReadConditions,
  readHints: ReadHints,
): CharacterSheet {
  if (!known.character.has(id)) {
    file.problem(`"${id}" is not a known character`);
  }
  if (!objectOf(file, SHEET_KEYS)) {
    return { id: id as CharacterId, name: '', sheet: '', canned: '' };
  }

  const name = file.get('name').text();
  const sheet = file.get('sheet').text();
  const canned = file.get('canned').text();
  const givesHints = file.get('givesHints').optional((f) => f.boolean());
  const situation = readSheetParts(file.get('situation'), known, readConditions);
  const knowsText = readSheetParts(file.get('knowsText'), known, readConditions);
  const mustNotReveal = readSheetParts(file.get('mustNotReveal'), known, readConditions);
  const goal = file.get('goal');
  if (goal.present) goal.warn('goal is no longer supported and is ignored');
  const player_objective = file.get('player_objective').optional((f) => f.text());

  const must_say = file.get('must_say').optional((list) =>
    list.list((entry): SheetMustSay => {
      if (!objectOf(entry, MUST_SAY_KEYS)) return { line: '' };
      const line = entry.get('line').text();
      const unless_carrying = entry.get('unless_carrying').optional((f) => f.id('item', known.item));
      const when = entry.get('when').optional((f) => readConditions(f, known, true));
      return {
        line,
        ...(unless_carrying !== undefined && { unless_carrying }),
        ...(when !== undefined && { when }),
      };
    }),
  );

  const brief = file.get('brief').optional((list) =>
    list.list((entry): SheetBrief => {
      if (!objectOf(entry, LINE_KEYS)) return { line: '' };
      const line = entry.get('line').text();
      const when = entry.get('when').optional((f) => readConditions(f, known, true));
      return { line, ...(when !== undefined && { when }) };
    }),
  );

  const triggerWhenValid: boolean[] = [];
  const triggerNotYetValid: boolean[] = [];
  const triggersField = file.get('triggers');
  const triggers = triggersField.optional((list) => {
    const seen = new Set<string>();
    return list.list((entry): SheetTrigger => {
      if (!objectOf(entry, TRIGGER_KEYS)) {
        triggerWhenValid.push(false);
        triggerNotYetValid.push(false);
        return { id: '', condition: '' };
      }
      const idField = entry.get('id');
      const triggerId = idField.text();
      if (typeof idField.value === 'string' && triggerId && !SHEET_ID.test(triggerId)) {
        idField.problem('must be letters, digits, - or _ (at most 64)');
      } else if (seen.has(triggerId)) {
        idField.problem("is used by another of the character's triggers");
      }
      seen.add(triggerId);
      const condition = entry.get('condition').text();
      let whenOk = true;
      const when = entry.get('when').optional((f) => {
        const parsed = f.checked((w) => readConditions(w, known, false));
        if (parsed === undefined) {
          whenOk = false;
          return [];
        }
        return parsed;
      });
      triggerWhenValid.push(whenOk);
      const { notYet, valid: notYetOk } = readSheetNotYet(entry.get('notYet'), known, readConditions);
      triggerNotYetValid.push(notYetOk);
      const line = entry.get('line').optional((f) => f.text());
      return {
        id: triggerId,
        condition,
        ...(when !== undefined && { when }),
        ...(notYet !== undefined && { notYet }),
        ...(line !== undefined && { line }),
      };
    });
  });

  const goals = file.get('goals').optional((list) =>
    list.list((entry): SheetGoal => {
      if (!objectOf(entry, LINE_KEYS)) return { line: '' };
      const line = entry.get('line').text();
      const when = entry.get('when').optional((f) => readConditions(f, known, true));
      return { line, ...(when !== undefined && { when }) };
    }),
  );

  let knowledgeIdsValid = true;
  const knowledgeAnswersValid: boolean[] = [];
  const knowledgeActsValid: boolean[] = [];
  const knowledgeField = file.get('knowledge');
  const knowledge = knowledgeField.optional((list) => {
    const seen = new Set<string>();
    return list.list((entry): SheetKnowledge => {
      if (!objectOf(entry, KNOWLEDGE_KEYS)) {
        knowledgeIdsValid = false;
        knowledgeAnswersValid.push(false);
        knowledgeActsValid.push(false);
        return { id: '' as KnowledgeId, answers: [], fact: '', line: '' };
      }
      const idField = entry.get('id');
      const knowledgeId = idField.id('knowledge', known.knowledge);
      if (typeof idField.value !== 'string' || !known.knowledge.has(knowledgeId)) {
        knowledgeIdsValid = false;
      } else if (!SHEET_ID.test(knowledgeId)) {
        idField.problem('must be letters, digits, - or _ (at most 64)');
      } else if (seen.has(knowledgeId)) {
        idField.problem('is used by another knowledge item of this sheet');
      }
      seen.add(knowledgeId);
      const parsedAnswers = entry.get('answers').checked((l) =>
        l.list((a): QuestionId | GoalId => {
          const answer = a.string();
          if (typeof a.value === 'string' && !known.question.has(answer) && !known.goal.has(answer)) {
            a.problem(`"${answer}" is not a known question or goal`);
          }
          return answer as QuestionId | GoalId;
        }),
      );
      knowledgeAnswersValid.push(parsedAnswers !== undefined);
      const answers = parsedAnswers ?? [];
      const fact = entry.get('fact').text();
      const line = entry.get('line').text();
      const own = entry.get('own').optional((f) => f.boolean());
      let actsOk = true;
      const acts = entry.get('acts').optional((f) => {
        const parsed = f.checked((l) => l.list((a) => a.id('act', known.act)));
        if (parsed === undefined) {
          actsOk = false;
          return [];
        }
        return parsed;
      });
      knowledgeActsValid.push(actsOk);
      const spread = entry.get('spread').optional((f) => f.boolean());
      return {
        id: knowledgeId,
        answers,
        fact,
        line,
        ...(own !== undefined && { own }),
        ...(acts !== undefined && { acts }),
        ...(spread !== undefined && { spread }),
      };
    });
  });

  const questions = file.get('questions').optional((list) => {
    const seen = new Set<string>();
    return list.list((entry): SheetQuestion => {
      if (!objectOf(entry, QUESTION_KEYS)) return { id: '' as QuestionId, text: '' };
      const idField = entry.get('id');
      const questionId = idField.id('question', known.question);
      if (seen.has(questionId)) idField.problem('is used by another question of this sheet');
      seen.add(questionId);
      return { id: questionId, text: entry.get('text').text() };
    });
  });

  const dealNotYetValid: boolean[] = [];
  const dealsField = file.get('deals');
  const triggerIds = new Set((triggers ?? []).map((t) => t.id));
  const deals = dealsField.optional((list) => {
    const seen = new Set<string>();
    return list.list((entry): SheetDeal => {
      if (!objectOf(entry, DEAL_KEYS)) {
        dealNotYetValid.push(false);
        return { id: '', asks: '', line: '' };
      }
      const idField = entry.get('id');
      const dealId = idField.text();
      if (typeof idField.value === 'string' && dealId && !SHEET_ID.test(dealId)) {
        idField.problem('must be letters, digits, - or _ (at most 64)');
      } else if (seen.has(dealId)) {
        idField.problem("is used by another of the character's deals");
      } else if (triggerIds.has(dealId)) {
        idField.problem("is used by one of the character's triggers");
      }
      seen.add(dealId);
      const asks = entry.get('asks').text();
      const line = entry.get('line').text();
      const reveal_line = entry.get('reveal_line').optional((f) => f.text());
      const legacyNotYet = entry.get('not_yet');
      if (legacyNotYet.present) {
        legacyNotYet.problem('use "notYet" ([{ when?, text }]), not "not_yet"');
      }
      const { notYet, valid: notYetOk } = readSheetNotYet(entry.get('notYet'), known, readConditions);
      dealNotYetValid.push(notYetOk);
      const done = entry.get('done').optional((f) => f.text());
      const hints = entry.get('hints').optional((list) => {
        for (const hint of list.elements) warnUnknownKeys(hint, HINT_KEYS);
        return readHints(list, known);
      });
      entry.get('reveal').optional((reveal) => objectOf(reveal, REVEAL_KEYS));
      // The backend refuses the whole sheet for a `gives` without its line.
      entry.get('gives').optional((gives) => objectOf(gives, GIVES_KEYS) && gives.get('line').text());
      const choices = entry.get('choices').optional((l) => l.list((c) => c.id('instrument', known.instrument)));
      return {
        id: dealId,
        asks,
        line,
        ...(reveal_line !== undefined && { reveal_line }),
        ...(notYet !== undefined && { notYet }),
        ...(done !== undefined && { done }),
        ...(choices !== undefined && { choices }),
        ...(hints !== undefined && { hints }),
      };
    });
  });

  if (character && (!triggersField.present || Array.isArray(triggersField.value))) {
    checkTriggersMatch(file, id, triggers ?? [], triggerWhenValid, triggerNotYetValid, character);
  }
  if (character && Array.isArray(dealsField.value)) {
    checkDealsMatch(file, id, deals ?? [], dealNotYetValid, character);
  }
  if (character && (!knowledgeField.present || Array.isArray(knowledgeField.value))) {
    checkKnowledgeMatch(
      file,
      id,
      knowledge ?? [],
      knowledgeIdsValid,
      knowledgeAnswersValid,
      knowledgeActsValid,
      character,
      knowledgeById,
    );
  }

  return {
    id: id as CharacterId,
    name,
    sheet,
    canned,
    ...(givesHints !== undefined && { givesHints }),
    ...(situation !== undefined && { situation }),
    ...(knowsText !== undefined && { knowsText }),
    ...(mustNotReveal !== undefined && { mustNotReveal }),
    ...(must_say !== undefined && { must_say }),
    ...(brief !== undefined && { brief }),
    ...(player_objective !== undefined && { player_objective }),
    ...(triggers !== undefined && { triggers }),
    ...(deals !== undefined && { deals }),
    ...(goals !== undefined && { goals }),
    ...(knowledge !== undefined && { knowledge }),
    ...(questions !== undefined && { questions }),
  };
}

/**
 * Checks that a sheet's triggers match `content/characters.json`: same trigger ids, same `when`
 * conditions, same `notYet` entries and same `condition` wording.
 */
function checkTriggersMatch(
  file: Field,
  characterId: string,
  sheetTriggers: readonly SheetTrigger[],
  triggerWhenValid: readonly boolean[],
  triggerNotYetValid: readonly boolean[],
  character: Character,
): void {
  const charTriggers = character.triggers ?? [];
  const charById = new Map(charTriggers.map((t) => [t.id, t]));
  const sheetById = new Map(sheetTriggers.map((t) => [t.id, t]));

  for (const [i, trigger] of sheetTriggers.entries()) {
    if (!trigger.id) continue;
    const expected = charById.get(trigger.id);
    if (!expected) {
      file.get('triggers').get(i).get('id').problem(`"${trigger.id}" is not a trigger of "${characterId}" in content/characters.json`);
      continue;
    }
    if (trigger.condition && trigger.condition !== expected.condition) {
      file.get('triggers').get(i).get('condition').problem(`does not match trigger "${trigger.id}" in content/characters.json`);
    }
    if (triggerWhenValid[i] && !sameConditions(trigger.when, expected.when)) {
      file.get('triggers').get(i).get('when').problem(`does not match trigger "${trigger.id}" in content/characters.json`);
    }
    if (triggerNotYetValid[i] && !sameNotYet(trigger.notYet, expected.notYet)) {
      file.get('triggers').get(i).get('notYet').problem(`does not match trigger "${trigger.id}" in content/characters.json`);
    }
  }

  for (const expected of charTriggers) {
    if (!sheetById.has(expected.id)) {
      file.get('triggers').problem(`is missing trigger "${expected.id}" from content/characters.json`);
    }
  }
}

/** Reads an act-aware sheet part list (`situation`, `knowsText`, `mustNotReveal`: `[{ when?, text }]`, schema 1.53). */
function readSheetParts(field: Field, known: Known, readConditions: ReadConditions): Brief[] | undefined {
  return field.optional((list) =>
    list.list((entry): Brief => {
      if (!objectOf(entry, TEXT_KEYS)) return { text: '' };
      const text = entry.get('text').text();
      const when = entry.get('when').optional((f) => readConditions(f, known, true));
      return { text, ...(when !== undefined && { when }) };
    }),
  );
}

/** Reads `notYet: [{ when?, text }]` on a sheet trigger or deal (unified with schema 1.46). */
function readSheetNotYet(
  field: Field,
  known: Known,
  readConditions: ReadConditions,
): { notYet: Brief[] | undefined; valid: boolean } {
  let valid = true;
  const notYet = field.optional((f) => {
    const parsed = f.checked((notYetList) =>
      notYetList.list((ny): Brief => {
        if (!objectOf(ny, TEXT_KEYS)) return { text: '' };
        const nyWhen = ny.get('when').optional((w) => readConditions(w, known, false));
        const textField = ny.get('text');
        const text = textField.text();
        if (typeof textField.value === 'string' && /\d/.test(text)) {
          textField.warn('contains digits; describe what is needed in words, never as numbers');
        }
        return { ...(nyWhen !== undefined && { when: nyWhen }), text };
      }),
    );
    if (parsed === undefined) {
      valid = false;
      return [];
    }
    return parsed;
  });
  return { notYet, valid };
}

/** Structural equality for `notYet` lists, treating omitted `notYet` and `[]` as equal. */
function sameNotYet(a: readonly Brief[] | undefined, b: readonly Brief[] | undefined): boolean {
  const left = a ?? [];
  const right = b ?? [];
  return (
    left.length === right.length &&
    left.every((item, i) => item.text === right[i]!.text && sameConditions(item.when, right[i]!.when))
  );
}

/**
 * Checks any deals optionally listed on a character sheet against `content/characters.json`:
 * sheets do not have to repeat deals (the backend reads them from `content/characters.json`),
 * so missing deals are not an error, while any listed deal must exist and stay in sync.
 */
function checkDealsMatch(
  file: Field,
  characterId: string,
  sheetDeals: readonly SheetDeal[],
  dealNotYetValid: readonly boolean[],
  character: Character,
): void {
  const charById = new Map((character.deals ?? []).map((d) => [d.id, d]));

  for (const [i, deal] of sheetDeals.entries()) {
    if (!deal.id) continue;
    const expected = charById.get(deal.id);
    if (!expected) {
      file.get('deals').get(i).get('id').problem(`"${deal.id}" is not a deal of "${characterId}" in content/characters.json`);
      continue;
    }
    if (deal.asks && deal.asks !== expected.asks) {
      file.get('deals').get(i).get('asks').problem(`does not match deal "${deal.id}" in content/characters.json`);
    }
    if (deal.line && deal.line !== expected.gives.line) {
      file.get('deals').get(i).get('line').problem(`does not match deal "${deal.id}" in content/characters.json`);
    }
    if ((deal.reveal_line ?? '') !== (expected.reveal?.line ?? '')) {
      file.get('deals').get(i).get('reveal_line').problem(`does not match deal "${deal.id}" in content/characters.json`);
    }
    if ((deal.done ?? '') !== (expected.done ?? '')) {
      file.get('deals').get(i).get('done').problem(`does not match deal "${deal.id}" in content/characters.json`);
    }
    if (dealNotYetValid[i] && !sameNotYet(deal.notYet, expected.notYet)) {
      file.get('deals').get(i).get('notYet').problem(`does not match deal "${deal.id}" in content/characters.json`);
    }
    const expectedChoices = expected.choose?.from === 'plays' ? (character.plays ?? []).map((p) => p.instrument) : [];
    if (!sameValue(deal.choices ?? [], expectedChoices)) {
      file.get('deals').get(i).get('choices').problem(`does not match deal "${deal.id}" in content/characters.json`);
    }
  }
}

/**
 * Checks that a sheet's `knowledge` entries stay in sync with `content/knowledge.json` and
 * `content/characters.json`: the engine picks `plan.answers` / `plan.told` and applies
 * common-knowledge act limits from those files, so the sheet's knowledge ids, `answers`, and
 * optional `acts` must agree with them.
 */
function checkKnowledgeMatch(
  file: Field,
  characterId: string,
  sheetKnowledge: readonly SheetKnowledge[],
  knowledgeIdsValid: boolean,
  knowledgeAnswersValid: readonly boolean[],
  knowledgeActsValid: readonly boolean[],
  character: Character,
  knowledgeById: Readonly<Record<string, Knowledge>>,
): void {
  const expected = new Map<string, readonly string[]>();
  for (const k of Object.values(knowledgeById)) {
    if (k.answers.length === 0) continue;
    const acts = knowledgeActsFor(character, k, k.spread?.among.includes(character.id) ?? false);
    if (acts === undefined) continue;
    expected.set(k.id, [...acts].sort());
  }

  const sheetById = new Set<string>();
  for (const [i, entry] of sheetKnowledge.entries()) {
    if (!entry.id || !Object.hasOwn(knowledgeById, entry.id)) continue;
    sheetById.add(entry.id);
    const expectedActs = expected.get(entry.id);
    if (expectedActs === undefined) {
      file
        .get('knowledge')
        .get(i)
        .get('id')
        .problem(`"${entry.id}" is not knowledge "${characterId}" can give in content/knowledge.json and content/characters.json`);
      continue;
    }
    if (knowledgeAnswersValid[i]) {
      const actualAnswers = [...new Set(entry.answers)].sort();
      const expectedAnswers = [...new Set(knowledgeById[entry.id]!.answers)].sort();
      if (!sameValue(actualAnswers, expectedAnswers)) {
        file
          .get('knowledge')
          .get(i)
          .get('answers')
          .problem(`does not match answers for "${entry.id}" in content/knowledge.json`);
      }
    }
    if (knowledgeActsValid[i]) {
      const actualActs = [...new Set(entry.acts ?? [])].sort();
      if (!sameValue(actualActs, expectedActs)) {
        file
          .get('knowledge')
          .get(i)
          .get('acts')
          .problem(`does not match common-knowledge acts for "${entry.id}" in content/knowledge.json`);
      }
    }
  }

  if (knowledgeIdsValid) {
    for (const expectedId of expected.keys()) {
      if (!sheetById.has(expectedId)) {
        file.get('knowledge').problem(`is missing knowledge "${expectedId}" from content/knowledge.json`);
      }
    }
  }
}

/** Structural equality for condition lists, treating omitted `when` and `[]` as equal. */
export function sameConditions(a: readonly Condition[] | undefined, b: readonly Condition[] | undefined): boolean {
  return sameValue(a ?? [], b ?? []);
}

function sameValue(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (Array.isArray(a) && Array.isArray(b)) {
    return a.length === b.length && a.every((item, i) => sameValue(item, b[i]));
  }
  if (isRecord(a) && isRecord(b)) {
    const keys = Object.keys(a);
    return keys.length === Object.keys(b).length && keys.every((key) => Object.hasOwn(b, key) && sameValue(a[key], b[key]));
  }
  return false;
}

/**
 * Extracts only the conditional `when` clauses from `sheet` (no prose), omitting unconditional
 * entries and empty lists (#547). Returns `undefined` when the sheet has no conditional entries.
 */
export function sheetConditions(sheet: CharacterSheet): SheetConditions | undefined {
  const out: Partial<Record<SheetConditionList, readonly (readonly Condition[])[]>> = {};
  let any = false;
  for (const list of SHEET_CONDITION_LISTS) {
    const entries = sheet[list];
    if (!entries) continue;
    const whens = entries.flatMap((entry) => (entry.when?.length ? [entry.when] : []));
    if (whens.length > 0) {
      out[list] = whens;
      any = true;
    }
  }
  return any ? out : undefined;
}

const SHEET_CONDITION_LIST_SET: ReadonlySet<string> = new Set(SHEET_CONDITION_LISTS);

/**
 * Reads `content/sheets.json`, validating character ids, list names, and every condition using
 * `validate.ts`'s own condition reader (#547).
 */
export function readSheetConditions(
  file: Field,
  known: Known,
  readConditions: ReadConditions,
): Record<string, SheetConditions> {
  if (!file.object() || !isRecord(file.value)) return {};
  const out: Record<string, SheetConditions> = {};
  for (const charId of Object.keys(file.value)) {
    const entry = file.get(charId);
    if (!known.character.has(charId)) {
      entry.problem(`"${charId}" is not a known character`);
      continue;
    }
    if (!entry.object() || !isRecord(entry.value)) continue;
    const conds: Partial<Record<SheetConditionList, readonly (readonly Condition[])[]>> = {};
    let any = false;
    for (const key of Object.keys(entry.value)) {
      const listField = entry.get(key);
      if (!SHEET_CONDITION_LIST_SET.has(key)) {
        listField.problem('is not a sheet condition list');
        continue;
      }
      const whens = listField.list((whenField) => readConditions(whenField, known, true)).filter((w) => w.length > 0);
      if (whens.length > 0) {
        conds[key as SheetConditionList] = whens;
        any = true;
      }
    }
    if (any) out[charId] = conds;
  }
  return out;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
