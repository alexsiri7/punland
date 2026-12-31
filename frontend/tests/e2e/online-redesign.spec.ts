import { expect, test } from './fixtures';
import {
  characterPattern,
  choiceText,
  clickHotspot,
  continueGame,
  found,
  game,
  hotspotIn,
  hotspotNamed,
  hotspotText,
  nodeLine,
  promptOf,
  seedSave,
  skipLines,
} from './play';

test('Online World redesign: Phone Map, Cookie-Bridge escalation & Bird Place', async ({ page }) => {
  test.slow();

  // 1. Phone Home Screen & Phone icon button
  await seedSave(page, {
    room: 'phone-map',
    act: '2',
    goals: [],
    flags: { 'online-open': true },
    stats: { followers: 0, musicians: 0, practice: 0, instruments: 1 },
  });
  await page.goto('/');
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'phone-map');
  await expect(page.getByRole('button', { name: 'Phone', exact: true })).toBeVisible();
  // Nothing but The Bird Place yet: the other apps come once they make sense.
  await expect(page.locator('[data-hotspot="bird-place"]')).toBeAttached();
  await expect(page.locator('[data-hotspot="greenroom"]')).toHaveCount(0);
  await expect(page.locator('[data-hotspot="band-stage"]')).toHaveCount(0);
  await page.waitForTimeout(400);
  await page.screenshot({ path: 'test-results/online-phone-map.png' });

  // 2. Cookie-Bridge: runs in the chat drawer (not a modal), Reject escalates without Leave, Accept gives deadpan Cookie and crosses to Bird Place
  await clickHotspot(page, hotspotNamed('phone-map', 'bird-place'));
  await expect(game(page)).toHaveAttribute('data-scene', 'cookie-bridge', { timeout: 15_000 });
  const chat = page.locator('.dialogue');
  await expect(chat).toBeVisible({ timeout: 15_000 });
  await expect(chat.getByRole('button', { name: 'Leave' })).toBeHidden();
  const reject1 = choiceText('cookie-badger-talk', 'rejected-all', 'accept-or-reject-all');
  const accept2 = choiceText('cookie-badger-talk', 'take-cookie', 'accept-or-reject-barnaby');
  await expect(chat.getByRole('button', { name: reject1 })).toBeVisible({ timeout: 20_000 });
  await page.screenshot({ path: 'test-results/online-cookie-bridge.png' });
  await chat.getByRole('button', { name: reject1 }).click();
  await expect(chat.getByRole('button', { name: accept2 })).toBeVisible({ timeout: 25_000 });
  await expect(chat).toContainText(nodeLine('cookie-badger-talk', 'reject-each-partner'));
  await chat.getByRole('button', { name: accept2 }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'feed', { timeout: 25_000 });
  // Billy Gruff admires the phone, and the chat with him opens (Alex, 2026-12-22).
  const leaveBilly = async () => {
    await expect(async () => {
      await skipLines(page);
      await expect(chat.getByRole('button', { name: 'Leave' })).toBeVisible({ timeout: 1_000 });
    }).toPass({ timeout: 40_000 });
    await expect(chat).toHaveAccessibleName(characterPattern('pub-regular-goat'));
    await chat.getByRole('button', { name: 'Leave' }).click();
    await expect(chat).toBeHidden();
  };
  await leaveBilly();
  await expect(page.locator('[data-hotspot="create-page"]')).toBeAttached();
  await expect(page.locator('[data-hotspot="page"]')).toHaveCount(0);
  await page.screenshot({ path: 'test-results/online-bird-place-before.png' });

  // Create Band Page -> Taz Devil whirlwind builds the corner!
  await clickHotspot(page, hotspotNamed('feed', 'create-page'));
  const naming = page.getByRole('dialog', { name: 'Name your band' });
  await naming.getByLabel('Band name').fill('The Alley Cats');
  await naming.getByRole('button', { name: 'Save' }).click();
  await expect(page.locator('[data-hotspot="page"]')).toBeAttached({ timeout: 20_000 });
  // Billy's chat opens only when he speaks to the cat: until then no empty drawer covers the new page.
  await expect(chat).toBeHidden();
  await page.waitForTimeout(350);
  await page.screenshot({ path: 'test-results/online-bird-place-taz.png' });
  await leaveBilly();
  await page.screenshot({ path: 'test-results/online-bird-place.png' });

  // Click Moon in upper-right sky -> transforms into Sun & bright Day Mode; click Sun -> back to Moon & Night!
  await clickHotspot(page, hotspotNamed('feed', 'moon'));
  await expect(game(page)).toHaveAttribute('data-online-day', 'true', { timeout: 15_000 });
  await expect(page.locator('[data-hotspot="sun"]')).toBeAttached();
  await expect(page.locator('[data-hotspot="moon"]')).toHaveCount(0);
  await page.waitForTimeout(400);
  await page.screenshot({ path: 'test-results/online-bird-place-day.png' });
  await skipLines(page);
  await clickHotspot(page, hotspotNamed('feed', 'sun'));
  await expect(game(page)).not.toHaveAttribute('data-online-day', 'true', { timeout: 15_000 });
  await expect(page.locator('[data-hotspot="moon"]')).toBeAttached();
});

test('Online World redesign: Doomscroll, Studio Filters, Act 3 Inbox, Trending & Bunny Taylor', async ({ page }) => {
  test.slow();

  // 3. Doomscroll Feed corridor
  await seedSave(page, {
    room: 'timeline',
    act: '2',
    goals: [],
    flags: { 'online-open': true, 'cookies-accepted': true, 'page-made': true },
    stats: { followers: 50, musicians: 1, practice: 0, instruments: 1 },
  });
  await page.goto('/');
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'timeline');
  await page.waitForTimeout(800);
  await page.screenshot({ path: 'test-results/online-doomscroll.png' });
  // Clicking a scrolling station walks Paws directly beside where it currently is on the belt and faces it
  const suggestedName = hotspotText('timeline', 'suggested');
  const hashtagName = hotspotText('timeline', 'hashtag');
  await expect
    .poll(async () => {
      const b = await page.getByRole('button', { name: suggestedName, exact: true }).boundingBox();
      return b !== null && b.x > 250 && b.x < 1000;
    }, { timeout: 15_000 })
    .toBe(true);
  // The belt keeps moving under the pointer (playtest 2026-12-22), so it is clicked where it is now
  // rather than waiting for it to hold still, as clickHotspot does.
  const station = await page.getByRole('button', { name: suggestedName, exact: true }).boundingBox();
  if (!station) throw new Error('the station has gone');
  await page.mouse.click(station.x + station.width / 2, station.y + station.height / 2);
  await expect(page.getByText(suggestedName).first()).toBeVisible({ timeout: 15_000 });
  // Nor does it stop while Paws reads it (playtest 2026-12-26): every station scrolls on under the line.
  // Read in the page, the line and the station in the same frame: round trips to a slow-drawing page
  // can outlast the line.
  await page.waitForFunction(
    (label) => {
      if (!document.querySelector('#game')?.getAttribute('data-say')) return false;
      const box = document.querySelector(`#game button[data-hotspot][aria-label="${label}"]`)?.getBoundingClientRect();
      if (!box?.width) return false;
      const seen = window as unknown as { beltFrom?: number };
      seen.beltFrom ??= box.x;
      return Math.abs(box.x - seen.beltFrom) > 10;
    },
    hashtagName,
    { timeout: 15_000 },
  );
  await page.screenshot({ path: 'test-results/online-doomscroll-inspect.png' });
  await skipLines(page);

  // 4. Photo Studio live filter
  await seedSave(page, {
    room: 'photo-booth',
    act: '2',
    goals: [],
    flags: { 'online-open': true, 'cookies-accepted': true, 'page-made': true },
    stats: { followers: 50, musicians: 1, practice: 0, instruments: 1 },
  });
  await page.goto('/');
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'photo-booth');
  const filterPrompt = promptOf(hotspotIn('photo-booth', 'filters'));
  const coffeeFilter = found(
    filterPrompt.options.find((o) => o.effects?.some((e) => e.set === 'studio-filter-coffee' && e.to === true)),
    'coffee filter option',
  );
  await clickHotspot(page, hotspotNamed('photo-booth', 'filters'));
  const filterDialog = page.getByRole('dialog', { name: filterPrompt.prompt });
  await expect(filterDialog).toBeVisible({ timeout: 15_000 });
  await filterDialog.getByRole('button', { name: coffeeFilter.text }).click();
  await expect(game(page)).toHaveAttribute('data-studio-filter', 'coffee', { timeout: 10_000 });
  await page.waitForTimeout(350);
  await page.screenshot({ path: 'test-results/online-photo-studio-coffee.png' });

  // 5. Act 3 WhatsApp Inbox lounge with Starchy & Husk + 42 UNREAD
  await seedSave(page, {
    room: 'inbox',
    act: '3',
    goals: ['find-out'],
    flags: {
      'online-open': true,
      'cookies-accepted': true,
      'page-made': true,
      'band-quit-msgs': true,
      'detectives-ad': true,
    },
    stats: { followers: 0, musicians: 0, practice: 0, instruments: 1 },
  });
  await page.goto('/');
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'inbox');
  await page.waitForTimeout(500);
  await page.screenshot({ path: 'test-results/online-inbox-act3.png' });
  // Walk to the right side of the lounge so the SEEN CRT eyes visibly track Paws across the room
  await clickHotspot(page, hotspotNamed('inbox', 'typing'));
  await page.waitForTimeout(1400);
  await page.screenshot({ path: 'test-results/online-inbox-eyes-right.png' });

  // 6. Clean Trending arena
  await seedSave(page, {
    room: 'trending',
    act: '2',
    goals: [],
    flags: { 'online-open': true, 'cookies-accepted': true, 'page-made': true },
    stats: { followers: 120, musicians: 2, practice: 1, instruments: 1 },
  });
  await page.goto('/');
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'trending');
  await page.waitForTimeout(500);
  await page.screenshot({ path: 'test-results/online-trending.png' });

  // 7. Bunny Taylor on the High Street
  await seedSave(page, {
    room: 'high-street',
    at: { x: -6.2, z: -0.75 },
    act: '1',
    goals: [],
    flags: {},
    stats: { followers: 0, musicians: 0, practice: 0, instruments: 1 },
  });
  await page.goto('/');
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', 'high-street');
  await page.waitForTimeout(500);
  await page.screenshot({ path: 'test-results/bunny-taylor-street.png' });
});
