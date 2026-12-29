import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { beatOf, lineHash, ONCE_MS, talkStyleOf } from '../../src/app/animation';
import { playGame } from '../../src/app/game';
import { GameSession } from '../../src/app/session';
import { type GameState, newGame, speechMs } from '../../src/domain';
import { FakeRenderer } from './fakes/renderer';
import { content, files } from './fixtures/content';
import { loadContent } from '../../src/content';
import type { DialogueTurn } from '../../src/domain';

// Character animation (models spec): the app tells the renderer the clip each character plays,
// from the session's events, and mirrors the player's as data-player-animation.

describe('character animation', () => {
  let container: HTMLElement;
  let renderer: FakeRenderer;
  let game: GameSession;

  async function start(
    state: GameState,
    c = content,
    turn: (reply: string | null) => Promise<DialogueTurn | null> = () => new Promise(() => {}),
    drawing = new FakeRenderer(),
  ) {
    container?.remove();
    container = document.createElement('div');
    document.body.append(container);
    renderer = drawing;
    game = new GameSession(c, state, { save: async () => {} });
    await playGame(container, game, renderer, { turn: (_character, reply) => turn(reply) });
  }

  beforeEach(async () => {
    vi.useFakeTimers();
    await start(newGame(content));
  });

  afterEach(() => {
    container.remove();
    vi.useRealTimers();
  });

  /** Runs frames, each its own task as in a browser, until the walk is over. */
  async function walk() {
    while (game.state.walk || game.state.cue) {
      renderer.step(100);
      await vi.advanceTimersByTimeAsync(0);
    }
  }

  /** The clips `who` was told to play, in order. */
  const played = (who = 'player') =>
    renderer.calls.flatMap((call) => (call.method === 'play' && call.who === who ? [call.clip] : []));

  it('walks while the player walks, and idles once they stop', async () => {
    expect(container.dataset.playerAnimation).toBe('idle');
    game.dispatch({ type: 'walk', to: { x: 900, y: 585 } });
    renderer.step(100);
    await vi.advanceTimersByTimeAsync(0);
    renderer.step(100);
    await vi.advanceTimersByTimeAsync(0);
    expect(played()).toEqual(['walk']);
    expect(container.dataset.playerAnimation).toBe('walk');
    await walk();
    expect(played()).toEqual(['walk', 'idle']);
    expect(container.dataset.playerAnimation).toBe('idle');
  });

  it('looks once at what it looks at, then talks for as long as the line is up, then idles', async () => {
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    await walk();
    expect(container.dataset.playerAnimation).toBe('look');
    await vi.advanceTimersByTimeAsync(ONCE_MS);
    expect(container.dataset.playerAnimation).toBe('talk');
    await vi.advanceTimersByTimeAsync(speechMs(game.state.saying!.line) - ONCE_MS - 1);
    expect(container.dataset.playerAnimation).toBe('talk');
    await vi.advanceTimersByTimeAsync(1);
    expect(played()).toEqual(['walk', 'look', 'talk', 'idle']);
  });

  it('plays pickup once on picking something up, then talks while its line is up, then idles', async () => {
    game.dispatch({ type: 'activate', hotspot: 'flyer' });
    await walk();
    expect(container.dataset.playerAnimation).toBe('pickup');
    await vi.advanceTimersByTimeAsync(ONCE_MS);
    expect(container.dataset.playerAnimation).toBe('talk');
    await vi.advanceTimersByTimeAsync(speechMs(game.state.saying!.line));
    expect(played()).toEqual(['walk', 'pickup', 'talk', 'idle']);
  });

  it('plays use once on an accepted use, then idles while a character says its line', async () => {
    await start({ ...newGame(content), room: 'pub' });
    game.dispatch({ type: 'select', item: 'guitar' });
    game.dispatch({ type: 'activate', hotspot: 'busker' });
    await walk();
    expect(container.dataset.playerAnimation).toBe('use');
    expect(played('busker')).toEqual(['talk']);
    await vi.advanceTimersByTimeAsync(ONCE_MS);
    expect(container.dataset.playerAnimation).toBe('idle');
    await vi.advanceTimersByTimeAsync(speechMs(game.state.saying!.line));
    expect(played('busker')).toEqual(['talk', 'idle']);
  });

  it('has the characters and the player talk in turn, each while their line is up', async () => {
    await start({ ...newGame(content), room: 'pub' });
    game.dispatch({ type: 'activate', hotspot: 'busker' });
    await walk();
    expect(played('busker')).toEqual(['talk']);
    expect(container.dataset.playerAnimation).toBe('look');
    await vi.advanceTimersByTimeAsync(ONCE_MS);
    expect(container.dataset.playerAnimation).toBe('idle');
    await vi.advanceTimersByTimeAsync(speechMs('Evening.') + speechMs('Any requests?') - ONCE_MS);
    // A talk loop for each of its lines (the fake renderer can't say it has others), then idle.
    expect(played('busker')).toEqual(['talk', 'talk', 'idle']);
    expect(container.dataset.playerAnimation).toBe('talk');
    await vi.advanceTimersByTimeAsync(speechMs('Not tonight.'));
    expect(played()).toEqual(['walk', 'look', 'idle', 'talk', 'idle']);
  });

  it('plays no use when the item is refused', async () => {
    game.dispatch({ type: 'select', item: 'guitar' });
    game.dispatch({ type: 'activate', hotspot: 'sign' });
    await walk();
    expect(played()).toEqual(['walk', 'talk']);
  });

  it('has a character listen in a conversation with them, walking away refused meanwhile', async () => {
    game.dispatch({ type: 'activate', hotspot: 'door' });
    await walk();
    game.dispatch({ type: 'activate', hotspot: 'bartender' });
    await walk();
    expect(played('bartender')).toEqual(['listen']);
    game.dispatch({ type: 'walk', to: { x: 600, y: 585 } });
    renderer.step(100);
    await vi.advanceTimersByTimeAsync(0);
    expect(played('bartender')).toEqual(['listen']);
  });

  it('has a character stop talking when the player leaves the conversation', async () => {
    game.dispatch({ type: 'activate', hotspot: 'door' });
    await walk();
    game.dispatch({ type: 'activate', hotspot: 'bartender' });
    await walk();
    container.querySelector<HTMLButtonElement>('.dialogue-leave')!.click();
    expect(played('bartender')).toEqual(['listen', 'idle']);

    game.dispatch({ type: 'activate', hotspot: 'bartender' });
    await walk();
    container.querySelector('.dialogue')!.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
    expect(played('bartender')).toEqual(['listen', 'idle', 'listen', 'idle']);
  });
  // Dialogue spec, "NPCs show how they feel" (#499).
  it("plays a line's gesture as the line starts, and shows its surprise only while it is up", async () => {
    const copy = structuredClone(files);
    const busker = copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'busker');
    busker.interactions.find((i: { verb: string }) => i.verb === 'look').effects[0] = { say: 'Evening.', by: 'busker', gesture: 'wave', mood: 'surprised' };
    const c = loadContent(copy);
    await start({ ...newGame(c), room: 'pub' }, c);
    game.dispatch({ type: 'activate', hotspot: 'busker' });
    await walk();
    const of = (who: string) => renderer.calls.filter((call) => 'who' in call && call.who === who && call.method !== 'play');
    expect(of('busker')).toEqual([
      { method: 'setTalking', who: 'busker', talking: true },
      { method: 'gesture', who: 'busker', clip: 'wave' },
      { method: 'setExpression', who: 'busker', expression: 'surprised' },
    ]);
    await vi.advanceTimersByTimeAsync(speechMs('Evening.'));
    expect(of('busker')).toContainEqual({ method: 'setExpression', who: 'busker', expression: 'neutral' });
  });

  it('has a character listen to the player in a chat, and talk with its mood while its own line is up', async () => {
    const answer: DialogueTurn = { line: 'Of course!', options: [], ended: false, mood: 'smug', gesture: null };
    const opening: DialogueTurn = { line: '', options: [{ text: 'A job?' }], ended: false };
    await start(newGame(content), content, async (reply) => (reply === null ? opening : answer));
    game.dispatch({ type: 'activate', hotspot: 'door' });
    await walk();
    game.dispatch({ type: 'activate', hotspot: 'bartender' });
    await walk();
    await vi.advanceTimersByTimeAsync(0);
    expect(played('bartender')).toEqual(['listen']);
    container.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
    await vi.advanceTimersByTimeAsync(0);
    expect(played('bartender')).toEqual(['listen', 'talk']);
    // An AI chat's line moves its mouth too.
    expect(renderer.calls).toContainEqual({ method: 'setTalking', who: 'bartender', talking: true });
    // Its mood's clip, over the beat "Of course" would have had.
    expect(renderer.calls).toContainEqual({ method: 'gesture', who: 'bartender', clip: 'smug' });
    await vi.advanceTimersByTimeAsync(speechMs('Of course!'));
    expect(played('bartender')).toEqual(['listen', 'talk', 'listen']);
  });

  it('gives a line with no gesture of its own a beat: a nod, a headshake, sometimes a shrug', () => {
    expect(beatOf('Yes, kid.')).toBe('nod');
    expect(beatOf('Of course.')).toBe('nod');
    expect(beatOf('No way.')).toBe('headshake');
    expect(beatOf('Nobody plays here.')).toBeNull();
    expect(beatOf('The usual.')).toBeNull();
    const questions = ['Who?', 'What?', 'Why?', 'Where to?', 'A job?', 'Again?', 'Really?', 'Now?', 'Tonight?', 'Which one?'];
    for (const q of questions) expect(beatOf(q)).toBe(lineHash(q) % 10 < 3 ? 'shrug' : null);
    expect(lineHash('Who?')).toBe(lineHash('Who?'));
  });
  it('says lines with the talk loops its model has, varied by line, and an exclamation with talk_c', async () => {
    // A model with every clip: the renderer can tell how long each lasts.
    const full = Object.assign(new FakeRenderer(), { clipTiming: () => ({ ms: ONCE_MS, contactMs: null }) });
    const copy = structuredClone(files);
    const busker = copy['content/rooms/pub.json'].hotspots.find((h: { id: string }) => h.id === 'busker');
    const said = ['Evening.', 'Any requests?', 'Lovely night.', 'The usual set.', 'Quiet in here!'];
    busker.interactions.find((i: { verb: string }) => i.verb === 'look').effects = said.map((say) => ({ say, by: 'busker' }));
    const c = loadContent(copy);
    await start({ ...newGame(c), room: 'pub' }, c, undefined, full);
    game.dispatch({ type: 'activate', hotspot: 'busker' });
    await walk();
    await vi.advanceTimersByTimeAsync(said.reduce((ms, line) => ms + speechMs(line), 0));
    const talks = played('busker').filter((clip) => clip !== 'idle');
    expect(talks).toHaveLength(said.length);
    expect(new Set(talks.slice(0, 4)).size).toBeGreaterThan(1);
    expect(talks.every((clip) => ['talk', 'talk_b', 'talk_c'].includes(clip))).toBe(true);
    expect(talks[4]).toBe('talk_c');
  });

  it('gives distinct Punland characters their own personality talk styles when supported', async () => {
    expect(talkStyleOf('cop')).toBe('deadpan');
    expect(talkStyleOf('mayor')).toBe('grand');
    expect(talkStyleOf('bartender')).toBe('warm');
    expect(talkStyleOf('sheryl-caw')).toBe('cool');
    expect(talkStyleOf('player')).toBe('nervous');

    const full = Object.assign(new FakeRenderer(), { clipTiming: () => ({ ms: ONCE_MS, contactMs: null }) });
    const answer: DialogueTurn = { line: 'Move along.', options: [], ended: false };
    const opening: DialogueTurn = { line: '', options: [{ text: 'Hello' }], ended: false };
    await start(newGame(content), content, async (reply) => (reply === null ? opening : answer), full);
    game.dispatch({ type: 'activate', hotspot: 'door' });
    await walk();
    game.dispatch({ type: 'activate', hotspot: 'bartender' });
    await walk();
    await vi.advanceTimersByTimeAsync(0);
    container.querySelector<HTMLButtonElement>('.dialogue-options button')!.click();
    await vi.advanceTimersByTimeAsync(0);
    // Bartender uses the warm talk style pool (talk_warm / talk_b / talk).
    const bartenderClips = played('bartender').filter((c) => c !== 'listen' && c !== 'idle');
    expect(bartenderClips.length).toBe(1);
    expect(['talk_warm', 'talk_b', 'talk']).toContain(bartenderClips[0]);
  });

});
