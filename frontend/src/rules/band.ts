import {
  allHold,
  type BandLeaverStatus,
  type BandMemberStatus,
  type BandStatus,
  type Content,
  DEFAULT_SCORE_BANDS,
  directorBounds,
  type DirectorMemberFact,
  type DirectorScoreFact,
  type GameState,
  type MemberMood,
  playsOf,
  rankOf,
  type RivalStanding,
  scoreBand,
  seedForWeek,
  type Stamp,
  statValue,
  type WeekDirectorInput,
} from '../domain';

/** Days (or, counting steps, half the neglect threshold) a new band member settles in before they can turn restless or quit (#608). */
const SETTLE_DAYS = 2;
/** Days after leaving before the week director brings a member back (#608). */
const REJOIN_DAYS = 2;

/** Compute the rival's chart standing vs the player for the week director (#571). */
export function rivalStandingOf(content: Content, state: GameState): RivalStanding {
  const director = content.weeks?.director;
  if (!director?.ranking || !director.rival) return 'off_chart';
  const ranking = Object.hasOwn(content.rankings, director.ranking) ? content.rankings[director.ranking] : undefined;
  if (!ranking) return 'off_chart';
  const placed = rankOf(content, state, ranking);
  const playerPlace = placed.find((p) => p.entry.player)?.place;
  const rivalPlace = placed.find((p) => p.entry.id === director.rival)?.place;
  if (rivalPlace === undefined) return 'off_chart';
  if (playerPlace === undefined) return 'behind';
  if (playerPlace < rivalPlace) return 'ahead';
  if (rivalPlace < playerPlace) return 'behind';
  return 'tied';
}

/**
 * How long a band member has been in the band and since the player last talked with them (#608),
 * in days when weeks count days (else story steps), with the thresholds that go with that unit.
 * Talking with a member or their joining both reset the neglect clock.
 */
function memberClock(content: Content, state: GameState, characterId: string) {
  const days = content.weeks?.unit === 'days';
  const ignore = days
    ? Math.max(2, Math.ceil((content.weeks?.actions ?? 6) / 2))
    : (content.weeks?.director?.ignoreSteps ?? content.weeks?.actions ?? 6);
  const now = days ? (state.day ?? 0) : state.steps;
  const at = (stamp: Stamp | undefined) => (stamp === undefined ? undefined : days ? (stamp.day ?? 0) : stamp.step);
  const joinedAt = at(state.stamps?.joined?.[characterId]);
  const talkedAt = at(state.stamps?.talked?.[characterId]);
  const weekStart = days ? (state.weekStartDay ?? 0) : (state.weekStartStep ?? 0);
  const last = Math.max(talkedAt ?? -Infinity, joinedAt ?? -Infinity);
  const sinceTalked = now - (Number.isFinite(last) ? last : weekStart);
  const settle = days ? SETTLE_DAYS : Math.ceil(ignore / 2);
  const settling = joinedAt !== undefined && now - joinedAt < settle;
  return { ignore, sinceTalked, settling, settle, days, now, joinedAt };
}

/** Compute a band member's mood and reasons from their light personality, neglect and chart standing (#571, #572, #608). */
export function memberMoodOf(
  content: Content,
  state: GameState,
  characterId: string,
  rivalStanding: RivalStanding = rivalStandingOf(content, state),
): { mood: MemberMood; reasons: string[]; dislikesInBand: string[]; neglected: boolean; settling: boolean } {
  const char = Object.hasOwn(content.characters, characterId) ? content.characters[characterId] : undefined;
  const personality = char?.personality;
  const reasons: string[] = [];
  const dislikesInBand = (personality?.dislikes ?? [])
    .filter((id) => id !== characterId && state.band.some((m) => m.character === id))
    .map((id) => content.characters[id]?.name ?? id);
  for (const disliked of dislikesInBand) reasons.push(`dislikes sharing a band with ${disliked}`);
  const { ignore, sinceTalked, settling } = memberClock(content, state, characterId);
  if (settling) {
    // Settling in: only a bandmate they can't stand puts them on edge, and never more than uneasy.
    if (dislikesInBand.length > 0) return { mood: 'uneasy', reasons, dislikesInBand, neglected: false, settling };
    return { mood: 'happy', reasons, dislikesInBand, neglected: false, settling };
  }
  const neglected = sinceTalked >= ignore;
  if (neglected) reasons.push('has been ignored too long');
  const termsUnmet = personality?.happyWhen !== undefined && !allHold(content, state, personality.happyWhen);
  if (termsUnmet) reasons.push('is unhappy with how the band is going');

  let mood: MemberMood = 'happy';
  if (dislikesInBand.length > 0 || neglected || termsUnmet) {
    mood = 'unhappy';
  } else if (sinceTalked >= Math.ceil(ignore / 2) || rivalStanding === 'behind') {
    mood = 'uneasy';
    if (rivalStanding === 'behind') reasons.push('sees the rival ahead on the chart');
  }
  return { mood, reasons, dislikesInBand, neglected, settling };
}

/**
 * The band's state for dev mode (scenes spec, "Dev mode"): each member's mood and why, their
 * neglect and settling-in clocks, who left and when they can come back, and the rival's standing.
 * Clocks count days when weeks count days, else story steps.
 */
export function bandStatusOf(content: Content, state: GameState): BandStatus {
  const rivalStanding = rivalStandingOf(content, state);
  const days = content.weeks?.unit === 'days';
  const now = days ? (state.day ?? 0) : state.steps;
  const members: BandMemberStatus[] = state.band.map((m) => {
    const { mood, reasons, neglected, settling } = memberMoodOf(content, state, m.character, rivalStanding);
    const clock = memberClock(content, state, m.character);
    const terms = content.characters[m.character]?.personality?.happyWhen;
    return {
      character: m.character,
      name: content.characters[m.character]?.name ?? m.character,
      instrument: content.instruments[m.instrument]?.name ?? m.instrument,
      mood,
      reasons,
      settling,
      settlingLeft: settling && clock.joinedAt !== undefined ? clock.settle - (clock.now - clock.joinedAt) : 0,
      neglected,
      sinceTalked: clock.sinceTalked,
      uneasyAt: Math.ceil(clock.ignore / 2),
      neglectedAt: clock.ignore,
      termsMet: terms === undefined ? null : allHold(content, state, terms),
    };
  });
  const left: BandLeaverStatus[] = Object.entries(state.stamps?.left ?? {})
    .filter(([character]) => !state.band.some((m) => m.character === character))
    .map(([character, stamp]) => {
      const ago = now - (days ? (stamp.day ?? 0) : stamp.step);
      return {
        character,
        name: content.characters[character]?.name ?? character,
        ago,
        rejoinIn: days ? Math.max(0, REJOIN_DAYS - ago) : 0,
      };
    });
  return {
    unit: days ? 'days' : 'steps',
    ...(state.bandName !== undefined && { name: state.bandName }),
    week: state.week ?? 0,
    day: state.day ?? 0,
    rivalStanding,
    members,
    left,
  };
}

/** Gather facts and compute the legal move set and bounds for the week director (#571). */
export function gatherDirectorInput(content: Content, state: GameState, week: number): WeekDirectorInput {
  const director = content.weeks?.director;
  const bounds = directorBounds(director);
  const rivalStanding = rivalStandingOf(content, state);
  const settlingIn = new Set<string>();
  const members: DirectorMemberFact[] = state.band.map((m) => {
    const char = content.characters[m.character];
    const inst = content.instruments[m.instrument];
    const { mood, reasons, dislikesInBand, neglected, settling } = memberMoodOf(
      content,
      state,
      m.character,
      rivalStanding,
    );
    if (settling) settlingIn.add(m.character);
    return {
      character: m.character,
      name: char?.name ?? m.character,
      instrument: m.instrument,
      instrumentName: inst?.name ?? m.instrument,
      mood,
      reasons,
      caresAbout: [...(char?.personality?.caresAbout ?? [])],
      dislikesInBand,
      neglected,
    };
  });
  const bands = director?.scoreBands ?? DEFAULT_SCORE_BANDS;
  const scores: DirectorScoreFact[] = (director?.scores ?? []).map((id) => {
    const stat = content.stats.find((s) => s.id === id);
    return { stat: id, name: stat?.name ?? id, band: scoreBand(statValue(content, state, id), bands) };
  });
  const canDepart = bounds.maxLeaves > 0 && state.band.length > bounds.minBand;
  // Members still settling in never leave or get poached (#608).
  const leave = canDepart ? state.band.map((m) => m.character).filter((c) => !settlingIn.has(c)) : [];
  const poach =
    canDepart && rivalStanding === 'behind'
      ? members.filter((m) => m.mood === 'unhappy' && !settlingIn.has(m.character)).map((m) => m.character)
      : [];
  const days = content.weeks?.unit === 'days';
  const leftRecently = (character: string) => {
    const left = state.stamps?.left?.[character];
    if (!left) return false;
    return days ? (state.day ?? 0) - (left.day ?? 0) < REJOIN_DAYS : false;
  };
  const join =
    bounds.maxJoins > 0
      ? (director?.recruitable ?? [])
          .filter(
            (r) =>
              !state.band.some((m) => m.character === r.character) &&
              !leftRecently(r.character) &&
              playsOf(content, r.character, r.instrument) !== undefined &&
              allHold(content, state, r.when),
          )
          .map((r) => ({
            character: r.character,
            instrument: r.instrument,
            name: content.characters[r.character]?.name ?? r.character,
            instrumentName: content.instruments[r.instrument]?.name ?? r.instrument,
          }))
      : [];
  const swings = scores.map(({ stat, name }) => ({ stat, name }));
  return {
    week,
    bandSize: state.band.length,
    members,
    rivalStanding,
    scores,
    legalMoves: { leave, poach, join, swings },
    bounds,
    seed: seedForWeek(state.weekSeed ?? 1, week),
  };
}
