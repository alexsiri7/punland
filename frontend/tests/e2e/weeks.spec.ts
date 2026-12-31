import { expect, test } from './fixtures';
import { bundleUrl, clickHotspot, game, lighthouse, playerPosition, serveBundle } from './play';

// Acceptance tests for openspec/specs/progress/spec.md, "Weeks" and "The week director"
// (schema 1.49, #570, #571): one full week closed offline, with reload safety and news screen.

test('One week closed offline, with results saved across reload', async ({ page }) => {
  // Requirement: Weeks & The week director. After 6 actions the show is due; playing it closes the
  // week, runs the seeded offline fallback, saves results before showing the week's news, and a
  // reload keeps the same news without re-running effects.
  test.slow();
  // This test verifies the week director endpoint falling back offline when it returns null.
  await page.addInitScript(() => localStorage.setItem('punland.characterAi', 'server'));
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

test('Days in a week: 6 endDay actions make the show due while chatting does not', async ({ page }) => {
  // Requirement: Days in a week & Day conditions and HUD (schema 1.51, #604).
  // With weeks.unit = "days", chatting freely does not burn days; 6 endDay actions play the
  // day-end sequence, update the Day N of Week W HUD, and make the show due.
  test.slow();
  await page.route('**/week/direct', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ moves: null, news: null }),
    }),
  );

  const daily = lighthouse((json) => {
    json['content/stats.json'] = {
      stats: [
        { id: 'shows', name: 'Shows', start: 0 },
        { id: 'music', name: 'Music', start: 50 },
      ],
    };
    json['content/characters.json'].characters.push({
      id: 'friend',
      name: 'Dock Friend',
      model: 'character/keeper',
    });
    json['content/rooms/jetty.json'].hotspots[0] = {
      ...json['content/rooms/jetty.json'].hotspots[0],
      name: 'Busk on the jetty',
      verb: 'Busk',
      interactions: [{ verb: 'look', effects: [{ changeStat: 'music', by: 1 }, { endDay: true }] }],
    };
    json['content/rooms/jetty.json'].hotspots[1] = {
      ...json['content/rooms/jetty.json'].hotspots[1],
      name: 'Play the show',
      verb: 'Play',
      interactions: [{ verb: 'look', effects: [{ say: 'That was a great set!' }] }],
    };
    json['content/rooms/jetty.json'].hotspots.push({
      id: 'friend',
      name: 'Dock Friend',
      verb: 'Talk to',
      target: { entity: 'friend', at: { x: -2.2, z: -0.6 } },
      walkTo: { x: -1.5, z: -0.4 },
      interactions: [{ verb: 'talk', effects: [{ say: 'Just chatting on the dock!', by: 'friend' }] }],
    });
    const buskWalkTo = json['content/rooms/jetty.json'].hotspots[0].walkTo;
    json['content/weeks.json'] = {
      actions: 6,
      unit: 'days',
      show: { room: 'jetty', hotspot: 'keeper' },
      from: { act: 'one' },
      nudge: 'Time to play the show!',
      onClose: [{ effects: [{ changeStat: 'shows', by: 1 }] }],
      day: {
        endLine: "It's late, time to work and sleep!",
        sleep: { room: 'jetty', at: buskWalkTo },
        morningLine: 'A new day on the jetty.',
        fadeMs: 20,
      },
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

  await serveBundle(page, 'lighthouse', daily);
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  await expect(game(page)).toHaveAttribute('data-week', '1');
  await expect(game(page)).toHaveAttribute('data-week-actions-left', '6');
  await expect(page.locator('.goals-week')).toHaveText('Day 1 of Week 1 · 6 days left');
  await expect.poll(() => playerPosition(page)).not.toBeNull();

  // Chatting freely multiple times MUST NOT reduce remaining days.
  for (let i = 0; i < 2; i++) {
    await clickHotspot(page, /dock friend/i);
    await expect(game(page)).toHaveAttribute('data-say', 'Just chatting on the dock!', { timeout: 15_000 });
    await expect(game(page)).toHaveAttribute('data-week-actions-left', '6');
    await expect(page.locator('.goals-week')).toHaveText('Day 1 of Week 1 · 6 days left');
  }

  // Take 6 endDay actions -> each ends a day, plays sleep -> morning, and advances the HUD.
  for (let day = 1; day <= 6; day++) {
    await clickHotspot(page, /busk on the jetty/i);
    await expect(game(page)).toHaveAttribute('data-day', String(day), { timeout: 15_000 });
    // Skip the endLine wait so the fade/sleep transition finishes promptly.
    await expect(game(page)).toHaveAttribute('data-say', "It's late, time to work and sleep!", { timeout: 15_000 });
    await page.keyboard.press('.');
    await expect(game(page)).toHaveAttribute('data-cue', 'off', { timeout: 15_000 });
    await expect(game(page)).toHaveAttribute('data-say', 'A new day on the jetty.', { timeout: 15_000 });
    await expect(game(page)).toHaveAttribute('data-week-actions-left', String(6 - day));
    if (day === 1) {
      await expect(page.locator('.goals-week')).toHaveText('Day 2 of Week 1 · 5 days left');
      await page.screenshot({ path: '/tmp/punland-days-hud.png' });
    }
  }
  await expect(page.locator('.goals-week')).toHaveText('Show night · Week 1');

  // Play the show -> Week 1 closes, Week 2 begins with Day 1 of Week 2 · 6 days left.
  await clickHotspot(page, /play the show/i);
  const dialog = page.getByRole('dialog', { name: 'Week 1 Results' });
  await expect(dialog).toBeVisible({ timeout: 15_000 });
  await dialog.getByRole('button', { name: 'Start Week 2' }).click();
  await expect(dialog).toBeHidden();
  await expect(game(page)).toHaveAttribute('data-week', '2');
  // The show night ends as a day does: the next morning is Day 1 of Week 2, with all six days.
  await expect(game(page)).toHaveAttribute('data-day', '7', { timeout: 15_000 });
  await expect(game(page)).toHaveAttribute('data-week-actions-left', '6');
  await expect(page.locator('.goals-week')).toHaveText('Day 1 of Week 2 · 6 days left');
});
