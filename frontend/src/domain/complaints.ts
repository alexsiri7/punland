/**
 * Gutter Lane Complaints Wall lyric-arranger puzzle (Act 2 — "Find a warm and moving voice").
 *
 * Eight pinned complaint slips hang on Lionel Rent-chie's damp hallway corkboard. The player
 * arranges three onto the lyric strip above the fixed punchline ("and nobody's fixed the
 * ceiling.") to build a rhyming, story-ordered verse (`['flat-2', 'flat-3', 'flat-5']`).
 */

export type ComplaintSlipId =
  | 'flat-2'
  | 'flat-1'
  | 'flat-5'
  | 'boiler-room'
  | 'flat-4'
  | 'hallway'
  | 'flat-3'
  | 'flat-6';

export type ComplaintRhymeGroup = 'ee' | 'oot' | 'ard' | 'eez' | 'ing';

export type ComplaintTackColour = 'red' | 'gold' | 'teal' | 'violet';

export interface ComplaintSlip {
  readonly id: ComplaintSlipId;
  readonly flat: string;
  readonly line: string;
  readonly singLine: string;
  readonly endWord: string;
  readonly rhymeGroup: ComplaintRhymeGroup;
  readonly tack: ComplaintTackColour;
  /** Jaunty resting angle on the corkboard, in degrees. */
  readonly tilt: number;
}

/** Number of lyric slots the player fills above the fixed punchline. */
export const COMPLAINTS_SLOT_COUNT = 3;

/** Fixed fourth line of the verse, always anchored under the three player slots. */
export const COMPLAINTS_PUNCHLINE = "and nobody's fixed the ceiling.";

/** The one winning 3-slip order: tea -> me -> be, each flat reacting to the one before. */
export const COMPLAINTS_SOLUTION: readonly [ComplaintSlipId, ComplaintSlipId, ComplaintSlipId] = [
  'flat-2',
  'flat-3',
  'flat-5',
];

/** Lyrics stat reward for solving the complaints corkboard. */
export const COMPLAINTS_LYRICS_REWARD = 250;

/** Exact lines Paws sings + rattling-boiler payoff when the verse is solved. */
export const COMPLAINTS_SOLVED_LINES: readonly string[] = [
  "My ceiling's dripping in my tea,",
  'Flat 2 keeps shouting up at me,',
  'will both of you please let me be,',
  COMPLAINTS_PUNCHLINE,
  "Cold tea, cold pipes, and the boiler's rattling the whole landing — guess that's a warm and moving voice.",
];

/** The eight complaint slips pinned on the Gutter Lane tenement corkboard, in board order. */
export const COMPLAINT_SLIPS: readonly ComplaintSlip[] = [
  {
    id: 'flat-2',
    flat: 'Flat 2',
    line: "My ceiling's dripping in my tea.",
    singLine: "My ceiling's dripping in my tea,",
    endWord: 'tea',
    rhymeGroup: 'ee',
    tack: 'red',
    tilt: -2.2,
  },
  {
    id: 'flat-1',
    flat: 'Flat 1',
    line: 'Has anybody seen my other boot?',
    singLine: 'Has anybody seen my other boot?',
    endWord: 'boot',
    rhymeGroup: 'oot',
    tack: 'teal',
    tilt: 1.8,
  },
  {
    id: 'flat-5',
    flat: 'Flat 5',
    line: 'Will both of you please let me be.',
    singLine: 'will both of you please let me be,',
    endWord: 'be',
    rhymeGroup: 'ee',
    tack: 'gold',
    tilt: -1.4,
  },
  {
    id: 'boiler-room',
    flat: 'Boiler room',
    line: 'The boiler is not a cupboard.',
    singLine: 'The boiler is not a cupboard.',
    endWord: 'cupboard',
    rhymeGroup: 'ard',
    tack: 'violet',
    tilt: 2.4,
  },
  {
    id: 'flat-4',
    flat: 'Flat 4',
    line: 'The pipes start banging round half-three.',
    singLine: 'The pipes start banging round half-three,',
    endWord: 'half-three',
    rhymeGroup: 'ee',
    tack: 'teal',
    tilt: 1.9,
  },
  {
    id: 'hallway',
    flat: 'Hallway',
    line: 'Stop leaving wellies on the landing.',
    singLine: 'Stop leaving wellies on the landing.',
    endWord: 'landing',
    rhymeGroup: 'ing',
    tack: 'violet',
    tilt: -1.6,
  },
  {
    id: 'flat-3',
    flat: 'Flat 3',
    line: 'Flat 2 keeps shouting up at me.',
    singLine: 'Flat 2 keeps shouting up at me,',
    endWord: 'me',
    rhymeGroup: 'ee',
    tack: 'red',
    tilt: -1.8,
  },
  {
    id: 'flat-6',
    flat: 'Flat 6',
    line: 'Who keeps reading these?',
    singLine: 'Who keeps reading these?',
    endWord: 'these',
    rhymeGroup: 'eez',
    tack: 'gold',
    tilt: 1.5,
  },
];

const SLIP_BY_ID: Readonly<Record<string, ComplaintSlip>> = Object.fromEntries(
  COMPLAINT_SLIPS.map((slip) => [slip.id, slip]),
);

/** Look up a complaint slip by id, or undefined if unknown. */
export function complaintSlipById(id: string | null | undefined): ComplaintSlip | undefined {
  if (!id) return undefined;
  return Object.hasOwn(SLIP_BY_ID, id) ? SLIP_BY_ID[id] : undefined;
}

export type ComplaintVerseStatus =
  | 'empty'
  | 'incomplete'
  | 'clunky'
  | 'mixed-rhyme'
  | 'wrong-story'
  | 'out-of-order'
  | 'hit';

export interface ComplaintVerseEvaluation {
  readonly status: ComplaintVerseStatus;
  readonly filledCount: number;
  readonly eeCount: number;
  /** Neutral slot count label (`0 / 3 lines` .. `3 / 3 lines`). */
  readonly vibeLabel: string;
  /** Subtle in-character reaction shown only after the player clicks "Try singing it". */
  readonly feedback: string;
  /** True iff slots are `['flat-2', 'flat-3', 'flat-5']`. */
  readonly solved: boolean;
}

/**
 * Pure evaluator for any 0–3 slip arrangement on the Gutter Lane complaints corkboard.
 * Scores rhyme harmony (`tea` / `me` / `be`), narrative coherence, and order without spoiling
 * which individual slips clash or which flat belongs first.
 */
export function evaluateComplaintVerse(slots: readonly (string | null)[]): ComplaintVerseEvaluation {
  const slips: [ComplaintSlip | undefined, ComplaintSlip | undefined, ComplaintSlip | undefined] = [
    complaintSlipById(slots[0]),
    complaintSlipById(slots[1]),
    complaintSlipById(slots[2]),
  ];

  const filled = slips.filter((s): s is ComplaintSlip => s !== undefined);
  const filledCount = filled.length;
  const eeCount = filled.filter((s) => s.rhymeGroup === 'ee').length;
  const vibeLabel = `${filledCount} / ${COMPLAINTS_SLOT_COUNT} lines`;

  if (filledCount === 0) {
    return {
      status: 'empty',
      filledCount,
      eeCount,
      vibeLabel,
      feedback: '',
      solved: false,
    };
  }

  if (filledCount < COMPLAINTS_SLOT_COUNT) {
    return {
      status: 'incomplete',
      filledCount,
      eeCount,
      vibeLabel,
      feedback: 'Need three lines before I can try singing it.',
      solved: false,
    };
  }

  // All 3 slots are filled.
  const [s0, s1, s2] = slips as [ComplaintSlip, ComplaintSlip, ComplaintSlip];
  const solved =
    s0.id === COMPLAINTS_SOLUTION[0] &&
    s1.id === COMPLAINTS_SOLUTION[1] &&
    s2.id === COMPLAINTS_SOLUTION[2];

  if (solved) {
    return {
      status: 'hit',
      filledCount,
      eeCount,
      vibeLabel,
      feedback: '',
      solved: true,
    };
  }

  if (eeCount === 3) {
    const ids = new Set([s0.id, s1.id, s2.id]);
    const hasSolutionTrio =
      ids.has('flat-2') && ids.has('flat-3') && ids.has('flat-5');
    if (hasSolutionTrio) {
      return {
        status: 'out-of-order',
        filledCount,
        eeCount,
        vibeLabel,
        feedback: "The rhymes fit and it's all one argument — just feels like I'm singing it out of order.",
        solved: false,
      };
    }
    return {
      status: 'wrong-story',
      filledCount,
      eeCount,
      vibeLabel,
      feedback: "The endings rhyme alright, though the lines don't quite hang together as one story.",
      solved: false,
    };
  }

  if (eeCount === 2) {
    return {
      status: 'mixed-rhyme',
      filledCount,
      eeCount,
      vibeLabel,
      feedback: 'Part of that almost had a tune, then a line tripped right over the rhyme.',
      solved: false,
    };
  }

  return {
    status: 'clunky',
    filledCount,
    eeCount,
    vibeLabel,
    feedback: "Tried humming it — doesn't rhyme at all. Sounds more like a shopping list than a verse.",
    solved: false,
  };
}
