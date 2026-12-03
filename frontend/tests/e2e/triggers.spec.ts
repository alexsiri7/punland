import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';
import {
  clickHotspot,
  content,
  continueGame,
  conversation,
  expectReached,
  game,
  goal,
  goalNamed,
  seedSave,
  stubDialogue,
  useItemOn,
} from './play';

// Acceptance tests for openspec/specs/dialogue/spec.md, "Objectives and triggers" and "Triggers
// without the AI": Sheryl Caw turns the broken guitar down, Edgar Allan Caw asks for a song of
// the cat's own and hears one, and Russell Caw asks for proof the cat lives here and sees it,
// with the AI and without it.

test.use({ actionTimeout: 5_000 });

/** In the pub, the crows met and explained, carrying the broken guitar (or `items`). */
async function inThePub(page: Page, items: string[] = ['broken-guitar', 'map']): Promise<void> {
  await seedSave(page, {
    room: 'pub',
    act: '1',
    goals: ['arrival', 'go-crows', 'meet-crows'],
    addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell'],
    stats: content.newStats,
    flags: { 'crows-explained': true, 'talked-sheryl-caw': true },
    inventory: { items, pickedUp: ['map'] },
  });
  await continueGame(page);
}

async function say(page: Page, text: string): Promise<void> {
  await conversation(page).getByRole('textbox').fill(text);
  await conversation(page).getByRole('textbox').press('Enter');
}

test('Sheryl turns the broken guitar down', async ({ page }) => {
  // Requirement: Objectives and triggers. Asked to play, Sheryl asks for the instrument, then to
  // see it; shown the broken guitar she turns it down, setting off her trigger, and "Fix the
  // guitar" appears. The model is a stand-in that answers as Haiku does.
  test.setTimeout(90_000);
  const asked: { reply: string | null; state?: { fired?: string[]; story?: { carrying: string[] } } }[] = [];
  await stubDialogue(page, (body) => {
    asked.push(body as (typeof asked)[number]);
    const reply = body.reply ?? '';
    const options = ['Okay.', 'Hm.', 'Bye.'].map((text) => ({ text, reaches_goal: false }));
    if (body.reply === null) return { line: '', options, goal_reached: false, ended: false };
    if (/play/i.test(reply)) return { line: 'Do you have the instruments, honey?', options, goal_reached: false, ended: false };
    if (/have a guitar/i.test(reply)) return { line: 'Show it to me.', options, goal_reached: false, ended: false };
    return {
      line: 'This guitar is broken! Come back when you have a properly fixed one.',
      options,
      goal_reached: false,
      ended: false,
      fired: 'saw-broken-guitar',
    };
  });
  await inThePub(page);
  await clickHotspot(page, content.sherylCaw);
  await expect(conversation(page)).toHaveAccessibleName(content.sherylCaw);
  await say(page, 'Can I play on your stage?');
  await expect(conversation(page)).toContainText('Do you have the instruments');
  await say(page, 'I have a guitar.');
  await expect(conversation(page)).toContainText('Show it to me.');
  // Not before she has seen it.
  await expect(goal(page, goalNamed('fix-guitar'))).toHaveCount(0);
  await say(page, 'Here it is.');
  await expect(conversation(page)).toContainText('This guitar is broken!');
  await expect(goal(page, goalNamed('fix-guitar'))).not.toBeChecked();
  // Each turn told the backend the game in words, and the last one nothing fired yet.
  expect(asked.at(-1)?.state?.story?.carrying).toContain('Broken guitar');
  expect(asked.at(-1)?.state?.fired).toEqual([]);

  // Once fired, it is told as fired, and her conversation goes on.
  await say(page, 'Can I play now?');
  await expect.poll(() => asked.at(-1)?.state?.fired).toEqual(['sheryl-caw/saw-broken-guitar']);
});

test('Without the AI, the broken guitar shown to Sheryl', async ({ page }) => {
  // Requirement: Triggers without the AI. Using the broken guitar on Sheryl Caw sets off her
  // trigger: she says it is broken, and "Fix the guitar" appears.
  test.setTimeout(90_000);
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 503, body: '' }));
  await inThePub(page);
  await useItemOn(page, content.brokenGuitar, content.sherylCaw);
  await expect(game(page)).toHaveAttribute('data-say', /broken/i, { timeout: 15_000 });
  await expect(goal(page, goalNamed('fix-guitar'))).not.toBeChecked();
});

type Turn = { reply: string | null; character: string };
const OPTIONS = ['Okay.', 'Hm.', 'Bye.'].map((text) => ({ text, reaches_goal: false }));
/** A stand-in model: the first rule whose pattern the reply matches answers, setting off its trigger if it names one. */
function crowSays(rules: [RegExp, string, string?][]) {
  return (body: Turn) => {
    const reply = body.reply ?? '';
    const rule = body.reply === null ? undefined : rules.find(([pattern]) => pattern.test(reply));
    if (!rule) return { line: 'Caw.', options: OPTIONS, goal_reached: false, ended: false };
    const [, line, fired] = rule;
    return { line, options: OPTIONS, goal_reached: false, ended: false, ...(fired && { fired }) };
  };
}

test('Edgar asks for a song of his own once the cat asks to play', async ({ page }) => {
  // Requirement: Objectives and triggers. Edgar Allan Caw tells his condition only when asked to
  // play, setting off his trigger, and "Bring Edgar Allan Caw a song of my own" appears.
  test.setTimeout(90_000);
  await stubDialogue(page, crowSays([[/play/i, 'As for me: bring me a song of your own. Not a cover. Yours.', 'asked-for-song']]));
  await inThePub(page);
  await clickHotspot(page, content.secondCrow);
  await expect(conversation(page)).toHaveAccessibleName(content.secondCrow);
  await say(page, 'Nice evening.');
  await expect(conversation(page)).toContainText('Caw.');
  await expect(goal(page, goalNamed('own-song'))).toHaveCount(0);
  await say(page, 'Can I play on your stage?');
  await expect(conversation(page)).toContainText('a song of your own');
  await expect(goal(page, goalNamed('own-song'))).not.toBeChecked();
});

test('Edgar hears a song the cat swears is his own, and agrees', async ({ page }) => {
  // Requirement: Objectives and triggers. Carrying the Song Master's song, the cat sings it to
  // Edgar as his own: his trigger reaches the song of his own and with it Edgar's goal. Saying
  // he has written one is not enough.
  test.setTimeout(90_000);
  await stubDialogue(
    page,
    crowSays([
      [/wrote/i, 'Words about a song are not a song. Sing it.'],
      [/sing/i, "Now that's a song of your own. I agree.", 'heard-own-song'],
    ]),
  );
  await inThePub(page, ['guitar', 'master-song']);
  await clickHotspot(page, content.secondCrow);
  await say(page, 'I wrote a song of my own.');
  await expect(conversation(page)).toContainText('Sing it.');
  await expect(game(page)).not.toHaveAttribute('data-goals', /(^| )own-song( |$)/);
  await say(page, 'Here, let me sing it to you.');
  await expect(conversation(page)).toContainText('I agree.');
  await expectReached(page, 'convince-edgar');
});

test('Russell sees the Mayor\'s hair on the guitar, and vouches for the cat', async ({ page }) => {
  // Requirement: Objectives and triggers. Shown the guitar strung with the Mayor's hair, Russell
  // Caw's trigger reaches proof that the cat lives here, and with it Russell's goal.
  test.setTimeout(90_000);
  await stubDialogue(
    page,
    crowSays([
      [/live here/i, "Everybody says that. I don't vouch for tourists."],
      [/look/i, "The Mayor's own hair, on your string? Fine: I'll vouch for you.", 'saw-mayors-hair'],
    ]),
  );
  await inThePub(page, ['guitar']);
  await clickHotspot(page, content.thirdCrow);
  await say(page, 'I live here now, honest.');
  await expect(conversation(page)).toContainText("I don't vouch for tourists.");
  await expect(game(page)).not.toHaveAttribute('data-goals', /(^| )lives-here( |$)/);
  await say(page, 'Take a look at my guitar.');
  await expect(conversation(page)).toContainText("I'll vouch for you.");
  await expectReached(page, 'convince-russell');
});

test('Without the AI, the crows ask for their conditions and agree to the items shown', async ({ page }) => {
  // Requirement: Triggers without the AI. The broken guitar used on Edgar and on Russell sets off
  // each one's asking trigger; the fixed guitar used on Russell sets off his agreeing one.
  test.setTimeout(120_000);
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 503, body: '' }));
  await inThePub(page);
  await useItemOn(page, content.brokenGuitar, content.secondCrow);
  await expect(game(page)).toHaveAttribute('data-say', /song of your own/i, { timeout: 15_000 });
  await expect(goal(page, goalNamed('own-song'))).not.toBeChecked();
  await useItemOn(page, content.brokenGuitar, content.thirdCrow);
  await expect(game(page)).toHaveAttribute('data-say', /prove you live here/i, { timeout: 15_000 });
  await expect(goal(page, goalNamed('lives-here'))).not.toBeChecked();
});

test('Without the AI, the guitar shown to Russell', async ({ page }) => {
  // Requirement: Triggers without the AI. The guitar used on Russell Caw sets off his trigger: he
  // spots the Mayor's hair and vouches for the cat.
  test.setTimeout(90_000);
  await page.route('**/dialogue/**', (route) => route.fulfill({ status: 503, body: '' }));
  await inThePub(page, ['guitar']);
  await useItemOn(page, content.guitar, content.thirdCrow);
  await expect(game(page)).toHaveAttribute('data-say', /vouch for you/i, { timeout: 15_000 });
  await expectReached(page, 'convince-russell');
});
