import { expect, test } from './fixtures';
import { bundleUrl, clickHotspot, game, lighthouse, serveBundle, stubDialogue } from './play';

// Regression e2e tests for issue #606:
// 1. Musicians stat derives from band size (no drift on join + manual changeStat or director leave).
// 2. Charts board substitutes {protagonist} and {band} in title and entry names.
// 3. Offline scripted talks show the scripted line with Leave instead of "lost in thought".

test('Charts board substitutes {protagonist} and {band} before and after naming the band', async ({ page }) => {
  // Issue #606: Ranking boards apply {protagonist} and {band} substitution.
  test.slow();
  const bundle = lighthouse((json) => {
    json['content/characters.json'].protagonist.name = 'Paws Anka';
    json['content/rankings.json'] = {
      rankings: [
        {
          id: 'charts',
          name: 'The Punland Charts',
          entries: [
            { id: 'crows', name: 'The Crows', score: [{ value: 120 }] },
            { id: 'paws', name: '{protagonist}', player: true, score: [{ value: 90 }] },
            { id: 'group', name: '{band}', score: [{ value: 60 }] },
          ],
        },
      ],
    };
    json['content/rooms/jetty.json'].hotspots[0] = {
      ...json['content/rooms/jetty.json'].hotspots[0],
      name: 'Charts board',
      verb: 'Look at',
      board: 'charts',
      interactions: [{ verb: 'look', effects: [{ say: 'Chalked up by the jetty.' }] }],
    };
    json['content/rooms/jetty.json'].hotspots[1] = {
      ...json['content/rooms/jetty.json'].hotspots[1],
      name: 'Keeper',
      verb: 'Talk to',
      interactions: [{ verb: 'talk', effects: [{ nameBand: true }] }],
    };
  });

  await serveBundle(page, 'lighthouse', bundle);
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');

  // Before naming the band: {protagonist} -> Paws Anka, {band} -> the band.
  await clickHotspot(page, /charts board/i);
  const board = page.getByRole('dialog', { name: 'The Punland Charts' });
  await expect(board).toBeVisible({ timeout: 15_000 });
  await expect(board).toContainText('Paws Anka');
  await expect(board).toContainText('the band');
  await expect(board).not.toContainText(/\{protagonist\}|\{band\}/i);
  await page.screenshot({ path: '/tmp/punland-issue606-board.png' });
  await board.getByRole('button', { name: 'Close' }).click();
  await expect(board).toBeHidden();

  // Name the band, then re-open the charts board: {band} -> The Alley Cats.
  await clickHotspot(page, /keeper/i);
  const nameDialog = page.getByRole('dialog', { name: 'Name your band' });
  await expect(nameDialog).toBeVisible({ timeout: 15_000 });
  await nameDialog.getByRole('textbox', { name: 'Band name' }).fill('The Alley Cats');
  await nameDialog.getByRole('button', { name: 'Save' }).click();
  await expect(nameDialog).toBeHidden();

  await clickHotspot(page, /charts board/i);
  await expect(board).toBeVisible({ timeout: 15_000 });
  await expect(board).toContainText('Paws Anka');
  await expect(board).toContainText('The Alley Cats');
  await expect(board).not.toContainText(/\{protagonist\}|\{band\}/i);
  await board.getByRole('button', { name: 'Close' }).click();
});

test('Offline scripted talk shows the line just said with Leave instead of lost in thought', async ({ page }) => {
  // Issue #606: Offline scripted talks must not end on an empty "seems lost in thought" panel.
  test.slow();
  const ladderLine = 'First, get a musician into your band. Just the one, for now.';
  await stubDialogue(page, () => ({
    line: '',
    options: [],
    goal_reached: false,
    ended: true,
    reason: 'unavailable',
  }));

  const bundle = lighthouse((json) => {
    json['content/rooms/jetty.json'].hotspots[1] = {
      ...json['content/rooms/jetty.json'].hotspots[1],
      name: 'Keeper',
      verb: 'Talk to',
      interactions: [
        {
          verb: 'talk',
          effects: [{ chat: 'keeper' }, { say: ladderLine, by: 'keeper' }, { talk: 'keeper' }],
        },
      ],
    };
  });

  await serveBundle(page, 'lighthouse', bundle);
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');

  await clickHotspot(page, /keeper/i);
  const panel = page.getByRole('dialog', { name: 'Keeper' });
  await expect(panel).toBeVisible({ timeout: 15_000 });
  await expect(panel).toContainText(ladderLine);
  await expect(panel).not.toContainText(/lost in thought/i);
  await expect(panel).not.toContainText(/the conversation is over/i);
  await expect(panel.getByRole('textbox')).toBeHidden();
  await page.screenshot({ path: '/tmp/punland-issue606-scripted-talk.png' });

  await panel.getByRole('button', { name: 'Leave' }).click();
  await expect(panel).toBeHidden();
});

test('Musicians career stat stays equal to band size across join and week director leave', async ({ page }) => {
  // Issue #606: Musicians count tracks band size without drifting on join or director leave.
  test.slow();
  await page.route('**/week/direct', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        moves: [{ kind: 'leave', character: 'keeper' }],
        news: ['The keeper walked off the jetty.'],
      }),
    }),
  );

  const bundle = lighthouse((json) => {
    json['content/stats.json'] = {
      stats: [
        { id: 'musicians', name: 'Musicians', start: 0 },
        { id: 'music', name: 'Music', start: 50 },
      ],
    };
    json['content/instruments.json'] = { instruments: [{ id: 'drums', name: 'Drums' }] };
    json['content/characters.json'].characters[0].plays = [{ instrument: 'drums', skill: 3 }];
    json['content/rooms/jetty.json'].hotspots[0] = {
      ...json['content/rooms/jetty.json'].hotspots[0],
      name: 'Recruit sign',
      verb: 'Recruit',
      interactions: [
        {
          verb: 'look',
          // Legacy deal pattern: join + manual changeStat: musicians +1.
          effects: [{ join: 'keeper', as: 'drums' }, { changeStat: 'musicians', by: 1 }, { say: 'Welcome aboard!' }],
        },
      ],
    };
    json['content/rooms/jetty.json'].hotspots[1] = {
      ...json['content/rooms/jetty.json'].hotspots[1],
      name: 'Play show',
      verb: 'Play',
      interactions: [{ verb: 'look', effects: [{ say: 'What a set!' }] }],
    };
    json['content/weeks.json'] = {
      actions: 6,
      show: { room: 'jetty', hotspot: 'keeper' },
      from: { act: 'one' },
      director: {
        scores: ['music'],
        maxSwing: 10,
        maxLeaves: 1,
        maxJoins: 0,
        maxMoves: 1,
        minBand: 0,
        ignoreSteps: 1,
      },
    };
  });

  await serveBundle(page, 'lighthouse', bundle);
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');

  const stats = page.getByRole('list', { name: 'Career stats' });
  await expect(stats).toContainText('Musicians 0');

  await clickHotspot(page, /recruit sign/i);
  await expect(stats).toContainText('Musicians 1', { timeout: 15_000 });

  // Closing the week triggers director leave -> Musicians drops back to 0.
  await clickHotspot(page, /play show/i);
  const results = page.getByRole('dialog', { name: 'Week 1 Results' });
  await expect(results).toBeVisible({ timeout: 15_000 });
  await expect(stats).toContainText('Musicians 0');
  await results.getByRole('button', { name: 'Start Week 2' }).click();
  await expect(results).toBeHidden();
});
