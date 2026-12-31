// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type Command, type GameEvent, type GameState, newGame } from '../../../src/domain';
import { apply } from '../../../src/rules';
import { type Step, chooseNext, commandOf, nextsNow, throughSingles } from '../support/chat';
import { ACT1_REPLIES } from './act1Replies';

// Routes through Act 1's written chats that the walkthrough takes another way: Gordon served by
// talking rather than by using the omelette on him, and the crows' rules told by each of them.

const content = loadContent();
const activate = (hotspot: string): Command => ({ type: 'activate', hotspot });
const picks = (nexts: readonly (string | null)[]): Step[] => nexts.map((next) => chooseNext(content, next));

function play(state: GameState, commands: readonly Step[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  for (const command of commands) {
    let step = apply(content, state, commandOf(command, state));
    events.push(...step.events);
    while (step.state.walk || step.state.cue) {
      step = apply(content, step.state, { type: 'tick', dtMs: 50 });
      events.push(...step.events);
    }
    state = step.state;
  }
  return { state, events };
}

function inRoom(room: string, over: Partial<GameState>): GameState {
  const base = newGame(content);
  return { ...base, act: '1', room, at: { ...content.rooms[room]!.start }, ...over };
}

describe("Gordon's chat", () => {
  const cooking = (carried: string[]) =>
    inRoom('kitchen', {
      flags: { ...newGame(content).flags, 'chef-briefed': true },
      inventory: { carried, pickedUp: [] },
      addedGoals: ['cook-for-chef'],
    });

  it('gives the job brief, the recipe card and the shopping money as the cat asks for a job', () => {
    const parents = ['become-star', 'play-crows', 'convince-russell', 'convince-edgar', 'convince-sheryl', 'fix-guitar', 'get-job', 'do-chores', 'cook-for-chef'];
    const asked = play(inRoom('kitchen', { addedGoals: parents }), [activate('gordon-ram-sey'), ...picks(['g-brief-1'])]).state;
    const state = throughSingles(content, asked, (from, step) => play(from, [step]).state);
    expect(state.flags['chef-briefed']).toBe(true);
    expect(state.known).toContain('gordon-wants-omelette');
    expect(state.inventory.carried).toEqual(expect.arrayContaining(['recipe-card', 'ingredient-money']));
    expect(nextsNow(content, state)).toContain('g-ing');
    expect(nextsNow(content, state)).not.toContain('g-brief-1');
  });

  it('sends the omelette in the pan back for a plate', () => {
    const { state } = play(cooking(['omelette-pan']), [
      activate('gordon-ram-sey'),
      ...picks(['g-pan-return-1', 'g-pan-return-2', 'g-pan-return-3', 'g-pan-return-4']),
    ]);
    expect(state.flags['gordon-demanded-plate']).toBe(true);
    expect(state.goals).not.toContain('cook-for-chef');
    expect(state.choosing).toBeFalsy();
  });

  it('takes the plated omelette once the whole chat is said, and does not open again after the cutscene', () => {
    const { state, events } = play(cooking(['herb-omelette']), [
      activate('gordon-ram-sey'),
      ...picks(['g-plate-1', 'g-plate-2', 'g-plate-4', 'g-plate-5', 'g-plate-8', 'g-plate-9', 'g-plate-10', 'g-plate-11']),
    ]);
    expect(state.goals).toContain('cook-for-chef');
    expect(state.inventory.carried).not.toContain('herb-omelette');
    expect(state.choosing).toBeFalsy();
    const reached = events.findIndex((e) => e.type === 'goalReached' && e.goal === 'cook-for-chef');
    const lastWord = events.findIndex((e) => e.type === 'said' && e.line === "Nothing. I can't face it yet.");
    expect(lastWord).toBeGreaterThan(-1);
    expect(reached).toBeGreaterThan(lastWord);
  });
});

describe("the crows' chat", () => {
  it.each(['sheryl-caw', 'second-crow', 'third-crow'])('tells the rules of playing downstairs from %s', (crow) => {
    const { state } = play(inRoom('pub', {}), [activate(crow), ...picks(ACT1_REPLIES.crowsRules)]);
    expect(state.flags['crows-explained']).toBe(true);
    expect(state.goals).toContain('meet-crows');
    expect(nextsNow(content, state)).toEqual(expect.arrayContaining(['ask-sheryl-branch', 'ask-edgar-branch', 'ask-russell-branch']));
  });

  it.each(['sheryl-caw', 'second-crow', 'third-crow'])('asks about the guitar only while the cat holds it, from %s', (crow) => {
    const asked = (carried: string[]) =>
      play(
        inRoom('pub', { flags: { ...newGame(content).flags, 'crows-explained': true }, inventory: { carried, pickedUp: [] } }),
        [activate(crow), ...picks(['ask-sheryl-branch'])],
      ).events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    expect(asked(['broken-guitar'])).toContain("I'd love to. Is that your guitar?");
    // In for repair with Mr P. Ano, there is no guitar to point at.
    expect(asked(['repair-ticket'])).not.toContain("I'd love to. Is that your guitar?");
    expect(asked(['repair-ticket'])).toContain('I need a guitar that works, darling.');
  });
});
