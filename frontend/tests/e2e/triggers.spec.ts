import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';
import {
  characterPattern,
  content,
  continueGame,
  conversation,
  game,
  goal,
  goalNamed,
  inventoryItem,
  itemText,
  seedSave,
  stubDialogue,
  talkTo,
  triggerLine,
  useItemOn,
} from './play';

// Browser smoke tests for triggers and mid-chat Show (openspec/specs/dialogue/spec.md).
// Full Act 1 written chats, offline trigger flows, AI-budget fallbacks, and Show-offline
// edge cases are covered in tests/unit/content/triggers-flow.test.ts.

test.use({ actionTimeout: 5_000 });

const OPTIONS = ['Okay.', 'Hm.', 'Bye.'].map((text) => ({ text }));

async function inThePub(
  page: Page,
  items: string[] = ['broken-guitar', 'map'],
  flags: Record<string, boolean> = {},
  goals: string[] = [],
): Promise<void> {
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: ['arrival', 'go-crows', 'meet-crows', ...goals],
    addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell'],
    stats: content.newStats,
    flags: { 'crows-explained': true, 'talked-sheryl-caw': true, ...flags },
    inventory: { items, pickedUp: ['map'] },
  });
  await continueGame(page);
}

test('Without the AI, the broken guitar shown to Sheryl', async ({ page }) => {
  // Requirement: Triggers without the AI. Using the broken guitar on Sheryl Caw sets off her
  // trigger: she says it is broken, and "Fix the guitar" appears.
  test.setTimeout(90_000);
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 503, body: '' }));
  await inThePub(page);
  await useItemOn(page, content.brokenGuitar, content.sherylCaw);
  await expect(game(page)).toHaveAttribute('data-say', triggerLine('sheryl-caw', 'saw-broken-guitar'), { timeout: 15_000 });
  await expect(goal(page, goalNamed('fix-guitar'))).not.toBeChecked({ timeout: 20_000 });
});

const BILLY = characterPattern('pub-regular-goat');
const PLATE = itemText('dirty-plate');
const MAP = itemText('map');

test('Show mid-chat fires a trigger without the AI judging it', async ({ page }) => {
  // Requirement: Showing a character an item. In the middle of a chat with Billy Gruff,
  // Show -> Map gets an in-character reaction and no fire; Show -> Plate fires licked-plate
  // deterministically even when the model stub never returns `fired`.
  test.setTimeout(120_000);
  const asked: { reply: string | null; showing?: string; fired?: string }[] = [];
  await stubDialogue(page, (body) => {
    asked.push({
      reply: body.reply,
      ...(body.showing !== undefined && { showing: body.showing }),
      ...(body.fired !== undefined && { fired: body.fired }),
    });
    if (body.reply === null && !body.showing) return { line: '', options: OPTIONS, ended: false };
    if (body.showing === MAP) return { line: "A map? I'd only eat it. I'm not a travel agent.", options: OPTIONS, ended: false };
    if (body.showing === PLATE) return { line: 'Now that is a plate worth meeting.', options: OPTIONS, ended: false };
    return { line: 'Got anything on you to eat?', options: OPTIONS, ended: false };
  });
  await inThePub(page, ['dirty-plate', 'map']);
  await talkTo(page, BILLY);
  await expect(conversation(page)).toHaveAccessibleName(BILLY, { timeout: 30_000 });
  await conversation(page).getByRole('textbox').fill('Hungry?');
  await conversation(page).getByRole('textbox').press('Enter');
  await expect(conversation(page)).toContainText('Got anything on you to eat?');

  await conversation(page).getByRole('button', { name: 'Show', exact: true }).click();
  await conversation(page).getByRole('list', { name: 'Items to show' }).getByRole('button', { name: MAP }).click();
  await expect(conversation(page)).toContainText('not a travel agent');
  await expect(inventoryItem(page, PLATE)).toBeAttached();
  expect(asked.at(-1)).toEqual({ reply: null, showing: MAP });

  await conversation(page).getByRole('button', { name: 'Show', exact: true }).click();
  await conversation(page).getByRole('list', { name: 'Items to show' }).getByRole('button', { name: PLATE }).click();
  await expect(conversation(page)).toContainText('a plate worth meeting');
  await expect(inventoryItem(page, PLATE)).toHaveCount(0, { timeout: 15_000 });
  expect(asked.at(-1)).toEqual({ reply: null, showing: PLATE, fired: 'licked-plate' });
});
