import { afterEach, describe, expect, it } from 'vitest';
import { GameSession } from '../../../src/app/session';
import { loadContent } from '../../../src/content';
import {
  analyzeSongMemories,
  bandCritiqueLine,
  bandFeedbackFacts,
  type Command,
  dreamSongReaction,
  fromSave,
  type GameEvent,
  gameFacts,
  type GameState,
  memoryFeelings,
  memoryResonance,
  newGame,
  songMasterCritique,
  toSave,
} from '../../../src/domain';
import { createBoardView } from '../../../src/presentation/ui/board';
import { createWeekResultsView } from '../../../src/presentation/ui/weekResults';
import { apply, memberMoodOf, offers } from '../../../src/rules';
import { asPlayed, having, hotspotIn, linesOf } from './files';

const content = loadContent();
const nameOf = (character: string) => content.characters[character]!.name;
const memory = (id: string) => content.knowledge[id]!.memory!.name;
/** What a rehearsal asks before it takes the day, among `effects`. */
const promptOf = (effects: readonly object[]) => asPlayed(effects.flatMap((e) => ('prompt' in e ? [String(e.prompt)] : []))[0]!);

function play(state: GameState, commands: readonly Command[]): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  for (const command of commands) {
    let step = apply(content, state, command);
    events.push(...step.events);
    let guard = 0;
    while ((step.state.walk || step.state.cue) && guard < 4000) {
      step = apply(content, step.state, { type: 'tick', dtMs: 100 });
      events.push(...step.events);
      guard++;
    }
    state = step.state;
  }
  return { state, events };
}

function act2State(overrides: Partial<GameState> = {}): GameState {
  const base = newGame(content);
  return {
    ...base,
    act: '2',
    room: 'high-street',
    at: { ...content.rooms['high-street']!.start },
    day: 3,
    week: 1,
    weekStartDay: 1,
    steps: 25,
    goals: ['help-close', 'make-page'],
    addedGoals: ['help-close', 'prime-slot', 'recruit-one', 'make-page', 'write-song', 'top-charts'],
    flags: {
      ...base.flags,
      'band-name-asked': true,
      'page-made': true,
      'busked-with-bob': true,
      'bartender-upstairs': true,
    },
    inventory: { carried: ['guitar', 'map', 'found-phone'], pickedUp: [] },
    stats: {
      ...base.stats,
      'music-quality': 60,
      lyrics: 60,
      looks: 20,
      'online-presence': 30,
      money: 30,
      followers: 50,
    },
    known: ['mem-coach', 'mem-mayor', 'mem-last-string', 'mem-milk', 'mem-first-follower'],
    ...overrides,
  };
}

describe('Act 2 Song Master feedback & Dream memory guidance', () => {
  it('exposes poetic feelings and memory resonance without numbers', () => {
    const feelings = memoryFeelings(content, 'mem-coach');
    expect(feelings.length).toBeGreaterThan(0);
    expect(feelings.every((f) => !/\d/.test(f))).toBe(true);

    // mem-coach and mem-mayor share 'guitar' and 'home'
    const res = memoryResonance(content, ['mem-coach'], 'mem-mayor');
    expect(res.length).toBeGreaterThan(0);
    expect(res[0]).toContain(memory('mem-coach'));

    // mem-milk shares nothing with mem-coach
    expect(memoryResonance(content, ['mem-coach'], 'mem-milk')).toEqual([]);
  });

  it('pinpoints paired memories, outlier, and suggested swap without calling Act 2 songs excellent', () => {
    const analysis = analyzeSongMemories(
      content,
      ['mem-coach', 'mem-mayor', 'mem-milk', 'mem-last-string'],
      ['mem-coach', 'mem-mayor', 'mem-milk'],
    );
    expect(analysis.bestPair?.ids).toEqual(['mem-coach', 'mem-mayor']);
    expect(analysis.outlier).toBe('mem-milk');
    expect(analysis.suggestedSwap).toBe('mem-last-string');

    const withPartial = act2State({
      flags: { ...newGame(content).flags, 'wrote-act2-song': true },
      songsWritten: 1,
      song: {
        picks: ['mem-coach', 'mem-mayor', 'mem-milk'],
        memories: ['mem-coach', 'mem-mayor', 'mem-milk'],
        lines: ['Rolled in on the night coach', 'Strung with a golden hair', 'A glass of milk on the house'],
        score: 3,
        source: 'model',
      },
    });
    const critique = songMasterCritique(content, withPartial);
    expect(critique).toContain(memory('mem-coach'));
    expect(critique).toContain(memory('mem-milk'));
    // Never which memory to use instead: that is the player's to find (Alex, 2026-12-24).
    expect(critique).not.toContain(memory('mem-last-string'));
    expect(critique).not.toMatch(/\d/);
    expect(critique.toLowerCase()).not.toContain('excellent');

    // Even a 5/5 song in Act 2 peaks at "getting there / good bones" — never "excellent".
    const withTight = act2State({
      flags: { ...newGame(content).flags, 'wrote-act2-song': true },
      songsWritten: 1,
      song: {
        picks: ['mem-coach', 'mem-mayor', 'mem-last-string'],
        memories: ['mem-coach', 'mem-mayor', 'mem-last-string'],
        lines: ['Rolled in on the night coach', 'Strung with a golden hair', 'The dog took the last string'],
        score: 5,
        source: 'model',
      },
    });
    const topCritique = songMasterCritique(content, withTight);
    expect(topCritique.toLowerCase()).not.toContain('excellent');
    expect(topCritique.toLowerCase()).not.toContain('masterpiece');
    expect(topCritique).toMatch(/getting there|good bones/i);
    expect(dreamSongReaction(content, withTight.song)).toMatch(/clicked into one song/i);
  });

  it('opens AI talk with Song Master in the Co-op after writing an Act 2 song and injects craft notes into gameFacts', () => {
    const state = act2State({
      room: 'co-op',
      at: { ...content.rooms['co-op']!.start },
      flags: {
        ...newGame(content).flags,
        'band-name-asked': true,
        'wrote-act2-song': true,
        'sm-advice': true,
        // He is there from day 2 only once Bark has done his shopping.
        'bark-run-coop': true,
      },
      stamps: { ...newGame(content).stamps, flags: { 'sm-advice': { step: 25, day: 3 } } },
      songsWritten: 1,
      song: {
        picks: ['mem-coach', 'mem-mayor', 'mem-milk'],
        memories: ['mem-coach', 'mem-mayor', 'mem-milk'],
        lines: ['Rolled in on the night coach', 'Strung with a golden hair'],
        score: 3,
        source: 'model',
        reason: 'Coach and Mayor share guitar grit while milk drifts.',
      },
    });

    const talked = play(state, [{ type: 'activate', hotspot: 'song-master' }]);
    expect(talked.state.talking).toBe('song-master');

    const facts = gameFacts(content, state, [], [], { character: 'song-master' });
    expect(facts.latest_song?.reason).toContain('Coach and Mayor share guitar grit');
    expect(facts.latest_song?.critique).toContain(memory('mem-milk'));
  });
});

describe('Act 2 rehearsal inversion, prompts, neglect softening, skill scaling & switching', () => {
  it('prompts on Mr P. Ano rehearsal room entry, allows cancelling, and gives paid critique + softens neglect on confirm', () => {
    const entered = act2State({
      room: 'rehearsal-room',
      at: { ...content.rooms['rehearsal-room']!.start },
      band: [
        { character: 'elvis-parsley', instrument: 'piano' },
        { character: 'bob-marrow', instrument: 'ukulele' },
      ],
      stamps: {
        ...newGame(content).stamps,
        joined: { 'elvis-parsley': { step: 1, day: 1 }, 'bob-marrow': { step: 1, day: 1 } },
        talked: { 'elvis-parsley': { step: 1, day: 1 }, 'bob-marrow': { step: 1, day: 1 } },
      },
    });

    // Entering opens confirmation prompt without burning the day or money.
    const prompted = play(entered, [{ type: 'begin' }]);
    expect(prompted.state.prompting?.text).toMatch(promptOf(having(content.rooms['rehearsal-room']!.onStart, { not: { dayOver: true } }, { bandSize: { atLeast: 1 } }).effects));
    expect(prompted.state.day).toBe(3);
    expect(prompted.state.stats.money).toBe(30);

    // Picking "Just looking around" (last option) does not burn day or money.
    const declined = play(prompted.state, [
      { type: 'answer', option: prompted.state.prompting!.options.length - 1 },
    ]);
    expect(declined.state.day).toBe(3);
    expect(declined.state.stats.money).toBe(30);

    // Clicking amps re-opens prompt; confirming pays 15 Punds (+8 bar shift), calls out Elvis on piano, and softens neglect.
    const confirmed = play(declined.state, [
      { type: 'activate', hotspot: 'amps' },
      { type: 'answer', option: 0 },
    ]);
    expect(confirmed.state.stats.money).toBe(30 - 15 + 8);
    expect(confirmed.state.stats['music-quality']).toBe(60 + 22);
    expect(confirmed.state.stats.practice).toBe(1);
    expect(confirmed.state.known).toContain('mem-rehearsal');
    // Neglect softened: talked stamp refreshed to day 3 (day of rehearsal) for every bandmate.
    expect(confirmed.state.stamps?.talked?.['elvis-parsley']?.day).toBe(3);
    expect(confirmed.state.stamps?.talked?.['bob-marrow']?.day).toBe(3);
    // Mr P. Ano called out Elvis on piano and suggested vocals!
    const panoLines = confirmed.events
      .filter((e) => e.type === 'said' && e.by === 'shop-owner')
      .map((e) => (e.type === 'said' ? e.line : ''));
    const instrument = (id: string) => content.instruments[id]!.name.toLowerCase();
    const callout = `${nameOf('elvis-parsley')} isn't pulling their weight on ${instrument('piano')}`;
    expect(panoLines.some((l) => l.includes(callout) && l.includes(instrument('vocals')))).toBe(true);
  });

  it('gates free basement rehearsal on bond >= 2 with bartender and gives Nina crowd/vibe critique', () => {
    const locked = act2State({
      room: 'holding-pen',
      at: { ...content.rooms['holding-pen']!.start },
      band: [
        { character: 'frank-sinatrout', instrument: 'vocals' },
        { character: 'ozzy-owlsbourne', instrument: 'organ' },
      ],
      stats: { ...newGame(content).stats, money: 5, 'music-quality': 60, looks: 20, followers: 50, bond: 1 },
    });

    // Without basement-rehearsals flag, clicking dark stage refuses without burning day.
    const refused = play(locked, [{ type: 'activate', hotspot: 'stage-dark' }]);
    expect(refused.state.prompting).toBeUndefined();
    expect(refused.state.day).toBe(3);
    const stage = hotspotIn(content, 'holding-pen', 'stage-dark').interactions;
    const refusal = linesOf(stage.find((i) => i.when?.length === 1));
    const refusals = refused.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    expect(refusals).toEqual(refusal.map((line) => expect.stringMatching(asPlayed(line))));

    // Once bartender grants basement-rehearsals (bond >= 2), basement rehearsal is FREE and Nina flags Frank vs Ozzy tension!
    const unlocked = {
      ...locked,
      stats: { ...locked.stats, bond: 2 },
      flags: { ...locked.flags, 'basement-rehearsals': true, 'bartender-rehearsals': true },
    };
    const prompted = play(unlocked, [{ type: 'activate', hotspot: 'stage-dark' }]);
    expect(prompted.state.prompting?.text).toMatch(promptOf(stage[0]!.effects));

    const rehearsed = play(prompted.state, [{ type: 'answer', option: 0 }]);
    // The band comes over: they are up on the stage with him from the fade in, and gone in the morning.
    const shown = rehearsed.events.flatMap((e) => (e.type === 'hotspotShown' ? [e.hotspot] : []));
    expect(shown).toEqual(expect.arrayContaining(['stage-frank-sinatrout', 'stage-ozzy-owlsbourne']));
    expect(rehearsed.state.flags['band-on-stage']).toBe(false);
    // Free: money only goes UP by +8 from evening bar shift (no rehearsal fee deducted!)
    expect(rehearsed.state.stats.money).toBe(5 + 8);
    expect(rehearsed.state.stats['music-quality']).toBe(60 + 14);
    expect(rehearsed.state.stats.followers).toBe(50 + 20);
    expect(rehearsed.state.stats.practice).toBe(1);
    const ninaLines = rehearsed.events
      .filter((e) => e.type === 'said' && e.by === 'bartender')
      .map((e) => (e.type === 'said' ? e.line : ''));
    expect(ninaLines.some((l) => l.includes(nameOf('frank-sinatrout')) && l.includes(`glaring at ${nameOf('ozzy-owlsbourne')}`))).toBe(true);

    // Also verify domain helpers directly for Nina's & Mr P. Ano's AI facts
    const facts = bandFeedbackFacts(content, unlocked, (id) => memberMoodOf(content, unlocked, id));
    expect(facts.some((f) => f.includes(`clashing with ${nameOf('ozzy-owlsbourne')}`))).toBe(true);
    expect(bandCritiqueLine(content, unlocked, 'nina', (id) => memberMoodOf(content, unlocked, id))).toContain(
      nameOf('frank-sinatrout'),
    );
  });

  it('scales bandmate stat raises by skill and lets bandmates switch instruments for free without ending the day', () => {
    const state = act2State({
      room: 'pub',
      at: { ...content.rooms.pub!.start },
      band: [{ character: 'elvis-parsley', instrument: 'piano' }],
      stats: { ...newGame(content).stats, 'music-quality': 68, looks: 20 },
    });

    // Offline offers show switch-instrument options excluding current instrument (piano)
    const elvisOffers = offers(content, state, 'elvis-parsley');
    const switchOffers = elvisOffers.filter(
      (o): o is Extract<(typeof elvisOffers)[number], { kind: 'deal' }> => o.kind === 'deal' && o.deal === 'switch-instrument',
    );
    expect(switchOffers.map((o) => o.choice)).toEqual(['vocals', 'rhythm-guitar']);
    expect(switchOffers[0]!.text).toBe(`Ask to switch: to ${content.instruments.vocals!.name.toLowerCase()}`);

    // Triggering switch-instrument (while talking to Elvis) updates band, swaps +8 piano for +14 looks / +12 music-quality, and does NOT end the day.
    const switched = apply(
      content,
      { ...state, talking: 'elvis-parsley' },
      {
        type: 'trigger',
        character: 'elvis-parsley',
        trigger: 'give:switch-instrument',
        choice: 'vocals',
      },
    );
    expect(switched.state.band).toEqual([{ character: 'elvis-parsley', instrument: 'vocals' }]);
    expect(switched.state.stats['music-quality']).toBe(68 - 8 + 12);
    expect(switched.state.stats.looks).toBe(20 + 14);
    expect(switched.state.dayPending).toBeUndefined();
  });
});

describe('Act 2 Charts Board deltas, Show Night indirect recap, and world humming/selfies', () => {
  afterEach(() => document.body.replaceChildren());

  it('tracks lastPlaces on closeBoard and shows movement arrows, recruitable stars, and qualitative chase cue', () => {
    const start = act2State({
      room: 'holding-pen',
      at: { ...content.rooms['holding-pen']!.start },
      flags: { ...newGame(content).flags, 'band-name-asked': true, 'first-show-played': true },
      stats: { ...newGame(content).stats, 'music-quality': 100, lyrics: 60, looks: 20, 'online-presence': 30 },
    });
    const opened1 = play(start, [{ type: 'activate', hotspot: 'charts-board' }]).state;
    expect(opened1.board?.subtitle).toMatch(/^Next act to catch:/);
    expect(opened1.board?.places.some((p) => p.recruitable === true)).toBe(true);

    // Close board -> saves lastPlaces
    const closed1 = play(opened1, [{ type: 'closeBoard' }]).state;
    expect(closed1.lastPlaces?.charts?.paws).toBeDefined();

    // Boost score significantly and reopen -> player row has positive delta and board UI renders ▲/★
    const boosted: GameState = {
      ...closed1,
      stats: { ...closed1.stats, 'music-quality': 350, lyrics: 150, looks: 120, 'online-presence': 120 },
    };
    const session = new GameSession(content, boosted, { save: async () => {} });
    const view = createBoardView(document, session);
    document.body.append(view.element);

    session.dispatch({ type: 'activate', hotspot: 'charts-board' });
    for (let i = 0; i < 2000 && (session.state.walk || session.state.cue); i++) {
      session.dispatch({ type: 'tick', dtMs: 50 });
    }
    expect(view.open()).toBe(true);
    const playerRow = view.element.querySelector('[aria-current="true"]');
    expect(playerRow?.querySelector('.board-delta-up')?.textContent).toMatch(/^▲+$/);
    expect(view.element.querySelector('.board-subtitle')?.textContent).toMatch(/Next act to catch:|Top of the charts/);
    expect(view.element.querySelector('.board-legend')?.hasAttribute('hidden')).toBe(false);
  });

  it('populates digit-free indirect Show Night recap beats, saves them across reload, and renders them in Week Results', async () => {
    const showNight = act2State({
      room: 'holding-pen',
      at: { ...content.rooms['holding-pen']!.start },
      day: 6,
      week: 1,
      weekStartDay: 0,
      band: [
        { character: 'bob-marrow', instrument: 'ukulele' },
        { character: 'jimi-hendricks', instrument: 'bass' },
        { character: 'ozzy-owlsbourne', instrument: 'organ' },
      ],
      flags: {
        ...newGame(content).flags,
        'band-name-asked': true,
        'new-song-fresh': true,
        'crows-agreed': true,
        'first-show-played': true,
      },
      stats: {
        ...newGame(content).stats,
        'music-quality': 120,
        lyrics: 100,
        looks: 80,
        'online-presence': 60,
        'street-buzz': 5,
      },
      songsWritten: 1,
      song: {
        picks: ['mem-coach', 'mem-mayor', 'mem-last-string'],
        memories: ['mem-coach', 'mem-mayor', 'mem-last-string'],
        lines: ['Rolled in on the night coach', 'Strung with a golden hair'],
        score: 4,
        source: 'model',
      },
    });

    const session = new GameSession(content, showNight, { save: async () => {} });
    const view = createWeekResultsView(document, session, {
      turn: async () => null,
      directWeek: async () => ({ moves: [], news: ['The basement buzzed long after last orders.'] }),
    });
    document.body.append(view.element);

    session.dispatch({ type: 'activate', hotspot: 'stage' });
    for (let i = 0; i < 4000 && (session.state.walk || session.state.cue); i++) {
      session.dispatch({ type: 'tick', dtMs: 100 });
    }

    await new Promise((r) => setTimeout(r, 20));
    expect(session.state.weekClosing?.status).toBe('showing');
    const recap = session.state.weekResults?.at(-1)?.recap ?? [];
    expect(recap.length).toBeGreaterThanOrEqual(3);
    expect(recap.every((line) => !/\d/.test(line))).toBe(true);
    expect(recap.some((line) => line.includes('Strung with a golden hair'))).toBe(true);
    expect(recap.some((line) => /selfie/i.test(line))).toBe(true);
    expect(recap.some((line) => /busking on the High Street/.test(line))).toBe(true);
    expect(recap.some((line) => /filled the basement stage/.test(line))).toBe(true);
    expect(recap.some((line) => /climbed the Punland Charts/.test(line))).toBe(true);
    expect(view.element.querySelectorAll('.week-results-recap-item').length).toBe(recap.length);

    // Persists across save/reload!
    const saved = { ...toSave(session.state, content), savedAt: '2026-12-14T00:00:00.000Z' };
    const restored = fromSave(saved, content);
    expect(restored.weekResults?.at(-1)?.recap).toEqual(recap);
  });

  it('has townsfolk sing back your composed song line and ask for selfies as looks rise', () => {
    const humState = act2State({
      room: 'high-street',
      at: { ...content.rooms['high-street']!.start },
      flags: { ...newGame(content).flags, 'band-name-asked': true, 'wrote-act2-song': true },
      stats: { ...newGame(content).stats, lyrics: 100, looks: 20 },
      songsWritten: 1,
      song: {
        picks: ['mem-coach', 'mem-mayor', 'mem-last-string'],
        memories: ['mem-coach', 'mem-mayor', 'mem-last-string'],
        lines: ['Strung my guitar with a golden hair'],
        score: 4,
        source: 'model',
      },
    });
    const humRes = play(humState, [{ type: 'begin' }]);
    expect(humRes.events.some((e) => e.type === 'said' && e.line.includes('Strung my guitar with a golden hair'))).toBe(true);
    expect(humRes.state.flags['song-hummed']).toBe(true);

    // Next entry with looks >= 45, in something new, triggers the outfit selfie encounter; in the
    // old hoodie nobody loves the outfit (blind run 2026-12-28).
    const hoodie: GameState = { ...humRes.state, stats: { ...humRes.state.stats, looks: 50 } };
    expect(play(hoodie, [{ type: 'begin' }]).events.some((e) => e.type === 'said' && /Quick selfie/i.test(e.line))).toBe(false);
    const lookState: GameState = {
      ...hoodie,
      inventory: { ...hoodie.inventory, carried: [...hoodie.inventory.carried, 'star-shades'] },
    };
    const lookRes = play(lookState, [{ type: 'begin' }]);
    const outfit = linesOf(having(content.rooms['high-street']!.onStart, { set: 'selfie-look-seen' }));
    expect(lookRes.events.flatMap((e) => (e.type === 'said' ? [e.line] : []))).toEqual(outfit);
    expect(lookRes.state.flags['selfie-look-seen']).toBe(true);
  });
});
