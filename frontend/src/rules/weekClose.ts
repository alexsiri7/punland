import {
  type Content,
  fallbackDirector,
  type GameState,
  rankOf,
  validateDirectorProposal,
  type WeekDirectorProposal,
  type WeekResult,
} from '../domain';
import { gatherDirectorInput } from './band';

/**
 * What closing `week` brings (#570, #571): the director's proposal if it is valid, else the seeded
 * fallback, or a stock line in a game without a director. The news may still hold `{band}`.
 */
export function decideWeek(
  content: Content,
  state: GameState,
  week: number,
  proposal: WeekDirectorProposal | null,
): Pick<WeekResult, 'moves' | 'news' | 'source'> {
  const director = content.weeks?.director;
  if (!director) return { moves: [], news: ['Another week in Punland is in the books.'], source: 'content' };
  const input =
    state.weekClosing?.status === 'asking' ? state.weekClosing.input : gatherDirectorInput(content, state, week);
  const checked = validateDirectorProposal(input, proposal, director.news);
  if (checked.valid) return { moves: checked.moves, news: checked.news, source: 'ai' };
  const { moves, news } = fallbackDirector(input, director.news);
  return { moves, news, source: 'fallback' };
}

/** What the Show Night recap tells of. */
export interface ShowNightFacts {
  /** The line of the band's new song the crowd remembers; null when they played no fresh song. */
  freshSongLine: string | null;
  streetBuzz: number;
  looks: number;
  bandSize: number;
  climbed: boolean;
}

/** The `looks` from which fans queue for a selfie. */
const SELFIE_LOOKS = 70;
/** The band size that fills the stage. */
const FULL_BAND = 3;

/**
 * The Show Night recap: indirect story beats that never show a digit or a stat. They may hold `{band}`.
 * The lines are story, so they belong in `content/weeks.json`; that needs a schema change and
 * Annie's support for it first (#1074).
 */
export function showNightRecap({ freshSongLine, streetBuzz, looks, bandSize, climbed }: ShowNightFacts): string[] {
  const recap: string[] = [];
  if (freshSongLine !== null) {
    recap.push(
      freshSongLine && !/\d/.test(freshSongLine)
        ? `The crowd caught onto your new song and sang back "${freshSongLine}".`
        : 'The crowd caught onto your fresh song by the second chorus.',
    );
  }
  if (streetBuzz > 0) recap.push('Folk who caught you busking on the High Street packed out the basement.');
  if (looks >= SELFIE_LOOKS) {
    recap.push('A queue formed by the stage after the set—everyone wanted a selfie with {band}.');
  }
  if (bandSize >= FULL_BAND) recap.push('{band} filled the basement stage—proper headliner energy.');
  if (climbed) recap.push('Word spread fast—{band} climbed the Punland Charts tonight.');
  return recap;
}

/**
 * Whether the player stands higher on the director's chart `after` the week's effects than `before`
 * them, or than when they last looked at it.
 */
export function climbedChart(content: Content, before: GameState, after: GameState): boolean {
  const id = content.weeks?.director?.ranking;
  const ranking = id !== undefined && Object.hasOwn(content.rankings, id) ? content.rankings[id] : undefined;
  if (!ranking) return false;
  const was = rankOf(content, before, ranking).find((p) => p.entry.player);
  const is = rankOf(content, after, ranking).find((p) => p.entry.player);
  if (!was || !is) return false;
  const lastSeen = before.lastPlaces?.[ranking.id]?.[was.entry.id];
  return is.place < was.place || (lastSeen !== undefined && is.place < lastSeen);
}
