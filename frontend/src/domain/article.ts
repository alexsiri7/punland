import type { Content, StatId } from './content';
import type { GameState } from './state';
import { statValue } from './stats';

/** Inventory item id for Billy Gruff's chewed magazine clipping. */
export const BILLY_ARTICLE_ITEM = 'billy-article';

/** Flag set once Billy Gruff has handed over his chewed magazine clipping. */
export const BILLY_ARTICLE_FLAG = 'billy-article-given';

/** Stat threshold that completes an Act 2 article item via the grind path. */
export const ARTICLE_STAT_TARGET = 250;

export const ARTICLE_HEADLINE = '4 WAYS TO TOP THE PUNLAND CHARTS';
export const ARTICLE_SUBTITLE = 'Torn from Punland Beat (slightly chewed)';

export type ArticleItemId = 'voice' | 'image' | 'lineup' | 'influencers';

export type ArticleCompletion = 'open' | 'pun' | 'grind';

export interface ArticleChecklistItem {
  readonly id: ArticleItemId;
  readonly number: number;
  readonly text: string;
  readonly statId: StatId;
  readonly statLabel: string;
  readonly flag: string;
  readonly checked: boolean;
  readonly completion: ArticleCompletion;
  readonly note: string | null;
}

interface ArticleSpec {
  readonly id: ArticleItemId;
  readonly number: number;
  readonly text: string;
  readonly statId: string;
  readonly fallbackStatLabel: string;
  readonly flag: string;
  readonly punNote: string;
  readonly grindNote: string;
}

const ARTICLE_SPECS: readonly ArticleSpec[] = [
  {
    id: 'voice',
    number: 1,
    text: 'Find a warm and moving voice',
    statId: 'lyrics',
    fallbackStatLabel: 'Lyrics',
    flag: 'verse-right',
    punNote: 'Turns out a rattling boiler counts as moving.',
    grindNote: 'Wrote my way up the hard way.',
  },
  {
    id: 'image',
    number: 2,
    text: 'Create a big image for yourself',
    statId: 'looks',
    fallbackStatLabel: 'Star energy',
    flag: 'baanksy-mural',
    punNote: 'Nothing says big image like a six-foot alley mural.',
    grindNote: 'Built up the star aura show by show.',
  },
  {
    id: 'lineup',
    number: 3,
    text: 'Hatch a golden lineup',
    statId: 'music-quality',
    fallbackStatLabel: 'Music quality',
    flag: 'golden-egg-band',
    punNote: "'Goose' is a parable, apparently.",
    grindNote: 'Rehearsed the band till it shone.',
  },
  {
    id: 'influencers',
    number: 4,
    text: "Sate the influencers' hunger",
    statId: 'online-presence',
    fallbackStatLabel: 'Online presence',
    flag: 'influencers-fed',
    punNote: 'Turns out they just wanted lunch.',
    grindNote: 'Fed the algorithm post by post.',
  },
];

function statLabelOf(content: Content, statId: string, fallback: string): string {
  return content.stats.find((s) => s.id === statId)?.name ?? fallback;
}

/**
 * Evaluates the 4 double-meaning items on Billy Gruff's chewed magazine clipping.
 * Each item can be checked off either by its Act 2 pun flag (takes precedence for the margin note)
 * or by grinding its paired stat to at least `ARTICLE_STAT_TARGET` (250).
 */
export function evaluateArticleChecklist(content: Content, state: GameState): ArticleChecklistItem[] {
  return ARTICLE_SPECS.map((spec) => {
    const punDone = state.flags[spec.flag] === true;
    const grindDone = statValue(content, state, spec.statId) >= ARTICLE_STAT_TARGET;
    const completion: ArticleCompletion = punDone ? 'pun' : grindDone ? 'grind' : 'open';
    const note = punDone ? spec.punNote : grindDone ? spec.grindNote : null;
    return {
      id: spec.id,
      number: spec.number,
      text: spec.text,
      statId: spec.statId as StatId,
      statLabel: statLabelOf(content, spec.statId, spec.fallbackStatLabel),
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
