import { expect, test } from "./fixtures";
import {
  clickHotspot,
  continueGame,
  game,
  hotspotNamed,
  seedSave,
  skipLines,
  worldNamed,
  worlds,
} from "./play";

// What is new in the online world flashes, and so do the doors that lead to it and the Online
// world's button while the player is on the street (Alex, 2026-12-10; rules `news`). Only what is
// new about the player since they first came in flashes, not everything on the first visit
// (Alex, 2026-12-12). In another online room, the Phone button flashes while it leads to news
// (Alex, 2026-12-21).

// A morning of Act 2: Online opens the morning after the phone is found.
const act2Online = {
  act: "2",
  day: 1,
  goals: [],
  // Billy Gruff has told him what a band needs, so clicking him tags him (Alex, 2026-12-22).
  addedGoals: ["prime-slot", "top-charts"],
  flags: { "page-made": true, "online-open": true },
  stats: { followers: 9, musicians: 0, practice: 0, instruments: 0 },
};

test("Only what comes after the first visit flashes, until it is looked at, and the Online world with it", async ({
  page,
}) => {
  test.slow();
  await seedSave(page, { room: "feed", ...act2Online });
  await page.goto("/");
  await continueGame(page);
  await expect(game(page)).toHaveAttribute("data-scene", "feed");
  await skipLines(page);
  // The first visit: nothing is new, though the daily actions are there to do.
  await expect(page.locator('[data-hotspot="superfan"]')).toBeAttached();
  await expect(page.locator("[data-hotspot][data-new]")).toHaveCount(0);
  await page.screenshot({ path: "/tmp/punland-news-feed.png" });

  // Billy's mates follow the band: ten followers, and the first followers come onto the page.
  await clickHotspot(page, hotspotNamed("feed", "superfan"));
  // He's walked to first, then the post comes up.
  await expect(game(page)).not.toHaveAttribute("data-say", "", { timeout: 15_000 });
  await skipLines(page);
  const followers = page.locator('[data-hotspot="followers-10"]');
  await expect(followers).toHaveAttribute("data-new", "");
  await expect(page.locator('[data-hotspot="superfan"]')).not.toHaveAttribute("data-new", "");
  // The news is in this room: the phone has nothing else to show.
  const phone = page.getByRole("button", { name: "Phone" });
  await expect(phone).not.toHaveAttribute("data-new", "");

  // In another online room, the phone flashes while the feed's news is unseen (Alex, 2026-12-21).
  await phone.click();
  await expect(game(page)).toHaveAttribute("data-scene", "phone-map");
  await clickHotspot(page, hotspotNamed("phone-map", "trending"));
  // The cat walks the width of the phone to it first, then the room loads.
  await expect(game(page)).toHaveAttribute("data-scene", "trending", {
    timeout: 20_000,
  });
  await skipLines(page);
  await expect(page.getByRole("button", { name: "Phone" })).toHaveAttribute("data-new", "");
  await page.screenshot({ path: "/tmp/punland-news-phone.png" });

  // From the street, the Online world flashes while that is unseen.
  await worlds(page).getByRole("button", { name: worldNamed("street") }).click();
  await expect(game(page)).not.toHaveAttribute("data-scene", "feed");
  await skipLines(page);
  const leave = page.getByRole("button", { name: "Leave" });
  if (await leave.isVisible()) await leave.click();
  await expect(
    worlds(page).getByRole("button", { name: worldNamed("online") }),
  ).toHaveAttribute("data-new", "");
  await page.screenshot({ path: "/tmp/punland-news-street.png" });
});
