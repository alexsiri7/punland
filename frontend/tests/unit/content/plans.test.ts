// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { type Game, withBackendSheets } from '../../../src/app/games';
import { buildLabFacts } from '../../../src/app/aiLab';
import { loadContent } from '../../../src/content';
import { type Condition, newGame, partId, type PromptPlan } from '../../../src/domain';
import { type Facts, planFrom, storyFrom } from '../support/plan-facts';

// What applies of the story's sheets as the story goes on: what the backend tells its characters
// is only ever what a plan names (backend/tests has the telling).

const story = storyFrom('src/content');
const plan = (character: string, facts: Facts) => planFrom(story, character, facts);

type Section = 'brief' | 'goals' | 'mustNotReveal' | 'must_say';
const FIELD = { brief: 'briefs', goals: 'goals', mustNotReveal: 'must_not_reveal', must_say: 'must_say' } as const;

/** The lines of a sheet's section that wait on `condition`, among other things. */
function waitingOn(character: string, section: Section, condition: Condition) {
  const entries = (story.sheets[character]![section] ?? []) as { when?: Condition[]; unless_carrying?: string }[];
  const waiting = entries.filter(({ when }) => when?.some((each) => JSON.stringify(each) === JSON.stringify(condition)));
  expect(waiting, `${character}'s ${section} on ${JSON.stringify(condition)}`).not.toEqual([]);
  return waiting.map(({ when, unless_carrying }) =>
    partId([...when!, ...(unless_carrying ? [{ not: { has: unless_carrying } } as Condition] : [])]),
  );
}

function told(facts: PromptPlan, section: Section, ids: string[]): number {
  return ids.filter((id) => facts[FIELD[section]].includes(id)).length;
}

describe('what applies as the story goes on', () => {
  it("has the bartender guard her name until Act 4", () => {
    const guard = (story.sheets.bartender!.mustNotReveal ?? []).filter(({ text }) => /your name/i.test(text)).map(({ when }) => partId(when ?? []));
    expect(guard).toHaveLength(1);
    for (const act of ['1', '2', '3']) expect(plan('bartender', { act: act as never }).must_not_reveal, `act ${act}`).toContain(guard[0]);
    expect(plan('bartender', { act: '4' as never }).must_not_reveal).not.toContain(guard[0]);
  });

  it('has no line about an earlier act left in Act 4', () => {
    const act4: Facts = { act: '4' as never, goals: ['clear-name', 'play-prime-slot'] as never, flags: { 'first-show-played': true, 'drank-milk': true } };
    for (const [character, section, condition] of [
      ['starchy', 'brief', { goal: 'clear-name' }],
      ['husk', 'brief', { goal: 'play-prime-slot' }],
      ['shop-owner', 'goals', { not: { flag: 'jimi-guitar-redeemed' } }],
      ['bartender', 'brief', { flag: 'drank-milk' }],
    ] as [string, Section, Condition][]) {
      expect(told(plan(character, act4), section, waitingOn(character, section, condition)), character).toBe(0);
    }
  });

  it('has the cop send a cat without a map for one, once he knows of The Three Crows', () => {
    // Requirement: Act 1 conversations. Fresh off the coach, he hears the name first.
    const map = waitingOn('cop', 'must_say', { known: 'crows-named' } as Condition);
    const fresh = waitingOn('cop', 'brief', { not: { known: 'crows-named' } } as Condition);
    const at = (facts: Facts) => plan('cop', { act: 'star' as never, carrying: ['broken-guitar'], ...facts });
    expect([told(at({}), 'must_say', map), told(at({}), 'brief', fresh)]).toEqual([0, fresh.length]);
    const named = { known: ['crows-named'] };
    expect([told(at(named), 'must_say', map), told(at(named), 'brief', fresh)]).toEqual([1, 0]);
    expect(told(at({ ...named, carrying: ['broken-guitar', 'map'] }), 'must_say', map)).toBe(0);
  });

  it('has the bartender know a repeat order', () => {
    const holding = waitingOn('bartender', 'brief', { has: 'glass-of-milk' } as Condition);
    const drunk = waitingOn('bartender', 'brief', { flag: 'drank-milk' });
    const served = plan('bartender', { act: '1' as never, flags: { 'milk-served': true }, carrying: ['glass-of-milk'] });
    expect([told(served, 'brief', holding), told(served, 'brief', drunk)]).toEqual([holding.length, 0]);
    const after = plan('bartender', { act: '1' as never, flags: { 'milk-served': true, 'drank-milk': true } });
    expect([told(after, 'brief', holding), told(after, 'brief', drunk)]).toEqual([0, drunk.length]);
  });

  it('has her offer milk until she has poured it', () => {
    expect(plan('bartender', { act: '1' as never }).triggers).toContain('serve-milk');
    expect(plan('bartender', { act: '1' as never, flags: { 'milk-served': true } }).triggers).not.toContain('serve-milk');
  });

  it.each([
    // The guitar not left yet: he may take it in.
    [['broken-guitar', 'map'], {}, ['took-guitar']],
    // Left with him: he may hand it back; nothing to string it with yet.
    [['map', 'repair-ticket'], { 'guitar-at-shop': true }, ['gave-guitar-back']],
    // Left with him, and the Mayor's hair brought: he strings it.
    [['map', 'repair-ticket', 'mane-string'], { 'guitar-at-shop': true }, ['strung-guitar']],
    // Brought together: he strings it there and then, without keeping the guitar first.
    [['broken-guitar', 'map', 'mane-string'], {}, ['strung-guitar']],
    // Had back unstrung, then brought with the hair.
    [['broken-guitar', 'map', 'mane-string'], { 'guitar-at-shop': 'back' }, ['strung-guitar']],
    // Strung, and Gordon's twenty brought: he hands it over mended.
    [['map', 'repair-ticket', 'ingredient-money'], { 'guitar-at-shop': true, 'guitar-strung': true }, ['mended-guitar']],
    // Mended: nothing left to do.
    [['guitar', 'map'], { 'guitar-at-shop': false }, []],
  ] as [string[], NonNullable<Facts['flags']>, string[]][])('has the shop owner mend the guitar in either order: %j %j', (carrying, flags, triggers) => {
    // The 20 the chef gave for the ingredients pays for the repair.
    expect(plan('shop-owner', { act: '1' as never, carrying, flags, stats: { money: 20 } }).triggers).toEqual(triggers);
  });

  it('has the Mayor ask for a flat key, and approve of him once for it', () => {
    const mayor = (carrying: string[], flags = {}) => plan('mayor', { act: '1' as never, carrying, flags }).triggers;
    expect(mayor(['broken-guitar', 'map'])).toEqual(['asked-for-key']);
    expect(mayor(['map', 'gutter-lane-key'])).toEqual(['gave-mane']);
    expect(mayor(['map', 'gutter-lane-key', 'mayors-approval'], { 'mane-given': true })).toEqual([]);
  });
});

describe('a draft of Tune Story', () => {
  // The link carries no sheets, and the backend tells a draft's characters from its own.
  const { sheets: _, ...draft } = loadContent();
  const game = (id: string) => ({ id, name: 'Draft', content: { ...draft, says: [] }, registry: {}, warnings: [] }) as unknown as Game;

  it('says what applies of the sheets and world lines the backend has', () => {
    const { content } = withBackendSheets(game('tune-story'));
    const facts = buildLabFacts(content, { ...newGame(content), act: '1' as never }, 'bartender');
    expect(facts.plan?.must_not_reveal).not.toEqual([]);
    expect(content.says).toEqual(loadContent().says);
  });

  it('is the only draft given them', () => {
    const other = game('lighthouse');
    expect(withBackendSheets(other)).toBe(other);
  });
});
