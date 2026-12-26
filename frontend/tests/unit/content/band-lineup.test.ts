import { describe, expect, it } from 'vitest';
import { bandPage, sceneView } from '../../../src/app/game';
import { GameSession } from '../../../src/app/session';
import { loadContent } from '../../../src/content';
import {
  BAND_STAGE_ROOM,
  bandHarmony,
  canPlayInstrument,
  type Content,
  fromSave,
  type GameState,
  instrumentFit,
  isSaveGame,
  isTownClockPaused,
  moveStageMember,
  newGame,
  orderedStagePerformers,
  playableInstrumentsOfBand,
  PROTAGONIST_STAGE_ID,
  resolveStagePositions,
  STAGE_SPOT_COORDS,
  toSave,
} from '../../../src/domain';
import { createBandLineupView } from '../../../src/presentation/ui/bandLineup';
import { createProgress } from '../../../src/presentation/ui/progress';
import { apply, type Command, type GameEvent } from '../../../src/rules';
import { files } from '../fixtures/content';

type Json = Record<string, any>;

function lineupContent(): Content {
  const json: Json = structuredClone(files);
  const firstRoom = Object.keys(json).find((k) => k.startsWith('content/rooms/'))!;
  json['content/rooms/band-stage.json'] = structuredClone(json[firstRoom]);
  json['content/instruments.json'] = {
    instruments: [
      { id: 'vocals', name: 'Vocals' },
      { id: 'rhythm-guitar', name: 'Rhythm guitar' },
      { id: 'drums', name: 'Drums' },
      { id: 'bass', name: 'Bass' },
      { id: 'piano', name: 'Piano' },
    ],
  };
  const characters = json['content/characters.json'].characters;
  characters.find((c: Json) => c.id === 'busker').plays = [
    { instrument: 'rhythm-guitar', skill: 4, raises: [{ stat: 'fame', by: 4 }] },
    { instrument: 'drums', skill: 3, raises: [{ stat: 'skill', by: 2 }] },
    { instrument: 'piano', skill: 1, raises: [{ stat: 'fame', by: 1 }] },
  ];
  characters.find((c: Json) => c.id === 'bartender').plays = [
    { instrument: 'drums', skill: 4, raises: [{ stat: 'skill', by: 3 }] },
    { instrument: 'bass', skill: 3, raises: [{ stat: 'fame', by: 2 }] },
    { instrument: 'rhythm-guitar', skill: 2, raises: [{ stat: 'fame', by: 1 }] },
  ];
  return loadContent(json);
}

function run(content: Content, start: GameState, ...commands: Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  let state = start;
  for (const command of commands) {
    const step = apply(content, state, command);
    state = step.state;
    events.push(...step.events);
  }
  return { state, events };
}

function mockRect(el: Element, left: number, top: number, width: number, height: number): void {
  Object.defineProperty(el, 'getBoundingClientRect', {
    configurable: true,
    value: () => ({
      left,
      top,
      right: left + width,
      bottom: top + height,
      width,
      height,
      x: left,
      y: top,
      toJSON: () => ({}),
    }),
  });
}

describe('band stage positions & harmony domain helpers', () => {
  it('resolves default stage positions and preserves valid saved slots without collisions', () => {
    const band = [
      { character: 'busker', instrument: 'rhythm-guitar' },
      { character: 'bartender', instrument: 'drums' },
    ];
    expect(resolveStagePositions(band)).toEqual({
      player: 'front-center',
      busker: 'front-left',
      bartender: 'front-right',
    });

    // Preserves valid saved positions and resolves duplicates cleanly.
    const saved = resolveStagePositions(band, {
      player: 'back-center',
      busker: 'back-center', // collides with player -> reassigned to first free priority slot
      bartender: 'front-left',
    });
    expect(saved.player).toBe('back-center');
    expect(saved.bartender).toBe('front-left');
    expect(saved.busker).toBe('front-center');
    expect(new Set(Object.values(saved)).size).toBe(3);
  });

  it('moves performers to empty slots and swaps when moving to an occupied slot', () => {
    const band = [
      { character: 'busker', instrument: 'rhythm-guitar' },
      { character: 'bartender', instrument: 'drums' },
    ];
    // Move to empty slot
    const moved = moveStageMember(band, undefined, 'busker', 'back-left');
    expect(moved).toEqual({
      positions: {
        player: 'front-center',
        busker: 'back-left',
        bartender: 'front-right',
      },
    });
    // Swap with occupied slot
    const swapped = moveStageMember(band, moved!.positions, 'player', 'front-right');
    expect(swapped).toEqual({
      positions: {
        player: 'front-right',
        busker: 'back-left',
        bartender: 'front-center',
      },
      swapped: 'bartender',
    });
    // No-op when already in slot or unknown member
    expect(moveStageMember(band, swapped!.positions, 'player', 'front-right')).toBeNull();
    expect(moveStageMember(band, swapped!.positions, 'nobody', 'back-right')).toBeNull();
    // Ordered performers follow front-left -> back-right
    expect(orderedStagePerformers(band, swapped!.positions)).toEqual(['bartender', 'player', 'busker']);
  });

  it('evaluates instrument fit, story-gated Jimi lead guitar, playable rack, and harmony verdicts', () => {
    expect(instrumentFit(5)).toBe('star');
    expect(instrumentFit(4)).toBe('star');
    expect(instrumentFit(3)).toBe('solid');
    expect(instrumentFit(2)).toBe('rough');
    expect(instrumentFit(0)).toBe('clash');

    const c = lineupContent();
    expect(canPlayInstrument(c, { flags: {} }, 'busker', 'rhythm-guitar')).toEqual({ ok: true, skill: 4 });
    expect(canPlayInstrument(c, { flags: {} }, 'busker', 'vocals')).toEqual({
      ok: false,
      skill: 0,
      reason: "Busker doesn't play vocals.",
    });

    // Real game content check: Jimi Hen-dricks' lead guitar is gated on `jimi-plays-lead`.
    const real = loadContent();
    expect(canPlayInstrument(real, { flags: {} }, 'jimi-hendricks', 'lead-guitar').ok).toBe(false);
    expect(canPlayInstrument(real, { flags: { 'jimi-plays-lead': true } }, 'jimi-hendricks', 'lead-guitar')).toEqual({
      ok: true,
      skill: 5,
    });

    const band = [
      { character: 'busker', instrument: 'rhythm-guitar' },
      { character: 'bartender', instrument: 'drums' },
    ];
    expect(playableInstrumentsOfBand(c, band)).toEqual(['rhythm-guitar', 'drums', 'bass', 'piano']);

    expect(bandHarmony(c, { band: [], flags: {} }).verdict).toContain('recruit musicians');
    expect(bandHarmony(c, { band: [{ character: 'busker', instrument: 'piano' }], flags: {} }).verdict).toContain(
      'rough on piano',
    );
    expect(bandHarmony(c, { band, flags: {} }).verdict).toContain('bass');
    expect(
      bandHarmony(c, {
        band: [
          { character: 'busker', instrument: 'drums' },
          { character: 'bartender', instrument: 'bass' },
        ],
        flags: {},
      }),
    ).toMatchObject({ hasRhythm: true, hasBass: true, averageSkill: 3 });
  });
});

describe('band lineup rules & save/restore compatibility', () => {
  it('opens/closes lineup modal, blocks room input & town clock while open', () => {
    const c = lineupContent();
    const start = newGame(c);

    const opened = run(c, start, { type: 'openBandLineup' });
    expect(opened.state.arrangingBand).toBe(true);
    expect(isTownClockPaused(opened.state)).toBe(true);
    expect(opened.events).toContainEqual({ type: 'bandLineupOpened' });

    // Walking is blocked while arranging band
    const blockedWalk = run(c, opened.state, { type: 'walk', to: { x: 100, y: 500 } });
    expect(blockedWalk.state.walk).toBeNull();

    const closed = run(c, blockedWalk.state, { type: 'closeBandLineup' });
    expect(closed.state.arrangingBand).toBeUndefined();
    expect(isTownClockPaused(closed.state)).toBe(false);
    expect(closed.events).toContainEqual({ type: 'bandLineupClosed' });
  });

  it('moves members, assigns instruments with stat updates, swaps instruments, and rejects invalid instruments', () => {
    const c = lineupContent();
    const withBand = run(
      c,
      newGame(c),
      { type: 'devBand', character: 'busker', instrument: 'rhythm-guitar' },
      { type: 'devBand', character: 'bartender', instrument: 'drums' },
      { type: 'openBandLineup' },
    );
    expect(withBand.state.stats).toEqual({ fame: 4, skill: 4 }); // skill starts at 1 + bartender drums 3

    // Move busker to back-right
    const moved = run(c, withBand.state, { type: 'moveBandMember', member: 'busker', slot: 'back-right' });
    expect(moved.state.bandPositions?.busker).toBe('back-right');
    expect(moved.events).toContainEqual({ type: 'bandPositionChanged', member: 'busker', slot: 'back-right' });
    expect(moved.events).toContainEqual({ type: 'saved' });

    // Swap player and bartender
    const swappedPos = run(c, moved.state, { type: 'moveBandMember', member: PROTAGONIST_STAGE_ID, slot: 'front-right' });
    expect(swappedPos.state.bandPositions?.player).toBe('front-right');
    expect(swappedPos.state.bandPositions?.bartender).toBe('front-center');
    expect(swappedPos.events).toContainEqual({
      type: 'bandPositionChanged',
      member: 'player',
      slot: 'front-right',
      swapped: 'bartender',
    });

    // bandPage faces follow stage order when bandPositions is set
    expect(bandPage({ content: c, state: swappedPos.state }).faces).toEqual([
      'character/bartender',
      'character/protagonist',
      'character/busker',
    ]);

    // Assign incompatible instrument -> rejected without mutating state
    const rejected = run(c, swappedPos.state, {
      type: 'assignBandInstrument',
      character: 'busker',
      instrument: 'vocals',
    });
    expect(rejected.state.band).toEqual(swappedPos.state.band);
    expect(rejected.events).toContainEqual({
      type: 'bandInstrumentRejected',
      character: 'busker',
      instrument: 'vocals',
      reason: "Busker doesn't play vocals.",
    });

    // Assign valid instrument -> updates band and stats cleanly
    const reassigned = run(c, swappedPos.state, {
      type: 'assignBandInstrument',
      character: 'busker',
      instrument: 'piano',
    });
    expect(reassigned.state.band).toEqual([
      { character: 'busker', instrument: 'piano' },
      { character: 'bartender', instrument: 'drums' },
    ]);
    // fame: 4 - 4 + 1 = 1; skill stays 4
    expect(reassigned.state.stats).toEqual({ fame: 1, skill: 4 });
    expect(reassigned.events).toContainEqual({ type: 'joinedBand', character: 'busker', instrument: 'piano' });

    // Swap instruments fails if bartender can't play piano
    const badSwap = run(c, reassigned.state, { type: 'swapBandInstruments', a: 'busker', b: 'bartender' });
    expect(badSwap.state.band).toEqual(reassigned.state.band);
    expect(badSwap.events.some((e) => e.type === 'bandInstrumentRejected')).toBe(true);

    // Put busker back on rhythm-guitar (bartender can play rhythm-guitar at 2, busker can play drums at 3), then swap
    const readySwap = run(c, reassigned.state, {
      type: 'assignBandInstrument',
      character: 'busker',
      instrument: 'rhythm-guitar',
    });
    const swappedInst = run(c, readySwap.state, { type: 'swapBandInstruments', a: 'busker', b: 'bartender' });
    expect(swappedInst.state.band).toEqual([
      { character: 'busker', instrument: 'drums' },
      { character: 'bartender', instrument: 'rhythm-guitar' },
    ]);
    // busker drums: skill +2; bartender rhythm-guitar: fame +1 (base skill 1 -> 3, fame 1)
    expect(swappedInst.state.stats).toEqual({ fame: 1, skill: 3 });

    // Leaving band removes stale bandPositions entry
    const left = run(c, swappedInst.state, { type: 'devBand', character: 'busker', instrument: null });
    expect(left.state.bandPositions?.busker).toBeUndefined();
    expect(left.state.bandPositions?.player).toBe('front-right');
  });

  it('saves and restores bandPositions cleanly with backward compatibility', () => {
    const c = lineupContent();
    const arranged = run(
      c,
      newGame(c),
      { type: 'devBand', character: 'busker', instrument: 'rhythm-guitar' },
      { type: 'moveBandMember', member: 'busker', slot: 'back-center' },
    ).state;

    const saved = { ...toSave(arranged, c), savedAt: '2026-12-26T00:00:00Z' };
    expect(isSaveGame(saved)).toBe(true);
    expect(saved.bandPositions).toEqual({ player: 'front-center', busker: 'back-center' });

    const restored = fromSave(saved, c);
    expect(restored.bandPositions).toEqual({ player: 'front-center', busker: 'back-center' });

    // Older save without bandPositions loads fine
    const legacySave = { ...toSave(newGame(c), c), savedAt: '2026-12-26T00:00:00Z' };
    expect(legacySave.bandPositions).toBeUndefined();
    expect(isSaveGame(legacySave)).toBe(true);
    expect(fromSave(legacySave, c).bandPositions).toBeUndefined();

    // Save with stale character or invalid slot
    expect(isSaveGame({ ...saved, bandPositions: { player: 'not-a-slot' } })).toBe(false);
    const staleRestored = fromSave(
      { ...saved, bandPositions: { player: 'front-left', ghost: 'back-left', busker: 'back-center' } },
      c,
    );
    expect(staleRestored.bandPositions).toEqual({ player: 'front-left', busker: 'back-center' });
  });
});

describe('Band Stage physical in-room UI (click/keyboard and pointer drag-and-drop)', () => {
  it('shows non-blocking stage UI only in band-stage, removes modal trigger buttons, and supports click/keyboard rearrange & assign', () => {
    const c = lineupContent();
    const start: GameState = { ...newGame(c), room: 'feed', bandName: 'The Alley Cats' };
    const session = new GameSession(c, start, { save: async () => {} });
    const view = createBandLineupView(document, session);
    const progress = createProgress(document, session);
    document.body.replaceChildren(view.element, progress.goals);

    // Hidden outside band-stage, and old progress "Arrange stage" modal button is gone.
    expect(view.element.hidden).toBe(true);
    expect(view.open()).toBe(false);
    expect(progress.goals.querySelector('.goals-band-arrange')).toBeNull();

    // Recruit two musicians and enter the physical Band Stage room
    session.dispatch({ type: 'devBand', character: 'busker', instrument: 'rhythm-guitar' });
    session.dispatch({ type: 'devBand', character: 'bartender', instrument: 'drums' });
    const stageSession = new GameSession(
      c,
      { ...session.state, room: BAND_STAGE_ROOM },
      { save: async () => {} },
    );
    const stageView = createBandLineupView(document, stageSession);
    document.body.replaceChildren(stageView.element);

    expect(stageView.element.hidden).toBe(false);
    expect(stageView.open()).toBe(false); // Non-blocking!
    expect(stageView.element.querySelector('.band-dock-title')?.textContent).toBe('THE ALLEY CATS · SOUNDCHECK');

    // Click busker, then click empty back-left slot -> moves busker
    stageView.element.querySelector<HTMLButtonElement>('[data-member="busker"] .band-performer-main')!.click();
    stageView.element.querySelector<HTMLButtonElement>('[data-empty-slot="back-left"]')!.click();
    expect(stageSession.state.bandPositions?.busker).toBe('back-left');
    expect(stageView.element.querySelector('.band-lineup-callout')?.textContent).toContain('Moved Busker to Back Left');

    // Click bass in rack -> compatibility badges appear on bandmates
    stageView.element.querySelector<HTMLButtonElement>('[data-instrument="bass"]')!.click();
    expect(stageView.element.querySelector('[data-member="busker"]')?.getAttribute('data-fit')).toBe('clash');
    expect(stageView.element.querySelector('[data-member="bartender"]')?.getAttribute('data-fit')).toBe('solid');

    // Click bartender to assign bass
    stageView.element.querySelector<HTMLButtonElement>('[data-member="bartender"] .band-performer-main')!.click();
    expect(stageSession.state.band.find((m) => m.character === 'bartender')?.instrument).toBe('bass');
    expect(stageView.element.querySelector('.band-lineup-callout')?.textContent).toContain('Bartender locks in on Bass');

    // Selecting piano and clicking bartender (who can't play piano) shows bad rejection callout
    stageView.element.querySelector<HTMLButtonElement>('[data-instrument="piano"]')!.click();
    stageView.element.querySelector<HTMLButtonElement>('[data-member="bartender"] .band-performer-main')!.click();
    const callout = stageView.element.querySelector<HTMLElement>('.band-lineup-callout')!;
    expect(callout.dataset.tone).toBe('bad');
    expect(callout.textContent).toContain("doesn't play piano");

    // Selecting instrument and clicking protagonist shows friendly warning
    stageView.element.querySelector<HTMLButtonElement>('[data-instrument="drums"]')!.click();
    stageView.element.querySelector<HTMLButtonElement>('[data-member="player"] .band-performer-main')!.click();
    expect(callout.dataset.tone).toBe('warn');
    expect(callout.textContent).toContain('guitar and lead vocals');

    // Escape clears an active selection without hiding the stage UI
    stageView.element.querySelector<HTMLButtonElement>('[data-instrument="drums"]')!.click();
    expect(stageView.element.querySelector('[data-instrument="drums"]')?.classList.contains('is-selected')).toBe(true);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }));
    expect(stageView.element.querySelector('[data-instrument="drums"]')?.classList.contains('is-selected')).toBe(false);
    expect(stageView.element.hidden).toBe(false);
  });

  it('supports pointer drag-and-drop for moving performers, assigning instruments, and swapping instruments on stage', () => {
    const c = lineupContent();
    const session = new GameSession(c, { ...newGame(c), room: BAND_STAGE_ROOM }, { save: async () => {} });
    session.dispatch({ type: 'devBand', character: 'busker', instrument: 'rhythm-guitar' });
    session.dispatch({ type: 'devBand', character: 'bartender', instrument: 'drums' });

    const view = createBandLineupView(document, session);
    document.body.replaceChildren(view.element);
    mockRect(view.element, 0, 0, 1000, 700);

    // Mock rects for stage slots
    const buskerBtn = view.element.querySelector<HTMLElement>('[data-member="busker"] .band-performer-main')!;
    const backRightSlot = view.element.querySelector<HTMLElement>('[data-stage-slot="back-right"]')!;
    mockRect(backRightSlot, 600, 100, 150, 120);

    // 1. Drag busker onto back-right slot
    buskerBtn.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 1, button: 0, clientX: 50, clientY: 50, bubbles: true }));
    document.dispatchEvent(new PointerEvent('pointermove', { pointerId: 1, clientX: 650, clientY: 150, bubbles: true }));
    document.dispatchEvent(new PointerEvent('pointerup', { pointerId: 1, clientX: 650, clientY: 150, bubbles: true }));
    expect(session.state.bandPositions?.busker).toBe('back-right');

    // 2. Drag bass chip from instrument rack onto bartender card
    const bassChip = view.element.querySelector<HTMLElement>('[data-instrument="bass"]')!;
    const bartenderCard = view.element.querySelector<HTMLElement>('[data-member="bartender"]')!;
    mockRect(bartenderCard, 400, 300, 150, 120);

    bassChip.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 2, button: 0, clientX: 100, clientY: 550, bubbles: true }));
    document.dispatchEvent(new PointerEvent('pointermove', { pointerId: 2, clientX: 450, clientY: 350, bubbles: true }));
    document.dispatchEvent(new PointerEvent('pointerup', { pointerId: 2, clientX: 450, clientY: 350, bubbles: true }));
    expect(session.state.band.find((m) => m.character === 'bartender')?.instrument).toBe('bass');

    // 3. Put bartender back on drums, then drag busker's instrument badge onto bartender to swap!
    session.dispatch({ type: 'assignBandInstrument', character: 'bartender', instrument: 'drums' });
    const buskerInstBtn = view.element.querySelector<HTMLElement>('[data-member-inst="busker"]')!;
    const bartenderCard2 = view.element.querySelector<HTMLElement>('[data-member="bartender"]')!;
    mockRect(bartenderCard2, 400, 300, 150, 120);

    buskerInstBtn.dispatchEvent(new PointerEvent('pointerdown', { pointerId: 3, button: 0, clientX: 650, clientY: 160, bubbles: true }));
    document.dispatchEvent(new PointerEvent('pointermove', { pointerId: 3, clientX: 450, clientY: 350, bubbles: true }));
    document.dispatchEvent(new PointerEvent('pointerup', { pointerId: 3, clientX: 450, clientY: 350, bubbles: true }));
    expect(session.state.band.find((m) => m.character === 'busker')?.instrument).toBe('drums');
    expect(session.state.band.find((m) => m.character === 'bartender')?.instrument).toBe('rhythm-guitar');
  });

  it('places recruited bandmates in sceneView at their resolved 3D stage spot coordinates with instrument clips', () => {
    const real = loadContent();
    const start: GameState = {
      ...newGame(real),
      room: BAND_STAGE_ROOM,
      band: [
        { character: 'elvis-parsley', instrument: 'rhythm-guitar' },
        { character: 'bob-marrow', instrument: 'hand-drums' },
      ],
      bandPositions: {
        player: 'front-center',
        'elvis-parsley': 'back-right',
        'bob-marrow': 'front-left',
      },
    };
    const session = new GameSession(real, start, { save: async () => {} });
    const view = sceneView(session);
    const elvis = view.entities.find((e) => e.hotspot === 'elvis-parsley');
    const bob = view.entities.find((e) => e.hotspot === 'bob-marrow');
    expect(elvis && 'at' in elvis && elvis.at).toEqual(STAGE_SPOT_COORDS['back-right']);
    expect(elvis && 'pose' in elvis && elvis.pose).toBe('strum');
    expect(bob && 'at' in bob && bob.at).toEqual(STAGE_SPOT_COORDS['front-left']);
    expect(bob && 'pose' in bob && bob.pose).toBe('bongos');
  });
});
