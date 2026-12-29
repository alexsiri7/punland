import { bandHolds } from './band';
import { agoHolds } from './clock';
import { type Condition, type Content, goalTree, type PlacedGoal, type Ranking, type RankingEntry } from './content';
import { isGoalShown, type GameState } from './state';
import { highestOf, statAmount, statValue } from './stats';
import { isDayOver, isShowNight } from './weeks';

/** An entry of a ranking, placed: 1 is the top. */
export interface Placed {
  entry: RankingEntry;
  /** Display name from the score row in force, or `entry.name` if that row gives none (schema 1.54, #541). */
  name: string;
  score: number;
  place: number;
}

/**
 * The ranking's entries in order (progress spec, "Rankings"): by score, highest first, a tie
 * going to the entry listed first. An entry's score is its first score row whose conditions hold;
 * an entry none of whose rows holds is not on the chart.
 */
export function rankOf(content: Content, state: GameState, ranking: Ranking): Placed[] {
  const scored = ranking.entries.flatMap((entry) => {
    const row = entry.score.find(({ when }) => allHold(content, state, when));
    return row ? [{ entry, name: row.name ?? entry.name, score: statAmount(content, state, row.value) }] : [];
  });
  // Array sort is stable: a tie keeps the order the entries are listed in.
  return scored.sort((a, b) => b.score - a.score).map((placed, i) => ({ ...placed, place: i + 1 }));
}

export function placeOf(
  content: Content,
  state: GameState,
  ranking: Ranking,
  entry: (e: RankingEntry) => boolean,
): number | undefined {
  return rankOf(content, state, ranking).find((placed) => entry(placed.entry))?.place;
}

/** Each ranking's placed entry ids in order (1st first), for the backend's `rank` conditions. */
export function rankingsOf(content: Content, state: GameState): Record<string, string[]> {
  return Object.fromEntries(
    Object.values(content.rankings).map((ranking) => [
      ranking.id,
      rankOf(content, state, ranking).map(({ entry }) => entry.id),
    ]),
  );
}

/** The goal in the current act's tree, or undefined if not in the current act. */
function placedGoal(content: Content, state: GameState, goal: string): PlacedGoal | undefined {
  const act = content.acts.find((a) => a.id === state.act);
  return act ? goalTree(act).find((placed) => placed.goal.id === goal) : undefined;
}

/**
 * Whether `condition` holds in `state`. `world` is the world the player is in, for `world`
 * conditions; the content validators keep those in items' `onUse`, the one place that passes it.
 */
export function holds(content: Content, state: GameState, condition: Condition, world: string | null = null): boolean {
  if ('has' in condition) return state.inventory.carried.includes(condition.has);
  if ('pickedUp' in condition) return state.inventory.pickedUp.includes(condition.pickedUp);
  if ('wearing' in condition) return (state.worn ?? []).includes(condition.wearing);
  if ('gathered' in condition) return state.journey.gathered.includes(condition.gathered);
  if ('flag' in condition) return state.flags[condition.flag] === (condition.is ?? true);
  if ('stat' in condition) return statValue(content, state, condition.stat) >= statAmount(content, state, condition.atLeast);
  if ('highest' in condition) return highestOf(content, state, condition.among, condition.tie) === condition.highest;
  if ('act' in condition) return state.act === condition.act;
  // A goal reached in an act that is over still counts (#479).
  if ('goal' in condition) return state.goals.includes(condition.goal) || (state.pastGoals ?? []).includes(condition.goal);
  if ('shown' in condition) {
    if ((state.pastGoals ?? []).includes(condition.shown)) return true;
    const placed = placedGoal(content, state, condition.shown);
    return placed !== undefined && isGoalShown(state, placed);
  }
  if ('visited' in condition) return state.visited.includes(condition.visited);
  if ('world' in condition) return condition.world === world;
  if ('known' in condition) return (state.known ?? []).includes(condition.known);
  if ('named' in condition) {
    // As domain/names.ts isNamed: no `stranger` description, or the name was heard.
    const c = Object.hasOwn(content.characters, condition.named) ? content.characters[condition.named] : undefined;
    return !c?.stranger || (state.named ?? []).includes(condition.named);
  }
  if ('talked' in condition) {
    return Object.hasOwn(state.met, condition.talked) && state.met[condition.talked]!.how === 'talked';
  }
  if ('inBand' in condition || 'bandHas' in condition || 'bandSize' in condition) {
    return bandHolds(content, state.band, condition);
  }
  if ('bandNamed' in condition) {
    return typeof state.bandName === 'string' && state.bandName.trim().length > 0;
  }
  if ('songs' in condition) {
    const n = state.songsWritten;
    const { atLeast = 0, atMost = Infinity } = condition.songs;
    return n >= atLeast && n <= atMost;
  }
  if ('rank' in condition) {
    const ranking = Object.hasOwn(content.rankings, condition.rank) ? content.rankings[condition.rank] : undefined;
    const place = ranking && placeOf(content, state, ranking, (e) => e.id === condition.entry);
    return place !== undefined && place <= condition.atMost;
  }
  if ('ago' in condition) {
    // A goal already visible from the start of the game has no explicit stamp: treat it as shown at step 0.
    const fallback =
      'shown' in condition.ago &&
      state.stamps?.shown?.[condition.ago.shown] === undefined &&
      holds(content, state, { shown: condition.ago.shown }, world)
        ? {
            step: 0,
            week: 0,
            day: 0,
            stats: Object.fromEntries(content.stats.flatMap((s) => (s.sumOf ? [] : [[s.id, s.start]]))),
          }
        : undefined;
    return agoHolds(content, state, condition.ago, condition.steps, condition.of, fallback);
  }
  if ('week' in condition) {
    const w = state.week ?? 0;
    const { atLeast = 0, atMost = Infinity } = condition.week;
    return w >= atLeast && w <= atMost;
  }
  if ('day' in condition) {
    const d = state.day ?? 0;
    const { atLeast = 0, atMost = Infinity } = condition.day;
    return d >= atLeast && d <= atMost;
  }
  if ('showNight' in condition) return isShowNight(content, state);
  if ('dayOver' in condition) return isDayOver(state);
  if ('ran' in condition) return state.ran === condition.ran;
  if ('any' in condition) {
    if (condition.any.length === 0) throw new Error("invalid 'any' condition: it needs at least one condition");
    return condition.any.some((c) => holds(content, state, c, world));
  }
  return !holds(content, state, condition.not, world);
}

/** Whether every condition holds, for `world` conditions in `world`. */
export function allHold(
  content: Content,
  state: GameState,
  conditions: readonly Condition[] | undefined,
  world: string | null = null,
): boolean {
  return conditions?.every((condition) => holds(content, state, condition, world)) ?? true;
}

/** `{act}` or `{not: {act}}`: a condition on which act is being played. */
export function isActCondition(condition: Condition): boolean {
  const keys = Object.keys(condition);
  if (keys.length === 1 && keys[0] === 'act') return true;
  if (keys.length !== 1 || keys[0] !== 'not') return false;
  const inner = (condition as { not: unknown }).not;
  return typeof inner === 'object' && inner !== null && Object.keys(inner).length === 1 && 'act' in inner;
}

function canonicalJson(value: unknown): string {
  if (Array.isArray(value)) return `[${value.map(canonicalJson).join(',')}]`;
  if (value !== null && typeof value === 'object') {
    const obj = value as Record<string, unknown>;
    const keys = Object.keys(obj)
      .filter((k) => obj[k] !== undefined)
      .sort();
    return `{${keys.map((k) => `${JSON.stringify(k)}:${canonicalJson(obj[k])}`).join(',')}}`;
  }
  return JSON.stringify(value);
}

const UTF8 = new TextEncoder();

/**
 * Stable 8-hex-digit id (32-bit FNV-1a over canonical UTF-8 JSON) for a condition list (#547).
 * Survives inserting, reordering and rewording lines on a character sheet, and matches
 * `condition_id` in `backend/src/punland_api/facts.py`.
 */
export function conditionId(when: readonly Condition[]): string {
  let hash = 0x811c9dc5;
  for (const byte of UTF8.encode(canonicalJson(when))) {
    hash = Math.imul(hash ^ byte, 0x01000193) >>> 0;
  }
  return hash.toString(16).padStart(8, '0');
}
