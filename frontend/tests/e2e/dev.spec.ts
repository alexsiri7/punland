import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';
import {
  ARRIVAL,
  arrive,
  asPattern,
  bundleUrl,
  characterPattern,
  characterText,
  clickHotspot,
  content,
  continueGame,
  conversation,
  enterPub,
  expectReached,
  game,
  goalNamed,
  goalText,
  hotspotText,
  instrumentText,
  inventoryItem,
  itemNamed,
  itemText,
  lighthouse,
  openInventory,
  openMap,
  presetText,
  seedSave,
  serveBundle,
  skipLines,
  startOutsidePub,
  statText,
  stubDialogue,
  talkTo,
} from './play';

// Acceptance tests for the scenes spec's "Dev mode": the e2e build is a local build, which has
// dev mode, as the dev site does.

const devTab = (page: Page, name: string) => page.getByRole('tab', { name, exact: true }).click();

test('Carrying anything', async ({ page }) => {
  // Requirement: Dev mode. With dev mode on, every item is listed with a checkbox, ticked while
  // carried; ticking one carries it, unticking puts it away.
  await arrive(page);
  const dev = page.getByRole('button', { name: /^Dev mode/ });
  await expect(dev).toHaveAttribute('aria-pressed', 'false');
  await dev.click();
  await expect(dev).toHaveAttribute('aria-pressed', 'true');
  // Its lists are in a column of the page beside the game, not over the scene.
  const column = page.getByRole('complementary', { name: 'Dev tools' });
  await expect(column).toBeVisible();
  await expect(async () => {
    const [side, scene] = await Promise.all([column.boundingBox(), page.locator('#game canvas').boundingBox()]);
    expect(side!.x).toBeGreaterThanOrEqual(scene!.x + scene!.width - 1);
  }).toPass();
  const items = page.getByRole('region', { name: 'Dev: items' });
  const box = items.getByRole('checkbox', { name: itemText('glass-of-milk') });
  await expect(box).not.toBeChecked();
  await box.check();
  await openInventory(page);
  await expect(inventoryItem(page, itemNamed('glass-of-milk'))).toBeVisible();
  await page.keyboard.press('Escape');
  await box.uncheck();
  await expect(inventoryItem(page, itemNamed('glass-of-milk'))).toHaveCount(0);
  // Remembered: on again after a reload.
  await page.reload();
  await page.getByRole('button', { name: 'Continue' }).click();
  await expect(page.getByRole('button', { name: /^Dev mode/ })).toHaveAttribute('aria-pressed', 'true');
});

test('Opening places on the map and reaching objectives', async ({ page }) => {
  // Requirement: Dev mode. With dev mode on, the places on the map are listed, ticked while
  // shown, and ticking one shows it; the act's objectives are listed as a tree, ticked while
  // reached, and ticking one reaches it as the game would.
  await arrive(page);
  await page.getByRole('button', { name: /^Dev mode/ }).click();
  await page.getByRole('region', { name: 'Dev: items' }).getByRole('checkbox', { name: content.mapItem }).check();
  await devTab(page, 'Map');
  const places = page.getByRole('region', { name: 'Dev: places on the map' });
  const pub = places.getByRole('checkbox', { name: hotspotText('map', 'pub') });
  await expect(pub).not.toBeChecked();
  await pub.check();
  await devTab(page, 'Goals');
  const objectives = page.getByRole('region', { name: 'Dev: objectives' });
  await objectives.getByRole('checkbox', { name: goalText('meet-crows') }).check();
  await expectReached(page, 'meet-crows');
  await expect(objectives.getByRole('checkbox', { name: goalNamed('convince-sheryl') })).toBeVisible();
  await page.screenshot({ path: 'test-results/dev-mode-places.png' });
  await openMap(page);
  await clickHotspot(page, content.places.pub);
  await expect(game(page)).toHaveAttribute('data-scene', content.opening, { timeout: 10_000 });
});

test('Seeing a character\'s state', async ({ page }) => {
  // Requirement: Dev mode shows a character's state. While the player talks with a character, its brief and
  // triggers, as the backend sends them on the dev site, are shown beside the conversation.
  test.slow();
  await stubDialogue(page, () => ({
    line: 'Another musician. Wipe your paws.',
    options: [{ text: 'Nice pub.' }],
    ended: false,
    debug: {
      brief: 'You are the bartender of The Three Crows.',
      offered: ['lives-here'],
      settled: [],
      done: false,
      by_model: true,
    },
  }));
  await startOutsidePub(page);
  await enterPub(page);
  await clickHotspot(page, content.bartender);
  await expect(conversation(page)).toBeVisible({ timeout: 20_000 });
  // Dev mode goes on once she talks: its lists would cover the bartender in the bigger pub.
  await page.getByRole('button', { name: /^Dev mode/ }).click();
  const state = page.getByRole('region', { name: 'Dev: character state' });
  await expect(state).toContainText('You are the bartender of The Three Crows.');
  await expect(state).toContainText('lives-here');
  await page.screenshot({ path: 'test-results/dev-mode.png' });
  await conversation(page).getByRole('button', { name: 'Leave', exact: true }).click();
  await expect(state).toBeHidden();
  // Requirement: Dev mode's chat tab opens by itself, "A conversation starts": the tab before it is back.
  await expect(page.getByRole('region', { name: 'Dev: items' })).toBeVisible();
});

test('Going from one tab to another', async ({ page }) => {
  // Requirement: Dev mode's tabs, and Dev mode's lists by act.
  await arrive(page);
  await page.getByRole('button', { name: /^Dev mode/ }).click();
  const items = page.getByRole('region', { name: 'Dev: items' });
  const back = page.locator('.dev-steps button').first();
  await expect(items.getByRole('checkbox', { name: itemText('amp-manual') })).toBeVisible();
  await expect(items.getByRole('checkbox', { name: itemText('pumpkin') })).toHaveCount(0);
  await page.screenshot({ path: 'test-results/dev-mode-tabs.png' });
  const act = page.getByRole('combobox', { name: 'Show' });
  await act.selectOption({ label: 'Act 3' });
  await expect(items.getByRole('checkbox', { name: itemText('pumpkin') })).toBeVisible();
  await expect(items.getByRole('checkbox', { name: itemText('amp-manual') })).toHaveCount(0);
  await devTab(page, 'Goals');
  await page.screenshot({ path: 'test-results/dev-mode-tabs-act3.png' });
  await devTab(page, 'Band');
  await expect(page.getByRole('region', { name: 'Dev: band' })).toBeVisible();
  await expect(items).toBeHidden();
  await expect(act).toBeHidden();
  await expect(back).toBeVisible();
});

test("Seeing the band's state", async ({ page }) => {
  // Requirement: Dev mode. With dev mode on, the band's state is shown: the stats, and each band
  // member's mood, why, and how long since the player talked with them.
  await seedSave(page, {
    room: 'feed',
    act: '2',
    goals: [],
    flags: { 'page-made': true },
    week: 1,
    day: 5,
    weekStartDay: 0,
    band: [{ character: 'bob-marrow', instrument: 'ukulele' }],
    stats: { followers: 42, musicians: 1, practice: 0, instruments: 1 },
    stamps: { joined: { 'bob-marrow': { step: 0, day: 1 } } },
  });
  await page.goto('/');
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'feed');
  await skipLines(page);
  await page.getByRole('button', { name: /^Dev mode/ }).click();
  await devTab(page, 'Band');
  const band = page.getByRole('region', { name: 'Dev: band' });
  const bob = characterText('bob-marrow');
  await expect(band.getByRole('spinbutton', { name: statText('followers'), exact: true })).toHaveValue('42');
  await expect(band).toContainText(asPattern(`${bob} (${instrumentText('ukulele')}): unhappy`));
  await expect(band).toContainText('has been ignored too long');
  await band.locator('.dev-band-members').scrollIntoViewIfNeeded();
  await page.screenshot({ path: 'test-results/dev-mode-band.png' });
});

test('Editing the band and its numbers', async ({ page }) => {
  // Requirement: Dev mode edits the band. With dev mode on, each stat of its own is a number to
  // edit, and everyone who can play is listed, ticked while in the band; ticking one has them
  // join on the instrument chosen, unticking has them leave.
  await seedSave(page, {
    room: 'feed',
    act: '2',
    goals: [],
    flags: { 'page-made': true },
    week: 1,
    day: 1,
    weekStartDay: 0,
    band: [],
    stats: { followers: 3, musicians: 0, practice: 0, instruments: 0 },
  });
  await page.goto('/');
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'feed');
  await skipLines(page);
  await page.getByRole('button', { name: /^Dev mode/ }).click();
  await devTab(page, 'Band');
  const band = page.getByRole('region', { name: 'Dev: band' });
  const followersName = statText('followers');
  const bob = characterText('bob-marrow');
  const vocals = instrumentText('vocals');
  const followers = band.getByRole('spinbutton', { name: followersName, exact: true });
  await followers.fill('250');
  await followers.press('Enter');
  await expect(band.getByRole('spinbutton', { name: followersName, exact: true })).toHaveValue('250');
  await band.getByRole('combobox', { name: `${bob}'s instrument` }).selectOption({ label: vocals });
  await band.getByRole('checkbox', { name: bob }).check();
  await expect(band.locator('.dev-band-members')).toContainText(asPattern(`${bob} (${vocals})`));
  await band.getByRole('checkbox', { name: bob }).uncheck();
  await expect(band.locator('.dev-band-members')).toContainText('No one in the band yet.');
  await page.screenshot({ path: 'test-results/dev-mode-band-edit.png' });
});

test('Starting from a playtest preset', async ({ page }) => {
  // Requirement: Playtest presets. On the dev site and in local builds the title screen offers
  // ready-made games; starting one plays from where it is set up, and the saved game is untouched.
  test.slow();
  await page.goto('/');
  await expect(page.getByRole('button', { name: 'Continue' })).toBeHidden();
  await page.getByRole('button', { name: 'Presets (dev)' }).click();
  const presets = page.getByRole('list', { name: 'Playtest presets' });
  await expect(presets.getByRole('button', { name: asPattern(presetText('amps')) })).toBeEnabled();
  await page.screenshot({ path: 'test-results/dev-presets.png' });
  await presets.getByRole('button', { name: asPattern(presetText('case-board')) }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'detectives-office', { timeout: 15_000 });
  await skipLines(page);
  await expect(page.getByRole('dialog', { name: 'Case board' })).toBeVisible({ timeout: 20_000 });
  // Nothing was saved: back on the title screen there is still no game to continue.
  await page.reload();
  await expect(page.getByRole('button', { name: 'New game' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Continue' })).toBeHidden();
});

test.skip('Having a chat again', async ({ page }) => {
  // Character AI removed: real-game chats run deterministically from written trees/chats without AI backend history.
  // Requirement: Undoing a chat on the dev site. Replay chat undoes the chat, on the backend too,
  // and starts it again from its first line.
  test.slow();
  let turns = 0;
  const restored: unknown[] = [];
  await stubDialogue(page, (body) => {
    if ('conversation' in body) restored.push(body);
    else turns += 1;
    return {
      line: `Answer number ${turns}.`,
      options: [{ text: 'I am going to be a star.' }, { text: 'Nice hat.' }],
      ended: false,
      debug: { brief: '', offered: [], settled: null, done: false, by_model: true, before: { history: [], memories: [`turn ${turns}`] } },
    };
  });
  // Someone whose chat the AI improvises, waiting in the coach station.
  await arrive(page);
  await page.getByRole('button', { name: /^Dev mode/ }).click({ timeout: 30_000 });
  const again = page.getByRole('button', { name: /Replay chat/ });
  await expect(again).toBeDisabled();
  /** Skips on through the lines until the chat has the character's answer `n`. */
  const answered = (n: number) =>
    expect(async () => {
      const said = conversation(page).getByText(`Answer number ${n}.`);
      if (!(await said.isVisible())) await page.keyboard.press('.');
      await expect(said).toBeVisible({ timeout: 500 });
    }).toPass({ timeout: 60_000 });
  await talkTo(page, characterPattern('tina-turnip'));
  await answered(1);
  await conversation(page).getByRole('button', { name: /I am going to be a star/ }).click();
  await answered(2);
  await page.screenshot({ path: 'test-results/dev-replay-chat-before.png' });

  await again.click();
  await answered(3);
  await expect(conversation(page)).not.toContainText(/Answer number [12]/);
  expect(restored).toEqual([expect.objectContaining({ character: 'tina-turnip', conversation: { history: [], memories: ['turn 1'] } })]);
  await page.screenshot({ path: 'test-results/dev-replay-chat-after.png' });
});

test('Stepping back in a cutscene', async ({ page }) => {
  // Requirement: Stepping back on the dev site. Go in the list takes the game to a step and holds
  // there, with no Skip button over the scene; Play goes on from there, to where it would have ended.
  test.slow();
  await stubDialogue(page, () => ({ line: 'Mind the kerb.', options: [], ended: false }));
  await page.goto('/');
  await page.getByRole('button', { name: 'New game' }).click();
  const dev = page.getByRole('button', { name: /^Dev mode/ });
  await dev.click({ timeout: 30_000 });
  const firstLine = ARRIVAL[0]!;
  const lastLine = ARRIVAL[ARRIVAL.length - 1]!;
  const say = (text: string | RegExp) => expect(game(page)).toHaveAttribute('data-say', text, { timeout: 30_000 });
  await say(lastLine);
  // Any step is one click away in the list, however far back.
  await page.getByRole('tab', { name: 'Lines' }).click();
  const list = page.getByRole('region', { name: 'Dev: lines' });
  await list.getByRole('button', { name: `Go to: ${firstLine}` }).click();
  await say(firstLine);
  const speech = page.locator('.speech');
  // Longer than the line is up for as it plays: it is held.
  await page.waitForTimeout(4_000);
  await expect(speech).toBeVisible();
  await expect(list.locator('[aria-current=step]')).toContainText(firstLine);
  await expect(page.getByRole('button', { name: 'Skip the cutscene' })).toBeHidden();
  await page.screenshot({ path: 'test-results/dev-step-back-line.png' });
  // On again to a later one, and back with the key.
  await list.getByRole('button', { name: asPattern(`Go to: ${lastLine}`) }).click();
  await say(lastLine);
  await page.screenshot({ path: 'test-results/dev-step-back-on.png' });
  await list.getByRole('button', { name: `Go to: ${firstLine}` }).click();
  await say(firstLine);
  // The coach is still at the stop, on the beats before it drives off.
  const coach = hotspotText('coach-station', 'coach');
  await page.keyboard.press(',');
  await expect(list.locator('[aria-current=step]')).toContainText(`${coach} goes`);
  await page.keyboard.press(',');
  await expect(list.locator('[aria-current=step]')).toContainText(`${coach} moves`);
  await page.waitForTimeout(1_500);
  await page.screenshot({ path: 'test-results/dev-step-back-coach.png' });
  await page.getByRole('button', { name: 'Play', exact: true }).click();
  await say(firstLine);
  await expect(conversation(page)).toBeVisible({ timeout: 30_000 });
});

test('A line with a number in it', async ({ page }) => {
  // Requirement: Dev mode shows content warnings. The game plays, and the warning is in a tab of its own.
  const bundle = lighthouse((json) => {
    json['content/says.json'] = { says: [{ text: 'The beacon can be seen for 12 miles.' }] };
  });
  await serveBundle(page, 'lighthouse', bundle);
  await page.goto(bundleUrl('lighthouse'));
  await page.getByRole('button', { name: 'New game' }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'jetty');
  await page.getByRole('button', { name: /^Dev mode/ }).click();
  await devTab(page, 'Warnings');
  const warnings = page.getByRole('region', { name: 'Dev: content warnings' });
  await expect(warnings.getByRole('listitem')).toHaveText([/content\/says\.json says\[0\]\.text/]);
});
