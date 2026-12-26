import { expect, test } from "@playwright/test";

test.describe("Core solve flow across auto-detect and topic modes", () => {
  test("solves expression on /pl auto-detect page", async ({ page }) => {
    await page.goto("/pl");
    await expect(page.locator("body")).toBeVisible();
    const solveBtn = page.getByRole("button", { name: /Rozwiąż/i }).first();
    await expect(solveBtn).toBeVisible();
    await solveBtn.click();
    await expect(page.getByTestId("step-list").or(page.locator("[data-step-id]").first())).toBeVisible({
      timeout: 20_000,
    });
  });

  test("loads dedicated topic pages in PL and EN", async ({ page }) => {
    for (const route of [
      "/en",
      "/pl/derivatives",
      "/pl/integrals",
      "/pl/physics/rlc",
      "/pl/physics/thermo",
      "/pl/physics/mechanics",
      "/pl/physics/qm-1d",
    ]) {
      const resp = await page.goto(route);
      expect(resp?.status()).toBe(200);
      await expect(page.locator("main, body").first()).toBeVisible();
    }
  });
});
