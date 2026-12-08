import type { CharacterId, Content, Knowledge } from './content';
import { mulberry32 } from './weeks';

/**
 * Who holds a spread knowledge item in a game, and who points to them (schema 1.58,
 * docs/CONVERSATIONS.md "Knowledge spread around town"): the item's `among`, shuffled by the game's
 * seed and the item's id, gives its first `holders` characters the item, and the next `pointers`
 * each the name of one of them. The same seed gives the same town every time, so a save keeps it.
 */
export interface SpreadNow {
  /** The characters who can give the item in this game, besides those with it in their `knows`. */
  holders: readonly CharacterId[];
  /** Each pointer, and the holder it names. */
  pointers: Readonly<Record<string, CharacterId>>;
}

const NOBODY: SpreadNow = { holders: [], pointers: {} };

/** The spread of `knowledge` in the game seeded `seed`; nobody for an item without `spread`. */
export function spreadOf(knowledge: Knowledge, seed: number): SpreadNow {
  const spread = knowledge.spread;
  if (!spread || spread.among.length === 0) return NOBODY;
  const rng = mulberry32(seedFor(seed, knowledge.id));
  const town = [...spread.among];
  for (let i = town.length - 1; i > 0; i--) {
    const j = Math.floor(rng() * (i + 1));
    [town[i], town[j]] = [town[j]!, town[i]!];
  }
  const count = Math.max(1, Math.min(spread.holders, town.length));
  const holders = town.slice(0, count);
  const rest = town.slice(count, count + Math.max(0, spread.pointers ?? 0));
  return { holders, pointers: Object.fromEntries(rest.map((c, i) => [c, holders[i % holders.length]!])) };
}

/** Whether any knowledge item of the content is spread, so a new game needs a seed for it. */
export function hasSpread(content: Content): boolean {
  return Object.values(content.knowledge).some((k) => k.spread !== undefined);
}

/** The seed for one item: the game's seed mixed with the item's id (FNV-1a). */
function seedFor(seed: number, id: string): number {
  let h = 0x811c9dc5 ^ (seed >>> 0);
  for (let i = 0; i < id.length; i++) {
    h ^= id.charCodeAt(i);
    h = Math.imul(h, 0x01000193);
  }
  return h >>> 0;
}
