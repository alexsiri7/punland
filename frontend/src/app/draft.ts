import type { BandMember, Condition, Content, GameState } from '../domain';
import { bandHolds, goalTree, highestOf, newGame, playsOf, statAmount, statValue } from '../domain';
import { allHold } from '../rules';

/**
 * A Play from Annie (scenes spec, "Playing a draft"): the author's draft and where to start,
 * carried in the page's fragment as `#draft=<base64url of deflate-raw JSON>`. The fragment never
 * reaches a server or a Referer, and nothing is fetched from Annie: the game checks the draft's
 * files as it checks any bundle, and draws it with this site's models.
 */
export const DRAFT_KEY = 'draft';

/**
 * Where a draft starts: a new game in `room`, beginning with its onStart reaction `cutscene`, or
 * in a conversation with the character `talk`, when given.
 */
export interface DraftStart {
  room: string;
  cutscene?: number;
  talk?: string;
}

export interface Draft {
  files: Record<string, unknown>;
  start: DraftStart;
}

export type DraftResult = { draft: Draft } | { problems: string[] };

/** The draft in a page's fragment (`location.hash`), or null when it carries none. */
export async function readDraft(hash: string): Promise<DraftResult | null> {
  const encoded = new URLSearchParams(hash.replace(/^#/, '')).get(DRAFT_KEY);
  if (encoded === null) return null;
  let json: unknown;
  try {
    json = JSON.parse(await inflate(fromBase64Url(encoded)));
  } catch {
    return { problems: ['the draft in this link is damaged: play it from Annie again'] };
  }
  return readDraftJson(json);
}

/** The fragment that carries `draft`, as Annie writes it. */
export async function draftFragment(draft: Draft): Promise<string> {
  return `#${DRAFT_KEY}=${toBase64Url(await deflate(JSON.stringify(draft)))}`;
}

function readDraftJson(json: unknown): DraftResult {
  if (!isObject(json) || !isObject(json.files)) return { problems: ['draft: has no files'] };
  const start = json.start;
  if (!isObject(start) || typeof start.room !== 'string') return { problems: ['draft start.room: must be a room id'] };
  const { cutscene } = start;
  if (cutscene !== undefined && !(Number.isInteger(cutscene) && (cutscene as number) >= 0))
    return { problems: ['draft start.cutscene: must be a whole number'] };
  const { talk } = start;
  if (talk !== undefined && typeof talk !== 'string') return { problems: ['draft start.talk: must be a character id'] };
  if (talk !== undefined && cutscene !== undefined) return { problems: ['draft start: a cutscene or a conversation, not both'] };
  return {
    draft: {
      files: json.files,
      start: {
        room: start.room,
        ...(cutscene === undefined ? {} : { cutscene: cutscene as number }),
        ...(talk === undefined ? {} : { talk }),
      },
    },
  };
}

/**
 * A new game of `content` placed where `start` says, or the problem with it: a room the content
 * hasn't, or a cutscene it hasn't in that room. A cutscene's start makes every condition of that
 * cutscene hold (scenes spec, "Playing a draft"), so it plays as it would in the game; one whose
 * conditions contradict each other is a problem.
 */
export function startState(content: Content, start: DraftStart): { state: GameState } | { problem: string } {
  const room = content.rooms[start.room];
  if (!room) return { problem: `draft start.room: "${start.room}" is not a room of this game` };
  if (start.cutscene !== undefined && room.onStart?.[start.cutscene] === undefined)
    return { problem: `draft start.cutscene: ${start.room} has no cutscene ${start.cutscene}` };
  if (start.talk !== undefined && content.characters[start.talk] === undefined)
    return { problem: `draft start.talk: "${start.talk}" is not a character of this game` };
  const game = newGame(content);
  const state: GameState = { ...game, room: start.room, at: { ...room.start }, visited: [start.room] };
  if (start.cutscene === undefined) return { state };
  const when = room.onStart![start.cutscene]!.when;
  const met = meeting(content, state, when ?? []);
  if (!allHold(content, met, when))
    return { problem: `draft start.cutscene: the conditions of ${start.room}'s cutscene ${start.cutscene} can't all hold at once` };
  return { state: met };
}

/**
 * `state` changed as little as it takes for every condition of `when` to hold, as if the player had
 * played that far: items in the bag, flags set, stats raised, goals reached or shown in their act,
 * rooms visited, knowledge given, musicians in the band, and the opposite for each `not`.
 * Conditions that contradict each other leave some unmet, which the caller checks.
 */
function meeting(content: Content, state: GameState, when: readonly Condition[]): GameState {
  const s: GameState = {
    ...state,
    inventory: { carried: [...state.inventory.carried], pickedUp: [...state.inventory.pickedUp] },
    journey: { ...state.journey, gathered: [...state.journey.gathered] },
    flags: { ...state.flags },
    stats: { ...state.stats },
    goals: [...state.goals],
    addedGoals: [...state.addedGoals],
    visited: [...state.visited],
    known: [...(state.known ?? [])],
    band: [...state.band],
    met: { ...state.met },
  };
  const wanted: { condition: Condition; holds: boolean }[] = [];
  const flatten = (condition: Condition, holds: boolean): void => {
    if ('not' in condition) flatten(condition.not, !holds);
    else wanted.push({ condition, holds });
  };
  when.forEach((c) => flatten(c, true));

  // The act first: goal conditions name goals of the act being played.
  const actOfGoal = (goal: string) => content.acts.find((a) => goalTree(a).some((p) => p.goal.id === goal));
  const playing = (act: string) => {
    if (s.act !== act) Object.assign(s, { act, goals: [], addedGoals: [] });
  };
  for (const { condition, holds } of wanted) {
    if ('act' in condition) {
      if (holds) playing(condition.act);
      else if (s.act === condition.act) {
        const other = content.acts.find((a) => a.id !== condition.act);
        if (other) playing(other.id);
      }
    }
  }
  const actNamed = wanted.some(({ condition, holds }) => holds && 'act' in condition);
  for (const { condition, holds } of wanted) {
    if (!actNamed && holds && ('goal' in condition || 'shown' in condition)) {
      const act = actOfGoal('goal' in condition ? condition.goal : condition.shown);
      if (act) playing(act.id);
    }
  }

  /** The stat made `to`: a sum of others through its first stat of its own, however deep. */
  const setStat = (id: string, to: number) => {
    let own = id;
    for (let stat = content.stats.find((x) => x.id === own); stat?.sumOf; stat = content.stats.find((x) => x.id === own)) own = stat.sumOf[0]!;
    s.stats[own] = (s.stats[own] ?? 0) + to - statValue(content, s, id);
  };
  const add = (list: string[], id: string) => {
    if (!list.includes(id)) list.push(id);
  };
  const drop = (list: string[], id: string) => {
    const i = list.indexOf(id);
    if (i >= 0) list.splice(i, 1);
  };
  // A musician joins as a `join` would, their raises with them.
  const join = (member: BandMember) => {
    s.band.push(member);
    for (const { stat, by } of playsOf(content, member.character, member.instrument)?.raises ?? []) {
      s.stats[stat] = (s.stats[stat] ?? 0) + by;
    }
  };
  const inBand = (character: string) => s.band.some((m) => m.character === character);
  // The band starts empty, so a `not inBand` or `not bandHas` holds as long as nobody it rules out joins.
  const keptOut = wanted.flatMap(({ condition, holds }) =>
    !holds && ('inBand' in condition || 'bandHas' in condition) ? [condition] : [],
  );
  /** Each character on each instrument they play, as content lists them, that may join. */
  const musicians = Object.values(content.characters)
    .flatMap((c) => (c.plays ?? []).map((plays): BandMember => ({ character: c.id, instrument: plays.instrument })))
    .filter((member) => !keptOut.some((condition) => bandHolds(content, [member], condition)));
  const playedAct = content.acts.find((a) => a.id === s.act);
  const placed = (goal: string) => (playedAct ? goalTree(playedAct).find((p) => p.goal.id === goal) : undefined);

  for (const { condition, holds } of wanted) {
    if ('has' in condition) {
      if (holds) {
        add(s.inventory.carried, condition.has);
        add(s.inventory.pickedUp, condition.has);
        s.met[condition.has] ??= { how: 'held', room: s.room };
      } else drop(s.inventory.carried, condition.has);
    } else if ('pickedUp' in condition) {
      if (holds) add(s.inventory.pickedUp, condition.pickedUp);
      else {
        drop(s.inventory.pickedUp, condition.pickedUp);
        drop(s.inventory.carried, condition.pickedUp);
      }
    } else if ('gathered' in condition) {
      (holds ? add : drop)(s.journey.gathered, condition.gathered);
    } else if ('flag' in condition) {
      const is = condition.is ?? true;
      if (holds) s.flags[condition.flag] = is;
      else if (s.flags[condition.flag] === is) {
        if (typeof is === 'boolean') s.flags[condition.flag] = !is;
        else delete s.flags[condition.flag];
      }
    } else if ('stat' in condition) {
      const now = statValue(content, s, condition.stat);
      const atLeast = statAmount(content, s, condition.atLeast);
      if (holds && now < atLeast) setStat(condition.stat, atLeast);
      else if (!holds && now >= atLeast) setStat(condition.stat, atLeast - 1);
    } else if ('highest' in condition) {
      // On a tie the stat listed first is highest: one listed before another beats it by drawing level.
      const { among } = condition;
      const at = among.indexOf(condition.highest);
      const value = (id: string) => statValue(content, s, id);
      if (holds) {
        const top = Math.max(...among.map((id, i) => (id === condition.highest ? -Infinity : value(id) + (i < at ? 1 : 0))));
        if (value(condition.highest) < top) setStat(condition.highest, top);
      } else if (highestOf(content, s, among) === condition.highest) {
        const rival = among.find((id) => id !== condition.highest)!;
        setStat(rival, value(condition.highest) + (among.indexOf(rival) < at ? 0 : 1));
      }
    } else if ('goal' in condition) {
      (holds ? add : drop)(s.goals, condition.goal);
    } else if ('shown' in condition) {
      const goal = placed(condition.shown);
      if (holds) {
        // Shown: it and every hidden goal above it added, as an addGoal adds them.
        for (const g of goal ? [...goal.above, goal.goal] : []) if (g.hidden) add(s.addedGoals, g.id);
      } else {
        drop(s.goals, condition.shown);
        drop(s.addedGoals, condition.shown);
      }
    } else if ('visited' in condition) {
      (holds ? add : drop)(s.visited, condition.visited);
    } else if ('known' in condition) {
      (holds ? add : drop)(s.known!, condition.known);
    }
    // `act` is met above, the band below; `world` holds only in an item's onUse, never in a cutscene's `when`.
  }

  // The band after the rest, whatever order its conditions are written in: the musicians named first, each on an
  // instrument another condition asks for if they play one, then those for the instruments, then enough for its size.
  // It starts empty and nobody joins who isn't needed, so a band too big for an atMost can't be made smaller.
  const needed = wanted
    .flatMap(({ condition, holds }) => (holds && ('inBand' in condition || 'bandHas' in condition) ? [condition] : []))
    .sort((a, b) => Number('bandHas' in a) - Number('bandHas' in b));
  for (const condition of needed) {
    if (bandHolds(content, s.band, condition)) continue;
    const fits = musicians.filter((m) => !inBand(m.character) && bandHolds(content, [m], condition));
    const unmet = needed.filter((c) => c !== condition && !bandHolds(content, s.band, c));
    const found = fits.find((m) => unmet.some((c) => bandHolds(content, [m], c))) ?? fits[0];
    if (found) join(found);
  }
  let fewest = 0;
  for (const { condition, holds } of wanted) {
    if (!('bandSize' in condition)) continue;
    const { atLeast = 0, atMost } = condition.bandSize;
    if (holds) fewest = Math.max(fewest, atLeast);
    else if (atLeast === 0 && atMost !== undefined) fewest = Math.max(fewest, atMost + 1);
  }
  for (const member of musicians) {
    if (s.band.length >= fewest) break;
    if (!inBand(member.character)) join(member);
  }
  return s;
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

async function inflate(bytes: Uint8Array<ArrayBuffer>): Promise<string> {
  const stream = new Response(bytes).body!.pipeThrough(new DecompressionStream('deflate-raw'));
  return new Response(stream).text();
}

async function deflate(text: string): Promise<Uint8Array> {
  const stream = new Response(text).body!.pipeThrough(new CompressionStream('deflate-raw'));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

function fromBase64Url(text: string): Uint8Array<ArrayBuffer> {
  const binary = atob(text.replace(/-/g, '+').replace(/_/g, '/'));
  return Uint8Array.from(binary, (c) => c.charCodeAt(0));
}

function toBase64Url(bytes: Uint8Array): string {
  let binary = '';
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
