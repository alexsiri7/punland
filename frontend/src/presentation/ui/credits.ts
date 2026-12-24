import type { Act } from '../../domain';
import type { Session } from '../session';

export interface CreditsView {
  readonly element: HTMLElement;
  /** Whether the finale & credits overlay is currently visible. */
  open(): boolean;
  /** Dismisses the overlay so the player can keep exploring. */
  close(): void;
  /** Unsubscribes from session events and document keyboard listeners. */
  destroy(): void;
}

export interface CreditsOptions {
  /** Called when the player chooses "Back to title"; defaults to reloading the page. */
  onReturnToTitle?: () => void;
}

interface EndingCopy {
  readonly theme: '4-star' | '4-band' | 'custom';
  readonly kicker: string;
  readonly headline: string;
  readonly subtitle: string;
  readonly epilogue: string;
  readonly isPunland: boolean;
}

interface CreditGroup {
  readonly heading: string;
  readonly entries: readonly { role?: string; name: string }[];
}

/**
 * Returns the current act if it is a final act (no `next` transitions) and every top-level goal
 * of that act has been reached; otherwise null.
 */
export function completedFinalAct(session: Pick<Session, 'content' | 'state'>): Act | null {
  const act = session.content.acts.find((a) => a.id === session.state.act);
  if (!act) return null;
  if (act.next && act.next.length > 0) return null;
  if (act.goals.length === 0) return null;
  return act.goals.every((g) => session.state.goals.includes(g.id)) ? act : null;
}

/** Tune Story's endings (docs: "Tune Story: the endings"), by final act. */
export const ENDINGS: Readonly<Record<string, Omit<EndingCopy, 'kicker' | 'isPunland'>>> = {
  '4-star': {
    theme: '4-star',
    headline: 'HEADLINING PUNLAND',
    subtitle:
      "From the open mic at The Three Crows to Bark's old flat, gold discs on the wall. Every stray in Punland knows your name.",
    epilogue: 'Thanks for playing Tune Story — solo spotlight secured.',
  },
  '4-band': {
    theme: '4-band',
    headline: 'THE BOWL IS SOLD OUT',
    subtitle:
      'A stadium singing your song back to you. You did not just find your sound — you found the band to play it with.',
    epilogue: 'Thanks for playing Tune Story — see you on tour.',
  },
  '4-online': {
    theme: 'custom',
    headline: 'TRENDING FOREVER',
    subtitle: 'Every post, every share, every photo: the whole of Punland scrolled past your band, and stopped.',
    epilogue: 'Thanks for playing Tune Story — like and subscribe.',
  },
  '4-songwriter': {
    theme: 'custom',
    headline: 'THE SONGWRITER',
    subtitle: "The Song Master's student, and now his partner. Every hit in Punland has your name somewhere in it.",
    epilogue: 'Thanks for playing Tune Story — keep dreaming them up.',
  },
  '4-jingle': {
    theme: 'custom',
    headline: 'BETWEEN THE TINS',
    subtitle: 'Your voice plays in the Co-op every hour, between the beans and the bargains. The money is good.',
    epilogue: 'Thanks for playing Tune Story — try singing for yourself next time.',
  },
  '4-home': {
    theme: 'custom',
    headline: 'HOME',
    subtitle: 'No songs, no followers: a coach ticket and a guitar. Back in Literal Village, with a future that is yours to write.',
    epilogue: 'Thanks for playing Tune Story — the next song is yours.',
  },
};

function endingCopy(act: Act): EndingCopy {
  const ending = ENDINGS[act.id];
  if (ending) return { ...ending, kicker: `Finale · ${act.name}`, isPunland: true };
  return {
    theme: 'custom',
    kicker: act.name ? `Finale · ${act.name}` : 'Finale',
    headline: 'CURTAIN CALL',
    subtitle: act.name
      ? `You reached the end of ${act.name}. Every objective is complete and the final note hangs in the dusk air.`
      : 'Every final objective is complete. Thanks for playing.',
    epilogue: 'Thanks for playing.',
    isPunland: false,
  };
}

function buildCredits(session: Session, ending: EndingCopy): CreditGroup[] {
  const protagonist = session.content.protagonist?.name || 'The Protagonist';
  if (!ending.isPunland) {
    return [
      {
        heading: 'Starring',
        entries: [{ name: protagonist }],
      },
      {
        heading: 'Built With',
        entries: [
          { role: 'Engine', name: 'Punland Adventure Engine' },
          { role: '3D & Web', name: 'Three.js · Vite · TypeScript' },
          { role: 'Typography', name: 'Bebas Neue · Inter' },
        ],
      },
      {
        heading: 'Thank You',
        entries: [{ name: ending.epilogue }],
      },
    ];
  }

  return [
    {
      heading: 'Tune Story',
      entries: [
        { role: 'Created by', name: 'Alex Siri' },
        { role: 'Setting', name: 'Punland · Outside The Three Crows' },
      ],
    },
    {
      heading: 'Starring',
      entries: [
        { role: 'Lead Guitar & Vocals', name: protagonist },
        { role: 'The Three Crows', name: 'Sheryl Caw · Edgar Allan Caw · Russell Caw' },
        { role: 'Around Punland', name: 'The buskers, shopkeepers, rivals, and dreamers of the High Street' },
      ],
    },
    {
      heading: 'Craft & Technology',
      entries: [
        { role: 'Visual Style', name: 'Indie Dusk · Two-Tone Toon Shading & Fine Grain' },
        { role: 'Engine', name: 'Three.js · TypeScript · Vite' },
        { role: 'Typography', name: 'Bebas Neue · Inter (OFL)' },
      ],
    },
    {
      heading: 'Special Thanks',
      entries: [
        { name: 'Everyone who came down the basement stairs to The Holding Pen.' },
        { name: ending.epilogue },
      ],
    },
  ];
}

/**
 * The Act 4 finale & credits presentation: watches `session` for completion of a final act
 * (an act with no `next` acts whose top-level goals are all reached) and presents an accessible,
 * indie-dusk finale dialog with distinct framing for The Star (`4-star`), The Band (`4-band`),
 * and any custom Annie game.
 */
export function createCreditsView(doc: Document, session: Session, options: CreditsOptions = {}): CreditsView {
  const element = doc.createElement('div');
  element.className = 'credits-overlay';
  element.hidden = true;
  element.setAttribute('role', 'dialog');
  element.setAttribute('aria-modal', 'true');
  element.setAttribute('aria-labelledby', 'credits-headline');
  element.setAttribute('aria-describedby', 'credits-subtitle');

  const card = doc.createElement('div');
  card.className = 'credits-card';

  const header = doc.createElement('header');
  header.className = 'credits-header';

  const kicker = doc.createElement('p');
  kicker.className = 'credits-kicker';

  const headline = doc.createElement('h2');
  headline.id = 'credits-headline';
  headline.className = 'credits-headline';

  const subtitle = doc.createElement('p');
  subtitle.id = 'credits-subtitle';
  subtitle.className = 'credits-subtitle';

  header.append(kicker, headline, subtitle);

  const roll = doc.createElement('div');
  roll.className = 'credits-roll';
  roll.tabIndex = 0;
  roll.setAttribute('aria-label', 'Credits');

  const track = doc.createElement('div');
  track.className = 'credits-track';
  roll.append(track);

  const actions = doc.createElement('div');
  actions.className = 'credits-actions';

  const keepExploring = doc.createElement('button');
  keepExploring.type = 'button';
  keepExploring.className = 'credits-btn credits-btn-primary';
  keepExploring.dataset.action = 'explore';
  keepExploring.textContent = 'Keep exploring';

  const backToTitle = doc.createElement('button');
  backToTitle.type = 'button';
  backToTitle.className = 'credits-btn';
  backToTitle.dataset.action = 'title';
  backToTitle.textContent = 'Back to title';

  actions.append(keepExploring, backToTitle);
  card.append(header, roll, actions);
  element.append(card);

  const shownActs = new Set<string>();
  let previousFocus: HTMLElement | null = null;

  const populateCredits = (ending: EndingCopy) => {
    const groups = buildCredits(session, ending);
    track.replaceChildren(
      ...groups.map((group) => {
        const section = doc.createElement('section');
        section.className = 'credits-group';
        const heading = doc.createElement('h3');
        heading.className = 'credits-group-heading';
        heading.textContent = group.heading;
        const list = doc.createElement('ul');
        list.className = 'credits-list';
        list.setAttribute('role', 'list');
        for (const item of group.entries) {
          const li = doc.createElement('li');
          li.className = 'credits-entry';
          if (item.role) {
            const role = doc.createElement('span');
            role.className = 'credits-role';
            role.textContent = item.role;
            const name = doc.createElement('span');
            name.className = 'credits-name';
            name.textContent = item.name;
            li.append(role, name);
          } else {
            const name = doc.createElement('span');
            name.className = 'credits-name credits-name-solo';
            name.textContent = item.name;
            li.append(name);
          }
          list.append(li);
        }
        section.append(heading, list);
        return section;
      }),
    );
  };

  const show = (act: Act) => {
    const ending = endingCopy(act);
    element.dataset.ending = ending.theme;
    kicker.textContent = ending.kicker;
    headline.textContent = ending.headline;
    subtitle.textContent = ending.subtitle;
    populateCredits(ending);

    previousFocus = doc.activeElement instanceof HTMLElement ? doc.activeElement : null;
    element.hidden = false;
    roll.scrollTop = 0;
    // Restart roll drift animation cleanly on each opening.
    track.classList.remove('credits-rolling');
    void track.offsetWidth;
    track.classList.add('credits-rolling');
    keepExploring.focus({ preventScroll: true });
  };

  const close = () => {
    if (element.hidden) return;
    element.hidden = true;
    track.classList.remove('credits-rolling');
    if (previousFocus && previousFocus.isConnected) {
      previousFocus.focus({ preventScroll: true });
    }
    previousFocus = null;
  };

  const busy = () =>
    session.state.talking != null || session.state.chat != null || session.state.cue != null;

  const checkFinale = () => {
    const completed = completedFinalAct(session);
    if (!completed || shownActs.has(completed.id)) return;
    if (busy()) return;
    shownActs.add(completed.id);
    show(completed);
  };

  const unsubscribe = session.subscribe((event) => {
    if (event.type === 'goalUnreached') {
      if (!completedFinalAct(session)) shownActs.delete(session.state.act);
      return;
    }
    checkFinale();
  });

  keepExploring.addEventListener('click', (event) => {
    event.stopPropagation();
    close();
  });

  backToTitle.addEventListener('click', (event) => {
    event.stopPropagation();
    if (options.onReturnToTitle) options.onReturnToTitle();
    else doc.defaultView?.location.reload();
  });

  element.addEventListener('click', (event) => event.stopPropagation());
  element.addEventListener('pointerdown', (event) => event.stopPropagation());

  const focusables = (): HTMLElement[] => [roll, keepExploring, backToTitle];

  const onKeyDown = (event: KeyboardEvent) => {
    if (element.hidden) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      close();
      return;
    }
    if (event.key === 'Tab') {
      const items = focusables();
      const first = items[0]!;
      const last = items[items.length - 1]!;
      const active = doc.activeElement;
      if (event.shiftKey) {
        if (active === first || !element.contains(active)) {
          event.preventDefault();
          last.focus({ preventScroll: true });
        }
      } else if (active === last || !element.contains(active)) {
        event.preventDefault();
        first.focus({ preventScroll: true });
      }
    }
  };
  doc.addEventListener('keydown', onKeyDown, true);

  return {
    element,
    open: () => !element.hidden,
    close,
    destroy() {
      unsubscribe();
      doc.removeEventListener('keydown', onKeyDown, true);
      close();
    },
  };
}
