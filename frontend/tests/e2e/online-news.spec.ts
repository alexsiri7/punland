import { expect, test } from "./fixtures";
import {
  clickHotspot,
  continueGame,
  game,
  seedSave,
  skipLines,
  worlds,
} from "./play";

// What is new in the online world flashes, and so do the doors that lead to it and the Online
// world's button while the player is on the street (Alex, 2026-12-10; rules `news`).

const act2Online = {
  act: "2",
  goals: [],
  flags: { "page-made": true, "online-open": true },
  stats: { followers: 42, musicians: 0, practice: 0, instruments: 0 },
};

test("New things in the online world flash until tried, and so do the doors to them", async ({
  page,
}) => {
  test.slow();
  await seedSave(page, { room: "feed", ...act2Online });
  await page.goto("/");
  await continueGame(page);
  await expect(game(page)).toHaveAttribute("data-scene", "feed");
  await skipLines(page);
  const superfan = page.locator('[data-hotspot="superfan"]');
  await expect(superfan).toHaveAttribute("data-new", "");
  // The timeline leads to the trending page's daily lamp.
  await expect(page.locator('[data-hotspot="to-timeline"]')).toHaveAttribute(
    "data-new",
    "",
  );
  await expect(page.locator('[data-hotspot="likes"]')).not.toHaveAttribute(
    "data-new",
    "",
  );
  await page.screenshot({ path: "/tmp/punland-news-feed.png" });

  await clickHotspot(page, "Billy Gruff");
  await skipLines(page);
  await expect(superfan).not.toHaveAttribute("data-new", "");
});

test("The Online world flashes from the street while it holds something new", async ({
  page,
}) => {
  test.slow();
  await seedSave(page, { room: "coach-station", ...act2Online });
  await page.goto("/");
  await continueGame(page);
  await expect(game(page)).toHaveAttribute("data-scene", "coach-station");
  await skipLines(page);
  // Someone may come up for a chat on arrival.
  const leave = page.getByRole("button", { name: "Leave" });
  if (await leave.isVisible()) await leave.click();
  await expect(
    worlds(page).getByRole("button", { name: "Online" }),
  ).toHaveAttribute("data-new", "");
  await page.screenshot({ path: "/tmp/punland-news-street.png" });
});
