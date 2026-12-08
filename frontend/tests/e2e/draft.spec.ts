import { deflateRawSync } from 'node:zlib';
import { expect, test, SAVE_KEY } from './fixtures';
import { bundleProblem, conversation, game, stubDialogue, tuneStoryBundle } from './play';

// Acceptance tests for "Playing a draft" in openspec/specs/scenes/spec.md: Annie's Play button
// opens the game with the author's draft and where to start carried in the link's fragment.

type Json = Record<string, any>;

/** The page Annie opens: the draft's files (manifest, content, registry) and its start, in the fragment. */
function draftUrl(start: Json, edit?: (files: Json) => void): string {
  const bundle = tuneStoryBundle();
  const files: Json = { 'manifest.json': bundle.manifest };
  for (const [path, json] of Object.entries(bundle.json))
    if (!path.startsWith('characters/')) files[path] = structuredClone(json);
  edit?.(files);
  const packed = deflateRawSync(Buffer.from(JSON.stringify({ files, start }))).toString('base64url');
  return `/#draft=${packed}`;
}

test('Playing a cutscene from Annie', async ({ page }) => {
  // Requirement: Playing a draft. A draft played at a room's cutscene starts a new game in that
  // room and plays that cutscene, with its conditions met, past the title screen.
  test.slow();
  const said: string[] = [];
  await page.exposeFunction('heard', (line: string) => said.push(line));
  await page.addInitScript(() => {
    new MutationObserver(() => {
      const line = document.querySelector('#game')?.getAttribute('data-say');
      if (line) (window as unknown as { heard: (l: string) => void }).heard(line);
    }).observe(document, { attributes: true, subtree: true, attributeFilter: ['data-say'] });
  });
  await page.goto(
    draftUrl({ room: 'music-shop', cutscene: 1 }, (files) => {
      const shop = files['content/rooms/music-shop.json'];
      shop.onStart = [{ effects: [{ say: 'The first cutscene, not the one asked for.' }] }, ...shop.onStart];
    }),
  );
  await expect(game(page)).toHaveAttribute('data-scene', 'music-shop');
  await expect(page.getByRole('button', { name: 'New game' })).toBeHidden();
  await expect(game(page)).toHaveAttribute('data-say', 'Move! Some of us have a gig tonight.', { timeout: 20_000 });
  expect(said).not.toContain('The first cutscene, not the one asked for.');
});

test('Playing a conversation from Annie', async ({ page }) => {
  // Requirement: Playing a draft. A draft played at a conversation starts in its room with the
  // conversation open, and the room's cutscene does not run.
  await stubDialogue(page, () => ({ line: 'What can I get you?', options: [], ended: false }));
  await page.goto(draftUrl({ room: 'pub', talk: 'bartender' }));
  await expect(game(page)).toHaveAttribute('data-scene', 'pub', { timeout: 20_000 });
  // The 27 m pub, its crowd and props, takes seconds to load on CI's software rendering.
  await expect(conversation(page)).toContainText('What can I get you?', { timeout: 20_000 });
});

test('A draft leaves the save alone', async ({ page }) => {
  // Requirement: Playing a draft. Playing a draft never writes the player's save.
  await page.goto('/');
  await page.evaluate((key) => localStorage.removeItem(key), SAVE_KEY);
  // A new document: a change of fragment alone would not load the page again.
  await page.goto('about:blank');
  await page.goto(draftUrl({ room: 'coach-station' }));
  await expect(game(page)).toHaveAttribute('data-scene', 'coach-station');
  await page.waitForTimeout(1500);
  expect(await page.evaluate((key) => localStorage.getItem(key), SAVE_KEY)).toBeNull();
});

test('A draft that does not hold together', async ({ page }) => {
  // Requirement: Playing a draft. A draft that fails the content checks is refused with its
  // problems, as a bundle is, and a damaged link or an unknown start says so.
  await page.goto(
    draftUrl({ room: 'coach-station' }, (files) => {
      files['content/rooms/coach-station.json'].start = { x: -500, y: 10 };
    }),
  );
  await expect(bundleProblem(page)).toContainText('content/rooms/coach-station.json');
  await expect(game(page)).toBeHidden();

  await page.goto('about:blank');
  await page.goto(draftUrl({ room: 'nowhere' }));
  await expect(bundleProblem(page)).toContainText('"nowhere" is not a room of this game');

  await page.goto('about:blank');
  await page.goto(draftUrl({ room: 'pub', talk: 'nobody' }));
  await expect(bundleProblem(page)).toContainText('"nobody" is not a character of this game');

  await page.goto('about:blank');
  await page.goto('/#draft=not-a-draft');
  await expect(bundleProblem(page)).toContainText('damaged');
});
