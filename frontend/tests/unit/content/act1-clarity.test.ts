// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type Command, type GameEvent, type GameState, type Goal, hotspotName, newGame } from '../../../src/domain';
import { apply, isPresent, openQuestions } from '../../../src/rules';
import { goalIn, having, hotspotIn, linesOf, triggerIn } from './files';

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
      'cook-for-chef',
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
  });

  it('plucks mane-string from the Mayor\'s hairbrush, gates Mayor\'s approval on gutter-lane-key, and has Mr P. Ano ask for a string', () => {
    const base = newGame(content);
    const inMayors: GameState = {
      ...base,
      act: '1',
      room: 'mayors-office',
      at: { ...content.rooms['mayors-office']!.start },
      inventory: { carried: ['broken-guitar', 'map'], pickedUp: ['map'] },
      addedGoals: ['fix-guitar', 'shop-mend', 'new-string', 'get-approval', 'lives-here'],
    };

    // Pluck golden mane hair directly from the hairbrush beside the makeup station.
    const plucked = play(inMayors, [{ type: 'activate', hotspot: 'hairbrush' }]);
    expect(plucked.state.inventory.carried).toContain('mane-string');
    expect(plucked.state.flags['mane-plucked']).toBe(true);

    // Mayor's approval requires gutter-lane-key; Russell only needs mayors-approval.
    const withKey: GameState = {
      ...plucked.state,
      inventory: { carried: ['broken-guitar', 'map', 'mane-string', 'gutter-lane-key'], pickedUp: ['map'] },
    };
    const approved = play(withKey, [
      { type: 'select', item: 'gutter-lane-key' },
      { type: 'activate', hotspot: 'mayor' },
    ]);
    expect(approved.state.inventory.carried).toContain('mayors-approval');
    expect(approved.state.goals).toContain('get-approval');

    const inPub: GameState = {
      ...approved.state,
      room: 'pub',
      at: { ...content.rooms.pub!.start },
    };
    const vouched = play(inPub, [
      { type: 'select', item: 'mayors-approval' },
      { type: 'activate', hotspot: 'third-crow' },
    ]);
    expect(vouched.state.goals).toContain('lives-here');

    // Taking the guitar in, Mr P. Ano says the cat needs a string: his line, and the goal it adds.
    const tookGuitar = triggerIn(content, 'shop-owner', 'took-guitar');
    expect(tookGuitar.line).toBeTruthy();
    expect(having(tookGuitar.onFire, { flag: 'crows-explained' }).effects).toContainEqual({ addGoal: 'new-string' });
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

  it('renames kitchen.cheese-bell when unchained and cues Paws in cook-for-chef.onReach', () => {
    const base = newGame(content);
    const cheeseBell = hotspotIn(content, 'kitchen', 'cheese-bell');
    const lockedState: GameState = { ...base, act: '1', room: 'kitchen', flags: { ...base.flags, 'pantry-open': true } };
    expect(hotspotName(content, lockedState, cheeseBell)).toBe(cheeseBell.name);

    const unchainedState: GameState = {
      ...lockedState,
      flags: { ...lockedState.flags, 'cheese-unchained': true },
    };
    expect(hotspotName(content, unchainedState, cheeseBell)).toBe(cheeseBell.names![0]!.name);
    expect(cheeseBell.names![0]!.name).not.toBe(cheeseBell.name);

    // Once the chef has unchained it, the cat has the last word: his cue to go and look.
    const cook = goalIn(content, 'cook-for-chef').onReach![0]!.effects;
    const unchained = cook.findIndex((e) => 'set' in e && e.set === 'cheese-unchained');
    const cue = cook.map((e) => 'say' in e && e.by === undefined).lastIndexOf(true);
    expect(unchained).toBeGreaterThan(-1);
    expect(cue).toBeGreaterThan(unchained);

    // Taking the unchained cheese swaps cheese-bell for cheese-bell-empty (no Act 1 or Act 3 red herring).
    const cheeseBellEmpty = hotspotIn(content, 'kitchen', 'cheese-bell-empty');
    expect(isPresent(content, unchainedState, cheeseBellEmpty)).toBe(false);
    const afterTake = play(
      { ...unchainedState, at: { ...content.rooms.kitchen!.start } },
      [{ type: 'activate', hotspot: 'cheese-bell' }],
    );
    expect(afterTake.state.flags['cheese-taken']).toBe(true);
    expect(afterTake.state.inventory.carried).toContain('cheese');
    expect(isPresent(content, afterTake.state, cheeseBell)).toBe(false);
    expect(isPresent(content, afterTake.state, cheeseBellEmpty)).toBe(true);

    // In Act 3, opening the pantry shows the empty glass bell and butter-dish doesn't mislead.
    const act3Kitchen: GameState = {
      ...base,
      act: '3',
      room: 'kitchen',
      at: { ...content.rooms.kitchen!.start },
      flags: { ...base.flags, 'job-offered': true, 'cheese-taken': true, 'got-butter': true },
    };
    const opened = play(act3Kitchen, [{ type: 'activate', hotspot: 'pantry-closed' }]);
    const openLines = opened.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    const pantry = hotspotIn(content, 'kitchen', 'pantry-closed').interactions;
    expect(openLines).toEqual(linesOf(having(pantry, { flag: 'cheese-taken' })));
    expect(isPresent(content, opened.state, cheeseBell)).toBe(false);
    expect(isPresent(content, opened.state, cheeseBellEmpty)).toBe(true);
    const lookedEmpty = play(opened.state, [{ type: 'activate', hotspot: 'cheese-bell-empty' }]);
    const emptyLines = lookedEmpty.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    expect(emptyLines).toEqual(linesOf(cheeseBellEmpty));

    const butterDish = hotspotIn(content, 'kitchen', 'butter-dish');
    // Only a look, as at the empty bell.
    expect(butterDish.verb).toBe(cheeseBellEmpty.verb);
    const lookedButter = play(opened.state, [{ type: 'activate', hotspot: 'butter-dish' }]);
    const butterLines = lookedButter.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    expect(butterLines).toEqual(linesOf(having(butterDish.interactions, { act: '3' })));
  });

  it('renames bathroom.last-stall-open after flushing, and leaves shutting it to the player', () => {
    const base = newGame(content);
    const stall = hotspotIn(content, 'bathroom', 'last-stall-open');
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
    expect(hotspotName(content, preFlush, stall)).toBe(stall.name);

    const { state, events } = play(preFlush, [
      { type: 'select', item: 'bathroom-mess' },
      { type: 'activate', hotspot: 'last-stall-open' },
    ]);
    const said = events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    expect(state.flags['stall-broken']).toBe(true);
    // The room shows the open stall: Paws doesn't announce the next step (Alex 2026-12-27).
    expect(said).toEqual(linesOf(having(stall.interactions, { set: 'stall-broken' })));
    expect(said.some((l) => /shut|mop/i.test(l))).toBe(false);
    expect(hotspotName(content, state, stall)).toBe(stall.names![0]!.name);
    expect(stall.names![0]!.name).not.toBe(stall.name);
  });

  it("points at Eggy Pop's hiccups, the NO FOXES sign by the door, and Co-op herb guidance", () => {
    const base = newGame(content);
    const state0: GameState = {
      ...base,
      act: '1',
      room: 'co-op',
      at: { ...content.rooms['co-op']!.start },
      flags: { ...base.flags, 'guitar-at-shop': true },
      inventory: { carried: ['repair-ticket', 'glass-of-milk'], pickedUp: [] },
      addedGoals: ['cook-for-chef'],
    };
    const signRes = play(state0, [{ type: 'activate', hotspot: 'no-foxes-sign' }]);
    const signLines = signRes.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    expect(signLines).toEqual(linesOf(hotspotIn(content, 'co-op', 'no-foxes-sign').interactions.find((i) => i.verb === 'look')));

    const milkRes = play(state0, [
      { type: 'select', item: 'glass-of-milk' },
      { type: 'activate', hotspot: 'eggy-pop' },
    ]);
    const milkLines = milkRes.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    expect(milkLines).toEqual(linesOf(hotspotIn(content, 'co-op', 'eggy-pop').interactions.find((i) => i.item === 'glass-of-milk')));

    const herbsCoop = content.knowledge['herbs-coop-lead'];
    expect(herbsCoop?.answers).toContain('where-herbs');
    expect(herbsCoop?.spread?.among).toContain('henny-lennox');
  });

  it('cooks the omelette from a full mixing bowl, and leaves plating and serving it', () => {
    const base = newGame(content);
    const state0: GameState = {
      ...base,
      act: '1',
      room: 'kitchen',
      at: { ...content.rooms.kitchen!.start },
      flags: { ...base.flags, 'chef-briefed': true, 'bowl-egg': true, 'bowl-herbs': true, 'bowl-butter': true, 'bowl-milk': true },
      inventory: { carried: ['mixing-bowl'], pickedUp: [] },
      addedGoals: ['cook-for-chef'],
    };
    const { state, events } = play(state0, [{ type: 'select', item: 'mixing-bowl' }, { type: 'activate', hotspot: 'stove' }]);
    expect(state.inventory.carried).toContain('omelette-pan');
    // The pan is on the stove, with the camera on it, while he talks about it, and gone once he carries it.
    const at = (found: (e: (typeof events)[number]) => boolean) => events.findIndex(found);
    const cook = having(hotspotIn(content, 'kitchen', 'stove').interactions, { give: 'omelette-pan' }).effects;
    const panLine = linesOf(cook.slice(cook.findIndex((e) => 'zoom' in e) + 1))[0]!;
    const shown = at((e) => e.type === 'hotspotShown' && e.hotspot === 'stove-pan');
    const zoomed = at((e) => e.type === 'zoomed' && e.hotspot === 'stove-pan');
    const line = at((e) => e.type === 'said' && e.line === panLine);
    const hidden = at((e) => e.type === 'hotspotHidden' && e.hotspot === 'stove-pan');
    expect(shown).toBeGreaterThan(-1);
    expect(zoomed).toBeGreaterThan(shown);
    expect(line).toBeGreaterThan(zoomed);
    expect(hidden).toBeGreaterThan(line);
    expect(state.inventory.carried).not.toContain('mixing-bowl');
    // Straight from the pan, Gordon only asks for a plate.
    const served = play(state, [{ type: 'select', item: 'omelette-pan' }, { type: 'activate', hotspot: 'gordon-ram-sey' }]).state;
    expect(served.flags['gordon-demanded-plate']).toBe(true);
    expect(served.goals).not.toContain('cook-for-chef');
    const plated = play({ ...served, inventory: { ...served.inventory, carried: [...served.inventory.carried, 'clean-plate'] } }, [
      { type: 'combine', item: 'omelette-pan', on: 'clean-plate' },
    ]).state;
    expect(plated.inventory.carried).toContain('herb-omelette');
    expect(plated.inventory.carried).not.toContain('omelette-pan');
  });

  it('gives the clean plate to a game saved after the goat licked it, before the goat handed one back', () => {
    const base = newGame(content);
    const { state } = play(
      {
        ...base,
        act: '1',
        room: 'kitchen',
        at: { ...content.rooms.kitchen!.start },
        flags: { ...base.flags, 'chef-briefed': true, 'plate-cleaned': true },
        inventory: { carried: ['omelette-pan'], pickedUp: [] },
        addedGoals: ['cook-for-chef'],
      },
      [{ type: 'select', item: 'omelette-pan' }, { type: 'activate', hotspot: 'gordon-ram-sey' }],
    );
    expect(state.inventory.carried).toContain('clean-plate');
  });

  it('offers a dirty plate at the sink all through the omelette job, and only then', () => {
    const base = newGame(content);
    const sink = (over: Partial<GameState>) =>
      play({ ...base, act: '1', room: 'kitchen', at: { ...content.rooms.kitchen!.start }, ...over }, [{ type: 'activate', hotspot: 'sink' }]).state.inventory.carried;
    const pan = { carried: ['omelette-pan'], pickedUp: [] };
    // Before Gordon says a word, with the omelette in the pan, and after he asked for a plate.
    expect(sink({})).toContain('dirty-plate');
    expect(sink({ flags: { ...base.flags, 'chef-briefed': true }, inventory: pan })).toContain('dirty-plate');
    expect(sink({ flags: { ...base.flags, 'chef-briefed': true, 'gordon-demanded-plate': true }, inventory: pan })).toContain('dirty-plate');
    // One at a time, none once it is licked clean, and none in a later act.
    expect(sink({ inventory: { carried: ['dirty-plate'], pickedUp: [] } })).toEqual(['dirty-plate']);
    expect(sink({ flags: { ...base.flags, 'plate-cleaned': true } })).not.toContain('dirty-plate');
    expect(sink({ act: '2' })).not.toContain('dirty-plate');
  });

  it('chains Act 1 questions step by step without spoiling later discoveries', () => {
    const base = newGame(content);
    const qIds = (s: GameState) => openQuestions(content, s).map((q) => q.id);
    const parents = ['become-star', 'play-crows', 'convince-russell', 'convince-edgar', 'convince-sheryl', 'fix-guitar', 'get-job', 'do-chores', 'cook-for-chef'];

    // 1. Russell approval: no question points at the Mayor (the written chats' "Are you a long-standing
    // citizen?" is asked instead), whatever the cat has heard.
    const approvalStart: GameState = { ...base, act: '1', addedGoals: [...parents, 'get-approval'] };
    expect(qIds(approvalStart)).not.toContain('who-punlander');
    expect(qIds(approvalStart)).not.toContain('where-mayor');
    const heardMayor: GameState = { ...approvalStart, known: ['mayor-is-punlander'] };
    expect(qIds(heardMayor)).not.toContain('who-punlander');
    expect(qIds(heardMayor)).not.toContain('where-mayor');

    // 2. Egg chain: where-egg -> eggy-hiccups -> cure-hiccups.
    const eggStart: GameState = { ...base, act: '1', addedGoals: parents, flags: { ...base.flags, 'chef-briefed': true } };
    expect(qIds(eggStart)).toContain('where-egg');
    expect(qIds(eggStart)).not.toContain('cure-hiccups');
    const eggHiccups: GameState = { ...eggStart, known: ['eggy-hiccups'] };
    expect(qIds(eggHiccups)).not.toContain('where-egg');
    expect(qIds(eggHiccups)).toContain('cure-hiccups');

    // 3. Cheese chain: where-cheese -> coop-out-of-cheese -> who-has-cheese, and nobody is asked how the chef's cheese comes unlocked (Alex 2026-12-27).
    const cheeseStart: GameState = { ...base, act: '1', addedGoals: [...parents, 'bring-cheese'] };
    expect(qIds(cheeseStart)).toContain('where-cheese');
    expect(qIds(cheeseStart)).not.toContain('who-has-cheese');
    const coopOut: GameState = { ...cheeseStart, known: ['coop-out-of-cheese'] };
    expect(qIds(coopOut)).toContain('who-has-cheese');
    const gordonHas: GameState = { ...coopOut, known: ['coop-out-of-cheese', 'gordon-has-cheese'] };
    expect(qIds(gordonHas).filter((id) => id.includes('cheese'))).toEqual([]);

    // 4. Nobody in town talks of the Mayor's mane as a string: finding out is the puzzle (Alex 2026-12-27).
    const soldOut: GameState = { ...base, act: '1', addedGoals: [...parents, 'new-string'], known: ['strings-sold-out'] };
    expect(openQuestions(content, soldOut).filter((q) => /wire/i.test(q.text))).toEqual([]);
    expect(Object.values(content.knowledge).filter((k) => k.answers.length > 0 && /\bmane\b/i.test(`${k.fact} ${k.line ?? ''}`)).map((k) => k.id)).toEqual([]);
  });
});
