import { expect, test, type Page } from "@playwright/test";

async function open(page: Page, width = 1440) {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.setViewportSize({ width, height: 900 });
  await page.goto("/", { waitUntil: "networkidle" });
  await page.waitForFunction(() => Boolean((window as { __dashboardReady?: boolean }).__dashboardReady));
  return page.locator("#calculator");
}

test("calculator projects presets, weekly and monthly contributions, and resets", async ({ page }) => {
  const problems: string[] = [];
  page.on("console", (msg) => {
    if (msg.type() === "error" || msg.type() === "warning") problems.push(msg.type() + ": " + msg.text());
  });
  page.on("pageerror", (err) => problems.push(err.message));
  page.on("request", (req) => {
    const url = req.url();
    if (!url.startsWith("http://127.0.0.1:4173") && !url.startsWith("data:")) problems.push(url);
  });

  const section = await open(page);
  await page.getByRole("navigation", { name: "Sections" }).getByRole("link", { name: "Calculator" }).click();
  await expect(page).toHaveURL(/#calculator$/);
  await expect(section.getByRole("heading", { level: 2, name: "Project your own earnings" })).toBeVisible();
  await expect(section.getByRole("complementary", { name: "Calculator disclaimer" })).toContainText("survivorship-biased");
  await expect(section).toContainText("Research only, not financial advice.");
  await expect(section.getByTestId("calc-deposited")).toHaveText("$14,000.00");

  const picker = section.getByLabel("Asset or strategy", { exact: true });
  await expect(picker.locator("option")).toHaveCount(20);
  await picker.selectOption("strategy:hades_lowvol");
  await expect(section.getByRole("heading", { level: 3, name: "Hades low-volatility rotation" })).toBeVisible();

  await picker.selectOption("asset:BTC-USD");
  await section.getByLabel("Starting amount ($)", { exact: true }).fill("2000");
  await section.getByLabel("Contribution frequency", { exact: true }).selectOption("monthly");
  await section.getByLabel("Recurring contribution ($)", { exact: true }).fill("100");
  await section.getByLabel("Horizon unit", { exact: true }).selectOption("months");
  await expect(section.getByLabel("Investment horizon", { exact: true })).toHaveValue("60");
  await section.getByLabel("Investment horizon", { exact: true }).fill("12");
  await section.getByRole("button", { name: "Calculate", exact: true }).click();
  await expect(section.getByTestId("calc-deposited")).toHaveText("$3,200.00");
  await expect(section.getByRole("heading", { level: 3, name: "BTC-USD - Bitcoin" })).toBeVisible();
  await expect(section.locator('tbody tr[data-testid^="calc-case-"]')).toHaveCount(4);

  const final = await section.getByTestId("calc-final").textContent();
  await section.getByRole("button", { name: "Calculate", exact: true }).click();
  await expect(section.getByTestId("calc-final")).toHaveText(final ?? "");

  const chart = section.getByRole("group", { name: "Simulated portfolio value over time" });
  await chart.focus();
  await page.keyboard.press("End");
  await expect(section.getByText(/^1 year: expected/)).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(section.getByText(/^1 year: expected/)).toHaveCount(0);

  await section.getByLabel("Contribution frequency", { exact: true }).selectOption("none");
  await expect(section.getByLabel("Recurring contribution ($)", { exact: true })).toHaveCount(0);
  await expect(section.getByTestId("calc-deposited")).toHaveText("$2,000.00");
  await expect(section.getByTestId("calc-drawdown")).toHaveText("−$1,667.98");

  await section.getByText("Compare all preset assets and read the methodology").click();
  await expect(section.getByRole("region", { name: "Preset asset statistics table, scrollable" }).locator("tbody tr")).toHaveCount(14);

  await section.getByRole("button", { name: "Reset", exact: true }).click();
  await expect(picker).toHaveValue("strategy:spy");
  await expect(section.getByTestId("calc-deposited")).toHaveText("$14,000.00");
  expect(problems).toEqual([]);
});

test("custom asset shows gains and losses and validates inputs", async ({ page }) => {
  const section = await open(page);
  await section.getByLabel("Asset or strategy", { exact: true }).selectOption("custom");
  await expect(section.getByRole("status")).toContainText("Enter your custom asset assumptions");

  await section.getByRole("button", { name: "Calculate", exact: true }).click();
  await expect(section.getByLabel("Asset name", { exact: true })).toBeFocused();
  await expect(section.getByLabel("Asset name", { exact: true })).toHaveAttribute("aria-invalid", "true");
  await expect(section.getByTestId("calc-final")).toHaveCount(0);

  await section.getByLabel("Asset name", { exact: true }).fill("My diversified fund");
  await section.getByLabel("Expected annual return (%)", { exact: true }).fill("10");
  await section.getByLabel("Expected volatility (%)", { exact: true }).fill("0");
  await section.getByLabel("Worst drawdown (%)", { exact: true }).fill("30");
  await section.getByLabel("Starting amount ($)", { exact: true }).fill("1000");
  await section.getByLabel("Contribution frequency", { exact: true }).selectOption("none");
  await section.getByLabel("Investment horizon", { exact: true }).fill("1");

  await expect(section.getByTestId("calc-final")).toHaveText("$1,100.00");
  await expect(section.getByTestId("calc-profit")).toHaveText("+$100.00");
  await expect(section.getByTestId("calc-profit")).toHaveCSS("color", "rgb(52, 211, 153)");
  await expect(section.getByTestId("calc-drawdown")).toHaveText("−$300.00");

  await section.getByLabel("Expected annual return (%)", { exact: true }).fill("-10");
  await expect(section.getByTestId("calc-profit")).toHaveText("−$100.00");
  await expect(section.getByTestId("calc-profit")).toHaveCSS("color", "rgb(251, 113, 133)");
  await expect(section.getByTestId("calc-loss-probability")).toHaveText("100.0%");

  const theme = await page.evaluate(() => document.documentElement.dataset.theme);
  if (theme !== "light") await page.locator("header button[aria-pressed]").click();
  await expect(section.getByTestId("calc-profit")).toHaveCSS("color", "rgb(190, 18, 60)");

  await section.getByLabel("Starting amount ($)", { exact: true }).fill("-5");
  await section.getByLabel("Investment horizon", { exact: true }).fill("11");
  await expect(section.getByText("Enter a starting amount from $0 to $100,000,000.")).toBeVisible();
  await expect(section.getByLabel("Investment horizon", { exact: true })).toHaveAttribute("aria-invalid", "true");
  await expect(section.getByTestId("calc-final")).toHaveCount(0);

  await section.getByLabel("Starting amount ($)", { exact: true }).fill("0");
  await section.getByLabel("Investment horizon", { exact: true }).fill("10");
  await expect(section.getByText("Enter a starting amount greater than $0 or add recurring contributions.")).toBeVisible();
  await section.getByLabel("Contribution frequency", { exact: true }).selectOption("weekly");
  await section.getByLabel("Recurring contribution ($)", { exact: true }).fill("20");
  await expect(section.getByTestId("calc-deposited")).toHaveText("$10,400.00");
});

for (const width of [320, 390, 768]) {
  test("calculator fits a " + width + "px viewport", async ({ page }) => {
    await page.emulateMedia({ reducedMotion: "reduce" });
    const section = await open(page, width);
    await section.getByLabel("Asset or strategy", { exact: true }).selectOption("custom");
    await section.getByLabel("Asset name", { exact: true }).fill("A".repeat(60));
    await section.getByLabel("Expected annual return (%)", { exact: true }).fill("8");
    await section.getByLabel("Expected volatility (%)", { exact: true }).fill("20");
    await section.getByLabel("Worst drawdown (%)", { exact: true }).fill("35");
    await expect(section.locator("svg.recharts-surface")).toHaveCount(1);
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(1);
    const innerOverflow = await section.evaluate((el) => el.scrollWidth - el.clientWidth);
    expect(innerOverflow).toBeLessThanOrEqual(1);
  });
}
