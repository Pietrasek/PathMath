import { expect, test } from "@playwright/test";

test.describe("Steps expand/collapse all (Decision 2A)", () => {
  test("solves a detailed derivative and toggles expand/collapse substeps", async ({ page }) => {
    await page.goto("/pl/derivatives");
    const solveBtn = page.getByRole("button", { name: /Rozwiąż/i }).first();
    await solveBtn.click();
    await expect(page.locator("body")).toContainText(/krok|Wynik|step/i, { timeout: 20_000 });
    const expandToggle = page
      .getByRole("button", { name: /Rozwiń wszystkie|Zwiń podkroki|Expand all|Collapse/i })
      .first();
    if (await expandToggle.isVisible()) {
      await expandToggle.click();
      await expandToggle.click();
    }
  });
});
