import {
  bandHarmony,
  canPlayInstrument,
  type GameEvent,
  instrumentFit,
  playableInstrumentsOfBand,
  playsOf,
  PROTAGONIST_STAGE_ID,
  resolveStagePositions,
  SKILL_MAX,
  STAGE_SLOT_LABELS,
  type StageSlot,
  withBandName,
} from '../../domain';
import type { Session } from '../session';

/** How far a press moves, in CSS px, before it becomes a drag instead of a click. */
export const LINEUP_DRAG_PX = 6;

/** How long a pop or shake visual reaction lasts on a card, in ms. */
const REACT_MS = 520;

const SVG = 'http://www.w3.org/2000/svg';

/** Back row is drawn above front row so the bottom edge faces the crowd. */
const STAGE_ROWS: readonly { label: string; slots: readonly StageSlot[] }[] = [
  { label: 'Back line', slots: ['back-left', 'back-center', 'back-right'] },
  { label: 'Front line', slots: ['front-left', 'front-center', 'front-right'] },
];

type Selection =
  | { kind: 'member'; id: string }
  | { kind: 'instrument'; id: string }
  | { kind: 'member-instrument'; character: string; instrument: string };

type DragPayload =
  | { kind: 'member'; id: string; label: string }
  | { kind: 'instrument'; id: string; label: string }
  | { kind: 'member-instrument'; character: string; instrument: string; label: string };

type CalloutTone = 'info' | 'good' | 'warn' | 'bad';

export interface BandLineupView {
  /** Full-screen indie-dusk stage rearrangement dialog overlay. */
  readonly element: HTMLElement;
  /** Floating button shown on the Band Page (`feed` / `feed-later`) to open the lineup editor. */
  readonly trigger: HTMLButtonElement;
  /** Whether the lineup overlay is currently open. */
  open(): boolean;
}

/**
 * Interactive Band Page rearrangement UI mode: lets the player drag band members (and the
 * protagonist) around stage positions and drag/assign or swap instruments with immediate skill,
 * fit, and harmony feedback. Supports pointer drag-and-drop (mouse + touch) and full click /
 * keyboard accessibility.
 */
export function createBandLineupView(
  doc: Document,
  session: Session,
  on?: { click?: () => void },
): BandLineupView {
  const trigger = doc.createElement('button');
  trigger.type = 'button';
  trigger.className = 'band-lineup-open';
  trigger.hidden = true;
  trigger.setAttribute('aria-label', 'Arrange band stage lineup');
  trigger.append(svgIcon(doc, STAGE_ICON, 'band-lineup-open-icon'));
  const triggerText = doc.createElement('span');
  triggerText.className = 'band-lineup-open-label';
  triggerText.textContent = 'Arrange band';
  const triggerBadge = doc.createElement('span');
  triggerBadge.className = 'band-lineup-open-count';
  trigger.append(triggerText, triggerBadge);

  trigger.addEventListener('click', () => {
    on?.click?.();
    session.dispatch({ type: 'openBandLineup' });
  });

  const element = doc.createElement('div');
  element.className = 'band-lineup-view';
  element.hidden = true;
  element.setAttribute('role', 'dialog');
  element.setAttribute('aria-modal', 'true');

  const sheet = doc.createElement('div');
  sheet.className = 'band-lineup-sheet';

  const header = doc.createElement('header');
  header.className = 'band-lineup-header';
  const titleWrap = doc.createElement('div');
  titleWrap.className = 'band-lineup-title-wrap';
  const title = doc.createElement('h2');
  title.className = 'band-lineup-title';
  title.id = 'band-lineup-title';
  element.setAttribute('aria-labelledby', title.id);
  const subtitle = doc.createElement('p');
  subtitle.className = 'band-lineup-subtitle';
  subtitle.textContent = 'Drag musicians to rearrange the stage, or drag instruments onto bandmates.';
  titleWrap.append(title, subtitle);

  const doneBtn = doc.createElement('button');
  doneBtn.type = 'button';
  doneBtn.className = 'band-lineup-close';
  doneBtn.textContent = 'Done';
  header.append(titleWrap, doneBtn);

  const feedbackBar = doc.createElement('div');
  feedbackBar.className = 'band-lineup-feedback';
  const harmonyText = doc.createElement('p');
  harmonyText.className = 'band-lineup-harmony';
  const pills = doc.createElement('div');
  pills.className = 'band-lineup-pills';
  feedbackBar.append(harmonyText, pills);

  const callout = doc.createElement('p');
  callout.className = 'band-lineup-callout';
  callout.setAttribute('role', 'status');
  callout.setAttribute('aria-live', 'polite');
  callout.hidden = true;

  const stage = doc.createElement('section');
  stage.className = 'band-lineup-stage';
  stage.setAttribute('aria-label', 'Stage layout');

  const rack = doc.createElement('section');
  rack.className = 'band-lineup-rack';
  rack.setAttribute('aria-label', 'Instrument rack');

  const ghost = doc.createElement('div');
  ghost.className = 'band-drag-ghost';
  ghost.hidden = true;
  ghost.setAttribute('aria-hidden', 'true');

  sheet.append(header, feedbackBar, callout, stage, rack);
  element.append(sheet, ghost);

  let selected: Selection | null = null;
  let calloutState: { text: string; tone: CalloutTone } | null = null;
  let reacted: { member: string; kind: 'pop' | 'shake' } | null = null;
  let reactTimer: ReturnType<typeof setTimeout> | undefined;

  let drag: {
    pointerId: number;
    startX: number;
    startY: number;
    payload: DragPayload;
    active: boolean;
    hoverSlot: StageSlot | null;
    hoverMember: string | null;
  } | null = null;
  let suppressClick = false;

  const nameOfMember = (id: string): string => {
    if (id === PROTAGONIST_STAGE_ID) return session.content.protagonist.name;
    return Object.hasOwn(session.content.characters, id) ? session.content.characters[id]!.name : id;
  };

  const nameOfInstrument = (id: string): string =>
    Object.hasOwn(session.content.instruments, id) ? session.content.instruments[id]!.name : id;

  const setCallout = (text: string, tone: CalloutTone = 'info') => {
    calloutState = { text, tone };
    callout.textContent = text;
    callout.dataset.tone = tone;
    callout.hidden = false;
  };

  const triggerReaction = (member: string, kind: 'pop' | 'shake') => {
    clearTimeout(reactTimer);
    reacted = { member, kind };
    reactTimer = setTimeout(() => {
      reacted = null;
      const card = stage.querySelector<HTMLElement>(`[data-member="${member}"]`);
      card?.classList.remove('is-pop', 'is-shake');
    }, REACT_MS);
  };

  const close = () => {
    selected = null;
    endDrag();
    if (session.state.arrangingBand) session.dispatch({ type: 'closeBandLineup' });
  };

  doneBtn.addEventListener('click', () => {
    on?.click?.();
    close();
  });

  // Prevent clicks / pointer events from leaking to the 3D scene behind the dialog.
  element.addEventListener('click', (event) => event.stopPropagation());
  element.addEventListener('pointerdown', (event) => event.stopPropagation());
  doc.addEventListener(
    'keydown',
    (event) => {
      if (element.hidden || event.key !== 'Escape') return;
      event.preventDefault();
      event.stopPropagation();
      if (selected !== null) {
        selected = null;
        render();
        return;
      }
      close();
    },
    true,
  );

  const activeInstrumentForFit = (): string | null => {
    if (drag?.active) {
      if (drag.payload.kind === 'instrument') return drag.payload.id;
      if (drag.payload.kind === 'member-instrument') return drag.payload.instrument;
    }
    if (selected?.kind === 'instrument') return selected.id;
    if (selected?.kind === 'member-instrument') return selected.instrument;
    return null;
  };

  const clearDropHighlights = () => {
    for (const el of stage.querySelectorAll('.drop-hover')) el.classList.remove('drop-hover');
  };

  const hitSlotAt = (x: number, y: number): StageSlot | null => {
    for (const slotEl of stage.querySelectorAll<HTMLElement>('[data-stage-slot]')) {
      const r = slotEl.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) {
        return slotEl.dataset.stageSlot as StageSlot;
      }
    }
    return null;
  };

  const hitMemberAt = (x: number, y: number): string | null => {
    for (const cardEl of stage.querySelectorAll<HTMLElement>('[data-member]')) {
      const r = cardEl.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) {
        return cardEl.dataset.member ?? null;
      }
    }
    return null;
  };

  const startPendingDrag = (event: PointerEvent, payload: DragPayload) => {
    if (event.button !== 0 && event.pointerType === 'mouse') return;
    drag = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      payload,
      active: false,
      hoverSlot: null,
      hoverMember: null,
    };
  };

  const updateGhost = (x: number, y: number) => {
    const bounds = element.getBoundingClientRect();
    ghost.style.left = `${x - bounds.left}px`;
    ghost.style.top = `${y - bounds.top}px`;
  };

  const endDrag = () => {
    drag = null;
    ghost.hidden = true;
    element.classList.remove('is-dragging');
    clearDropHighlights();
  };

  const applyInstrumentDrop = (payload: Extract<DragPayload, { kind: 'instrument' | 'member-instrument' }>, targetMember: string) => {
    if (targetMember === PROTAGONIST_STAGE_ID) {
      setCallout(`${session.content.protagonist.name} sticks to guitar and lead vocals.`, 'warn');
      triggerReaction(PROTAGONIST_STAGE_ID, 'shake');
      render();
      return;
    }
    on?.click?.();
    if (payload.kind === 'member-instrument') {
      if (payload.character === targetMember) return;
      session.dispatch({ type: 'swapBandInstruments', a: payload.character, b: targetMember });
    } else {
      session.dispatch({ type: 'assignBandInstrument', character: targetMember, instrument: payload.id });
    }
  };

  const applyFitOverlays = (instrumentId: string | null) => {
    const { content, state } = session;
    for (const card of stage.querySelectorAll<HTMLElement>('.band-performer')) {
      const id = card.dataset.member;
      card.querySelector('.band-fit-badge')?.remove();
      if (!id || id === PROTAGONIST_STAGE_ID || instrumentId === null) {
        delete card.dataset.fit;
        continue;
      }
      const check = canPlayInstrument(content, state, id, instrumentId);
      const fit = instrumentFit(check.skill);
      card.dataset.fit = fit;
      const badge = doc.createElement('span');
      badge.className = 'band-fit-badge';
      badge.dataset.fit = fit;
      badge.textContent = check.ok
        ? fit === 'star'
          ? `★ ${check.skill}/${SKILL_MAX} GREAT FIT`
          : fit === 'solid'
            ? `✓ ${check.skill}/${SKILL_MAX} SOLID`
            : `~ ${check.skill}/${SKILL_MAX} ROUGH`
        : "✕ CAN'T PLAY";
      card.append(badge);
    }
  };

  doc.addEventListener('pointermove', (event) => {
    if (!drag || event.pointerId !== drag.pointerId) return;
    const dist = Math.hypot(event.clientX - drag.startX, event.clientY - drag.startY);
    if (!drag.active) {
      if (dist < LINEUP_DRAG_PX) return;
      drag.active = true;
      selected = null;
      ghost.textContent = drag.payload.label;
      ghost.dataset.kind = drag.payload.kind;
      ghost.hidden = false;
      element.classList.add('is-dragging');
      applyFitOverlays(activeInstrumentForFit());
    }
    updateGhost(event.clientX, event.clientY);
    clearDropHighlights();
    if (drag.payload.kind === 'member') {
      const slot = hitSlotAt(event.clientX, event.clientY);
      drag.hoverSlot = slot;
      if (slot) stage.querySelector(`[data-stage-slot="${slot}"]`)?.classList.add('drop-hover');
    } else {
      const member = hitMemberAt(event.clientX, event.clientY);
      drag.hoverMember = member;
      if (member) stage.querySelector(`[data-member="${member}"]`)?.classList.add('drop-hover');
    }
  });

  const finishDrag = (event: PointerEvent, cancelled: boolean) => {
    if (!drag || event.pointerId !== drag.pointerId) return;
    const current = drag;
    endDrag();
    if (!current.active) return;
    suppressClick = true;
    queueMicrotask(() => {
      suppressClick = false;
    });
    if (cancelled) {
      render();
      return;
    }
    if (current.payload.kind === 'member') {
      const slot = hitSlotAt(event.clientX, event.clientY) ?? current.hoverSlot;
      if (slot) {
        on?.click?.();
        session.dispatch({ type: 'moveBandMember', member: current.payload.id, slot });
      } else {
        render();
      }
    } else {
      const target = hitMemberAt(event.clientX, event.clientY) ?? current.hoverMember;
      if (target) {
        applyInstrumentDrop(current.payload, target);
      } else {
        render();
      }
    }
  };

  doc.addEventListener('pointerup', (event) => finishDrag(event, false));
  doc.addEventListener('pointercancel', (event) => finishDrag(event, true));

  const syncTrigger = () => {
    const { room, flags, band, arrangingBand } = session.state;
    const onBandPage =
      room === 'feed-later' || (room === 'feed' && (flags['page-made'] === true || band.length > 0));
    trigger.hidden = !onBandPage || arrangingBand === true;
    const total = 1 + band.length;
    triggerBadge.textContent = `${total} on stage`;
    trigger.setAttribute('aria-label', `Arrange band stage lineup (${total} on stage)`);
  };

  const render = () => {
    syncTrigger();
    if (!session.state.arrangingBand) {
      element.hidden = true;
      return;
    }
    const opening = element.hidden;
    element.hidden = false;

    const { content, state } = session;
    title.textContent = `${withBandName('{band}', state.bandName).toUpperCase()} · STAGE LINEUP`;

    const harmony = bandHarmony(content, state);
    harmonyText.textContent = harmony.verdict;
    pills.replaceChildren(
      rolePill(doc, 'Rhythm', harmony.hasRhythm),
      rolePill(doc, 'Bass', harmony.hasBass),
      rolePill(doc, 'Vocals', harmony.hasVocals),
      ...(state.band.length > 0 ? [skillAvgPill(doc, harmony.averageSkill)] : []),
    );

    if (calloutState) {
      callout.textContent = calloutState.text;
      callout.dataset.tone = calloutState.tone;
      callout.hidden = false;
    } else {
      callout.hidden = true;
    }

    const positions = resolveStagePositions(state.band, state.bandPositions);
    const occupantBySlot = new Map<StageSlot, string>(
      Object.entries(positions).map(([member, slot]) => [slot, member]),
    );
    const previewInst = activeInstrumentForFit();

    const rows: HTMLElement[] = [];
    for (const rowDef of STAGE_ROWS) {
      const row = doc.createElement('div');
      row.className = 'band-stage-row';
      const rowLabel = doc.createElement('span');
      rowLabel.className = 'band-stage-row-label';
      rowLabel.textContent = rowDef.label;

      const grid = doc.createElement('div');
      grid.className = 'band-stage-grid';

      for (const slot of rowDef.slots) {
        const slotEl = doc.createElement('div');
        slotEl.className = 'band-stage-slot';
        slotEl.dataset.stageSlot = slot;
        const occupant = occupantBySlot.get(slot);

        if (occupant !== undefined) {
          const isProtagonist = occupant === PROTAGONIST_STAGE_ID;
          const member = state.band.find((m) => m.character === occupant);
          const displayName = nameOfMember(occupant);
          const isSelectedMember = selected?.kind === 'member' && selected.id === occupant;

          const card = doc.createElement('div');
          card.className = 'band-performer';
          card.dataset.member = occupant;
          card.classList.toggle('is-protagonist', isProtagonist);
          card.classList.toggle('is-selected', isSelectedMember);
          if (reacted?.member === occupant) {
            card.classList.add(reacted.kind === 'pop' ? 'is-pop' : 'is-shake');
          }

          // Compatibility highlight when dragging or selecting an instrument.
          let fitBadge: HTMLElement | null = null;
          if (previewInst !== null && !isProtagonist) {
            const check = canPlayInstrument(content, state, occupant, previewInst);
            const fit = instrumentFit(check.skill);
            card.dataset.fit = fit;
            fitBadge = doc.createElement('span');
            fitBadge.className = 'band-fit-badge';
            fitBadge.dataset.fit = fit;
            fitBadge.textContent = check.ok
              ? fit === 'star'
                ? `★ ${check.skill}/${SKILL_MAX} GREAT FIT`
                : fit === 'solid'
                  ? `✓ ${check.skill}/${SKILL_MAX} SOLID`
                  : `~ ${check.skill}/${SKILL_MAX} ROUGH`
              : "✕ CAN'T PLAY";
          }

          const headBtn = doc.createElement('button');
          headBtn.type = 'button';
          headBtn.className = 'band-performer-main';
          headBtn.setAttribute('aria-pressed', String(isSelectedMember));
          headBtn.setAttribute(
            'aria-label',
            isProtagonist
              ? `${displayName}, ${STAGE_SLOT_LABELS[slot]}, guitar and vocals`
              : `${displayName}, ${STAGE_SLOT_LABELS[slot]}, playing ${nameOfInstrument(member?.instrument ?? '')}`,
          );

          const slotTag = doc.createElement('span');
          slotTag.className = 'band-slot-tag';
          slotTag.textContent = STAGE_SLOT_LABELS[slot];

          const avatar = doc.createElement('span');
          avatar.className = 'band-performer-avatar';
          avatar.append(svgIcon(doc, isProtagonist ? CAT_ICON : MUSICIAN_ICON, 'band-avatar-svg'));

          const nameEl = doc.createElement('span');
          nameEl.className = 'band-performer-name';
          nameEl.textContent = displayName;

          headBtn.append(slotTag, avatar, nameEl);

          headBtn.addEventListener('pointerdown', (event) => {
            startPendingDrag(event, { kind: 'member', id: occupant, label: displayName });
          });

          headBtn.addEventListener('click', () => {
            if (suppressClick) return;
            on?.click?.();
            if (selected?.kind === 'instrument') {
              applyInstrumentDrop(
                { kind: 'instrument', id: selected.id, label: nameOfInstrument(selected.id) },
                occupant,
              );
              selected = null;
              return;
            }
            if (selected?.kind === 'member-instrument') {
              applyInstrumentDrop(
                {
                  kind: 'member-instrument',
                  character: selected.character,
                  instrument: selected.instrument,
                  label: nameOfInstrument(selected.instrument),
                },
                occupant,
              );
              selected = null;
              return;
            }
            if (selected?.kind === 'member') {
              if (selected.id === occupant) {
                selected = null;
                render();
                return;
              }
              const moving = selected.id;
              selected = null;
              session.dispatch({ type: 'moveBandMember', member: moving, slot });
              return;
            }
            selected = { kind: 'member', id: occupant };
            render();
          });

          card.append(headBtn);

          if (isProtagonist) {
            const roleTag = doc.createElement('span');
            roleTag.className = 'band-protagonist-role';
            roleTag.textContent = 'Lead · Guitar & Vocals';
            card.append(roleTag);
          } else if (member) {
            const instName = nameOfInstrument(member.instrument);
            const skill = playsOf(content, member.character, member.instrument)?.skill ?? 0;
            const fit = instrumentFit(skill);
            const isSelectedSwap = selected?.kind === 'member-instrument' && selected.character === member.character;

            const instBtn = doc.createElement('button');
            instBtn.type = 'button';
            instBtn.className = 'band-performer-inst';
            instBtn.dataset.memberInst = member.character;
            instBtn.dataset.fit = fit;
            instBtn.setAttribute('aria-pressed', String(isSelectedSwap));
            instBtn.setAttribute(
              'aria-label',
              `${displayName}'s instrument: ${instName}, skill ${skill} of ${SKILL_MAX}. Drag or click to swap.`,
            );
            instBtn.classList.toggle('is-selected', isSelectedSwap);

            const instTop = doc.createElement('span');
            instTop.className = 'band-inst-row';
            instTop.append(svgIcon(doc, instrumentIconPath(member.instrument), 'band-inst-svg'));
            const instText = doc.createElement('span');
            instText.textContent = instName;
            instTop.append(instText);

            const pips = doc.createElement('span');
            pips.className = 'band-skill-pips';
            pips.setAttribute('aria-hidden', 'true');
            for (let i = 1; i <= SKILL_MAX; i++) {
              const pip = doc.createElement('span');
              pip.className = 'band-skill-pip';
              pip.classList.toggle('filled', i <= skill);
              pips.append(pip);
            }

            instBtn.append(instTop, pips);
            instBtn.addEventListener('pointerdown', (event) => {
              event.stopPropagation();
              startPendingDrag(event, {
                kind: 'member-instrument',
                character: member.character,
                instrument: member.instrument,
                label: instName,
              });
            });
            instBtn.addEventListener('click', (event) => {
              event.stopPropagation();
              if (suppressClick) return;
              on?.click?.();
              if (selected?.kind === 'instrument') {
                applyInstrumentDrop(
                  { kind: 'instrument', id: selected.id, label: nameOfInstrument(selected.id) },
                  member.character,
                );
                selected = null;
                return;
              }
              if (selected?.kind === 'member-instrument') {
                if (selected.character === member.character) {
                  selected = null;
                  render();
                  return;
                }
                const fromChar = selected.character;
                const fromInst = selected.instrument;
                selected = null;
                applyInstrumentDrop(
                  { kind: 'member-instrument', character: fromChar, instrument: fromInst, label: nameOfInstrument(fromInst) },
                  member.character,
                );
                return;
              }
              selected = { kind: 'member-instrument', character: member.character, instrument: member.instrument };
              render();
            });
            card.append(instBtn);
          }

          if (fitBadge) card.append(fitBadge);
          slotEl.append(card);
        } else {
          const emptyBtn = doc.createElement('button');
          emptyBtn.type = 'button';
          emptyBtn.className = 'band-slot-empty';
          emptyBtn.dataset.emptySlot = slot;
          emptyBtn.classList.toggle('is-target', selected?.kind === 'member');
          emptyBtn.setAttribute('aria-label', `Move performer to ${STAGE_SLOT_LABELS[slot]}`);
          const plus = doc.createElement('span');
          plus.className = 'band-slot-plus';
          plus.setAttribute('aria-hidden', 'true');
          plus.textContent = '+';
          const lbl = doc.createElement('span');
          lbl.className = 'band-slot-empty-label';
          lbl.textContent = STAGE_SLOT_LABELS[slot];
          emptyBtn.append(plus, lbl);
          emptyBtn.addEventListener('click', () => {
            if (suppressClick) return;
            if (selected?.kind === 'member') {
              const moving = selected.id;
              selected = null;
              on?.click?.();
              session.dispatch({ type: 'moveBandMember', member: moving, slot });
            }
          });
          slotEl.append(emptyBtn);
        }

        grid.append(slotEl);
      }

      row.append(rowLabel, grid);
      rows.push(row);
    }

    const footlights = doc.createElement('div');
    footlights.className = 'band-stage-footlights';
    footlights.setAttribute('aria-hidden', 'true');
    footlights.textContent = 'STAGE EDGE · CROWD';
    stage.replaceChildren(...rows, footlights);

    // Instrument rack
    const rackHeader = doc.createElement('div');
    rackHeader.className = 'band-rack-header';
    const rackTitle = doc.createElement('h3');
    rackTitle.className = 'band-rack-title';
    rackTitle.textContent = 'INSTRUMENT RACK';
    const rackHint = doc.createElement('span');
    rackHint.className = 'band-rack-hint';
    rackHint.textContent =
      state.band.length > 0
        ? 'Drag an instrument onto a bandmate, or click to select then click a musician.'
        : 'Recruit musicians around Punland to assign and swap instruments here.';
    rackHeader.append(rackTitle, rackHint);

    const rackList = doc.createElement('div');
    rackList.className = 'band-rack-list';

    const instruments = playableInstrumentsOfBand(content, state.band);
    for (const instId of instruments) {
      const instName = nameOfInstrument(instId);
      const holders = state.band
        .filter((m) => m.instrument === instId)
        .map((m) => nameOfMember(m.character).split(' ')[0]!);
      const isSelectedInst = selected?.kind === 'instrument' && selected.id === instId;

      const chip = doc.createElement('button');
      chip.type = 'button';
      chip.className = 'band-inst-chip';
      chip.dataset.instrument = instId;
      chip.classList.toggle('is-selected', isSelectedInst);
      chip.classList.toggle('is-assigned', holders.length > 0);
      chip.setAttribute('aria-pressed', String(isSelectedInst));
      chip.setAttribute(
        'aria-label',
        holders.length > 0 ? `${instName}, played by ${holders.join(', ')}` : `${instName}, unassigned`,
      );

      chip.append(svgIcon(doc, instrumentIconPath(instId), 'band-inst-svg'));
      const chipName = doc.createElement('span');
      chipName.className = 'band-inst-chip-name';
      chipName.textContent = instName;
      const chipMeta = doc.createElement('span');
      chipMeta.className = 'band-inst-chip-holder';
      chipMeta.textContent = holders.length > 0 ? holders.join(', ') : 'Open';
      chip.append(chipName, chipMeta);

      chip.addEventListener('pointerdown', (event) => {
        startPendingDrag(event, { kind: 'instrument', id: instId, label: instName });
      });
      chip.addEventListener('click', () => {
        if (suppressClick) return;
        on?.click?.();
        selected = isSelectedInst ? null : { kind: 'instrument', id: instId };
        render();
      });

      rackList.append(chip);
    }

    rack.replaceChildren(rackHeader, rackList);

    if (opening) {
      doneBtn.focus();
    }
  };

  session.subscribe((event: GameEvent) => {
    if (event.type === 'bandLineupOpened') {
      calloutState = null;
      selected = null;
      render();
      return;
    }
    if (event.type === 'bandLineupClosed') {
      selected = null;
      endDrag();
      render();
      return;
    }
    if (event.type === 'bandPositionChanged') {
      const movedName = nameOfMember(event.member);
      if (event.swapped) {
        setCallout(`Swapped ${movedName} and ${nameOfMember(event.swapped)} on stage.`, 'good');
      } else {
        setCallout(`Moved ${movedName} to ${STAGE_SLOT_LABELS[event.slot]}.`, 'good');
      }
      triggerReaction(event.member, 'pop');
      render();
      return;
    }
    if (event.type === 'joinedBand' && session.state.arrangingBand) {
      const charName = nameOfMember(event.character);
      const instName = nameOfInstrument(event.instrument);
      const skill = playsOf(session.content, event.character, event.instrument)?.skill ?? 0;
      const fit = instrumentFit(skill);
      if (fit === 'star') {
        setCallout(`${charName} shines on ${instName} (${skill}/${SKILL_MAX})!`, 'good');
      } else if (fit === 'solid') {
        setCallout(`${charName} locks in on ${instName} (${skill}/${SKILL_MAX}).`, 'good');
      } else {
        setCallout(`${charName} looks a bit rough on ${instName} (${skill}/${SKILL_MAX}).`, 'warn');
      }
      triggerReaction(event.character, 'pop');
      render();
      return;
    }
    if (event.type === 'bandInstrumentRejected') {
      setCallout(event.reason, 'bad');
      triggerReaction(event.character, 'shake');
      render();
      return;
    }
    if (
      event.type === 'leftBand' ||
      event.type === 'joinedBand' ||
      event.type === 'bandNamed' ||
      event.type === 'roomChanged' ||
      event.type === 'saved'
    ) {
      render();
    }
  });

  render();

  return {
    element,
    trigger,
    open: () => !element.hidden,
  };
}

function rolePill(doc: Document, label: string, covered: boolean): HTMLElement {
  const pill = doc.createElement('span');
  pill.className = 'band-role-pill';
  pill.classList.toggle('is-covered', covered);
  pill.textContent = covered ? `✓ ${label}` : `· ${label}`;
  return pill;
}

function skillAvgPill(doc: Document, avg: number): HTMLElement {
  const pill = doc.createElement('span');
  pill.className = 'band-role-pill band-role-avg';
  pill.textContent = `Chops ${avg}/${SKILL_MAX}`;
  return pill;
}

function svgIcon(doc: Document, pathData: string, className: string): SVGSVGElement {
  const svg = doc.createElementNS(SVG, 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('class', className);
  const path = doc.createElementNS(SVG, 'path');
  path.setAttribute('d', pathData);
  svg.append(path);
  return svg;
}

/** 2px stroke indie-dusk icon paths on a 24x24 grid. */
const STAGE_ICON = 'M3 18h18M5 18V9l7-4 7 4v9M9 18v-5h6v5';
const CAT_ICON = 'M5 10L6 4l4 3h4l4-3 1 6c0 4-3 7-7 7s-7-3-7-7zM9 12h1M14 12h1M10 15h4';
const MUSICIAN_ICON = 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM5 20c0-3.5 3-6 7-6s7 2.5 7 6';

function instrumentIconPath(id: string): string {
  switch (id) {
    case 'vocals':
      return 'M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3zM6 11a6 6 0 0 0 12 0M12 17v4M9 21h6';
    case 'drums':
    case 'hand-drums':
      return 'M4 9c0-2 3.6-3 8-3s8 1 8 3-3.6 3-8 3-8-1-8-3zM4 9v7c0 2 3.6 3 8 3s8-1 8-3V9M7 4l5 4M17 4l-5 4';
    case 'piano':
    case 'organ':
      return 'M3 6h18v12H3zM8 6v7M12 6v7M16 6v7M7 13h2M11 13h2M15 13h2';
    case 'trumpet':
      return 'M3 13h10l6-4v8l-6-4H3zM7 13v4h4v-4M19 9v8';
    case 'tambourine':
      return 'M12 5a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM12 3v2M19 8l-1.5 1M19 16l-1.5-1M5 8l1.5 1M5 16l1.5-1';
    case 'bass':
    case 'double-bass':
    case 'ukulele':
    case 'rhythm-guitar':
    case 'lead-guitar':
    default:
      return 'M18 3l3 3-8 8a4 4 0 1 1-3-3l8-8zM8 15l1 1';
  }
}
