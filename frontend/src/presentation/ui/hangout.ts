import {
  approachingMusicians,
  freeMusicians,
  type HangoutMusician,
  type ModelId,
  SKILL_MAX,
  type Speaker,
  withBandName,
} from '../../domain';
import type { Renderer } from '../renderer';
import type { Session } from '../session';

const SVG = 'http://www.w3.org/2000/svg';
/** Eighth-note pair icon on a 24-unit grid for the Greenroom opener button. */
const MUSIC_NOTE = 'M9 18V5l12-2v13M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0zM21 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0z';
const CROSS = 'M7 7l10 10M17 7L7 17';
const PORTRAIT_PX = 160;
const ONLINE_WORLD = 'online';

export interface HangoutView {
  /** The Greenroom opener pill button, shown in the Online World with an approaching badge. */
  readonly button: HTMLElement;
  /** The modal Musicians' Hangout dialog overlay. */
  readonly element: HTMLElement;
  /** Whether the hangout modal is currently open (locks room input behind it). */
  open(): boolean;
  /** Locks/unlocks the opener button while another modal or conversation is active. */
  lock(locked: boolean): void;
  /** Whether a celebratory line from a just-recruited musician is already shown inside the hangout. */
  takes(by: Speaker): boolean;
}

interface Celebration {
  character: string;
  name: string;
  model: ModelId;
  instrumentName: string;
  line: string;
}

/**
 * Online Musicians' Hangout ("Greenroom"): a cozy indie-dusk lounge where currently free musicians
 * hang out between sets. Displays qualitative requirement pills (zero exact numbers), spotlights
 * musicians whose join requirements are already met so they approach the player directly, and lets
 * the player pick an instrument and recruit them through the story rules (`recruit` command).
 */
export function createHangoutView(
  doc: Document,
  session: Session,
  renderer: Partial<Pick<Renderer, 'thumbnail'>>,
  on: { click?(): void } = {},
): HangoutView {
  /** Cached 3D face thumbnails by model id. */
  const thumbnails = new Map<ModelId, string | null>();
  /** Chosen instrument per approaching musician id. */
  const chosenInstrument = new Map<string, string>();
  /** Most recent recruitment celebration shown inside the lounge. */
  let celebration: Celebration | null = null;
  /** Character currently being recruited during synchronous dispatch so speech doesn't duplicate behind the modal. */
  let recruiting: string | null = null;

  // --- Opener pill button (visible in the Online World) ---
  const button = doc.createElement('button');
  button.type = 'button';
  button.className = 'hangout-toggle';
  button.setAttribute('aria-haspopup', 'dialog');
  button.setAttribute('aria-controls', 'hangout-dialog');
  button.setAttribute('aria-expanded', 'false');
  button.setAttribute('aria-keyshortcuts', 'G');
  const buttonLabel = doc.createElement('span');
  buttonLabel.className = 'hangout-toggle-label';
  buttonLabel.textContent = 'Greenroom';
  const badge = doc.createElement('span');
  badge.className = 'hangout-badge';
  badge.setAttribute('aria-hidden', 'true');
  badge.hidden = true;
  button.append(svgIcon(doc, MUSIC_NOTE, 'hangout-toggle-icon'), buttonLabel, badge);

  // --- Modal lounge overlay ---
  const element = doc.createElement('div');
  element.className = 'hangout-view';
  element.id = 'hangout-dialog';
  element.hidden = true;
  element.setAttribute('role', 'dialog');
  element.setAttribute('aria-modal', 'true');
  element.setAttribute('aria-labelledby', 'hangout-title');

  const sheet = doc.createElement('div');
  sheet.className = 'hangout-sheet';

  const header = doc.createElement('header');
  header.className = 'hangout-header';
  const headerText = doc.createElement('div');
  headerText.className = 'hangout-header-text';
  const kicker = doc.createElement('p');
  kicker.className = 'hangout-kicker';
  kicker.textContent = 'Online · Greenroom';
  const title = doc.createElement('h2');
  title.className = 'hangout-title';
  title.id = 'hangout-title';
  title.textContent = "Musicians' Hangout";
  const subtitle = doc.createElement('p');
  subtitle.className = 'hangout-subtitle';
  subtitle.textContent = "Free musicians kicking back between sets. Hit their vibe and they'll come find you.";
  headerText.append(kicker, title, subtitle);

  const closeBtn = doc.createElement('button');
  closeBtn.type = 'button';
  closeBtn.className = 'hangout-close';
  closeBtn.setAttribute('aria-label', "Leave Musicians' Hangout");
  closeBtn.append(svgIcon(doc, CROSS, 'hangout-close-icon'));
  header.append(headerText, closeBtn);

  const celebrationBox = doc.createElement('div');
  celebrationBox.className = 'hangout-celebration';
  celebrationBox.setAttribute('role', 'status');
  celebrationBox.setAttribute('aria-live', 'polite');
  celebrationBox.hidden = true;

  const body = doc.createElement('div');
  body.className = 'hangout-body';

  sheet.append(header, celebrationBox, body);
  element.append(sheet);

  const isOnlineWorld = () => session.content.rooms[session.state.room]?.world === ONLINE_WORLD;
  const isOpen = () => !element.hidden;

  let renderAbort = new AbortController();

  const applyPortrait = (wrap: HTMLElement, name: string, model: ModelId, signal: AbortSignal) => {
    const initials = name
      .split(/[\s-]+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0]!.toUpperCase())
      .join('');
    const fallback = doc.createElement('span');
    fallback.className = 'hangout-monogram';
    fallback.setAttribute('aria-hidden', 'true');
    fallback.textContent = initials || '♪';
    wrap.append(fallback);

    const mountImg = (src: string) => {
      const img = doc.createElement('img');
      img.className = 'hangout-portrait-img';
      img.alt = '';
      img.decoding = 'async';
      img.src = src;
      wrap.replaceChildren(img);
    };

    if (thumbnails.has(model)) {
      const cached = thumbnails.get(model);
      if (cached) mountImg(cached);
      return;
    }
    const thumb = renderer.thumbnail?.bind(renderer);
    if (!thumb) return;
    void thumb(model, PORTRAIT_PX, 'face').then(
      (url) => {
        thumbnails.set(model, url);
        if (signal.aborted || !url) return;
        mountImg(url);
      },
      () => {
        thumbnails.set(model, null);
      },
    );
  };

  const makePips = (skill: number, label: string): HTMLElement => {
    const pips = doc.createElement('span');
    pips.className = 'hangout-pips';
    pips.setAttribute('aria-label', label);
    pips.title = label;
    for (let i = 1; i <= SKILL_MAX; i++) {
      const dot = doc.createElement('span');
      dot.className = i <= skill ? 'hangout-pip hangout-pip-filled' : 'hangout-pip';
      dot.setAttribute('aria-hidden', 'true');
      pips.append(dot);
    }
    return pips;
  };

  const renderCelebration = (signal: AbortSignal) => {
    if (!celebration) {
      celebrationBox.hidden = true;
      celebrationBox.replaceChildren();
      return;
    }
    celebrationBox.hidden = false;
    const portrait = doc.createElement('div');
    portrait.className = 'hangout-portrait hangout-portrait-sm';
    applyPortrait(portrait, celebration.name, celebration.model, signal);

    const text = doc.createElement('div');
    text.className = 'hangout-celebration-text';
    const headline = doc.createElement('p');
    headline.className = 'hangout-celebration-headline';
    headline.textContent = withBandName(
      `${celebration.name} joined {band} on ${celebration.instrumentName}!`,
      session.state.bandName,
    );
    const quote = doc.createElement('p');
    quote.className = 'hangout-celebration-line';
    quote.textContent = `“${celebration.line}”`;
    text.append(headline, quote);

    const dismiss = doc.createElement('button');
    dismiss.type = 'button';
    dismiss.className = 'hangout-celebration-dismiss';
    dismiss.setAttribute('aria-label', 'Dismiss announcement');
    dismiss.append(svgIcon(doc, CROSS, 'hangout-close-icon'));
    dismiss.addEventListener(
      'click',
      () => {
        celebration = null;
        renderCelebration(signal);
      },
      { signal },
    );

    celebrationBox.replaceChildren(portrait, text, dismiss);
  };

  const renderApproachingCard = (musician: HangoutMusician, signal: AbortSignal): HTMLElement => {
    const card = doc.createElement('article');
    card.className = 'hangout-card hangout-card-approaching';
    card.dataset.musician = musician.id;

    const currentInst = chosenInstrument.get(musician.id);
    const selected =
      musician.readyOptions.find((o) => o.instrument === currentInst) ?? musician.readyOptions[0]!;
    chosenInstrument.set(musician.id, selected.instrument);

    const top = doc.createElement('div');
    top.className = 'hangout-card-top';
    const portrait = doc.createElement('div');
    portrait.className = 'hangout-portrait';
    applyPortrait(portrait, musician.name, musician.model, signal);

    const info = doc.createElement('div');
    info.className = 'hangout-card-info';
    const nameRow = doc.createElement('div');
    nameRow.className = 'hangout-name-row';
    const nameEl = doc.createElement('h3');
    nameEl.className = 'hangout-name';
    nameEl.textContent = musician.name;
    const wave = doc.createElement('span');
    wave.className = 'hangout-wave-tag';
    wave.textContent = 'Wants to jam!';
    nameRow.append(nameEl, wave);

    const blurb = doc.createElement('p');
    blurb.className = 'hangout-blurb';
    blurb.textContent = withBandName(`Digging {band}'s vibe — ready to join up.`, session.state.bandName);
    info.append(nameRow, blurb);
    top.append(portrait, info);

    const controls = doc.createElement('div');
    controls.className = 'hangout-approach-controls';

    const choices = doc.createElement('div');
    choices.className = 'hangout-choices';
    if (musician.readyOptions.length > 1) {
      choices.setAttribute('role', 'group');
      choices.setAttribute('aria-label', `Instrument for ${musician.name}`);
      for (const option of musician.readyOptions) {
        const btn = doc.createElement('button');
        btn.type = 'button';
        btn.className = 'hangout-choice';
        btn.dataset.instrument = option.instrument;
        btn.setAttribute('aria-pressed', String(option.instrument === selected.instrument));
        const label = doc.createElement('span');
        label.className = 'hangout-choice-name';
        label.textContent = option.instrumentName;
        btn.append(label, makePips(option.skill, `${option.instrumentName}, ${option.skillLabel}`));
        btn.addEventListener(
          'click',
          () => {
            on.click?.();
            chosenInstrument.set(musician.id, option.instrument);
            renderBody();
          },
          { signal },
        );
        choices.append(btn);
      }
    } else {
      const solo = doc.createElement('span');
      solo.className = 'hangout-instrument-chip';
      const label = doc.createElement('span');
      label.textContent = selected.instrumentName;
      solo.append(label, makePips(selected.skill, `${selected.instrumentName}, ${selected.skillLabel}`));
      choices.append(solo);
    }

    const recruitBtn = doc.createElement('button');
    recruitBtn.type = 'button';
    recruitBtn.className = 'hangout-recruit';
    recruitBtn.textContent = `Recruit on ${selected.instrumentName}`;
    recruitBtn.addEventListener(
      'click',
      () => {
        on.click?.();
        const line = withBandName(selected.line, session.state.bandName);
        recruiting = musician.id;
        const events = session.dispatch({
          type: 'recruit',
          character: musician.id,
          deal: selected.dealId,
          ...(selected.isChoice && { choice: selected.instrument }),
        });
        recruiting = null;
        if (events.some((e) => e.type === 'joinedBand' && e.character === musician.id)) {
          celebration = {
            character: musician.id,
            name: musician.name,
            model: musician.model,
            instrumentName: selected.instrumentName,
            line,
          };
          chosenInstrument.delete(musician.id);
          if (!isOnlineWorld()) {
            close();
          } else {
            renderBody();
          }
        }
      },
      { signal },
    );

    controls.append(choices, recruitBtn);
    card.append(top, controls);
    return card;
  };

  const renderLoungeCard = (musician: HangoutMusician, signal: AbortSignal): HTMLElement => {
    const card = doc.createElement('article');
    card.className = 'hangout-card';
    card.dataset.musician = musician.id;

    const top = doc.createElement('div');
    top.className = 'hangout-card-top';
    const portrait = doc.createElement('div');
    portrait.className = 'hangout-portrait';
    applyPortrait(portrait, musician.name, musician.model, signal);

    const info = doc.createElement('div');
    info.className = 'hangout-card-info';
    const nameEl = doc.createElement('h3');
    nameEl.className = 'hangout-name';
    nameEl.textContent = musician.name;

    const instruments = doc.createElement('ul');
    instruments.className = 'hangout-instruments';
    instruments.setAttribute('role', 'list');
    instruments.setAttribute('aria-label', `${musician.name}'s instruments`);
    for (const inst of musician.plays) {
      const li = doc.createElement('li');
      li.className = 'hangout-instrument-chip';
      const label = doc.createElement('span');
      label.textContent = inst.name;
      li.append(label, makePips(inst.skill, `${inst.name}, ${inst.label}`));
      instruments.append(li);
    }

    info.append(nameEl, instruments);
    top.append(portrait, info);

    const reqs = doc.createElement('ul');
    reqs.className = 'hangout-reqs';
    reqs.setAttribute('role', 'list');
    reqs.setAttribute('aria-label', `What ${musician.name} is looking for`);
    for (const pillText of musician.requirements) {
      const li = doc.createElement('li');
      li.className = 'hangout-req-pill';
      li.textContent = pillText;
      reqs.append(li);
    }

    card.append(top, reqs);
    return card;
  };

  const renderBody = () => {
    renderAbort.abort();
    renderAbort = new AbortController();
    const { signal } = renderAbort;

    renderCelebration(signal);

    const musicians = freeMusicians(session.content, session.state);
    const approaching = musicians.filter((m) => m.approaching);
    const browsing = musicians.filter((m) => !m.approaching);

    const sections: HTMLElement[] = [];

    if (approaching.length > 0) {
      const sec = doc.createElement('section');
      sec.className = 'hangout-section hangout-section-approaching';
      const heading = doc.createElement('h3');
      heading.className = 'hangout-section-title hangout-section-title-approaching';
      const dot = doc.createElement('span');
      dot.className = 'hangout-ping-dot';
      dot.setAttribute('aria-hidden', 'true');
      heading.append(dot, 'Approaching you');
      const list = doc.createElement('div');
      list.className = 'hangout-approaching-list';
      for (const m of approaching) list.append(renderApproachingCard(m, signal));
      sec.append(heading, list);
      sections.push(sec);
    }

    if (browsing.length > 0) {
      const sec = doc.createElement('section');
      sec.className = 'hangout-section';
      const heading = doc.createElement('h3');
      heading.className = 'hangout-section-title';
      heading.textContent = approaching.length > 0 ? 'Also in the Greenroom' : 'Hanging out';
      const grid = doc.createElement('div');
      grid.className = 'hangout-grid';
      for (const m of browsing) grid.append(renderLoungeCard(m, signal));
      sec.append(heading, grid);
      sections.push(sec);
    }

    if (musicians.length === 0) {
      const empty = doc.createElement('p');
      empty.className = 'hangout-empty';
      empty.textContent = withBandName(
        "The greenroom's empty — everybody's already in {band}!",
        session.state.bandName,
      );
      sections.push(empty);
    }

    body.replaceChildren(...sections);
  };

  const syncButton = () => {
    const online = isOnlineWorld();
    button.hidden = !online;
    if (!online) {
      if (isOpen()) close();
      return;
    }
    const approaching = approachingMusicians(session.content, session.state);
    const count = approaching.length;
    button.toggleAttribute('data-approaching', count > 0);
    badge.hidden = count === 0;
    badge.textContent = count > 0 ? String(count) : '';
    const aria =
      count > 0
        ? `Musicians' Hangout (Greenroom) — ${count === 1 ? '1 musician wants to jam' : `${count} musicians want to jam`}`
        : "Musicians' Hangout (Greenroom)";
    button.setAttribute('aria-label', aria);
    button.title = count > 0 ? 'Greenroom — musicians approaching you (G)' : "Musicians' Hangout (G)";
  };

  function openDialog() {
    if (!isOnlineWorld() || isOpen()) return;
    celebration = null;
    element.hidden = false;
    button.setAttribute('aria-expanded', 'true');
    renderBody();
    const firstAction = element.querySelector<HTMLElement>('.hangout-recruit') ?? closeBtn;
    firstAction.focus();
  }

  function close() {
    if (!isOpen()) return;
    const focused = element.contains(doc.activeElement);
    element.hidden = true;
    button.setAttribute('aria-expanded', 'false');
    celebration = null;
    if (focused && !button.hidden) button.focus();
  }

  button.addEventListener('click', () => {
    on.click?.();
    if (isOpen()) close();
    else openDialog();
  });

  closeBtn.addEventListener('click', () => {
    on.click?.();
    close();
  });

  // Clicking the backdrop outside the sheet closes the lounge; nothing behind it takes input.
  element.addEventListener('pointerdown', (event) => event.stopPropagation());
  element.addEventListener('click', (event) => {
    event.stopPropagation();
    if (event.target === element) close();
  });

  doc.addEventListener(
    'keydown',
    (event) => {
      if (isOpen() && event.key === 'Escape') {
        event.preventDefault();
        event.stopPropagation();
        close();
        return;
      }
      if (
        !button.hidden &&
        !event.ctrlKey &&
        !event.metaKey &&
        !event.altKey &&
        event.key.toLowerCase() === 'g'
      ) {
        const target = event.target as HTMLElement | null;
        if (target?.closest('input, textarea, select, [contenteditable="true"]')) return;
        if (!isOpen() && button.closest('[inert]')) return;
        event.preventDefault();
        if (isOpen()) close();
        else openDialog();
      }
    },
    true,
  );

  session.subscribe((event) => {
    if (
      [
        'roomChanged',
        'joinedBand',
        'leftBand',
        'statChanged',
        'itemAdded',
        'itemRemoved',
        'pickedUp',
        'actStarted',
        'dayStarted',
        'dayEnded',
        'eveStarted',
        'bandNamed',
        'weekClosed',
        'dealGiven',
        'goalReached',
        'saved',
      ].includes(event.type)
    ) {
      syncButton();
      if (isOpen()) renderBody();
    }
  });

  syncButton();

  return {
    button,
    element,
    open: isOpen,
    lock(locked) {
      button.toggleAttribute('inert', locked);
    },
    takes(by) {
      return isOpen() && ((recruiting !== null && by === recruiting) || (celebration !== null && by === celebration.character));
    },
  };
}

function svgIcon(doc: Document, d: string, className: string): SVGSVGElement {
  const svg = doc.createElementNS(SVG, 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('class', className);
  const path = doc.createElementNS(SVG, 'path');
  path.setAttribute('d', d);
  svg.append(path);
  return svg;
}
