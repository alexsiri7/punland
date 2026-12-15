// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../src/content';
import { type GameState, newGame } from '../../src/domain';
import { apply, offers } from '../../src/rules';

// Dialogue spec, "Never silent while a character holds what you need": when the AI can't answer,
// the conversation offers what the character still holds for the player, the same as without a
// conversation: showing it an item it reacts to, or asking for an item one of its triggers gives.
// And "Milk at the bar": the bartender pours the cat one glass of milk, which he can drink.

const content = loadContent();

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
      { kind: 'ask', trigger: 'serve-milk', item: 'glass-of-milk', name: 'Glass of milk' },
      { kind: 'say', trigger: 'offered-job', text: 'Is there any work going here?' },
    ]);
    const met = {
      ...before,
      flags: { 'talked-sheryl-caw': true },
      addedGoals: [...before.addedGoals, 'become-star', 'play-crows', 'convince-sheryl', 'fix-guitar'],
    };
    expect(offers(content, met, 'bartender')).toEqual([
      { kind: 'show', item: 'broken-guitar', name: 'Broken guitar' },
      { kind: 'ask', trigger: 'serve-milk', item: 'glass-of-milk', name: 'Glass of milk' },
      { kind: 'say', trigger: 'offered-job', text: 'Is there any work going here?' },
      // The player's open question, which she can answer (docs/CONVERSATIONS.md, "Asking around").
      { kind: 'say', trigger: 'answer-shop-strings', text: 'Ask: Where do I get a string for my guitar?' },
    ]);
  });

  it("offers a working guitar to Sheryl Caw through her hotspot's own use of it", () => {
    const state = talking('sheryl-caw', 'pub', ['guitar']);
    expect(offers(content, state, 'sheryl-caw')).toEqual([
      { kind: 'show', item: 'guitar', name: 'Guitar' },
      { kind: 'say', trigger: 'explained-rules', text: 'How do I get a slot to play here?' },
    ]);
    const { state: after, events } = apply(content, state, { type: 'offer', character: 'sheryl-caw', item: 'guitar' });
    expect(after.talking).toBeUndefined();
    expect(after.goals).toContain('working-guitar');
    expect(events).toContainEqual({ type: 'used', item: 'guitar', hotspot: 'sheryl-caw' });
  });

  it("offers the map to the beetroot cop, who marks it, and nothing he doesn't react to", () => {
    const state = talking('cop', 'coach-station', ['map', 'broken-guitar']);
    expect(offers(content, state, 'cop')).toEqual([
      { kind: 'show', item: 'map', name: 'Map' },
      // The player's open question, which the cop answers by marking the map (docs/CONVERSATIONS.md).
      { kind: 'say', trigger: 'answer-crows-pub', text: 'Ask: Can you show me on my map where the musicians play?' },
    ]);
    const after = settle(apply(content, state, { type: 'offer', character: 'cop', item: 'map' }).state);
    expect(after.flags['crows-marked']).toBe(true);
    expect(after.fired).toContain('cop/answer-crows-pub');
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
  it('pours one glass of milk, with her line, ending the conversation', () => {
    const state = talking('bartender', 'pub', []);
    const { state: after, events } = apply(content, state, { type: 'offer', character: 'bartender', trigger: 'serve-milk' });
    expect(after.talking).toBeUndefined();
    expect(after.inventory.carried).toEqual(['glass-of-milk']);
    expect(after.flags['milk-served']).toBe(true);
    expect(after.fired).toEqual(['bartender/serve-milk']);
    expect(events).toContainEqual(expect.objectContaining({ type: 'said', by: 'bartender', line: expect.stringContaining('One milk') }));
  });

  it('pours it when the AI sets her trigger off, once a game', () => {
    const state = talking('bartender', 'pub', []);
    const once = apply(content, state, { type: 'trigger', character: 'bartender', trigger: 'serve-milk' }).state;
    expect(once.inventory.carried).toEqual(['glass-of-milk']);
    expect(once.talking).toBe('bartender');
    // A repeat order: she has poured one, so milk is not offered or poured again.
    expect(offers(content, once, 'bartender').filter((o) => o.kind === 'ask')).toEqual([]);
    expect(apply(content, once, { type: 'trigger', character: 'bartender', trigger: 'serve-milk' }).state).toBe(once);
  });

  it('is drunk on using it: gone, with a milk moustache', () => {
    const poured = apply(content, talking('bartender', 'pub', []), { type: 'offer', character: 'bartender', trigger: 'serve-milk' }).state;
    const settled = settle(poured);
    const { state, events } = apply(content, settled, { type: 'useItem', item: 'glass-of-milk' });
    expect(state.inventory.carried).toEqual([]);
    expect(state.flags['drank-milk']).toBe(true);
    expect(events).toContainEqual(expect.objectContaining({ type: 'said', by: 'player', line: expect.stringContaining('milk moustache') }));
  });
});
