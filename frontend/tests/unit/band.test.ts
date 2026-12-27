import { describe, expect, it } from 'vitest';
import { startState } from '../../src/app/draft';
import { bandPage, PAGE_FACES, playGame, sceneView } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { stageBand } from '../../src/app/stage';
import { loadContent, validateContent } from '../../src/content';
import { type Content, fromSave, gameFacts, type GameState, isSaveGame, type ModelId, newGame, toSave } from '../../src/domain';
import { createProgress, GOALS_OPEN_KEY } from '../../src/presentation/ui/progress';
import { allHold, apply, type Command, type GameEvent } from '../../src/rules';
import { FakeRenderer } from './fakes/renderer';
import { files } from './fixtures/content';

// The band roster (progress spec, "The band"): who joins, on what, and what they raise while in it.

type Json = Record<string, any>;

/** The fixture game with instruments, and a busker and a bartender who play them. */
function bandFiles(edit?: (json: Json) => void): Json {
  const json: Json = structuredClone(files);
  json['content/instruments.json'] = {
    instruments: [
      { id: 'guitar', name: 'Guitar' },
      { id: 'drums', name: 'Drums' },
    ],
  };
  const characters = json['content/characters.json'].characters;
  characters.find((c: Json) => c.id === 'busker').plays = [
    { instrument: 'guitar', skill: 4, raises: [{ stat: 'fame', by: 3 }] },
    { instrument: 'drums', skill: 1, raises: [{ stat: 'skill', by: 1 }] },
  ];
  characters.find((c: Json) => c.id === 'bartender').plays = [{ instrument: 'drums', skill: 3 }];
  edit?.(json);
  return json;
}

const sign = (json: Json): Json =>
  json['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'sign').interactions[0];

/** The game where looking at the sign runs `effects`. */
const onSign = (effects: object[]): Content =>
  loadContent(
    bandFiles((json) => {
      sign(json).effects = effects;
    }),
  );

/** Looks at the sign, walking there first. */
function lookAtSign(content: Content, state: GameState): { state: GameState; events: GameEvent[] } {
  const events: GameEvent[] = [];
  const run = (command: Command) => {
    const step = apply(content, state, command);
    state = step.state;
    events.push(...step.events);
  };
  run({ type: 'activate', hotspot: 'sign' });
  while (state.walk !== null) run({ type: 'tick', dtMs: 50 });
  return { state, events };
}

describe('the band', () => {
  // Requirement: The band. Scenario: A musician joins
  it('a musician joins on an instrument they play, and what it raises is added to the stats', () => {
    const c = onSign([{ join: 'busker', as: 'guitar' }]);
    const { state, events } = lookAtSign(c, newGame(c));
    expect(state.band).toEqual([{ character: 'busker', instrument: 'guitar' }]);
    expect(state.stats).toEqual({ fame: 3, skill: 1 });
    expect(events).toContainEqual({ type: 'statChanged', stat: 'fame', value: 3 });
    expect(events).toContainEqual({ type: 'joinedBand', character: 'busker', instrument: 'guitar' });
  });

  // Requirement: A name is a fact. The band shows its members by name, so a stranger who joins is named.
  it('a stranger who joins the band is named', () => {
    const c = loadContent(
      bandFiles((json) => {
        sign(json).effects = [{ join: 'busker', as: 'guitar' }];
        json['content/characters.json'].characters.find((ch: Json) => ch.id === 'busker').stranger = 'Man with a hat';
      }),
    );
    expect(allHold(c, newGame(c), [{ named: 'busker' } as never])).toBe(false);
    const { state, events } = lookAtSign(c, newGame(c));
    expect(state.named).toEqual(['busker']);
    expect(events).toContainEqual({ type: 'named', character: 'busker' });
  });

  it('a member who joins again on another instrument changes to it, what the first raised taken back', () => {
    const c = onSign([{ join: 'busker', as: 'guitar' }, { join: 'bartender', as: 'drums' }, { join: 'busker', as: 'drums' }]);
    const { state } = lookAtSign(c, newGame(c));
    expect(state.band).toEqual([
      { character: 'busker', instrument: 'drums' },
      { character: 'bartender', instrument: 'drums' },
    ]);
    expect(state.stats).toEqual({ fame: 0, skill: 2 });
  });

  it('joining on the instrument a member already plays does nothing', () => {
    const c = onSign([{ join: 'busker', as: 'guitar' }]);
    const once = lookAtSign(c, newGame(c)).state;
    const again = lookAtSign(c, once);
    expect(again.state.band).toEqual(once.band);
    expect(again.state.stats).toEqual(once.stats);
    expect(again.events.some((e) => e.type === 'joinedBand' || e.type === 'statChanged')).toBe(false);
  });

  // Requirement: The band. Scenario: A member leaves
  it('a member leaves, and what they raised is taken back; one not in the band leaving does nothing', () => {
    const c = onSign([{ join: 'busker', as: 'guitar' }, { leave: 'busker' }, { leave: 'bartender' }]);
    const { state, events } = lookAtSign(c, newGame(c));
    expect(state.band).toEqual([]);
    expect(state.stats).toEqual({ fame: 0, skill: 1 });
    expect(events.filter((e) => e.type === 'leftBand')).toEqual([{ type: 'leftBand', character: 'busker' }]);
  });

  // Requirement: Band conditions. Scenario: Conditions read the band
  it('inBand, bandHas (at a skill or better) and bandSize read the band', () => {
    const c = onSign([{ join: 'busker', as: 'guitar' }, { join: 'bartender', as: 'drums' }]);
    const empty = newGame(c);
    const band = lookAtSign(c, empty).state;
    const holds = (state: GameState, condition: object) => allHold(c, state, [condition as never]);

    expect(holds(band, { inBand: 'busker' })).toBe(true);
    expect(holds(empty, { inBand: 'busker' })).toBe(false);
    expect(holds(band, { bandHas: 'guitar' })).toBe(true);
    expect(holds(band, { bandHas: 'guitar', skill: 4 })).toBe(true);
    expect(holds(band, { bandHas: 'guitar', skill: 5 })).toBe(false);
    // The busker plays drums too, at 1, but in the band he plays guitar: the bartender's 3 counts.
    expect(holds(band, { bandHas: 'drums', skill: 3 })).toBe(true);
    expect(holds(band, { bandHas: 'drums', skill: 4 })).toBe(false);
    expect(holds(empty, { bandHas: 'drums' })).toBe(false);
    expect(holds(band, { bandSize: { atLeast: 2 } })).toBe(true);
    expect(holds(band, { bandSize: { atLeast: 3 } })).toBe(false);
    expect(holds(band, { bandSize: { atMost: 1 } })).toBe(false);
    expect(holds(empty, { bandSize: { atLeast: 0, atMost: 0 } })).toBe(true);
    expect(holds(empty, { not: { bandSize: { atLeast: 1 } } })).toBe(true);
  });

  // Requirement: The band. Scenario: The band is saved
  it('a save keeps the band, and drops a member the content no longer has playing that instrument', () => {
    const c = onSign([{ join: 'busker', as: 'guitar' }, { join: 'bartender', as: 'drums' }]);
    const { state } = lookAtSign(c, newGame(c));
    const save = JSON.parse(JSON.stringify({ ...toSave(state, c), savedAt: '2026-12-06T00:00:00Z' }));
    expect(isSaveGame(save)).toBe(true);
    expect(save.band).toEqual(state.band);
    expect(fromSave(save, c).band).toEqual(state.band);
    expect(fromSave(save, c).stats).toEqual(state.stats);

    expect(toSave(newGame(c), c)).not.toHaveProperty('band');
    expect(isSaveGame({ ...save, band: [{ character: 'busker' }] })).toBe(false);
    const changed = loadContent(
      bandFiles((json) => {
        delete json['content/characters.json'].characters.find((ch: Json) => ch.id === 'bartender').plays;
      }),
    );
    expect(fromSave(save, changed).band).toEqual([{ character: 'busker', instrument: 'guitar' }]);
  });

  it('tells the backend who is in the band, on what and how well, for its band conditions', () => {
    const c = onSign([{ join: 'busker', as: 'guitar' }]);
    const { state } = lookAtSign(c, newGame(c));
    expect(gameFacts(c, state).band).toEqual([{ character: 'busker', instrument: 'guitar', skill: 4 }]);
  });

  // Requirement: The band. Scenario: A musician joins (the goals panel)
  it('the goals panel lists who is in the band and what each plays, as they join and leave', () => {
    const c = onSign([{ join: 'busker', as: 'guitar' }]);
    const game = new GameSession(c, newGame(c), { save: async () => {} });
    const progress = createProgress(document, game);
    const band = () => [...progress.goals.querySelectorAll('[aria-label="Band"] li')].map((li) => li.textContent);
    expect(band()).toEqual([]);
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
    expect(band()).toEqual(['Band: Busker on Guitar (4/5)']);
  });

  // Issue #606: MUSICIANS stat must always equal band size (no drift on join+changeStat, leave, poach, quit, or reload).
  it('keeps the musicians stat equal to band size across joins, instrument switches, leaves, quits, and drifted saves', () => {
    const withMusicians = (effects: object[], edit?: (json: Json) => void) =>
      loadContent(
        bandFiles((json) => {
          json['content/stats.json'].stats.push({ id: 'musicians', name: 'Musicians', start: 0 });
          sign(json).effects = effects;
          edit?.(json);
        }),
      );

    // Join paired with legacy manual `changeStat: musicians +1` does not double-count.
    const joined = withMusicians([
      { join: 'busker', as: 'guitar' },
      { changeStat: 'musicians', by: 1 },
      { join: 'bartender', as: 'drums' },
      { changeStat: 'musicians', by: 1 },
    ]);
    const step1 = lookAtSign(joined, newGame(joined));
    expect(step1.state.band).toHaveLength(2);
    expect(step1.state.stats.musicians).toBe(2);
    expect(gameFacts(joined, step1.state).stats.musicians).toBe(2);

    // Switching instruments keeps musicians at 2.
    const switched = withMusicians([{ join: 'busker', as: 'drums' }]);
    const step2 = lookAtSign(switched, step1.state);
    expect(step2.state.band).toHaveLength(2);
    expect(step2.state.stats.musicians).toBe(2);

    // Leaving decrements musicians to match band size and emits statChanged.
    const left = withMusicians([{ leave: 'busker' }]);
    const step3 = lookAtSign(left, step2.state);
    expect(step3.state.band).toHaveLength(1);
    expect(step3.state.stats.musicians).toBe(1);
    expect(step3.events).toContainEqual({ type: 'statChanged', stat: 'musicians', value: 1 });

    // Re-recruiting with `{ join } + { changeStat: musicians +1 }` yields 2 (not 3).
    const rejoined = withMusicians([
      { join: 'busker', as: 'guitar' },
      { changeStat: 'musicians', by: 1 },
    ]);
    const step4 = lookAtSign(rejoined, step3.state);
    expect(step4.state.band).toHaveLength(2);
    expect(step4.state.stats.musicians).toBe(2);

    // A member quitting because `stays` stopped holding decrements musicians too.
    const quits = withMusicians(
      [{ changeStat: 'fame', by: -10 }],
      (json) => {
        json['content/characters.json'].characters.find((c: Json) => c.id === 'busker').stays = [
          { stat: 'fame', atLeast: 1 },
        ];
      },
    );
    const afterQuit = lookAtSign(quits, step4.state);
    expect(afterQuit.state.band).toHaveLength(1);
    expect(afterQuit.state.stats.musicians).toBe(1);

    // Loading a previously drifted save reconciles `musicians` with band size.
    const driftedSave = {
      ...toSave(step3.state, joined),
      stats: { ...step3.state.stats, musicians: 8 },
    };
    const resumed = fromSave(driftedSave, joined);
    expect(resumed.band).toHaveLength(1);
    expect(resumed.stats.musicians).toBe(1);

    // Career stats UI shows the derived musicians count as members join and leave.
    const uiGame = new GameSession(
      withMusicians([{ join: 'busker', as: 'guitar' }, { changeStat: 'musicians', by: 1 }]),
      newGame(joined),
      { save: async () => {} },
    );
    const progress = createProgress(document, uiGame);
    const musiciansText = () =>
      [...progress.stats.querySelectorAll('li')].find((li) => li.textContent?.startsWith('Musicians'))?.textContent;
    expect(musiciansText()).toBe('Musicians 0');
    uiGame.dispatch({ type: 'activate', hotspot: 'sign' });
    while (uiGame.state.walk) uiGame.dispatch({ type: 'tick', dtMs: 100 });
    expect(musiciansText()).toBe('Musicians 1');
  });

  // Requirement: Goals seen while folded (a musician joining)
  it('a musician joining opens the folded goals panel for a moment', () => {
    localStorage.setItem(GOALS_OPEN_KEY, 'folded');
    const c = onSign([{ join: 'busker', as: 'guitar' }]);
    const game = new GameSession(c, newGame(c), { save: async () => {} });
    const header = createProgress(document, game).goals.querySelector('.goals-toggle')!;
    expect(header.getAttribute('aria-expanded')).toBe('false');
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    while (game.state.walk) game.dispatch({ type: 'tick', dtMs: 100 });
    expect(header.getAttribute('aria-expanded')).toBe('true');
    localStorage.removeItem(GOALS_OPEN_KEY);
  });

  it("a draft's cutscene start puts the band its conditions ask for together", () => {
    const withWhen = (when: object[]) =>
      loadContent(
        bandFiles((json) => {
          json['content/rooms/street.json'].onStart = [{ when, effects: [{ say: 'Here we go.' }] }];
        }),
      );
    const startWith = (when: object[]) => {
      const c = withWhen(when);
      const start = startState(c, { room: 'street', cutscene: 0 });
      if (!('state' in start)) throw new Error(start.problem);
      expect(allHold(c, start.state, when as never)).toBe(true);
      return start.state;
    };
    expect(startWith([{ inBand: 'busker' }]).band).toEqual([{ character: 'busker', instrument: 'guitar' }]);
    expect(startWith([{ inBand: 'busker' }]).stats).toEqual({ fame: 3, skill: 1 });
    expect(startWith([{ bandHas: 'drums', skill: 2 }]).band).toEqual([{ character: 'bartender', instrument: 'drums' }]);
    expect(startWith([{ bandSize: { atLeast: 2 } }]).band).toHaveLength(2);
    const crowded = startState(withWhen([{ inBand: 'busker' }, { bandSize: { atMost: 0 } }]), { room: 'street', cutscene: 0 });
    expect(crowded).toHaveProperty('problem');
    expect(startWith([{ bandSize: { atLeast: 1 } }, { not: { inBand: 'bartender' } }]).band).toEqual([
      { character: 'busker', instrument: 'guitar' },
    ]);
  });

  it.each([
    ['a size before who is in it', [{ bandSize: { atLeast: 1, atMost: 1 } }, { inBand: 'busker' }], [{ character: 'busker', instrument: 'guitar' }]],
    ['who is in it before a size', [{ inBand: 'busker' }, { bandSize: { atLeast: 1, atMost: 1 } }], [{ character: 'busker', instrument: 'guitar' }]],
    ['an instrument before the musician who can play it', [{ bandHas: 'drums' }, { inBand: 'busker' }, { bandSize: { atMost: 1 } }], [{ character: 'busker', instrument: 'drums' }]],
    ['fewer than a negated atLeast', [{ not: { bandSize: { atLeast: 2 } } }, { inBand: 'busker' }], [{ character: 'busker', instrument: 'guitar' }]],
    ['more than a negated atMost', [{ not: { bandSize: { atMost: 1 } } }], [{ character: 'bartender', instrument: 'drums' }, { character: 'busker', instrument: 'guitar' }]],
  ])("a draft's cutscene start meets the band's conditions with %s", (_, when, band) => {
    const c = loadContent(
      bandFiles((json) => {
        json['content/rooms/street.json'].onStart = [{ when, effects: [{ say: 'Here we go.' }] }];
      }),
    );
    const start = startState(c, { room: 'street', cutscene: 0 });
    if (!('state' in start)) throw new Error(start.problem);
    expect(allHold(c, start.state, when as never)).toBe(true);
    expect(start.state.band).toEqual(band);
  });
});

describe('band content', () => {
  const problems = (edit: (json: Json) => void) => validateContent(bandFiles(edit));
  const busker = (json: Json) => json['content/characters.json'].characters.find((c: Json) => c.id === 'busker');

  it('loads instruments, what characters play and the band effects and conditions', () => {
    const c = onSign([{ join: 'busker', as: 'drums' }, { leave: 'busker' }]);
    expect(c.instruments).toEqual({ guitar: { id: 'guitar', name: 'Guitar' }, drums: { id: 'drums', name: 'Drums' } });
    expect(c.characters.bartender?.plays).toEqual([{ instrument: 'drums', skill: 3 }]);
    expect(loadContent(files).instruments).toEqual({});
  });

  // Requirement: The band. Scenario: A join on an instrument the character doesn't play (and the rest of its shape)
  it.each([
    ['an instrument used twice', (j: Json) => j['content/instruments.json'].instruments.push({ id: 'drums', name: 'Kit' }), 'instruments[2].id', /another instrument/],
    ['a character playing an unknown instrument', (j: Json) => (busker(j).plays[0].instrument = 'harp'), 'characters[1].plays[0].instrument', /not a known instrument/],
    ['a skill of 0', (j: Json) => (busker(j).plays[0].skill = 0), 'characters[1].plays[0].skill', /whole number from 1 to 5/],
    ['a skill of 6', (j: Json) => (busker(j).plays[0].skill = 6), 'characters[1].plays[0].skill', /whole number from 1 to 5/],
    ['a skill of 2.5', (j: Json) => (busker(j).plays[0].skill = 2.5), 'characters[1].plays[0].skill', /whole number from 1 to 5/],
    ['one instrument listed twice', (j: Json) => (busker(j).plays[1].instrument = 'guitar'), 'characters[1].plays[1].instrument', /listed twice/],
    ['a raise of an unknown stat', (j: Json) => (busker(j).plays[0].raises[0].stat = 'luck'), 'characters[1].plays[0].raises[0].stat', /not a known stat/],
    ['a join on an instrument the character does not play', (j: Json) => (sign(j).effects = [{ join: 'bartender', as: 'guitar' }]), 'hotspots[2].interactions[0].effects[0].as', /not an instrument "bartender" plays/],
    ['a join of an unknown character', (j: Json) => (sign(j).effects = [{ join: 'ringo', as: 'drums' }]), 'hotspots[2].interactions[0].effects[0].join', /not a known character/],
    ['a leave of an unknown character', (j: Json) => (sign(j).effects = [{ leave: 'ringo' }]), 'hotspots[2].interactions[0].effects[0].leave', /not a known character/],
    ['bandHas at a skill out of range', (j: Json) => (sign(j).when = [{ bandHas: 'drums', skill: 9 }]), 'hotspots[2].interactions[0].when[0].skill', /whole number from 1 to 5/],
    ['a band size with no bound', (j: Json) => (sign(j).when = [{ bandSize: {} }]), 'hotspots[2].interactions[0].when[0].bandSize', /atLeast, atMost or both/],
    ['a band size that never holds', (j: Json) => (sign(j).when = [{ bandSize: { atLeast: 3, atMost: 1 } }]), 'hotspots[2].interactions[0].when[0].bandSize.atLeast', /more than atMost/],
    ['a band size below none', (j: Json) => (sign(j).when = [{ bandSize: { atMost: -1 } }]), 'hotspots[2].interactions[0].when[0].bandSize.atMost', /0 or more/],
    // Requirement: An instrument's stage loop. Scenario: An instrument's stage loop that isn't known
    ['an instrument played with an unknown stage loop', (j: Json) => (j['content/instruments.json'].instruments[0].clip = 'kazoo'), 'instruments[0].clip', /must be strum or .* or bongos/],
  ])('refuses %s', (_, edit, field, message) => {
    expect(problems(edit)).toContainEqual({ file: expect.any(String), field, message: expect.stringMatching(message) });
  });
});

// Scenes spec, "Playing on stage" (#486): a band member placed in the pose `play` plays the
// stage loop of the instrument they play in the band, and stands idle otherwise.
describe('playing on stage', () => {
  /** The band game, its instruments played with stage loops, the pub's busker and bartender placed playing. */
  const playing = (edit?: (json: Json) => void) => loadContent(
    bandFiles((json) => {
      json['content/instruments.json'].instruments = [
        { id: 'guitar', name: 'Guitar', clip: 'trumpet' },
        { id: 'drums', name: 'Drums' },
      ];
      for (const h of json['content/rooms/pub.json'].hotspots) if (h.target.entity) h.target.pose = 'play';
      edit?.(json);
    }),
  );
  const onStage = playing();
  const guitarAndDrums: GameState['band'] = [
    { character: 'busker', instrument: 'guitar' },
    { character: 'bartender', instrument: 'drums' },
  ];
  const pub = (band: GameState['band'], content = onStage) =>
    new GameSession(content, { ...newGame(content), room: 'pub', at: { x: 300, y: 550 }, band }, { save: async () => {} });
  /** The loop each character placed playing was last told to play, as the events of a show come. */
  const stage = (session: GameSession) => {
    const loops: Record<string, string | null> = {};
    const band = stageBand(session, { perform: (hotspot, clip) => void (loops[hotspot] = clip) });
    band.shown();
    return { loops, band };
  };

  it("loads an instrument's stage loop", () => {
    expect(onStage.instruments.guitar).toEqual({ id: 'guitar', name: 'Guitar', clip: 'trumpet' });
    expect(onStage.instruments.drums).toEqual({ id: 'drums', name: 'Drums' });
  });

  // Requirement: Playing on stage. Scenario: A band member plays on stage
  it("a band member placed playing plays their instrument's loop while a show is on; out of the band, or on one without a loop, they stand idle", () => {
    const { loops, band } = stage(pub(guitarAndDrums));
    band.event({ type: 'held', who: 'player', model: 'object/guitar' as ModelId });
    expect(loops).toEqual({ busker: 'trumpet' });

    const alone = stage(pub([]));
    alone.band.event({ type: 'held', who: 'player', model: 'object/guitar' as ModelId });
    expect(alone.loops).toEqual({});
  });

  // Requirement: The band waits for a show. Scenario: The band waits for the player
  it('the band stands idle until the player takes up the guitar, and again once it is put away', () => {
    const session = pub(guitarAndDrums);
    const posed = sceneView(session).entities.filter((e) => 'pose' in e && e.pose !== undefined);
    expect(posed).toEqual([]);
    const { loops, band } = stage(session);
    expect(loops).toEqual({});
    band.event({ type: 'held', who: 'player', model: 'object/guitar' as ModelId });
    expect(loops).toEqual({ busker: 'trumpet' });
    band.event({ type: 'held', who: 'player', model: null });
    expect(loops).toEqual({ busker: null });
  });

  it('the band waits for the player to walk up with the guitar in hand, in two goes, before it plays', async () => {
    const at = { x: 300, y: 550 };
    const show = playing((json) => {
      json['content/rooms/pub.json'].onStart = [
        { effects: [{ hold: 'flyer' }, { move: 'player', to: { x: at.x + 60, y: at.y } }, { move: 'player', to: at }, { zoom: 'player' }, { wait: 1000 }, { zoomOut: true }] },
      ];
    });
    const session = pub(guitarAndDrums, show);
    const renderer = new FakeRenderer();
    await playGame(document.createElement('div'), session, renderer, { turn: async () => null });
    expect(renderer.calls.some((c) => c.method === 'hold')).toBe(true);
    expect(renderer.calls.some((c) => c.method === 'perform')).toBe(false);
    for (let t = 0; t < 5000; t += 50) {
      renderer.step(50);
      if (renderer.calls.some((c) => c.method === 'perform')) break;
    }
    expect(renderer.calls).toContainEqual({ method: 'perform', hotspot: 'busker', clip: 'trumpet' });
    expect(session.state.at).toEqual(at);
  });

  it('playGame drives the band: nothing until the show, the loop during it', async () => {
    const show = playing((json) => {
      json['content/rooms/pub.json'].onStart = [{ effects: [{ wait: 1000 }, { perform: 'sing' }, { wait: 1000 }, { perform: null }] }];
    });
    const renderer = new FakeRenderer();
    await playGame(document.createElement('div'), pub(guitarAndDrums, show), renderer, { turn: async () => null });
    const told = () => renderer.calls.flatMap((c) => (c.method === 'perform' && c.hotspot === 'busker' ? [c.clip] : []));
    expect(told()).toEqual([]);
    for (let t = 0; t < 1500; t += 50) renderer.step(50);
    expect(told()).toEqual(['trumpet']);
    for (let t = 0; t < 1500; t += 50) renderer.step(50);
    expect(told()).toEqual(['trumpet', null]);
  });
});

describe("the band's page", () => {
  // The feed's band page shows the band's faces in its photo frames and its followers (#608).
  const game = loadContent(
    bandFiles((json) => {
      json['content/stats.json'].stats.push({ id: 'followers', name: 'Followers', start: 0 });
    }),
  );

  it("shows the player's face, then each member's, and the followers and songs", () => {
    const state: GameState = {
      ...newGame(game),
      band: [{ character: 'busker', instrument: 'guitar' }],
      stats: { ...newGame(game).stats, followers: 40 },
      songsWritten: 2,
    };
    expect(bandPage({ content: game, state })).toEqual({
      followers: 40,
      posts: 2,
      likes: 120,
      faces: ['character/protagonist', 'character/busker'],
      wears: [],
    });
  });

  it('dresses the player in what they wear now', () => {
    const state: GameState = { ...newGame(game), worn: ['star-shades', 'leather-jacket'] };
    expect(bandPage({ content: game, state }).wears).toEqual(['star-shades', 'leather-jacket']);
  });

  it('fills no more frames than the page has', () => {
    const band = Array.from({ length: 6 }, () => ({ character: 'busker', instrument: 'guitar' }));
    expect(bandPage({ content: game, state: { ...newGame(game), band } }).faces).toHaveLength(PAGE_FACES);
  });

  it('counts no followers in a game without them', () => {
    const plain = loadContent(bandFiles());
    expect(bandPage({ content: plain, state: newGame(plain) }).followers).toBe(0);
  });
});
