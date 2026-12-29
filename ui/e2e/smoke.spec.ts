import { expect, test } from "@playwright/test";

test.describe("council-quant dashboard", () => {
  test("renders semantic landmarks, all 4 strategies + SPY, theme toggle, sorting, and zero errors", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    const pageErrors: string[] = [];
    const externalUrls: string[] = [];

    page.on("console", (msg) => {
      if (msg.type() === "error" || msg.type() === "warning") {
        consoleErrors.push(`${msg.type()}: ${msg.text()}`);
      }
    });
    page.on("pageerror", (err) => pageErrors.push(err.message));
    page.on("request", (req) => {
      const url = req.url();
      if (!url.startsWith("http://127.0.0.1:4173") && !url.startsWith("data:")) {
        externalUrls.push(url);
      }
    });

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/", { waitUntil: "networkidle" });
    await page.waitForFunction(() => Boolean((window as { __dashboardReady?: boolean }).__dashboardReady));

    // Semantic HTML5 landmarks and single H1
    await expect(page.locator("header")).toHaveCount(1);
    await expect(page.locator("nav")).toHaveCount(1);
    await expect(page.locator("main")).toHaveCount(1);
    await expect(page.locator("footer")).toHaveCount(1);
    await expect(page.locator("h1")).toHaveCount(1);

    // All 4 reproduced strategies + SPY benchmark in leaderboard
    const rows = page.locator("#leaderboard tbody tr");
    await expect(rows).toHaveCount(5);

    // Sort leaderboard by CAGR and verify aria-sort updates
    const cagrTh = page.locator("#leaderboard thead th", { hasText: "CAGR" });
    await cagrTh.locator("button").click();
    await expect(cagrTh).toHaveAttribute("aria-sort", "descending");
    await cagrTh.locator("button").click();
    await expect(cagrTh).toHaveAttribute("aria-sort", "ascending");

    // Theme toggle switches data-theme and persists across reload
    const initialTheme = await page.evaluate(() => document.documentElement.dataset.theme);
    const nextTheme = initialTheme === "light" ? "dark" : "light";
    await page.locator("header button[aria-pressed]").click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", nextTheme);

    await page.reload({ waitUntil: "networkidle" });
    await expect(page.locator("html")).toHaveAttribute("data-theme", nextTheme);

    // Charts and signals render
    await expect(page.locator("#equity svg.recharts-surface")).toHaveCount(1);
    await expect(page.locator("#drawdowns svg.recharts-surface")).toHaveCount(1);
    await expect(page.locator("#signals article")).toHaveCount(4);

    // Zero horizontal overflow at desktop
    const desktopOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth
    );
    expect(desktopOverflow).toBeLessThanOrEqual(1);

    // Zero horizontal overflow on a fresh 320px mobile load
    await page.setViewportSize({ width: 320, height: 800 });
    await page.goto("/", { waitUntil: "networkidle" });
    await page.waitForFunction(() => Boolean((window as { __dashboardReady?: boolean }).__dashboardReady));
    const mobileOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth
    );
    expect(mobileOverflow).toBeLessThanOrEqual(1);

    expect(consoleErrors).toEqual([]);
    expect(pageErrors).toEqual([]);
    expect(externalUrls).toEqual([]);
  });
});
