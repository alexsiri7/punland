import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { nonEmpty } from './files';
import {
  approachingMusicians,
  type CharacterId,
  type Condition,
  type Content,
  type Deal,
  freeMusicians,
  type GameState,
  type InstrumentId,
  newGame,
  qualitativeRequirements,
  skillLabel,
} from '../../../src/domain';
import { apply } from '../../../src/rules';
import { GameSession } from '../../../src/app/session';
import { mountUi } from '../../../src/presentation/ui';
import { FakeRenderer } from '../fakes/renderer';

const content = loadContent();

function act2State(overrides: Partial<GameState> = {}): GameState {
  const base = newGame(content);
  return {
    ...base,
    act: '2',
    room: 'feed',
    week: 1,
    day: 1,
    weekStartDay: 1,
    flags: { ...base.flags, 'online-open': true, 'page-made': true },
    stats: { ...base.stats },
    ...overrides,
  };
}

describe('domain/hangout', () => {
  it('lists only free musicians (plays.length > 0 and not in band)', () => {
    const state = act2State();
    const free = freeMusicians(content, state);
    const allMusicianIds = Object.values(content.characters)
      .filter((c) => (c.plays?.length ?? 0) > 0)
      .map((c) => c.id);

    expect(free.length).toBe(allMusicianIds.length);
    expect(free.length).toBeGreaterThan(0);
    for (const m of free) {
      expect(content.characters[m.id]!.plays?.length).toBeGreaterThan(0);
    }

    // Recruiting a musician removes them from the hangout.
    const withElvis = act2State({
      band: [{ character: 'elvis-parsley', instrument: 'vocals' }],
    });
    const freeAfter = freeMusicians(content, withElvis);
    expect(freeAfter.some((m) => m.id === 'elvis-parsley')).toBe(false);
    expect(freeAfter.length).toBe(free.length - 1);

    // If they later leave the band, they reappear as free.
    const backFree = freeMusicians(content, act2State({ band: [] }));
    expect(backFree.some((m) => m.id === 'elvis-parsley')).toBe(true);
  });

  it('produces strictly qualitative requirement pills with ZERO digits across all musicians and states', () => {
    const states: GameState[] = [
      newGame(content),
      act2State(),
      act2State({ flags: { 'online-open': true, 'sold-out': true, 'left-elvis-parsley': true }, stamps: { flags: { 'left-elvis-parsley': { step: 0, week: 1, day: 1, stats: {} } } } }),
      act2State({ day: 7, weekStartDay: 1 }), // show night
    ];

    for (const state of states) {
      const free = freeMusicians(content, state);
      for (const m of free) {
        for (const pill of m.requirements) {
          expect(pill).not.toMatch(/\d/);
          expect(pill.trim().length).toBeGreaterThan(0);
        }
      }
    }
  });

  it('says Ozzy wants something brought without naming it, and maps Kurt sold-out to a qualitative pill', () => {
    const state = act2State();
    const ozzyReqs = qualitativeRequirements(content, state, 'ozzy-owlsbourne');
    const cookieName = nonEmpty(content.items['browser-cookie']?.name, 'item browser-cookie');
    expect(ozzyReqs).toContain('Wants something you could bring');
    expect(ozzyReqs.join(' ').toLowerCase()).not.toContain(cookieName.toLowerCase());

    const soldOutState = act2State({
      flags: { 'online-open': true, 'sold-out': true },
      stats: { ...newGame(content).stats, 'music-quality': 500 },
    });
    const kurtReqs = qualitativeRequirements(content, soldOutState, 'kurt-cobbain');
    expect(kurtReqs).toContain("Won't play for sellouts");
  });

  it('translates all condition types qualitatively without numbers', () => {
    const makeContentWithReq = (requires: Condition[]): Content => {
      const char = content.characters['elvis-parsley']!;
      const deal: Deal = {
        id: 'join',
        asks: 'join the band',
        judge: 'engine',
        requires,
        choose: { from: 'plays' },
        gives: {
          line: 'Count me in!',
          effects: [{ join: 'elvis-parsley' as CharacterId, as: '$choice' }],
        },
      };
      return {
        ...content,
        characters: {
          ...content.characters,
          'elvis-parsley': { ...char, deals: [deal] },
        },
      };
    };

    const cases: [Condition[], string][] = [
      [[{ stat: 'followers' as never, atLeast: 100 }], 'More followers'],
      [[{ stat: 'score' as never, atLeast: 400 }], 'Bigger reputation'],
      [[{ stat: 'practice' as never, atLeast: 5 }], 'More practice'],
      [[{ stat: 'music-quality' as never, atLeast: 50 }], 'Tighter sound'],
      [[{ stat: 'looks' as never, atLeast: 50 }], 'More stage presence'],
      [[{ stat: 'instruments' as never, atLeast: 3 }], 'Better gear'],
      [[{ bandSize: { atLeast: 2 } }], 'Bigger band'],
      [[{ has: 'browser-cookie' as never }], `Needs ${nonEmpty(content.items['browser-cookie']?.name, 'item browser-cookie')}`],
      [[{ inBand: 'bob-marrow' as CharacterId }], `Wants ${nonEmpty(content.characters['bob-marrow']?.name, 'character bob-marrow')} in band`],
      [[{ not: { inBand: 'ozzy-owlsbourne' as CharacterId } }], `Won't play with ${nonEmpty(content.characters['ozzy-owlsbourne']?.name, 'character ozzy-owlsbourne')}`],
      [[{ not: { showNight: true } }], 'Not on show night'],
      [[{ bandNamed: true }], 'Name your band'],
      [[{ songs: { atLeast: 1 } }], 'Write a song first'],
    ];

    for (const [req, expected] of cases) {
      const custom = makeContentWithReq(req);
      const state = act2State({
        band: [{ character: 'ozzy-owlsbourne', instrument: 'vocals' }],
        day: 7,
        weekStartDay: 1,
      });
      const pills = qualitativeRequirements(custom, state, 'elvis-parsley');
      expect(pills).toContain(expected);
      for (const p of pills) expect(p).not.toMatch(/\d/);
    }
  });

  it('spotlights musicians whose join requirements are already met as approaching', () => {
    // Low score: nobody approaching yet
    const early = act2State();
    expect(approachingMusicians(content, early)).toHaveLength(0);

    // Score >= 450 & ozzy-fed: Bob, Jimi, Elvis, Kurt, Ozzy should be approaching
    const highScore = act2State({
      flags: { 'online-open': true, 'page-made': true, 'ozzy-fed': true },
      stats: { ...newGame(content).stats, 'music-quality': 460 },
    });
    const approaching = approachingMusicians(content, highScore);
    const ids = approaching.map((m) => m.id);
    expect(ids).toContain('elvis-parsley');
    expect(ids).toContain('bob-marrow');
    expect(ids).toContain('jimi-hendricks');
    expect(ids).toContain('ozzy-owlsbourne');
    expect(ids).toContain('kurt-cobbain');
    expect(ids).not.toContain('hare-styles'); // requires 650

    const elvis = approaching.find((m) => m.id === 'elvis-parsley')!;
    expect(elvis.readyOptions.map((o) => o.instrument)).toEqual(['vocals', 'rhythm-guitar', 'piano']);
    expect(elvis.requirements).toEqual([]);
  });

  it('returns qualitative skill labels with no numbers', () => {
    for (let s = 1; s <= 5; s++) {
      const label = skillLabel(s);
      expect(label.length).toBeGreaterThan(0);
      expect(label).not.toMatch(/\d/);
    }
  });
});

describe('rules recruit command', () => {
  it('runs the join deal effects cleanly and removes the musician from free list', () => {
    const state = act2State({
      flags: { 'online-open': true, 'page-made': true, 'ozzy-fed': true },
      stats: { ...newGame(content).stats, 'music-quality': 450 },
    });
    const beforeMusiciansStat = state.stats['musicians'] ?? 0;

    const { state: next, events } = apply(content, state, {
      type: 'recruit',
      character: 'elvis-parsley',
      deal: 'join',
      choice: 'rhythm-guitar',
    });

    expect(next.band).toContainEqual({ character: 'elvis-parsley', instrument: 'rhythm-guitar' });
    expect(next.stats['musicians']).toBe(beforeMusiciansStat + 1);
    expect(events.some((e) => e.type === 'dealGiven' && e.character === 'elvis-parsley' && e.choice === 'rhythm-guitar')).toBe(true);
    expect(events.some((e) => e.type === 'joinedBand' && e.character === 'elvis-parsley' && e.instrument === 'rhythm-guitar')).toBe(true);
    expect(events.some((e) => e.type === 'said' && e.by === 'elvis-parsley')).toBe(true);
    expect(freeMusicians(content, next).some((m) => m.id === 'elvis-parsley')).toBe(false);
  });

  it('ignores recruit when requirements are not met or instrument is invalid', () => {
    const state = act2State(); // score 0, Elvis not ready
    const { state: unchanged, events } = apply(content, state, {
      type: 'recruit',
      character: 'elvis-parsley',
      deal: 'join',
      choice: 'vocals',
    });
    expect(unchanged.band).toEqual([]);
    expect(events).toEqual([]);

    const readyState = act2State({
      stats: { ...newGame(content).stats, 'music-quality': 450 },
    });
    const { state: badInst } = apply(content, readyState, {
      type: 'recruit',
      character: 'elvis-parsley',
      deal: 'join',
      choice: 'drums' as InstrumentId, // Elvis doesn't play drums
    });
    expect(badInst.band).toEqual([]);
  });
});

describe('UI Musicians Hangout', () => {
  const noopDialogue = {
    turn: async () => ({ line: '', options: [], ended: true }),
  };

  function setupUi(state: GameState) {
    document.body.innerHTML = '';
    const container = document.createElement('div');
    document.body.append(container);
    const session = new GameSession(content, state, { save: async () => {} });
    const renderer = new FakeRenderer();
    renderer.mount(container);
    const ui = mountUi(
      container,
      session,
      renderer,
      { hover: () => {}, left: () => {} },
      noopDialogue,
    );
    ui.shown();
    return { container, session, ui };
  }

  it('does not render a floating Greenroom HUD button and opens the compact card on recruitCard', () => {
    // No floating .hangout-toggle HUD button anywhere in the Online World.
    const { container, session, ui } = setupUi(
      act2State({
        room: 'greenroom',
        bandName: 'The Whiskers',
        week: 0,
        day: 0,
        stats: { ...newGame(content).stats, 'music-quality': 420 },
      }),
    );

    expect(container.querySelector('.hangout-toggle')).toBeNull();
    const dialog = container.querySelector<HTMLElement>('.hangout-view')!;
    expect(dialog.hidden).toBe(true);
    expect(ui.locked?.()).toBe(false);

    // Clicking a non-approaching musician (Hare Styles) opens their compact card with qualitative pills (zero digits).
    session.dispatch({ type: 'activate', hotspot: 'hare-styles' });
    session.dispatch({ type: 'tick', dtMs: 10_000 });
    expect(dialog.hidden).toBe(false);
    expect(ui.locked?.()).toBe(true);
    const hareCard = dialog.querySelector<HTMLElement>('[data-musician="hare-styles"]')!;
    expect(hareCard).not.toBeNull();
    expect(hareCard.classList.contains('hangout-card-approaching')).toBe(false);
    const pills = [...hareCard.querySelectorAll('.hangout-req-pill')].map((el) => el.textContent ?? '');
    expect(pills.length).toBeGreaterThan(0);
    for (const pill of pills) expect(pill).not.toMatch(/\d/);

    // Escape closes the compact card and unlocks room input.
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    expect(dialog.hidden).toBe(true);
    expect(ui.locked?.()).toBe(false);
  });

  it('recruits an approaching musician from their Greenroom Park card, speaks gives.line, and removes them from the park', () => {
    const { container, session, ui } = setupUi(
      act2State({
        room: 'greenroom',
        bandName: 'The Whiskers',
        // Keep week inactive so endDay doesn't transition out of the online room during this UI test
        week: 0,
        day: 0,
        stats: { ...newGame(content).stats, 'music-quality': 420 },
      }),
    );

    const dialog = container.querySelector<HTMLElement>('.hangout-view')!;
    const elvisHotspot = content.rooms['greenroom']!.hotspots.find((h) => h.id === 'elvis-parsley')!;
    expect(session.isPresent(elvisHotspot)).toBe(true);

    // Walk up to Elvis Parsley in Greenroom Park -> opens his compact approaching card
    session.dispatch({ type: 'activate', hotspot: 'elvis-parsley' });
    session.dispatch({ type: 'tick', dtMs: 10_000 });
    expect(dialog.hidden).toBe(false);
    expect(ui.locked?.()).toBe(true);

    const elvisCard = dialog.querySelector<HTMLElement>('[data-musician="elvis-parsley"]')!;
    expect(elvisCard.classList.contains('hangout-card-approaching')).toBe(true);

    // Switch Elvis's instrument to Rhythm guitar and click Recruit
    const guitarChoice = elvisCard.querySelector<HTMLButtonElement>('[data-instrument="rhythm-guitar"]')!;
    guitarChoice.click();
    const updatedCard = dialog.querySelector<HTMLElement>('[data-musician="elvis-parsley"]')!;
    const recruitBtn = updatedCard.querySelector<HTMLButtonElement>('.hangout-recruit')!;
    expect(recruitBtn.textContent).toContain(content.instruments['rhythm-guitar']!.name);
    recruitBtn.click();

    // Elvis is now in the band, card closed, Elvis leaves the park, and his gives.line was spoken!
    expect(session.state.band).toContainEqual({ character: 'elvis-parsley', instrument: 'rhythm-guitar' });
    expect(dialog.hidden).toBe(true);
    expect(ui.locked?.()).toBe(false);
    expect(session.isPresent(elvisHotspot)).toBe(false);
    expect(session.state.saying?.by).toBe('elvis-parsley');
    const elvisLine = nonEmpty(
      content.characters['elvis-parsley']!.deals!.find((d) => d.gives.effects.some((e) => 'join' in e))?.gives.line,
      'elvis-parsley join gives.line',
    );
    expect(session.state.saying?.line).toBe(elvisLine);
  });
});
