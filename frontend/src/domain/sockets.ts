import type { Content, Effect, SocketShape, StringPin } from './content';
import type { GameState } from './state';
import { mulberry32 } from './weeks';

/**
 * A patch bay's sockets shuffled for each game (schema 1.78): on a `look: "cables"` board with
 * `shuffle`, which shape each socket shows comes from the game's seed, so the leads go somewhere
 * else every playthrough. The links stay as written (pin to pin); the shapes move, and so do where
 * the sockets sit on the amps. Every board
 * with the same sockets shuffles them the same way, and `{socket:<pin id>}` in a line (a manual's
 * hook-up chart) reads as the shape that socket shows this game.
 */

/** `{socket:<pin id>}` in content text: the shape a patch bay's socket shows this game. */
export const SOCKET_PLACEHOLDER = /\{socket:([^{}\s]+)\}/g;

/** A board's sockets, as written: their ids and their shapes, in the board's order. */
interface SocketGroup {
  ids: string[];
  shapes: SocketShape[];
  shuffle: boolean;
}

const groups = new WeakMap<Content, Map<string, SocketGroup>>();

/** Every effect list in the content: rooms' interactions and onStart, items' uses and onUse. */
function* effectLists(content: Content): Generator<readonly Effect[]> {
  for (const room of Object.values(content.rooms)) {
    for (const hotspot of room.hotspots) for (const interaction of hotspot.interactions) yield interaction.effects;
    for (const reaction of room.onStart ?? []) yield reaction.effects;
  }
  for (const item of Object.values(content.items)) {
    for (const use of item.uses ?? []) yield use.effects;
    for (const reaction of item.onUse ?? []) yield reaction.effects;
  }
}

/** The socket groups of the content's patch bays, by socket id. */
function socketGroups(content: Content): Map<string, SocketGroup> {
  const known = groups.get(content);
  if (known) return known;
  const found = new Map<string, SocketGroup>();
  const walk = (effects: readonly Effect[]) => {
    for (const effect of effects) {
      if ('prompt' in effect) for (const option of effect.options) walk(option.effects);
      if (!('connect' in effect)) continue;
      if (effect.onSolved) walk(effect.onSolved);
      if (effect.look !== 'cables') continue;
      const sockets = effect.connect.filter((pin) => pin.socket);
      const group = { ids: sockets.map((p) => p.id), shapes: sockets.map((p) => p.socket!), shuffle: effect.shuffle === true };
      for (const id of group.ids) if (!found.has(id) || group.shuffle) found.set(id, group);
    }
  };
  for (const effects of effectLists(content)) walk(effects);
  groups.set(content, found);
  return found;
}

/** A small stable hash of a text, for the shuffle's salt. */
function hash(text: string): number {
  let h = 2166136261;
  for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 16777619);
  return h >>> 0;
}

/**
 * The shapes a group of sockets shows this game: the written shapes, shuffled by the game's seed
 * and the sockets' ids (so the same sockets shuffle the same way on every board). Without a seed,
 * or a group that isn't shuffled, as written.
 */
export function shuffledShapes(ids: readonly string[], shapes: readonly SocketShape[], seed: number | undefined): SocketShape[] {
  if (seed === undefined || shapes.length < 2) return [...shapes];
  const rng = mulberry32((seed ^ hash([...ids].sort().join(' '))) >>> 0);
  const out = [...shapes];
  // Fisher-Yates, until the order differs from the written one (two or more shapes always can).
  for (let tries = 0; tries < 8; tries++) {
    for (let i = out.length - 1; i > 0; i--) {
      const j = Math.floor(rng() * (i + 1));
      [out[i], out[j]] = [out[j]!, out[i]!];
    }
    if (out.some((shape, i) => shape !== shapes[i])) break;
  }
  return out;
}

/** A board's pins with each socket showing its shape this game (`shuffle`, schema 1.78). */
export function withSocketShapes(pins: readonly StringPin[], shuffle: boolean, seed: number | undefined): StringPin[] {
  if (!shuffle) return [...pins];
  const sockets = pins.filter((pin) => pin.socket);
  const shapes = shuffledShapes(
    sockets.map((p) => p.id),
    sockets.map((p) => p.socket!),
    seed,
  );
  const shapeOf = new Map(sockets.map((p, i) => [p.id, shapes[i]!] as const));
  // Where each socket sits on the amps moves too, so no lead goes to the same place twice running.
  const order = seed === undefined ? sockets : shuffledOrder(sockets, (seed ^ 0x5bd1e995) >>> 0);
  let next = 0;
  return pins.map((pin) => {
    if (!pin.socket) return pin;
    const socket = order[next++]!;
    return { ...socket, socket: shapeOf.get(socket.id)! };
  });
}

/** `items` in an order shuffled by `seed` (Fisher-Yates). */
function shuffledOrder<T>(items: readonly T[], seed: number): T[] {
  const rng = mulberry32(seed);
  const out = [...items];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(rng() * (i + 1));
    [out[i], out[j]] = [out[j]!, out[i]!];
  }
  return out;
}

/** Whether any patch bay in the content is shuffled, so a new game needs a seed. */
export function hasShuffledSockets(content: Content): boolean {
  return [...socketGroups(content).values()].some((group) => group.shuffle);
}

/** `text` with each `{socket:<pin id>}` read as the shape that socket shows this game. */
export function withSockets(content: Content, state: GameState, text: string): string {
  if (!text.includes('{socket:')) return text;
  const found = socketGroups(content);
  return text.replace(SOCKET_PLACEHOLDER, (whole, id: string) => {
    const group = found.get(id);
    if (!group) return whole;
    const shapes = group.shuffle ? shuffledShapes(group.ids, group.shapes, state.weekSeed) : group.shapes;
    return shapes[group.ids.indexOf(id)] ?? whole;
  });
}

/** The socket ids a text's `{socket:<id>}` placeholders name. */
export function socketsNamed(text: string): string[] {
  return [...text.matchAll(SOCKET_PLACEHOLDER)].map((m) => m[1]!);
}
