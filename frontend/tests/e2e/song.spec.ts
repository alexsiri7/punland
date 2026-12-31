import type { Page } from '@playwright/test';
import { validateContent } from '../../src/content/validate';
import { SONG_QUALITY_FACTOR } from '../../src/domain';
import { expect, SAVE_KEY, test } from './fixtures';
import {
  bundleUrl,
  clickHotspot,
  content,
  continueGame,
  game,
  hotspot,
  hotspotNamed,
  inventoryItem,
  knowledgeIn,
  memoryNamed,
  seedSave,
  serveBundle,
  tuneStoryBundle,
  useItemOn,
} from './play';

// Acceptance tests for openspec/specs/worlds/spec.md, "A song from the dream": the dream plays the
// same in every act. The cat writes in the songbook, three memories he has made stand in the dream,
// he adds three to the song, and the song composed from them, by the AI or without it by the game,
// is the one he sings on the stage.

/** The Act 1 memories the cat has made by the night the dog sang his song, by name in the dream. */
const MEMORIES = [memoryNamed('mem-coach'), memoryNamed('mem-last-string'), memoryNamed('mem-stolen-song')];

/** In the dream the night the dog sang the cat's song, writing in the songbook. */
async function dreaming(page: Page): Promise<void> {
  await seedSave(page, {
    room: 'dream',
    act: '1',
    goals: [],
    stats: content.newStats,
    flags: { 'dream-open': true, 'dog-sang-first': true, 'crows-agreed': true },
    known: ['mem-coach', 'mem-last-string', 'mem-stolen-song'],
    journey: { left: { street: { room: 'bathroom' } }, gathered: ['same-song'] },
    // By the songbook, just behind where the cat comes into the dream.
    at: { x: -2.16, z: -0.68 },
  });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-cue', 'off', { timeout: 30_000 });
  await clickHotspot(page, hotspotNamed('dream', 'songbook'));
  await expect(game(page)).toHaveAttribute('data-song', 'picking', { timeout: 30_000 });
}

/** Adds the three memories to the song: the third asks for it. */
async function addThree(page: Page): Promise<void> {
  const song = page.getByRole('region', { name: 'Your song' });
  for (const name of MEMORIES) {
    await clickHotspot(page, name);
    await song.getByRole('button', { name: 'Add to the song' }).click();
  }
}

test('The song is composed from the picks', async ({ page }) => {
  // Requirement: A song from the dream. In Act 1, as in every act, the cat writes in the
  // songbook; the memories he has made stand in the dream, he adds three, the AI composes the
  // song from them, and he sings it.
  test.slow();
  await page.addInitScript(() => localStorage.setItem('punland.characterAi', 'server'));
  const asked: { memories: { id: string }[] }[] = [];
  await page.route('**/song/compose', (route) => {
    asked.push(route.request().postDataJSON());
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ lines: ['A coach took me along', 'a string snapped in my song', 'a dog sang it wrong', 'but I sing it strong'], score: 4 }),
    });
  });
  await dreaming(page);
  await addThree(page);
  await expect(game(page)).toHaveAttribute('data-song', 'sung', { timeout: 30_000 });
  expect(asked.map((body) => body.memories.map((m) => m.id))).toEqual([['mem-coach', 'mem-last-string', 'mem-stolen-song']]);
  await expect(game(page)).toHaveAttribute('data-say', '"A coach took me along / a string snapped in my song"', { timeout: 30_000 });
  await expect(inventoryItem(page, content.ownSong)).toBeAttached({ timeout: 30_000 });
  await page.screenshot({ path: test.info().outputPath('dream-sung.png') });
});

test('The cat ponders while the song is written', async ({ page }) => {
  // Requirement: A song from the dream. Once the three memories are in, the cat is seen working
  // on the song, thinking over his head, until it comes back and he sings it.
  test.slow();
  await page.addInitScript(() => localStorage.setItem('punland.characterAi', 'server'));
  let answer: () => void = () => {};
  const answered = new Promise<void>((resolve) => (answer = resolve));
  await page.route('**/song/compose', async (route) => {
    await answered;
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ lines: ['A coach took me along', 'a string snapped in my song', 'a dog sang it wrong', 'but I sing it strong'], score: 4 }),
    });
  });
  await dreaming(page);
  await addThree(page);
  const thought = page.locator('.speech.speech-pondering');
  await expect(thought).toBeVisible({ timeout: 30_000 });
  await expect(thought).toHaveText(`${knowledgeIn('mem-coach').memory.name}…`, { timeout: 10_000 });
  await expect(game(page)).toHaveAttribute('data-player-animation', 'curious');
  await page.screenshot({ path: test.info().outputPath('dream-pondering.png') });
  answer();
  await expect(game(page)).toHaveAttribute('data-say', '"A coach took me along / a string snapped in my song"', { timeout: 30_000 });
  await expect(thought).toHaveCount(0);
});

test('Without the AI, the game composes the song', async ({ page }) => {
  // Requirement: A song from the dream. With no song from the AI, the game composes one from the
  // memories' own lines, and the story goes on.
  test.slow();
  // The backend's answer with no song from the model (its budget spent, or the model down).
  await page.route('**/song/compose', (route) =>
    route.fulfill({ status: 200, contentType: 'application/json', body: '{"lines":null}' }),
  );
  await dreaming(page);
  await addThree(page);
  await expect(game(page)).toHaveAttribute('data-song', 'sung', { timeout: 30_000 });
  await expect(inventoryItem(page, content.ownSong)).toBeAttached({ timeout: 30_000 });
});

test('The dreamed song is sung on the stage', async ({ page }) => {
  // Requirement: A song from the dream. On the stage the cat sings the song he composed.
  test.slow();
  await seedSave(page, {
    room: 'holding-pen',
    act: '1',
    goals: [],
    stats: content.newStats,
    flags: { 'dream-open': true, 'dog-sang-first': true, 'crows-agreed': true, 'wrote-song': true },
    journey: { left: {}, gathered: ['same-song'] },
    inventory: { items: ['guitar', 'own-song'], pickedUp: [] },
    song: { picks: ['rival', 'song-master', 'coach', 'guitar'], lines: ['Line one of mine', 'line two of mine'] },
  });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-cue', 'off');
  await useItemOn(page, content.ownSong, hotspotNamed('holding-pen', 'stage'));
  await expect(game(page)).toHaveAttribute('data-say', '"Line one of mine / line two of mine"', { timeout: 60_000 });
});

/** Tune Story bundle extended with schema 1.48 memories, `lyrics` hidden stat, and a `write` action in the flat. */
function memoriesBundle() {
  const bundle = tuneStoryBundle();
  bundle.manifest = { ...bundle.manifest, game: 'memories-song', name: 'Tune Story Memories' };
  const stats = bundle.json['content/stats.json'] as { stats: Record<string, unknown>[] };
  if (!stats.stats.some((stat) => stat.id === 'lyrics')) stats.stats.push({ id: 'lyrics', name: 'Lyrics', start: 0, hidden: true });

  const knowledge = bundle.json['content/knowledge.json'] as { questions: unknown[]; knowledge: Record<string, unknown>[] };
  // These memories in place of the story's own of the same ids.
  const mine = ['mem-coach', 'mem-crows', 'mem-guitar', 'mem-milk'];
  knowledge.knowledge = knowledge.knowledge.filter((k) => !mine.includes(k.id as string));
  knowledge.knowledge.push(
    {
      id: 'mem-coach',
      fact: 'Paws arrived in Punland on a rattling night coach.',
      memory: {
        name: 'The night coach',
        model: 'object/coach',
        reminisce: 'That rattling coach from Literal Village.',
        line: 'Got off the night coach with a tune.',
        tags: ['arrival', 'home'],
      },
    },
    {
      id: 'mem-crows',
      fact: 'The three crows turned Paws away at the pub.',
      memory: {
        name: 'The three crows',
        model: 'character/sheryl-caw',
        reminisce: 'Three crows staring from the stage.',
        line: 'Three crows told a stray cat to wait.',
        tags: ['arrival', 'crows'],
      },
    },
    {
      id: 'mem-guitar',
      fact: 'A guitar string snapped before the audition.',
      memory: {
        name: 'Broken guitar',
        model: 'object/broken-guitar',
        reminisce: 'One snapped string before my turn.',
        line: 'Five strings left on a beat-up guitar.',
        tags: ['arrival', 'guitar'],
      },
    },
    {
      id: 'mem-milk',
      fact: 'The bartender poured a quiet glass of milk after closing.',
      memory: {
        name: 'Glass of milk',
        model: 'object/glass-of-milk',
        reminisce: 'Warm milk after closing time.',
        line: 'A quiet glass of milk at closing time.',
        tags: ['quiet'],
      },
    },
  );

  const dream = bundle.json['content/rooms/dream.json'] as { onStart: Record<string, unknown>[] };
  dream.onStart = [
    {
      effects: [
        {
          compose: 3,
          memories: true,
          quality: 'lyrics',
          spots: [
            { x: -2.58, z: -2.02 },
            { x: -0.65, z: -2.72 },
            { x: 1.35, z: -2.35 },
            { x: -1.45, z: -1.35 },
          ],
        },
        { sing: 'Fallback tune.' },
        { set: 'wrote-memory-song', to: true },
        { goBack: true },
      ],
    },
  ];

  const flat = bundle.json['content/rooms/flat.json'] as { hotspots: Record<string, unknown>[] };
  flat.hotspots.push({
    id: 'write-desk',
    name: 'Songwriting spot',
    verb: 'Write at',
    target: { entity: 'guitar', at: { x: 0.38, z: -1.03 } },
    walkTo: { x: 0.38, z: -1.03 },
    interactions: [{ verb: 'write', effects: [{ goTo: 'dream' }] }],
  });

  expect(validateContent(bundle.json)).toEqual([]);
  return bundle;
}

const savedLyrics = (page: Page) =>
  page.evaluate((key) => JSON.parse(localStorage.getItem(key) ?? 'null')?.stats?.lyrics, SAVE_KEY);

async function continueBundle(page: Page, name: string): Promise<void> {
  await page.goto(bundleUrl(name));
  await page.getByRole('button', { name: 'Continue' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', /\S/, { timeout: 30_000 });
}

test('Writing a song from memories: reminisce, Add to the song, and AI coherence score', async ({ page }) => {
  // Requirement: A song from the dream + Song quality from memory coherence (#543, #544, schema 1.48).
  test.slow();
  await page.addInitScript(() => localStorage.setItem('punland.characterAi', 'server'));
  const asked: { memories: { id: string; fact: string; reminisce: string }[] }[] = [];
  await page.route('**/song/compose', (route) => {
    asked.push(route.request().postDataJSON());
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        lines: [
          'Night coach rolled me into town',
          'three crows tried to shut me down',
          'snapped a string before the show',
          'still my song is good to go',
        ],
        score: 4,
      }),
    });
  });

  await serveBundle(page, 'memories-song', memoriesBundle());
  await seedSave(page, {
    gameId: 'memories-song',
    room: 'dream',
    act: '1',
    goals: [],
    stats: { ...content.newStats, lyrics: 0 },
    flags: { 'dream-open': true },
    known: ['mem-coach', 'mem-crows', 'mem-guitar'],
    journey: { left: { street: { room: 'flat' } }, gathered: [] },
  });
  await continueBundle(page, 'memories-song');
  await expect(game(page)).toHaveAttribute('data-song', 'picking', { timeout: 30_000 });

  // Three learned memories appear; the unlearned fourth does not.
  await expect(hotspot(page, /^the night coach$/i)).toHaveCount(1);
  await expect(hotspot(page, /^the three crows$/i)).toHaveCount(1);
  await expect(hotspot(page, /^broken guitar$/i)).toHaveCount(1);
  await expect(hotspot(page, /^glass of milk$/i)).toHaveCount(0);

  const song = page.getByRole('region', { name: 'Your song' });
  // Clicking a memory makes Paws reminisce without adding it to the song.
  await clickHotspot(page, /^the night coach$/i);
  await expect(game(page)).toHaveAttribute('data-say', 'That rattling coach from Literal Village.');
  await expect(hotspot(page, /^the night coach$/i)).toHaveAttribute('aria-pressed', 'false');
  await expect(song.getByRole('button', { name: 'Add to the song' })).toBeVisible();

  // Add, screenshot the dream UI, remove before the 3rd, then add all three.
  await song.getByRole('button', { name: 'Add to the song' }).click();
  await expect(hotspot(page, /^the night coach$/i)).toHaveAttribute('aria-pressed', 'true');
  await expect(song.getByRole('button', { name: 'Remove from the song' })).toBeVisible();
  await page.screenshot({ path: test.info().outputPath('memories-dream.png') });

  await song.getByRole('button', { name: 'Remove from the song' }).click();
  await expect(hotspot(page, /^the night coach$/i)).toHaveAttribute('aria-pressed', 'false');
  await song.getByRole('button', { name: 'Add to the song' }).click();

  await clickHotspot(page, /^the three crows$/i);
  await expect(game(page)).toHaveAttribute('data-say', 'Three crows staring from the stage.');
  await song.getByRole('button', { name: 'Add to the song' }).click();

  await clickHotspot(page, /^broken guitar$/i);
  await expect(game(page)).toHaveAttribute('data-say', 'One snapped string before my turn.');
  await song.getByRole('button', { name: 'Add to the song' }).click();

  await expect(game(page)).toHaveAttribute('data-song', 'sung', { timeout: 30_000 });
  expect(asked).toHaveLength(1);
  expect(asked[0]!.memories.map((m) => m.id)).toEqual(['mem-coach', 'mem-crows', 'mem-guitar']);
  expect(asked[0]!.memories[0]!.fact).toContain('night coach');
  await expect(game(page)).toHaveAttribute(
    'data-say',
    '"Night coach rolled me into town / three crows tried to shut me down"',
    { timeout: 30_000 },
  );
  // Saved once the song has been sung to its end.
  await expect.poll(() => savedLyrics(page), { timeout: 30_000 }).toBe(4 * SONG_QUALITY_FACTOR);
});

test('Without the AI or on malformed score, memories compose deterministically with lines and tags', async ({ page }) => {
  // Requirement: Song quality from memory coherence (#544). Out-of-range score falls back to
  // authored lines and deterministic affinity-tag score (all 3 share "arrival" -> score 5).
  test.slow();
  await page.route('**/song/compose', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ lines: ['Ignored', 'lines', 'from', 'bad score'], score: 99 }),
    }),
  );

  await serveBundle(page, 'memories-song', memoriesBundle());
  await seedSave(page, {
    gameId: 'memories-song',
    room: 'dream',
    act: '1',
    goals: [],
    stats: { ...content.newStats, lyrics: 0 },
    flags: { 'dream-open': true },
    known: ['mem-coach', 'mem-crows', 'mem-guitar'],
    journey: { left: { street: { room: 'flat' } }, gathered: [] },
  });
  await continueBundle(page, 'memories-song');
  await expect(game(page)).toHaveAttribute('data-song', 'picking', { timeout: 30_000 });

  const song = page.getByRole('region', { name: 'Your song' });
  for (const name of [/^the night coach$/i, /^the three crows$/i, /^broken guitar$/i]) {
    await clickHotspot(page, name);
    await song.getByRole('button', { name: 'Add to the song' }).click();
  }

  await expect(game(page)).toHaveAttribute('data-song', 'sung', { timeout: 30_000 });
  await expect(game(page)).toHaveAttribute(
    'data-say',
    '"Got off the night coach with a tune. / Three crows told a stray cat to wait."',
    { timeout: 30_000 },
  );
  // Saved once the song has been sung to its end.
  await expect.poll(() => savedLyrics(page), { timeout: 30_000 }).toBe(5 * SONG_QUALITY_FACTOR);
});

test('Act 2 write action opens the dream, reuses memories, and repeat sets add nothing', async ({ page }) => {
  // Requirement: A song from the dream + Song quality (#543, #544). A write action at Paws's place
  // to stay opens the dream in Act 2, memories are reusable, and repeating the exact same 3 adds 0.
  test.slow();
  await page.addInitScript(() => localStorage.setItem('punland.characterAi', 'server'));
  let calls = 0;
  await page.route('**/song/compose', (route) => {
    calls += 1;
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        lines: [`Song ${calls} line A`, `Song ${calls} line B`, `Song ${calls} line C`, `Song ${calls} line D`],
        score: calls === 1 ? 4 : 5,
      }),
    });
  });

  await serveBundle(page, 'memories-song', memoriesBundle());
  await seedSave(page, {
    gameId: 'memories-song',
    room: 'flat',
    act: '2',
    goals: [],
    stats: { ...content.newStats, lyrics: 0 },
    flags: { 'song-lesson': true, 'dream-open': true },
    known: ['mem-coach', 'mem-crows', 'mem-guitar', 'mem-milk'],
    journey: { left: {}, gathered: [] },
  });
  await continueBundle(page, 'memories-song');
  await expect(game(page)).toHaveAttribute('data-scene', 'flat', { timeout: 30_000 });

  // First song via the "write" action -> opens dream -> composes -> returns to flat.
  await clickHotspot(page, /^songwriting spot$/i);
  await expect(game(page)).toHaveAttribute('data-scene', 'dream', { timeout: 30_000 });
  await expect(game(page)).toHaveAttribute('data-song', 'picking', { timeout: 30_000 });

  const song = page.getByRole('region', { name: 'Your song' });
  for (const name of [/^the night coach$/i, /^the three crows$/i, /^broken guitar$/i]) {
    await clickHotspot(page, name);
    await song.getByRole('button', { name: 'Add to the song' }).click();
  }
  await expect(game(page)).toHaveAttribute('data-scene', 'flat', { timeout: 60_000 });
  await expect.poll(() => savedLyrics(page)).toBe(4 * SONG_QUALITY_FACTOR);

  // Second song via "write" again -> same three memories reused in a different order -> +0 lyrics.
  await clickHotspot(page, /^songwriting spot$/i);
  await expect(game(page)).toHaveAttribute('data-scene', 'dream', { timeout: 30_000 });
  await expect(game(page)).toHaveAttribute('data-song', 'picking', { timeout: 30_000 });
  for (const name of [/^broken guitar$/i, /^the night coach$/i, /^the three crows$/i]) {
    await clickHotspot(page, name);
    await song.getByRole('button', { name: 'Add to the song' }).click();
  }
  await expect(game(page)).toHaveAttribute('data-scene', 'flat', { timeout: 60_000 });
  expect(calls).toBe(2);
  await expect.poll(() => savedLyrics(page)).toBe(4 * SONG_QUALITY_FACTOR);
});
