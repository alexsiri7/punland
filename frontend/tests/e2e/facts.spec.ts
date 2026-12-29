import { expect, test } from './fixtures';
import { type Bundle, bundleUrl, clickHotspot, content, game, hotspot, seedSave, serveBundle, skipLines, tuneStoryBundle } from './play';

// Acceptance tests for progress spec, "Facts the player finds out" (schema 1.68): a knowledge item
// that answers nothing is a fact a `learn` effect gives, and `known` holds for it from then on.

test.use({ actionTimeout: 15_000 });

type Json = Record<string, any>;

function factsBundle(): Bundle {
  const bundle = tuneStoryBundle();
  const json = bundle.json as Record<string, Json>;
  json['content/knowledge.json'].knowledge.push({ id: 'buzzer-fact', fact: 'Someone called S.M. lives above the shop.', mentions: ['S.M.'] });
  const hotspots = json['content/rooms/high-street.json'].hotspots as Json[];
  const intercom = hotspots.find((h) => h.id === 'intercom')!.interactions as Json[];
  intercom.find((i) => i.when === undefined && i.verb === 'look')!.effects.push({ learn: 'buzzer-fact' });
  const door = hotspots.find((h) => h.id === 'flat-door')!;
  door.name = 'Door';
  door.names = [{ when: [{ known: 'buzzer-fact' }], name: 'Door I know about' }];
  bundle.manifest = { ...bundle.manifest, game: 'facts-test', name: 'Facts Test', files: Object.keys(json).sort() };
  return bundle;
}

test('Finding something out', async ({ page }) => {
  // Requirement: Facts the player finds out — learned by an effect, `known` from then on.
  test.setTimeout(120_000);
  await serveBundle(page, 'facts-test', factsBundle());
  await seedSave(page, {
    gameId: 'facts-test',
    room: 'high-street',
    act: '1',
    goals: ['arrival'],
    addedGoals: ['become-star'],
    stats: {},
    flags: {},
    inventory: { items: [], pickedUp: ['map'] },
  });
  await page.goto(bundleUrl('facts-test'));
  await page.getByRole('button', { name: 'Continue' }).click({ timeout: 30_000 });
  await expect(game(page)).toHaveAttribute('data-scene', 'high-street', { timeout: 30_000 });
  await expect(hotspot(page, /^Door$/)).toHaveCount(1);

  await clickHotspot(page, content.intercom);
  await expect(game(page)).not.toHaveAttribute('data-say', '', { timeout: 30_000 });
  await skipLines(page);
  await expect(hotspot(page, 'Door I know about')).toHaveCount(1, { timeout: 30_000 });
  await expect(hotspot(page, /^Door$/)).toHaveCount(0);
});
