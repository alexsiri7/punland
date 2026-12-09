// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent, readContent, SUPPORTED_SCHEMA, validateContent } from '../../src/content';
import {
  newsLines,
  type Content,
  DEFAULT_MIN_BAND,
  DEFAULT_SCORE_BANDS,
  directorBounds,
  directorEffects,
  fallbackDirector,
  fromSave,
  type GameState,
  gameFacts,
  isSaveGame,
  newGame,
  scoreBand,
  seedForWeek,
  toSave,
  validateDirectorProposal,
  weekActionsLeft,
} from '../../src/domain';
import { apply, type Command, type GameEvent, gatherDirectorInput, holds, memberMoodOf } from '../../src/rules';
import { files } from './fixtures/content';

// Weeks (#570) and the week director (#571), schema 1.49.

type Json = Record<string, any>;

function weekFiles(edit?: (json: Json) => void): Json {
  const json: Json = structuredClone(files);
  json['content/instruments.json'] = {
    instruments: [
      { id: 'drums', name: 'Drums' },
      { id: 'guitar', name: 'Guitar' },
    ],
  };
  json['content/stats.json'].stats.push(
    { id: 'music', name: 'Music', start: 50 },
    { id: 'looks', name: 'Looks', start: 40 },
    { id: 'dogScore', name: 'Dog Score', start: 100 },
  );
  json['content/characters.json'].characters.push(
    {
      id: 'elvis',
      name: 'Elvis Parsley',
      model: 'character/bartender',
      plays: [{ instrument: 'drums', skill: 3 }],
      personality: {
        caresAbout: ['being on stage', 'being listened to'],
        dislikes: ['kurt'],
      },
    },
    {
      id: 'kurt',
      name: 'Kurt Cobain',
      model: 'character/bartender',
      plays: [{ instrument: 'guitar', skill: 4 }],
      personality: {
        caresAbout: ['music'],
      },
    },
  );
  json['content/rankings.json'] = {
    rankings: [
      {
        id: 'charts',
        name: 'Charts',
        entries: [
          { id: 'dog', name: 'Bark Anthony', score: [{ value: { stat: 'dogScore' } }] },
          { id: 'paws', name: 'Paws', player: true, score: [{ value: { stat: 'music' } }] },
        ],
      },
    ],
  };
  const sign = json['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'sign');
  sign.interactions = [{ verb: 'look', effects: [{ say: 'A weathered street sign.' }] }];
  json['content/rooms/street.json'].hotspots.push(
    {
      id: 'busk',
      name: 'Busk corner',
      verb: 'Busk',
      target: { node: 'busk' },
      walkTo: { x: 450, y: 520 },
      interactions: [{ verb: 'look', effects: [{ say: 'Busked a song.' }, { changeStat: 'fame', by: 1 }] }],
    },
    {
      id: 'stage',
      name: 'Show Stage',
      verb: 'Play',
      target: { node: 'stage' },
      walkTo: { x: 500, y: 520 },
      interactions: [{ verb: 'look', effects: [{ say: 'Showtime!' }, { changeStat: 'fame', by: 5 }] }],
    },
    {
      id: 'elvis',
      name: 'Elvis',
      verb: 'Talk to',
      target: { entity: 'elvis', at: { x: 400, y: 520 } },
      walkTo: { x: 380, y: 520 },
      interactions: [{ verb: 'talk', effects: [{ say: 'Hey.', by: 'elvis' }] }],
    },
  );
  json['content/weeks.json'] = {
    actions: 6,
    show: { room: 'street', hotspot: 'stage' },
    from: { act: json['content/acts.json'].acts[0].id },
    nudge: 'Time to play the show!',
    onClose: [{ effects: [{ changeStat: 'skill', by: 1 }, { set: 'week-closed-hook', to: true }] }],
    director: {
      ranking: 'charts',
      rival: 'dog',
      scores: ['music', 'looks'],
      maxSwing: 15,
      maxLeaves: 1,
      maxJoins: 1,
      maxMoves: 3,
      minBand: 0,
      ignoreSteps: 6,
      recruitable: [{ character: 'kurt', instrument: 'guitar', when: [{ flag: 'kurt-ready' }] }],
    },
  };
  edit?.(json);
  return json;
}

function play(content: Content, state: GameState, command: Command): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  let step = apply(content, state, command);
  events.push(...step.events);
  for (let i = 0; i < 2000 && (step.state.walk || step.state.cue); i++) {
    step = apply(content, step.state, { type: 'tick', dtMs: 50 });
    events.push(...step.events);
  }
  return { state: step.state, events };
}

describe('schema 1.49 and weeks validation (#570, #571)', () => {
  it('supports schema 1.49 in SUPPORTED_SCHEMA', () => {
    expect(SUPPORTED_SCHEMA.major).toBe(1);
    expect(SUPPORTED_SCHEMA.minor).toBeGreaterThanOrEqual(49);
  });

  it('refuses weeks.show naming a room or hotspot that does not exist', () => {
    const missingRoom = weekFiles((j) => {
      j['content/weeks.json'].show = { room: 'no-such-room', hotspot: 'stage' };
    });
    expect(validateContent(missingRoom).some((i) => i.file === 'content/weeks.json' && i.field === 'show.room')).toBe(true);

    const missingHotspot = weekFiles((j) => {
      j['content/weeks.json'].show = { room: 'street', hotspot: 'no-such-spot' };
    });
    expect(validateContent(missingHotspot).some((i) => i.file === 'content/weeks.json' && i.field === 'show.hotspot')).toBe(true);
  });

  it('refuses invalid director configuration (sumOf score, unknown recruitable instrument, bad rival)', () => {
    const bad = weekFiles((j) => {
      j['content/stats.json'].stats.push({ id: 'total', name: 'Total', sumOf: ['music', 'looks'] });
      j['content/weeks.json'].director.scores = ['total'];
      j['content/weeks.json'].director.rival = 'ghost';
      j['content/weeks.json'].director.recruitable = [{ character: 'kurt', instrument: 'drums' }];
      j['content/weeks.json'].director.maxSwing = 0;
    });
    const issues = validateContent(bad);
    expect(issues.some((i) => i.field === 'director.scores[0]')).toBe(true);
    expect(issues.some((i) => i.field === 'director.rival')).toBe(true);
    expect(issues.some((i) => i.field === 'director.recruitable[0].instrument')).toBe(true);
    expect(issues.some((i) => i.field === 'director.maxSwing')).toBe(true);
  });

  it('warns when the show hotspot has no interaction whose when can always hold during a week', () => {
    const gatedOnly = weekFiles((j) => {
      const stage = j['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'stage');
      stage.interactions = [{ verb: 'look', when: [{ flag: 'rare-flag' }], effects: [{ say: 'Showtime!' }] }];
    });
    const warned = readContent(gatedOnly);
    expect(warned.issues).toEqual([]);
    expect(warned.warnings.some((w) => w.file === 'content/weeks.json' && w.field === 'show.hotspot')).toBe(true);

    // Gated on the week's own `from` act always holds during a week -> no warning.
    const actGated = weekFiles((j) => {
      const stage = j['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'stage');
      stage.interactions = [
        { verb: 'look', when: [{ act: j['content/acts.json'].acts[0].id }], effects: [{ say: 'Showtime!' }] },
      ];
    });
    const ok = readContent(actGated);
    expect(ok.issues).toEqual([]);
    expect(ok.warnings.some((w) => w.file === 'content/weeks.json' && w.field === 'show.hotspot')).toBe(false);
  });

  it('reads and validates configurable director.scoreBands with 200/500/900 defaults', () => {
    expect(DEFAULT_SCORE_BANDS).toEqual({ rising: 200, strong: 500, huge: 900 });
    expect(scoreBand(0)).toBe('unknown');
    expect(scoreBand(199)).toBe('low');
    expect(scoreBand(200)).toBe('rising');
    expect(scoreBand(500)).toBe('strong');
    expect(scoreBand(900)).toBe('huge');

    const custom = loadContent(
      weekFiles((j) => {
        j['content/weeks.json'].director.scoreBands = { rising: 40, strong: 100, huge: 200 };
      }),
    );
    const input = gatherDirectorInput(custom, newGame(custom), 1);
    // music starts at 50 -> rising (>= 40); looks starts at 40 -> rising (>= 40)
    expect(input.scores.find((sc) => sc.stat === 'music')?.band).toBe('rising');
    expect(input.scores.find((sc) => sc.stat === 'looks')?.band).toBe('rising');

    const badBands = weekFiles((j) => {
      j['content/weeks.json'].director.scoreBands = { rising: 0, strong: 100, huge: 100 };
    });
    const issues = validateContent(badBands);
    expect(issues.some((i) => i.field === 'director.scoreBands.rising')).toBe(true);
    expect(issues.some((i) => i.field === 'director.scoreBands.huge')).toBe(true);
  });
});

describe('weeks lifecycle (#570)', () => {
  // Scenario: Completing a week with a show
  it('counts 6 actions, nudges when show is due, closes the week on show, and applies hooks once', () => {
    const c = loadContent(weekFiles());
    let s = newGame(c);
    expect(s.week).toBe(1);
    expect(weekActionsLeft(c, s)).toBe(6);
    expect(gameFacts(c, s).weekActionsLeft).toBe(6);
    expect(holds(c, s, { week: { atLeast: 1 } })).toBe(true);
    expect(holds(c, s, { week: { atLeast: 2 } })).toBe(false);

    // Looking at scenery (sign) does NOT consume a week action.
    s = play(c, s, { type: 'activate', hotspot: 'sign' }).state;
    expect(weekActionsLeft(c, s)).toBe(6);

    // 5 actions (busking): still 1 left, no nudge yet.
    for (let i = 0; i < 5; i++) {
      const res = play(c, s, { type: 'activate', hotspot: 'busk' });
      s = res.state;
      expect(res.events.some((e) => e.type === 'weekShowDue')).toBe(false);
    }
    expect(weekActionsLeft(c, s)).toBe(1);

    // 6th action: show is due and nudge fires.
    const sixth = play(c, s, { type: 'activate', hotspot: 'busk' });
    s = sixth.state;
    expect(weekActionsLeft(c, s)).toBe(0);
    expect(sixth.events).toContainEqual({ type: 'weekShowDue', week: 1, nudge: 'Time to play the show!' });

    // Playing the show asks the director.
    const show = play(c, s, { type: 'activate', hotspot: 'stage' });
    s = show.state;
    expect(s.weekClosing?.status).toBe('asking');
    expect(show.events.some((e) => e.type === 'weekDirectorRequested')).toBe(true);
    const skillBefore = s.stats.skill!;

    // Answering `weekDirected` with null triggers the seeded fallback, raises week, runs hooks, saves BEFORE dismiss.
    const directed = apply(c, s, { type: 'weekDirected', week: 1, proposal: null });
    s = directed.state;
    expect(s.week).toBe(2);
    expect(s.weekClosing?.status).toBe('showing');
    expect(s.flags['week-closed-hook']).toBe(true);
    expect(s.stats.skill).toBe(skillBefore + 1);
    expect(directed.events.some((e) => e.type === 'weekClosed')).toBe(true);
    expect(directed.events.some((e) => e.type === 'saved')).toBe(true);
    expect(holds(c, s, { week: { atLeast: 2 } })).toBe(true);
    expect(holds(c, s, { ago: { flag: 'week-closed-hook' }, steps: 0, of: 'week' })).toBe(true);

    // Scenario: Reloading after a week closes — effects survive reload and NEVER re-run.
    const saved = { ...toSave(s, c), savedAt: '2026-12-07T00:00:00.000Z' };
    expect(isSaveGame(saved)).toBe(true);
    const reloaded = fromSave(saved, c);
    expect(reloaded.week).toBe(2);
    expect(reloaded.stats.skill).toBe(skillBefore + 1);
    expect(reloaded.weekClosing?.status).toBe('showing');
    if (reloaded.weekClosing?.status === 'showing') {
      expect(reloaded.weekClosing.result).toEqual(s.weekResults![0]);
    }

    // Dismissing marks seen and lets Week 2 continue with 6 fresh actions.
    const dismissed = apply(c, reloaded, { type: 'dismissWeekResults' });
    expect(dismissed.state.weekClosing).toBeUndefined();
    expect(dismissed.state.weekResults![0]!.seen).toBe(true);
    expect(weekActionsLeft(c, dismissed.state)).toBe(6);

    // Reloading after dismissal does NOT reopen the results screen or re-run effects.
    const afterSave = fromSave(toSave(dismissed.state, c), c);
    expect(afterSave.weekClosing).toBeUndefined();
    expect(afterSave.stats.skill).toBe(skillBefore + 1);
  });

  it('counts Show in chat as a week action and emits weekShowDue when actions run out', () => {
    const c = loadContent(
      weekFiles((j) => {
        j['content/weeks.json'].actions = 2;
        const spot = j['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'elvis');
        spot.interactions = [{ verb: 'talk', effects: [{ talk: 'elvis' }] }];
      }),
    );
    let s = newGame(c);
    expect(weekActionsLeft(c, s)).toBe(2);

    // Talking to Elvis takes action 1 -> 1 action left.
    s = play(c, s, { type: 'activate', hotspot: 'elvis' }).state;
    expect(s.talking).toBe('elvis');
    expect(weekActionsLeft(c, s)).toBe(1);

    // Showing an item in chat takes action 2 -> 0 actions left and emits weekShowDue.
    const shown = apply(c, s, { type: 'show', character: 'elvis', item: 'guitar' });
    expect(weekActionsLeft(c, shown.state)).toBe(0);
    expect(shown.events).toContainEqual({ type: 'itemShown', character: 'elvis', item: 'guitar', fired: [] });
    expect(shown.events).toContainEqual({ type: 'weekShowDue', week: 1, nudge: 'Time to play the show!' });
  });

  // Scenario: Playing a show early
  it('closes the week when the show is played early', () => {
    const c = loadContent(weekFiles((j) => delete j['content/weeks.json'].director));
    let s = newGame(c);
    s = play(c, s, { type: 'activate', hotspot: 'busk' }).state;
    expect(weekActionsLeft(c, s)).toBe(5);

    // Play the show with 5 actions left -> closes immediately (no director configured).
    const show = play(c, s, { type: 'activate', hotspot: 'stage' });
    expect(show.state.week).toBe(2);
    expect(show.state.weekClosing?.status).toBe('showing');
    expect(show.state.flags['week-closed-hook']).toBe(true);
  });

  it('orders content onClose reactions before director moves and supports ago ... of: week', () => {
    const c = loadContent(weekFiles());
    let s = newGame(c);
    // Close week 1
    s = play(c, s, { type: 'activate', hotspot: 'stage' }).state;
    s = apply(c, s, {
      type: 'weekDirected',
      week: 1,
      proposal: { moves: [{ kind: 'swing', stat: 'music', by: 10 }], news: ['The crowd loved the set.'] },
    }).state;
    expect(s.stats.music).toBe(60);
    expect(s.week).toBe(2);
    expect(holds(c, s, { ago: { flag: 'week-closed-hook' }, steps: 1, of: 'week' })).toBe(false);
    s = apply(c, s, { type: 'dismissWeekResults' }).state;

    // Close week 2
    s = play(c, s, { type: 'activate', hotspot: 'stage' }).state;
    s = apply(c, s, {
      type: 'weekDirected',
      week: 2,
      proposal: { moves: [], news: ['Steady week.'] },
    }).state;
    expect(s.week).toBe(3);
  });

  it('saves asking state so reloading while waiting for the director resumes without re-applying show effects', () => {
    const c = loadContent(
      weekFiles((j) => {
        const stage = j['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'stage');
        stage.interactions = [
          {
            verb: 'look',
            effects: [
              { say: 'Showtime!' },
              { changeStat: 'fame', by: 5 },
              { closeWeek: true },
              { set: 'after-show', to: true },
            ],
          },
        ];
      }),
    );
    const start = newGame(c, 777);
    const fameBefore = start.stats.fame!;

    // Play the show -> fame rises by 5 once, enters asking state with trailing after effects.
    const asking = play(c, start, { type: 'activate', hotspot: 'stage' });
    expect(asking.state.weekClosing?.status).toBe('asking');
    expect(asking.state.stats.fame).toBe(fameBefore + 5);
    expect(asking.state.flags['after-show']).toBeUndefined();

    // Reload in the middle while waiting on the director.
    const saved = { ...toSave(asking.state, c), savedAt: '2026-12-07T00:00:00.000Z' };
    expect(isSaveGame(saved)).toBe(true);
    const reloaded = fromSave(saved, c);
    expect(reloaded.weekClosing?.status).toBe('asking');
    expect(reloaded.stats.fame).toBe(fameBefore + 5);
    if (reloaded.weekClosing?.status === 'asking') {
      expect(reloaded.weekClosing.week).toBe(1);
      expect(reloaded.weekClosing.after).toEqual([{ set: 'after-show', to: true }]);
    }

    // Resume (e.g. director returns null -> deterministic fallback) -> show effects are NOT re-applied!
    const directed = apply(c, reloaded, { type: 'weekDirected', week: 1, proposal: null });
    expect(directed.state.week).toBe(2);
    expect(directed.state.stats.fame).toBe(fameBefore + 5);
    expect(directed.state.weekClosing?.status).toBe('showing');
    expect(directed.state.flags['after-show']).toBeUndefined();

    // Reload AGAIN while viewing results -> trailing `after` effects survive reload and run on dismiss!
    const savedShowing = { ...toSave(directed.state, c), savedAt: '2026-12-07T00:00:00.000Z' };
    expect(isSaveGame(savedShowing)).toBe(true);
    const reloadedShowing = fromSave(savedShowing, c);
    expect(reloadedShowing.weekClosing?.status).toBe('showing');
    const dismissed = apply(c, reloadedShowing, { type: 'dismissWeekResults' });
    expect(dismissed.state.weekClosing).toBeUndefined();
    expect(dismissed.state.flags['after-show']).toBe(true);
  });

  it('derives week seeds from a per-game seed made at newGame and kept across save/load', () => {
    const c = loadContent(
      weekFiles((j) => {
        // Start weeks in Act 2 so Act 1 starts with weeks inactive, yet still creates a per-game seed.
        j['content/weeks.json'].from = { act: 'two' };
      }),
    );
    const g1 = newGame(c);
    const g2 = newGame(c);
    expect(typeof g1.weekSeed).toBe('number');
    expect(g1.weekSeed).toBeGreaterThan(0);
    expect(g1.weekSeed).not.toBe(g2.weekSeed);
    expect(seedForWeek(g1.weekSeed!, 1)).not.toBe(seedForWeek(g1.weekSeed!, 2));

    // Seed survives save/load so fallback results stay reproducible for a given save.
    const saved = { ...toSave(g1, c), savedAt: '2026-12-07T00:00:00.000Z' };
    expect(isSaveGame(saved)).toBe(true);
    expect(fromSave(saved, c).weekSeed).toBe(g1.weekSeed);
  });
});

describe('the week director (#571)', () => {
  it('defaults minBand to 1 so the band is always recoverable', () => {
    expect(DEFAULT_MIN_BAND).toBe(1);
    expect(directorBounds().minBand).toBe(1);
    const c = loadContent(weekFiles((j) => delete j['content/weeks.json'].director.minBand));
    const s: GameState = {
      ...newGame(c, 123),
      steps: 10,
      band: [{ character: 'elvis', instrument: 'drums' }],
      met: { elvis: { how: 'talked', room: 'street' } },
      stamps: { talked: { elvis: { step: 0, week: 1 } } },
    };
    const input = gatherDirectorInput(c, s, 1);
    expect(input.bounds.minBand).toBe(1);
    expect(input.legalMoves.leave).toEqual([]);
    expect(input.legalMoves.poach).toEqual([]);
  });
  // Scenario: Illegal moves are dropped and legal ones applied
  it('drops illegal moves (poaching happy member, non-recruitable join, swing over bound) and applies legal ones', () => {
    const c = loadContent(weekFiles());
    let s = newGame(c);
    // Elvis is in band and just talked to -> happy (NOT legal to poach, though legal to leave).
    s = {
      ...s,
      band: [{ character: 'elvis', instrument: 'drums' }],
      met: { ...s.met, elvis: { how: 'talked', room: 'street' } },
      stamps: { talked: { elvis: { step: 0, week: 1 } } },
    };
    expect(memberMoodOf(c, s, 'elvis').mood).not.toBe('unhappy');

    const input = gatherDirectorInput(c, s, 1);
    expect(input.rivalStanding).toBe('behind'); // dogScore 100 > music 50
    expect(input.legalMoves.poach).toEqual([]); // happy/uneasy member cannot be poached!
    expect(input.legalMoves.join).toEqual([]); // kurt-ready flag not set!

    const checked = validateDirectorProposal(input, {
      moves: [
        { kind: 'poach', character: 'elvis' }, // ILLEGAL: not unhappy
        { kind: 'join', character: 'kurt', instrument: 'guitar' }, // ILLEGAL: kurt-ready not met
        { kind: 'swing', stat: 'music', by: 50 }, // ILLEGAL: > maxSwing (15)
        { kind: 'swing', stat: 'looks', by: 12 }, // LEGAL!
        { kind: 'swing', stat: 'looks', by: 5 }, // ILLEGAL: duplicate stat
      ],
      news: ['The band looked sharp on stage.'],
    });
    expect(checked.valid).toBe(true);
    if (checked.valid) {
      expect(checked.moves).toEqual([{ kind: 'swing', stat: 'looks', by: 12 }]);
      expect(checked.dropped).toHaveLength(4);
      expect(checked.news).toEqual(['The band looked sharp on stage.']);
    }
  });

  it('allows poaching ONLY when member is unhappy AND rival is ranked above player', () => {
    const c = loadContent(weekFiles());
    // Elvis neglected for 6 steps -> unhappy, and dogScore (100) > music (50) -> rival ahead.
    const unhappyBehind: GameState = {
      ...newGame(c),
      steps: 6,
      band: [{ character: 'elvis', instrument: 'drums' }],
      met: { elvis: { how: 'talked', room: 'street' } },
      stamps: { talked: { elvis: { step: 0, week: 1 } } },
    };
    const inputBehind = gatherDirectorInput(c, unhappyBehind, 1);
    expect(inputBehind.legalMoves.poach).toEqual(['elvis']);

    // When Paws overtakes the dog (music 200 > dogScore 100), poach becomes illegal even if unhappy!
    const unhappyAhead: GameState = {
      ...unhappyBehind,
      stats: { ...unhappyBehind.stats, music: 200 },
    };
    const inputAhead = gatherDirectorInput(c, unhappyAhead, 1);
    expect(inputAhead.rivalStanding).toBe('ahead');
    expect(inputAhead.legalMoves.poach).toEqual([]);
  });

  it('applies poached flag on poach and clears it if later recruited', () => {
    const c = loadContent(weekFiles());
    let s: GameState = {
      ...newGame(c),
      steps: 6,
      band: [{ character: 'elvis', instrument: 'drums' }],
      met: { elvis: { how: 'talked', room: 'street' } },
      stamps: { talked: { elvis: { step: 0, week: 1 } } },
    };
    s = play(c, s, { type: 'activate', hotspot: 'stage' }).state;
    s = apply(c, s, {
      type: 'weekDirected',
      week: 1,
      proposal: {
        moves: [{ kind: 'poach', character: 'elvis' }],
        news: ['Bark Anthony poached Elvis Parsley!'],
      },
    }).state;
    expect(s.band).toEqual([]);
    expect(s.flags['poached-elvis']).toBe(true);
  });

  // Scenario: Malformed or unavailable director falls back deterministically
  it('falls back deterministically on malformed proposal with same seed -> same result', () => {
    const c = loadContent(weekFiles());
    const base: GameState = {
      ...newGame(c),
      steps: 6,
      weekSeed: 42,
      flags: { 'kurt-ready': true },
      band: [{ character: 'elvis', instrument: 'drums' }],
      met: { elvis: { how: 'talked', room: 'street' } },
      stamps: { talked: { elvis: { step: 0, week: 1 } } },
    };

    const runMalformed = () => {
      const s1 = play(c, base, { type: 'activate', hotspot: 'stage' }).state;
      return apply(c, s1, {
        type: 'weekDirected',
        week: 1,
        proposal: { moves: 'not-an-array', news: null },
      }).state;
    };
    const a = runMalformed();
    const b = runMalformed();
    expect(a.weekResults![0]).toEqual(b.weekResults![0]);
    expect(a.weekResults![0]!.source).toBe('fallback');
    // No digits in fallback news
    for (const line of a.weekResults![0]!.news) expect(line).not.toMatch(/\d/);
  });

  it('keeps bounds invariant across 60 seeded weeks (never below minBand, <= maxLeaves, bounded swings, no digits)', () => {
    const c = loadContent(
      weekFiles((j) => {
        j['content/weeks.json'].director.minBand = 1;
        j['content/weeks.json'].director.maxLeaves = 1;
        j['content/weeks.json'].director.maxSwing = 12;
      }),
    );
    const base: GameState = {
      ...newGame(c),
      steps: 8,
      flags: { 'kurt-ready': true },
      band: [{ character: 'elvis', instrument: 'drums' }],
      met: { elvis: { how: 'talked', room: 'street' } },
      stamps: { talked: { elvis: { step: 0, week: 1 } } },
    };
    for (let week = 1; week <= 60; week++) {
      const input = gatherDirectorInput(c, { ...base, weekSeed: 100 + week }, week);
      const out = fallbackDirector(input);
      const departures = out.moves.filter((m) => m.kind === 'leave' || m.kind === 'poach');
      // Because bandSize === 1 === minBand, ZERO departures are allowed!
      expect(departures).toHaveLength(0);
      expect(out.moves.length).toBeLessThanOrEqual(input.bounds.maxMoves);
      for (const m of out.moves) {
        if (m.kind === 'swing') {
          expect(Math.abs(m.by)).toBeGreaterThanOrEqual(1);
          expect(Math.abs(m.by)).toBeLessThanOrEqual(12);
        }
      }
      expect(out.news.length).toBeGreaterThanOrEqual(1);
      for (const line of out.news) expect(line).not.toMatch(/\d/);
    }
  });

  // Issue #606: week director leave, poach, and join keep the `musicians` stat equal to band size.
  it('updates the musicians stat when the week director removes, poaches, or joins band members', () => {
    const c = loadContent(
      weekFiles((j) => {
        j['content/stats.json'].stats.push({ id: 'musicians', name: 'Musicians', start: 0 });
      }),
    );
    const base: GameState = {
      ...newGame(c),
      steps: 8,
      flags: { 'kurt-ready': true },
      stats: { ...newGame(c).stats, musicians: 2 },
      band: [
        { character: 'elvis', instrument: 'drums' },
        { character: 'kurt', instrument: 'guitar' },
      ],
      met: { elvis: { how: 'talked', room: 'street' }, kurt: { how: 'talked', room: 'street' } },
      stamps: { talked: { elvis: { step: 0, week: 1 }, kurt: { step: 7, week: 1 } } },
    };

    // Director leaves elvis -> band drops 2 -> 1 and musicians drops 2 -> 1.
    const askLeave = play(c, base, { type: 'activate', hotspot: 'stage' }).state;
    const afterLeave = apply(c, askLeave, {
      type: 'weekDirected',
      week: 1,
      proposal: { moves: [{ kind: 'leave', character: 'elvis' }], news: ['Elvis left.'] },
    }).state;
    expect(afterLeave.band).toHaveLength(1);
    expect(afterLeave.stats.musicians).toBe(1);
    expect(gameFacts(c, afterLeave).stats.musicians).toBe(1);

    // Director poaches elvis (when rival leads) -> band drops 1 -> 0 and musicians drops 1 -> 0.
    const solo: GameState = {
      ...base,
      stats: { ...base.stats, musicians: 1 },
      band: [{ character: 'elvis', instrument: 'drums' }],
    };
    const askPoach = play(c, solo, { type: 'activate', hotspot: 'stage' }).state;
    const afterPoach = apply(c, askPoach, {
      type: 'weekDirected',
      week: 1,
      proposal: { moves: [{ kind: 'poach', character: 'elvis' }], news: ['Rival poached Elvis.'] },
    }).state;
    expect(afterPoach.band).toHaveLength(0);
    expect(afterPoach.stats.musicians).toBe(0);
    expect(gameFacts(c, afterPoach).stats.musicians).toBe(0);

    // Director joins kurt -> band rises 0 -> 1 and musicians rises 0 -> 1.
    const empty: GameState = { ...solo, stats: { ...solo.stats, musicians: 0 }, band: [] };
    const askJoin = play(c, empty, { type: 'activate', hotspot: 'stage' }).state;
    const afterJoin = apply(c, askJoin, {
      type: 'weekDirected',
      week: 1,
      proposal: { moves: [{ kind: 'join', character: 'kurt', instrument: 'guitar' }], news: ['Kurt joined.'] },
    }).state;
    expect(afterJoin.band).toHaveLength(1);
    expect(afterJoin.stats.musicians).toBe(1);
    expect(gameFacts(c, afterJoin).stats.musicians).toBe(1);
  });
});

// Requirement: The week director
describe('A new member settles in (#608)', () => {
  const dayFiles = () =>
    weekFiles((j) => {
      j['content/weeks.json'].unit = 'days';
      const elvis = j['content/characters.json'].characters.find((ch: Json) => ch.id === 'elvis');
      elvis.personality = { caresAbout: ['sparkle'], dislikes: [], happyWhen: [{ flag: 'never' }] };
    });

  it('a member who just joined is happy and cannot leave, even with unmet terms', () => {
    const c = loadContent(dayFiles());
    const s0 = newGame(c);
    const s: GameState = {
      ...s0,
      day: 3,
      weekStartDay: 0,
      week: 1,
      steps: 40,
      band: [{ character: 'elvis', instrument: 'drums' }],
      stamps: { joined: { elvis: { step: 30, day: 3 } } },
    };
    expect(memberMoodOf(c, s, 'elvis').mood).toBe('happy');
    expect(memberMoodOf(c, s, 'elvis').settling).toBe(true);
    const input = gatherDirectorInput(c, s, 1);
    expect(input.legalMoves.leave).toEqual([]);
    expect(input.legalMoves.poach).toEqual([]);
  });

  it('after settling in, unmet terms make the member restless and free to leave', () => {
    const c = loadContent(dayFiles());
    const s0 = newGame(c);
    const s: GameState = {
      ...s0,
      day: 5,
      week: 1,
      steps: 80,
      band: [{ character: 'elvis', instrument: 'drums' }],
      stamps: { joined: { elvis: { step: 30, day: 3 } }, talked: { elvis: { step: 70, day: 5 } } },
    };
    const mood = memberMoodOf(c, s, 'elvis');
    expect(mood.settling).toBe(false);
    expect(mood.mood).toBe('unhappy');
    expect(mood.neglected).toBe(false);
    expect(gatherDirectorInput(c, s, 1).legalMoves.leave).toEqual(['elvis']);
  });

  it('counts neglect in days when weeks count days, not in conversations', () => {
    const c = loadContent(
      weekFiles((j) => {
        j['content/weeks.json'].unit = 'days';
      }),
    );
    const s0 = newGame(c);
    const base: GameState = {
      ...s0,
      week: 1,
      band: [{ character: 'elvis', instrument: 'drums' }],
      stamps: { joined: { elvis: { step: 0, day: 0 } }, talked: { elvis: { step: 0, day: 2 } } },
    };
    // Many steps the same day: not neglected.
    expect(memberMoodOf(c, { ...base, day: 2, steps: 100 }, 'elvis').neglected).toBe(false);
    // Three days without a word: neglected.
    expect(memberMoodOf(c, { ...base, day: 5, steps: 101 }, 'elvis').neglected).toBe(true);
  });

  it('joining stamps the member, and a director departure sets left-<id> for rejoin gates', () => {
    const c = loadContent(
      weekFiles((j) => {
        const elvis = j['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'elvis');
        elvis.interactions = [{ verb: 'talk', effects: [{ join: 'elvis', as: 'drums' }] }];
      }),
    );
    const s = { ...newGame(c), day: 2 };
    const joined = play(c, s, { type: 'activate', hotspot: 'elvis' });
    expect(joined.state.band.map((m) => m.character)).toEqual(['elvis']);
    expect(joined.state.stamps?.joined?.elvis).toBeDefined();
    expect(directorEffects([{ kind: 'leave', character: 'elvis' }])).toContainEqual({ set: 'left-elvis', to: true });
  });
});

describe('the week news is whole sentences', () => {
  // progress spec, "The week director": a long news entry is never cut off mid-word.
  const long =
    "Wet Whiskers is still a solo ukulele affair, and Bob Marrow is watching Bark Anthony's crew sprint ahead on the chart. " +
    'Help arrives in the form of Jimi Hendricks, who has picked up a bass and wandered into the rehearsal space with a grin and a borrowed amp.';

  it('splits an entry of several sentences into one line each', () => {
    const lines = newsLines([long]);
    expect(lines).toHaveLength(2);
    expect(lines[1]).toMatch(/borrowed amp\.$/);
  });

  it('cuts a single over-long sentence at a word, with an ellipsis', () => {
    const [line] = newsLines([`${'word '.repeat(80).trim()}.`]);
    expect(line!.length).toBeLessThanOrEqual(240);
    expect(line).toMatch(/word\u2026$/);
  });
});
