import { expect, test } from "@playwright/test";
import { newUser } from "./helpers";

const FAKE_PDF = Buffer.from("%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n");

test("non-PDF is refused locally, double-click imports once", async ({ page, context }) => {
  const { api } = await newUser(context, "upload");
  // real data, so the refetch after the mocked import shows a saved profile
  await api.post("/api/experiences/", { job_title: "Dev", company_name: "Acme", start_date: "2023-01-01" });

  let uploads = 0;
  await page.route("**/api/cv_parser/upload_cv/", async (route) => {
    uploads++;
    await new Promise((r) => setTimeout(r, 800));
    // shaped like the real upload response
    await route.fulfill({
      json: {
        message: "CV parsed and saved successfully",
        parsed_summary: {
          personal_info: true,
          education_count: 0,
          experience_count: 1,
          project_count: 0,
          skills_count: 0,
        },
      },
    });
  });

  await page.goto("/editor");
  await page.getByRole("button", { name: "Import CV" }).first().click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();

  await dialog.locator("#cv-file").setInputFiles({ name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("hi") });
  await expect(dialog.getByRole("alert")).toHaveText("Choose a PDF file.");
  await expect(dialog.getByRole("button", { name: "Import CV" })).toBeDisabled();
  expect(uploads).toBe(0);

  await dialog.locator("#cv-file").setInputFiles({ name: "cv.pdf", mimeType: "application/pdf", buffer: FAKE_PDF });
  await dialog.getByRole("button", { name: "Import CV" }).dblclick();
  await expect(page.getByText("CV imported. Check each section.")).toBeVisible();
  await expect(dialog).toBeHidden();
  expect(uploads).toBe(1);
});
