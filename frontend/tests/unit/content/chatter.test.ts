import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { animate } from '../../../src/app/animation';
import { overhearing } from '../../../src/app/chatter';
import { playGame } from '../../../src/app/game';
import { notice } from '../../../src/app/notice';
import { patrols } from '../../../src/app/patrol';
import { GameSession } from '../../../src/app/session';
import { trackPlay } from '../../../src/app/telemetry';
import { thinking } from '../../../src/app/think';
import { loadContent } from '../../../src/content';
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
  THINK_AFTER_MS,
  toSave,
} from '../../../src/domain';
import type { FeedbackSender } from '../../../src/presentation/ui';
import { createLineQueue } from '../../../src/presentation/ui/speech';
import { apply } from '../../../src/rules';
import type { Telemetry } from '../../../src/services/telemetry';
import { editedRoom } from '../fixtures/content';
import { FakeRenderer } from '../fakes/renderer';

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

  it('makes way for a cutscene with no line of its own', () => {
    const pub = structuredClone(content.rooms.pub!);
    const goat = pub.hotspots.find((h) => h.id === 'regular-goat')!;
    (goat as { interactions: object[] }).interactions = [{ verb: 'look', effects: [{ wait: 5_000 }] }];
    const quiet = { ...content, rooms: { ...content.rooms, pub } };
    let state = apply(quiet, heard, activate('regular-goat')).state;
    for (let i = 0; i < 200 && state.cue === null; i++) {
      expect(state.saying?.overheard).toBe('fame');
      state = apply(quiet, state, { type: 'tick', dtMs: 100 }).state;
    }
    expect(state.cue).not.toBeNull();
    expect(state.saying).toBeNull();
  });

  it('does not hold up what a watch has to say', () => {
    const late = { ...content, watches: [{ id: 'late', when: [{ flag: 'late' }], effects: [{ say: 'Is that the time?' }] }] } as Content;
    const { events } = apply(late, { ...heard, due: ['late'] }, { type: 'tick', dtMs: 0 });
    expect(events.filter((e) => e.type === 'hushed' || e.type === 'said')).toEqual([
      { type: 'hushed' },
      expect.objectContaining({ type: 'said', line: 'Is that the time?' }),
    ]);
  });
});

describe('overhearing them in the pub (app)', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  function start(chatter: RoomChatter, given: Partial<GameState> = {}, still = false, pub?: Room) {
    const content = pub ? { ...story, rooms: { ...story.rooms, pub } } : withChatter(chatter);
    const session = new GameSession(content, inPub(content, given), { save: async () => {} });
    const renderer = new FakeRenderer();
    const rounds = patrols(session, renderer, () => 0);
    const noticing = notice(session, renderer, rounds);
    animate(session, (who, clip) => renderer.play(who, clip));
    let up = false;
    const over = { panel: false };
    const queue = createLineQueue((line) => (up = line !== null));
    const heard: string[] = [];
    session.subscribe((event) => {
      if (event.type === 'said') {
        if (event.overheard) heard.push(event.line);
        queue.say(event.line, event.by);
      } else if (event.type === 'hushed') queue.hush();
    });
    const driver = overhearing(session, renderer, rounds, noticing, { saying: () => up, unheard: () => over.panel, still: () => still });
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
    return { session, renderer, rounds, over, heard, frames, clips, facing };
  }

  /** A chatter of a crow on its rounds and a regular at the bar, and their pub. */
  function crowAndGoat() {
    const CROW = 'third-crow' as CharacterId;
    const GOAT = 'pub-regular-goat' as CharacterId;
    const chatter = fame({ between: [CROW, GOAT], lines: [{ by: CROW, say: 'Caw.' }, { by: GOAT, say: 'Quite.' }] });
    // Its rounds barely pause, so that only the chatter can keep it.
    const pub = structuredClone(withChatter(chatter).rooms.pub!);
    const crow = pub.hotspots.find((h) => h.id === 'third-crow')!.target as Record<string, unknown>;
    delete crow.seat;
    delete crow.pose;
    delete crow.orders;
    delete crow.consumeMs;
    crow.at = { x: 1.92, y: -1.78 };
    crow.patrol = { path: [{ x: 1.2, y: -0.6 }, { x: 0.6, y: -1.2 }], pauseMs: 300 };
    return { chatter, pub };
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

  it('comes again after 45 s when it does not say', () => {
    const { heard, frames } = start(fame());
    frames(6_500);
    expect(heard).toHaveLength(2);
    frames(43_000);
    expect(heard).toHaveLength(2);
    frames(4_000);
    expect(heard).toHaveLength(3);
  });

  it('waits, unspent, while something is over the room', () => {
    const { session, over, heard, frames } = start(fame({ once: true }));
    over.panel = true;
    frames(10_000);
    expect(heard).toEqual([]);
    expect(session.state.fired).toEqual([]);
    over.panel = false;
    frames(4_000);
    expect(heard).toHaveLength(2);
  });

  it("keeps the two from their table's idle chatter meanwhile", () => {
    const idle = (clips: string[]) => clips.filter((clip) => clip === 'chat' || clip === 'laugh' || clip === 'drink');
    const long = fame({ lines: Array.from({ length: 10 }, (_, i) => ({ by: i % 2 ? FOX : BADGER, say: `Line ${i}.` })) });
    const { over, heard, frames, clips } = start(long);
    over.panel = true;
    frames(20_000);
    // Without their lines, they do.
    expect(idle([...clips('regular-badger'), ...clips('regular-fox')])).not.toEqual([]);
    over.panel = false;
    frames(100);
    expect(heard).toHaveLength(1);
    const before = { badger: clips('regular-badger').length, fox: clips('regular-fox').length };
    frames(25_000);
    expect(heard.length).toBeGreaterThan(8);
    expect(idle([...clips('regular-badger').slice(before.badger), ...clips('regular-fox').slice(before.fox)])).toEqual([]);
  });

  it('waits for one who is walking to stand still', () => {
    const { chatter, pub } = crowAndGoat();
    const { over, heard, frames, rounds } = start(chatter, { at: { x: 2.5, y: -0.6 } }, false, pub);
    const walking = () => rounds.activity?.('third-crow')?.walking ?? false;
    over.panel = true;
    for (let t = 0; t < 60_000 && !walking(); t += 100) frames(100);
    over.panel = false;
    let walked = 0;
    for (; walked < 60_000 && walking(); walked += 100) {
      expect(heard).toEqual([]);
      frames(100);
    }
    expect(walked).toBeGreaterThan(300);
    frames(200);
    expect(heard).toEqual(['Caw.']);
  });

  it('waits for one whose hands are at work at a stop of its rounds', () => {
    const { chatter, pub } = crowAndGoat();
    const crow = pub.hotspots.find((h) => h.id === 'third-crow')!.target as { patrol: object };
    crow.patrol = { ...crow.patrol, clip: 'use', pauseMs: 20_000 };
    const { over, heard, frames, rounds } = start(chatter, { at: { x: 2.5, y: -0.6 } }, false, pub);
    const atWork = () => rounds.activity?.('third-crow')?.hands ?? false;
    over.panel = true;
    for (let t = 0; t < 60_000 && !atWork(); t += 100) frames(100);
    over.panel = false;
    let worked = 0;
    for (; worked < 60_000 && atWork(); worked += 100) {
      expect(heard).toEqual([]);
      frames(100);
    }
    expect(worked).toBeGreaterThan(300);
    frames(200);
    expect(heard).toEqual(['Caw.']);
  });

  it('leaves out one who is busy on stage', () => {
    const pub = structuredClone(withChatter(fame()).rooms.pub!);
    (pub.hotspots.find((h) => h.id === 'regular-fox')!.target as { pose: string }).pose = 'play';
    const { heard, frames } = start(fame(), {}, false, pub);
    frames(5_000);
    expect(heard).toEqual([]);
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
    const { chatter, pub } = crowAndGoat();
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

describe('what overhearing leaves alone', () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());
  const overhear: Command = { type: 'overhear', chatter: 'fame', line: 0 };

  it('lets the cat left standing about go on to think of what to do', () => {
    const content = withChatter(fame());
    const session = new GameSession(content, inPub(content), { save: async () => {} });
    const thoughts: string[] = [];
    session.subscribe((event) => {
      if (event.type === 'said' && event.thought) thoughts.push(event.line);
    });
    const think = thinking(session, () => false);
    for (let t = 0; t < THINK_AFTER_MS; t += 100) {
      if (t % 20_000 === 0) expect(session.dispatch(overhear)).not.toEqual([]);
      think.frame(100);
    }
    expect(thoughts).toHaveLength(1);
  });

  it('is not play the player is active in', () => {
    const content = withChatter(fame());
    const session = new GameSession(content, inPub(content), { save: async () => {} });
    const beats: (() => void)[] = [];
    const page = { addEventListener: () => {}, setInterval: (beat: () => void) => beats.push(beat) } as unknown as Window;
    const tracked: string[] = [];
    const telemetry = { track: (kind: string) => tracked.push(kind), onLeave: () => {}, session: 's' } as unknown as Telemetry;
    trackPlay(session, telemetry, 'new', page, false);
    const active = () => {
      tracked.length = 0;
      beats.forEach((beat) => beat());
      return tracked.includes('active');
    };
    expect(active()).toBe(true);
    vi.advanceTimersByTime(60 * 60_000);
    expect(session.dispatch(overhear)).not.toEqual([]);
    expect(active()).toBe(false);
    session.dispatch({ type: 'walk', to: { x: -2, y: -1 } });
    expect(active()).toBe(true);
  });
});

describe('overhearing them as the game shows it (game)', () => {
  let container: HTMLElement;
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => {
    container.remove();
    vi.useRealTimers();
  });

  async function start(chatter: RoomChatter, over: Partial<GameState>, room = 'pub') {
    const quiet = {
      ...story,
      rooms: { ...story.rooms, [room]: { ...story.rooms[room]!, chatter: [chatter], onStart: [] } },
      watches: [],
    } as Content;
    const session = new GameSession(quiet, inPub(quiet, over), { save: async () => {} });
    container = document.createElement('div');
    document.body.append(container);
    const renderer = new FakeRenderer();
    const feedback: FeedbackSender = { send: async () => 'sent', sharing: () => true, setSharing: () => {} };
    await playGame(container, session, renderer, { turn: async () => ({ line: 'Night.', options: [], ended: true }) }, {}, undefined, undefined, feedback);
    /** What the speech line over the characters shows, each line once, over the next `ms`. */
    const shown = async (ms: number) => {
      const lines: string[] = [];
      for (let t = 0; t < ms; t += 100) {
        await vi.advanceTimersByTimeAsync(100);
        renderer.step(100);
        const speech = container.querySelector<HTMLElement>('.speech')!;
        if (!speech.hidden && speech.textContent !== lines.at(-1)) lines.push(speech.textContent!);
      }
      return lines;
    };
    return { session, renderer, shown };
  }

  // Scenario: No close-up on those overheard
  it("keeps the room's own view, and turns nobody to the player", async () => {
    // Side by side with the seated two, the player would be turned to instead of filmed close up.
    for (const seated of [undefined, 'stool-1']) {
      const { renderer, shown } = await start(fame(), seated === undefined ? {} : { seated });
      expect(await shown(7_000)).toEqual(fame().lines.map((line) => line.say));
      expect(renderer.calls.filter((c) => c.method === 'setCloseUp')).toEqual([]);
      expect(renderer.calls.filter((c) => c.method === 'face' && (c.toward === 'player' || c.hotspot === 'player'))).toEqual([]);
      container.remove();
    }
  });

  // Scenario: Chatter beside a finished chat
  it("waits until the player leaves a finished chat's drawer, then shows every line", async () => {
    const { session, shown } = await start(fame({ once: true }), { at: { x: -2.4, y: -1.85 } });
    session.dispatch({ type: 'activate', hotspot: 'regular-fox' as HotspotId });
    await shown(5_000);
    const drawer = container.querySelector<HTMLElement>('.dialogue')!;
    expect([drawer.hidden, session.state.talking]).toEqual([false, undefined]);
    await shown(20_000);
    expect(session.state.fired).toEqual([]);
    container.querySelector<HTMLButtonElement>('.dialogue-leave')!.click();
    expect(await shown(15_000)).toEqual(expect.arrayContaining(fame().lines.map((line) => line.say)));
    expect(session.state.fired).toEqual(['chatter:pub/fame']);
  });

  it('waits, unspent, while a panel the rules know nothing of is open', async () => {
    const { session, shown } = await start(fame({ once: true }), {});
    container.querySelector<HTMLButtonElement>('.feedback-open')!.click();
    expect(await shown(15_000)).toEqual([]);
    expect(session.state.fired).toEqual([]);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
    expect(await shown(7_000)).toEqual(fame().lines.map((line) => line.say));
    expect(session.state.fired).toEqual(['chatter:pub/fame']);
  });

  // Scenario: Chatter behind an online post
  it('waits until a post with a message goes, then shows every line', async () => {
    const BOB = 'bob-marrow' as CharacterId;
    const ELVIS = 'elvis-parsley' as CharacterId;
    const page = fame({ once: true, between: [BOB, ELVIS], lines: [{ by: BOB, say: 'My good side.' }, { by: ELVIS, say: 'Mine too.' }] });
    const band = [BOB, ELVIS].map((character) => ({ character, instrument: 'guitar' })) as unknown as GameState['band'];
    const { session, shown } = await start(page, { room: 'feed', at: { x: 1.7, y: -0.45 }, band }, 'feed');
    session.dispatch({ type: 'activate', hotspot: 'member-bob-marrow' as HotspotId });
    const post = container.querySelector<HTMLElement>('.post')!;
    for (let t = 0; t < 20_000 && post.hidden; t += 100) await shown(100);
    expect(post.hidden).toBe(false);
    while (!post.hidden) {
      expect(session.state.saying?.overheard).toBeUndefined();
      await shown(100);
    }
    expect(session.state.fired).toEqual([]);
    expect(await shown(8_000)).toEqual(page.lines.map((line) => line.say));
    expect(session.state.fired).toEqual(['chatter:feed/fame']);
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
