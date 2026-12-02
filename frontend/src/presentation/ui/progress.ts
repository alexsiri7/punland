import { type Goal, goalTree, isGoalShown } from '../../domain';
import type { Session } from '../session';

export interface Progress {
  /** The career stats, on the UI bar. */
  readonly stats: HTMLElement;
  /** The current act and its goals, in the scene's corner. */
  readonly goals: HTMLElement;
  /** Goals added and reached, each a short toast, and the live region that announces them. */
  readonly news: HTMLElement;
}

/** How long a toast about a goal stays up, in ms. */
export const NEWS_MS = 4000;

/**
 * The player's progress (progress spec, "Career stats", "Acts" and "Goals as a tree"): each stat
 * with its value, and the current act's shown goals as an indented tree of checkboxes in the
 * act's order, checked and dimmed once reached; a reached parent folds its children away. They
 * follow the session's `statChanged`, `goalAdded`, `goalReached` and `actStarted`, and each goal
 * added or reached is announced, a chain of parents reached at once by its highest goal. Only
 * shown, never clicked.
 */
export function createProgress(doc: Document, session: Session): Progress {
  const { content } = session;
  const stats = doc.createElement('ul');
  stats.className = 'stats';
  stats.setAttribute('role', 'list');
  stats.setAttribute('aria-label', 'Career stats');

  const goals = doc.createElement('section');
  goals.className = 'goals';
  const actName = doc.createElement('h2');
  actName.className = 'goals-act';
  const list = goalList(doc);
  list.setAttribute('aria-label', 'Goals');
  goals.append(actName, list);

  const goalEntries = (from: readonly Goal[], above: readonly Goal[]): HTMLElement[] =>
    from.flatMap((goal) => {
      const { state } = session;
      if (!isGoalShown(state, { goal, above })) return [];
      const reached = state.goals.includes(goal.id);
      const box = doc.createElement('input');
      box.type = 'checkbox';
      box.disabled = true;
      box.checked = reached;
      const label = doc.createElement('label');
      label.append(box, ` ${goal.name}`);
      const entry = doc.createElement('li');
      entry.classList.toggle('goals-reached', reached);
      entry.append(label);
      const children = reached ? [] : goalEntries(goal.goals ?? [], [...above, goal]);
      if (children.length > 0) entry.append(goalList(doc, children));
      return [entry];
    });

  const render = () => {
    const { state } = session;
    stats.replaceChildren(
      ...content.stats.map((stat) => {
        const name = doc.createElement('span');
        name.className = 'stats-name';
        name.textContent = stat.name;
        const value = doc.createElement('span');
        value.className = 'stats-value';
        value.textContent = String(state.stats[stat.id] ?? stat.start);
        const entry = doc.createElement('li');
        entry.append(name, ' ', value);
        return entry;
      }),
    );
    const act = content.acts.find((a) => a.id === state.act);
    actName.textContent = act?.name ?? '';
    list.replaceChildren(...goalEntries(act?.goals ?? [], []));
  };

  const news = doc.createElement('div');
  news.className = 'goals-news';
  news.setAttribute('role', 'status');
  /** Goal names by id, in every act: a goal that ends its act is announced once the next has started. */
  const names = new Map<string, string>(
    content.acts.flatMap((act) => goalTree(act).map(({ goal }) => [goal.id, goal.name])),
  );
  /** The toast up for each goal, which a parent it completes takes over. */
  const toasts = new Map<string, HTMLElement>();
  const announce = (goal: string, text: string, completedBy?: string) => {
    const taken = completedBy === undefined ? undefined : toasts.get(completedBy);
    const toast = taken ?? doc.createElement('p');
    if (completedBy !== undefined) toasts.delete(completedBy);
    toast.textContent = `${text}: ${names.get(goal) ?? goal}`;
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

  render();
  session.subscribe((event) => {
    if (event.type === 'goalAdded') announce(event.goal, 'New objective');
    else if (event.type === 'goalReached') announce(event.goal, 'Objective complete', event.completedBy);
    if (['statChanged', 'goalAdded', 'goalReached', 'actStarted'].includes(event.type)) render();
  });
  return { stats, goals, news };
}

function goalList(doc: Document, entries: readonly HTMLElement[] = []): HTMLElement {
  const list = doc.createElement('ul');
  list.className = 'goals-list';
  list.setAttribute('role', 'list');
  list.append(...entries);
  return list;
}
