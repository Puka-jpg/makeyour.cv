import { readFileSync } from "node:fs";
import { expect, test, type BrowserContext, type Page } from "@playwright/test";
import { authedApi, newUser, type Profile } from "./helpers";

test.describe.configure({ mode: "serial" });

let token = "";
const apiFor = (p: Page) => authedApi(p.request, token);

async function openExperience(page: Page) {
  await page.goto("/editor");
  await page.getByRole("navigation", { name: "Sections" }).getByRole("button", { name: /^Experience/ }).click();
}

async function editJob(page: Page) {
  await page.getByRole("button", { name: "Edit Dev, Acme" }).click();
}

async function save(page: Page) {
  await page.getByRole("button", { name: "Save", exact: true }).click();
}

// one context for the whole file: each page load rotates the refresh cookie,
// so a saved copy of it would be revoked by the next test
let context: BrowserContext;
let page: Page;

test.beforeAll(async ({ browser }) => {
  context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  ({ token } = await newUser(context, "editor"));
  page = await context.newPage();
});

test.afterAll(async () => {
  await context.close();
});

test("add a job, edit a bullet, it survives a reload", async () => {
  await openExperience(page);
  await page.getByRole("button", { name: "Add job" }).click();
  await page.getByLabel("Job title").fill("Dev");
  await page.getByLabel("Company").fill("Acme");
  await page.getByLabel("Location").fill("Pune");
  await page.getByLabel("Start date").fill("2023-01-01");
  await page.getByLabel("Bullets").fill("Built the first thing\nBuilt the second thing");
  await page.getByRole("button", { name: "Add job" }).last().click();
  await expect(page.getByText("Experience saved")).toBeVisible();

  await editJob(page);
  await page.getByLabel("Bullets").fill("Built the first thing\nShipped the edited second thing");
  await save(page);
  await expect(page.getByText("Experience saved").last()).toBeVisible();

  await openExperience(page);
  await editJob(page);
  await expect(page.getByLabel("Bullets")).toHaveValue("Built the first thing\nShipped the edited second thing");
  const profile = await apiFor(page).get<Profile>("/api/profile");
  expect(profile.experiences[0].achievements).toEqual([
    "Built the first thing",
    "Shipped the edited second thing",
  ]);
});

test("clearing location sticks after reload", async () => {
  await openExperience(page);
  await editJob(page);
  await page.getByLabel("Location").fill("");
  await save(page);
  await expect(page.getByText("Experience saved")).toBeVisible();

  await openExperience(page);
  await editJob(page);
  await expect(page.getByLabel("Location")).toHaveValue("");
  const profile = await apiFor(page).get<Profile>("/api/profile");
  expect(profile.experiences[0].location).toBeNull();
});

test("end date before start shows the reason and saves nothing", async () => {
  await openExperience(page);
  await editJob(page);
  await page.getByLabel("End date").fill("2022-01-01");
  await save(page);
  await expect(page.getByText("End date is before the start date")).toBeVisible();
  const profile = await apiFor(page).get<Profile & { experiences: { end_date: string | null }[] }>("/api/profile");
  expect(profile.experiences[0].end_date).toBeNull();
});

test("template choice survives a reload", async () => {
  await page.goto("/editor");
  const modern = page.getByRole("radio", { name: "Modern", exact: true });
  await modern.click();
  await expect(modern).toHaveAttribute("aria-checked", "true");
  await page.reload();
  await expect(page.getByRole("radio", { name: "Modern", exact: true })).toHaveAttribute("aria-checked", "true");
});

test("Download PDF saves a real PDF", async () => {
  await page.goto("/editor");
  const button = page.getByRole("button", { name: "Download PDF" });
  await expect(button).toBeEnabled({ timeout: 30_000 });
  const download = page.waitForEvent("download");
  await button.click();
  const file = await (await download).path();
  expect(readFileSync(file).subarray(0, 5).toString()).toBe("%PDF-");
});
