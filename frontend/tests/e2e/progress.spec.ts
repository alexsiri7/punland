import { expect, test, SAVE_KEY } from './fixtures';
import {
  clickHotspot,
  content,
  continueGame,
  enterPub,
  game,
  goal,
  goalNamed,
  hotspot,
  inventory,
  inventoryItem,
  newGame,
  seedSave,
  stubSaves,
  toNoticeboard,
  toOutsidePub,
  useItemOn,
  worldNamed,
  worlds,
} from './play';

// Browser persistence & UI smoke tests for openspec/specs/progress/spec.md.
// Pure stat changes, Act 1/3/4 progression chains, auto-fold/idle-think timers, and
// ranking boards are covered in tests/unit/content/progress-flow.test.ts.

test.use({ actionTimeout: 5_000 });

/** The saves the backend has been sent, read back. */
function backendSaves(saves: Map<string, string>): { room?: string; inventory?: { items?: string[] } }[] {
  return [...saves.values()].filter((save) => save.length > 0).map((save) => JSON.parse(save));
}

test('Closing and coming back', async ({ page, context }) => {
  // Requirement: Autosave. Progress is saved automatically, without signing up.
  const saves = new Map<string, string>();
  test.slow();
  await stubSaves(page, saves);
  await newGame(page);
  await toOutsidePub(page);
  await enterPub(page);
  await expect.poll(() => backendSaves(saves).some((save) => content.pubInterior.test(save.room ?? ''))).toBe(true);
  await page.close();

  const again = await context.newPage();
  await again.route('https://punland-api.interstellarai.net/**', (route) => route.fulfill({ json: { status: 'ok' } }));
  await stubSaves(again, saves);
  await continueGame(again);
  await expect(game(again)).toHaveAttribute('data-scene', content.pubInterior);
});

test('Continue keeps the inventory', async ({ page, context }) => {
  // Requirement: Autosave (inventory, #10). What the cat picked up is still carried, and
  // gone from its room, after closing the browser and coming back.
  const saves = new Map<string, string>();
  test.slow();
  await stubSaves(page, saves);
  await newGame(page);
  await toOutsidePub(page);
  await toNoticeboard(page);
  await clickHotspot(page, content.lessonFlyer);
  await expect(inventoryItem(page, content.lessonFlyer)).toBeAttached();
  await expect.poll(() => backendSaves(saves).some((save) => save.inventory?.items?.includes('lesson-flyer'))).toBe(true);
  await page.close();

  const again = await context.newPage();
  await stubSaves(again, saves);
  await again.addInitScript((key) => localStorage.removeItem(key), SAVE_KEY);
  await continueGame(again);
  await expect(game(again)).toHaveAttribute('data-scene', content.coOpRoom);
  await expect(inventoryItem(again, content.lessonFlyer)).toBeAttached();
  await expect(hotspot(again, content.lessonFlyer)).toHaveCount(0);
});

test('Continue drops what the content no longer has', async ({ page }) => {
  // Requirement: Story as content. A save from before a content change can name an item or a
  // room that is gone; Continue still resumes it, without them.
  const save = {
    version: 1,
    room: content.opening,
    savedAt: new Date().toISOString(),
    inventory: { items: ['broken-guitar', 'gone-item'], pickedUp: [] },
    journey: { left: { dream: { room: 'gone-room' } }, gathered: [] },
    flags: { 'dream-open': true },
  };
  await stubSaves(page, new Map());
  await page.addInitScript(([key, value]) => localStorage.setItem(key, value), [SAVE_KEY, JSON.stringify(save)] as const);
  await continueGame(page);
  await expect(game(page)).toHaveAttribute('data-scene', content.opening);
  await expect(inventoryItem(page, content.brokenGuitar)).toBeAttached();
  await expect(inventory(page).getByRole('listitem', { includeHidden: true })).toHaveCount(1);
  await worlds(page).getByRole('button', { name: worldNamed('dream') }).click();
  await expect(game(page)).toHaveAttribute('data-scene', 'dream');
});

test('Folding the goals panel', async ({ page }) => {
  // Requirements: Folding the goals panel, Goals seen while folded.
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: ['arrival', 'go-crows', 'meet-crows'],
    stats: content.newStats,
    inventory: { items: ['broken-guitar', 'guitar'], pickedUp: [] },
  });
  await continueGame(page);
  const header = page.getByRole('button', { name: /^Goals/ });
  const list = page.getByRole('list', { name: 'Goals' });
  await expect(header).toHaveAttribute('aria-expanded', 'true');
  await expect(list).toBeVisible();
  await header.click();
  await expect(header).toHaveAttribute('aria-expanded', 'false');
  await expect(list).toBeHidden();
  await expect(header).toHaveAccessibleName(/^Goals, \d+ to go: \S/);

  await page.reload();
  await page.getByRole('button', { name: 'Continue' }).click();
  await expect(header).toHaveAttribute('aria-expanded', 'false');

  await useItemOn(page, content.guitar, content.sherylCaw);
  await expect(goal(page, goalNamed('working-guitar'))).toBeChecked({ timeout: 15_000 });
  await expect(header).toHaveAttribute('aria-expanded', 'true');
  await expect(header).toHaveAttribute('aria-expanded', 'false', { timeout: 10_000 });
  await expect(list).toBeHidden();
});
