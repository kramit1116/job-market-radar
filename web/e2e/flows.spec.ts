import { expect, test } from "@playwright/test";

test("trends show sample sizes and mark months with too few postings", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /Which skills/ })).toBeVisible();
  const chart = page.getByRole("img", { name: /Share of postings asking for Python/ });
  await expect(chart).toBeVisible();
  await expect(chart.getByText(/^n=\d+$/).first()).toBeVisible();
  await expect(page.getByText(/Based on \d+ postings/)).toBeVisible();
});

test("a skill that is not in the taxonomy says so instead of showing an error", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Skill", { exact: true }).fill("COBOL");
  await page.getByRole("button", { name: "Show" }).click();
  await expect(page.getByText(/“COBOL” is not a skill in the taxonomy/)).toBeVisible();
  await expect(page.locator(".state.error")).toHaveCount(0);
});

test("co-occurrence lists other skills with counts", async ({ page }) => {
  await page.goto("/cooccurrence");
  await expect(page.getByRole("table")).toBeVisible();
  await expect(page.getByText(/of \d+ postings ask for Python/)).toBeVisible();
  await page.getByLabel("Skill").fill("NotASkill");
  await page.getByRole("button", { name: "Show" }).click();
  await expect(page.getByText(/“NotASkill” is not a skill in the taxonomy/)).toBeVisible();
  await expect(page.locator(".state.error")).toHaveCount(0);
});

test("search, save a search, reload and use it; the server never sees the saved list", async ({ page }) => {
  const seen: string[] = [];
  page.on("request", (r) => seen.push(r.url() + " " + (r.postData() ?? "")));
  await page.goto("/search");
  await page.getByLabel("Query").fill("kubernetes platform engineer");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByRole("list", { name: "Results" })).toBeVisible();
  await page.getByRole("button", { name: "Save this search" }).click();
  await page.reload();
  const saved = page.getByRole("region", { name: "Saved searches" });
  await expect(saved.getByText("kubernetes platform engineer (hybrid)")).toBeVisible();
  await saved.getByRole("button", { name: /kubernetes platform engineer/ }).first().click();
  await expect(page.getByRole("list", { name: "Results" })).toBeVisible();
  expect(seen.filter((u) => u.includes("saved")).length).toBe(0);
});

test("skill gap: the CV text is never sent to any server", async ({ page }) => {
  const CV = "MARKER-CV-7731 Experienced engineer: Python, PostgreSQL, Docker and some Rust.";
  const requests: { url: string; body: string }[] = [];
  page.on("request", (r) => requests.push({ url: r.url(), body: r.postData() ?? "" }));
  await page.goto("/gap");
  await page.getByLabel("Your CV").fill(CV);
  await expect(page.getByRole("status").filter({ hasText: /skills found/ })).toContainText("skills found in your CV");
  await page.getByLabel("Kind of job").fill("data engineer");
  await page.getByRole("button", { name: "Compare" }).click();
  await expect(page.getByText(/Asked for and missing from your CV/)).toBeVisible();
  for (const r of requests) {
    expect(decodeURIComponent(r.url)).not.toContain("MARKER-CV");
    expect(r.body).not.toContain("MARKER-CV");
    expect(r.url).not.toContain("Experienced");
  }
  expect(requests.some((r) => r.url.includes("/api/search"))).toBe(true);
});

test("the API being down shows an error with a retry, not a blank page", async ({ page }) => {
  await page.route("**/api/trends**", (r) => r.fulfill({ status: 503, body: "down" }));
  await page.goto("/");
  await expect(page.locator(".state.error")).toContainText("503");
  await expect(page.getByRole("button", { name: "Try again" })).toBeVisible();
});

test("no horizontal scroll at this width and the keyboard reaches the main controls", async ({ page }) => {
  await page.goto("/");
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  await page.keyboard.press("Tab");
  await expect(page.locator(":focus")).toBeVisible();
});

test("generated data says so on every page, and its postings are not links to nowhere", async ({ page }) => {
  for (const path of ["/", "/cooccurrence", "/search", "/gap"]) {
    await page.goto(path);
    await expect(page.getByRole("complementary", { name: "About this data" })).toContainText("companies are invented");
  }
  await page.goto("/search");
  await page.getByLabel("Query").fill("data engineer");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByRole("list", { name: "Results" })).toBeVisible();
  await expect(page.getByRole("list", { name: "Results" }).getByRole("link")).toHaveCount(0);
});

test("skill gap: the sample CV gives a comparison in one click", async ({ page }) => {
  await page.goto("/gap");
  await page.getByRole("button", { name: "Try it with a sample CV" }).click();
  await expect(page.getByText(/Asked for and missing from your CV/)).toBeVisible();
  await expect(page.getByRole("cell", { name: "Python", exact: true })).toBeVisible();
});
