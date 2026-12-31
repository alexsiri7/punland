import { expect, test } from './fixtures';
import { characterText, clickHotspot, content, continueGame, game, hotspotNamed, instrumentText, seedSave } from './play';

// Acceptance tests for Band Stage — the physical, walkable 3D rehearsal & soundcheck space
// accessed from the Phone Home Screen (`phone-map`).

test.slow();
test.use({ actionTimeout: 15_000 });

test('Phone Home Screen opens Band Stage and returns via the Phone signpost', async ({ page }) => {
  await seedSave(page, {
    room: 'phone-map',
    act: '2',
    // Band Stage is on the phone once someone has joined the band.
    goals: ['make-page'],
    bandName: 'The Whiskers',
    band: [
      { character: 'elvis-parsley', instrument: 'vocals' },
      { character: 'bob-marrow', instrument: 'ukulele' },
    ],
    stats: { ...content.newStats, 'music-quality': 420 },
    flags: { 'online-open': true, 'cookies-accepted': true, 'page-made': true },
  });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'phone-map');
  await expect(game(page)).toHaveAttribute('data-world', 'online');

  // No floating "Arrange band" or "Arrange stage" modal overlay buttons anywhere.
  await expect(page.locator('.band-lineup-open')).toHaveCount(0);
  await expect(page.locator('.goals-band-arrange')).toHaveCount(0);

  // Open Band Stage from the Phone Home Screen tile.
  await clickHotspot(page, hotspotNamed('phone-map', 'band-stage'));
  await expect(game(page)).toHaveAttribute('data-scene', 'band-stage', { timeout: 15_000 });
  await expect(page.locator('.band-stage-ui')).toBeVisible();
  await expect(page.locator('.band-dock-title')).toContainText('THE WHISKERS · SOUNDCHECK');

  // Phone signpost returns cleanly to the Phone Home Screen without any modal blocking it.
  await clickHotspot(page, hotspotNamed('band-stage', 'phone'));
  await expect(game(page)).toHaveAttribute('data-scene', 'phone-map', { timeout: 15_000 });
  await expect(page.locator('.band-stage-ui')).toBeHidden();
});

test('Band Stage rearranges performers across 3D stage spots and reassigns instruments live', async ({ page }) => {
  await seedSave(page, {
    room: 'band-stage',
    act: '2',
    goals: ['make-page'],
    bandName: 'The Whiskers',
    band: [
      { character: 'elvis-parsley', instrument: 'vocals' },
      { character: 'bob-marrow', instrument: 'ukulele' },
    ],
    stats: { ...content.newStats, 'music-quality': 420 },
    flags: { 'online-open': true, 'cookies-accepted': true, 'page-made': true },
  });
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'band-stage');
  await expect(page.locator('.band-stage-ui')).toBeVisible();

  const elvis = characterText('elvis-parsley');
  const rhythmGuitar = instrumentText('rhythm-guitar');
  // Move Elvis Parsley to Back Right via the physical stage spot markers.
  await page.locator('[data-member="elvis-parsley"] .band-performer-main').click();
  await page.locator('[data-empty-slot="back-right"]').click();
  await expect(page.locator('.band-lineup-callout')).toContainText(`Moved ${elvis} to Back Right`);
  await expect(page.locator('[data-stage-slot="back-right"] [data-member="elvis-parsley"]')).toBeVisible();

  // Assign Rhythm guitar from the compact Soundcheck dock onto Elvis Parsley.
  await page.locator('.band-stage-dock [data-instrument="rhythm-guitar"]').click();
  await expect(page.locator('[data-member="elvis-parsley"]')).toHaveAttribute('data-fit', 'solid');
  await page.locator('[data-member="elvis-parsley"] .band-performer-main').click();
  await expect(page.locator('.band-lineup-callout')).toContainText(`${elvis} locks in on ${rhythmGuitar}`);
  await expect(page.locator('[data-member-inst="elvis-parsley"]')).toContainText(rhythmGuitar);

  // Capture a visual verification screenshot of the live 3D Band Stage!
  await page.screenshot({ path: '/tmp/punland-band-stage.png' });
});
