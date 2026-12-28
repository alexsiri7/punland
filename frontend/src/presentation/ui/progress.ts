import { asksOneQuestion, BILLY_ARTICLE_ITEM, type GameEvent, type Goal, type GameState, goalToWorkOn, goalTree, hasBillyArticle, isGoalOpen, isGoalShown, nextHintOf, playsOf, SKILL_MAX, statValue, weekActionsLeft, weekDayInWeek, withBandName } from '../../domain';
import { holds, TOUCH_FIRST } from '../layout';
import type { Session } from '../session';
import { remember, remembered } from './remember';
import { createGoalIcon, goalIconOf, setGoalIcon } from './goalIcons';

export interface Progress {
  /** The career stats, on the UI bar. */
  readonly stats: HTMLElement;
  /** The current act and its goals, in the scene's corner: a header that opens and folds the list. */
  readonly goals: HTMLElement;
  /** Goals added and reached, each a short toast, and the live region that announces them. */
  readonly news: HTMLElement;
  /**
   * Something new the player got (progress spec, "News in the goals panel"), such as "Got: Map" or
   * "New on the map: The Three Crows": a ticked line under the goals that fades as a reached goal
   * does, opening a folded panel for a moment as a goal does.
   */
  note(text: string): void;
  /**
   * Holds the panel as it is until the returned release is called (or HOLD_MAX_MS pass): what
   * changes meanwhile (a goal reached or added, news, stats) is shown, ticked and opened for, only
   * then. A show in a chat sets off its reaction at once, but the character's line for it comes
   * later: the goal it reaches is marked done when the character says so, not before.
   */
  hold(): () => void;
}

/** At most this many lines of news under the goals at once: the oldest goes first. */
export const NOTES_MAX = 3;

/** How long a toast about a goal stays up, in ms. */
export const NEWS_MS = 4000;

/** How long a reached goal stays in the panel, ticked, in ms; it fades out over the last part of it. */
export const REACHED_MS = 2500;

/** Where the goals panel being open or folded is kept, per player (the browser's localStorage). */
export const GOALS_OPEN_KEY = 'punland.goals-open';

/** How long a folded panel opens by itself for a goal added or reached, in ms: the tick, its fade and a beat more. */
export const PEEK_MS = REACHED_MS + 1500;

/**
 * How long the panel stays open by itself, in ms, once nothing in it has changed and the pointer
 * and focus are off it: then it folds to its header (progress spec, "Folding the goals panel").
 */
export const AUTO_FOLD_MS = 8_000;

/** The longest the panel is held for a line still to come, in ms: then it catches up anyway. */
export const HOLD_MAX_MS = 20_000;

const SVG = 'http://www.w3.org/2000/svg';
/** A chevron on a 24 unit grid. */
const CHEVRON = 'M7 10l5 5 5-5';
/** A folded newspaper/clipping icon on a 24 unit grid. */
const CLIPPING = 'M5 4h11l3 3v13H5V4zm3 5h8M8 13h8M8 17h5';

/** What the panel draws: an act, its reached goals and its added hidden goals. */
type Shown = Pick<GameState, 'act' | 'goals' | 'addedGoals'>;

/**
 * The player's progress (progress spec, "Career stats", "Acts", "Goals as a tree" and "The goals
 * panel"): each stat with its value, and the current act's shown goals still to reach, as an
 * indented tree of checkboxes in the act's order. A goal reached is ticked, then fades out after
 * REACHED_MS, its children with it. A goal that ends its act is ticked in its act for that long
 * too, before the next act's goals take its place. They follow the session's `statChanged`,
 * `goalAdded`, `goalReached` and `actStarted`, and each goal added or reached is announced, a
 * chain of parents reached at once by its highest goal. The goals themselves are only shown, never clicked.
 *
 * The panel folds into its header (progress spec, "Folding the goals panel"): a flag, the goal to
 * work on now (the first shown goal still to reach with none still to reach under it) and how many
 * are still to reach. The header opens and folds it, and the player's choice is kept per browser
 * (GOALS_OPEN_KEY); with none kept it starts folded on a touch screen and open with a mouse. While
 * it is folded, a goal added or reached opens it by itself for PEEK_MS, so the tick and its fade
 * are seen, and the header flashes; then it folds again, and nothing of that is kept. Opened by
 * itself it shows only what is new, each with the goals it is under, so it doesn't stand before the
 * faces of a chat (blind runs, 2026-12-28); and a chat that starts folds it.
 */
export function createProgress(doc: Document, session: Session): Progress {
  const { content } = session;
  const stats = doc.createElement('ul');
  stats.className = 'stats';
  stats.setAttribute('role', 'list');
  stats.setAttribute('aria-label', 'Career stats');

  const goals = doc.createElement('section');
  goals.className = 'goals';
  const toggle = doc.createElement('button');
  toggle.type = 'button';
  toggle.className = 'goals-toggle';
  toggle.setAttribute('aria-controls', 'goals-body');
  const headerIcon = createGoalIcon(doc, 'flag', 'goals-flag');
  const now = doc.createElement('span');
  now.className = 'goals-now';
  const count = doc.createElement('span');
  count.className = 'goals-count';
  count.setAttribute('aria-hidden', 'true');
  toggle.append(headerIcon, now, count, icon(doc, CHEVRON, 'goals-chevron'));
  const body = doc.createElement('div');
  body.className = 'goals-body';
  body.id = 'goals-body';
  const actName = doc.createElement('h2');
  actName.className = 'goals-act';
  const weekLine = doc.createElement('p');
  weekLine.className = 'goals-week';
  weekLine.hidden = true;
  const articleBtn = doc.createElement('button');
  articleBtn.type = 'button';
  articleBtn.className = 'goals-article-btn';
  articleBtn.hidden = true;
  articleBtn.setAttribute('aria-label', "Open Billy's clipping");
  const articleLabel = doc.createElement('span');
  articleLabel.textContent = "Billy's list";
  articleBtn.append(icon(doc, CLIPPING, 'goals-article-icon'), articleLabel);
  articleBtn.addEventListener('click', (event) => {
    event.stopPropagation();
    // Reading it from the bag, when it is there, adds its lines to the goals of a game from before they were goals.
    const carried = session.state.inventory.carried.includes(BILLY_ARTICLE_ITEM);
    session.dispatch(carried ? { type: 'useItem', item: BILLY_ARTICLE_ITEM } : { type: 'openArticle' });
  });
  const list = goalList(doc);
  list.setAttribute('aria-label', 'Goals');
  const notes = goalList(doc);
  notes.classList.add('goals-notes');
  notes.setAttribute('aria-label', 'Just now');
  // The player's open questions (docs/CONVERSATIONS.md), under the goals: who to ask is up to them.
  const asks = goalList(doc);
  asks.classList.add('goals-asks');
  asks.setAttribute('aria-label', 'Ask around');
  // Who is in the band and what each plays (progress spec, "The band").
  const band = goalList(doc);
  band.classList.add('goals-band');
  band.setAttribute('aria-label', 'Band');
  body.append(actName, weekLine, articleBtn, list, asks, band, notes);
  goals.append(toggle, body);

  const kept = remembered(doc, GOALS_OPEN_KEY);
  /** The player's choice, or the default: folded on a touch screen (a phone), open with a mouse. */
  let open = kept === null ? !holds(doc.defaultView, TOUCH_FIRST) : kept === 'open';
  /** Opened by itself for a goal added or reached while folded. */
  let peeking = false;
  let peekTimer: ReturnType<typeof setTimeout> | undefined;
  /** Open and left alone: it folds by itself after AUTO_FOLD_MS, unless the pointer or focus is on it. */
  let autoTimer: ReturnType<typeof setTimeout> | undefined;
  let pointed = false;
  /**
   * Opened by the player from its header, not by itself or by default: only then do its goals take
   * the pointer (for their descriptions), so a panel that opened on its own never stands between the
   * player and the scene under it.
   */
  let chosen = false;
  const fold = () => {
    const showing = open || peeking;
    body.hidden = !showing;
    goals.classList.toggle('goals-folded', !showing);
    goals.classList.toggle('goals-peeking', peeking && !open);
    toggle.setAttribute('aria-expanded', String(showing));
    if (!open) chosen = false;
    goals.classList.toggle('goals-chosen', open && chosen);
    autoFold();
  };
  /** (Re)starts the wait before an open panel folds by itself; none while it is pointed at or focused. */
  const autoFold = () => {
    clearTimeout(autoTimer);
    if (!open || pointed || goals.contains(doc.activeElement)) return;
    autoTimer = setTimeout(() => {
      open = false;
      about = null;
      fold();
    }, AUTO_FOLD_MS);
  };
  goals.addEventListener('pointerenter', () => {
    pointed = true;
    clearTimeout(autoTimer);
  });
  goals.addEventListener('pointerleave', () => {
    pointed = false;
    autoFold();
  });
  goals.addEventListener('focusin', () => clearTimeout(autoTimer));
  goals.addEventListener('focusout', () => setTimeout(autoFold));
  toggle.addEventListener('click', () => {
    open = !(open || peeking);
    peeking = false;
    clearTimeout(peekTimer);
    remember(doc, GOALS_OPEN_KEY, open ? 'open' : 'folded');
    // Opened from its header, it stays while the pointer is on it, and folds by itself once it is not.
    if (open) pointed = false;
    chosen = open;
    fold();
  });
  const peek = () => {
    toggle.classList.remove('goals-flash');
    void toggle.offsetWidth; // restarts the flash
    toggle.classList.add('goals-flash');
    if (open) {
      autoFold();
      return;
    }
    peeking = true;
    clearTimeout(peekTimer);
    peekTimer = setTimeout(() => {
      peeking = false;
      fold();
    }, PEEK_MS);
    fold();
  };
  /** The goal whose description a click or tap opened (a hover shows any goal's). */
  let about: string | null = null;
  fold();

  /** The goals reached in the last REACHED_MS, by when. */
  const fresh = new Map<string, number>();
  /** The goals added in the last PEEK_MS, which a panel opened by itself shows. */
  const added = new Set<string>();
  const isNew = (ids: readonly string[]) => {
    for (const id of ids) added.add(id);
    setTimeout(() => {
      for (const id of ids) added.delete(id);
      render();
    }, PEEK_MS);
  };
  /** The act as the panel last knew it: what an act that just ended shows while its last goals fade. */
  const copy = ({ act, goals, addedGoals }: Shown): Shown => ({ act, goals: [...goals], addedGoals: [...addedGoals] });
  let known = copy(session.state);
  /** An act that just ended, shown until its last goal has faded. */
  let ended: Shown | null = null;
  let endedTimer: ReturnType<typeof setTimeout> | undefined;

  const goalEntries = (shown: Shown, from: readonly Goal[], above: readonly Goal[]): HTMLElement[] =>
    from.flatMap((goal) => {
      if (!isGoalShown(shown, { goal, above })) return [];
      const reached = shown.goals.includes(goal.id);
      const at = fresh.get(goal.id);
      if (reached && at === undefined) return [];
      const box = doc.createElement('input');
      box.type = 'checkbox';
      box.disabled = true;
      box.checked = reached;
      const goalSvg = createGoalIcon(doc, goalIconOf(goal));
      const label = doc.createElement('label');
      label.append(box, goalSvg, ` ${withBandName(goal.name, session.state.bandName)}`);
      const entry = doc.createElement('li');
      entry.classList.toggle('goals-reached', reached);
      entry.classList.toggle('goals-new', reached || added.has(goal.id));
      // Its fade goes on where it was: the panel is drawn afresh as things change.
      if (at !== undefined) entry.style.animationDelay = `-${Date.now() - at}ms`;
      entry.append(label);
      if (goal.note) {
        const subNote = doc.createElement('span');
        subNote.className = 'goal-note';
        subNote.textContent = withBandName(goal.note, session.state.bandName);
        entry.append(subNote);
      }
      // What the goal is about (progress spec, "What a goal is about"): shown on hover, or a click or tap on it.
      if (goal.description && !reached) {
        const text = doc.createElement('p');
        text.className = 'goals-about';
        text.id = `goals-about-${goal.id}`;
        text.textContent = withBandName(goal.description, session.state.bandName);
        // The goal's name is a button that opens what it is about; the box stays a plain tick.
        const name = doc.createElement('span');
        name.className = 'goals-name';
        name.setAttribute('role', 'button');
        name.tabIndex = 0;
        name.setAttribute('aria-describedby', text.id);
        name.setAttribute('aria-expanded', String(about === goal.id));
        name.textContent = withBandName(goal.name, session.state.bandName);
        label.replaceChildren(box, goalSvg, ' ', name);
        // The box keeps the goal's name as its own, as a plain goal's box has it from its label.
        box.setAttribute('aria-label', name.textContent);
        entry.classList.add('goals-described');
        entry.classList.toggle('goals-about-open', about === goal.id);
        name.addEventListener('click', (event) => {
          event.preventDefault();
          const focused = doc.activeElement === name;
          about = about === goal.id ? null : goal.id;
          render();
          // Drawn afresh: the keyboard stays on the goal.
          if (focused) doc.getElementById(text.id)?.parentElement?.querySelector<HTMLElement>(':scope > label .goals-name')?.focus({ preventScroll: true });
        });
        name.addEventListener('keydown', (event) => {
          if (event.key !== 'Enter' && event.key !== ' ') return;
          event.preventDefault();
          name.click();
        });
        entry.append(text);
      }
      const children = reached || asksOneQuestion(goal) ? [] : goalEntries(shown, goal.goals ?? [], [...above, goal]);
      if (children.length > 0) entry.append(goalList(doc, children));
      return [entry];
    });

  /** The holds on the panel (`hold`), and what happened meanwhile, to play once they are all let go. */
  let holding = 0;
  let later: (() => void)[] = [];
  let missed = false;
  const whenFree = (run: () => void) => {
    if (holding > 0) later.push(run);
    else run();
  };
  const hold = () => {
    holding += 1;
    let done = false;
    const timer = setTimeout(() => letGo(), HOLD_MAX_MS);
    const letGo = () => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      holding -= 1;
      if (holding > 0) return;
      const run = later;
      later = [];
      for (const step of run) step();
      if (missed) {
        missed = false;
        render();
      }
    };
    return letGo;
  };

  const render = () => {
    if (holding > 0) {
      missed = true;
      return;
    }
    const { state } = session;
    stats.replaceChildren(
      ...content.stats.filter((stat) => !stat.hidden).map((stat) => {
        const name = doc.createElement('span');
        name.className = 'stats-name';
        name.textContent = stat.name;
        const value = doc.createElement('span');
        value.className = 'stats-value';
        value.textContent = String(statValue(content, state, stat.id));
        const entry = doc.createElement('li');
        entry.append(name, ' ', value);
        return entry;
      }),
    );
    const shown = ended ?? state;
    const act = content.acts.find((a) => a.id === shown.act);
    actName.textContent = act?.name ?? '';
    articleBtn.hidden = !hasBillyArticle(state);
    list.replaceChildren(...goalEntries(shown, act?.goals ?? [], []));
    const toGo = act
      ? goalTree(act).filter((placed) => isGoalOpen(shown, placed) && !placed.above.some(asksOneQuestion))
      : [];
    const current = ended
      ? act
        ? goalToWorkOn(act, ended)
        : undefined
      : (nextHintOf(content, state)?.goal ?? (act ? goalToWorkOn(act, shown) : undefined));
    setGoalIcon(headerIcon, current ? goalIconOf(current) : 'flag');
    now.textContent = withBandName(current?.name ?? act?.name ?? '', session.state.bandName);
    count.textContent = String(toGo.length);
    count.hidden = toGo.length === 0;
    toggle.setAttribute('aria-label', `Goals, ${toGo.length} to go: ${now.textContent}`);
  };

  /**
   * Follows the act as the events come: the state is already the one after the whole command, so
   * a goal reached in an act that the same command then ended is added to what was known of it.
   */
  /**
   * A top goal of an act that just ended which the next act goes on with, under the same name:
   * Act 1's "Become a star" ends with the first show, and Act 2 opens with "Become a star". It is
   * not done, so it is neither ticked nor announced: the goals under it that were are.
   */
  const carried = (goal: string | undefined): boolean => {
    const { state } = session;
    if (goal === undefined || state.act === known.act) return false;
    const was = content.acts.find((a) => a.id === known.act)?.goals.find((g) => g.id === goal);
    const now = content.acts.find((a) => a.id === state.act);
    return was !== undefined && now !== undefined && now.goals.some((g) => g.name === was.name);
  };

  const follow = (event: { type: string; goal?: string; act?: string }) => {
    const { state } = session;
    if (event.type === 'goalReached' && carried(event.goal)) return;
    if (event.type === 'actStarted') {
      clearTimeout(endedTimer);
      ended = known;
      endedTimer = setTimeout(() => {
        ended = null;
        render();
      }, REACHED_MS);
      known = { act: event.act!, goals: [], addedGoals: [] };
    } else if (state.act !== known.act && (event.type === 'goalReached' || event.type === 'goalAdded')) {
      const act = content.acts.find((a) => a.id === known.act);
      const placed = act && goalTree(act).find(({ goal }) => goal.id === event.goal);
      if (placed) {
        const hidden = [...placed.above, placed.goal].filter((g) => g.hidden).map((g) => g.id);
        known = {
          act: known.act,
          goals: event.type === 'goalReached' ? [...known.goals, placed.goal.id] : known.goals,
          addedGoals: [...new Set([...known.addedGoals, ...hidden])],
        };
      }
    }
    if (state.act === known.act) known = copy(state);
    if (event.type === 'goalReached' && event.goal) {
      const goal = event.goal;
      const at = Date.now();
      fresh.set(goal, at);
      setTimeout(() => {
        if (fresh.get(goal) !== at) return;
        fresh.delete(goal);
        render();
      }, REACHED_MS);
    }
  };

  const news = doc.createElement('div');
  news.className = 'goals-news';
  news.setAttribute('role', 'status');
  /** Goal names by id, in every act: a goal that ends its act is announced once the next has started. */
  const names = new Map<string, string>(
    content.acts.flatMap((act) => goalTree(act).map(({ goal }) => [goal.id, goal.name])),
  );
  /** The goals the panel never lists, as they are one question put to several characters. */
  const unlisted = new Set<string>(
    content.acts.flatMap((act) => goalTree(act).filter(({ above }) => above.some(asksOneQuestion)).map(({ goal }) => goal.id)),
  );
  /** The toast up for each goal, which a parent it completes takes over. */
  const toasts = new Map<string, HTMLElement>();
  /**
   * What has been announced already: the acts before Act 1 share goals' names with it ("Arrive in
   * Punland", "Go to The Three Crows", "Become a star"), so coming into the pub announced them a
   * second time, five toasts at once. Each message is announced once.
   */
  const announced = new Set<string>();
  const announce = (goal: string, text: string, completedBy?: string) => {
    if (unlisted.has(goal)) return;
    const message = `${text}: ${withBandName(names.get(goal) ?? goal, session.state.bandName)}`;
    if (announced.has(message)) return;
    announced.add(message);
    const taken = completedBy === undefined ? undefined : toasts.get(completedBy);
    const toast = taken ?? doc.createElement('p');
    if (completedBy !== undefined) toasts.delete(completedBy);
    toast.textContent = message;
    toast.dataset.goal = goal;
    toasts.set(goal, toast);
    if (taken) return;
    news.append(toast);
    setTimeout(() => {
      toast.remove();
      const up = toast.dataset.goal ?? '';
      if (toasts.get(up) === toast) toasts.delete(up);
    }, NEWS_MS);
  };

  /** The open questions last drawn, by id: the list is redrawn only when they change. */
  let asked = '';
  const renderAsks = () => {
    const open = session.openQuestions?.() ?? [];
    // A referral (schema 1.58) names who to ask next: "Try Dolly Partridge."
    const lead = (id: string) => {
      const names = session.referredTo?.(id) ?? [];
      return names.length > 0 ? ` Try ${names.join(' or ')}.` : '';
    };
    const ids = open.map((q) => `${q.id}${lead(q.id)}`).join('\n');
    if (ids === asked) return;
    asked = ids;
    asks.replaceChildren(
      ...open.map((q) => {
        const entry = doc.createElement('li');
        entry.append(createGoalIcon(doc, 'ask'), `Ask around: ${withBandName(q.text, session.state.bandName)}${lead(q.id)}`);
        return entry;
      }),
    );
  };

  const renderWeek = () => {
    const left = weekActionsLeft(content, session.state);
    const week = session.state.week ?? 0;
    if (left === undefined || week <= 0) {
      weekLine.hidden = true;
      weekLine.textContent = '';
      weekLine.classList.remove('goals-week-due');
      return;
    }
    weekLine.hidden = false;
    weekLine.classList.toggle('goals-week-due', left === 0);
    if (left === 0) {
      weekLine.textContent = content.weeks?.unit === 'days' ? `Show night · Week ${week}` : `Week ${week} · Show due!`;
    } else if (content.weeks?.unit === 'days') {
      const dayInWeek = weekDayInWeek(content, session.state) ?? 1;
      weekLine.textContent = `Day ${dayInWeek} of Week ${week} · ${left} ${left === 1 ? 'day' : 'days'} left`;
    } else {
      weekLine.textContent = `Week ${week} · ${left} ${left === 1 ? 'action' : 'actions'} left`;
    }
  };

  const renderBand = () => {
    const name = (record: Readonly<Record<string, { name: string }>>, id: string) =>
      Object.hasOwn(record, id) ? record[id]!.name : id;
    band.replaceChildren(
      ...session.state.band.map(({ character, instrument }) => {
        const entry = doc.createElement('li');
        const skill = playsOf(content, character, instrument)?.skill;
        const at = skill === undefined ? '' : ` (${skill}/${SKILL_MAX})`;
        const mood = content.weeks ? session.memberMood?.(character) : undefined;
        const hint = mood === 'unhappy' ? ' — restless' : '';
        entry.textContent = `Band: ${name(content.characters, character)} on ${name(content.instruments, instrument)}${at}${hint}`;
        return entry;
      }),
    );
  };

  render();
  renderWeek();
  renderAsks();
  renderBand();
  session.subscribe((event) => whenFree(() => onEvent(event)));
  function onEvent(event: GameEvent): void {
    // Questions open and close with any change of state, which each ends in a save.
    if (['saved', 'learned', 'questionAsked', 'actStarted'].includes(event.type)) renderAsks();
    if (['saved', 'itemShown', 'actStarted', 'dayStarted', 'dayEnded', 'eveStarted', 'weekClosed', 'weekShowDue', 'weekResultsDismissed'].includes(event.type)) {
      renderWeek();
      if (content.weeks) renderBand();
    }
    follow(event as { type: string; goal?: string; act?: string });
    // A chat's close-up has its faces where an open panel stands: the panel folds, and the kept choice stays.
    if (event.type === 'conversationStarted' && open) {
      open = false;
      fold();
    }
    if (event.type === 'goalAdded') {
      isNew([event.goal]);
      announce(event.goal, 'New objective');
    }
    if (event.type === 'actStarted') {
      const act = content.acts.find((a) => a.id === event.act);
      isNew(act ? goalTree(act).filter((placed) => isGoalOpen(session.state, placed)).map(({ goal }) => goal.id) : []);
    }
    if (event.type === 'goalReached' && !carried(event.goal)) announce(event.goal, 'Objective complete', event.completedBy);
    if (event.type === 'weekShowDue') note(event.nudge);
    if (
      [
        'statChanged',
        'joinedBand',
        'leftBand',
        'goalAdded',
        'goalReached',
        'goalUnreached',
        'actStarted',
        'bandNamed',
        'roomChanged',
        'pickedUp',
        'itemAdded',
        'learned',
        'saved',
      ].includes(event.type)
    ) {
      render();
    }
    if (event.type === 'bandNamed') {
      asked = '';
      renderAsks();
    }
    if (event.type === 'joinedBand' || event.type === 'leftBand') renderBand();
    if (['goalAdded', 'goalReached', 'actStarted', 'joinedBand', 'leftBand'].includes(event.type)) {
      if (!peeking) goals.classList.remove('goals-band-news');
      if (event.type === 'joinedBand' || event.type === 'leftBand') goals.classList.add('goals-band-news');
      peek();
    }
  }
  /** The news lines up, by text: the same news again starts its line over rather than adding one. */
  const noted = new Map<string, { entry: HTMLElement; timer: ReturnType<typeof setTimeout> }>();
  const note = (rawText: string) => whenFree(() => noteNow(rawText));
  const noteNow = (rawText: string) => {
    const text = withBandName(rawText, session.state.bandName);
    const old = noted.get(text);
    if (old) {
      clearTimeout(old.timer);
      old.entry.remove();
      noted.delete(text);
    }
    while (noted.size >= NOTES_MAX) {
      const [first, up] = noted.entries().next().value!;
      clearTimeout(up.timer);
      up.entry.remove();
      noted.delete(first);
    }
    const box = doc.createElement('input');
    box.type = 'checkbox';
    box.disabled = true;
    box.checked = true;
    const label = doc.createElement('label');
    label.append(box, ` ${text}`);
    const entry = doc.createElement('li');
    entry.className = 'goals-reached';
    entry.append(label);
    notes.append(entry);
    const timer = setTimeout(() => {
      entry.remove();
      if (noted.get(text)?.entry === entry) noted.delete(text);
    }, REACHED_MS);
    noted.set(text, { entry, timer });
    peek();
  };

  return { stats, goals, news, note, hold };
}

function icon(doc: Document, d: string, className: string): SVGSVGElement {
  const svg = doc.createElementNS(SVG, 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('class', className);
  const path = doc.createElementNS(SVG, 'path');
  path.setAttribute('d', d);
  svg.append(path);
  return svg;
}

function goalList(doc: Document, entries: readonly HTMLElement[] = []): HTMLElement {
  const list = doc.createElement('ul');
  list.className = 'goals-list';
  list.setAttribute('role', 'list');
  list.append(...entries);
  return list;
}
