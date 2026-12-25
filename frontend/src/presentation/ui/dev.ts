import {
  type Act,
  actGroups,
  actsHolding,
  type DialogueTurn,
  firedKey,
  type GameEvent,
  type Goal,
  itemActs,
  MUSICIANS_STAT,
  statValue,
} from '../../domain';
import type { Session } from '../session';

/** Whether dev mode is on, kept between visits (app/game.ts gives it the browser's storage). */
export interface DevStore {
  on(): boolean;
  set(on: boolean): void;
  /** The tab last picked in the dev column, by its name; null for none. */
  tab?(): string | null;
  setTab?(name: string): void;
  /** The act its lists are filtered to: an act group's id, "all", or null for the act being played. */
  act?(): string | null;
  setAct?(act: string): void;
}

export interface EyeHintLog {
  room: string;
  targetKind?: string;
  targetId?: string;
  text?: string;
  goals: string[];
}

export interface ThoughtLog {
  room: string;
  targetKind?: string;
  targetId?: string;
  text: string;
}

export interface DialogueTurnLog {
  character: string;
  player?: string;
  line: string;
  options: readonly string[];
  questions: readonly string[];
  offered?: readonly string[];
  fired?: readonly string[];
  ended: boolean;
  reason?: string;
  source?: string;
}

/** Playtest log observer & Markdown exporter (app/telemetry.ts), surfaced in Dev mode on -dev. */
export interface PlayLog {
  readonly sessionId: string;
  recordEyeHint(info: EyeHintLog): void;
  recordThought(info: ThoughtLog): void;
  recordTurn(info: DialogueTurnLog): void;
  markdown(): string;
}

export interface DevTools {
  /** The Dev button, over the scene. */
  readonly element: HTMLElement;
  /**
   * The dev column: everything dev mode shows, in a column of the page beside the game (mountUi
   * puts it after the game's container), shown while dev mode is on.
   */
  readonly column: HTMLElement;
  /** Adds a dev tool's button (or any control) to the column's row of actions, after the others. */
  addTool(tool: HTMLElement): void;
  /** Adds a part to the column, in a tab of its own of that name, after the others. */
  addSection(section: HTMLElement, name: string): void;
  /** A conversation's turn came in: with dev mode on, its character's internal state is shown. */
  turn(character: string, turn: DialogueTurn): void;
  /** A frame: the character's state goes once the conversation is over. */
  frame(): void;
}

/** What the validator warns the story's author of (scenes spec, "Dev mode shows content warnings"), for a tab of the column. */
export function warningList(doc: Document, warnings: readonly string[]): HTMLElement {
  const section = doc.createElement('section');
  section.className = 'dev-warnings';
  section.setAttribute('aria-label', 'Dev: content warnings');
  const heading = doc.createElement('h3');
  heading.textContent = `Content warnings (${warnings.length})`;
  const list = doc.createElement('ul');
  list.append(
    ...warnings.map((warning) => {
      const entry = doc.createElement('li');
      entry.textContent = warning;
      return entry;
    }),
  );
  section.append(heading, list);
  return section;
}

/**
 * Dev mode (scenes spec, "Dev mode"), on the dev site and in local builds only: a Dev button at
 * the scene's top right turns it on and off. On, a column beside the game (outside the scene, so
 * nothing in it covers the room) shows its tools (AI Lab, the playtest log, and any `addTool`), over
 * tabs, one part of it each. Items: every item of the game with a checkbox, ticked while the player carries it, and ticking or unticking it carries the item or puts it
 * away (`devItem`). Map: the places on the map, ticked while shown, and ticking or unticking one meets
 * its conditions or unmeets one (`devPlace`). Goals: the act's objectives as a tree, ticked while reached,
 * and ticking one reaches it as the game would (`devGoal`). Band: the band's stats, each of its own a
 * number to edit (`devStat`), and everyone who can play, ticked while in the band, ticking or
 * unticking one having them join or leave (`devBand`). Chat: while the player talks with a
 * character, what the backend says the character was told and holds that turn (its brief and
 * triggers), with its triggers' state in the game; the tab opens by itself as a conversation
 * starts, and the one before it comes back once it is over. Items, Map and Goals are filtered by
 * act: the one being played, unless another or all are picked.
 */
export function createDevTools(doc: Document, session: Session, store: DevStore, playLog?: PlayLog): DevTools {
  const element = doc.createElement('div');
  element.className = 'dev';
  const column = doc.createElement('aside');
  column.className = 'dev dev-column';
  column.setAttribute('aria-label', 'Dev tools');
  const header = doc.createElement('header');
  header.className = 'dev-column-head';
  const title = doc.createElement('h2');
  title.textContent = 'Dev';
  const hide = doc.createElement('button');
  hide.type = 'button';
  hide.className = 'dev-log-btn dev-hide';
  hide.textContent = 'Hide';
  hide.title = 'Turn dev mode off';
  header.append(title, hide);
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
  const places = doc.createElement('section');
  places.className = 'dev-places';
  places.setAttribute('aria-label', 'Dev: places on the map');
  const goals = doc.createElement('section');
  goals.className = 'dev-goals';
  goals.setAttribute('aria-label', 'Dev: objectives');
  const band = doc.createElement('section');
  band.className = 'dev-band';
  band.setAttribute('aria-label', 'Dev: band');
  const aiLabLink = doc.createElement('a');
  aiLabLink.className = 'dev-ai-lab-link';
  aiLabLink.href = '?ai-lab';
  aiLabLink.textContent = 'AI Lab →';
  const actions = doc.createElement('div');
  actions.className = 'dev-actions';
  actions.append(aiLabLink);
  if (playLog) {
    const copyLog = doc.createElement('button');
    copyLog.type = 'button';
    copyLog.className = 'dev-log-btn';
    copyLog.textContent = 'Copy Log';
    copyLog.title = `Copy playtest log (${playLog.sessionId}) as Markdown`;
    copyLog.addEventListener('click', () => {
      const md = playLog.markdown();
      const clip = doc.defaultView?.navigator?.clipboard;
      if (clip?.writeText) {
        void clip.writeText(md).then(
          () => {
            copyLog.textContent = 'Copied!';
            setTimeout(() => (copyLog.textContent = 'Copy Log'), 1500);
          },
          () => {
            copyLog.textContent = 'Copy failed';
            setTimeout(() => (copyLog.textContent = 'Copy Log'), 1500);
          },
        );
      }
    });
    const saveLog = doc.createElement('button');
    saveLog.type = 'button';
    saveLog.className = 'dev-log-btn';
    saveLog.textContent = 'Save .md';
    saveLog.title = `Download playtest log (${playLog.sessionId}) as Markdown`;
    saveLog.addEventListener('click', () => {
      const blob = new Blob([playLog.markdown()], { type: 'text/markdown;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = doc.createElement('a');
      a.href = url;
      a.download = `punland-playtest-${playLog.sessionId.slice(0, 12)}.md`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    });
    actions.append(copyLog, saveLog);
  }
  const filter = doc.createElement('label');
  filter.className = 'dev-filter';
  const actPick = doc.createElement('select');
  filter.append('Show ', actPick);
  const strip = doc.createElement('div');
  strip.className = 'dev-tabs';
  strip.setAttribute('role', 'tablist');
  strip.setAttribute('aria-label', 'Dev tools');
  const panels = doc.createElement('div');
  panels.className = 'dev-panels';
  element.append(toggle);
  column.append(header, actions, strip, filter, panels);

  interface Tab {
    readonly name: string;
    readonly button: HTMLButtonElement;
    readonly panel: HTMLElement;
    /** Whether its list is filtered by act. */
    readonly byAct: boolean;
  }
  const tabs: Tab[] = [];
  let open: Tab;
  /** The tab a conversation's start took the place of, to go back to once it is over. */
  let before: Tab | null = null;

  const openTab = (tab: Tab) => {
    open = tab;
    for (const t of tabs) {
      t.button.setAttribute('aria-selected', String(t === tab));
      t.button.tabIndex = t === tab ? 0 : -1;
      t.panel.hidden = t !== tab;
    }
    filter.hidden = !tab.byAct;
  };
  /** The tab the person picks: kept for the next visit, and what a conversation's end leaves alone. */
  const pickTab = (tab: Tab) => {
    before = null;
    store.setTab?.(tab.name);
    openTab(tab);
  };
  const addTab = (name: string, content: HTMLElement[], byAct = false): Tab => {
    const button = doc.createElement('button');
    button.type = 'button';
    button.id = `dev-tab-${name.toLowerCase()}`;
    button.setAttribute('role', 'tab');
    button.textContent = name;
    const panel = doc.createElement('div');
    panel.id = `dev-panel-${name.toLowerCase()}`;
    panel.setAttribute('role', 'tabpanel');
    panel.setAttribute('aria-labelledby', button.id);
    panel.append(...content);
    button.setAttribute('aria-controls', panel.id);
    const tab: Tab = { name, button, panel, byAct };
    button.addEventListener('click', () => pickTab(tab));
    tabs.push(tab);
    strip.append(button);
    panels.append(panel);
    return tab;
  };
  // The arrow keys go along the tabs, and don't reach the game.
  strip.addEventListener('keydown', (event) => {
    const step = event.key === 'ArrowRight' ? 1 : event.key === 'ArrowLeft' ? -1 : 0;
    if (step === 0) return;
    event.preventDefault();
    event.stopPropagation();
    const next = tabs[(tabs.indexOf(open) + step + tabs.length) % tabs.length]!;
    pickTab(next);
    next.button.focus();
  });

  const noChat = doc.createElement('p');
  noChat.className = 'dev-empty';
  noChat.textContent = 'Talk with a character to see what it was told.';
  const first = addTab('Items', [items], true);
  addTab('Map', [places], true);
  addTab('Goals', [goals], true);
  addTab('Band', [band]);
  const chatTab = addTab('Chat', [noChat, npc]);
  /** The tab picked on the last visit, once it is there: a part added later brings its own. */
  const kept = store.tab?.() ?? null;
  openTab(tabs.find((t) => t.name === kept) ?? first);

  const groups = actGroups(session.content.acts);
  const actsOfItem = itemActs(session.content);
  const playing = () => groups.find((g) => g.acts.includes(session.state.act));
  /** The filter: an act group's id, "all", or "now", the act being played. */
  let picked = store.act?.() ?? 'now';
  if (picked !== 'all' && !groups.some((g) => g.id === picked)) picked = 'now';
  const filterOptions = () => {
    const option = (value: string, text: string) => {
      const o = doc.createElement('option');
      o.value = value;
      o.textContent = text;
      o.selected = value === picked;
      return o;
    };
    const now = playing();
    actPick.replaceChildren(
      option('now', now ? `Act being played (${now.name})` : 'Act being played'),
      option('all', 'All acts'),
      ...groups.map((g) => option(g.id, g.name)),
    );
  };
  /** The acts the lists show; null for all of them. */
  const shownActs = (): readonly string[] | null => {
    if (picked === 'all') return null;
    return (picked === 'now' ? playing() : groups.find((g) => g.id === picked))?.acts ?? null;
  };
  const inFilter = (acts: ReadonlySet<string>) => shownActs()?.some((act) => acts.has(act)) ?? true;
  const nothing = (what: string) => {
    const p = doc.createElement('p');
    p.className = 'dev-empty';
    p.textContent = what;
    return p;
  };
  actPick.addEventListener('change', () => {
    picked = actPick.value;
    store.setAct?.(picked);
    itemList();
    placeList();
    goalList();
  });

  let on = store.on();
  let last: { character: string; turn: DialogueTurn } | null = null;
  const itemList = () => {
    const heading = doc.createElement('h3');
    heading.textContent = 'Items';
    const list = doc.createElement('ul');
    const carried = new Set(session.state.inventory.carried);
    for (const [id, item] of Object.entries(session.content.items)) {
      // One carried is listed whatever its act, to put away.
      if (!carried.has(id) && !inFilter(actsOfItem.get(id)!)) continue;
      list.append(checkbox(item.name, carried.has(id), (on) => session.dispatch({ type: 'devItem', item: id, carried: on })));
    }
    items.replaceChildren(heading, list.childElementCount > 0 ? list : nothing('No items in this act.'));
  };

  const checkbox = (name: string, checked: boolean, change: (checked: boolean) => void) => {
    const entry = doc.createElement('li');
    const label = doc.createElement('label');
    const box = doc.createElement('input');
    box.type = 'checkbox';
    box.checked = checked;
    box.addEventListener('change', () => change(box.checked));
    label.append(box, ` ${name}`);
    entry.append(label);
    return entry;
  };

  /** The places on the map: hotspots you go to that are shown only when their conditions hold. */
  const placeList = () => {
    const heading = doc.createElement('h3');
    heading.textContent = 'Map';
    const list = doc.createElement('ul');
    for (const [room, { hotspots }] of Object.entries(session.content.rooms)) {
      for (const hotspot of hotspots) {
        if (!hotspot.presentWhen || !hotspot.interactions.some((i) => i.verb === 'go')) continue;
        if (!inFilter(actsHolding(session.content, hotspot.presentWhen))) continue;
        const shown = session.isPresent(hotspot);
        list.append(checkbox(hotspot.name, shown, (on) => session.dispatch({ type: 'devPlace', room, hotspot: hotspot.id, shown: on })));
      }
    }
    places.hidden = !on;
    places.replaceChildren(heading, list.childElementCount > 0 ? list : nothing('No places in this act.'));
  };

  /** The objectives of the acts shown, as a tree each, hidden ones too: only those of the act being played can be ticked. */
  const goalList = () => {
    const reached = new Set<string>(session.state.goals);
    const tree = (list: readonly Goal[], live: boolean): HTMLUListElement => {
      const ul = doc.createElement('ul');
      for (const goal of list) {
        const name = goal.hidden && !session.state.addedGoals.includes(goal.id) ? `${goal.name} (hidden)` : goal.name;
        const entry = checkbox(name, reached.has(goal.id), (on) => session.dispatch({ type: 'devGoal', goal: goal.id, reached: on }));
        if (!live) {
          entry.querySelector('input')!.disabled = true;
          entry.title = 'Only the objectives of the act being played can be ticked';
        }
        if (goal.goals) entry.append(tree(goal.goals, live));
        ul.append(entry);
      }
      return ul;
    };
    const part = (act: Act | undefined) => {
      const heading = doc.createElement('h3');
      heading.textContent = act ? `Objectives: ${act.name}` : 'Objectives';
      return [heading, tree(act?.goals ?? [], act?.id === session.state.act)];
    };
    const acts = picked === 'now' ? [session.content.acts.find((a) => a.id === session.state.act)] : session.content.acts.filter((a) => shownActs()?.includes(a.id) ?? true);
    goals.hidden = !on;
    goals.replaceChildren(...acts.flatMap(part));
  };

  const row = (term: string, value: string) => {
    const dt = doc.createElement('dt');
    dt.textContent = term;
    const dd = doc.createElement('dd');
    dd.textContent = value;
    return [dt, dd];
  };

  /**
   * Everyone who can play in the band, ticked while in it: ticking one has them join, on the
   * instrument chosen beside them, and unticking has them leave; choosing another instrument
   * while they are in the band moves them to it.
   */
  const roster = () => {
    const list = doc.createElement('ul');
    list.className = 'dev-band-roster';
    list.setAttribute('aria-label', 'Band members');
    const band = session.state.band;
    for (const [id, character] of Object.entries(session.content.characters)) {
      const plays = character.plays ?? [];
      if (plays.length === 0) continue;
      const member = band.find((m) => m.character === id);
      let instrument = member?.instrument ?? plays[0]!.instrument;
      const entry = checkbox(character.name, member !== undefined, (on) =>
        session.dispatch({ type: 'devBand', character: id, instrument: on ? instrument : null }),
      );
      if (plays.length > 1) {
        const select = doc.createElement('select');
        select.setAttribute('aria-label', `${character.name}'s instrument`);
        for (const p of plays) {
          const option = doc.createElement('option');
          option.value = p.instrument;
          option.textContent = session.content.instruments[p.instrument]?.name ?? p.instrument;
          option.selected = p.instrument === instrument;
          select.append(option);
        }
        select.addEventListener('change', () => {
          instrument = select.value;
          if (session.state.band.some((m) => m.character === id)) {
            session.dispatch({ type: 'devBand', character: id, instrument });
          }
        });
        entry.append(select);
      } else {
        entry.querySelector('label')!.append(` (${session.content.instruments[instrument]?.name ?? instrument})`);
      }
      list.append(entry);
    }
    return list;
  };

  /** The band's state: every stat, each member's mood and why, their clocks, and who left. */
  const bandState = () => {
    band.hidden = !on;
    if (!on) return;
    const heading = doc.createElement('h3');
    heading.textContent = 'Band';
    const status = session.bandStatus?.();
    const facts = doc.createElement('dl');
    if (status) {
      facts.append(
        ...row('Name', status.name ?? '—'),
        ...row('Week', status.week ? `${status.week}${status.unit === 'days' ? `, day ${status.day}` : ''}` : '—'),
        ...row('Vs rival', status.rivalStanding.replace('_', ' ')),
      );
    }
    for (const stat of session.content.stats) {
      const value = statValue(session.content, session.state, stat.id);
      const name = stat.hidden ? `${stat.name} (hidden)` : stat.name;
      // A stat of its own is a number to edit; a sum, or the band's size, follows the others.
      if (stat.sumOf || stat.id === MUSICIANS_STAT) {
        facts.append(...row(name, String(value)));
        continue;
      }
      const [dt, dd] = row(name, '');
      const input = doc.createElement('input');
      input.type = 'number';
      input.step = '1';
      input.value = String(value);
      input.className = 'dev-stat';
      input.setAttribute('aria-label', stat.name);
      input.addEventListener('change', () => {
        const next = Number(input.value);
        if (input.value.trim() === '' || !Number.isFinite(next)) {
          input.value = String(statValue(session.content, session.state, stat.id));
          return;
        }
        session.dispatch({ type: 'devStat', stat: stat.id, value: next });
      });
      dd!.append(input);
      facts.append(dt!, dd!);
    }
    const children: HTMLElement[] = [heading, facts, roster()];
    if (status) {
      const unit = status.unit === 'days' ? 'd' : ' steps';
      const members = doc.createElement('ul');
      members.className = 'dev-band-members';
      for (const m of status.members) {
        const entry = doc.createElement('li');
        entry.dataset.mood = m.mood;
        const title = doc.createElement('strong');
        title.textContent = `${m.name} (${m.instrument}): ${m.mood}`;
        const clock = doc.createElement('div');
        clock.textContent = [
          `talked ${m.sinceTalked}${unit} ago (uneasy at ${m.uneasyAt}, unhappy at ${m.neglectedAt})`,
          m.settling ? `settling in, ${m.settlingLeft}${unit} left` : '',
          m.termsMet === null ? '' : `terms ${m.termsMet ? 'met' : 'NOT met'}`,
        ]
          .filter(Boolean)
          .join(' · ');
        entry.append(title, clock);
        if (m.reasons.length > 0) {
          const why = doc.createElement('div');
          why.className = 'dev-band-why';
          why.textContent = m.reasons.join('; ');
          entry.append(why);
        }
        members.append(entry);
      }
      if (status.members.length === 0) {
        const none = doc.createElement('li');
        none.textContent = 'No one in the band yet.';
        members.append(none);
      }
      children.push(members);
      if (status.left.length > 0) {
        const left = doc.createElement('ul');
        left.className = 'dev-band-left';
        for (const l of status.left) {
          const entry = doc.createElement('li');
          entry.textContent = `Left: ${l.name}, ${l.ago}${unit} ago${l.rejoinIn > 0 ? `, can rejoin in ${l.rejoinIn}${unit}` : ''}`;
          left.append(entry);
        }
        children.push(left);
      }
    }
    band.replaceChildren(...children);
  };

  const npcState = () => {
    const was = !npc.hidden;
    npc.hidden = !on || last === null || session.state.talking !== last.character;
    noChat.hidden = !npc.hidden;
    if (npc.hidden || !last) {
      if (before) openTab(before);
      before = null;
      return;
    }
    // A conversation starts: its tab opens, unless a line is being rewritten in the one that is.
    if (!was && open !== chatTab && !(doc.activeElement?.matches('textarea') && open.panel.contains(doc.activeElement))) {
      before = open;
      openTab(chatTab);
    }
    const { character, turn } = last;
    const heading = doc.createElement('h3');
    heading.textContent = session.content.characters[character]?.name ?? character;
    const facts = doc.createElement('dl');
    const triggers = session.content.characters[character]?.triggers ?? [];
    const fired = triggers.filter((t) => session.state.fired.includes(firedKey(character, t.id))).map((t) => t.id);
    const debug = turn.debug;
    const sourceLabel = turn.source
      ? turn.source.fallback
        ? `${turn.source.model} (fallback: ${turn.source.fallback})`
        : turn.source.model
      : null;
    const answeredBy = sourceLabel
      ? debug && !debug.by_model
        ? `${sourceLabel} — script (${turn.reason ?? 'no model'})`
        : sourceLabel
      : debug
        ? debug.by_model
          ? 'the model'
          : `script (${turn.reason ?? 'no model'})`
        : `— (${turn.reason ?? 'no state from the backend'})`;
    facts.append(
      ...row('Answered by', answeredBy),
      ...row('Fired this turn', Array.isArray(turn.fired) ? turn.fired.join(', ') || '—' : (turn.fired ?? '—')),
      ...row('Triggers fired in the game', fired.join(', ') || '—'),
      ...row('Triggers still pending', triggers.filter((t) => !fired.includes(t.id)).map((t) => t.id).join(', ') || '—'),
    );
    if (debug) {
      facts.append(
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
    band.hidden = !on;
    items.hidden = !on;
    places.hidden = !on;
    goals.hidden = !on;
    column.hidden = !on;
    if (on) {
      filterOptions();
      bandState();
      itemList();
      placeList();
      goalList();
    }
    npcState();
  };

  const flip = (next: boolean) => {
    on = next;
    store.set(on);
    render();
  };
  toggle.addEventListener('click', () => flip(!on));
  hide.addEventListener('click', () => flip(false));
  session.subscribe((event: GameEvent) => {
    if (!on) return;
    if (event.type === 'itemAdded' || event.type === 'itemRemoved' || event.type === 'pickedUp' || event.type === 'used') itemList();
    // Each change of state ends in a save: places and objectives follow it.
    if (event.type === 'saved' || event.type === 'actStarted') {
      bandState();
      placeList();
      goalList();
    }
    if (event.type === 'actStarted') {
      filterOptions();
      itemList();
    }
    if (event.type === 'triggerFired' || event.type === 'roomChanged') npcState();
  });
  render();

  return {
    element,
    column,
    addTool(tool) {
      actions.append(tool);
    },
    addSection(section, name) {
      const tab = addTab(name, [section]);
      if (name === kept && open === first) openTab(tab);
      else openTab(open);
    },
    turn(character, turn) {
      last = { character, turn };
      npcState();
    },
    frame() {
      if (!npc.hidden && session.state.talking !== last?.character) npcState();
    },
  };
}
