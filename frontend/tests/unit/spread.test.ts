// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent, validateContent } from '../../src/content';
import { type Content, type GameEvent, type GameState, gameFacts, type Knowledge, newGame, spreadOf } from '../../src/domain';
import { apply, canGive, type Command, offers, openQuestions, referrals, referredTo, toldKnowledge, whereIs } from '../../src/rules';
import { files } from './fixtures/content';

// Knowledge spread around town (schema 1.58, docs/CONVERSATIONS.md "Knowledge spread around town"):
// each game picks a few of a knowledge item's `among` who know it, and a few of the rest who know
// who does and send the player to them.

const SPREAD = {
  questions: [{ id: 'where-mayor', text: 'Where do I find the Mayor?', opensWhen: [{ flag: 'mayor-lead' }] }],
  knowledge: [
    {
      id: 'mayor-office',
      answers: ['where-mayor'],
      fact: "The Mayor's office is off the High Street.",
      line: "Her office? Off the High Street. I'll mark your map.",
      effects: [{ set: 'office-marked', to: true }],
      spread: { among: ['bartender', 'busker'], holders: 1, pointers: 1, refer: 'No idea, love. Ask {name}, in {where}.' },
    },
  ],
};

function given(knowledge: object = SPREAD): Content {
  const copy = structuredClone(files);
  copy['content/knowledge.json'] = knowledge;
  copy['content/rooms/pub.json'].place = { verb: 'In', name: 'The pub' };
  return loadContent(copy);
}

function problems(knowledge: object): string[] {
  const copy = structuredClone(files);
  copy['content/knowledge.json'] = knowledge;
  return validateContent(copy).map((p) => `${p.field}: ${p.message}`);
}

function play(c: Content, state: GameState, commands: readonly Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  for (const command of commands) {
    let step = apply(c, state, command);
    events.push(...step.events);
    while (step.state.walk || step.state.cue) {
      step = apply(c, step.state, { type: 'tick', dtMs: 50 });
      events.push(...step.events);
    }
    state = step.state;
  }
  return { state, events };
}

const item = (c: Content): Knowledge => c.knowledge['mayor-office']!;
/** A game in the pub, the Mayor asked about, whose seed made `holder` the one who knows. */
function townWhere(c: Content, holder: string): GameState {
  for (let seed = 1; seed < 100; seed++) {
    if (spreadOf(item(c), seed).holders[0] === holder) {
      return { ...newGame(c, seed), room: 'pub', at: { x: 700, y: 550 }, flags: { 'mayor-lead': true } };
    }
  }
  throw new Error('no seed');
}
const talk = (c: Content, state: GameState, who: string) => play(c, state, [{ type: 'activate', hotspot: who }]).state;
const lines = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'said' ? [`${e.by}: ${e.line}`] : []));

describe('knowledge spread around town', () => {
  it('picks the same holders and pointers for the same seed, from among, none twice', () => {
    const c = given({
      ...SPREAD,
      knowledge: [{ ...SPREAD.knowledge[0], spread: { among: ['bartender', 'busker'], holders: 1, pointers: 1 } }],
    });
    const k = item(c);
    const seen = new Set<string>();
    for (let seed = 1; seed <= 40; seed++) {
      const now = spreadOf(k, seed);
      expect(spreadOf(k, seed)).toEqual(now);
      expect(now.holders).toHaveLength(1);
      const [pointer, holder] = Object.entries(now.pointers)[0]!;
      expect(holder).toBe(now.holders[0]);
      expect(pointer).not.toBe(holder);
      seen.add(now.holders[0]!);
    }
    // Over many games, either of them may be the one who knows.
    expect([...seen].sort()).toEqual(['bartender', 'busker']);
  });

  it('gives a new game a seed, so a save keeps the same town', () => {
    const c = given();
    expect(newGame(c).weekSeed).toBeGreaterThan(0);
    expect(newGame(c, 7).weekSeed).toBe(7);
  });

  it("lets this game's holder give it, closing the question and running its effects", () => {
    const c = given();
    const state = talk(c, townWhere(c, 'bartender'), 'bartender');
    expect(canGive(c, 'bartender', item(c), state.act, state)).toBe(true);
    expect(canGive(c, 'busker', item(c), state.act, state)).toBe(false);
    // Without a game, nobody but the characters with it in their knows can give it.
    expect(canGive(c, 'bartender', item(c))).toBe(false);
    expect(offers(c, state, 'bartender')).toContainEqual({ kind: 'say', trigger: 'answer-mayor-office', text: 'Where do I find the Mayor?' });
    const asked = play(c, state, [{ type: 'offer', character: 'bartender', trigger: 'answer-mayor-office' }]);
    expect(asked.state.known).toEqual(['mayor-office']);
    expect(asked.state.flags['office-marked']).toBe(true);
    expect(openQuestions(c, asked.state)).toEqual([]);
  });

  it('has a pointer send the player to the holder, by name and where to find them, without closing the question', () => {
    const c = given();
    const state = talk(c, townWhere(c, 'busker'), 'bartender');
    expect(referrals(c, state, 'bartender').map((t) => t.id)).toEqual(['refer-mayor-office']);
    expect(referrals(c, state, 'busker')).toEqual([]);
    expect(offers(c, state, 'bartender')).toContainEqual({ kind: 'say', trigger: 'refer-mayor-office', text: 'Where do I find the Mayor?' });
    expect(offers(c, state, 'bartender')).not.toContainEqual(expect.objectContaining({ trigger: 'answer-mayor-office' }));
    expect(whereIs(c, state, 'busker')).toBe('the pub');
    const asked = play(c, state, [{ type: 'offer', character: 'bartender', trigger: 'refer-mayor-office' }]);
    expect(lines(asked.events)).toContain('bartender: No idea, love. Ask Busker, in the pub.');
    expect(asked.state.known ?? []).toEqual([]);
    expect(openQuestions(c, asked.state).map((q) => q.id)).toEqual(['where-mayor']);
    // Once only, and the goals panel remembers who to try.
    expect(offers(c, asked.state, 'bartender')).not.toContainEqual(expect.objectContaining({ trigger: 'refer-mayor-office' }));
    expect(referredTo(c, asked.state, 'where-mayor')).toEqual(['Busker']);
    // Once the answer is known, nobody points anywhere.
    const known = { ...asked.state, known: ['mayor-office' as never] };
    expect(referredTo(c, known, 'where-mayor')).toEqual([]);
    expect(referrals(c, known, 'bartender')).toEqual([]);
  });

  it('says the default line without a refer of its own, and nothing while the question is closed', () => {
    const c = given({
      ...SPREAD,
      knowledge: [{ ...SPREAD.knowledge[0], spread: { among: ['bartender', 'busker'], holders: 1, pointers: 1 } }],
    });
    const state = townWhere(c, 'busker');
    expect(referrals(c, state, 'bartender')[0]!.line).toBe("Couldn't tell you myself. But Busker might know. Try the pub.");
    expect(referrals(c, { ...state, flags: {} }, 'bartender')).toEqual([]);
  });

  it('tells the backend what the character talked to holds or points to', () => {
    const c = given();
    const state = townWhere(c, 'busker');
    expect(gameFacts(c, state, [], [], { character: 'busker' })).toMatchObject({ holds: ['mayor-office'] });
    expect(gameFacts(c, state, [], [], { character: 'bartender' })).toMatchObject({ refers: [{ knowledge: 'mayor-office', to: 'busker' }] });
    expect(gameFacts(c, state)).not.toHaveProperty('holds');
  });

  it('still tells a non-holder in spread.among that the cat already knows the item', () => {
    const c = given();
    const state = { ...townWhere(c, 'busker'), known: ['mayor-office' as never] };
    expect(canGive(c, 'bartender', item(c), state.act, state)).toBe(false);
    expect(toldKnowledge(c, state, 'bartender')).toEqual(['mayor-office']);
    expect(toldKnowledge(c, state, 'busker')).toEqual(['mayor-office']);
    expect(toldKnowledge(c, state, 'outsider')).toEqual([]);
  });

  it('refuses a spread that is common, counts out of range, a refer without {name}, or a stranger', () => {
    const k = SPREAD.knowledge[0]!;
    const withSpread = (spread: object, extra: object = {}) => ({ ...SPREAD, knowledge: [{ ...k, ...extra, spread }] });
    expect(problems(SPREAD)).toEqual([]);
    expect(problems(withSpread(k.spread, { common: true })).join('\n')).toMatch(/goes only with knowledge that is not common/);
    expect(problems(withSpread({ among: ['bartender', 'busker'], holders: 3 })).join('\n')).toMatch(/holders: must be a whole number from 1 to 2/);
    expect(problems(withSpread({ among: ['bartender', 'busker'], holders: 1, pointers: 2 })).join('\n')).toMatch(/pointers: must be a whole number from 0 to 1/);
    expect(problems(withSpread({ among: ['bartender'], holders: 1, refer: 'Ask around.' })).join('\n')).toMatch(/must name the character who knows as \{name\}/);
    expect(problems(withSpread({ among: ['nobody'], holders: 1 })).join('\n')).toMatch(/"nobody" is not a known character/);
    expect(problems(withSpread({ among: ['busker', 'busker'], holders: 1 })).join('\n')).toMatch(/lists "busker" twice/);
  });
});
