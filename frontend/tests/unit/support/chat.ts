import type { Command, Content, GameState } from '../../../src/domain';
import { allHold } from '../../../src/rules';

/** A command, or one worked out from the state it is given in. */
export type Step = Command | ((state: GameState) => Command);

/** `step` as the command to give in `state`. */
export const commandOf = (step: Step, state: GameState): Command => (typeof step === 'function' ? step(state) : step);

/** The replies a written conversation offers the player now; none outside one. */
export function repliesNow(content: Content, state: GameState): string[] {
  const node = state.choosing && content.conversations[state.choosing.conversation]?.nodes[state.choosing.node];
  return node?.type === 'choice' ? node.options.filter((o) => allHold(content, state, o.when)).map((o) => o.text) : [];
}

/** Picks the reply of the written conversation that matches `text`, failing when it isn't offered. */
export function reply(content: Content, text: RegExp): Step {
  return (state) => {
    const offered = repliesNow(content, state);
    const option = offered.findIndex((t) => text.test(t));
    if (option < 0) throw new Error(`no reply ${text}, only: ${JSON.stringify(offered)}`);
    return { type: 'choose', option };
  };
}
