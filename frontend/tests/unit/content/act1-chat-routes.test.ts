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

  it('gives the job brief and the recipe card as the cat asks for a job, then the shopping money as he asks about the ingredients', () => {
    const parents = ['become-star', 'play-crows', 'convince-russell', 'convince-edgar', 'convince-sheryl', 'fix-guitar', 'get-job', 'do-chores', 'cook-for-chef'];
    const asked = play(inRoom('kitchen', { addedGoals: parents }), [activate('gordon-ram-sey'), ...picks(['job-can-you-cook'])]).state;
    const state = throughSingles(content, asked, (from, step) => play(from, [step]).state);
    expect(state.flags['chef-briefed']).toBe(true);
    expect(state.known).toContain('gordon-wants-omelette');
    expect(state.inventory.carried).toContain('recipe-card');
    expect(state.inventory.carried).not.toContain('ingredient-money');
    expect(nextsNow(content, state)).toContain('where-to-get-ingredients');
    expect(nextsNow(content, state)).not.toContain('job-can-you-cook');
    // Leaving without asking loses nothing: the question is still there the next time.
    const { state: paid } = play(state, [...picks([null]), activate('gordon-ram-sey'), ...picks(['where-to-get-ingredients'])]);
    expect(paid.inventory.carried).toContain('ingredient-money');
    expect(paid.choosing).toBeFalsy();
    // He pays once.
    const again = play(paid, [activate('gordon-ram-sey')]).state;
    expect(nextsNow(content, again)).not.toContain('where-to-get-ingredients');
  });

  it('sends the omelette in the pan back for a plate', () => {
    const { state } = play(cooking(['omelette-pan']), [
      activate('gordon-ram-sey'),
      ...picks(['no-plate-what-is-it-in']),
    ]);
    expect(state.flags['gordon-demanded-plate']).toBe(true);
    expect(state.goals).not.toContain('cook-for-chef');
    expect(state.choosing).toBeFalsy();
  });

  it.each(['its-the-steam', 'having-a-moment'])('takes the plated omelette once the whole chat is said (by %s), and does not open again after the cutscene', (reply) => {
    const { state, events } = play(cooking(['herb-omelette']), [
      activate('gordon-ram-sey'),
      ...picks(['tasting-quiet', reply]),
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
    expect(nextsNow(content, state)).toEqual(expect.arrayContaining(['needs-working-guitar']));
  });

  it.each(['sheryl-caw', 'second-crow', 'third-crow'])("tells all three crows' conditions from %s, then only repeats them, until all three are met", (crow) => {
    const explained = inRoom('pub', { flags: { ...newGame(content).flags, 'crows-explained': true } });
    const { state } = play(explained, [activate(crow), ...picks(ACT1_REPLIES.crowsNeeds)]);
    expect(state.addedGoals).toEqual(expect.arrayContaining(['fix-guitar', 'own-song', 'lives-here', 'get-approval']));
    expect(nextsNow(content, state)).toContain('recap-guitar');
    expect(nextsNow(content, state)).not.toContain('needs-working-guitar');
    const recapped = play(state, picks(['recap-guitar'])).state;
    expect(recapped.choosing).toEqual(state.choosing);
    // All three met: nothing left to ask them again.
    const met = play({ ...recapped, goals: [...recapped.goals, 'working-guitar', 'own-song', 'lives-here'] }, picks([null])).state;
    expect(nextsNow(content, play(met, [activate(crow)]).state)).not.toContain('recap-guitar');
  });
});
