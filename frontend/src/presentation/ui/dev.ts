import { type DialogueTurn, firedKey, type GameEvent, type Goal, statValue } from '../../domain';
import type { Session } from '../session';

/** One selectable model option in the dev-mode Character AI setting (issue #702). */
export interface CharacterAiOption {
  readonly id: string;
  readonly label: string;
  /** True when the option can be selected on this device (ready or explicitly loadable). */
  readonly available: boolean;
  /** True when the model is supported here but must be loaded/downloaded before answering. */
  readonly loadable?: boolean;
  /** Short reason shown next to an unavailable or not-yet-loaded option. */
  readonly reason?: string;
}

/** Dev-only store for which model answers character dialogue (app/dev.ts; never in production). */
export interface CharacterAiStore {
  selected(): string;
  select(id: string): void;
  options(): Promise<readonly CharacterAiOption[]>;
  load?(id: string, onProgress?: (text: string) => void): Promise<readonly CharacterAiOption[]>;
}

/** Whether dev mode is on, kept between visits (app/game.ts gives it the browser's storage). */
export interface DevStore {
  on(): boolean;
  set(on: boolean): void;
  /** Dev-only Character AI selector; omitted when unavailable. */
  ai?: CharacterAiStore;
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
 * away (`devItem`); the places on the map, ticked while shown, and ticking or unticking one meets
 * its conditions or unmeets one (`devPlace`); the act's objectives as a tree, ticked while reached,
 * and ticking one reaches it as the game would (`devGoal`); and while the player talks with a character, what the backend says the
 * character was told and holds that turn (its brief and triggers), with its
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
  const aiSection = doc.createElement('section');
  aiSection.className = 'dev-ai';
  aiSection.setAttribute('aria-label', 'Dev: Character AI');
  aiSection.hidden = true;
  /** The lists, one panel under the button that scrolls. */
  const lists = doc.createElement('div');
  lists.className = 'dev-lists';
  lists.append(aiLabLink, aiSection, band, items, places, goals);
  element.append(toggle, lists, npc);

  let on = store.on();
  let last: { character: string; turn: DialogueTurn } | null = null;
  let aiOptions: readonly CharacterAiOption[] = [];
  let aiLoadingId: string | null = null;
  let aiStatusText = '';
  let aiRefreshToken = 0;

  const renderAi = () => {
    const ai = store.ai;
    aiSection.hidden = !on || !ai;
    if (aiSection.hidden || !ai) return;
    const heading = doc.createElement('h3');
    heading.textContent = 'Character AI';
    const list = doc.createElement('ul');
    list.className = 'dev-ai-options';
    const current = ai.selected();
    for (const option of aiOptions) {
      const entry = doc.createElement('li');
      const label = doc.createElement('label');
      if (!option.available) label.className = 'disabled';
      const radio = doc.createElement('input');
      radio.type = 'radio';
      radio.name = 'dev-character-ai';
      radio.value = option.id;
      radio.checked = current === option.id;
      radio.disabled = !option.available;
      radio.addEventListener('change', () => {
        if (!radio.checked) return;
        ai.select(option.id);
        renderAi();
      });
      const text = doc.createElement('span');
      text.textContent = ` ${option.label}`;
      label.append(radio, text);
      if (option.reason) {
        const reason = doc.createElement('span');
        reason.className = 'dev-ai-reason';
        reason.textContent = ` (${option.reason})`;
        label.append(reason);
      }
      entry.append(label);
      if (option.loadable && ai.load) {
        const loadBtn = doc.createElement('button');
        loadBtn.type = 'button';
        loadBtn.className = 'dev-ai-load';
        loadBtn.textContent = aiLoadingId === option.id ? 'Loading…' : 'Load';
        loadBtn.disabled = aiLoadingId !== null;
        loadBtn.addEventListener('click', () => {
          if (aiLoadingId !== null || !ai.load) return;
          aiLoadingId = option.id;
          aiStatusText = `Loading ${option.label}…`;
          renderAi();
          void ai
            .load(option.id, (progressText) => {
              aiStatusText = progressText;
              const statusEl = aiSection.querySelector<HTMLElement>('.dev-ai-status');
              if (statusEl) {
                statusEl.textContent = aiStatusText;
                statusEl.hidden = !aiStatusText;
              }
            })
            .then((updated) => {
              aiOptions = updated;
              aiStatusText = '';
            })
            .catch((err) => {
              aiStatusText = err instanceof Error ? err.message : String(err);
            })
            .finally(() => {
              aiLoadingId = null;
              renderAi();
            });
        });
        entry.append(loadBtn);
      }
      list.append(entry);
    }
    const status = doc.createElement('p');
    status.className = 'dev-ai-status';
    status.textContent = aiStatusText;
    status.hidden = aiStatusText === '';
    aiSection.replaceChildren(heading, list, status);
  };

  const refreshAi = () => {
    const ai = store.ai;
    if (!ai) return;
    const token = ++aiRefreshToken;
    void ai
      .options()
      .then((opts) => {
        if (token !== aiRefreshToken) return;
        aiOptions = opts;
        renderAi();
      })
      .catch(() => {
        // Keep existing options if probing fails.
      });
  };

  const itemList = () => {
    const heading = doc.createElement('h3');
    heading.textContent = 'Items';
    const list = doc.createElement('ul');
    const carried = new Set(session.state.inventory.carried);
    for (const [id, item] of Object.entries(session.content.items)) {
      list.append(checkbox(item.name, carried.has(id), (on) => session.dispatch({ type: 'devItem', item: id, carried: on })));
    }
    items.replaceChildren(heading, list);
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
        const shown = session.isPresent(hotspot);
        list.append(checkbox(hotspot.name, shown, (on) => session.dispatch({ type: 'devPlace', room, hotspot: hotspot.id, shown: on })));
      }
    }
    places.hidden = !on || list.childElementCount === 0;
    places.replaceChildren(heading, list);
  };

  /** The act being played's objectives, as a tree, hidden ones too. */
  const goalList = () => {
    const act = session.content.acts.find((a) => a.id === session.state.act);
    const heading = doc.createElement('h3');
    heading.textContent = act ? `Objectives: ${act.name}` : 'Objectives';
    const reached = new Set<string>(session.state.goals);
    const tree = (list: readonly Goal[]): HTMLUListElement => {
      const ul = doc.createElement('ul');
      for (const goal of list) {
        const name = goal.hidden && !session.state.addedGoals.includes(goal.id) ? `${goal.name} (hidden)` : goal.name;
        const entry = checkbox(name, reached.has(goal.id), (on) => session.dispatch({ type: 'devGoal', goal: goal.id, reached: on }));
        if (goal.goals) entry.append(tree(goal.goals));
        ul.append(entry);
      }
      return ul;
    };
    goals.hidden = !on;
    goals.replaceChildren(heading, tree(act?.goals ?? []));
  };

  const row = (term: string, value: string) => {
    const dt = doc.createElement('dt');
    dt.textContent = term;
    const dd = doc.createElement('dd');
    dd.textContent = value;
    return [dt, dd];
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
      facts.append(...row(stat.hidden ? `${stat.name} (hidden)` : stat.name, String(value)));
    }
    const children: HTMLElement[] = [heading, facts];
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
    npc.hidden = !on || last === null || session.state.talking !== last.character;
    if (npc.hidden || !last) return;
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
    aiSection.hidden = !on || !store.ai;
    band.hidden = !on;
    items.hidden = !on;
    places.hidden = !on;
    goals.hidden = !on;
    lists.hidden = !on;
    if (on) {
      renderAi();
      refreshAi();
      bandState();
      itemList();
      placeList();
      goalList();
    }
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
    // Each change of state ends in a save: places and objectives follow it.
    if (event.type === 'saved' || event.type === 'actStarted') {
      bandState();
      placeList();
      goalList();
    }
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
