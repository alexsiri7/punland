import type { Command, Content, GameState } from '../../../src/domain';
import { offeredChoiceOptions } from '../../../src/rules';

/** A command, or one worked out from the state it is given in. */
export type Step = Command | ((state: GameState) => Command);

/** `step` as the command to give in `state`. */
export const commandOf = (step: Step, state: GameState): Command => (typeof step === 'function' ? step(state) : step);

/** The replies offered now, as the engine numbers them for `choose`: a `once` reply already picked is not among them. */
function optionsNow(content: Content, state: GameState) {
  const node = state.choosing && content.conversations[state.choosing.conversation]?.nodes[state.choosing.node];
  return node?.type === 'choice' ? offeredChoiceOptions(content, state, state.choosing!.conversation, node) : [];
}

/** The target node ids of the replies a written conversation offers now (null ends the chat). */
export function nextsNow(content: Content, state: GameState): (string | null)[] {
  return optionsNow(content, state).map((o) => o.next);
}

/** Picks the first offered reply of the written conversation leading to any of `targets` (null ends the chat). */
export function chooseNext(content: Content, ...targets: readonly (string | null)[]): Step {
  return (state) => {
    const offered = nextsNow(content, state);
    const option = offered.findIndex((next) => targets.includes(next));
    if (option < 0) throw new Error(`no reply to ${JSON.stringify(targets)}, only: ${JSON.stringify(offered)}`);
    return { type: 'choose', option };
  };
}

/** Picks on through a written conversation, `play` playing each pick, while it offers a single reply. */
export function throughSingles(content: Content, state: GameState, play: (state: GameState, step: Step) => GameState): GameState {
  for (let nexts = nextsNow(content, state); nexts.length === 1; nexts = nextsNow(content, state)) {
    state = play(state, chooseNext(content, nexts[0]!));
  }
  return state;
}
