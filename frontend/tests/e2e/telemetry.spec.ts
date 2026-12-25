import type { Page, Request } from '@playwright/test';
import { expect, test } from './fixtures';
import { arrive, clickHotspot, content, inventoryItem } from './play';

// Acceptance tests for openspec/specs/telemetry/spec.md: play events go to the backend in batches,
// the player can turn them off in Settings, and Settings' Send feedback sends a report.

interface Batch {
  events: { kind: string; data: Record<string, unknown> }[];
}

function batches(page: Page): Batch[] {
  const sent: Batch[] = [];
  page.on('request', (request: Request) => {
    if (request.method() === 'POST' && new URL(request.url()).pathname === '/telemetry') sent.push(request.postDataJSON() as Batch);
  });
  return sent;
}

const kinds = (sent: Batch[]) => sent.flatMap((b) => b.events.map((e) => e.kind));
/** Sends what waits now, as leaving the page does, instead of waiting for the next batch. */
const leave = (page: Page) => page.evaluate(() => window.dispatchEvent(new Event('pagehide')));

async function openSettings(page: Page) {
  await page.getByRole('button', { name: 'Settings' }).click();
  return page.getByRole('region', { name: 'Settings' });
}

test('Playing sends play events', async ({ page }) => {
  // Requirement: Play events.
  const sent = batches(page);
  await arrive(page);
  await clickHotspot(page, content.mapStand);
  await expect(inventoryItem(page, content.mapItem)).toBeAttached();
  await leave(page);
  await expect.poll(() => kinds(sent)).toContain('pickUp');
  expect(kinds(sent)[0]).toBe('start');
  const start = sent[0]!.events[0]!.data;
  expect(start).toMatchObject({ mode: 'continue', room: content.coachStation });
  const click = sent.flatMap((b) => b.events).find((e) => e.kind === 'interact' && e.data.hotspot === 'map-stand');
  expect(click?.data.came ?? []).toContain('pickedUp');
});

test('Turning sharing off', async ({ page }) => {
  // Requirement: Sharing play data is the player's choice.
  const sent = batches(page);
  await arrive(page);
  const settings = await openSettings(page);
  const share = settings.getByRole('checkbox', { name: 'Share play data' });
  await expect(share).toBeChecked();
  await page.screenshot({ path: test.info().outputPath('settings.png') });
  await share.uncheck();
  await page.keyboard.press('Escape');
  const before = kinds(sent).length;
  await clickHotspot(page, content.mapStand);
  await expect(inventoryItem(page, content.mapItem)).toBeAttached();
  await leave(page);
  await page.waitForTimeout(500);
  expect(kinds(sent).slice(before)).not.toContain('pickUp');
  await page.reload();
  expect(await page.evaluate(() => localStorage.getItem('punland.telemetry'))).toBe('off');
});

test('Sending feedback', async ({ page }) => {
  // Requirement: Feedback.
  let report: { message?: string; context?: Record<string, unknown> } = {};
  await page.route('**/feedback', async (route) => {
    report = route.request().postDataJSON() as typeof report;
    await route.fulfill({ status: 201, contentType: 'application/json', body: '{"ok":true}' });
  });
  await arrive(page);
  const settings = await openSettings(page);
  await settings.getByRole('button', { name: 'Send feedback…' }).click();
  const dialog = page.getByRole('dialog', { name: 'Send feedback' });
  await expect(dialog).toBeVisible();
  await dialog.getByRole('textbox', { name: 'Your feedback' }).fill("I can't find the map");
  await page.screenshot({ path: test.info().outputPath('feedback.png') });
  await dialog.getByRole('button', { name: 'Send' }).click();
  await expect(dialog.getByRole('status')).toHaveText('Thanks! Your feedback was sent.');
  expect(report.message).toBe("I can't find the map");
  expect(report.context).toMatchObject({ room: content.coachStation });
  expect(report.context?.save).toBeTruthy();
});

test('An empty report', async ({ page }) => {
  // Requirement: Feedback.
  let sentFeedback = false;
  await page.route('**/feedback', async (route) => {
    sentFeedback = true;
    await route.fulfill({ status: 201, body: '{}' });
  });
  await arrive(page);
  const settings = await openSettings(page);
  await settings.getByRole('button', { name: 'Send feedback…' }).click();
  const dialog = page.getByRole('dialog', { name: 'Send feedback' });
  await dialog.getByRole('button', { name: 'Send' }).click();
  await expect(dialog.getByRole('status')).toHaveText('Write something first.');
  expect(sentFeedback).toBe(false);
});

test('Your data, from Settings', async ({ page }) => {
  // Accounts spec, Requirement: Your data. The link ends the game and opens it on the title screen.
  await arrive(page);
  const settings = await openSettings(page);
  const link = settings.getByRole('link', { name: 'Your data…' });
  await link.scrollIntoViewIfNeeded();
  await page.screenshot({ path: test.info().outputPath('settings-your-data.png') });
  await link.click();
  await expect(page.getByRole('dialog', { name: 'Your data' })).toBeVisible();
  await expect(page.locator('#title-screen')).toBeVisible();
  await expect(page.locator('#game')).toBeHidden();
});
