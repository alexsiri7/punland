// @vitest-environment node
import { describe, expect, it } from 'vitest';
import { loadContent, validateContent } from '../../src/content';
import { type Content, fromSave, type GameState, isSaveGame, newGame, toSave } from '../../src/domain';
import { apply, type Command, type GameEvent, MAX_WATCH_ROUNDS } from '../../src/rules';
import { files } from './fixtures/content';

// Watches (progress spec, "Watches"; issue #406): what happens by itself once its conditions come
// to hold, and a band member who leaves once their terms stop holding.

type Json = Record<string, any>;

function watchFiles(watches: Json[], edit?: (json: Json) => void): Json {
  const json: Json = structuredClone(files);
  json['content/watches.json'] = { watches };
  edit?.(json);
  return json;
}
const sign = (json: Json): Json => json['content/rooms/street.json'].hotspots.find((h: Json) => h.id === 'sign').interactions[0];

/** The game where looking at the sign runs `effects`, with `watches`. */
const game = (watches: Json[], effects: object[], edit?: (json: Json) => void): Content =>
  loadContent(
    watchFiles(watches, (json) => {
      sign(json).effects = effects;
      edit?.(json);
    }),
  );

/** Runs `command`, then ticks until nothing is playing. */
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
const look = (c: Content, s: GameState) => play(c, s, { type: 'activate', hotspot: 'sign' });
const said = (events: GameEvent[]) => events.flatMap((e) => (e.type === 'said' ? [e.line] : []));

const FAMOUS = { id: 'famous', when: [{ stat: 'fame', atLeast: 3 }], effects: [{ say: 'People know me now.' }, { set: 'known', to: true }] };

describe('a watch', () => {
  // Scenario: Something happens by itself
  it('runs its effects once its conditions come to hold, after what is playing ends', () => {
    const c = game([FAMOUS], [{ say: 'A sign.' }, { changeStat: 'fame', by: 3 }]);
    const { state, events } = look(c, newGame(c));
    expect(said(events)).toEqual(['A sign.', 'People know me now.']);
    expect(state.flags.known).toBe(true);
    expect(state.watched).toEqual(['famous']);
  });

  it('runs once a game without repeat, and every time they come to hold with it', () => {
    const raise = [{ changeStat: 'fame', by: 3 }];
    // Each look raises fame to 3; between looks it drops back to 0, so the watch comes to hold again.
    const again = (c: Content) => {
      const first = look(c, newGame(c)).state;
      expect(first.flags.known).toBe(true);
      return look(c, { ...first, flags: {}, stats: { fame: 0, skill: 1 } }).state;
    };
    expect(again(game([FAMOUS], raise)).flags.known).toBeUndefined();
    const repeated = again(game([{ ...FAMOUS, repeat: true }], raise));
    expect(repeated.flags.known).toBe(true);
    expect(repeated.watched).toBeUndefined();
  });

  it('does not run for conditions that already held, nor while they go on holding', () => {
    const c = game([FAMOUS], [{ changeStat: 'fame', by: 1 }]);
    const famous = { ...newGame(c), stats: { fame: 5, skill: 1 } };
    expect(look(c, famous).state.flags.known).toBeUndefined();
  });

  // Scenario: A loaded game sets nothing off
  it('does not run as a game loads, only on a change after', () => {
    const c = game([FAMOUS], [{ say: 'A sign.' }]);
    const saved = toSave({ ...newGame(c), stats: { fame: 5, skill: 1 } }, c);
    const loaded = fromSave(saved, c);
    expect(look(c, loaded).state.flags.known).toBeUndefined();
  });

  it('sets off watches in turn, and stops after MAX_WATCH_ROUNDS in one command', () => {
    const chain = Array.from({ length: MAX_WATCH_ROUNDS + 2 }, (_, i) => ({
      id: `w${i}`,
      when: [{ flag: `f${i}` }],
      effects: [{ set: `f${i + 1}`, to: true }],
    }));
    const c = game(chain, [{ set: 'f0', to: true }]);
    const { state } = look(c, newGame(c));
    expect(state.flags[`f${MAX_WATCH_ROUNDS}`]).toBe(true);
    expect(state.flags[`f${MAX_WATCH_ROUNDS + 1}`]).toBeUndefined();
    // What is left waits for the next change.
    expect(state.due).toEqual([`w${MAX_WATCH_ROUNDS}`]);
    const next = play(c, state, { type: 'tick', dtMs: 50 }).state;
    expect(next.flags[`f${MAX_WATCH_ROUNDS + 1}`]).toBe(true);
  });

  it('waits for a conversation to end', () => {
    const c = game([FAMOUS], [{ changeStat: 'fame', by: 3 }, { talk: 'busker' }]);
    const talking = look(c, newGame(c)).state;
    expect(talking.talking).toBe('busker');
    expect(talking.due).toEqual(['famous']);
    const left = play(c, talking, { type: 'leave' });
    expect(left.state.flags.known).toBe(true);
  });

  it("waits for a ranking's chart to close", () => {
    const charts = { id: 'charts', name: 'Charts', entries: [{ id: 'me', name: 'Me', player: true, score: [{ value: 1 }] }] };
    const c = game([FAMOUS], [{ changeStat: 'fame', by: 3 }, { showRanking: 'charts' }], (json) => {
      json['content/rankings.json'] = { rankings: [charts] };
    });
    const open = look(c, newGame(c)).state;
    expect(open.board?.ranking).toBe('charts');
    expect(open.flags.known).toBeUndefined();
    expect(open.due).toEqual(['famous']);
    expect(play(c, open, { type: 'closeBoard' }).state.flags.known).toBe(true);
  });

  it('keeps what fired and what is due in the save', () => {
    const c = game([FAMOUS], []);
    const state = { ...newGame(c), watched: ['famous'], due: ['famous'] };
    const save = JSON.parse(JSON.stringify({ ...toSave(state, c), savedAt: '2026-12-06T00:00:00Z' }));
    expect(isSaveGame(save)).toBe(true);
    expect(isSaveGame({ ...save, due: [1] })).toBe(false);
    expect(fromSave(save, c)).toMatchObject({ watched: ['famous'], due: ['famous'] });
  });
});

describe("a band member's terms", () => {
  /** A busker in the band on guitar, who stays while fame is 2 or more and quits for the dog's band. */
  const banded = (effects: object[]) =>
    game([], effects, (json) => {
      json['content/instruments.json'] = { instruments: [{ id: 'guitar', name: 'Guitar' }] };
      Object.assign(json['content/characters.json'].characters.find((c: Json) => c.id === 'busker'), {
        plays: [{ instrument: 'guitar', skill: 4 }],
        stays: [{ stat: 'fame', atLeast: 2 }],
        onQuit: [{ say: "I'm off to the dog's band.", by: 'busker' }, { set: 'rival', to: true }],
      });
    });

  // Scenario: A band member quits
  it('leaves the band once their terms stop holding, and onQuit runs', () => {
    const c = banded([{ changeStat: 'fame', by: -2 }]);
    const inBand = { ...newGame(c), stats: { fame: 3, skill: 1 }, band: [{ character: 'busker', instrument: 'guitar' }] };
    const { state, events } = look(c, inBand);
    expect(state.band).toEqual([]);
    expect(events).toContainEqual({ type: 'leftBand', character: 'busker' });
    expect(said(events)).toEqual(["I'm off to the dog's band."]);
    expect(state.flags.rival).toBe(true);
  });

  it('stays while their terms hold', () => {
    const c = banded([{ changeStat: 'fame', by: -1 }]);
    const inBand = { ...newGame(c), stats: { fame: 3, skill: 1 }, band: [{ character: 'busker', instrument: 'guitar' }] };
    expect(look(c, inBand).state.band).toHaveLength(1);
  });
});

describe('validateContent: watches', () => {
  const problems = (watches: Json[], edit?: (json: Json) => void) =>
    validateContent(watchFiles(watches, edit)).map((p) => `${p.file} ${p.field}: ${p.message}`);

  it('accepts watches and a character with terms', () => {
    expect(
      problems([FAMOUS, { id: 'again', when: [{ flag: 'x' }], effects: [], repeat: true }], (json) =>
        Object.assign(json['content/characters.json'].characters[0], { stays: [{ flag: 'x' }], onQuit: [{ set: 'y', to: true }] }),
      ),
    ).toEqual([]);
  });

  it('refuses a watch with no condition, a repeated id, a repeat that is not true or false, and unknown references', () => {
    const found = problems([
      { id: 'a', when: [], effects: [] },
      { id: 'a', when: [{ flag: 'x' }], effects: [{ give: 'nope' }], repeat: 'yes' },
    ]);
    expect(found).toEqual(
      expect.arrayContaining([
        'content/watches.json watches[0].when: must have a condition to wait for',
        'content/watches.json watches[1].id: is used by another watch',
        'content/watches.json watches[1].repeat: must be true or false',
      ]),
    );
    expect(found.some((p) => p.includes('"nope"'))).toBe(true);
  });
});
