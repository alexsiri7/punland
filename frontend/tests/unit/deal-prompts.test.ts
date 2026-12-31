// @vitest-environment node
import { expect, it } from 'vitest';
import { buildLabFacts } from '../../src/app/aiLab';
import { readContent } from '../../src/content';
import { type CharacterId, type Content, type GameState, newGame } from '../../src/domain';
import { apply } from '../../src/rules';
import doorman from '../fixtures/prompt/doorman.json';
import { files } from './fixtures/content';

// Dialogue spec, "Deals": each state of a character's deals, as a turn sends it. The backend tells
// the doorman from these in backend/tests/prompt_snapshots.py. After a change here:
// `npx vitest run tests/unit/deal-prompts.test.ts -u`, then
// `python tests/prompt_snapshots.py` in backend/, and review both diffs.

function doormanContent(): Content {
  const story = structuredClone(files);
  story['content/characters.json'].characters.push(doorman.character);
  story['characters/doorman.json'] = doorman.sheet;
  const { content, issues } = readContent(story);
  expect(issues).toEqual([]);
  return content!;
}

const content = doormanContent();

const start: GameState = { ...newGame(content), talking: 'doorman' as CharacterId };

type Step = (state: GameState) => GameState;
const flag =
  (name: string): Step =>
  (state) => ({ ...state, flags: { ...state.flags, [name]: true } });
const fame =
  (value: number): Step =>
  (state) => ({ ...state, stats: { ...state.stats, fame: value } });
const flyer: Step = (state) => ({ ...state, inventory: { ...state.inventory, carried: [...state.inventory.carried, 'flyer' as never] } });
const fire =
  (trigger: string): Step =>
  (state) => {
    const after = apply(content, state, { type: 'trigger', character: 'doorman', trigger }).state;
    expect(after, trigger).not.toBe(state);
    return after;
  };
const nextAct: Step = (state) => ({ ...state, act: 'two' as GameState['act'] });

const met = [flag('introduced')];
const stated = [...met, fire('reveal:audition')];

const STATES: Record<string, { when: string; reply: string; steps: Step[]; deals: Record<string, unknown>[] }> = {
  hidden: {
    when: 'He has not been introduced: neither deal is on.',
    reply: 'Can I come in?',
    steps: [],
    deals: [
      { id: 'audition', state: 'hidden' },
      { id: 'guest-list', state: 'hidden' },
    ],
  },
  unrevealed: {
    when: 'The doorman has not said what he wants.',
    reply: 'Can I play here?',
    steps: met,
    deals: [
      { id: 'audition', state: 'unrevealed' },
      { id: 'guest-list', state: 'hidden' },
    ],
  },
  'stated-not-yet': {
    when: 'He has said what he wants, and has a reason to refuse.',
    reply: 'Can I play now?',
    steps: [...stated, flag('busked'), fame(2)],
    deals: [
      { id: 'audition', state: 'stated' },
      { id: 'guest-list', state: 'hidden' },
    ],
  },
  stated: {
    when: 'He has said what he wants, and none of his reasons to refuse holds.',
    reply: 'Can I play now?',
    steps: [...stated, flag('busked'), fame(7)],
    deals: [
      { id: 'audition', state: 'stated' },
      { id: 'guest-list', state: 'hidden' },
    ],
  },
  ready: {
    when: 'The cat has the name he asked for: the model judges the talk.',
    reply: 'Everybody on the street knows me.',
    steps: [...stated, flag('busked'), fame(10)],
    deals: [
      { id: 'audition', state: 'ready', can_give: true },
      { id: 'guest-list', state: 'hidden' },
    ],
  },
  'ready-to-show': {
    when: 'The house is full, and the cat carries the flyer he asks to see.',
    reply: 'My name is on a flyer.',
    steps: [flag('sold-out'), flyer],
    deals: [
      { id: 'audition', state: 'hidden' },
      { id: 'guest-list', state: 'ready' },
    ],
  },
  done: {
    when: 'He has put the cat on the bill.',
    reply: 'Hello again.',
    steps: [...stated, flag('busked'), fame(10), fire('give:audition')],
    deals: [
      { id: 'audition', state: 'done' },
      { id: 'guest-list', state: 'hidden' },
    ],
  },
  lapsed: {
    when: 'The act of the deal ended before he agreed.',
    reply: 'Hello again.',
    steps: [...stated, nextAct],
    deals: [
      { id: 'audition', state: 'done', lapsed: true },
      { id: 'guest-list', state: 'hidden' },
    ],
  },
};

it.each(Object.entries(STATES))('the doorman, %s', async (name, { when, reply, steps, deals }) => {
  const facts = buildLabFacts(content, steps.reduce((state, step) => step(state), start), 'doorman');
  expect(facts.deals?.doorman).toEqual(deals);
  await expect(`${JSON.stringify({ when, reply, facts }, null, 2)}\n`).toMatchFileSnapshot(
    `../../../backend/tests/snapshots/deal-fixture/${name}.json`,
  );
});
