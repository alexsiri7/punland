import type { Condition, Content, Plays, StageClip } from './content';

/** A character in the band and the instrument they play in it. */
export interface BandMember {
  character: string;
  instrument: string;
}

/** What the character plays of the instrument, if they play it. */
export function playsOf(content: Content, character: string, instrument: string): Plays | undefined {
  const plays = Object.hasOwn(content.characters, character) ? content.characters[character]!.plays : undefined;
  return plays?.find((p) => p.instrument === instrument);
}

/** Whether a band condition holds of `band`. */
export function bandHolds(
  content: Content,
  band: readonly BandMember[],
  condition: Extract<Condition, { inBand: string } | { bandHas: string } | { bandSize: object }>,
): boolean {
  if ('inBand' in condition) return band.some((m) => m.character === condition.inBand);
  if ('bandHas' in condition) {
    const skill = condition.skill ?? 0;
    return band.some(
      (m) => m.instrument === condition.bandHas && (playsOf(content, m.character, m.instrument)?.skill ?? 0) >= skill,
    );
  }
  const { atLeast = 0, atMost = Infinity } = condition.bandSize;
  return band.length >= atLeast && band.length <= atMost;
}

/**
 * The stage loop `character` plays in the pose `play`: the `clip` of the instrument they play in
 * `band`, if they are in it and it has one.
 */
export function stageClip(content: Content, band: readonly BandMember[], character: string): StageClip | undefined {
  const member = band.find((m) => m.character === character);
  return member && Object.hasOwn(content.instruments, member.instrument) ? content.instruments[member.instrument]!.clip : undefined;
}
