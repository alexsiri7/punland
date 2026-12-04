// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../src/content';
import { type Command, type GameEvent, type GameState, gameFacts, newGame, settled } from '../../src/domain';
import { allHold, apply } from '../../src/rules';

// Dialogue spec, "What is settled stays settled": the game tells the backend which of the
// characters' triggers are spent (fired, their goals reached another way, or their act over) and
// which are still pending, so a character never asks again for what the cat has already done.
// Every state below is from the real content, played without the AI.

const content = loadContent();
const activate = (hotspot: string): Command => ({ type: 'activate', hotspot });
const use = (item: string, hotspot: string): Command[] => [{ type: 'select', item }, activate(hotspot)];
const leave: Command = { type: 'leave' };
const useMap: Command = { type: 'useItem', item: 'map' };
const travel = (place: string): Command[] => [useMap, activate(place)];

/** Every state the game passes through, after each command and tick. */
const seen: GameState[] = [];

/** Applies each command, ticking after each until the player stands still and no wait is left. */
function play(state: GameState, commands: readonly Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  for (const command of commands) {
    let step = apply(content, state, command);
    events.push(...step.events);
    while (step.state.walk || step.state.cue) {
      step = apply(content, step.state, { type: 'tick', dtMs: 50 });
      events.push(...step.events);
    }
    state = step.state;
    seen.push(state);
  }
  return { state, events };
}

/**
 * Up to the crows met, asked and the guitar fixed, the Song Master's song carried: ready for the
 * three yeses (as in walkthrough.test.ts).
 */
function ready(order: 'guitar first' | 'both together'): GameState {
  const begun = play(newGame(content), [{ type: 'begin' }]).state;
  let { state } = play(begun, [
    activate('map-stand'),
    // Without the AI, the map handed to the cop sets off his trigger, which marks it.
    ...use('map', 'cop'),
    activate('road'),
    activate('pub'),
    activate('door'),
  ]);
  expect(state.room).toBe('pub');
  state = play(state, [activate('sheryl-caw'), leave, activate('second-crow'), leave, activate('third-crow'), leave]).state;
  // Each crow asks for its condition when shown the broken guitar.
  state = play(state, [...use('broken-guitar', 'sheryl-caw'), ...use('broken-guitar', 'second-crow'), ...use('broken-guitar', 'third-crow')]).state;
  expect(state.addedGoals).toEqual(expect.arrayContaining(['fix-guitar', 'own-song', 'lives-here']));

  // The bartender's first hint, by the broken guitar shown to her: the music shop.
  const shopHint = play(state, use('broken-guitar', 'bartender'));
  expect(shopHint.events).toContainEqual(expect.objectContaining({ type: 'triggerFired', character: 'bartender', trigger: 'shop-tip' }));
  state = shopHint.state;
  if (order === 'both together') {
    // Her second, by the broken guitar again: the Mayor.
    const mayorHint = play(state, use('broken-guitar', 'bartender'));
    expect(mayorHint.events).toContainEqual(expect.objectContaining({ type: 'triggerFired', character: 'bartender', trigger: 'mayor-tip' }));
    state = mayorHint.state;
  }

  // The High Street by the map: the music shop, its owner, its flyer, and the Song Master's lesson.
  state = play(state, [activate('door'), ...travel('high-street')]).state;
  expect(state.room).toBe('high-street');
  state = play(state, [activate('shop'), activate('shop-owner'), leave, activate('lesson-flyer')]).state;
  expect(state.inventory.carried).toContain('lesson-flyer');
  expect(state.flags['string-sold-out']).toBe(true);
  if (order === 'guitar first') {
    // The broken guitar left with the owner, for a repair ticket: he will mend it once there is a string.
    const left = play(state, use('broken-guitar', 'shop-owner'));
    expect(left.events).toContainEqual(expect.objectContaining({ type: 'triggerFired', character: 'shop-owner', trigger: 'took-guitar' }));
    expect(left.state.inventory.carried).not.toContain('broken-guitar');
    expect(left.state.inventory.carried).toContain('repair-ticket');
    expect(left.state.addedGoals).toContain('new-string');
    state = left.state;
  }
  state = play(state, [activate('door'), activate('intercom'), activate('flat-door')]).state;
  expect(state.room).toBe('high-street');
  expect(state.inventory.carried).toContain('master-song');

  if (order === 'guitar first') {
    // With the guitar at the shop, the bartender's hint about the Mayor comes by its repair ticket.
    state = play(state, [...travel('pub'), activate('door')]).state;
    const mayorHint = play(state, use('repair-ticket', 'bartender'));
    expect(mayorHint.events).toContainEqual(
      expect.objectContaining({ type: 'triggerFired', character: 'bartender', trigger: 'mayor-tip-ticket' }),
    );
    state = play(mayorHint.state, [activate('door')]).state;
  }
  expect(state.flags['mayor-lead']).toBe(true);

  // The Mayor's office by the map: talked to, she is convinced the cat is staying (her trigger,
  // by the broken guitar, or the repair ticket for it, shown to her without the AI) and gives
  // him a hair from her mane.
  state = play(state, [...travel('mayors-office'), activate('mayor'), leave]).state;
  expect(state.inventory.carried).not.toContain('mane-string');
  const shown = order === 'guitar first' ? 'repair-ticket' : 'broken-guitar';
  const mane = play(state, use(shown, 'mayor'));
  expect(mane.events).toContainEqual(
    expect.objectContaining({ type: 'triggerFired', character: 'mayor', trigger: order === 'guitar first' ? 'gave-mane-ticket' : 'gave-mane' }),
  );
  state = mane.state;
  expect(state.inventory.carried).toContain('mane-string');
  expect(state.goals).toContain('new-string');

  // Back to the music shop: the owner strings the guitar with her hair.
  state = play(state, [activate('door'), ...travel('high-street'), activate('shop')]).state;
  const mended = play(state, use('mane-string', 'shop-owner'));
  expect(mended.events).toContainEqual(expect.objectContaining({ type: 'triggerFired', character: 'shop-owner', trigger: 'mended-guitar' }));
  state = mended.state;
  expect(state.inventory.carried).toContain('guitar');
  expect(state.inventory.carried).not.toContain('broken-guitar');
  expect(state.inventory.carried).not.toContain('mane-string');
  expect(state.inventory.carried).not.toContain('repair-ticket');
  expect(state.goals).toEqual(expect.arrayContaining(['shop-mend', 'new-string', 'fix-guitar']));
  expect(state.addedGoals).toContain('working-guitar');

  state = play(state, [activate('door'), ...travel('pub'), activate('door')]).state;
  expect(state.room).toBe('pub');
  return state;
}

const key = (character: string, trigger: string) => `${character}/${trigger}`;

/** Through the three yeses, the first show and Acts 2 and 3, from either way of mending the guitar. */
function wholeGame(order: 'guitar first' | 'both together'): Record<string, GameState> {
  const at: Record<string, GameState> = {};
  let state = ready(order);
  at.before = state;
  state = play(state, use('guitar', 'sheryl-caw')).state;
  at.sheryl = state;
  state = play(state, use('master-song', 'second-crow')).state;
  at.edgar = state;
  state = play(state, use('guitar', 'third-crow')).state;
  at.russell = state;
  state = play(state, [{ type: 'enterWorld', world: 'dream' }]).state;
  const picks = (state.composing?.candidates ?? []).slice(0, 4).map((id) => activate(`memory:${id}`));
  state = play(state, [...picks, { type: 'songComposed', lines: null }, { type: 'enterWorld', world: 'street' }]).state;
  state = play(state, [activate('door'), ...use('own-song', 'stage')]).state;
  at.act2 = state;
  state = play(state, [activate('stairs'), activate('door'), ...use('guitar', 'bartender')]).state;
  at.act3 = state;
  state = play(state, use('guitar', 'bartender')).state;
  at.act4 = state;
  return at;
}

const game = wholeGame('both together');
wholeGame('guitar first');

describe("a character's spent triggers", () => {
  it('spends Sheryl Caw\'s yes when the guitar used on her reaches its goal, though her trigger never fired', () => {
    const before = settled(content, game.before!);
    expect(before.pending).toContain(key('sheryl-caw', 'saw-working-guitar'));
    expect(before.spent).not.toContain(key('sheryl-caw', 'saw-working-guitar'));

    const after = settled(content, game.sheryl!);
    expect(game.sheryl!.fired).not.toContain(key('sheryl-caw', 'saw-working-guitar'));
    expect(after.spent).toEqual(
      expect.arrayContaining([key('sheryl-caw', 'saw-working-guitar'), key('sheryl-caw', 'saw-working-guitar-after-edgar')]),
    );
    expect(after.pending.filter((k) => k.startsWith('sheryl-caw/'))).toEqual([]);
  });

  it('keeps them spent in later acts, whose goals start empty', () => {
    expect(game.act2!.act).toBe('2');
    expect(game.act2!.goals).toEqual([]);
    const { spent, pending } = settled(content, game.act2!);
    for (const trigger of ['sheryl-caw/saw-working-guitar', 'second-crow/heard-own-song', 'third-crow/saw-mayors-hair', 'mayor/gave-mane-ticket']) {
      expect(spent).toContain(trigger);
    }
    expect(pending).toEqual(expect.arrayContaining(['bartender/full-set']));
    expect(pending.filter((k) => !k.startsWith('bartender/'))).toEqual([]);
  });

  it('goes to the backend with every turn', () => {
    const facts = gameFacts(content, game.act2!);
    expect(facts.spent).toEqual(settled(content, game.act2!).spent);
    expect(facts.pending).toEqual(settled(content, game.act2!).pending);
  });
});

/**
 * Whether none of a character's triggers is left for the cat: each spent, or neither able to fire
 * now nor reaching a goal still to reach (the backend's objective_done).
 */
function objectiveDone(character: string, state: GameState): boolean {
  const triggers = content.characters[character]?.triggers ?? [];
  const { spent, pending } = settled(content, state);
  return (
    triggers.length > 0 &&
    triggers.every((t) => {
      const k = key(character, t.id);
      return spent.includes(k) || (!pending.includes(k) && !allHold(content, state, t.when));
    })
  );
}

// The lint: an improvised character whose triggers can all be spent needs a brief for after them,
// and none of the briefs it had while it still wanted something from the cat may hold then.
describe('improvised characters after their objective', () => {
  const improv = Object.entries(content.characters).filter(([, c]) => (c.triggers ?? []).length > 0);
  const briefsAt = (character: string, state: GameState) =>
    (content.characters[character]!.briefs ?? []).filter((b) => (b.when ?? []).length > 0 && allHold(content, state, b.when));

  for (const [id] of improv) {
    it(`${id} has a brief for every state after its objective, and none of its asks`, () => {
      const asking = new Set(seen.filter((s) => !objectiveDone(id, s)).flatMap((s) => briefsAt(id, s)));
      const done = seen.filter((s) => objectiveDone(id, s));
      for (const state of done) {
        const briefs = briefsAt(id, state);
        expect(briefs.length, `${id} has no brief in act ${state.act}, room ${state.room}`).toBeGreaterThan(0);
        for (const brief of briefs) expect(asking.has(brief), `${id} still asks in act ${state.act}: ${brief.text}`).toBe(false);
      }
    });
  }

  it('reaches each crow\'s objective, and Sheryl Caw\'s from her yes', () => {
    expect(objectiveDone('sheryl-caw', game.before!)).toBe(false);
    expect(objectiveDone('sheryl-caw', game.sheryl!)).toBe(true);
    for (const crow of ['sheryl-caw', 'second-crow', 'third-crow']) {
      expect(objectiveDone(crow, game.act2!)).toBe(true);
      expect(objectiveDone(crow, game.act3!)).toBe(true);
    }
  });
});
