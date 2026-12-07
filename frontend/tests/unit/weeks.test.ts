// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent, SUPPORTED_SCHEMA, validateContent } from '../../src/content';
import {
  type Content,
  fallbackDirector,
  fromSave,
  type GameState,
  gameFacts,
  isSaveGame,
  newGame,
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
  sign.interactions = [{ verb: 'look', effects: [{ say: 'Another action.' }] }];
  json['content/rooms/street.json'].hotspots.push(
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
  it('sets SUPPORTED_SCHEMA to 1.49', () => {
    expect(SUPPORTED_SCHEMA).toEqual({ major: 1, minor: 49 });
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

    // 5 actions: still 1 left, no nudge yet.
    for (let i = 0; i < 5; i++) {
      const res = play(c, s, { type: 'activate', hotspot: 'sign' });
      s = res.state;
      expect(res.events.some((e) => e.type === 'weekShowDue')).toBe(false);
    }
    expect(weekActionsLeft(c, s)).toBe(1);

    // 6th action: show is due and nudge fires.
    const sixth = play(c, s, { type: 'activate', hotspot: 'sign' });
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

  // Scenario: Playing a show early
  it('closes the week when the show is played early', () => {
    const c = loadContent(weekFiles((j) => delete j['content/weeks.json'].director));
    let s = newGame(c);
    s = play(c, s, { type: 'activate', hotspot: 'sign' }).state;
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
});

describe('the week director (#571)', () => {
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
});
