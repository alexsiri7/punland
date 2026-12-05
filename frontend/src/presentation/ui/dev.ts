import { type DialogueTurn, firedKey, type GameEvent } from '../../domain';
import type { Session } from '../session';

/** Whether dev mode is on, kept between visits (app/game.ts gives it the browser's storage). */
export interface DevStore {
  on(): boolean;
  set(on: boolean): void;
}

export interface DevTools {
  /** The Dev button, and the panels it opens. */
  readonly element: HTMLElement;
  /** A conversation's turn came in: with dev mode on, its character's internal state is shown. */
  turn(character: string, turn: DialogueTurn): void;
  /** A frame: the character's state goes once the conversation is over. */
  frame(): void;
}

/**
 * Dev mode (scenes spec, "Dev mode"), on the dev site and in local builds only: a Dev button at
 * the scene's top right turns it on and off. On, it shows every item of the game with a checkbox,
 * ticked while the player carries it, and ticking or unticking it carries the item or puts it
 * away (`devItem`); and while the player talks with a character, what the backend says the
 * character was told and holds that turn (its brief, goal, attempts and triggers), with its
 * triggers' state in the game.
 */
export function createDevTools(doc: Document, session: Session, store: DevStore): DevTools {
  const element = doc.createElement('div');
  element.className = 'dev';
  const toggle = doc.createElement('button');
  toggle.type = 'button';
  toggle.className = 'dev-toggle';
  toggle.textContent = 'Dev';
  toggle.title = 'Dev mode';
  const items = doc.createElement('section');
  items.className = 'dev-items';
  items.setAttribute('aria-label', 'Dev: items');
  const npc = doc.createElement('section');
  npc.className = 'dev-npc';
  npc.setAttribute('aria-label', 'Dev: character state');
  npc.hidden = true;
  element.append(toggle, items, npc);

  let on = store.on();
  let last: { character: string; turn: DialogueTurn } | null = null;

  const itemList = () => {
    const heading = doc.createElement('h3');
    heading.textContent = 'Items';
    const list = doc.createElement('ul');
    const carried = new Set(session.state.inventory.carried);
    for (const [id, item] of Object.entries(session.content.items)) {
      const entry = doc.createElement('li');
      const label = doc.createElement('label');
      const box = doc.createElement('input');
      box.type = 'checkbox';
      box.checked = carried.has(id);
      box.addEventListener('change', () => session.dispatch({ type: 'devItem', item: id, carried: box.checked }));
      label.append(box, ` ${item.name}`);
      entry.append(label);
      list.append(entry);
    }
    items.replaceChildren(heading, list);
  };

  const row = (term: string, value: string) => {
    const dt = doc.createElement('dt');
    dt.textContent = term;
    const dd = doc.createElement('dd');
    dd.textContent = value;
    return [dt, dd];
  };

  const npcState = () => {
    npc.hidden = !on || last === null || session.state.talking !== last.character;
    if (npc.hidden || !last) return;
    const { character, turn } = last;
    const heading = doc.createElement('h3');
    heading.textContent = session.content.characters[character]?.name ?? character;
    const facts = doc.createElement('dl');
    const triggers = session.content.characters[character]?.triggers ?? [];
    const fired = triggers.filter((t) => session.state.fired.includes(firedKey(character, t.id))).map((t) => t.id);
    const debug = turn.debug;
    facts.append(
      ...row('Answered by', debug ? (debug.by_model ? 'the model' : `script (${turn.reason ?? 'no model'})`) : `— (${turn.reason ?? 'no state from the backend'})`),
      ...row('Fired this turn', turn.fired ?? '—'),
      ...row('Triggers fired in the game', fired.join(', ') || '—'),
      ...row('Triggers still pending', triggers.filter((t) => !fired.includes(t.id)).map((t) => t.id).join(', ') || '—'),
    );
    if (debug) {
      facts.append(
        ...row('Goal', debug.goal_open ? 'open' : debug.goal_reached ? 'reached' : 'none'),
        ...row('Attempts', `${debug.attempts}, offering ${debug.reaching} that reach it${debug.conceding ? ', conceding' : ''}`),
        ...row('Triggers offered to the model', debug.offered.join(', ') || '—'),
        ...row('Triggers spent (backend)', debug.settled === null ? 'not sent' : debug.settled.join(', ') || '—'),
        ...row('Objective done', debug.done ? 'yes' : 'no'),
      );
    }
    const brief = doc.createElement('pre');
    brief.className = 'dev-brief';
    brief.textContent = debug?.brief ?? '';
    brief.hidden = !debug;
    npc.replaceChildren(heading, facts, brief);
  };

  const render = () => {
    toggle.setAttribute('aria-pressed', String(on));
    toggle.setAttribute('aria-label', on ? 'Dev mode: on' : 'Dev mode: off');
    items.hidden = !on;
    if (on) itemList();
    npcState();
  };

  toggle.addEventListener('click', () => {
    on = !on;
    store.set(on);
    render();
  });
  session.subscribe((event: GameEvent) => {
    if (!on) return;
    if (event.type === 'itemAdded' || event.type === 'itemRemoved' || event.type === 'pickedUp' || event.type === 'used') itemList();
    if (event.type === 'triggerFired' || event.type === 'roomChanged') npcState();
  });
  render();

  return {
    element,
    turn(character, turn) {
      last = { character, turn };
      npcState();
    },
    frame() {
      if (!npc.hidden && session.state.talking !== last?.character) npcState();
    },
  };
}
