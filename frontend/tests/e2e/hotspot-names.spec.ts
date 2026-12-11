import { expect, test } from './fixtures';
import { type Bundle, bundleUrl, game, hotspot, seedSave, serveBundle, tuneStoryBundle } from './play';

// Acceptance tests for scenes spec, "A thing goes by what the player knows it as" (schema 1.67): a
// hotspot's `names` call it something else while their conditions hold, else it goes by its name.

test.use({ actionTimeout: 15_000 });

type Json = Record<string, any>;

function namesBundle(): Bundle {
  const bundle = tuneStoryBundle();
  const json = bundle.json as Record<string, Json>;
  const door = (json['content/rooms/high-street.json'].hotspots as Json[]).find((h) => h.id === 'flat-door')!;
  door.name = 'Door';
  door.names = [{ when: [{ pickedUp: 'lesson-flyer' }], name: "Song Master's door" }];
  bundle.manifest = { ...bundle.manifest, game: 'names-test', name: 'Names Test', files: Object.keys(json).sort() };
  return bundle;
}

async function onTheHighStreet(page: import('@playwright/test').Page, pickedUp: string[]): Promise<void> {
  await serveBundle(page, 'names-test', namesBundle());
  await seedSave(page, {
    gameId: 'names-test',
    room: 'high-street',
    act: '1',
    goals: ['arrival'],
    addedGoals: ['become-star'],
    stats: {},
    flags: {},
    inventory: { items: pickedUp.filter((id) => id !== 'map'), pickedUp },
  });
  await page.goto(bundleUrl('names-test'));
  await page.getByRole('button', { name: 'Continue' }).click({ timeout: 30_000 });
  await expect(game(page)).toHaveAttribute('data-scene', 'high-street', { timeout: 30_000 });
}

test('A door before the player knows whose it is', async ({ page }) => {
  // Requirement: A thing goes by what the player knows it as — its own name until a name of its holds.
  test.setTimeout(120_000);
  await onTheHighStreet(page, ['map']);
  await expect(hotspot(page, /^Door$/)).toHaveCount(1);
  await expect(hotspot(page, "Song Master's door")).toHaveCount(0);
  await hotspot(page, /^Door$/).focus();
  await expect(game(page)).toHaveAttribute('data-hover', 'Door');

  await onTheHighStreet(page, ['map', 'lesson-flyer']);
  await expect(hotspot(page, "Song Master's door")).toHaveCount(1);
  await expect(hotspot(page, /^Door$/)).toHaveCount(0);
});
