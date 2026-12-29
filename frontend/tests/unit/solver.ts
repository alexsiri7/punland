import {
  type Command,
  type Condition,
  type Content,
  type GameEvent,
  type GameState,
  goalTree,
  isGoalOpen,
} from '../../src/domain';
import { completedFinalAct } from '../../src/presentation/ui/credits';
import { allHold, apply, isPresent, isUnlocked, offers } from '../../src/rules';

/**
 * Generic no-AI act solver over the pure game rules.
 *
 * Searches only moves a player can make when the AI is off or unavailable: hotspot interactions,
 * item uses and combinations, world/map travel, conversation choices, prompts, offline offers,
 * song picks, and running in rooms watched by `ran`. AI-only commands (`trigger`, `show`, `gifts`,
 * `heard`, `dev*`) are never issued.
 *
 * What this solver does NOT do:
 * - wait on the town clock for routine characters to arrive;
 * - solve boards or puzzles as a human would (string boards are solved from their own `links`,
 *   and optional overlays such as the complaints corkboard are closed);
 * - guarantee the shortest path in large acts (only acts solved in the initial BFS phase are
 *   guaranteed shortest; larger acts return a working, replayable path).
 */

/** One player action: usually a single command, or `select` then `activate` for an item use. */
export type Move = readonly Command[];

export interface Played {
  state: GameState;
  events: GameEvent[];
  ended: boolean;
}

export interface SolveOptions {
  /** Maximum move expansions before giving up with `reason: 'budget'` (default 30_000). */
  budget?: number;
  /** Phase A initial full-state BFS expansion limit (default 1_000). */
  bfsFirst?: number;
  /** Phase C stall-recovery full-state BFS expansion limit (default 5_000). */
  bfsStall?: number;
}

export interface SolveSuccess {
  solved: true;
  path: Move[];
  state: GameState;
  expansions: number;
}

export interface SolveFailure {
  solved: false;
  reason: 'stuck' | 'budget';
  openGoals: string[];
  path: Move[];
  state: GameState;
  rooms: string[];
  expansions: number;
}

export type SolveResult = SolveSuccess | SolveFailure;

const WALK_TICK_MS = 4_000;
const MAX_AUTO_STEPS = 3_000;
const DEFAULT_BUDGET = 30_000;
const DEFAULT_BFS_FIRST = 1_000;
const DEFAULT_BFS_STALL = 5_000;

/**
 * Applies `move` and then everything that plays automatically (walks, cutscene waits, boards,
 * naming the band, and the game's own null-AI fallbacks). Stops as soon as the act changes.
 */
export function play(content: Content, from: GameState, move: Move): Played {
  const events: GameEvent[] = [];
  let state = from;
  let actChanged = false;

  const step = (current: GameState, command: Command): GameState => {
    const result = apply(content, current, command);
    events.push(...result.events);
    if (result.events.some((e) => e.type === 'actStarted')) actChanged = true;
    return result.state;
  };

  for (const command of move) {
    if (actChanged) break;
    state = step(state, command);
    for (let i = 0; i < MAX_AUTO_STEPS && !actChanged; i++) {
      const prev = state;
      if (state.walk && !state.cue) {
        state = step(state, { type: 'tick', dtMs: WALK_TICK_MS });
      } else if (state.cue) {
        state = step(state, { type: 'skip' });
      } else if (state.weekClosing) {
        state = step(
          state,
          state.weekClosing.status === 'asking'
            ? { type: 'weekDirected', week: state.weekClosing.week, proposal: null }
            : { type: 'dismissWeekResults' },
        );
      } else if (state.composing?.asked) {
        state = step(state, { type: 'songComposed', lines: null });
      } else if (state.board) {
        state = step(state, { type: 'closeBoard' });
      } else if (state.article) {
        state = step(state, { type: 'closeArticle' });
      } else if (state.complaintsBoard) {
        state = step(state, { type: 'closeComplaintsBoard' });
      } else if (state.namingBand) {
        state = step(state, { type: 'setBandName', name: 'The Solvers' });
      } else if (state.arrangingBand) {
        state = step(state, { type: 'closeBandLineup' });
      } else if (state.connecting) {
        state = settleStrings(state, step, () => actChanged);
      } else {
        break;
      }
      if (state === prev) break;
    }
  }

  return {
    state,
    events,
    ended: actChanged || completedFinalAct({ content, state }) !== null,
  };
}

function settleStrings(
  from: GameState,
  step: (s: GameState, c: Command) => GameState,
  stopped: () => boolean,
): GameState {
  let state = from;
  const board = state.connecting;
  if (!board) return state;
  if (board.solved) return step(state, { type: 'closeStrings' });
  if (board.telling && !board.telling.lines) return step(state, { type: 'storyTold', lines: null });
  if (board.cards) {
    if (board.missing?.length) return step(state, { type: 'closeStrings' });
    for (const [a, b] of [...(board.strung ?? [])]) {
      if (stopped()) return state;
      state = step(state, { type: 'tieString', a, b });
    }
    for (const card of board.cards) {
      const photos = board.links.flatMap(([x, y]) => (x === card.id ? [y] : y === card.id ? [x] : []));
      for (let k = 1; k < photos.length; k++) {
        if (stopped()) return state;
        state = step(state, { type: 'tieString', a: photos[k - 1]!, b: photos[k]! });
      }
    }
    if (stopped()) return state;
    const beforeTell = state;
    state = step(state, { type: 'tellStory' });
    if (state === beforeTell) state = step(state, { type: 'closeStrings' });
    return state;
  }
  for (let idx = 0; idx < board.links.length; idx++) {
    if (stopped() || !state.connecting) return state;
    if (!state.connecting.tied.includes(idx)) {
      const [a, b] = board.links[idx]!;
      state = step(state, { type: 'tieString', a, b });
    }
  }
  if (!stopped() && state.connecting && !state.connecting.solved) {
    state = step(state, { type: 'closeStrings' });
  }
  return state;
}

/** The no-AI moves available to the player in `state`. */
export function playerMoves(content: Content, state: GameState): Move[] {
  if (state.choosing) {
    const node = content.conversations[state.choosing.conversation]?.nodes[state.choosing.node];
    if (node?.type !== 'choice') return [];
    return node.options
      .filter((option) => allHold(content, state, option.when))
      .map((_, option): Move => [{ type: 'choose', option }]);
  }

  if (state.prompting) {
    return state.prompting.options.map((_, option): Move => [{ type: 'answer', option }]);
  }

  if (state.composing) {
    const { composing } = state;
    const room = content.rooms[state.room];
    for (const memory of composing.candidates) {
      if (composing.picks.includes(memory)) continue;
      if (composing.memories) return [[{ type: 'songPick', memory }]];
      const hotspot = room?.hotspots.find((h) => h.memory === memory);
      if (hotspot) return [[{ type: 'activate', hotspot: hotspot.id }]];
    }
    return [];
  }

  if (state.talking !== undefined) {
    const character = state.talking;
    const out: Move[] = [];
    for (const offer of offers(content, state, character)) {
      if (offer.kind === 'hint') continue;
      if (offer.kind === 'show') {
        out.push([{ type: 'offer', character, item: offer.item }]);
      } else if (offer.kind === 'deal') {
        out.push([
          {
            type: 'offer',
            character,
            deal: offer.deal,
            action: offer.action,
            ...(offer.choice !== undefined && { choice: offer.choice }),
          },
        ]);
      } else {
        out.push([{ type: 'offer', character, trigger: offer.trigger }]);
      }
    }
    out.push([{ type: 'leave' }]);
    return out;
  }

  const room = content.rooms[state.room];
  if (!room) return [];

  const out: Move[] = [];
  const carried = state.inventory.carried;
  for (const hotspot of room.hotspots) {
    if (hotspot.memory !== undefined || !isPresent(content, state, hotspot)) continue;
    if (state.selected === null) {
      out.push([{ type: 'activate', hotspot: hotspot.id }]);
    } else {
      out.push([{ type: 'select', item: null }, { type: 'activate', hotspot: hotspot.id }]);
    }
    const character = 'entity' in hotspot.target ? content.characters[hotspot.target.entity] : undefined;
    const takes = new Set<string>([
      ...hotspot.interactions.flatMap((interaction) => (interaction.item ? [interaction.item] : [])),
      ...(character?.triggers ?? []).flatMap((trigger) => (trigger.useItem ? [trigger.useItem] : [])),
      ...(character?.deals ?? []).flatMap((deal) => deal.show ?? []),
    ]);
    for (const item of carried) {
      if (takes.has(item)) {
        out.push([{ type: 'select', item }, { type: 'activate', hotspot: hotspot.id }]);
      }
    }
  }

  for (const item of carried) {
    const def = content.items[item];
    if (def?.onUse?.length) out.push([{ type: 'useItem', item }]);
    for (const use of def?.uses ?? []) {
      if (carried.includes(use.item)) out.push([{ type: 'combine', item: use.item, on: item }]);
    }
  }

  for (const world of content.worlds) {
    if (world.id !== room.world && isUnlocked(content, state, world)) {
      out.push([{ type: 'enterWorld', world: world.id }]);
    }
  }

  out.push([{ type: 'openWorldMap' }]);

  if (hasRanWatch(content, state.room)) {
    for (const hotspot of room.hotspots.slice(0, 6)) {
      out.push([{ type: 'walk', to: hotspot.walkTo, run: true }]);
    }
  }

  return out;
}

/**
 * Searches for a no-AI sequence of moves from `start` that finishes the current act.
 *
 * Phase A runs full-state BFS up to `bfsFirst` expansions (solving short acts by shortest path).
 * Phase B runs greedy place-BFS from the current state, committing to the best move that yields a
 * newly seen story fact.
 * Phase C runs full-state BFS up to `bfsStall` expansions when Phase B stalls, stopping at the
 * first new fact or newly holding condition gate before returning to Phase B.
 */
export function solve(content: Content, start: GameState, options: SolveOptions = {}): SolveResult {
  const budget = options.budget ?? DEFAULT_BUDGET;
  const bfsFirst = options.bfsFirst ?? DEFAULT_BFS_FIRST;
  const bfsStall = options.bfsStall ?? DEFAULT_BFS_STALL;

  if (completedFinalAct({ content, state: start }) !== null) {
    return { solved: true, path: [], state: start, expansions: 0 };
  }

  const gates = gatesOf(content);
  const holding = (state: GameState): string[] =>
    gates.flatMap(([key, when]) => (allHold(content, state, when) ? [`G:${key}`] : []));

  const seen = new Set<string>([...atoms(start), ...holding(start)]);
  const bestStats = new Map<string, number>(Object.entries(start.stats));
  const path: Move[] = [];
  let current = start;
  let expansions = 0;
  let frontierRooms: string[] = [start.room];

  const fail = (reason: 'stuck' | 'budget'): SolveFailure => ({
    solved: false,
    reason,
    openGoals: leafOpenGoals(content, current),
    path,
    state: current,
    rooms: frontierRooms,
    expansions,
  });

  const novel = (state: GameState): number => {
    const fresh = atoms(state).filter((atom) => !seen.has(atom));
    const statUp = Object.entries(state.stats).some(([k, v]) => v > (bestStats.get(k) ?? 0));
    if (fresh.some((a) => a.startsWith('g:'))) return 100;
    if (fresh.some((a) => a.startsWith('+:'))) return 50;
    if (fresh.some((a) => !/^(day|pend|week):/.test(a))) return 10;
    if (fresh.length > 0) return 2;
    if (statUp) return 1;
    return 0;
  };

  interface SearchNode {
    state: GameState;
    path: Move[];
  }

  const bfs = (
    from: GameState,
    max: number,
    stopNovel: boolean,
  ): (SearchNode & { win: boolean }) | null => {
    const queue: SearchNode[] = [{ state: from, path: [] }];
    const been = new Set<string>([spot(from) + storySig(from)]);
    const rooms = new Set<string>([from.room]);
    const limit = Math.min(expansions + max, budget);

    for (let i = 0; i < queue.length && expansions < limit; i++) {
      const node = queue[i]!;
      for (const move of playerMoves(content, node.state)) {
        if (expansions >= limit) break;
        expansions++;
        const played = play(content, node.state, move);
        const nextPath = [...node.path, move];
        if (played.ended) return { state: played.state, path: nextPath, win: true };
        const key = spot(played.state) + storySig(played.state);
        if (been.has(key)) continue;
        been.add(key);
        rooms.add(played.state.room);
        if (stopNovel) {
          if (novel(played.state) > 0) return { state: played.state, path: nextPath, win: false };
          if (holding(played.state).some((g) => !seen.has(g))) {
            return { state: played.state, path: nextPath, win: false };
          }
        }
        queue.push({ state: played.state, path: nextPath });
      }
    }

    if (!stopNovel) frontierRooms = [...rooms].sort();
    return null;
  };

  const commit = (node: SearchNode): void => {
    path.push(...node.path);
    current = node.state;
    for (const fact of [...atoms(current), ...holding(current)]) seen.add(fact);
    for (const [stat, value] of Object.entries(current.stats)) {
      if (value > (bestStats.get(stat) ?? 0)) bestStats.set(stat, value);
    }
  };

  const first = bfs(start, bfsFirst, false);
  if (first) {
    return { solved: true, path: first.path, state: first.state, expansions };
  }

  while (expansions < budget) {
    const queue: SearchNode[] = [{ state: current, path: [] }];
    const places = new Set<string>([spot(current)]);
    const rooms = new Set<string>([current.room]);
    let pick: (SearchNode & { score: number }) | null = null;

    outer: for (let i = 0; i < queue.length && expansions < budget; i++) {
      const node = queue[i]!;
      for (const move of playerMoves(content, node.state)) {
        if (expansions >= budget) break outer;
        expansions++;
        const played = play(content, node.state, move);
        const nextPath = [...node.path, move];
        if (played.ended) {
          path.push(...nextPath);
          return { solved: true, path, state: played.state, expansions };
        }
        const value = novel(played.state);
        if (value > 0) {
          const score = value - nextPath.length * 0.01;
          if (!pick || score > pick.score) pick = { state: played.state, path: nextPath, score };
          if (value >= 10) break outer;
          continue;
        }
        const place = spot(played.state);
        if (!places.has(place)) {
          places.add(place);
          rooms.add(played.state.room);
          queue.push({ state: played.state, path: nextPath });
        }
      }
    }

    frontierRooms = [...rooms].sort();
    if (pick) {
      commit(pick);
      continue;
    }
    if (expansions >= budget) return fail('budget');

    const recovered = bfs(current, bfsStall, true);
    if (!recovered) return fail(expansions >= budget ? 'budget' : 'stuck');
    if (recovered.win) {
      path.push(...recovered.path);
      return { solved: true, path, state: recovered.state, expansions };
    }
    commit(recovered);
  }

  return fail('budget');
}

/** Human-readable summary of a solver result, naming open goals and the frontier on failure. */
export function explain(result: SolveResult): string {
  if (result.solved) {
    return `solved act ${result.state.act} in ${result.path.length} moves (${result.expansions} expansions)`;
  }
  const tail = result.path.slice(-10).map((move) => move.map((c) => JSON.stringify(c)).join(' -> '));
  return [
    `solver failed (${result.reason}) in act "${result.state.act}" after ${result.expansions} expansions`,
    `open goals: ${result.openGoals.length > 0 ? result.openGoals.join(', ') : '(none)'}`,
    `room: ${result.state.room}`,
    `carried: ${result.state.inventory.carried.length > 0 ? result.state.inventory.carried.join(', ') : '(none)'}`,
    `reachable rooms: ${result.rooms.length > 0 ? result.rooms.join(', ') : '(none)'}`,
    `last ${tail.length} moves:`,
    ...tail.map((line) => `  ${line}`),
  ].join('\n');
}

function leafOpenGoals(content: Content, state: GameState): string[] {
  const act = content.acts.find((a) => a.id === state.act);
  if (!act) return [];
  const open = goalTree(act).filter((placed) => isGoalOpen(state, placed));
  return open
    .filter((placed) => !open.some((other) => other.above.includes(placed.goal)))
    .map((placed) => placed.goal.id);
}

function atoms(state: GameState): string[] {
  const out: string[] = [];
  for (const [k, v] of Object.entries(state.flags)) out.push(`f:${k}=${v}`);
  for (const item of state.inventory.carried) out.push(`i:${item}`);
  for (const item of state.worn ?? []) out.push(`w:${item}`);
  for (const item of state.inventory.pickedUp) out.push(`p:${item}`);
  for (const goal of state.goals) out.push(`g:${goal}`);
  for (const goal of state.addedGoals) out.push(`+:${goal}`);
  for (const fired of state.fired) out.push(`t:${fired}`);
  for (const stated of state.stated ?? []) out.push(`s:${stated}`);
  for (const known of state.known ?? []) out.push(`k:${known}`);
  for (const asked of state.asked ?? []) out.push(`q:${asked}`);
  for (const room of state.visited) out.push(`v:${room}`);
  for (const name of state.named ?? []) out.push(`n:${name}`);
  for (const watch of state.watched ?? []) out.push(`W:${watch}`);
  for (const material of state.journey.gathered) out.push(`m:${material}`);
  for (const member of state.band) out.push(`b:${member.character}:${member.instrument}`);
  for (const [id, met] of Object.entries(state.met)) {
    if (met.how === 'talked') out.push(`T:${id}`);
  }
  if (state.bandName) out.push('bandNamed');
  out.push(
    `day:${state.day ?? 0}`,
    `week:${state.week ?? 0}`,
    `pend:${state.dayPending ?? ''}`,
    `songs:${Math.min(state.songsWritten, 3)}`,
    `act:${state.act}`,
  );
  return out;
}

function storySig(state: GameState): string {
  return atoms(state).sort().join('|') + JSON.stringify(state.stats);
}

function spot(state: GameState): string {
  return [
    state.room,
    `${state.choosing?.conversation ?? ''}/${state.choosing?.node ?? ''}`,
    state.talking ?? '',
    state.prompting?.text ?? '',
    state.composing?.picks.length ?? '',
    state.back?.room ?? '',
  ].join('|');
}

function usesConditionKey(conditions: readonly Condition[], key: 'ran' | 'world'): boolean {
  return conditions.some((condition) => {
    if (key in condition) return true;
    if ('not' in condition) return usesConditionKey([condition.not], key);
    if ('any' in condition) return usesConditionKey(condition.any, key);
    return false;
  });
}

function hasRanWatch(content: Content, room: string): boolean {
  const matches = (conditions: readonly Condition[]): boolean =>
    conditions.some((condition) => {
      if ('ran' in condition) return condition.ran === room;
      if ('not' in condition) return matches([condition.not]);
      if ('any' in condition) return matches(condition.any);
      return false;
    });
  return content.watches.some((watch) => matches(watch.when));
}

/** Every distinct `when`/`presentWhen` condition list outside `chats` and `presets`, skipping `ran` and `world`. */
function gatesOf(content: Content): [string, readonly Condition[]][] {
  const all = new Map<string, readonly Condition[]>();
  const walk = (value: unknown): void => {
    if (Array.isArray(value)) {
      for (const item of value) walk(item);
    } else if (value !== null && typeof value === 'object') {
      for (const [key, child] of Object.entries(value)) {
        if ((key === 'when' || key === 'presentWhen') && Array.isArray(child) && child.length > 0) {
          const conditions = child as readonly Condition[];
          if (!usesConditionKey(conditions, 'ran') && !usesConditionKey(conditions, 'world')) {
            all.set(JSON.stringify(conditions), conditions);
          }
        }
        walk(child);
      }
    }
  };
  for (const [key, value] of Object.entries(content)) {
    if (key !== 'chats' && key !== 'presets') walk(value);
  }
  return [...all];
}
