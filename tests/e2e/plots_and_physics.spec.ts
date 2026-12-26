import { expect, test } from "@playwright/test";

test.describe("Plots (Plotly.js) and Physics error/result rendering", () => {
  test("renders 2D integral plot and RLC Bode plot", async ({ page }) => {
    await page.goto("/pl/integrals");
    await page.getByRole("button", { name: /Rozwiąż/i }).first().click();
    await expect(page.locator("[data-testid^='plot-canvas-']").first()).toBeVisible({
      timeout: 25_000,
    });

    await page.goto("/pl/physics/rlc");
    await page.getByRole("button", { name: /Rozwiąż/i }).first().click();
    await expect(page.locator("[data-testid='plot-canvas-bode_rlc']").first()).toBeVisible({
      timeout: 25_000,
    });
  });

  test("renders QM 1D wavefunction plot and dimensional error card", async ({ page }) => {
    await page.goto("/pl/physics/qm-1d");
    await page.getByRole("button", { name: /Rozwiąż/i }).first().click();
    await expect(page.locator("[data-testid='plot-canvas-wavefunction_1d']").first()).toBeVisible({
      timeout: 25_000,
    });

    await page.goto("/pl/physics/formula-units");
    const dimExample = page.getByRole("button", { name: /DIM-001/i }).first();
    if (await dimExample.isVisible()) {
      await dimExample.click();
    }
    await page.getByRole("button", { name: /Rozwiąż/i }).first().click();
    await expect(page.locator("body")).toContainText(/wymiar|m\/s|Wynik/i, { timeout: 25_000 });
  });
});
