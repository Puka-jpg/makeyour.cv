import { expect, test } from "@playwright/test";
import { newUser, type Experience, type Profile } from "./helpers";

const BULLETS = ["Wrote the billing service", "Ran the event pipeline", "Owned the deploy scripts"];
const JOB_AD =
  "Senior Backend Engineer. Python, FastAPI, PostgreSQL, Kafka, Docker. Own CI/CD and mentor juniors.";

test("accept rewrites the bullet the suggestion quotes, skip changes nothing", async ({ page, context }) => {
  const { api } = await newUser(context, "tailor");
  const job = await api.post<Experience>("/api/experiences/", {
    job_title: "Engineer",
    company_name: "Ledger",
    start_date: "2022-01-01",
    achievements: BULLETS,
  });

  // shaped like SuggestionSchema; the index is off by one on purpose, the quoted text is right
  const suggestions = [
    {
      section: "experience",
      item_id: job.id,
      field: "achievements",
      index: 2,
      original: BULLETS[1],
      suggested: "Ran the Kafka event pipeline",
      reason: "Matches Kafka",
      added_terms: ["kafka"],
    },
    {
      section: "experience",
      item_id: job.id,
      field: "achievements",
      index: 0,
      original: BULLETS[0],
      suggested: "Wrote the billing service in FastAPI",
      reason: "Matches FastAPI",
      added_terms: [],
    },
  ];
  let calls = 0;
  await page.route("**/api/ai/tailor", async (route) => {
    calls++;
    await route.fulfill({
      json: { suggestions, requirements: [{ term: "FastAPI", covered: true }, { term: "Kafka", covered: false }] },
    });
  });

  await page.goto("/editor");
  await page.getByRole("button", { name: "Job match" }).click();
  await page.getByLabel("Paste the job ad").fill(JOB_AD);
  await page.getByRole("button", { name: "Get suggestions" }).click();
  await expect(page.getByRole("heading", { name: "2 suggested edits" })).toBeVisible();
  expect(calls).toBe(1);
  await expect(page.getByText("1 of 2 on your resume")).toBeVisible();
  await expect(page.getByRole("listitem", { name: "Kafka, not on your resume" })).toBeVisible();

  const kafka = page.getByRole("listitem").filter({ hasText: "Ran the Kafka event pipeline" });
  await expect(kafka.getByRole("note")).toContainText("Adds kafka.");
  await kafka.getByRole("button", { name: "Accept anyway" }).click();
  await expect(kafka.getByText("Accepted")).toBeVisible();

  const fastapi = page.getByRole("listitem").filter({ hasText: "billing service in FastAPI" });
  await fastapi.getByRole("button", { name: "Skip" }).click();
  await expect(fastapi.getByText("Skipped")).toBeVisible();

  const profile = await api.get<Profile>("/api/profile");
  expect(profile.experiences[0].achievements).toEqual([
    BULLETS[0],
    "Ran the Kafka event pipeline",
    BULLETS[2],
  ]);
});
