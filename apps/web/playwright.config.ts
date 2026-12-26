import { defineConfig } from "@playwright/test";
import fs from "node:fs";

const chromePath = "/usr/bin/google-chrome";
const useSystemChrome = fs.existsSync(chromePath);

export default defineConfig({
  testDir: "../../tests/e2e",
  timeout: 30_000,
  retries: 1,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL || "http://localhost:3000",
    headless: true,
    launchOptions: {
      ...(useSystemChrome ? { executablePath: chromePath } : {}),
      args: ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"],
    },
  },
  projects: [
    {
      name: "desktop",
      use: { viewport: { width: 1280, height: 800 } },
    },
  ],
});
