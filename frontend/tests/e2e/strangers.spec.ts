import { expect, test } from './fixtures';
import {
  type Bundle,
  bundleUrl,
  characterText,
  conversation,
  game,
  hotspot,
  seedSave,
  serveBundle,
  stubDialogue,
  tuneStoryBundle,
} from './play';

// Acceptance tests for scenes spec, "Strangers until they say their name" (schema 1.65): a
// character with a `stranger` description is called by it until its name is said in a line the
// player hears, and by its name from then on, also after the game is resumed.

test.use({ actionTimeout: 15_000 });

type Json = Record<string, any>;

const STRANGER = 'Badger in a flat cap';
const BADGER = characterText('pub-regular-badger');

function strangersBundle(): Bundle {
  const bundle = tuneStoryBundle();
  const json = bundle.json as Record<string, Json>;
  const badger = (json['content/characters.json'].characters as Json[]).find((c) => c.id === 'pub-regular-badger');
  badger!.stranger = STRANGER;
  bundle.manifest = { ...bundle.manifest, game: 'strangers-test', name: 'Strangers Test', files: Object.keys(json).sort() };
  return bundle;
}

/** The badger sits beside the fox on the banquette: his button, as a keyboard player would use it. */
async function talkToBadger(page: import('@playwright/test').Page, name: string): Promise<void> {
  await hotspot(page, name).focus();
  await page.keyboard.press('Enter');
}

async function inThePub(page: import('@playwright/test').Page): Promise<void> {
  await serveBundle(page, 'strangers-test', strangersBundle());
  await seedSave(page, {
    gameId: 'strangers-test',
    room: 'pub',
    act: '1',
    goals: ['arrival', 'go-crows', 'meet-crows'],
    addedGoals: ['become-star', 'go-crows', 'play-crows'],
    stats: {},
    flags: { 'crows-explained': true, 'talked-sheryl-caw': true },
    inventory: { items: ['guitar', 'map'], pickedUp: ['map'] },
  });
  await page.goto(bundleUrl('strangers-test'));
  await page.getByRole('button', { name: 'Continue' }).click({ timeout: 30_000 });
  await expect(game(page)).toHaveAttribute('data-scene', 'pub', { timeout: 30_000 });
}

test('Talking to someone for the first time', async ({ page }) => {
  // Requirement: Strangers until they say their name — called by the description, not the name.
  test.setTimeout(120_000);
  await stubDialogue(page, () => ({ line: 'Evening, young fella.', options: [{ text: 'Evening.' }], ended: false }));
  await inThePub(page);
  await expect(hotspot(page, STRANGER)).toHaveCount(1);
  await expect(hotspot(page, BADGER)).toHaveCount(0);
  await hotspot(page, STRANGER).focus();
  await expect(game(page)).toHaveAttribute('data-hover', STRANGER);
  await page.keyboard.press('Enter');
  await expect(conversation(page)).toHaveAccessibleName(STRANGER, { timeout: 15_000 });
  await expect(conversation(page)).toContainText('Evening, young fella.');
  await expect(conversation(page)).not.toContainText(BADGER);
});

test('Hearing the name', async ({ page }) => {
  // Requirement: Strangers until they say their name — by name once a line says it, also after resuming.
  test.setTimeout(120_000);
  await stubDialogue(page, () => ({ line: `Name's ${BADGER}. Pull up a stool.`, options: [{ text: 'Evening.' }], ended: false }));
  await inThePub(page);
  await talkToBadger(page, STRANGER);
  await expect(conversation(page)).toHaveAccessibleName(BADGER, { timeout: 15_000 });
  await conversation(page).getByRole('button', { name: 'Leave' }).click();
  await expect(hotspot(page, BADGER)).toHaveCount(1);

  await page.reload();
  await page.getByRole('button', { name: 'Continue' }).click({ timeout: 30_000 });
  await expect(game(page)).toHaveAttribute('data-scene', 'pub', { timeout: 30_000 });
  await expect(hotspot(page, BADGER)).toHaveCount(1);
  await expect(hotspot(page, STRANGER)).toHaveCount(0);
});
