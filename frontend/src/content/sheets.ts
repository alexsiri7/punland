import type { Brief, Character, CharacterId, Condition, GoalId, ItemId, KnowledgeId, QuestionId } from '../domain';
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
}

export interface SheetQuestion {
  id: QuestionId;
  text: string;
}

export interface CharacterSheet {
  id: CharacterId;
  name: string;
  sheet: string;
  canned: string;
  goal?: string;
  must_say?: SheetMustSay[];
  brief?: SheetBrief[];
  player_objective?: string;
  triggers?: SheetTrigger[];
  goals?: SheetGoal[];
  knowledge?: SheetKnowledge[];
  questions?: SheetQuestion[];
}

/** The condition reader from `validate.ts`, passed in so `sheets.ts` shares its exact rules. */
export type ReadConditions = (list: Field, known: Known, inWorld?: boolean) => Condition[];

/**
 * Reads one character sheet, checking its shape, every `when` condition, item/knowledge/question
 * references, and trigger consistency with the matching entry in `content/characters.json`.
 */
export function readSheet(
  file: Field,
  id: string,
  character: Character | undefined,
  known: Known,
  readConditions: ReadConditions,
): CharacterSheet {
  if (!known.character.has(id)) {
    file.problem(`"${id}" is not a known character`);
  }
  if (!file.object()) {
    return { id: id as CharacterId, name: '', sheet: '', canned: '' };
  }

  const name = file.get('name').text();
  const sheet = file.get('sheet').text();
  const canned = file.get('canned').text();
  const goal = file.get('goal').optional((f) => f.text());
  const player_objective = file.get('player_objective').optional((f) => f.text());

  const must_say = file.get('must_say').optional((list) =>
    list.list((entry): SheetMustSay => {
      if (!entry.object()) return { line: '' };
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
      if (!entry.object()) return { line: '' };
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
      if (!entry.object()) {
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
      let notYetOk = true;
      const notYet = entry.get('notYet').optional((f) => {
        const parsed = f.checked((notYetList) =>
          notYetList.list((ny): Brief => {
            if (!ny.object()) return { text: '' };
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
          notYetOk = false;
          return [];
        }
        return parsed;
      });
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
      if (!entry.object()) return { line: '' };
      const line = entry.get('line').text();
      const when = entry.get('when').optional((f) => readConditions(f, known, true));
      return { line, ...(when !== undefined && { when }) };
    }),
  );

  const knowledge = file.get('knowledge').optional((list) => {
    const seen = new Set<string>();
    return list.list((entry): SheetKnowledge => {
      if (!entry.object()) return { id: '' as KnowledgeId, answers: [], fact: '', line: '' };
      const idField = entry.get('id');
      const knowledgeId = idField.id('knowledge', known.knowledge);
      if (typeof idField.value === 'string' && knowledgeId && !SHEET_ID.test(knowledgeId)) {
        idField.problem('must be letters, digits, - or _ (at most 64)');
      } else if (seen.has(knowledgeId)) {
        idField.problem('is used by another knowledge item of this sheet');
      }
      seen.add(knowledgeId);
      const answers = entry.get('answers').list((a): QuestionId | GoalId => {
        const answer = a.string();
        if (typeof a.value === 'string' && !known.question.has(answer) && !known.goal.has(answer)) {
          a.problem(`"${answer}" is not a known question or goal`);
        }
        return answer as QuestionId | GoalId;
      });
      const fact = entry.get('fact').text();
      const line = entry.get('line').text();
      const own = entry.get('own').optional((f) => f.boolean());
      return { id: knowledgeId, answers, fact, line, ...(own !== undefined && { own }) };
    });
  });

  const questions = file.get('questions').optional((list) => {
    const seen = new Set<string>();
    return list.list((entry): SheetQuestion => {
      if (!entry.object()) return { id: '' as QuestionId, text: '' };
      const idField = entry.get('id');
      const questionId = idField.id('question', known.question);
      if (seen.has(questionId)) idField.problem('is used by another question of this sheet');
      seen.add(questionId);
      return { id: questionId, text: entry.get('text').text() };
    });
  });

  if (character && (!triggersField.present || Array.isArray(triggersField.value))) {
    checkTriggersMatch(file, id, triggers ?? [], triggerWhenValid, triggerNotYetValid, character);
  }

  return {
    id: id as CharacterId,
    name,
    sheet,
    canned,
    ...(goal !== undefined && { goal }),
    ...(must_say !== undefined && { must_say }),
    ...(brief !== undefined && { brief }),
    ...(player_objective !== undefined && { player_objective }),
    ...(triggers !== undefined && { triggers }),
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

/** Structural equality for `notYet` lists, treating omitted `notYet` and `[]` as equal. */
function sameNotYet(a: readonly Brief[] | undefined, b: readonly Brief[] | undefined): boolean {
  const left = a ?? [];
  const right = b ?? [];
  return (
    left.length === right.length &&
    left.every((item, i) => item.text === right[i]!.text && sameConditions(item.when, right[i]!.when))
  );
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

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
