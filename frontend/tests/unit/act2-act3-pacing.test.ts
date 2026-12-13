// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../src/content';
import { type Command, type GameEvent, type GameState, newGame, SONG_QUALITY_FACTOR, statValue } from '../../src/domain';
import { apply } from '../../src/rules';

const content = loadContent();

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

function act2Base(overrides: Partial<GameState> = {}): GameState {
  const base = newGame(content);
  return {
    ...base,
    act: '2',
    room: 'high-street',
    at: { ...content.rooms['high-street']!.start },
    day: 2,
    week: 1,
    steps: 20,
    goals: ['help-close', 'make-page'],
    addedGoals: ['help-close', 'prime-slot', 'recruit-one', 'make-page', 'name-band', 'write-song', 'top-charts'],
    flags: {
      ...base.flags,
      'band-name-asked': true,
      'page-made': true,
      'busked-with-bob': true,
    },
    inventory: { carried: ['guitar', 'map', 'found-phone'], pickedUp: [] },
    stats: {
      ...base.stats,
      'music-quality': 60,
      lyrics: 60,
      money: 20,
      followers: 50,
    },
    ...overrides,
  };
}

describe('Act 3 fixes: detectives opening and 2-interview cap', () => {
  it('plays the rug/blanket passing-out opening on first arrival at detectives-office and teaches mem-detectives', () => {
    const base = newGame(content);
    const arriving: GameState = {
      ...base,
      act: '3',
      room: 'detectives-office',
      at: { ...content.rooms['detectives-office']!.start },
      goals: ['find-out', 'meet-detectives', 'leave-home'],
      addedGoals: ['find-out', 'clear-name', 'meet-detectives', 'leave-home', 'meet-at-station'],
      flags: { ...base.flags, 'office-marked': true },
      inventory: { carried: ['incognito-glasses', 'map'], pickedUp: [] },
    };
    const { state, events } = play(arriving, [{ type: 'begin' }]);
    const lines = events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    expect(state.flags['met-detectives']).toBe(true);
    expect(state.flags['act3-passed-out']).toBe(true);
    expect(state.flags['back-in-punland']).toBe(true);
    expect(state.known).toContain('mem-detectives');
    expect(state.goals).toContain('meet-at-station');
    expect(lines.some((l) => /passed out on their rug/.test(l))).toBe(true);
  });

  it('completes question-band after interviewing 2 of 5 poached band members', () => {
    const base = newGame(content);
    const state0: GameState = {
      ...base,
      act: '3',
      room: 'pub',
      at: { ...content.rooms.pub!.start },
      goals: ['find-out', 'meet-detectives', 'leave-home', 'meet-at-station', 'get-keys', 'find-suspect'],
      addedGoals: [
        'find-out',
        'clear-name',
        'meet-detectives',
        'leave-home',
        'meet-at-station',
        'get-keys',
        'find-suspect',
        'question-band',
        'interview-elvis-parsley',
        'interview-frank-sinatrout',
        'interview-ozzy-owlsbourne',
        'interview-bob-marrow',
        'interview-hare-styles',
      ],
      flags: {
        ...base.flags,
        'bark-took-elvis-parsley': true,
        'bark-took-frank-sinatrout': true,
        'bark-took-ozzy-owlsbourne': true,
        'bark-took-bob-marrow': true,
        'bark-took-hare-styles': true,
      },
      inventory: { carried: ['incognito-glasses', 'map'], pickedUp: [] },
    };
    // Interview 1st poached member (Elvis) via his knowledge answer trigger:
    const after1 = play(state0, [
      { type: 'activate', hotspot: 'ask-elvis-parsley' },
      { type: 'offer', character: 'elvis-parsley', trigger: 'answer-band-talk-elvis-parsley' },
      { type: 'leave' },
    ]).state;
    expect(after1.stats['band-interviews']).toBe(1);
    expect(after1.goals).not.toContain('question-band');

    // Interview 2nd poached member (Frank): question-band completes without visiting the other 3!
    const after2 = play(after1, [
      { type: 'activate', hotspot: 'ask-frank-sinatrout' },
      { type: 'offer', character: 'frank-sinatrout', trigger: 'answer-band-talk-frank-sinatrout' },
      { type: 'leave' },
    ]).state;
    expect(after2.stats['band-interviews']).toBe(2);
    expect(after2.goals).toContain('question-band');
  });

  it('still completes question-band after 1 interview when only 1 band member was poached', () => {
    const base = newGame(content);
    const state0: GameState = {
      ...base,
      act: '3',
      room: 'pub',
      at: { ...content.rooms.pub!.start },
      goals: ['find-out', 'meet-detectives', 'leave-home', 'meet-at-station', 'get-keys', 'find-suspect'],
      addedGoals: ['find-out', 'clear-name', 'meet-detectives', 'leave-home', 'meet-at-station', 'get-keys', 'find-suspect', 'question-band', 'interview-elvis-parsley'],
      flags: { ...base.flags, 'bark-took-elvis-parsley': true },
      inventory: { carried: ['incognito-glasses', 'map'], pickedUp: [] },
    };
    const after1 = play(state0, [
      { type: 'activate', hotspot: 'ask-elvis-parsley' },
      { type: 'offer', character: 'elvis-parsley', trigger: 'answer-band-talk-elvis-parsley' },
      { type: 'leave' },
    ]).state;
    expect(after1.stats['band-interviews']).toBe(1);
    expect(after1.goals).toContain('question-band');
  });
});

describe('Act 2 pacing: 3-busk cap, Colonel temptation, cash sinks, synergies & reactive town', () => {
  it('caps busking at 3 times per day and resets on the next morning', () => {
    let state = act2Base();
    const startMoney = state.stats.money ?? 0;
    const startMusic = state.stats['music-quality'] ?? 0;

    // 3 busks succeed
    for (let i = 1; i <= 3; i++) {
      state = play(state, [{ type: 'activate', hotspot: 'busking-pitch' }]).state;
      expect(state.stats['busks-today']).toBe(i);
    }
    const afterThreeMoney = state.stats.money ?? 0;
    const afterThreeMusic = state.stats['music-quality'] ?? 0;
    expect(afterThreeMoney).toBeGreaterThan(startMoney);
    expect(afterThreeMusic).toBe(startMusic + 3);
    expect(state.stats['street-buzz']).toBe(3);

    // 4th busk same day refuses with zero gains
    const fourth = play(state, [{ type: 'activate', hotspot: 'busking-pitch' }]);
    expect(fourth.state.stats['busks-today']).toBe(3);
    expect(fourth.state.stats.money).toBe(afterThreeMoney);
    expect(fourth.state.stats['music-quality']).toBe(afterThreeMusic);
    expect(fourth.events.some((e) => e.type === 'said' && /Three sets on the cobbles/.test(e.line))).toBe(true);

    // Ending the day (rehearsal) resets busks-today back to 0 the next morning
    const nextMorning = play(
      {
        ...fourth.state,
        room: 'rehearsal-room',
        at: { ...content.rooms['rehearsal-room']!.start },
        band: [{ character: 'jimi-hendricks', instrument: 'bass' }],
      },
      [{ type: 'begin' }],
    ).state;
    expect(nextMorning.stats['busks-today']).toBe(0);
  });

  it('makes Colonel Tom Pike a big cash/stat temptation that funds shop, ring-light, and trending promo sinks', () => {
    const atStation = act2Base({
      room: 'coach-station',
      at: { ...content.rooms['coach-station']!.start },
      stats: { ...newGame(content).stats, 'music-quality': 60, lyrics: 60, money: 20, followers: 160 },
      inventory: { carried: ['guitar', 'map', 'found-phone', 'pike-contract'], pickedUp: [] },
    });
    const signed = play(atStation, [{ type: 'select', item: 'pike-contract' }, { type: 'activate', hotspot: 'colonel' }]).state;
    expect(signed.flags['sold-out']).toBe(true);
    expect(signed.stats.money).toBe(260);
    expect(signed.stats['online-presence']).toBe(90);
    expect(signed.stats.looks).toBe(50);
    expect(signed.stats.lyrics).toBe(20);
    expect(signed.stats.followers).toBe(760);

    // Spend Colonel cash on Music Shop pedals (75P) & pro amps (110P)
    let shop = play({ ...signed, room: 'music-shop', at: { ...content.rooms['music-shop']!.start } }, [
      { type: 'activate', hotspot: 'strings-full' },
      { type: 'answer', option: 0 },
      { type: 'activate', hotspot: 'counter' },
      { type: 'answer', option: 0 },
    ]).state;
    expect(shop.flags['bought-stage-pedals']).toBe(true);
    expect(shop.flags['bought-pro-amps']).toBe(true);
    expect(shop.stats.money).toBe(260 - 75 - 110);
    expect(shop.stats['music-quality']).toBe(60 + 30 + 45);

    // Spend cash on Trending velvet-rope promo (95P) & Photo Booth VIP ring-light (95P)
    const funded = { ...shop, stats: { ...shop.stats, money: 200 } };
    const promo = play({ ...funded, room: 'trending', at: { ...content.rooms.trending!.start } }, [
      { type: 'activate', hotspot: 'velvet-rope' },
      { type: 'answer', option: 0 },
    ]).state;
    expect(promo.flags['bought-online-promo']).toBe(true);
    expect(promo.stats['online-presence']).toBe(90 + 40);

    const styled = play({ ...promo, room: 'photo-booth', at: { ...content.rooms['photo-booth']!.start } }, [
      { type: 'activate', hotspot: 'ring-light' },
      { type: 'answer', option: 0 },
    ]).state;
    expect(styled.flags['bought-vip-stylist']).toBe(true);
    expect(styled.stats.looks).toBe(50 + 40);
  });

  it('applies rehearsal cross-path synergies when combining a fresh Dream song and shop gear', () => {
    expect(SONG_QUALITY_FACTOR).toBe(7);
    const rehearsing = act2Base({
      room: 'rehearsal-room',
      at: { ...content.rooms['rehearsal-room']!.start },
      band: [
        { character: 'jimi-hendricks', instrument: 'bass' },
        { character: 'bob-marrow', instrument: 'ukulele' },
        { character: 'ozzy-owlsbourne', instrument: 'organ' },
      ],
      flags: {
        ...newGame(content).flags,
        'band-name-asked': true,
        'new-song-fresh': true,
        'bought-pro-amps': true,
      },
    });
    const { state } = play(rehearsing, [{ type: 'begin' }]);
    // Base 3+ band (+18) + fresh song (+8 mq, +5 lyrics) + shop gear (+4 mq) = +30 mq, +5 lyrics
    expect(state.stats['music-quality']).toBe(60 + 18 + 8 + 4);
    expect(state.stats.lyrics).toBe(60 + 5);
  });

  it('triggers distinct reactive town encounters for busking street-buzz vs online selfie fame', () => {
    // High street-buzz on High Street -> street recognition + tip
    const busker = act2Base({
      room: 'high-street',
      at: { ...content.rooms['high-street']!.start },
      steps: 20,
      stats: { ...newGame(content).stats, 'street-buzz': 12, 'music-quality': 120, lyrics: 60, money: 20, followers: 60 },
      stamps: { ...newGame(content).stamps, flags: { 'fan-moment': { step: 0, day: 0 } } },
    });
    const streetRes = play(busker, [{ type: 'begin' }]);
    expect(streetRes.events.some((e) => e.type === 'said' && /busking cat/i.test(e.line))).toBe(true);
    expect(streetRes.state.stats.money).toBe(24);

    // High online-presence in Co-op -> aisle selfie with shutter flash
    const onlineStar = act2Base({
      room: 'co-op',
      at: { ...content.rooms['co-op']!.start },
      steps: 20,
      flags: {
        ...newGame(content).flags,
        'band-name-asked': true,
        'page-made': true,
        'sm-advice': true,
      },
      stats: { ...newGame(content).stats, 'online-presence': 160, 'music-quality': 60, lyrics: 60, looks: 40, followers: 100 },
      stamps: { ...newGame(content).stamps, flags: { 'fan-moment': { step: 0, day: 0 }, 'sm-advice': { step: 20, day: 2 } } },
    });
    const selfieRes = play(onlineStar, [{ type: 'begin' }]);
    expect(selfieRes.events.some((e) => e.type === 'said' && /selfie by the eggs/i.test(e.line))).toBe(true);
    expect(statValue(content, selfieRes.state, 'followers')).toBe(105);
  });
});
