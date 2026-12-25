import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { animate } from '../../src/app/animation';
import { overhearing } from '../../src/app/chatter';
import { playGame } from '../../src/app/game';
import { notice } from '../../src/app/notice';
import { patrols } from '../../src/app/patrol';
import { GameSession } from '../../src/app/session';
import { loadContent } from '../../src/content';
import {
  CHATTER_APART_M,
  CHATTER_HEAR_M,
  type CharacterId,
  type Command,
  type Condition,
  type Content,
  type FloorPoint,
  fromSave,
  gameFacts,
  type GameState,
  type HotspotId,
  inEarshot,
  newGame,
  pickChatter,
  type Room,
  type RoomChatter,
  toSave,
} from '../../src/domain';
import { createLineQueue } from '../../src/presentation/ui/speech';
import { apply } from '../../src/rules';
import { editedRoom } from './fixtures/content';
import { FakeRenderer } from './fakes/renderer';

// Scenes spec: "Overheard chatter" (schema 1.104, #732).

const BADGER = 'pub-regular-badger' as CharacterId;
const FOX = 'pub-regular-fox' as CharacterId;
const story = loadContent();

/** The story with only this chatter in its pub. */
function withChatter(...chatter: RoomChatter[]): Content {
  return { ...story, rooms: { ...story.rooms, pub: { ...story.rooms.pub!, chatter } } };
}
const fame = (over: Partial<RoomChatter> = {}): RoomChatter => ({
  id: 'fame',
  between: [BADGER, FOX],
  lines: [
    { by: BADGER, say: 'That cat was in the Pen again.' },
    { by: FOX, say: 'I paid to leave.' },
  ],
  ...over,
});
/** In the pub, a couple of metres from the two regulars. */
const inPub = (content: Content, over: Partial<GameState> = {}): GameState => ({
  ...newGame(content),
  room: 'pub',
  at: { x: -2.4, y: -1.7 },
  cue: null,
  hidden: false,
  ...over,
});

describe('which chatter plays (domain)', () => {
  const when = (n: number) => Array.from({ length: n }, (): Condition => ({ act: '1' }) as Condition);
  it('is the one with the most conditions', () => {
    const chatters = [fame({ id: 'any' }), fame({ id: 'two', when: when(2) }), fame({ id: 'one', when: when(1) })];
    for (let seed = 0; seed < 20; seed++) expect(pickChatter(chatters, seed)?.id).toBe('two');
    expect(pickChatter([], 1)).toBeUndefined();
  });

  it('is seeded among those with as many', () => {
    const chatters = [fame({ id: 'a' }), fame({ id: 'b' })];
    const picks = Array.from({ length: 40 }, (_, seed) => pickChatter(chatters, seed)!.id);
    expect(new Set(picks)).toEqual(new Set(['a', 'b']));
    expect(Array.from({ length: 40 }, (_, seed) => pickChatter(chatters, seed)!.id)).toEqual(picks);
  });

  it('needs its speakers near each other and the player near them all', () => {
    const at = (x: number): FloorPoint => ({ x, y: 0 });
    expect(inEarshot([at(0), at(CHATTER_APART_M)], at(CHATTER_HEAR_M))).toBe(true);
    expect(inEarshot([at(0), at(CHATTER_APART_M + 0.1)], at(1))).toBe(false);
    expect(inEarshot([at(0), at(1)], at(CHATTER_HEAR_M + 0.1))).toBe(false);
    expect(inEarshot([at(0), at(1)], null)).toBe(false);
  });
});

describe('overhearing a line (rules)', () => {
  const content = withChatter(fame({ once: true, when: [{ not: { flag: 'over' } }] as Condition[] }));
  const first: Command = { type: 'overhear', chatter: 'fame', line: 0 };
  const last: Command = { type: 'overhear', chatter: 'fame', line: 1 };

  it('says it, and is no talk with who says it', () => {
    const { state, events } = apply(content, inPub(content), first);
    expect(events).toContainEqual({ type: 'said', line: 'That cat was in the Pen again.', by: BADGER, overheard: true });
    expect(state.met[BADGER]?.how).not.toBe('talked');
  });

  it('does nothing in a chat or a cutscene, with its conditions unmet or a speaker gone', () => {
    const silent = (over: Partial<GameState>) => expect(apply(content, inPub(content, over), first).events).toEqual([]);
    silent({ talking: 'bartender' });
    silent({ cue: { ms: 100, effects: [], hotspot: null } });
    silent({ flags: { over: true } });
    silent({ away: ['regular-fox'] });
  });

  it('is spent with its last line only, in the save too, and never told to the backend', () => {
    const begun = apply(content, inPub(content), first).state;
    expect(apply(content, begun, first).events).not.toEqual([]);
    const { state, events } = apply(content, begun, last);
    expect(events).toContainEqual({ type: 'saved' });
    const resumed = { ...fromSave(toSave(state), content), room: 'pub', at: inPub(content).at };
    expect(apply(content, resumed, first).events).toEqual([]);
    expect(gameFacts(content, state).fired).toEqual([]);
  });

  const heard = apply(content, inPub(content), first).state;
  const activate = (hotspot: string): Command => ({ type: 'activate', hotspot: hotspot as HotspotId });

  it('goes on as the player walks, but not as he sets off to one of those talking', () => {
    const far = { ...heard, at: { x: 4, y: -0.6 } };
    expect(apply(content, far, { type: 'walk', to: { x: 0, y: -0.6 } }).events).not.toContainEqual({ type: 'hushed' });
    expect(apply(content, far, activate('regular-goat')).events).not.toContainEqual({ type: 'hushed' });
    const { state, events } = apply(content, far, activate('regular-fox'));
    expect(events).toContainEqual({ type: 'hushed' });
    // Nor does it start again before he gets there.
    expect(apply(content, state, first).events).toEqual([]);
  });

  it("makes way for the player's own line at once", () => {
    const { state, events } = apply(content, heard, { type: 'think', n: 0 });
    expect(events.map((e) => e.type)).toEqual(['hushed', 'said']);
    expect(state.saying?.by).toBe('player');
  });
});

describe('overhearing them in the pub (app)', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  function start(chatter: RoomChatter, over: Partial<GameState> = {}, still = false, pub?: Room) {
    const content = pub ? { ...story, rooms: { ...story.rooms, pub } } : withChatter(chatter);
    const session = new GameSession(content, inPub(content, over), { save: async () => {} });
    const renderer = new FakeRenderer();
    const rounds = patrols(session, renderer, () => 0);
    const noticing = notice(session, renderer, rounds);
    animate(session, (who, clip) => renderer.play(who, clip));
    let up = false;
    const queue = createLineQueue((line) => (up = line !== null));
    const heard: string[] = [];
    session.subscribe((event) => {
      if (event.type === 'said') {
        if (event.overheard) heard.push(event.line);
        queue.say(event.line, event.by);
      } else if (event.type === 'hushed') queue.hush();
    });
    const driver = overhearing(session, renderer, rounds, noticing, { saying: () => up, locked: () => false, still: () => still });
    rounds.shown();
    noticing.shown();
    const frames = (ms: number) => {
      for (let t = 0; t < ms; t += 100) {
        vi.advanceTimersByTime(100);
        rounds.frame(100);
        noticing.frame(100);
        driver.frame(100);
      }
    };
    const clips = (who: string) => renderer.calls.flatMap((c) => (c.method === 'play' && c.who === who ? [c.clip] : []));
    const facing = (who: string) => renderer.calls.flatMap((c) => (c.method === 'face' && c.hotspot === who ? [c.toward] : []));
    return { session, renderer, rounds, heard, frames, clips, facing };
  }

  it('says the lines in turn, the two turned to each other, one talking and the other listening', () => {
    const { heard, frames, clips, facing } = start(fame());
    frames(1_000);
    expect(heard).toEqual(['That cat was in the Pen again.']);
    expect(clips('regular-badger').at(-1)).toBe('talk');
    expect(clips('regular-fox').at(-1)).toBe('listen');
    expect(facing('regular-badger').at(-1)).toBe('regular-fox');
    expect(facing('regular-fox').at(-1)).toBe('regular-badger');
    frames(3_000);
    expect(heard).toEqual(['That cat was in the Pen again.', 'I paid to leave.']);
    expect(clips('regular-fox').at(-1)).toBe('talk');
    expect(clips('regular-badger').at(-1)).toBe('listen');
  });

  it('leaves out the listening with reduced motion', () => {
    const { heard, frames, clips } = start(fame(), {}, true);
    frames(4_000);
    expect(heard).toHaveLength(2);
    expect(clips('regular-fox')).not.toContain('listen');
  });

  it('says nothing while the player is out of earshot', () => {
    const { heard, frames } = start(fame(), { at: { x: 4.5, y: -0.6 } });
    frames(5_000);
    expect(heard).toEqual([]);
  });

  it('comes again only its everyMs after it was over', () => {
    const { heard, frames } = start(fame({ everyMs: 20_000 }));
    frames(6_500);
    expect(heard).toHaveLength(2);
    frames(18_000);
    expect(heard).toHaveLength(2);
    frames(3_000);
    expect(heard).toHaveLength(3);
  });

  it('stops as the player talks to one of them, unspent', () => {
    const { session, heard, frames } = start(fame({ once: true }), { at: { x: -2.4, y: -1.85 } });
    frames(1_000);
    session.dispatch({ type: 'activate', hotspot: 'regular-fox' as HotspotId });
    for (let t = 0; t < 5_000 && session.state.talking === undefined; t += 100) session.dispatch({ type: 'tick', dtMs: 100 });
    expect(session.state.talking).toBe(FOX);
    frames(10_000);
    expect(heard).toHaveLength(1);
    expect(session.state.fired).toEqual([]);
  });

  it('keeps one on its rounds only until its last line is over', () => {
    const CROW = 'third-crow' as CharacterId;
    const GOAT = 'pub-regular-goat' as CharacterId;
    const chatter = fame({ between: [CROW, GOAT], lines: [{ by: CROW, say: 'Caw.' }, { by: GOAT, say: 'Quite.' }] });
    // Its rounds barely pause, so that only the chatter can keep it.
    const pub = structuredClone(withChatter(chatter).rooms.pub!);
    const crow = pub.hotspots.find((h) => h.id === 'third-crow')!.target as { patrol: object };
    crow.patrol = { path: [{ x: 1.2, y: -0.6 }, { x: 0.6, y: -1.2 }], pauseMs: 300 };
    const { heard, frames, rounds } = start(chatter, { at: { x: 2.5, y: -0.6 } }, false, pub);
    for (let t = 0; t < 60_000 && heard.length === 0; t += 100) frames(100);
    expect(heard).toEqual(['Caw.']);
    const stood = rounds.where('third-crow');
    // Two lines, up for 3 s each.
    frames(5_900);
    expect(heard).toEqual(['Caw.', 'Quite.']);
    expect(rounds.where('third-crow')).toEqual(stood);
    // Off again after its own pause, sooner than it would be after a talk with the player (LINGER_MS).
    frames(1_000);
    expect(rounds.where('third-crow')).not.toEqual(stood);
  });
});

describe('tapping the room on a touch screen (game)', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it('walks while a line is only overheard, which stays up, where it would skip any other', async () => {
    const content = editedRoom('pub', (room) => {
      room.chatter = [{ id: 'hm', between: ['busker', 'bartender'], lines: [{ by: 'busker', say: 'Hm.' }] }];
    });
    const game = new GameSession(content, { ...newGame(content), room: 'pub', at: { x: 300, y: 550 } }, { save: async () => {} });
    const container = document.createElement('div');
    document.body.append(container);
    const renderer = new FakeRenderer();
    await playGame(container, game, renderer, { turn: async () => null });
    const tap = () => renderer.canvas().dispatchEvent(new PointerEvent('pointerdown', { pointerType: 'touch', clientX: 500, clientY: 585 }));

    game.dispatch({ type: 'think', n: 0 });
    expect(container.dataset.say).not.toBe('');
    tap();
    expect([container.dataset.say, game.state.walk]).toEqual(['', null]);

    game.dispatch({ type: 'overhear', chatter: 'hm', line: 0 });
    tap();
    expect(container.dataset.say).toBe('Hm.');
    expect(game.state.walk?.target).toEqual({ x: 500, y: 585 });
    container.remove();
  });
});

describe('a chatter that does not hold together', () => {
  const lines = [{ by: 'busker', say: 'Hm.' }];
  const good = { id: 'hm', between: ['busker', 'bartender'], lines };
  it.each([
    ['an unknown character', [{ ...good, between: ['busker', 'nobody'] }], /nobody/],
    ['a line by someone else', [{ ...good, between: ['bartender', 'crowd'] }], /not in the chatter's between/],
    ['only one character', [{ ...good, between: ['busker'] }], /two characters or more/],
    ['no lines', [{ ...good, lines: [] }], /must have a line/],
    ['an empty line', [{ ...good, lines: [{ by: 'busker', say: '' }] }], /lines\[0\]\.say/],
    ['an id used twice', [good, good], /used by another chatter/],
  ])('is refused: %s', (_, chatter, problem) => {
    expect(() => editedRoom('street', (room) => (room.chatter = [good]))).not.toThrow();
    expect(() => editedRoom('street', (room) => (room.chatter = chatter))).toThrow(problem);
  });
});
