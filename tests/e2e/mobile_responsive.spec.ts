import { expect, test } from "@playwright/test";

test.describe("Mobile responsive layout (390x844)", () => {
  test.use({ viewport: { width: 390, height: 844 } });

  for (const route of ["/pl", "/pl/integrals", "/pl/physics/rlc"]) {
    test(`no major horizontal overflow on ${route}`, async ({ page }) => {
      const resp = await page.goto(route);
      expect(resp?.status()).toBe(200);
      await page.waitForLoadState("networkidle");
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
      );
      expect(overflow).toBeLessThanOrEqual(4);
    });
  }
});
