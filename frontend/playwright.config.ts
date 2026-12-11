import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  timeout: 120000,
  expect: { timeout: 15000 },
  workers: 1,
  fullyParallel: false,
  retries: 0,
  reporter: [
    ["list"],
    ["json", { outputFile: "../artifacts/public/frontend/playwright.json" }],
    ["junit", { outputFile: "../artifacts/public/frontend/playwright.xml" }],
  ],
  outputDir: "test-results",
  use: {
    actionTimeout: 15000,
    navigationTimeout: 30000,
    baseURL: process.env.UI_URL || "https://localhost:8443",
    channel: "chrome",
    ignoreHTTPSErrors: true,
    viewport: { width: 1440, height: 900 },
    locale: "ru-RU",
    screenshot: "only-on-failure",
    trace: "off",
  },
});
