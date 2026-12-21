import { expect, test } from "@playwright/test";
import { freshEmail, PASSWORD, signupApi, submitLogin } from "./helpers";

test("signup lands in the editor, logout leaves it", async ({ page }) => {
  await page.goto("/signup");
  await page.getByLabel("First name").fill("Ann");
  await page.getByLabel("Last name").fill("Lee");
  await page.getByLabel("Email").fill(freshEmail("signup"));
  await page.getByLabel("Password").fill(PASSWORD);
  // signup then login, either can hit the per-IP auth limit when runs repeat
  for (let attempt = 0; attempt < 3; attempt++) {
    const auth = page.waitForResponse((r) => /\/api\/auth\/(signup|login)$/.test(r.url()) && r.status() !== 201);
    await page.getByRole("button", { name: "Create account" }).click();
    if ((await auth).status() !== 429) break;
    await page.waitForTimeout(61_000);
  }

  await expect(page).toHaveURL(/\/editor/);
  await expect(page.getByRole("navigation", { name: "Sections" })).toBeVisible();

  await page.getByRole("button", { name: "Account" }).click();
  await page.getByRole("menuitem", { name: "Log out" }).click();
  await expect(page).not.toHaveURL(/\/editor/);
  await page.goto("/editor");
  await expect(page).toHaveURL(/\/login/);
});

test("wrong password errors, mixed-case email logs in, hostile next stays on site", async ({ page, context }) => {
  const email = await signupApi(context, "login");

  await page.goto("/login");
  await submitLogin(page, email, "wrong-password");
  await expect(page.getByRole("alert").filter({ hasText: "Invalid email or password" })).toBeVisible();

  await page.goto("/login?next=/%5Cexample.org");
  await submitLogin(page, email.toUpperCase(), PASSWORD);
  await expect(page).toHaveURL(new URL("/editor", test.info().project.use.baseURL).href);
});
