import { test } from "@playwright/test";

// Not a test: `SHOTS=1 npx playwright test screenshots --project=desktop` refreshes the README pictures from synthetic demo data.
test.skip(!process.env.SHOTS, "only when asked");
test("screenshots", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("img", { name: /Share of postings/ }).waitFor();
  await page.screenshot({ path: "../docs/screenshots/trends.png", fullPage: true });
  await page.goto("/gap");
  await page.getByLabel("Your CV").fill("Backend engineer. Python, PostgreSQL, Docker, some Rust and Go for microservices.");
  await page.getByLabel("Kind of job").fill("data engineer");
  await page.getByRole("button", { name: "Compare" }).click();
  await page.getByText(/Asked for and missing/).waitFor();
  await page.screenshot({ path: "../docs/screenshots/gap.png", fullPage: true });
});
