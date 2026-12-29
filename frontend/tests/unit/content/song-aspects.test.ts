import { describe, expect, it } from 'vitest';
import { loadContent, validateContent } from '../../../src/content';
import {
  dreamSongReaction,
  FEELINGS,
  type GameState,
  learnedAspects,
  LISTENERS,
  memoryAspects,
  memoryGlow,
  memorySongPicks,
  newGame,
  SONG_QUALITY_FACTOR,
  songFit,
  songMasterCritique,
} from '../../../src/domain';
import { sceneView, playGame } from '../../../src/app/game';
import { GameSession } from '../../../src/app/session';
import { feelingGlow } from '../../../src/presentation/theme';
import { createSongSheet } from '../../../src/presentation/ui/song';
import { apply } from '../../../src/rules';
import { FakeRenderer } from '../fakes/renderer';
import { files } from '../fixtures/content';

// Worlds spec, "The three aspects of a song" (schema 1.109).

const content = loadContent();
const ALL = ['song-topic', 'song-feeling', 'song-listener'];
const GUITAR = ['mem-coach', 'mem-last-string', 'mem-mayor'];

/** The story's memories. */
const memories = Object.values(content.knowledge).filter((k) => k.memory !== undefined);

/** Every three of `ids`. */
function threes(ids: readonly string[]): string[][] {
  return ids.flatMap((a, i) => ids.slice(i + 1).flatMap((b, j) => ids.slice(i + j + 2).map((c) => [a, b, c])));
}

describe('the three aspects of a song', () => {
  it('The dream shows only what the player has learned to weigh', () => {
    expect(memoryAspects(content, [], 'mem-coach')).toEqual([{ aspect: 'topic' }, { aspect: 'feeling' }, { aspect: 'listener' }]);
    expect(memoryAspects(content, ['song-topic'], 'mem-coach')[0]).toEqual({ aspect: 'topic', value: 'The guitar', picture: 'topic-the-guitar' });
    expect(memoryAspects(content, ALL, 'mem-coach').map((r) => r.value)).toEqual(['The guitar', 'Hopeful', 'The crowd']);
    expect(memoryGlow(content, ['song-topic'], 'mem-coach')).toBeUndefined();
    expect(memoryGlow(content, ['song-feeling'], 'mem-coach')).toBe('hopeful');
  });

  it('An aspect no knowledge teaches is always seen', () => {
    const knowledge = Object.fromEntries(Object.entries(content.knowledge).filter(([, k]) => k.aspect !== 'listener'));
    expect([...learnedAspects({ ...content, knowledge }, [])]).toEqual(['listener']);
  });

  it('The best song has one topic, three feelings and one listener', () => {
    expect(songFit(content, GUITAR)).toEqual({ topic: 3, feelings: true, listener: true, score: 5 });
    // The guitar for one person among songs for the crowd.
    expect(songFit(content, ['mem-coach', 'mem-last-string', 'mem-jimi-axe'])).toMatchObject({ topic: 3, listener: false, score: 4 });
    // The last string and the stolen song are both angry.
    expect(songFit(content, ['mem-coach', 'mem-last-string', 'mem-stolen-song'])).toMatchObject({ topic: 2, feelings: false, score: 3 });
    expect(songFit(content, [...GUITAR].reverse())?.score).toBe(5);
  });

  it('Every memory has all three aspects, and each act has a best song to find', () => {
    expect(memories.length).toBeGreaterThan(20);
    for (const k of memories) expect(memoryAspects(content, ALL, k.id).every((r) => r.value), k.id).toBe(true);
    const best = (ids: string[]) => threes(ids).filter((picks) => songFit(content, picks)!.score === 5);
    expect(best(['mem-coach', 'mem-map', 'mem-crows', 'mem-last-string', 'mem-mayor', 'mem-stolen-song'])).toEqual([GUITAR]);
    expect(best(['mem-map', 'mem-first-show', 'mem-milk', 'mem-closing-up', 'mem-first-follower']).length).toBeGreaterThan(0);
    expect(best(['mem-glasses', 'mem-time-out', 'mem-detectives', 'mem-stormed-out', 'mem-lost-him', 'mem-old-songs']).length).toBeGreaterThan(0);
  });

  it('The game scores the song by the aspects, whatever the model makes of it', () => {
    const state: GameState = {
      ...newGame(content),
      room: 'dream',
      known: GUITAR,
      composing: { need: 3, candidates: GUITAR, picks: GUITAR, effects: [], hotspot: null, asked: true, memories: true, quality: 'lyrics' as never },
    };
    const { state: sung } = apply(content, state, { type: 'songComposed', lines: ['a', 'b', 'c', 'd'], score: 1, reason: 'They clash.' });
    expect(sung.song).toMatchObject({ score: 5, source: 'model', lines: ['a', 'b', 'c', 'd'] });
    expect(sung.song!.reason).not.toContain('clash');
    expect(sung.stats.lyrics! - (state.stats.lyrics ?? 0)).toBe(5 * SONG_QUALITY_FACTOR);
  });

  it('Without the model the song is still scored by its aspects', () => {
    const picks = ['mem-coach', 'mem-last-string', 'mem-jimi-axe'];
    const state: GameState = {
      ...newGame(content),
      room: 'dream',
      known: picks,
      composing: { need: 3, candidates: picks, picks, effects: [], hotspot: null, asked: true, memories: true, quality: 'lyrics' as never },
    };
    const { state: sung } = apply(content, state, { type: 'songComposed', lines: null });
    expect(sung.song).toMatchObject({ score: 4, source: 'fallback' });
    expect(sung.song!.lines.length).toBeGreaterThan(0);
  });

  it('Every topic, feeling and listener has a picture of its own', () => {
    const files = import.meta.glob('../../../public/pictures/song/*.svg', { eager: true, query: '?raw', import: 'default' }) as Record<string, string>;
    const drawn = (picture: string) => files[`../../../public/pictures/song/${picture}.svg`];
    const used = memories.flatMap((k) => memoryAspects(content, ALL, k.id).map((r) => r.picture!));
    const every = new Set([...used, ...FEELINGS.map((f) => `feeling-${f}`), ...LISTENERS.map((l) => `listener-${l}`)]);
    for (const picture of every) expect(drawn(picture), picture).toContain('<svg');
    expect(new Set([...every].map(drawn)).size).toBe(every.size);
  });

  it('The card shows a picture of what is learned and a "?" for the rest', () => {
    const rows = (known: string[]) => {
      const state: GameState = {
        ...newGame(content),
        room: 'dream',
        known: [...GUITAR, ...known],
        composing: { need: 3, candidates: GUITAR, picks: [], focused: 'mem-coach', effects: [], hotspot: null, memories: true },
      };
      const session = new GameSession(content, state, { save: async () => {} });
      const { element } = createSongSheet(document, session, { turn: async () => null });
      return [...element.querySelectorAll('[data-aspect]')].map((e) => e.querySelector('img')?.getAttribute('src') ?? e.textContent);
    };
    expect(rows([])).toEqual(['?', '?', '?']);
    expect(rows(['song-topic'])).toEqual(['pictures/song/topic-the-guitar.svg', '?', '?']);
    expect(rows(ALL)).toEqual(['topic-the-guitar', 'feeling-hopeful', 'listener-crowd'].map((p) => `pictures/song/${p}.svg`));
  });

  it('A memory glows in how it felt, also when that is learned with the dream already in view', async () => {
    const dreaming = (known: string[]) =>
      new GameSession(content, { ...newGame(content), act: '3', room: 'dream', flags: { ...newGame(content).flags, 'act3-dreaming': true }, known: [...GUITAR, ...known] } as GameState, { save: async () => {} });
    const glow = (session: GameSession) => sceneView(session).entities.find((e) => e.hotspot === 'memory:mem-coach');
    expect(glow(dreaming(['song-topic']))).not.toHaveProperty('glow');
    expect(glow(dreaming(ALL))).toHaveProperty('glow', feelingGlow.hopeful);

    const session = dreaming(['song-topic']);
    const renderer = new FakeRenderer();
    await playGame(document.body.appendChild(document.createElement('div')), session, renderer, { turn: async () => null });
    const book = session.content.rooms.dream!.hotspots.find((h) => JSON.stringify(h.interactions).includes('"learn":"song-feeling"'))!;
    // Past the dream's opening lines, then to the book.
    for (let i = 0; i < 900 && !session.state.known?.includes('song-feeling' as never); i++) {
      if (i % 60 === 0) session.dispatch({ type: 'activate', hotspot: book.id });
      session.dispatch({ type: 'tick', dtMs: 100 });
    }
    expect(renderer.calls).toContainEqual({ method: 'setGlow', hotspot: 'memory:mem-coach', color: feelingGlow.hopeful });
  });

  it('The Song Master names what is weakest and never the memory to use instead', () => {
    const said = (picks: string[]) =>
      songMasterCritique(content, { act: '2', known: memories.map((k) => k.id), song: { picks, memories: picks, lines: ['x'], score: songFit(content, picks)!.score } });
    for (const picks of threes(memories.map((k) => k.id as string))) {
      const line = said(picks);
      expect(line).not.toMatch(/\d|undefined|excellent/);
      for (const k of memories) if (!picks.includes(k.id)) expect(line).not.toContain(`"${k.memory!.name}"`);
    }
    expect(said(['mem-coach', 'mem-mayor', 'mem-milk'])).toContain(`"${content.knowledge['mem-milk']!.memory!.name}" is the neighbour`);
    expect(said(['mem-coach', 'mem-last-string', 'mem-jimi-axe'])).toMatch(/who are you singing it to/);
    expect(dreamSongReaction(content, { picks: GUITAR, memories: GUITAR, lines: ['x'], score: 5 })).toMatch(/clicked into one song/);
  });

  it('sends the aspects with the memories, for the lyrics', () => {
    expect(memorySongPicks(content, ['mem-coach'])[0]).toMatchObject({
      topic: content.knowledge['mem-coach']!.memory!.topic,
      feeling: 'hopeful',
      listener: 'crowd',
    });
  });

  it('refuses a memory with only some of the aspects, and one of an unknown feeling', () => {
    const problems = (change: (memory: Record<string, unknown>) => void) => {
      const memory: Record<string, unknown> = { ...content.knowledge['mem-coach']!.memory, model: 'object/guitar' };
      change(memory);
      const copy = { ...structuredClone(files), 'content/knowledge.json': { questions: [], knowledge: [{ id: 'm', fact: 'F', memory }] } };
      return validateContent(copy).map((i) => i.message);
    };
    expect(problems(() => {})).toEqual([]);
    expect(problems((m) => delete m.listener)).toEqual(['needs a topic, a feeling and a listener, or none of them']);
    expect(problems((m) => (m.feeling = 'peckish')).join()).toContain('must be one of "hopeful"');
  });
});

describe('who teaches the aspects', () => {
  const songs = ['song-topic', 'song-feeling', 'song-listener'];
  const learns = (effects: readonly object[]) => effects.flatMap((e) => ('learn' in e && songs.includes(e.learn as string) ? [e.learn] : []));

  it('The Song Master teaches the topic in his lesson, and the row at the end of Act 2 the rest', () => {
    const scenes = content.rooms.flat!.onStart!.map((r) => learns(r.effects)).filter((l) => l.length > 0);
    expect(scenes).toEqual(expect.arrayContaining([['song-topic'], ['song-feeling', 'song-listener']]));
    expect(scenes).toHaveLength(2);
  });

  it('A save from before the aspects has the topic by its next song, and all three from Act 3 on', () => {
    const book = content.rooms.dream!.hotspots.find((h) => h.id === 'songbook')!;
    const byAct = book.interactions.filter((i) => i.effects.some((e) => 'compose' in e)).map((i) => [JSON.stringify(i.when), learns(i.effects)]);
    expect(byAct).toHaveLength(3);
    for (const [when, learned] of byAct) expect(learned).toEqual((when as string).includes('"act":"3"') ? songs : ['song-topic']);
  });

  it('Nina teaches the listener when asked, after the lesson', () => {
    const trigger = content.characters.bartender!.triggers!.find((t) => t.id === 'song-listener')!;
    expect(trigger.ask).toBeTruthy();
    expect(trigger.onFire[0]!.effects).toEqual([{ learn: 'song-listener' }]);
  });

  it('The Song Master teaches the feelings the first time they meet in the Co-op', () => {
    const lessons = content.rooms['co-op']!.onStart!.filter((r) => r.effects.some((e) => 'learn' in e && e.learn === 'song-feeling'));
    expect(lessons).toHaveLength(1);
    expect(lessons[0]!.when).toContainEqual({ not: { known: 'song-feeling' } });
  });
});
