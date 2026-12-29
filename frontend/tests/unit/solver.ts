import { type Command, type Content, type GameState, openLeafGoals } from '../../src/domain';
import { completedFinalAct } from '../../src/presentation/ui/credits';
import { allHold, apply, isPresent, isUnlocked, offers, triggersOf } from '../../src/rules';

/**
 * Generic no-AI act solver over the pure game rules.
 *
 * Searches only moves a player can make when the AI is off or unavailable: hotspot interactions,
 * item uses and combinations, world/map travel, conversation choices, prompts, offline offers,
 * and song picks. AI-only commands (`trigger`, `show`, `gifts`, `heard`, `dev*`) are never issued.
 *
 * What this solver does NOT do:
 * - backtrack between greedy commits;
 * - wait on the town clock for routine characters to arrive;
 * - track step-counted gates (`ago` in steps, step-based `showNight`, or `songs` counts above 3),
 *   because `steps` is omitted from state identity;
 * - solve boards or puzzles as a human would (string boards are solved from their own `links`,
 *   and optional overlays such as the complaints corkboard are closed);
 * - guarantee the shortest path in large acts (only acts solved in the initial BFS phase are
 *   guaranteed shortest; larger acts return a working, replayable path).
 */

/** One player action: usually a single command, or `select` then `activate` for an item use. */
export type Move = readonly Command[];

export interface Played {
  state: GameState;
  ended: boolean;
}

export interface SolveOptions {
  /** Maximum move expansions before giving up with `reason: 'budget'` (default 30_000). */
  budget?: number;
  /** Phase A initial full-state BFS expansion limit (default 1_000). */
  bfsFirst?: number;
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

/**
 * Applies `move` and then everything that plays automatically (walks, cutscene waits, boards,
 * naming the band, improv offline fallbacks, and the game's null-AI fallbacks). Stops as soon
 * as the act changes.
 */
export function play(content: Content, from: GameState, move: Move): Played {
  let state = from;
  let actChanged = false;

  const step = (current: GameState, command: Command): GameState => {
    const result = apply(content, current, command);
    if (result.events.some((e) => e.type === 'actStarted')) actChanged = true;
    return result.state;
  };

  const settle = (): void => {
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
        state = step(state, stringCommand(state.connecting));
      } else if (
        state.talking !== undefined &&
        state.improv &&
        !state.improv.fellBack &&
        hasImprovFallback(content, state.improv)
      ) {
        state = step(state, { type: 'fallback', character: state.talking });
      } else {
        break;
      }
      if (state === prev) break;
    }
  };

  if (move.length === 0) {
    settle();
  } else {
    for (const command of move) {
      if (actChanged) break;
      state = step(state, command);
      settle();
    }
  }

  return {
    state,
    ended: actChanged || completedFinalAct({ content, state }) !== null,
  };
}

function hasImprovFallback(content: Content, improv: NonNullable<GameState['improv']>): boolean {
  const conversation = Object.hasOwn(content.conversations, improv.conversation)
    ? content.conversations[improv.conversation]
    : undefined;
  const node = conversation?.nodes[improv.node];
  return node?.type === 'improv' && node.fallback !== undefined;
}

function stringCommand(board: NonNullable<GameState['connecting']>): Command {
  if (board.solved) return { type: 'closeStrings' };
  if (board.telling && !board.telling.lines) return { type: 'storyTold', lines: null };
  const strung = board.strung ?? [];
  const isStrung = (a: string, b: string) =>
    strung.some(([x, y]) => (x === a && y === b) || (x === b && y === a));
  if (board.cards) {
    if (board.missing?.length || !board.story || board.telling?.lines) return { type: 'closeStrings' };
    for (const card of board.cards) {
      const photos = board.links.flatMap(([x, y]) => (x === card.id ? [y] : y === card.id ? [x] : []));
      for (let k = 1; k < photos.length; k++) {
        const [a, b] = [photos[k - 1]!, photos[k]!];
        if (!isStrung(a, b)) return { type: 'tieString', a, b };
      }
    }
    if (board.pins.every((pin) => strung.some((pair) => pair.includes(pin.id)))) {
      return { type: 'tellStory' };
    }
    return { type: 'closeStrings' };
  }
  for (let idx = 0; idx < board.links.length; idx++) {
    if (board.tied.includes(idx)) continue;
    const [a, b] = board.links[idx]!;
    if (!isStrung(a, b)) return { type: 'tieString', a, b };
  }
  return { type: 'closeStrings' };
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
    out.push([{ type: 'activate', hotspot: hotspot.id }]);
    const character = 'entity' in hotspot.target ? content.characters[hotspot.target.entity] : undefined;
    const takes = new Set<string>([
      ...hotspot.interactions.flatMap((interaction) => (interaction.item ? [interaction.item] : [])),
      ...(character ? triggersOf(content, state, character.id) : []).flatMap((trigger) =>
        trigger.useItem ? [trigger.useItem] : [],
      ),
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

  return out;
}

/**
 * Searches for a no-AI sequence of moves from `start` that finishes the current act.
 *
 * Phase A runs full-state BFS up to `bfsFirst` expansions (solving short acts by shortest path).
 * Phase B runs greedy place-BFS from the current state, committing to the best move that yields a
 * newly seen story fact.
 * Phase C runs full-state BFS within the remaining `budget` when Phase B stalls, stopping at the
 * first new story fact before returning to Phase B.
 */
export function solve(content: Content, start: GameState, options: SolveOptions = {}): SolveResult {
  const budget = options.budget ?? DEFAULT_BUDGET;
  const bfsFirst = options.bfsFirst ?? DEFAULT_BFS_FIRST;

  const settled = play(content, start, []);
  if (settled.ended) {
    return { solved: true, path: [], state: settled.state, expansions: 0 };
  }

  const initial = settled.state;
  const seen = new Set<string>(atoms(initial));
  const bestStats = new Map<string, number>(Object.entries(initial.stats));
  const path: Move[] = [];
  let current = initial;
  let expansions = 0;
  let frontierRooms: string[] = [initial.room];

  const fail = (reason: 'stuck' | 'budget'): SolveFailure => {
    const act = content.acts.find((a) => a.id === current.act);
    return {
      solved: false,
      reason,
      openGoals: act ? openLeafGoals(act, current).map((g) => g.id) : [],
      path,
      state: current,
      rooms: frontierRooms,
      expansions,
    };
  };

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

  interface BfsResult {
    hit: (SearchNode & { win: boolean }) | null;
    exhausted: boolean;
    furthest: SearchNode;
  }

  const bfs = (from: GameState, max: number, stopNovel: boolean): BfsResult => {
    const queue: SearchNode[] = [{ state: from, path: [] }];
    const been = new Set<string>([spot(from) + storySig(from)]);
    const rooms = new Set<string>([from.room]);
    const limit = Math.min(expansions + max, budget);
    let furthest = queue[0]!;
    let truncated = false;

    for (let i = 0; i < queue.length; i++) {
      const node = queue[i]!;
      for (const move of playerMoves(content, node.state)) {
        if (expansions >= limit) {
          truncated = true;
          break;
        }
        expansions++;
        const played = play(content, node.state, move);
        const nextPath = [...node.path, move];
        if (played.ended) {
          return { hit: { state: played.state, path: nextPath, win: true }, exhausted: false, furthest };
        }
        const key = spot(played.state) + storySig(played.state);
        if (been.has(key)) continue;
        been.add(key);
        rooms.add(played.state.room);
        const nextNode: SearchNode = { state: played.state, path: nextPath };
        if (
          !stopNovel &&
          (played.state.goals.length > furthest.state.goals.length ||
            (played.state.goals.length === furthest.state.goals.length &&
              played.state.addedGoals.length > furthest.state.addedGoals.length))
        ) {
          furthest = nextNode;
        }
        if (stopNovel && novel(played.state) > 0) {
          return { hit: { ...nextNode, win: false }, exhausted: false, furthest };
        }
        queue.push(nextNode);
      }
      if (truncated) break;
    }

    if (!stopNovel) frontierRooms = [...rooms].sort();
    return { hit: null, exhausted: !truncated, furthest };
  };

  const commit = (node: SearchNode): void => {
    path.push(...node.path);
    current = node.state;
    for (const fact of atoms(current)) seen.add(fact);
    for (const [stat, value] of Object.entries(current.stats)) {
      if (value > (bestStats.get(stat) ?? 0)) bestStats.set(stat, value);
    }
  };

  const first = bfs(initial, bfsFirst, false);
  if (first.hit) {
    return { solved: true, path: first.hit.path, state: first.hit.state, expansions };
  }
  if (first.exhausted) {
    commit(first.furthest);
    return fail('stuck');
  }
  if (expansions >= budget) {
    commit(first.furthest);
    return fail('budget');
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

    const recovered = bfs(current, budget - expansions, true);
    if (!recovered.hit) return fail(recovered.exhausted ? 'stuck' : 'budget');
    if (recovered.hit.win) {
      path.push(...recovered.hit.path);
      return { solved: true, path, state: recovered.hit.state, expansions };
    }
    commit(recovered.hit);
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
    `${state.improv?.conversation ?? ''}/${state.improv?.node ?? ''}`,
    state.prompting?.text ?? '',
    state.composing?.picks.length ?? '',
    state.back?.room ?? '',
  ].join('|');
}
