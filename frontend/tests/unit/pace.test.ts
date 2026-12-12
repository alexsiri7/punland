import { describe, expect, it } from "vitest";
import { BUDGET_MS, Pace, SAMPLES } from "../../src/presentation/three3d/pace";

function feed(
  pace: Pace,
  gap: number,
  ratio: number,
  times = SAMPLES,
): boolean {
  let lowered = false;
  for (let i = 0; i < times; i++) lowered = pace.observe(gap, ratio) || lowered;
  return lowered;
}

describe("Pace", () => {
  it("keeps the pixel ratio on a device that draws at the full rate", () => {
    const pace = new Pace();
    expect(feed(pace, 1000 / 60, 2, SAMPLES * 3)).toBe(false);
    expect(pace.ratio(2)).toBe(2);
  });

  it("steps the pixel ratio down, a step at a time, on a device that misses most ticks", () => {
    const pace = new Pace();
    expect(feed(pace, 1000 / 30, 2)).toBe(true);
    expect(pace.ratio(2)).toBe(1.5);
    expect(feed(pace, 1000 / 30, 1.5)).toBe(true);
    expect(pace.ratio(2)).toBe(1.25);
    expect(feed(pace, 1000 / 30, 1.25)).toBe(true);
    expect(pace.ratio(2)).toBe(1);
  });

  it("never draws below one pixel per CSS pixel, nor above the wanted ratio", () => {
    const pace = new Pace();
    expect(feed(pace, 1000 / 20, 1)).toBe(false);
    expect(pace.ratio(1)).toBe(1);
    feed(pace, 1000 / 20, 1.75);
    expect(pace.ratio(1.25)).toBe(1.25);
    expect(pace.ratio(2)).toBe(1.5);
  });

  it("takes a few slow frames and pauses in its stride", () => {
    const pace = new Pace();
    for (let i = 0; i < SAMPLES; i++)
      pace.observe(i % 4 === 0 ? 3 * BUDGET_MS : 1000 / 60, 2);
    for (let i = 0; i < 10; i++) pace.observe(2000, 2);
    expect(pace.ratio(2)).toBe(2);
  });

  it("starts a fresh verdict after a reset", () => {
    const pace = new Pace();
    feed(pace, 1000 / 30, 2, SAMPLES - 1);
    pace.reset();
    expect(feed(pace, 1000 / 60, 2)).toBe(false);
    expect(pace.ratio(2)).toBe(2);
  });
});
