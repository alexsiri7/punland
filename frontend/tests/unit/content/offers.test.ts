// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type GameState, newGame } from '../../../src/domain';
import { apply, offers } from '../../../src/rules';
import { chooseNext, commandOf } from '../support/chat';
import { ACT1_REPLIES } from './act1Replies';
import { having, linesOf, triggerIn } from './files';

// Dialogue spec, "Never silent while a character holds what you need": when the AI can't answer,
// the conversation offers what the character still holds for the player, the same as without a
// conversation: showing it an item it reacts to, or asking for an item one of its triggers gives.
// And "Milk at the bar": the bartender pours the cat a Milktini, which he can drink.

const content = loadContent();
/** What the player reads on the offers: a character's question for a trigger, an open question, an item's name. */
const ask = (character: string, trigger: string) => triggerIn(content, character, trigger).ask;
const question = (id: string) => content.questions.find((q) => q.id === id)!.text;
const itemName = (id: string) => content.items[id]!.name;

/** `state` with its cutscene's lines played out. */
function settle(state: GameState): GameState {
  let at = state;
  for (let i = 0; i < 50 && at.cue; i++) at = apply(content, at, { type: 'tick', dtMs: 10_000 }).state;
  return at;
}

/** Talking to `character` in `room`, carrying `carried`, with `flags`. */
function talking(character: string, room: string, carried: string[], change: Partial<GameState> = {}): GameState {
  const game = newGame(content);
  return {
    ...game,
    room,
    act: '1',
    talking: character,
    inventory: { ...game.inventory, carried, pickedUp: carried },
    ...change,
  };
}

describe('what a character still holds for the player without the AI', () => {
  it('offers milk at the bar, and the broken guitar and the question it answers once the bartender has a tip for it', () => {
    const before = talking('bartender', 'pub', ['broken-guitar']);
    expect(offers(content, before, 'bartender')).toEqual([
      { kind: 'say', trigger: 'offered-job', text: ask('bartender', 'offered-job') },
      { kind: 'say', trigger: 'serve-milk', text: ask('bartender', 'serve-milk') },
    ]);
    const met = {
      ...before,
      flags: { 'talked-sheryl-caw': true },
      addedGoals: [...before.addedGoals, 'become-star', 'play-crows', 'convince-sheryl', 'fix-guitar'],
    };
    expect(offers(content, met, 'bartender')).toEqual([
      { kind: 'show', item: 'broken-guitar', name: itemName('broken-guitar') },
      { kind: 'say', trigger: 'offered-job', text: ask('bartender', 'offered-job') },
      { kind: 'say', trigger: 'serve-milk', text: ask('bartender', 'serve-milk') },
      // The player's open question, which she can answer (docs/CONVERSATIONS.md, "Asking around").
      { kind: 'say', trigger: 'answer-shop-strings', text: question('where-string') },
    ]);
  });

  it("offers a working guitar to Sheryl Caw through her hotspot's own use of it", () => {
    const state = talking('sheryl-caw', 'pub', ['guitar']);
    expect(offers(content, state, 'sheryl-caw')).toEqual([
      { kind: 'show', item: 'guitar', name: itemName('guitar') },
      { kind: 'say', trigger: 'explained-rules', text: ask('sheryl-caw', 'explained-rules') },
    ]);
    const { state: after, events } = apply(content, state, { type: 'offer', character: 'sheryl-caw', item: 'guitar' });
    expect(after.talking).toBeUndefined();
    expect(after.goals).toContain('working-guitar');
    expect(events).toContainEqual({ type: 'used', item: 'guitar', hotspot: 'sheryl-caw' });
  });

  it("offers the map to the beetroot cop, who marks it, and nothing he doesn't react to", () => {
    const state = talking('cop', 'coach-station', ['map', 'broken-guitar']);
    expect(offers(content, state, 'cop')).toEqual([
      { kind: 'show', item: 'map', name: itemName('map') },
      // The player's open question, which the cop answers by marking the map (docs/CONVERSATIONS.md).
      { kind: 'say', trigger: 'answer-crows-pub', text: question('where-musicians') },
    ]);
    let after = settle(apply(content, state, { type: 'offer', character: 'cop', item: 'map' }).state);
    // He draws the three crows as they talk it over, in his written chat.
    for (const next of ACT1_REPLIES.mapMarked) after = settle(apply(content, after, commandOf(chooseNext(content, next), after)).state);
    expect(after.flags['crows-marked']).toBe(true);
    // Marked, the map only opens his chat again: no question is left to ask him.
    expect(offers(content, { ...after, talking: 'cop' }, 'cop').filter((o) => o.kind !== 'show')).toEqual([]);
  });

  it('refuses an offer that is not one, or to a character the player is not talking to', () => {
    const state = talking('bartender', 'pub', ['broken-guitar']);
    expect(apply(content, state, { type: 'offer', character: 'bartender', item: 'broken-guitar' }).state).toBe(state);
    expect(apply(content, state, { type: 'offer', character: 'cop', trigger: 'serve-milk' }).state).toBe(state);
    expect(apply(content, state, { type: 'offer', character: 'bartender', trigger: 'answer-shop-strings' }).state).toBe(state);
  });
});

describe('milk at the bar', () => {
  it('pours one Milktini, with her line, ending the conversation', () => {
    const state = talking('bartender', 'pub', []);
    const { state: after, events } = apply(content, state, { type: 'offer', character: 'bartender', trigger: 'serve-milk' });
    expect(after.talking).toBeUndefined();
    expect(after.inventory.carried).toEqual(['glass-of-milk']);
    expect(after.flags['milk-served']).toBe(true);
    expect(after.fired).toEqual(['bartender/serve-milk']);
    expect(events).toContainEqual(expect.objectContaining({ type: 'said', by: 'bartender', line: triggerIn(content, 'bartender', 'serve-milk').line }));
  });

  it('pours it when the AI sets her trigger off, once a game', () => {
    const state = talking('bartender', 'pub', []);
    const once = apply(content, state, { type: 'trigger', character: 'bartender', trigger: 'serve-milk' }).state;
    expect(once.inventory.carried).toEqual(['glass-of-milk']);
    expect(once.talking).toBe('bartender');
    // A repeat order: she has poured one, so it is not offered or poured again.
    expect(offers(content, once, 'bartender').filter((o) => o.kind === 'ask')).toEqual([]);
    expect(apply(content, once, { type: 'trigger', character: 'bartender', trigger: 'serve-milk' }).state).toBe(once);
  });

  it('is drunk on using it: gone, with a remark on the drink', () => {
    const poured = apply(content, talking('bartender', 'pub', []), { type: 'offer', character: 'bartender', trigger: 'serve-milk' }).state;
    const settled = settle(poured);
    const { state, events } = apply(content, settled, { type: 'useItem', item: 'glass-of-milk' });
    expect(state.inventory.carried).toEqual([]);
    expect(state.flags['drank-milk']).toBe(true);
    expect(events).toContainEqual(expect.objectContaining({ type: 'said', by: 'player', line: linesOf(having(content.items['glass-of-milk']!.onUse, { set: 'drank-milk' }))[0] }));
  });
});
