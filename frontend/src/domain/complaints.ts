/**
 * Gutter Lane Complaints Wall lyric-arranger puzzle (Act 2 — "Find a warm and moving voice").
 *
 * Six pinned complaint slips hang on Lionel Rent-chie's damp hallway corkboard. The player
 * arranges three onto the lyric strip above the fixed punchline ("and nobody's fixed the
 * ceiling.") to build a rhyming, story-ordered verse (`['flat-2', 'flat-3', 'flat-5']`).
 */

export type ComplaintSlipId =
  | 'flat-2'
  | 'flat-1'
  | 'flat-5'
  | 'boiler-room'
  | 'flat-3'
  | 'flat-6';

export type ComplaintRhymeGroup = 'ee' | 'oot' | 'ard' | 'eez';

export type ComplaintTackColour = 'red' | 'gold' | 'teal' | 'violet';

export interface ComplaintSlip {
  readonly id: ComplaintSlipId;
  readonly flat: string;
  readonly line: string;
  readonly singLine: string;
  /** Final word highlighted for live rhyme feedback. */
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

/** The six complaint slips pinned on the Gutter Lane tenement corkboard, in board order. */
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

export type ComplaintRhymeHighlight = 'none' | 'match' | 'clash';

export type ComplaintVerseStatus =
  | 'empty'
  | 'incomplete'
  | 'clunky'
  | 'mixed-rhyme'
  | 'out-of-order'
  | 'hit';

export interface ComplaintVerseEvaluation {
  readonly status: ComplaintVerseStatus;
  /** Per-slot rhyme highlight (`match` for `-ee` rhymes, `clash` for non-`-ee`, `none` for empty). */
  readonly rhymeMatch: readonly [ComplaintRhymeHighlight, ComplaintRhymeHighlight, ComplaintRhymeHighlight];
  readonly filledCount: number;
  readonly eeCount: number;
  /** Short qualitative label for the live song-quality meter. */
  readonly vibeLabel: string;
  /** 0..4 meter strength for visual quality pips. */
  readonly qualityLevel: 0 | 1 | 2 | 3 | 4;
  /** In-character Paws reaction explaining why the arrangement works or what needs fixing. */
  readonly feedback: string;
  /** True iff slots are `['flat-2', 'flat-3', 'flat-5']`. */
  readonly solved: boolean;
}

/**
 * Pure evaluator for any 0–3 slip arrangement on the Gutter Lane complaints corkboard.
 * Scores rhyme harmony (`tea` / `me` / `be`), narrative order, and returns live feedback for the UI.
 */
export function evaluateComplaintVerse(slots: readonly (string | null)[]): ComplaintVerseEvaluation {
  const slips: [ComplaintSlip | undefined, ComplaintSlip | undefined, ComplaintSlip | undefined] = [
    complaintSlipById(slots[0]),
    complaintSlipById(slots[1]),
    complaintSlipById(slots[2]),
  ];

  const rhymeMatch: [ComplaintRhymeHighlight, ComplaintRhymeHighlight, ComplaintRhymeHighlight] = [
    slips[0] ? (slips[0].rhymeGroup === 'ee' ? 'match' : 'clash') : 'none',
    slips[1] ? (slips[1].rhymeGroup === 'ee' ? 'match' : 'clash') : 'none',
    slips[2] ? (slips[2].rhymeGroup === 'ee' ? 'match' : 'clash') : 'none',
  ];

  const filled = slips.filter((s): s is ComplaintSlip => s !== undefined);
  const filledCount = filled.length;
  const eeCount = filled.filter((s) => s.rhymeGroup === 'ee').length;

  if (filledCount === 0) {
    return {
      status: 'empty',
      rhymeMatch,
      filledCount,
      eeCount,
      vibeLabel: 'Pick 3 slips',
      qualityLevel: 0,
      feedback: "Pin three complaints onto the lyric strip and let's see if they sing.",
      solved: false,
    };
  }

  if (filledCount < COMPLAINTS_SLOT_COUNT) {
    const qualityLevel: 0 | 1 | 2 = eeCount >= 2 ? 2 : eeCount === 1 ? 1 : 0;
    if (filledCount === 1) {
      return {
        status: 'incomplete',
        rhymeMatch,
        filledCount,
        eeCount,
        vibeLabel: '1 of 3 lines — keep going',
        qualityLevel,
        feedback:
          eeCount === 1
            ? "Good start — that ending's got a ring to it. Grab two more notes."
            : "That one's a bit dry on its own. Need two more notes to make a verse.",
        solved: false,
      };
    }
    return {
      status: 'incomplete',
      rhymeMatch,
      filledCount,
      eeCount,
      vibeLabel: eeCount === 2 ? '2 of 3 — nice rhyme!' : '2 of 3 — needs a rhyme',
      qualityLevel,
      feedback:
        eeCount === 2
          ? "Ooh, those two rhyme! One more note that fits the story and we've got a verse."
          : "One more line to finish the verse — though those two don't quite rhyme yet.",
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
      rhymeMatch,
      filledCount,
      eeCount,
      vibeLabel: "That's a hit verse!",
      qualityLevel: 4,
      feedback: "Tea, me, be — and each flat's kicking off at the one before! Hit 'Try singing it'!",
      solved: true,
    };
  }

  // All 3 share the -ee rhyme (and are distinct or duplicated), just in the wrong order.
  if (eeCount === 3) {
    const ids = [s0.id, s1.id, s2.id];
    const idx2 = ids.indexOf('flat-2');
    const idx3 = ids.indexOf('flat-3');
    const idx5 = ids.indexOf('flat-5');
    let feedback: string;
    if (idx3 !== -1 && (idx2 === -1 || idx3 < idx2)) {
      feedback =
        "The rhyme's bang on, but Flat 3 is shouting about Flat 2 before Flat 2 has even spoken!";
    } else if (idx5 !== -1 && idx5 < 2) {
      feedback =
        "They rhyme great, but Flat 5 is telling 'both of you' to pipe down before both of them have had their say!";
    } else {
      feedback =
        "The rhymes click, but the story's tangled — put the complaints in the order the argument happens.";
    }
    return {
      status: 'out-of-order',
      rhymeMatch,
      filledCount,
      eeCount,
      vibeLabel: 'Rhymes! …wrong order',
      qualityLevel: 3,
      feedback,
      solved: false,
    };
  }

  if (eeCount === 2) {
    const clash = filled.find((s) => s.rhymeGroup !== 'ee')!;
    return {
      status: 'mixed-rhyme',
      rhymeMatch,
      filledCount,
      eeCount,
      vibeLabel: 'Almost — one line clashes',
      qualityLevel: 2,
      feedback: `Two lines rhyme nicely, but "${clash.endWord}" clunks against the rest. Swap that slip for one that rhymes!`,
      solved: false,
    };
  }

  return {
    status: 'clunky',
    rhymeMatch,
    filledCount,
    eeCount,
    vibeLabel: 'Clunks — no rhyme',
    qualityLevel: 1,
    feedback:
      eeCount === 1
        ? "Only one line's got a decent hook — the rest clunk like a radiator. Look for three slips that rhyme."
        : "Oof, that clunks like a wet boot on the stairs. None of those rhyme — look for endings that match.",
    solved: false,
  };
}
