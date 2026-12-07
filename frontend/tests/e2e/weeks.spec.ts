import { expect, test } from './fixtures';
import { bundleUrl, clickHotspot, game, lighthouse, playerPosition, serveBundle } from './play';

// Acceptance tests for openspec/specs/progress/spec.md, "Weeks" and "The week director"
// (schema 1.49, #570, #571): one full week closed offline, with reload safety and news screen.

test('One week closed offline, with results saved across reload', async ({ page }) => {
  // Requirement: Weeks & The week director. After 6 actions the show is due; playing it closes the
  // week, runs the seeded offline fallback, saves results before showing the week's news, and a
  // reload keeps the same news without re-running effects.
  test.slow();
  let directorCalls = 0;
  await page.route('**/week/direct', (route) => {
    directorCalls += 1;
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ moves: null, news: null }),
    });
  });

  const weekly = lighthouse((json) => {
    json['content/stats.json'] = {
      stats: [
        { id: 'shows', name: 'Shows', start: 0 },
        { id: 'music', name: 'Music', start: 50 },
      ],
    };
    json['content/rooms/jetty.json'].hotspots[0] = {
      ...json['content/rooms/jetty.json'].hotspots[0],
      name: 'Busk on the jetty',
      verb: 'Busk',
      interactions: [{ verb: 'look', effects: [{ say: 'A tune by the sea.' }, { changeStat: 'music', by: 1 }] }],
    };
    json['content/rooms/jetty.json'].hotspots[1] = {
      ...json['content/rooms/jetty.json'].hotspots[1],
      name: 'Play the show',
      verb: 'Play',
      interactions: [{ verb: 'look', effects: [{ say: 'That was a great set!' }] }],
    };
    json['content/weeks.json'] = {
      actions: 6,
      show: { room: 'jetty', hotspot: 'keeper' },
      from: { act: 'one' },
      nudge: 'Time to play the show!',
      onClose: [{ effects: [{ changeStat: 'shows', by: 1 }] }],
      director: {
        scores: ['music'],
        maxSwing: 10,
        maxLeaves: 1,
        maxJoins: 1,
        maxMoves: 2,
        minBand: 0,
      },
    };
  });

  await serveBundle(page, 'lighthouse', weekly);
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  await expect(game(page)).toHaveAttribute('data-week', '1');
  await expect(game(page)).toHaveAttribute('data-week-actions-left', '6');
  await expect.poll(() => playerPosition(page)).not.toBeNull();

  // Take 6 busking actions -> show becomes due.
  for (let remaining = 5; remaining >= 0; remaining--) {
    await clickHotspot(page, /busk on the jetty/i);
    await expect(game(page)).toHaveAttribute('data-week-actions-left', String(remaining), { timeout: 15_000 });
  }
  await expect(page.locator('.goals-week')).toHaveText('Week 1 · Show due!');

  // Play the show -> closes Week 1 via offline fallback and shows Week 1 Results.
  await clickHotspot(page, /play the show/i);
  const dialog = page.getByRole('dialog', { name: 'Week 1 Results' });
  await expect(dialog).toBeVisible({ timeout: 15_000 });
  await expect(game(page)).toHaveAttribute('data-week', '2');
  await expect(game(page)).toHaveAttribute('data-week-results', 'showing');
  await expect(page.getByRole('list', { name: 'Career stats' })).toContainText('Shows 1');
  const newsBeforeReload = await dialog.locator('.week-results-item').allTextContents();
  expect(newsBeforeReload.length).toBeGreaterThanOrEqual(1);
  for (const line of newsBeforeReload) expect(line).not.toMatch(/\d/);
  expect(directorCalls).toBe(1);

  await page.screenshot({ path: '/tmp/punland-week-results.png' });

  // Reload while Week 1 Results is open -> same news restored, NO new director call, Shows still 1.
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'Continue' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  await expect(dialog).toBeVisible({ timeout: 15_000 });
  await expect(dialog.locator('.week-results-item')).toHaveText(newsBeforeReload);
  await expect(page.getByRole('list', { name: 'Career stats' })).toContainText('Shows 1');
  expect(directorCalls).toBe(1);

  // Dismiss Week 1 Results -> Week 2 begins with 6 actions left.
  await dialog.getByRole('button', { name: 'Start Week 2' }).click();
  await expect(dialog).toBeHidden();
  await expect(game(page)).toHaveAttribute('data-week', '2');
  await expect(game(page)).toHaveAttribute('data-week-actions-left', '6');
  await expect(page.locator('.goals-week')).toHaveText('Week 2 · 6 actions left');
});
