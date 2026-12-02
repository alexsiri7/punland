import type { Page } from '@playwright/test';
import { validateContent } from '../../src/content/validate';
import { SAVE_KEY } from '../../src/services/save';
import { expect, test } from './fixtures';
import {
  type Bundle,
  SUPPORTED_SCHEMA,
  bundleProblem,
  bundleUrl,
  clickHotspot,
  content,
  conversation,
  enterPub,
  game,
  manifest,
  newGame,
  playerPosition,
  seedSave,
  serveBundle,
  stubDialogue,
  toOutsidePub,
  tuneStoryBundle,
} from './play';

// Acceptance tests for openspec/specs/bundle-loading/spec.md (spec change #141, built in #143);
// the interface they play through is in play.ts. The first test is not a scenario: it checks the
// bundles the scenarios serve.

type Json = Record<string, any>;

/**
 * A small second game, The Lighthouse: one world, one room on the jetty with a tide table to
 * look at and its keeper to talk to. Its room is laid out on the coach station's scene model, whose bytes it serves as
 * its own, so its floor and its hit_board node are real. `edit` changes its files before the
 * manifest lists them; `extra` adds fields to the manifest.
 */
function lighthouse(edit?: (json: Json) => void, extra: Json = {}, version = `${SUPPORTED_SCHEMA.major}.${SUPPORTED_SCHEMA.minor}`): Bundle {
  const station = tuneStoryBundle().json['content/rooms/coach-station.json'] as Json;
  const board = station.hotspots.find((spot: Json) => spot.id === 'board');
  const cop = station.hotspots.find((spot: Json) => spot.id === 'cop');
  const json: Json = {
    'content/worlds.json': { worlds: [{ id: 'island', name: 'Island', start: 'jetty' }] },
    'content/items.json': { start: [], items: { lamp: { name: 'Lamp', noUse: 'Not the lamp.' } } },
    'content/characters.json': {
      protagonist: { model: 'character/protagonist' },
      characters: [{ id: 'keeper', name: 'Keeper', model: 'character/keeper' }],
    },
    'content/objects.json': { objects: [] },
    'content/stats.json': { stats: [] },
    'content/acts.json': { acts: [{ id: 'one', name: 'Chapter One', goals: [{ id: 'light', name: 'Light the lamp' }] }] },
    'content/rooms/jetty.json': {
      model: 'scene/jetty',
      world: 'island',
      label: 'THE JETTY',
      place: { verb: 'On', name: 'the jetty' },
      hint: 'Look around.',
      start: station.start,
      walkable: station.walkable,
      hotspots: [
        { ...board, name: 'Tide table', interactions: [{ verb: 'look', effects: [{ say: 'High tide at nine.' }] }] },
        {
          id: 'keeper',
          name: 'Keeper',
          verb: 'Talk to',
          target: { entity: 'keeper', at: cop.target.at },
          walkTo: cop.walkTo,
          interactions: [{ verb: 'talk', effects: [{ talk: 'keeper' }] }],
        },
      ],
    },
    'assets/models.json': {
      models: [
        { id: 'scene/jetty', kind: 'scene', model3d: { file: 'models/scenes/jetty.glb', placeholder: false } },
        {
          id: 'character/protagonist',
          kind: 'character',
          model3d: { file: 'models/characters/protagonist.glb', placeholder: false },
        },
        { id: 'character/keeper', kind: 'character', model3d: { file: 'models/characters/keeper.glb', placeholder: false } },
      ],
    },
  };
  edit?.(json);
  return {
    manifest: manifest('lighthouse', 'The Lighthouse', version, 'island', json, extra),
    json,
    models: {
      'models/scenes/jetty.glb': 'models/scenes/coach-station.glb',
      'models/characters/protagonist.glb': 'models/characters/protagonist.glb',
      'models/characters/keeper.glb': 'models/characters/cop.glb',
    },
  };
}

/** New game, offered as a button the player can press. */
const offeredNewGame = (page: Page) => page.getByRole('button', { name: 'New game', disabled: false });

test('The bundles the scenarios serve hold together', async ({ page }) => {
  await page.goto('/');
  for (const [name, bundle] of [
    ['tune-story', tuneStoryBundle()],
    ['lighthouse', lighthouse()],
  ] as const) {
    expect(validateContent(bundle.json), name).toEqual([]);
    const registry = (bundle.json['assets/models.json'] as Json).models as Json[];
    expect(Object.keys(bundle.models).sort(), name).toEqual(registry.map((m) => m.model3d.file).sort());
    expect(bundle.manifest.files, name).toEqual(Object.keys(bundle.json).sort());
    const worlds = (bundle.json['content/worlds.json'] as Json).worlds as Json[];
    expect(bundle.manifest.world, name).toBe(worlds[0]!.id);

    const served = await serveBundle(page, name, bundle);
    const root = `/bundles/${name}/`;
    const paths = ['manifest.json', ...Object.keys(bundle.json), ...Object.keys(bundle.models)];
    // Models sit at their registry path on the site, not in the bundle.
    const urls = paths.map((path) => (Object.hasOwn(bundle.models, path) ? `/${path}` : root + path));
    const statuses = await page.evaluate(
      (urls) => Promise.all(urls.map((url) => fetch(url).then((r) => r.status))),
      urls,
    );
    expect(statuses, name).toEqual(paths.map(() => 200));
    expect(served.sort(), name).toEqual([...paths].sort());
  }
});

test('Playing an exported bundle', async ({ page }) => {
  // Requirement: Loading a bundle. The game SHALL load its worlds, rooms, items, characters,
  // objects, stats, acts, model registry and character sheets from a bundle named by a
  // manifest, and play it.
  test.slow();
  const served = await serveBundle(page, 'tune-story', tuneStoryBundle());
  await newGame(page, bundleUrl('tune-story'));
  expect(served).toEqual(
    expect.arrayContaining(['manifest.json', 'content/worlds.json', 'content/rooms/coach-station.json']),
  );
  await toOutsidePub(page);
  await enterPub(page);
});

test('An unsupported major version', async ({ page }) => {
  // Requirement: Manifest and schema version. The game MUST refuse a bundle whose major schema
  // version it does not support, and say which version it needs.
  const unsupported = SUPPORTED_SCHEMA.major + 1;
  await serveBundle(page, 'lighthouse', lighthouse(undefined, {}, `${unsupported}.0`));
  await page.goto(bundleUrl('lighthouse'));
  await expect(bundleProblem(page)).toContainText(new RegExp(`\\b${unsupported}\\b`));
  await expect(bundleProblem(page)).toContainText(new RegExp(`\\b${SUPPORTED_SCHEMA.major}\\b`));
  await expect(offeredNewGame(page)).toBeHidden();
  await expect(game(page)).not.toHaveAttribute('data-scene', /\S/);
});

test('A newer minor version', async ({ page }) => {
  // Requirement: Manifest and schema version. The bundle's manifest SHALL name the game and the
  // schema version of its files.
  const newer = `${SUPPORTED_SCHEMA.major}.${SUPPORTED_SCHEMA.minor + 1}`;
  const bundle = lighthouse(
    (json) => {
      json['content/rooms/jetty.json'].mood = 'rainy';
      json['content/items.json'].items.lamp.colour = 'brass';
    },
    { credits: 'Made in Annie' },
    newer,
  );
  await serveBundle(page, 'lighthouse', bundle);
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  await expect(bundleProblem(page)).toBeHidden();
});

test('A broken bundle', async ({ page }) => {
  // Requirement: Checked before playing. A bundle MUST be checked with the same validators as
  // content kept in the repository, and any problem MUST be listed with its file and field
  // before anything is played.
  const broken = lighthouse((json) =>
    json['content/rooms/jetty.json'].hotspots[0].interactions.push({
      verb: 'use',
      item: 'no-such-item',
      effects: [{ say: 'Nothing.' }],
    }),
  );
  await serveBundle(page, 'lighthouse', broken);
  await page.goto(bundleUrl('lighthouse'));
  await expect(bundleProblem(page)).toContainText('rooms/jetty.json');
  await expect(bundleProblem(page)).toContainText('hotspots[0].interactions[1].item');
  await expect(offeredNewGame(page)).toBeHidden();
  await expect(game(page)).not.toHaveAttribute('data-scene', /\S/);
});

test('A different game', async ({ page }) => {
  // Requirement: No game content in the engine. The engine's code SHALL not depend on the
  // content of any one game, and a bundle for a different game MUST play with no code change.
  await serveBundle(page, 'lighthouse', lighthouse());
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  await expect
    .poll(() => page.evaluate((key) => JSON.parse(localStorage.getItem(key) ?? 'null')?.gameId, SAVE_KEY))
    .toBe('lighthouse');
  await expect(game(page)).toHaveAttribute('data-world', 'island');
  await expect(page.locator('#game canvas')).toBeVisible();
  await expect.poll(() => playerPosition(page)).not.toBeNull();
  await clickHotspot(page, /tide table/i);
  await expect(game(page)).toHaveAttribute('data-say', 'High tide at nine.');
});

test("A bundle's characters talk from its sheets", async ({ page }) => {
  // Requirement: Loading a bundle. The game SHALL load its ... character sheets from a bundle:
  // the backend reads them from the bundle, so each turn names the bundle's game, never a sheet
  // (backend/tests/test_bundle_loading.py has the sheets).
  const asked: unknown[] = [];
  await stubDialogue(page, (body) => {
    asked.push(body);
    return { line: 'Mind the lamp.', options: [{ text: 'Sorry.', reaches_goal: false }], goal_reached: false, ended: false };
  });
  await serveBundle(page, 'lighthouse', lighthouse());
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  await expect.poll(() => playerPosition(page)).not.toBeNull();
  await clickHotspot(page, /keeper/i);
  await expect(conversation(page)).toHaveAccessibleName('Keeper');
  await expect(conversation(page)).toContainText('Mind the lamp.');
  expect(asked).toEqual([
    {
      game: 'lighthouse',
      character: 'keeper',
      reply: null,
      carrying: [],
      state: {
        act: 'one',
        carrying: [],
        flags: {},
        gathered: [],
        goals: [],
        picked_up: [],
        stats: {},
        visited: ['jetty'],
        world: 'island',
      },
    },
  ]);
});

test('A save from another game', async ({ page }) => {
  // Requirement: Saves belong to a game. A save SHALL record which game it was made for. The
  // game MUST NOT load a save made for a different game, and MUST say so instead of loading a
  // wrong state.
  // A save without a gameId still loads as the current game: title.spec.ts and every seedSave
  // test cover that.
  await seedSave(page, {
    room: content.highStreet,
    act: '1',
    goals: [],
    stats: content.newStats,
    flags: { arrived: true },
    gameId: 'another-game',
  });
  await page.goto('/');
  const continueButton = page.getByRole('button', { name: 'Continue' });
  const offered = await expect(continueButton)
    .toBeVisible({ timeout: 5_000 })
    .then(
      () => true,
      () => false,
    );
  if (offered) {
    await continueButton.click();
    const newGameStarted = page.locator(`#game[data-scene="${content.coachStation}"]`);
    await expect(newGameStarted.or(bundleProblem(page)).first()).toBeVisible();
  } else {
    await page.getByRole('button', { name: 'New game' }).click();
    await expect(game(page)).toHaveAttribute('data-scene', content.coachStation);
  }
  await expect(game(page)).not.toHaveAttribute('data-scene', content.highStreet);
});

test('A bundle path that is not an address', async ({ page }) => {
  // Requirement: Checked before playing. A bundle the game can't load is refused with its
  // problem listed, rather than nothing happening.
  await page.goto('/?bundle=http://[x');
  await expect(bundleProblem(page)).toContainText('is not a valid address');
  await expect(offeredNewGame(page)).toBeHidden();
  await expect(game(page)).not.toHaveAttribute('data-scene', /\S/);
});
