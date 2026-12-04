import { defineConfig, devices } from "@playwright/test";

/**
 * Browser smoke tests. Not part of `make test`: run `npm run e2e` against a running stack.
 * E2E_BASE_URL: frontend to test (default http://localhost:3000, the compose frontend).
 * CHROME_PATH: optional Chrome or Chromium binary; otherwise Playwright's own download is used.
 */
const executablePath = process.env.CHROME_PATH || undefined;

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL || "http://localhost:3000",
    trace: "off",
    launchOptions: {
      executablePath,
      // Software WebGL (SwiftShader) so the Three.js scene renders on machines without a GPU.
      args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"],
    },
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 900 } } }],
});
