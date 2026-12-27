import { describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../src/app/session';
import { loadContent } from '../../src/content';
import {
  ARTICLE_HEADLINE,
  ARTICLE_STAT_TARGET,
  ARTICLE_SUBTITLE,
  BILLY_ARTICLE_FLAG,
  BILLY_ARTICLE_ITEM,
  type Command,
  type Condition,
  evaluateArticleChecklist,
  type GameEvent,
  type GameState,
  goalTree,
  hasBillyArticle,
  INFLUENCER_REPOST_FLAG,
  isTownClockPaused,
  newGame,
} from '../../src/domain';
import { createArticleView } from '../../src/presentation/ui/article';
import { createProgress } from '../../src/presentation/ui/progress';
import { allHold, apply } from '../../src/rules';

const content = loadContent();

function play(state: GameState, ...commands: Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  const run = (command: Command) => {
    const step = apply(content, state, command);
    state = step.state;
    events.push(...step.events);
  };
  for (const command of commands) {
    run(command);
    for (let i = 0; i < 2000 && (state.walk !== null || state.cue !== null); i++) {
      run({ type: 'tick', dtMs: 200 });
    }
  }
  return { state, events };
}

function act2State(overrides: Partial<GameState> = {}): GameState {
  const base = newGame(content);
  return {
    ...base,
    act: '2',
    room: 'pub',
    at: { ...content.rooms.pub!.start },
    goals: ['help-close'],
    addedGoals: [],
    flags: { ...base.flags },
    stats: { ...base.stats },
    inventory: { carried: [...base.inventory.carried], pickedUp: [...base.inventory.pickedUp] },
    ...overrides,
  };
}

describe('Star energy stat rename', () => {
  it('renames looks display name to Star energy while keeping id looks', () => {
    const looks = content.stats.find((s) => s.id === 'looks');
    expect(looks).toBeDefined();
    expect(looks?.name).toBe('Star energy');
  });
});

describe('domain/article', () => {
  it('returns all 4 double-meaning items unchecked by default', () => {
    const items = evaluateArticleChecklist(content, act2State());
    expect(items).toHaveLength(4);
    expect(items.map((i) => i.text)).toEqual([
      'Find a warm and moving voice',
      'Create a big image for yourself',
      'Hatch a golden lineup',
      "Sate the influencers' hunger",
    ]);
    expect(items.map((i) => i.statLabel)).toEqual([
      'Lyrics',
      'Star energy',
      'Music quality',
      'Online presence',
    ]);
    for (const item of items) {
      expect(item.checked).toBe(false);
      expect(item.completion).toBe('open');
      expect(item.note).toBeNull();
    }
  });

  it('checks off items 1-3 via grind at stat >= 250, while item 4 requires an influencer repost', () => {
    const almost = act2State({
      stats: {
        ...newGame(content).stats,
        lyrics: ARTICLE_STAT_TARGET - 1,
        looks: ARTICLE_STAT_TARGET - 1,
        'music-quality': ARTICLE_STAT_TARGET - 1,
        'online-presence': ARTICLE_STAT_TARGET + 100,
      },
    });
    expect(evaluateArticleChecklist(content, almost).every((i) => !i.checked)).toBe(true);

    const grindedNoRepost = act2State({
      stats: {
        ...newGame(content).stats,
        lyrics: ARTICLE_STAT_TARGET,
        looks: ARTICLE_STAT_TARGET,
        'music-quality': ARTICLE_STAT_TARGET,
        'online-presence': ARTICLE_STAT_TARGET + 100,
      },
    });
    const partial = evaluateArticleChecklist(content, grindedNoRepost);
    expect(partial.slice(0, 3).every((i) => i.checked && i.completion === 'grind')).toBe(true);
    expect(partial[3]).toMatchObject({ id: 'influencers', checked: false, completion: 'open', note: null });

    // Firing an influencer repost deal (or setting influencer-reposted) checks off item 4.
    const repostedByDeal = act2State({
      ...grindedNoRepost,
      fired: ['pidge-hilton/repost'],
    });
    const items = evaluateArticleChecklist(content, repostedByDeal);
    expect(items.every((i) => i.checked && i.completion === 'grind')).toBe(true);
    expect(items.map((i) => i.note)).toEqual([
      'Wrote my way up the hard way.',
      'Built up the star aura show by show.',
      'Rehearsed the band till it shone.',
      'Got an influencer to repost us.',
    ]);

    // Also works via the influencer-reposted flag directly.
    const repostedByFlag = act2State({
      flags: { ...newGame(content).flags, [INFLUENCER_REPOST_FLAG]: true },
    });
    expect(evaluateArticleChecklist(content, repostedByFlag)[3]).toMatchObject({
      id: 'influencers',
      checked: true,
      completion: 'grind',
      note: 'Got an influencer to repost us.',
    });
  });

  it('checks off items via the pun path with pun margin notes and prefers pun over grind', () => {
    const punned = act2State({
      flags: {
        'verse-right': true,
        'baanksy-mural': true,
        'golden-egg-band': true,
        'influencers-fed': true,
      },
      stats: {
        ...newGame(content).stats,
        lyrics: ARTICLE_STAT_TARGET,
        looks: ARTICLE_STAT_TARGET,
      },
    });
    const items = evaluateArticleChecklist(content, punned);
    expect(items.every((i) => i.checked && i.completion === 'pun')).toBe(true);
    expect(items.map((i) => i.note)).toEqual([
      'Turns out a rattling boiler counts as moving.',
      'Nothing says big image like a six-foot alley mural.',
      "'Goose' is a parable, apparently.",
      'Turns out they just wanted lunch.',
    ]);
  });

  it('hasBillyArticle is true only in Act 2 when carrying billy-article or flag is set', () => {
    expect(hasBillyArticle(act2State())).toBe(false);
    expect(hasBillyArticle(act2State({ inventory: { carried: [BILLY_ARTICLE_ITEM], pickedUp: [] } }))).toBe(true);
    expect(hasBillyArticle(act2State({ flags: { [BILLY_ARTICLE_FLAG]: true } }))).toBe(true);
    expect(
      hasBillyArticle(act2State({ act: '1', inventory: { carried: [BILLY_ARTICLE_ITEM], pickedUp: [] } })),
    ).toBe(false);
    expect(
      hasBillyArticle(act2State({ act: '3', flags: { [BILLY_ARTICLE_FLAG]: true } })),
    ).toBe(false);
  });
});

describe('rules/apply article commands & Billy Gruff handoff', () => {
  it('opens and closes the article overlay, pauses town clock, and blocks input while open', () => {
    const start = act2State({ inventory: { carried: [BILLY_ARTICLE_ITEM], pickedUp: [] } });
    expect(isTownClockPaused(start)).toBe(false);

    const opened = apply(content, start, { type: 'useItem', item: BILLY_ARTICLE_ITEM });
    expect(opened.state.article).toBeDefined();
    expect(opened.events).toContainEqual({ type: 'articleShown' });
    expect(isTownClockPaused(opened.state)).toBe(true);

    // Input is blocked while article is open.
    const blocked = apply(content, opened.state, { type: 'walk', to: { x: 0, y: 0 } });
    expect(blocked.state).toBe(opened.state);
    expect(blocked.events).toEqual([]);

    const closed = apply(content, opened.state, { type: 'closeArticle' });
    expect(closed.state.article).toBeUndefined();
    expect(closed.events).toContainEqual({ type: 'articleClosed' });
    expect(isTownClockPaused(closed.state)).toBe(false);
  });

  it('Billy Gruff hands over billy-article in Act 2 after help-close without a long chat', () => {
    const start = act2State();
    const { state, events } = play(start, { type: 'activate', hotspot: 'regular-goat' });

    expect(events).toContainEqual(
      expect.objectContaining({
        type: 'said',
        by: 'pub-regular-goat',
        line: 'Here — read it before I eat it, lad. Everything a band needs to top the Punland Charts.',
      }),
    );
    expect(state.talking).toBeUndefined();
    expect(state.flags[BILLY_ARTICLE_FLAG]).toBe(true);
    expect(state.inventory.carried).toContain(BILLY_ARTICLE_ITEM);
    expect(state.article).toBeDefined();

    for (const goal of ['write-song', 'big-image', 'recruit-one', 'sate-influencers', 'make-page', 'name-band', 'record-rehearsal', 'top-charts']) {
      expect(allHold(content, state, [{ shown: goal } as unknown as Condition]), goal).toBe(true);
    }

    // Closing the article and interacting with Billy again opens regular conversation.
    const afterClose = play(state, { type: 'closeArticle' }).state;
    const secondTalk = play(afterClose, { type: 'activate', hotspot: 'regular-goat' });
    expect(secondTalk.state.talking).toBe('pub-regular-goat');
  });

  it('authors Act 2 prime-slot objectives as Billy 4 items with Paws handwritten ? notes and syncs completion', () => {
    const act2 = content.acts.find((a) => a.id === '2')!;
    const goalsById = new Map(goalTree(act2).map(({ goal }) => [goal.id as string, goal]));

    expect(goalsById.get('write-song')).toMatchObject({
      name: 'Find a warm and moving voice',
      note: 'write a new song?',
      icon: 'music',
    });
    expect(goalsById.get('big-image')).toMatchObject({
      name: 'Create a big image for yourself',
      note: 'build up star energy?',
      icon: 'star',
    });
    expect(goalsById.get('recruit-one')).toMatchObject({
      name: 'Hatch a golden lineup',
      note: 'get someone into the band?',
      icon: 'band',
    });
    expect(goalsById.get('sate-influencers')).toMatchObject({
      name: "Sate the influencers' hunger",
      note: 'get an influencer to repost us?',
      icon: 'online',
    });

    // Grind path completes items 1-3 at >= 250, while sate-influencers stays open even at online-presence >= 250.
    const grindStart = act2State({
      goals: ['help-close', 'make-page'],
      addedGoals: ['prime-slot', 'write-song', 'big-image', 'recruit-one', 'sate-influencers'],
    });
    const afterGrind = play(
      grindStart,
      { type: 'devStat', stat: 'lyrics', value: 250 },
      { type: 'devStat', stat: 'looks', value: 250 },
      { type: 'devStat', stat: 'music-quality', value: 250 },
      { type: 'devStat', stat: 'online-presence', value: 300 },
    ).state;
    expect(afterGrind.goals).toContain('write-song');
    expect(afterGrind.goals).toContain('big-image');
    expect(afterGrind.goals).toContain('recruit-one');
    expect(afterGrind.goals).not.toContain('sate-influencers');

    // Firing an influencer repost deal sets influencer-reposted and completes sate-influencers.
    const withPhotos = act2State({
      room: 'trending',
      at: { ...content.rooms.trending!.start },
      goals: ['help-close', 'make-page'],
      addedGoals: ['prime-slot', 'sate-influencers'],
      flags: { ...newGame(content).flags, 'band-photos': true },
      talking: 'pidge-hilton' as never,
    });
    const afterRepost = play(withPhotos, {
      type: 'trigger',
      character: 'pidge-hilton' as never,
      trigger: 'give:repost',
    }).state;
    expect(afterRepost.flags[INFLUENCER_REPOST_FLAG]).toBe(true);
    expect(afterRepost.goals).toContain('sate-influencers');
    expect(evaluateArticleChecklist(content, afterRepost)[3]).toMatchObject({
      id: 'influencers',
      checked: true,
      completion: 'grind',
    });
  });
});

describe('UI: article.ts & progress.ts quick-open button', () => {
  it('renders the chewed clipping checklist and dismisses via Close, backdrop click, and Escape', () => {
    const state = act2State({
      flags: { 'verse-right': true },
      stats: { ...newGame(content).stats, looks: 260 },
    });
    const session = new GameSession(content, state, { save: async () => {} });
    const click = vi.fn();
    const view = createArticleView(document, session, { click });
    document.body.append(view.element);

    expect(view.open()).toBe(false);
    expect(view.element.hidden).toBe(true);

    session.dispatch({ type: 'openArticle' });
    expect(view.open()).toBe(true);
    expect(view.element.querySelector('.article-title')?.textContent).toBe(ARTICLE_HEADLINE);
    expect(view.element.querySelector('.article-subtitle')?.textContent).toBe(ARTICLE_SUBTITLE);
    expect(view.element.querySelector('.article-tally')?.textContent).toBe('2 of 4 checked');

    const voiceRow = view.element.querySelector('[data-item-id="voice"]')!;
    expect(voiceRow.getAttribute('data-checked')).toBe('true');
    expect(voiceRow.getAttribute('data-completion')).toBe('pun');
    expect(voiceRow.querySelector('.article-item-note')?.textContent).toBe(
      'Turns out a rattling boiler counts as moving.',
    );

    const imageRow = view.element.querySelector('[data-item-id="image"]')!;
    expect(imageRow.getAttribute('data-checked')).toBe('true');
    expect(imageRow.getAttribute('data-completion')).toBe('grind');
    expect(imageRow.querySelector('.article-item-stat')?.textContent).toBe('Star energy');
    expect(imageRow.querySelector('.article-item-note')?.textContent).toBe(
      'Built up the star aura show by show.',
    );

    // Dismiss via Close button.
    view.element.querySelector<HTMLButtonElement>('.article-close')!.click();
    expect(view.open()).toBe(false);
    expect(click).toHaveBeenCalledTimes(1);

    // Dismiss via backdrop click.
    session.dispatch({ type: 'openArticle' });
    expect(view.open()).toBe(true);
    view.element.click();
    expect(view.open()).toBe(false);

    // Dismiss via Escape key.
    session.dispatch({ type: 'openArticle' });
    expect(view.open()).toBe(true);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    expect(view.open()).toBe(false);

    view.element.remove();
  });

  it("shows Billy's list button in Objectives in Act 2 once billy-article is held and opens the clipping", () => {
    const session = new GameSession(content, act2State(), { save: async () => {} });
    const progress = createProgress(document, session);
    document.body.append(progress.goals);

    const btn = progress.goals.querySelector<HTMLButtonElement>('.goals-article-btn')!;
    expect(btn).toBeTruthy();
    expect(btn.hidden).toBe(true);

    // Giving billy-article reveals the quick-open button.
    session.dispatch({ type: 'devItem', item: BILLY_ARTICLE_ITEM, carried: true });
    expect(btn.hidden).toBe(false);

    btn.click();
    expect(session.state.article).toBeDefined();

    progress.goals.remove();
  });
});
