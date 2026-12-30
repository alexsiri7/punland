// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent } from '../../../src/content';
import { type Command, type GameEvent, type GameState, newGame, SONG_QUALITY_FACTOR, statValue } from '../../../src/domain';
import { apply, isPresent } from '../../../src/rules';
import { having, hotspotIn, linesOf } from './files';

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
    addedGoals: ['help-close', 'prime-slot', 'recruit-one', 'make-page', 'write-song', 'top-charts'],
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
    expect(lines).toEqual(expect.arrayContaining(linesOf(having(content.rooms['detectives-office']!.onStart, { set: 'act3-passed-out' }))));
  });

  it('completes question-band after interviewing 2 of 5 poached band members', () => {
    const base = newGame(content);
    const state0: GameState = {
      ...base,
      act: '3',
      room: 'pub',
      at: { ...content.rooms.pub!.start },
      goals: ['find-out', 'meet-detectives', 'leave-home', 'meet-at-station', 'get-keys', 'find-suspect', 'find-motive'],
      addedGoals: [
        'find-out',
        'clear-name',
        'meet-detectives',
        'leave-home',
        'meet-at-station',
        'get-keys',
        'find-suspect',
        'find-motive',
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

  it("holds the band interviews until Bark's flat has been searched", () => {
    const base = newGame(content);
    const state0: GameState = {
      ...base,
      act: '3',
      room: 'pub',
      at: { ...content.rooms.pub!.start },
      goals: ['find-out', 'meet-detectives', 'leave-home', 'meet-at-station', 'get-keys'],
      addedGoals: ['find-out', 'clear-name', 'meet-detectives', 'leave-home', 'meet-at-station', 'get-keys', 'find-suspect'],
      flags: { ...base.flags, 'bark-took-elvis-parsley': true },
      inventory: { carried: ['incognito-glasses', 'map'], pickedUp: [] },
    };
    // The crime scene is done: following the cheese opens, the band does not yet.
    const afterScene = play(state0, [{ type: 'devGoal', goal: 'find-suspect', reached: true }]).state;
    expect(afterScene.addedGoals).toContain('find-motive');
    expect(afterScene.addedGoals).not.toContain('question-band');
    expect(afterScene.addedGoals).not.toContain('interview-elvis-parsley');
    // Bark's flat searched: now the band is worth asking.
    const afterFlat = play(afterScene, [{ type: 'devGoal', goal: 'find-motive', reached: true }]).state;
    expect(afterFlat.addedGoals).toContain('question-band');
    expect(afterFlat.addedGoals).toContain('interview-elvis-parsley');
  });

  it('still completes question-band after 1 interview when only 1 band member was poached', () => {
    const base = newGame(content);
    const state0: GameState = {
      ...base,
      act: '3',
      room: 'pub',
      at: { ...content.rooms.pub!.start },
      goals: ['find-out', 'meet-detectives', 'leave-home', 'meet-at-station', 'get-keys', 'find-suspect', 'find-motive'],
      addedGoals: ['find-out', 'clear-name', 'meet-detectives', 'leave-home', 'meet-at-station', 'get-keys', 'find-suspect', 'find-motive', 'question-band', 'interview-elvis-parsley'],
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

  it('snaps Paws out of hiding via Bark launching a world-premiere song tonight', () => {
    const base = newGame(content);
    const inTimeline: GameState = {
      ...base,
      act: '3',
      room: 'timeline',
      at: { ...content.rooms.timeline!.start },
      flags: {
        ...base.flags,
        'news-missing': true,
        'news-blood': true,
        'news-row': true,
        'news-wanted': true,
        'news-read': true,
      },
    };
    const { state, events } = play(inTimeline, [{ type: 'activate', hotspot: 'stories' }]);
    // Bark's launch is a post's message (a caption), the player's reaction a line.
    const lines = events.flatMap((e) => (e.type === 'said' || e.type === 'captioned' ? [e.type === 'said' ? e.line : e.text] : []));
    expect(state.goals).toContain('find-out');
    // The red stain is already seen here, so the news that doesn't repeat it plays.
    const seenStain = hotspotIn(content, 'timeline', 'stories').interactions.filter((i) => i.when?.some((w) => 'flag' in w && w.flag === 'news-blood'));
    const news = having(seenStain, { give: 'launch-flyer' });
    expect(news.effects.some((e) => 'caption' in e)).toBe(true);
    expect(lines.slice(0, linesOf(news).length)).toEqual(linesOf(news));
  });

  it('admires Bark flat rehearsal space and shows Bark’s flyer, print and rubbing as gaps on the Case Board until found', () => {
    const base = newGame(content);
    const atBark: GameState = {
      ...base,
      act: '3',
      room: 'bark-flat',
      at: { ...content.rooms['bark-flat']!.start },
      goals: ['find-out', 'meet-detectives', 'leave-home', 'meet-at-station', 'find-suspect'],
      inventory: { carried: ['incognito-glasses', 'map'], pickedUp: [] },
    };
    const barkRes = play(atBark, [{ type: 'begin' }]);
    const barkLines = barkRes.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    // Walked in, not delivered in the cheese sack.
    const walkedIn = content.rooms['bark-flat']!.onStart!.find((o) => !o.when?.some((w) => 'flag' in w && w.flag === 'sack-delivered'));
    expect(barkLines).toEqual(linesOf(walkedIn));

    // Without Bark's flyer, his lifted print and the notepad rubbing, the case board opens with
    // gaps where they go, the gaps showing what is still to find
    const officeNoPass: GameState = {
      ...base,
      act: '3',
      room: 'detectives-office',
      at: { ...content.rooms['detectives-office']!.start },
      goals: ['find-out', 'meet-detectives', 'leave-home', 'meet-at-station', 'find-suspect', 'find-motive', 'question-band'],
      inventory: { carried: ['incognito-glasses', 'map'], pickedUp: [] },
    };
    const noPassRes = play(officeNoPass, [{ type: 'activate', hotspot: 'case-board' }]);
    const noPassLines = noPassRes.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    expect(noPassLines).toEqual([]);
    expect(noPassRes.state.connecting?.missing?.map((p) => p.id)).toEqual(['bark-print', 'flyer', 'notepad', 'alibi']);
    expect(noPassRes.state.connecting?.pins.map((p) => p.id)).not.toContain('flyer');

    // With the launch flyer, Bark's print, the rubbing, and the CCTV alibi, looking at case-board opens the board
    const officeWithPass: GameState = {
      ...officeNoPass,
      flags: { ...officeNoPass.flags, 'clue-bark-print': true, 'clue-rubbing': true, 'clue-alibi': true },
      inventory: { carried: ['incognito-glasses', 'map', 'launch-flyer', 'alibi-tape'], pickedUp: ['launch-flyer', 'alibi-tape'] },
    };
    const openRes = play(officeWithPass, [{ type: 'activate', hotspot: 'case-board' }]);
    expect(openRes.state.connecting).toBeDefined();
    const pins = openRes.state.connecting!.pins.map((p) => p.id);
    expect(pins).toEqual(expect.arrayContaining(['glass', 'print', 'bark-print', 'flyer', 'notepad', 'song', 'alibi']));
    expect(openRes.state.connecting!.cards?.map((c) => c.id)).toContain('c3');

    const solvedRes = play(openRes.state, [
      { type: 'tieString', a: 'glass', b: 'carton' },
      { type: 'tieString', a: 'cuffs', b: 'fridge' },
      { type: 'tieString', a: 'flyer', b: 'notepad' },
      { type: 'tieString', a: 'song', b: 'page' },
      { type: 'tieString', a: 'print', b: 'bark-print' },
      { type: 'tieString', a: 'bark-print', b: 'alibi' },
      { type: 'tellStory' },
      { type: 'storyTold', lines: null },
      { type: 'closeStrings' },
    ]);
    const solvedLines = solvedRes.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    expect(solvedRes.state.goals).toContain('talk-case');
    const board = hotspotIn(content, 'detectives-office', 'case-board').interactions[0]!.effects.find((e) => 'connect' in e)!;
    expect(solvedLines).toEqual(expect.arrayContaining(linesOf('onSolved' in board && board.onSolved)));
  });

  it('reconciles Song Master timeline in bathroom and sings composed soulful-song on Act 3 stage', () => {
    const base = newGame(content);
    const inBathroom: GameState = {
      ...base,
      act: '3',
      room: 'bathroom',
      at: { ...content.rooms.bathroom!.start },
      goals: ['find-out', 'meet-detectives', 'leave-home', 'meet-at-station', 'find-suspect', 'find-motive', 'question-band', 'talk-case', 'get-pass', 'go-to-show'],
      flags: { ...base.flags, 'bark-show-seen': true, 'out-of-order-up': true },
      inventory: { carried: ['incognito-glasses', 'map', 'backstage-pass', 'stall-key'], pickedUp: ['stall-key'] },
    };
    const rescueRes = play(inBathroom, [
      { type: 'select', item: 'stall-key' },
      { type: 'activate', hotspot: 'last-stall' },
    ]);
    const rescueLines = rescueRes.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    const freed = having(hotspotIn(content, 'bathroom', 'last-stall').interactions, { set: 'sm-freed' });
    expect(rescueLines).toEqual(expect.arrayContaining(linesOf(freed)));

    const onStage: GameState = {
      ...base,
      act: '3',
      room: 'holding-pen',
      at: { ...content.rooms['holding-pen']!.start },
      goals: ['find-out', 'clear-name'],
      flags: { ...base.flags, 'crows-agreed': true, 'first-show-played': true, 'act3-cleared': true, 'sm-freed': true },
      song: {
        picks: ['mem-detectives', 'mem-chewed-cuffs', 'mem-notepad'],
        memories: ['mem-detectives', 'mem-chewed-cuffs', 'mem-notepad'],
        lines: ['Custom dream verse one', 'Custom dream verse two'],
        score: 5,
        source: 'model',
      },
      inventory: { carried: ['soulful-song', 'map'], pickedUp: [] },
    };
    const finaleRes = play(onStage, [{ type: 'activate', hotspot: 'stage' }]);
    const finaleLines = finaleRes.events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
    expect(finaleRes.state.flags['act3-done']).toBe(true);
    expect(finaleRes.state.act).toBe('4');
    expect(finaleLines.some((l) => l.includes('Custom dream verse one'))).toBe(true);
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
    const enough = having(hotspotIn(content, 'high-street', 'busking-pitch').interactions, { stat: 'busks-today', atLeast: 3 });
    expect(fourth.events.flatMap((e) => (e.type === 'said' ? [e.line] : []))).toEqual(linesOf(enough));

    // Ending the day (paid rehearsal in Mr P. Ano's room after confirming prompt) resets busks-today back to 0 the next morning
    const nextMorning = play(
      {
        ...fourth.state,
        room: 'rehearsal-room',
        at: { ...content.rooms['rehearsal-room']!.start },
        band: [{ character: 'jimi-hendricks', instrument: 'bass' }],
      },
      // Mr P. Ano's room is booked from a prompt (fifteen Punds); the first option is "Rehearse here".
      [{ type: 'begin' }, { type: 'answer', option: 0 }],
    ).state;
    expect(nextMorning.stats['busks-today']).toBe(0);
  });

  it('makes Colonel Tom Pike a big cash/stat temptation that funds shop, ring-light, and trending promo sinks', () => {
    const arriving = act2Base({
      flags: { ...act2Base().flags, arrived: true },
      room: 'coach-station',
      at: { ...content.rooms['coach-station']!.start },
      stats: { ...newGame(content).stats, 'music-quality': 60, lyrics: 60, money: 20, followers: 160 },
      inventory: { carried: ['guitar', 'map', 'found-phone', 'pike-contract'], pickedUp: [] },
    });
    // Arriving is what puts him at the station for the day.
    const atStation = play(arriving, [{ type: 'begin' }]).state;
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
    const { state } = play(rehearsing, [{ type: 'begin' }, { type: 'answer', option: 0 }]);
    // Paid Mr P. Ano back-room rehearsal (-15 Punds, +8 bar shift): 3+ band (+28) + fresh song (+8 mq, +5 lyrics) + shop gear (+4 mq) = +40 mq, +5 lyrics
    expect(state.stats['music-quality']).toBe(60 + 28 + 8 + 4);
    expect(state.stats.lyrics).toBe(60 + 5);
    expect(state.stats.money).toBe(20 - 15 + 8);
    expect(state.known).toContain('mem-rehearsal');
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
    const whistled = having(content.rooms['high-street']!.onStart, { stat: 'street-buzz', atLeast: 12 });
    expect(streetRes.events.flatMap((e) => (e.type === 'said' ? [e.line] : []))).toEqual(linesOf(whistled));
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
        // Bark's cheese run comes first (day 2 on).
        'bark-run-coop': true,
        'sm-advice': true,
      },
      stats: { ...newGame(content).stats, 'online-presence': 160, 'music-quality': 60, lyrics: 60, looks: 40, followers: 100 },
      stamps: { ...newGame(content).stamps, flags: { 'fan-moment': { step: 0, day: 0 }, 'sm-advice': { step: 20, day: 2 } } },
    });
    const selfieRes = play(onlineStar, [{ type: 'begin' }]);
    const aisleSelfie = having(content.rooms['co-op']!.onStart, { stat: 'online-presence', atLeast: 70 });
    expect(selfieRes.events.flatMap((e) => (e.type === 'said' ? [e.line] : []))).toEqual(linesOf(aisleSelfie));
    expect(statValue(content, selfieRes.state, 'followers')).toBe(105);
  });
});

// Alex, 2026-12-26: the Colonel turns up in different places, enticing Paws.
describe('The Colonel turns up around town with a different temptation in each place', () => {
  const spots = ['opening', 'high-street', 'music-shop', 'coach-station'] as const;
  const said = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'said' ? [e.line] : []));
  const isThere = (state: GameState, room: string) => {
    const hotspot = content.rooms[room]!.hotspots.find((h) => h.id === 'colonel')!;
    return isPresent(content, { ...state, room }, hotspot);
  };
  /** Walks into the room (as arriving there does), the everyday scenes of the room out of the way. */
  const enter = (state: GameState, room: string) =>
    play({ ...state, room, at: { ...content.rooms[room]!.start } }, [{ type: 'begin' }]);
  const base = (followers = 160) =>
    act2Base({
      flags: { ...act2Base().flags, arrived: true, 'dog-left': true, 'string-sold-out': true, 'bark-run-shop': true },
      stats: { ...act2Base().stats, followers },
    });

  it('keeps away until Paws has a following', () => {
    for (const room of spots.slice(0, 3)) {
      const { state } = enter(base(100), room);
      expect(state.flags['colonel-seen']).toBeUndefined();
      expect(isThere(state, room)).toBe(false);
    }
  });

  it('is in one place a day, and tempts Paws in another the next', () => {
    const introFirst = new Set(
      spots.map((room) => linesOf(having(content.rooms[room]!.onStart, { set: 'colonel-seen', to: true }))[0]!),
    );
    let state = base();
    const lures = new Set<string>();
    for (const [i, room] of spots.slice(0, 3).entries()) {
      state = { ...state, day: 2 + i };
      const { state: after, events } = enter(state, room);
      expect(said(events).some((l) => introFirst.has(l))).toBe(i === 0);
      expect(after.flags[`pike-lured-${room}`]).toBe(true);
      const offer = events.find((e) => e.type === 'said' && e.by === 'colonel' && !introFirst.has(e.line));
      lures.add(offer?.type === 'said' ? offer.line : '');
      for (const other of spots) expect(isThere(after, other), `${room} -> ${other}`).toBe(other === room);
      // Elsewhere the same day, he does not turn up again.
      const next = spots[(i + 1) % 3]!;
      expect(enter(after, next).state.flags['pike-at']).toBe(room);
      state = after;
    }
    expect(lures.size).toBe(3);
    expect(lures.has('')).toBe(false);
    // Every trick played, he waits at the coach station.
    state = { ...state, day: 5 };
    for (const room of spots) expect(isThere(enter(state, room).state, room)).toBe(room === 'coach-station');
  });

  it.each([false, true])('keeps to the coach station for the day once he is met there (met before: %s)', (metBefore) => {
    const start = base();
    const state = metBefore ? { ...start, flags: { ...start.flags, 'colonel-seen': true } } : start;
    const met = enter(state, 'coach-station').state;
    expect(isThere(met, 'coach-station')).toBe(true);
    for (const room of spots.slice(0, 3)) {
      const { state: after, events } = enter(met, room);
      expect(events.some((e) => e.type === 'said' && e.by === 'colonel'), room).toBe(false);
      expect(isThere(after, room), room).toBe(false);
    }
    expect(isThere(enter(met, 'coach-station').state, 'coach-station')).toBe(true);
  });

  it.each(spots)('does not introduce himself at %s once he has pitched', (room) => {
    const introFirst = linesOf(having(content.rooms[room]!.onStart, { set: 'colonel-seen', to: true }))[0]!;
    const state = base();
    const { events } = enter({ ...state, flags: { ...state.flags, 'colonel-pitched': true } }, room);
    expect(said(events)).not.toContain(introFirst);
  });

  it('has Paws at his side for the High Street temptation, whichever way he came in', () => {
    const colonel = content.rooms['high-street']!.hotspots.find((h) => h.id === 'colonel')!;
    for (const x of [8.3, 5.5, -0.87]) {
      for (const seen of [false, true]) {
        const state = base();
        const flags = seen ? { ...state.flags, 'colonel-seen': true } : state.flags;
        const after = play({ ...state, flags, room: 'high-street', at: { x, y: -1.25 } }, [{ type: 'begin' }]).state;
        expect(after.flags['pike-lured-high-street']).toBe(true);
        expect(after.at.x).toBeCloseTo(colonel.walkTo.x);
        expect(after.at.y).toBeCloseTo(colonel.walkTo.y);
      }
    }
  });

  it.each(['sold-out', 'turned-down-colonel'])('says nothing anywhere after %s', (flag) => {
    for (const room of spots) {
      for (const seen of [false, true]) {
        const state = base();
        const flags = { ...state.flags, [flag]: true, ...(seen ? { 'colonel-seen': true } : {}) };
        const { events, state: after } = enter({ ...state, flags }, room);
        expect(events.some((e) => e.type === 'said' && e.by === 'colonel'), room).toBe(false);
        expect(isThere(after, room), room).toBe(false);
      }
    }
  });

  it.each(spots)('pitches the contract and takes it signed at %s', (room) => {
    const met = enter(base(), room).state;
    const pitched = play(met, [{ type: 'activate', hotspot: 'colonel' }]).state;
    expect(pitched.flags['colonel-pitched']).toBe(true);
    expect(pitched.known).toContain('mem-colonel-pitch');
    expect(pitched.inventory.carried).toContain('pike-contract');
    const signed = play(pitched, [
      { type: 'select', item: 'pike-contract' },
      { type: 'activate', hotspot: 'colonel' },
    ]).state;
    expect(signed.flags['sold-out']).toBe(true);
    expect(signed.inventory.carried).not.toContain('pike-contract');
    expect(signed.stats.money).toBe((pitched.stats.money ?? 0) + 240);
    for (const other of spots) expect(isThere(signed, other)).toBe(false);
    // Signed beforehand, talking to him hands it over.
    const talked = play({ ...pitched, flags: { ...pitched.flags, 'contract-signed': true } }, [
      { type: 'activate', hotspot: 'colonel' },
    ]).state;
    expect(talked.flags['sold-out']).toBe(true);
    expect(talked.inventory.carried).not.toContain('pike-contract');
  });

  it('plays a fan scene that is due at the coach station, and is there for the day all the same', () => {
    let state = base(250);
    state = { ...state, flags: { ...state.flags, 'colonel-seen': true, 'fan-moment': true }, stamps: { ...state.stamps, flags: { 'fan-moment': { step: 0, day: 0 } } } };
    for (const day of [2, 3, 4]) {
      state = { ...state, day, steps: state.steps + 20 };
      const { state: met, events } = enter(state, 'coach-station');
      expect(events.some((e) => e.type === 'said' && e.by !== undefined && e.by !== 'colonel'), `day ${day}`).toBe(true);
      expect(met.flags['pike-at']).toBe('coach-station');
      expect(isThere(met, 'coach-station')).toBe(true);
      for (const room of spots.slice(0, 3)) expect(isThere(enter(met, room).state, room), `day ${day} ${room}`).toBe(false);
      state = met;
    }
  });

  it.each(spots.slice(0, 3))('is not at the coach station on a day %s has him', (room) => {
    const met = enter(base(), room).state;
    const { state: after, events } = enter(met, 'coach-station');
    expect(isThere(after, 'coach-station')).toBe(false);
    expect(events.some((e) => e.type === 'said' && e.by === 'colonel')).toBe(false);
    expect(after.flags['pike-at']).toBe(room);
    expect(isThere(after, room)).toBe(true);
  });

  it.each(spots)('leaves %s the moment the contract is torn up', (room) => {
    const met = enter(base(), room).state;
    expect(isThere(met, room)).toBe(true);
    const torn = { ...met, flags: { ...met.flags, 'turned-down-colonel': true } };
    for (const other of spots) expect(isThere(torn, other), other).toBe(false);
  });
});
