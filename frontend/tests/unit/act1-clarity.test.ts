// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../src/content';
import { type Command, type GameEvent, type GameState, type Goal, hotspotName, newGame } from '../../src/domain';
import { apply } from '../../src/rules';

const content = loadContent();

function play(state: GameState, commands: readonly Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  for (const command of commands) {
    let step = apply(content, state, command);
    events.push(...step.events);
    let guard = 0;
    while ((step.state.walk || step.state.cue) && guard < 4000) {
      step = apply(content, step.state, { type: 'tick', dtMs: 100 });
      events.push(...step.events);
      guard++;
    }
    state = step.state;
  }
  return { state, events };
}

function findGoal(goals: readonly Goal[], id: string): Goal | undefined {
  for (const g of goals) {
    if (g.id === id) return g;
    if (g.goals) {
      const found = findGoal(g.goals, id);
      if (found) return found;
    }
  }
  return undefined;
}

describe('Act 1 clarity and hinting upgrades', () => {
  it('provides digit-free, non-decreasing hint ladders across Act 1 and crows goals', () => {
    const crows = content.acts.find((a) => a.id === 'crows')!;
    const act1 = content.acts.find((a) => a.id === '1')!;
    const expectedIds = [
      'shop-mend',
      'new-string',
      'get-egg',
      'get-herbs',
      'get-butter',
      'get-milk',
      'serve-dish',
      'bring-cheese',
      'own-song',
      'get-approval',
      'get-job',
      'get-address',
      'first-show',
    ];

    const reachCrows = findGoal(crows.goals, 'reach-crows');
    expect(reachCrows?.hints?.length).toBeGreaterThanOrEqual(2);

    for (const id of expectedIds) {
      const goal = findGoal(act1.goals, id);
      expect(goal, `goal ${id} should exist`).toBeDefined();
      expect(goal!.hints && goal!.hints.length > 0, `goal ${id} should have hints`).toBe(true);
      let prevSteps = -1;
      let prevAsks = -1;
      for (const h of goal!.hints!) {
        expect(h.text, `hint on ${id} should not contain digits`).not.toMatch(/\d/);
        const s = h.after.steps ?? 0;
        const a = h.after.asks ?? 0;
        expect(s).toBeGreaterThanOrEqual(prevSteps);
        expect(a).toBeGreaterThanOrEqual(prevAsks);
        prevSteps = s;
        prevAsks = a;
      }
    }

    const getEgg = findGoal(act1.goals, 'get-egg')!;
    expect(getEgg.hints!.at(-1)!.after.asks).toBe(3);
  });

  it('strings the guitar directly when using mayors-rosette on Mr P. Ano (with broken-guitar carried or on bench)', () => {
    const base = newGame(content);
    const carriedState: GameState = {
      ...base,
      act: '1',
      room: 'music-shop',
      at: { ...content.rooms['music-shop']!.start },
      inventory: { carried: ['broken-guitar', 'mayors-rosette'], pickedUp: [] },
      addedGoals: ['fix-guitar', 'shop-mend', 'new-string'],
    };
    const res1 = play(carriedState, [
      { type: 'select', item: 'mayors-rosette' },
      { type: 'activate', hotspot: 'shop-owner' },
    ]);
    expect(res1.state.inventory.carried).not.toContain('mayors-rosette');
    expect(res1.state.inventory.carried).toContain('mayors-approval');
    expect(res1.state.inventory.carried).toContain('repair-ticket');
    expect(res1.state.flags['guitar-strung']).toBe(true);
    expect(res1.state.goals).toContain('new-string');

    const benchState: GameState = {
      ...base,
      act: '1',
      room: 'music-shop',
      at: { ...content.rooms['music-shop']!.start },
      flags: { ...base.flags, 'guitar-at-shop': true },
      inventory: { carried: ['repair-ticket', 'mayors-rosette'], pickedUp: [] },
      addedGoals: ['fix-guitar', 'shop-mend', 'new-string'],
    };
    const res2 = play(benchState, [
      { type: 'select', item: 'mayors-rosette' },
      { type: 'activate', hotspot: 'shop-owner' },
    ]);
    expect(res2.state.inventory.carried).not.toContain('mayors-rosette');
    expect(res2.state.inventory.carried).toContain('mayors-approval');
    expect(res2.state.flags['guitar-strung']).toBe(true);
    expect(res2.state.goals).toContain('new-string');
  });

  it('unties mayors-rosette when combined with broken-guitar in inventory', () => {
    const base = newGame(content);
    const state0: GameState = {
      ...base,
      act: '1',
      room: 'high-street',
      at: { ...content.rooms['high-street']!.start },
      inventory: { carried: ['broken-guitar', 'mayors-rosette'], pickedUp: [] },
    };
    const { state } = play(state0, [
      { type: 'combine', item: 'mayors-rosette', on: 'broken-guitar' },
    ]);
    expect(state.inventory.carried).not.toContain('mayors-rosette');
    expect(state.inventory.carried).toContain('mayors-approval');
    expect(state.inventory.carried).toContain('mane-string');
  });

  it('plays the first show when clicking the Holding Pen stage directly while carrying own-song', () => {
    const base = newGame(content);
    const state0: GameState = {
      ...base,
      act: '1',
      room: 'holding-pen',
      at: { ...content.rooms['holding-pen']!.start },
      flags: { ...base.flags, 'crows-agreed': true, 'dog-sang-first': true, 'dream-open': true },
      inventory: { carried: ['guitar', 'own-song'], pickedUp: [] },
      addedGoals: ['first-show'],
    };
    const { state } = play(state0, [{ type: 'activate', hotspot: 'stage' }]);
    expect(state.flags['first-show-played']).toBe(true);
    expect(state.goals).toContain('first-show');
  });

  it('renames kitchen.cheese-bell when unchained and cues Paws in serve-dish.onReach', () => {
    const base = newGame(content);
    const cheeseBell = content.rooms.kitchen!.hotspots.find((h) => h.id === 'cheese-bell')!;
    const lockedState: GameState = { ...base, act: '1', room: 'kitchen', flags: { ...base.flags, 'pantry-open': true } };
    expect(hotspotName(content, lockedState, cheeseBell)).toBe('Cheese under glass');

    const unchainedState: GameState = {
      ...lockedState,
      flags: { ...lockedState.flags, 'cheese-unchained': true },
    };
    expect(hotspotName(content, unchainedState, cheeseBell)).toBe('Unchained cheese');

    const act1 = content.acts.find((a) => a.id === '1')!;
    const serveDish = findGoal(act1.goals, 'serve-dish')!;
    const lines = serveDish.onReach![0]!.effects.filter((e) => 'say' in e).map((e) => e.say);
    expect(lines.some((l) => /chain hanging loose/i.test(l))).toBe(true);
  });

  it('renames bathroom.last-stall-open to prompt shutting the door and mentions it after flushing', () => {
    const base = newGame(content);
    const stall = content.rooms.bathroom!.hotspots.find((h) => h.id === 'last-stall-open')!;
    const preFlush: GameState = {
      ...base,
      act: '1',
      room: 'bathroom',
      at: { ...content.rooms.bathroom!.start },
      flags: {
        ...base.flags,
        'stall-door-open': true,
        'took-chips': true,
        'took-glass': true,
        'took-pint': true,
        'took-cloth': true,
      },
      inventory: { carried: ['bathroom-mess'], pickedUp: [] },
      addedGoals: ['clean-bathroom'],
    };
    expect(hotspotName(content, preFlush, stall)).toBe('Toilet');

    const { state, events } = play(preFlush, [
      { type: 'select', item: 'bathroom-mess' },
      { type: 'activate', hotspot: 'last-stall-open' },
    ]);
    const said = events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    expect(state.flags['stall-broken']).toBe(true);
    expect(said.some((l) => /shut the stall door/i.test(l))).toBe(true);
    expect(hotspotName(content, state, stall)).toBe('Stall door (shut)');
  });

  it('gives clear fright & repair-ticket hints on Eggy Pop and Co-op herb guidance', () => {
    const base = newGame(content);
    const state0: GameState = {
      ...base,
      act: '1',
      room: 'co-op',
      at: { ...content.rooms['co-op']!.start },
      flags: { ...base.flags, 'guitar-at-shop': true },
      inventory: { carried: ['repair-ticket', 'glass-of-milk'], pickedUp: [] },
      addedGoals: ['get-egg'],
    };
    const ticketRes = play(state0, [
      { type: 'select', item: 'repair-ticket' },
      { type: 'activate', hotspot: 'eggy-pop' },
    ]);
    const ticketLines = ticketRes.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    expect(ticketLines.some((l) => /loud guitar chord/i.test(l))).toBe(true);

    const milkRes = play(state0, [
      { type: 'select', item: 'glass-of-milk' },
      { type: 'activate', hotspot: 'eggy-pop' },
    ]);
    const milkLines = milkRes.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    expect(milkLines.some((l) => /good fright/i.test(l))).toBe(true);

    const herbsCoop = content.knowledge['herbs-coop-lead'];
    expect(herbsCoop?.answers).toContain('get-herbs');
    expect(herbsCoop?.spread?.among).toContain('henny-lennox');
  });
});
