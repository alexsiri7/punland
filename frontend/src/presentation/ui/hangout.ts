import {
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
const CROSS = 'M7 7l10 10M17 7L7 17';
const PORTRAIT_PX = 160;

export interface HangoutView {
  /** The compact in-world musician recruitment card overlay. */
  readonly element: HTMLElement;
  /** Whether a musician card is currently open (locks room input behind it). */
  open(): boolean;
  /** Whether a line spoken by `by` is shown inside this card instead of over the room. */
  takes(by: Speaker): boolean;
}

/**
 * Compact, tactile in-world musician card for Greenroom Park. Opened by the `recruitCard` effect
 * when the player walks up to a free musician in the park. Shows their 3D face portrait,
 * instruments + qualitative skill pips (zero exact numbers), qualitative requirement pills, and —
 * when their join deal is ready — an instrument picker and one-click Recruit button.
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
  /** Character currently shown in the card, or null when closed. */
  let activeCharacter: string | null = null;

  const element = doc.createElement('div');
  element.className = 'hangout-view';
  element.id = 'hangout-dialog';
  element.hidden = true;
  element.setAttribute('role', 'dialog');
  element.setAttribute('aria-modal', 'true');
  element.setAttribute('aria-labelledby', 'hangout-title');

  const sheet = doc.createElement('div');
  sheet.className = 'hangout-sheet hangout-sheet-compact';

  const header = doc.createElement('header');
  header.className = 'hangout-header';
  const headerText = doc.createElement('div');
  headerText.className = 'hangout-header-text';
  const kicker = doc.createElement('p');
  kicker.className = 'hangout-kicker';
  kicker.textContent = 'Greenroom Park';
  const title = doc.createElement('h2');
  title.className = 'hangout-title';
  title.id = 'hangout-title';
  title.textContent = 'Musician';
  headerText.append(kicker, title);

  const closeBtn = doc.createElement('button');
  closeBtn.type = 'button';
  closeBtn.className = 'hangout-close';
  closeBtn.setAttribute('aria-label', 'Close musician card');
  closeBtn.append(svgIcon(doc, CROSS, 'hangout-close-icon'));
  header.append(headerText, closeBtn);

  const body = doc.createElement('div');
  body.className = 'hangout-body';

  sheet.append(header, body);
  element.append(sheet);

  const isOpen = () => !element.hidden && activeCharacter !== null;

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

  const renderCard = (musician: HangoutMusician, signal: AbortSignal): HTMLElement => {
    const card = doc.createElement('article');
    card.className = musician.approaching ? 'hangout-card hangout-card-approaching' : 'hangout-card';
    card.dataset.musician = musician.id;

    const top = doc.createElement('div');
    top.className = 'hangout-card-top';
    const portrait = doc.createElement('div');
    portrait.className = 'hangout-portrait';
    applyPortrait(portrait, musician.name, musician.model, signal);

    const info = doc.createElement('div');
    info.className = 'hangout-card-info';

    if (musician.approaching) {
      const nameRow = doc.createElement('div');
      nameRow.className = 'hangout-name-row';
      const wave = doc.createElement('span');
      wave.className = 'hangout-wave-tag';
      wave.textContent = 'Wants to jam!';
      nameRow.append(wave);

      const blurb = doc.createElement('p');
      blurb.className = 'hangout-blurb';
      blurb.textContent = withBandName(`Digging {band}'s vibe — ready to join up.`, session.state.bandName);
      info.append(nameRow, blurb);
    }

    if (!musician.approaching || musician.readyOptions.length <= 1) {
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
      info.append(instruments);
    }

    top.append(portrait, info);
    card.append(top);

    if (musician.approaching) {
      const currentInst = chosenInstrument.get(musician.id);
      const selected =
        musician.readyOptions.find((o) => o.instrument === currentInst) ?? musician.readyOptions[0]!;
      chosenInstrument.set(musician.id, selected.instrument);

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
      recruitBtn.textContent = `Recruit on ${selected.instrumentName}${selected.endsDay ? ' (ends day)' : ''}`;
      recruitBtn.addEventListener(
        'click',
        () => {
          on.click?.();
          const events = session.dispatch({
            type: 'recruit',
            character: musician.id,
            deal: selected.dealId,
            ...(selected.isChoice && { choice: selected.instrument }),
          });
          if (events.some((e) => e.type === 'joinedBand' && e.character === musician.id)) {
            chosenInstrument.delete(musician.id);
            close();
          }
        },
        { signal },
      );

      controls.append(choices, recruitBtn);
      card.append(controls);
    } else {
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
      card.append(reqs);
    }

    return card;
  };

  const renderBody = () => {
    renderAbort.abort();
    renderAbort = new AbortController();
    const { signal } = renderAbort;

    if (!activeCharacter) return;
    const musician = freeMusicians(session.content, session.state).find((m) => m.id === activeCharacter);
    if (!musician) {
      close();
      return;
    }

    title.textContent = musician.name;
    body.replaceChildren(renderCard(musician, signal));
  };

  function openFor(characterId: string) {
    const musician = freeMusicians(session.content, session.state).find((m) => m.id === characterId);
    if (!musician) return;
    activeCharacter = characterId;
    element.hidden = false;
    renderBody();
    const firstAction = element.querySelector<HTMLElement>('.hangout-recruit') ?? closeBtn;
    firstAction.focus();
  }

  function close() {
    if (element.hidden && activeCharacter === null) return;
    renderAbort.abort();
    activeCharacter = null;
    element.hidden = true;
    body.replaceChildren();
  }

  closeBtn.addEventListener('click', () => {
    on.click?.();
    close();
  });

  // Clicking the backdrop outside the card closes it; nothing behind it takes input.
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
      }
    },
    true,
  );

  session.subscribe((event) => {
    if (event.type === 'recruitCardOpened') {
      openFor(event.character);
      return;
    }
    if (event.type === 'roomChanged') {
      close();
      return;
    }
    if (
      isOpen() &&
      [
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
      renderBody();
    }
  });

  return {
    element,
    open: isOpen,
    takes() {
      return false;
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
