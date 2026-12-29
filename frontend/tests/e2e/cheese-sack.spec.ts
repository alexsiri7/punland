import { expect, test } from './fixtures';
import {
  clickHotspot,
  continueGame,
  game,
  having,
  hotspot,
  hotspotIn,
  hotspotNamed,
  linesOf,
  promptOf,
  roomData,
  seedSave,
} from './play';

// Acceptance test for the cheese-sack ride (Alex 2026-12-21): in the sack, the view is dark but
// the lines are heard; the cat climbs out when the player clicks, and the sack lies in Bark's flat.

/** Act 3 in the Co-op, the sack seen and eight kilos in it, the cat carrying just enough to make twenty. */
const inTheCoop = {
  room: 'co-op',
  act: '3',
  goals: ['find-suspect'],
  pastGoals: [
    'arrive-punland',
    'ask-around',
    'reach-crows',
    'arrival',
    'become-star',
    'go-crows',
    'play-crows',
    'meet-crows',
    'convince-sheryl',
    'fix-guitar',
    'shop-mend',
    'new-string',
    'working-guitar',
    'convince-edgar',
    'bring-cheese',
    'own-song',
    'convince-russell',
    'get-approval',
    'get-job',
    'do-chores',
    'connect-amps',
    'clean-bathroom',
    'cook-for-chef',
    'hired',
    'get-address',
    'lives-here',
    'first-show',
    'star-act2',
    'help-close',
    'prime-slot',
    'recruit-one',
    'big-image',
    'make-page',
    'sate-influencers',
    'write-song',
    'top-charts',
    'see-song-master',
    'go-on',
  ],
  flags: {
    'crows-agreed': true,
    'first-show-played': true,
    'dog-sang-first': true,
    'online-open': true,
    'page-made': true,
    'crows-marked': true,
    arrived: true,
    'dream-open': true,
    'song-lesson': true,
    'lesson-dreamed': true,
    'talked-sheryl-caw': true,
    'talked-second-crow': true,
    'talked-third-crow': true,
    'room-rented': true,
    'chef-briefed': true,
    'cheese-taken': true,
    'busked-with-bob': true,
    'sm-wants-cheese': true,
    'ending-music': true,
    'dog-left': true,
    'string-sold-out': true,
    'last-string-bought': true,
    'stall-broken': true,
    'out-of-order-up': true,
    'bartender-upstairs': true,
    'sack-seen': true,
  },
  inventory: {
    items: ['map', 'gutter-lane-key', 'sardine-tin', 'pumpkin', 'sugar-doughnut'],
    pickedUp: ['map', 'gutter-lane-key'],
  },
  stats: { 'sack-weight': 8, weight: 7 },
};

test('The ride in the cheese sack is heard in the dark, and a click gets the cat out', async ({ page }) => {
  // Requirement: a `fade` holds the view dark over the lines said, and a `prompt` opens over it.
  test.slow();
  await seedSave(page, inTheCoop as never);
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'co-op');
  // The sack is at the Co-op's far end, off to the right of the view.
  const sack = hotspotNamed('co-op', 'cheese-sack');
  const arrival = having(roomData('bark-flat').onStart, { flag: 'sack-delivered' });
  const arrivalLines = linesOf(arrival);
  const climbOut = promptOf(arrival);
  const right = page.getByRole('button', { name: 'More room to the right' });
  for (let i = 0; i < 4 && !(await hotspot(page, sack).count()); i++) {
    await right.click();
    await page.waitForTimeout(1500);
  }
  await page.screenshot({ path: '/tmp/punland-sack-coop.png' });
  await clickHotspot(page, sack);
  await expect(game(page)).toHaveAttribute('data-scene', 'bark-flat', {
    timeout: 30_000,
  });
  await expect(game(page)).toHaveAttribute('data-say', arrivalLines[1]!, {
    timeout: 30_000,
  });
  await expect(page.locator('.fade')).toHaveCSS('opacity', '1');
  await page.screenshot({ path: '/tmp/punland-sack-dark.png' });
  const out = page.getByRole('button', { name: climbOut.options[0]!.text });
  await expect(out).toBeVisible({ timeout: 30_000 });
  // The cat says so himself, with no card, and the line waits for the player (Alex 2026-12-26).
  await expect(page.locator('.prompt-sheet')).toBeHidden();
  await page.waitForTimeout(4000);
  await expect(page.locator('.speech')).toBeVisible();
  await expect(game(page)).toHaveAttribute('data-say', climbOut.prompt);
  await expect(page.locator('.speech')).toHaveText(climbOut.prompt);
  await expect(page.locator('.fade')).toHaveCSS('opacity', '1');
  await page.screenshot({ path: '/tmp/punland-sack-prompt.png' });
  // Anywhere on the view will do, and so would Enter: the view has the focus.
  await expect(out).toBeFocused();
  const view = (await out.boundingBox())!;
  await page.mouse.click(view.x + view.width * 0.15, view.y + view.height * 0.6);
  await expect(game(page)).toHaveAttribute('data-say', arrivalLines[3]!, { timeout: 30_000 });
  await expect(hotspot(page, hotspotNamed('bark-flat', 'cheese-sack'))).toBeAttached();
  await page.waitForTimeout(1500);
  await page.screenshot({ path: '/tmp/punland-sack-out.png' });
});
