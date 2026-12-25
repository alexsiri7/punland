import type { Effect } from './content';

/** Calls `fn` with each effect of the list at `at`, and each effect nested in one, with its field. */
export function eachEffect(list: readonly Effect[] | undefined, at: string, fn: (effect: Effect, field: string) => void): void {
  list?.forEach((effect, i) => {
    const field = `${at}[${i}]`;
    fn(effect, field);
    if ('compose' in effect) eachEffect(effect.onWritten, `${field}.onWritten`, fn);
    if ('connect' in effect) eachEffect(effect.onSolved, `${field}.onSolved`, fn);
    if ('prompt' in effect) {
      effect.options.forEach((option, j) => eachEffect(option.effects, `${field}.options[${j}].effects`, fn));
    }
  });
}
