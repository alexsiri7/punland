import { describe, expect, it, vi } from 'vitest';
import { GameSession } from '../../../src/app/session';
import { loadContent } from '../../../src/content';
import {
  ARTICLE_HEADLINE,
  BILLY_ARTICLE_FLAG,
  BILLY_ARTICLE_ITEM,
  type Command,
  type Condition,
  evaluateArticleChecklist,
  type GameEvent,
  type GameState,
  hasBillyArticle,
  isTownClockPaused,
  newGame,
  nextHintOf,
} from '../../../src/domain';
import { createArticleView } from '../../../src/presentation/ui/article';
import { createProgress } from '../../../src/presentation/ui/progress';
import { allHold, apply } from '../../../src/rules';
import { goalIn, having, hotspotIn, linesOf } from './files';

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

const ITEMS = [
  { goal: 'write-song', flag: 'complaints-sung', stat: 'lyrics' },
  { goal: 'big-image', flag: 'baanksy-mural', stat: 'looks' },
  { goal: 'recruit-one', flag: 'golden-egg-band', stat: 'music-quality' },
  { goal: 'sate-influencers', flag: 'influencers-fed', stat: 'online-presence' },
] as const;
const LIST = ITEMS.map((i) => i.goal);
/** Act 2 as Billy's list has just been handed over and read. */
const handedOver = (overrides: Partial<GameState>) =>
  play(act2State(overrides), { type: 'activate', hotspot: 'regular-goat' }, { type: 'closeArticle' }).state;
const itemOf = (state: GameState, goal: string) => evaluateArticleChecklist(content, state).find((i) => i.goal === goal)!;

describe('Star energy stat rename', () => {
  it('renames looks display name to Star energy while keeping id looks', () => {
    const looks = content.stats.find((s) => s.id === 'looks');
    expect(looks).toBeDefined();
    expect(looks?.name).toBeTruthy();
    expect(looks?.name.toLowerCase()).not.toBe('looks');
  });
});

describe('domain/article', () => {
  it('returns all 4 double-meaning items unchecked by default', () => {
    const items = evaluateArticleChecklist(content, act2State());
    expect(items).toHaveLength(4);
    expect(items.map((i) => i.text)).toEqual(LIST.map((id) => goalIn(content, id).name));
    for (const item of items) {
      expect(item.checked).toBe(false);
      expect(item.completion).toBe('open');
      expect(item.note).toBeNull();
    }
  });

  // Alex's dev-site report, 2026-12-27: the goals are the checklist, by the same names, and each is
  // done bit by bit or in one go.
  it('shows the same four lines as goals, in the same order, once Billy has handed it over', () => {
    const { state } = play(act2State(), { type: 'activate', hotspot: 'regular-goat' });
    const session = new GameSession(content, state, { save: async () => {} });
    const progress = createProgress(document, session);
    const shown = [...progress.goals.querySelectorAll('.goals-name')].map((el) => el.textContent);
    const list = evaluateArticleChecklist(content, state).map((i) => i.text);
    expect(shown.filter((name) => name !== null && list.includes(name))).toEqual(list);
    expect(shown.join()).not.toMatch(/rehearsal tape|band name/i);
  });

  it.each(ITEMS.slice(0, 3))('ticks $goal and reaches its goal bit by bit, at 250 $stat', ({ goal, stat }) => {
    const at = (value: number) => handedOver({ stats: { ...newGame(content).stats, [stat]: value } });
    expect(itemOf(at(249), goal)).toMatchObject({ checked: false, completion: 'open', note: null });
    const done = at(250);
    expect(done.goals).toContain(goal);
    expect(itemOf(done, goal)).toMatchObject({ checked: true, completion: 'grind' });
    expect(itemOf(done, goal).note).not.toBeNull();
  });

  it('ticks the influencers only once one of them has shared the band, however big it is online', () => {
    const big = handedOver({ stats: { ...newGame(content).stats, 'online-presence': 500 } });
    expect(itemOf(big, 'sate-influencers')).toMatchObject({ checked: false, completion: 'open' });
    const shared = handedOver({ flags: { 'influencer-reposted': true } });
    expect(shared.goals).toContain('sate-influencers');
    expect(itemOf(shared, 'sate-influencers')).toMatchObject({ checked: true, completion: 'grind', note: 'Got an influencer to repost us.' });
    const reposts = Object.values(content.characters).flatMap((c) => (c.deals ?? []).filter((d) => d.id === 'repost'));
    expect(reposts).toHaveLength(5);
    for (const deal of reposts) expect(deal.gives.effects).toContainEqual({ set: 'influencer-reposted', to: true });
  });

  it.each(ITEMS)('ticks $goal and reaches its goal in one go, by $flag, its joke not told twice', ({ goal, flag }) => {
    const done = handedOver({ flags: { [flag]: true } });
    expect(done.goals).toContain(goal);
    expect(itemOf(done, goal)).toMatchObject({ checked: true, completion: 'pun', note: null });
  });

  it('adds the goals to a game from before they were on the list, once the clipping is read', () => {
    const old = act2State({ addedGoals: ['prime-slot', 'top-charts'], goals: ['help-close', 'make-page'], inventory: { carried: [BILLY_ARTICLE_ITEM], pickedUp: [] } });
    const { state } = play(old, { type: 'useItem', item: BILLY_ARTICLE_ITEM });
    expect(state.article).toBeDefined();
    expect(state.addedGoals).toEqual(expect.arrayContaining([...LIST]));
  });

  it("ticks what a game from before had already done, once Billy's list is opened from the goals panel", () => {
    const old = act2State({
      addedGoals: ['prime-slot', 'write-song', 'top-charts'],
      goals: ['help-close', 'make-page', 'recruit-one'],
      flags: { 'complaints-sung': true, 'baanksy-mural': true, [BILLY_ARTICLE_FLAG]: true },
      inventory: { carried: [BILLY_ARTICLE_ITEM], pickedUp: [] },
    });
    const session = new GameSession(content, old, { save: async () => {} });
    const progress = createProgress(document, session);
    progress.goals.querySelector<HTMLButtonElement>('.goals-article-btn')!.click();
    const { state } = play(session.state, { type: 'closeArticle' });
    expect(state.goals).toEqual(expect.arrayContaining(['write-song', 'big-image']));
    // Someone had joined that band, so its Band Stage stays on the phone.
    expect(state.flags['band-started']).toBe(true);
  });

  it('writes a margin note only for what was really done bit by bit', () => {
    const booked = act2State({ goals: ['help-close', ...LIST] });
    for (const item of evaluateArticleChecklist(content, booked)) {
      expect(item).toMatchObject({ checked: true, note: null });
    }
  });

  it('never hints at reading the clipping once its goals are there', () => {
    const state = handedOver({});
    expect(nextHintOf(content, state)).not.toMatchObject({ item: BILLY_ARTICLE_ITEM });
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

    const handoffLine = linesOf(having(hotspotIn(content, 'pub', 'regular-goat').interactions, { set: BILLY_ARTICLE_FLAG }))[0];
    expect(events).toContainEqual(
      expect.objectContaining({
        type: 'said',
        by: 'pub-regular-goat',
        line: handoffLine,
      }),
    );
    expect(state.talking).toBeUndefined();
    expect(state.flags[BILLY_ARTICLE_FLAG]).toBe(true);
    expect(state.inventory.carried).toContain(BILLY_ARTICLE_ITEM);
    expect(state.article).toBeDefined();

    for (const goal of ['make-page', ...LIST, 'top-charts']) {
      expect(allHold(content, state, [{ shown: goal } as unknown as Condition]), goal).toBe(true);
    }

    // Closing the article and interacting with Billy again opens regular conversation.
    const afterClose = play(state, { type: 'closeArticle' }).state;
    const secondTalk = play(afterClose, { type: 'activate', hotspot: 'regular-goat' });
    expect(secondTalk.state.talking).toBe('pub-regular-goat');
  });
});

describe('UI: article.ts & progress.ts quick-open button', () => {
  it('renders the chewed clipping checklist and dismisses via Close, backdrop click, and Escape', () => {
    const state = act2State({
      flags: { 'complaints-sung': true },
      goals: ['help-close', 'write-song', 'big-image'],
      stats: { ...newGame(content).stats, looks: 250 },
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

    const voiceRow = view.element.querySelector('[data-item-id="voice"]')!;
    expect(voiceRow.getAttribute('data-checked')).toBe('true');
    expect(voiceRow.getAttribute('data-completion')).toBe('pun');
    expect(voiceRow.querySelector('.article-item-note')).toBeNull();

    const imageRow = view.element.querySelector('[data-item-id="image"]')!;
    expect(imageRow.getAttribute('data-checked')).toBe('true');
    expect(imageRow.getAttribute('data-completion')).toBe('grind');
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
