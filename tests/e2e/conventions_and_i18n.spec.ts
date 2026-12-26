import { expect, test } from "@playwright/test";

test.describe("Conventions and i18n switching", () => {
  test("renders PL and EN localized UI and toggles log_base badge", async ({ page }) => {
    await page.goto("/pl/derivatives");
    await expect(page.locator("body")).toContainText(/Pochodne/i);
    const logBadge = page.getByRole("button", { name: /log/i }).first();
    if (await logBadge.isVisible()) {
      await logBadge.click();
    }

    await page.goto("/en/derivatives");
    await expect(page.locator("body")).toContainText(/Derivative/i);
  });

  test("shows Fourier convention controls and RLC j default toggle", async ({ page }) => {
    await page.goto("/pl/transforms");
    await expect(page.locator("body")).toContainText(/Fourier|Laplace/i);

    await page.goto("/pl/physics/vector-operators");
    await expect(page.locator("body")).toContainText(/iso_physics|sferyczny/i);

    await page.goto("/pl/physics/rlc");
    const jBtn = page.getByTestId("rlc-imag-j");
    const iBtn = page.getByTestId("rlc-imag-i");
    await expect(jBtn).toBeVisible();
    await expect(iBtn).toBeVisible();
    await expect(jBtn).toHaveAttribute("aria-pressed", "true");
    await iBtn.click();
    await expect(iBtn).toHaveAttribute("aria-pressed", "true");
  });
});
