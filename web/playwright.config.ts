import { defineConfig, devices } from "@playwright/test";

const exe = process.env.PW_CHROMIUM ?? (process.env.CI ? undefined : "/opt/pw-browsers/chromium");
export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: "http://127.0.0.1:3100", trace: "off", launchOptions: { executablePath: exe, args: ["--no-sandbox"] } },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } },
    { name: "tablet", use: { viewport: { width: 820, height: 1100 } } },
    { name: "phone", use: { viewport: { width: 390, height: 800 } } },
  ],
  webServer: [
    { command: "python ../scripts/e2e_api.py", url: "http://127.0.0.1:8000/healthz", reuseExistingServer: false, timeout: 60_000 },
    { command: "RADAR_API=http://127.0.0.1:8000 npx next build && npx next start -p 3100", url: "http://127.0.0.1:3100", reuseExistingServer: false, timeout: 180_000 },
  ],
});
