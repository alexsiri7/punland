/**
 * The pixel ratios the renderer steps down through when a device can't keep up: each draws
 * about a third fewer pixels than the one before. Never below one drawn pixel per CSS pixel.
 */
export const RATIO_STEPS: readonly number[] = [2, 1.5, 1.25, 1];
/**
 * The slowest pace counted as keeping up while something moves: a median gap between drawn frames
 * over this (under about 45 a second) means the device misses most of the display's ticks.
 */
export const BUDGET_MS = 1000 / 45;
/** How many gaps between drawn frames, while something moves, one verdict is taken over. */
export const SAMPLES = 40;
/** A gap longer than this is a pause (a hidden tab, a room loading), not a slow frame. */
const PAUSE_MS = 250;

/**
 * Watches how fast the room is drawn while something moves and, when a device can't keep up (a
 * laptop's integrated GPU filling a HiDPI screen), lowers the pixel ratio a step at a time: the
 * fill, which is most of the cost of a toon room, falls with its square. It never steps back up
 * in a session, so the picture doesn't pump between sharp and soft.
 */
export class Pace {
  private readonly gaps: number[] = [];
  /** The highest pixel ratio drawn at; Infinity until the device is found slow. */
  private ceiling = Infinity;

  /**
   * One gap between two frames drawn at the full rate, at pixel ratio `ratio`. True when it
   * lowered the ceiling, and the canvas should be sized again.
   */
  observe(gapMs: number, ratio: number): boolean {
    if (!(gapMs > 0) || gapMs > PAUSE_MS) return false;
    this.gaps.push(gapMs);
    if (this.gaps.length < SAMPLES) return false;
    const slow = median(this.gaps) > BUDGET_MS;
    this.gaps.length = 0;
    if (!slow) return false;
    const next = RATIO_STEPS.find((step) => step < ratio - 0.01);
    if (next === undefined) return false;
    this.ceiling = next;
    return true;
  }

  /** The pixel ratio to draw at: the wanted one, no higher than the ceiling. */
  ratio(wanted: number): number {
    return Math.min(wanted, this.ceiling);
  }

  /** Starts a fresh verdict: what was drawn before (another room loading) doesn't count. */
  reset(): void {
    this.gaps.length = 0;
  }
}

function median(values: readonly number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  const mid = sorted.length >> 1;
  return sorted.length % 2
    ? sorted[mid]!
    : (sorted[mid - 1]! + sorted[mid]!) / 2;
}
