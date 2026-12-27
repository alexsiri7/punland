import { type Content, goalTree } from './content';
import type { GameState } from './state';
import { statValue } from './stats';

/** Inventory item id for Billy Gruff's chewed magazine clipping. */
export const BILLY_ARTICLE_ITEM = 'billy-article';

/** Flag set once Billy Gruff has handed over his chewed magazine clipping. */
export const BILLY_ARTICLE_FLAG = 'billy-article-given';

export const ARTICLE_HEADLINE = '4 WAYS TO TOP THE PUNLAND CHARTS';

export type ArticleItemId = 'voice' | 'image' | 'lineup' | 'influencers';

export type ArticleCompletion = 'open' | 'pun' | 'grind';

export interface ArticleChecklistItem {
  readonly id: ArticleItemId;
  readonly number: number;
  /** The goal's name: the clipping and the goals panel read the same. */
  readonly text: string;
  readonly goal: string;
  readonly checked: boolean;
  readonly completion: ArticleCompletion;
  /** A margin note on an item really done bit by bit; a pun has had its joke in the room, so it gets none. */
  readonly note: string | null;
}

interface ArticleSpec {
  readonly id: ArticleItemId;
  /** The Act 2 goal this item is: its name and whether it is reached come from there. */
  readonly goal: string;
  /** Set when the item was done in one go, by its pun, rather than bit by bit. */
  readonly flag: string;
  /** What bit by bit looks like: this condition holding is what earns the note. */
  readonly ground: { readonly stat: string } | { readonly flag: string };
  readonly grindNote: string;
}

/** The stat at which an item done bit by bit is done, as the `act2-list-*` watches have it. */
const GROUND_AT = 250;

const ARTICLE_SPECS: readonly ArticleSpec[] = [
  { id: 'voice', goal: 'write-song', flag: 'complaints-sung', ground: { stat: 'lyrics' }, grindNote: 'Wrote my way up the hard way.' },
  { id: 'image', goal: 'big-image', flag: 'baanksy-mural', ground: { stat: 'looks' }, grindNote: 'Built up the star aura show by show.' },
  { id: 'lineup', goal: 'recruit-one', flag: 'golden-egg-band', ground: { stat: 'music-quality' }, grindNote: 'Rehearsed the band till it shone.' },
  { id: 'influencers', goal: 'sate-influencers', flag: 'influencers-fed', ground: { flag: 'influencer-reposted' }, grindNote: 'Got an influencer to repost us.' },
];

/**
 * The items on Billy Gruff's chewed magazine clipping: four Act 2 goals (acts.json), by the names
 * the goals panel shows, each ticked once its goal is reached. When that is, by its pun in one go or
 * by raising its stat bit by bit, is up to the `act2-list-*` watches (watches.json).
 */
export function evaluateArticleChecklist(content: Content, state: GameState): ArticleChecklistItem[] {
  const goals = new Map(content.acts.flatMap((act) => goalTree(act).map(({ goal }) => [goal.id as string, goal] as const)));
  return ARTICLE_SPECS.flatMap(({ goal, ...spec }) => {
    const found = goals.get(goal);
    return found ? [{ ...spec, goal, text: found.name }] : [];
  }).map(({ id, goal, flag, ground, grindNote, text }, i) => {
    const checked = state.goals.some((reached) => reached === goal);
    const completion: ArticleCompletion = !checked ? 'open' : state.flags[flag] === true ? 'pun' : 'grind';
    // A goal can also be reached another way, such as by booking the prime slot: then there is nothing to boast of.
    const earned = 'stat' in ground ? statValue(content, state, ground.stat) >= GROUND_AT : state.flags[ground.flag] === true;
    return { id, number: i + 1, text, goal, checked, completion, note: completion === 'grind' && earned ? grindNote : null };
  });
}

/** Whether the quick-open "Billy's list" button should show in the Objectives panel (Act 2). */
export function hasBillyArticle(state: Pick<GameState, 'act' | 'inventory' | 'flags'>): boolean {
  return (
    state.act === '2' &&
    (state.inventory.carried.includes(BILLY_ARTICLE_ITEM) || state.flags[BILLY_ARTICLE_FLAG] === true)
  );
}
