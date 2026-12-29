import type { Page } from '@playwright/test';
import { expect, test } from './fixtures';
import {
  choiceText,
  content,
  continueGame,
  conversation,
  game,
  having,
  holdItem,
  hotspot,
  hotspotIn,
  linesOf,
  nodeLine,
  pickNext,
  seedSave,
  skipLines,
  stubDialogue,
  talkTo,
} from './play';

// Acceptance tests for openspec/specs/dialogue/spec.md, "What is settled stays settled": once the
// cat has what he came to a character for, every turn tells the backend that the trigger is spent,
// whether it fired in a conversation or the goal was reached without the AI, and in later acts.

test.use({ actionTimeout: 5_000 });

type Sent = { reply: string | null; character: string; state?: { spent?: string[]; pending?: string[] } };
const OPTIONS = ['Okay.', 'Hm.', 'Bye.'].map((text) => ({ text }));

/** A stand-in model that records each turn and answers with a plain line. */
async function recording(page: Page): Promise<Sent[]> {
  const sent: Sent[] = [];
  await stubDialogue(page, (body) => {
    sent.push(body as Sent);
    return { line: body.reply === null ? '' : 'Darling!', options: OPTIONS, ended: false };
  });
  return sent;
}

const YES = 'sheryl-caw/saw-working-guitar';

test("Sheryl's yes without the AI is spent in her next conversation", async ({ page }) => {
  // Requirement: What is settled stays settled. The mended guitar used on Sheryl Caw (no AI)
  // reaches her goal without her trigger firing; talking to her afterwards, nobody asks for it again.
  test.setTimeout(90_000);
  const sent = await recording(page);
  await seedSave(page, {
    room: 'pub',
    act: '1',
    stats: content.newStats,
    goals: ['arrival', 'go-crows', 'meet-crows', 'shop-mend', 'new-string', 'fix-guitar'],
    addedGoals: ['become-star', 'go-crows', 'play-crows', 'convince-sheryl', 'convince-edgar', 'convince-russell', 'fix-guitar', 'working-guitar'],
    flags: { 'crows-explained': true, 'talked-sheryl-caw': true },
    fired: ['sheryl-caw/saw-broken-guitar'],
    inventory: { items: ['guitar', 'map'], pickedUp: ['map'] },
  });
  await continueGame(page);
  // Her Act 1 chat is a written one: her question is there until her yes, and then it is settled.
  await talkTo(page, content.sherylCaw);
  await expect(conversation(page)).toHaveAccessibleName(content.sherylCaw, { timeout: 30_000 });
  await expect(conversation(page).getByRole('button', { name: choiceText('sheryl-caw-act1', 'show-working', 'start') })).toBeVisible();
  await pickNext(page, 'sheryl-caw-act1', null, 'start');
  await expect(conversation(page)).toBeHidden({ timeout: 15_000 });

  // By Sheryl's hotspot button and Enter, not a click on the canvas: Dolly serving the tables can
  // walk between the pointer and Sheryl just as the click lands, and the guitar goes to her instead.
  await holdItem(page, content.guitar);
  await hotspot(page, content.sherylCaw).focus();
  await page.keyboard.press('Enter');
  await expect(game(page)).toHaveAttribute(
    'data-say',
    linesOf(having(hotspotIn('pub', 'sheryl-caw').interactions, { not: { goal: 'working-guitar' } }))[0]!,
    { timeout: 15_000 },
  );
  await skipLines(page);
  await talkTo(page, content.sherylCaw);
  await expect(conversation(page)).toHaveAccessibleName(content.sherylCaw, { timeout: 30_000 });
  await expect(conversation(page).getByRole('button', { name: choiceText('sheryl-caw-act1', 'after-yes', 'start') })).toBeVisible();
  await expect(conversation(page).getByRole('button', { name: choiceText('sheryl-caw-act1', 'show-working', 'start') })).toHaveCount(0);
  await expect(conversation(page).getByRole('button', { name: choiceText('sheryl-caw-act1', 'ask-vote-branch', 'start') })).toHaveCount(0);
  await pickNext(page, 'sheryl-caw-act1', 'after-yes', 'start');
  await expect(conversation(page)).toContainText(nodeLine('sheryl-caw-act1', 'after-yes'));
  // What the backend is told of it is what an Act 2 talk with her sends (below).
  expect(sent).toEqual([]);
});

test("In Act 2, Sheryl's yes is still spent", async ({ page }) => {
  // Requirement: What is settled stays settled. A new act starts with no goals reached, but what
  // the crows agreed to in Act 1 stays spent.
  test.setTimeout(90_000);
  const sent = await recording(page);
  await seedSave(page, {
    room: 'pub',
    act: '2',
    stats: content.newStats,
    goals: [],
    flags: { 'crows-explained': true, 'talked-sheryl-caw': true, 'first-show-played': true },
    fired: ['sheryl-caw/saw-broken-guitar'],
    inventory: { items: ['guitar', 'map', 'own-song'], pickedUp: ['map'] },
  });
  await continueGame(page);
  await talkTo(page, content.sherylCaw);
  await expect(conversation(page)).toHaveAccessibleName(content.sherylCaw);
  await expect.poll(() => sent.at(-1)?.state?.spent).toEqual(
    expect.arrayContaining([YES, 'second-crow/heard-own-song', 'third-crow/saw-approval']),
  );
  expect((sent.at(-1)?.state?.pending ?? []).filter((k) => k.startsWith('sheryl-caw/'))).toEqual([]);
});
