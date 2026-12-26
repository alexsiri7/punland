import { BEAT_MS, type Effect } from '../domain';

/** Setting up a pose: a run of these is one beat (picking up a guitar and starting to strum). */
const POSE = new Set(['hold', 'putAway', 'perform', 'sit', 'stand', 'face']);

/** Beats (not `hide` or `show`, staging the player out of sight) that are over at once on the rules' clock but take a moment to see or hear. */
const BEAT = new Set([
  ...POSE,
  'sound',
  'gesture',
  'expression',
  'propState',
  'announce',
  'zoom',
  'dollyZoom',
  'zoomOut',
  'closeChat',
  'wear',
  'takeOff',
]);

/** What changes no one sees: skipped over when looking for what comes next. */
const SILENT = new Set([
  'set',
  'changeStat',
  'addGoal',
  'gather',
  'give',
  'take',
  'pickUp',
]);

/**
 * What a beat waits before: the next thing seen or heard in the same place. Not a `snap`, which
 * goes off with its shutter's sound.
 */
const SEEN = new Set([
  ...BEAT,
  'say',
  'sing',
  'move',
  'enter',
  'exit',
  'fade',
  'smoke',
  'caption',
]);

function kind(effect: Effect): string {
  return (
    Object.keys(effect).find(
      (k) => BEAT.has(k) || SEEN.has(k) || SILENT.has(k),
    ) ?? Object.keys(effect)[0]!
  );
}

/** Whether two people make the same gesture one after the other: a band waving, a crowd clapping, as one. */
function together(a: Effect, b: Effect): boolean {
  return 'gesture' in a && !('say' in a) && 'gesture' in b && !('say' in b) && a.gesture === b.gesture && a.by !== b.by;
}

/**
 * The effects with a `BEAT_MS` pause after each beat (a sound, a gesture, an expression, a pose, a
 * camera move) that the next thing seen or heard would otherwise land on at once. A run of pose effects is one beat, as is the same gesture made by several people; a `wait` already there, a line's own
 * `gesture`, and what leaves the room or opens a panel get none. Running it again adds nothing. A
 * skip (".", or closing a picture view) cuts a beat short, as it does a line.
 */
export function beats(effects: readonly Effect[]): readonly Effect[] {
  let out: Effect[] | null = null;
  for (const [i, effect] of effects.entries()) {
    const k = kind(effect);
    out?.push(effect);
    // Singing is its lines, sung as they come up (`singing` in apply.ts).
    if (!BEAT.has(k) || ('perform' in effect && effect.perform === 'sing'))
      continue;
    let j = i + 1;
    while (j < effects.length && SILENT.has(kind(effects[j]!))) j++;
    const next = effects[j];
    if (next === undefined) continue;
    const n = kind(next);
    if (!SEEN.has(n) || (POSE.has(k) && POSE.has(n)) || together(effect, next)) continue;
    out ??= effects.slice(0, i + 1);
    out.push({ wait: BEAT_MS, beat: true });
  }
  return out ?? effects;
}
