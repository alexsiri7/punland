import {
  BAND_STAGE_ROOM,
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
  STAGE_SLOTS,
  type StageSlot,
  stageSlotHotspotId,
  withBandName,
} from '../../domain';
import type { Renderer } from '../renderer';
import type { Session } from '../session';
import { SCENE_HEIGHT, SCENE_WIDTH, UI_BAR_HEIGHT } from '../theme';

/** How far a press moves, in CSS px, before it becomes a drag instead of a click. */
export const LINEUP_DRAG_PX = 6;

/** How long a pop or shake visual reaction lasts on a marker, in ms. */
const REACT_MS = 520;

const SVG = 'http://www.w3.org/2000/svg';
const TOTAL_HEIGHT = SCENE_HEIGHT + UI_BAR_HEIGHT;

/** Fallback projected % positions for the 6 physical stage spots before 3D bounds are available. */
const FALLBACK_SLOT_POS: Readonly<Record<StageSlot, { xPct: number; yPct: number }>> = {
  'back-left': { xPct: 28, yPct: 50 },
  'back-center': { xPct: 50, yPct: 49 },
  'back-right': { xPct: 72, yPct: 50 },
  'front-left': { xPct: 28, yPct: 63 },
  'front-center': { xPct: 50, yPct: 65 },
  'front-right': { xPct: 72, yPct: 63 },
};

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
  /** Non-blocking in-room 3D stage overlay + bottom Soundcheck / Instrument Rack dock. */
  readonly element: HTMLElement;
  /** Always false — Band Stage is a live, walkable 3D room, never a blocking modal. */
  open(): boolean;
}

/**
 * Physical in-room Band Stage UI (`band-stage`): keeps the live 3D stage completely visible while
 * projecting draggable/clickable performer & stage-spot markers directly onto the 6 physical stage
 * mats and docking a compact Soundcheck / Instrument Rack strip along the bottom edge of the scene.
 * Supports pointer drag-and-drop (mouse + touch) directly onto 3D bandmates & stage spots, plus
 * full click and keyboard accessibility.
 */
export function createBandLineupView(
  doc: Document,
  session: Session,
  renderer?: Partial<Pick<Renderer, 'hotspotBounds' | 'frame'>>,
  on?: { click?: () => void },
): BandLineupView {
  const element = doc.createElement('div');
  element.className = 'band-stage-ui';
  element.hidden = true;
  element.setAttribute('aria-label', 'Band Stage Soundcheck');

  const stageLayer = doc.createElement('div');
  stageLayer.className = 'band-stage-spots';
  stageLayer.setAttribute('aria-label', '3D stage spots');

  const dock = doc.createElement('aside');
  dock.className = 'band-stage-dock';
  dock.setAttribute('aria-label', 'Soundcheck & Instrument Rack');

  const dockTop = doc.createElement('div');
  dockTop.className = 'band-dock-top';
  const title = doc.createElement('h2');
  title.className = 'band-dock-title';
  const pills = doc.createElement('div');
  pills.className = 'band-lineup-pills';
  dockTop.append(title, pills);

  const harmonyText = doc.createElement('p');
  harmonyText.className = 'band-lineup-harmony';

  const callout = doc.createElement('p');
  callout.className = 'band-lineup-callout';
  callout.setAttribute('role', 'status');
  callout.setAttribute('aria-live', 'polite');
  callout.hidden = true;

  const rack = doc.createElement('section');
  rack.className = 'band-dock-rack';
  rack.setAttribute('aria-label', 'Instrument rack');

  dock.append(dockTop, rack, harmonyText);

  const ghost = doc.createElement('div');
  ghost.className = 'band-drag-ghost';
  ghost.hidden = true;
  ghost.setAttribute('aria-hidden', 'true');

  element.append(stageLayer, callout, dock, ghost);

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

  const inStageRoom = () => session.state.room === BAND_STAGE_ROOM;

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
      const card = stageLayer.querySelector<HTMLElement>(`[data-member="${member}"]`);
      card?.classList.remove('is-pop', 'is-shake');
    }, REACT_MS);
  };

  // Keep clicks on the dock itself from walking the player on the canvas behind it.
  dock.addEventListener('pointerdown', (event) => event.stopPropagation());
  dock.addEventListener('click', (event) => event.stopPropagation());

  doc.addEventListener(
    'keydown',
    (event) => {
      if (element.hidden || event.key !== 'Escape' || selected === null) return;
      event.preventDefault();
      event.stopPropagation();
      selected = null;
      render();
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
    for (const el of stageLayer.querySelectorAll('.drop-hover')) el.classList.remove('drop-hover');
  };

  /** Converts a scene-pixel rect from `renderer.hotspotBounds` to viewport client coordinates. */
  const sceneRectToClient = (rect: { x: number; y: number; width: number; height: number }) => {
    const box = element.getBoundingClientRect();
    if (box.width <= 0 || box.height <= 0) return null;
    const left = box.left + (rect.x / SCENE_WIDTH) * box.width;
    const top = box.top + (rect.y / TOTAL_HEIGHT) * box.height;
    const width = (rect.width / SCENE_WIDTH) * box.width;
    const height = (rect.height / TOTAL_HEIGHT) * box.height;
    return { left, top, right: left + width, bottom: top + height };
  };

  const hitSlotAt = (x: number, y: number): StageSlot | null => {
    for (const slotEl of stageLayer.querySelectorAll<HTMLElement>('[data-stage-slot]')) {
      const r = slotEl.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) {
        return slotEl.dataset.stageSlot as StageSlot;
      }
    }
    // Also check projected 3D stage mat bounds directly so dropping anywhere on the 3D mat works!
    for (const slot of STAGE_SLOTS) {
      const bounds = renderer?.hotspotBounds?.(stageSlotHotspotId(slot));
      const r = bounds ? sceneRectToClient(bounds) : null;
      if (r && x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) return slot;
    }
    return null;
  };

  const hitMemberAt = (x: number, y: number): string | null => {
    for (const cardEl of stageLayer.querySelectorAll<HTMLElement>('[data-member]')) {
      const r = cardEl.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) {
        return cardEl.dataset.member ?? null;
      }
    }
    // Also check projected 3D character body bounds so dropping an instrument right onto a 3D bandmate works!
    for (const member of session.state.band) {
      const bounds = renderer?.hotspotBounds?.(member.character);
      const r = bounds ? sceneRectToClient(bounds) : null;
      if (r && x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) return member.character;
    }
    return null;
  };

  const startPendingDrag = (event: PointerEvent, payload: DragPayload) => {
    if (event.button !== 0 && event.pointerType === 'mouse') return;
    event.stopPropagation();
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

  const applyInstrumentDrop = (
    payload: Extract<DragPayload, { kind: 'instrument' | 'member-instrument' }>,
    targetMember: string,
  ) => {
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
    for (const card of stageLayer.querySelectorAll<HTMLElement>('.band-performer')) {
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
      if (slot) stageLayer.querySelector(`[data-stage-slot="${slot}"]`)?.classList.add('drop-hover');
    } else {
      const member = hitMemberAt(event.clientX, event.clientY);
      drag.hoverMember = member;
      if (member) stageLayer.querySelector(`[data-member="${member}"]`)?.classList.add('drop-hover');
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

  /** Projects each of the 6 stage spot markers directly onto its 3D mat on the canvas. */
  const placeSpots = () => {
    if (element.hidden) return;
    for (const slot of STAGE_SLOTS) {
      const slotEl = stageLayer.querySelector<HTMLElement>(`[data-stage-slot="${slot}"]`);
      if (!slotEl) continue;
      const bounds = renderer?.hotspotBounds?.(stageSlotHotspotId(slot));
      if (bounds && bounds.width > 0 && bounds.height > 0) {
        const cxPct = (100 * (bounds.x + bounds.width * 0.5)) / SCENE_WIDTH;
        const isFront = slot.startsWith('front-');
        // Back row sits cleanly above the back mats; front row sits over the front mats above the bottom dock.
        const cyPx = isFront ? bounds.y + bounds.height * 0.35 : bounds.y - 36;
        const cyPct = (100 * cyPx) / TOTAL_HEIGHT;
        slotEl.style.left = `${cxPct}%`;
        slotEl.style.top = `${cyPct}%`;
      } else {
        const fb = FALLBACK_SLOT_POS[slot];
        slotEl.style.left = `${fb.xPct}%`;
        slotEl.style.top = `${fb.yPct}%`;
      }
    }
  };

  renderer?.frame?.(() => {
    if (!element.hidden) placeSpots();
  });

  const render = () => {
    if (!inStageRoom()) {
      element.hidden = true;
      return;
    }
    element.hidden = false;

    const { content, state } = session;
    title.textContent = `${withBandName('{band}', state.bandName).toUpperCase()} · SOUNDCHECK`;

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

    const spotNodes: HTMLElement[] = [];
    for (const slot of STAGE_SLOTS) {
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

        const nameEl = doc.createElement('span');
        nameEl.className = 'band-performer-name';
        nameEl.textContent = displayName;
        const slotTag = doc.createElement('span');
        slotTag.className = 'band-slot-tag';
        slotTag.textContent = STAGE_SLOT_LABELS[slot];

        headBtn.append(nameEl, slotTag);

        headBtn.addEventListener('pointerdown', (event) => {
          startPendingDrag(event, { kind: 'member', id: occupant, label: displayName });
        });

        headBtn.addEventListener('click', (event) => {
          event.stopPropagation();
          if (suppressClick) return;
          on?.click?.();
          if (selected?.kind === 'instrument') {
            const instId = selected.id;
            selected = null;
            applyInstrumentDrop({ kind: 'instrument', id: instId, label: nameOfInstrument(instId) }, occupant);
            return;
          }
          if (selected?.kind === 'member-instrument') {
            const fromChar = selected.character;
            const fromInst = selected.instrument;
            selected = null;
            applyInstrumentDrop(
              {
                kind: 'member-instrument',
                character: fromChar,
                instrument: fromInst,
                label: nameOfInstrument(fromInst),
              },
              occupant,
            );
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
          roleTag.textContent = 'Guitar & Vocals';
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
              const instId = selected.id;
              selected = null;
              applyInstrumentDrop({ kind: 'instrument', id: instId, label: nameOfInstrument(instId) }, member.character);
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
                {
                  kind: 'member-instrument',
                  character: fromChar,
                  instrument: fromInst,
                  label: nameOfInstrument(fromInst),
                },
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
        emptyBtn.addEventListener('pointerdown', (event) => event.stopPropagation());
        emptyBtn.addEventListener('click', (event) => {
          event.stopPropagation();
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

      spotNodes.push(slotEl);
    }

    stageLayer.replaceChildren(...spotNodes);
    placeSpots();

    // Compact bottom Instrument Rack
    const rackList = doc.createElement('div');
    rackList.className = 'band-rack-list';

    const instruments = playableInstrumentsOfBand(content, state.band);
    if (instruments.length === 0) {
      const emptyHint = doc.createElement('span');
      emptyHint.className = 'band-rack-hint';
      emptyHint.textContent = 'Solo soundcheck — head to Greenroom Park on your phone to recruit bandmates.';
      rack.replaceChildren(emptyHint);
    } else {
      const rackLabel = doc.createElement('span');
      rackLabel.className = 'band-rack-title';
      rackLabel.textContent = 'RACK';
      rackList.append(rackLabel);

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
        chip.addEventListener('click', (event) => {
          event.stopPropagation();
          if (suppressClick) return;
          on?.click?.();
          selected = isSelectedInst ? null : { kind: 'instrument', id: instId };
          render();
        });

        rackList.append(chip);
      }

      rack.replaceChildren(rackList);
    }
  };

  session.subscribe((event: GameEvent) => {
    if (event.type === 'roomChanged') {
      selected = null;
      calloutState = null;
      endDrag();
      render();
      return;
    }
    if (!inStageRoom()) return;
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
    if (event.type === 'joinedBand') {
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
    if (event.type === 'leftBand' || event.type === 'bandNamed' || event.type === 'saved') {
      render();
    }
  });

  render();

  return {
    element,
    open: () => false,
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
