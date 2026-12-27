import type { Content, StatId } from './content';
import type { GameState } from './state';
import { statValue } from './stats';

/** Inventory item id for Billy Gruff's chewed magazine clipping. */
export const BILLY_ARTICLE_ITEM = 'billy-article';

/** Flag set once Billy Gruff has handed over his chewed magazine clipping. */
export const BILLY_ARTICLE_FLAG = 'billy-article-given';

/** Stat threshold that completes an Act 2 article item via the grind path. */
export const ARTICLE_STAT_TARGET = 250;

/** Flag set once any Act 2 influencer reposts the band. */
export const INFLUENCER_REPOST_FLAG = 'influencer-reposted';

/** Deal fired keys for Act 2 influencer repost deals (backward-compatible with saves before the flag). */
export const INFLUENCER_REPOST_KEYS = [
  'kale-ie-jenner/repost',
  'pew-die-pie/repost',
  'kim-kar-dachshund/repost',
  'charli-d-emu-lio/repost',
  'pidge-hilton/repost',
] as const;

export const ARTICLE_HEADLINE = '4 WAYS TO TOP THE PUNLAND CHARTS';

export type ArticleItemId = 'voice' | 'image' | 'lineup' | 'influencers';

export type ArticleCompletion = 'open' | 'pun' | 'grind';

export interface ArticleChecklistItem {
  readonly id: ArticleItemId;
  readonly number: number;
  readonly text: string;
  readonly statId: StatId;
  readonly flag: string;
  readonly checked: boolean;
  readonly completion: ArticleCompletion;
  /** A margin note on an item ground out by its stat; a pun has had its joke in the room, so it gets none. */
  readonly note: string | null;
}

interface ArticleSpec {
  readonly id: ArticleItemId;
  readonly number: number;
  readonly text: string;
  readonly statId: string;
  readonly flag: string;
  readonly grindNote: string;
}

const ARTICLE_SPECS: readonly ArticleSpec[] = [
  {
    id: 'voice',
    number: 1,
    text: 'Find a warm and moving voice',
    statId: 'lyrics',
    flag: 'verse-right',
    grindNote: 'Wrote my way up the hard way.',
  },
  {
    id: 'image',
    number: 2,
    text: 'Create a big image for yourself',
    statId: 'looks',
    flag: 'baanksy-mural',
    grindNote: 'Built up the star aura show by show.',
  },
  {
    id: 'lineup',
    number: 3,
    text: 'Hatch a golden lineup',
    statId: 'music-quality',
    flag: 'golden-egg-band',
    grindNote: 'Rehearsed the band till it shone.',
  },
  {
    id: 'influencers',
    number: 4,
    text: "Sate the influencers' hunger",
    statId: 'online-presence',
    flag: 'influencers-fed',
    grindNote: 'Got an influencer to repost us.',
  },
];

/** Whether any Act 2 influencer has reposted the band (via deal or flag). */
export function hasInfluencerRepost(state: Pick<GameState, 'flags' | 'fired'>): boolean {
  return (
    state.flags[INFLUENCER_REPOST_FLAG] === true ||
    INFLUENCER_REPOST_KEYS.some((key) => state.fired.includes(key))
  );
}

/**
 * Evaluates the 4 double-meaning items on Billy Gruff's chewed magazine clipping.
 * Items 1-3 can be checked off either by their Act 2 pun flag (which takes precedence, and leaves no margin note)
 * or by grinding their paired stat to at least `ARTICLE_STAT_TARGET` (250).
 * Item 4 ("Sate the influencers' hunger") is checked off only once the influencers actually repost
 * the band (via `influencers-fed` or any influencer `repost` deal).
 */
export function evaluateArticleChecklist(content: Content, state: GameState): ArticleChecklistItem[] {
  return ARTICLE_SPECS.map((spec) => {
    const punDone = state.flags[spec.flag] === true;
    const grindDone =
      spec.id === 'influencers'
        ? hasInfluencerRepost(state)
        : statValue(content, state, spec.statId) >= ARTICLE_STAT_TARGET;
    const completion: ArticleCompletion = punDone ? 'pun' : grindDone ? 'grind' : 'open';
    const note = completion === 'grind' ? spec.grindNote : null;
    return {
      id: spec.id,
      number: spec.number,
      text: spec.text,
      statId: spec.statId as StatId,
      flag: spec.flag,
      checked: punDone || grindDone,
      completion,
      note,
    };
  });
}

/** Whether the quick-open "Billy's list" button should show in the Objectives panel (Act 2). */
export function hasBillyArticle(state: Pick<GameState, 'act' | 'inventory' | 'flags'>): boolean {
  return (
    state.act === '2' &&
    (state.inventory.carried.includes(BILLY_ARTICLE_ITEM) || state.flags[BILLY_ARTICLE_FLAG] === true)
  );
}
