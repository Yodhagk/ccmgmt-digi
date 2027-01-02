import { readFile, unlink } from "node:fs/promises";
import path from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

const SHOTS = process.env.SHOTS_DIR;

async function signIn(page: Page, handle: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(`${handle}@demo.finedge.example`);
  await page.getByLabel("Password").fill("Demo@Passw0rd");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
}

async function accessible(page: Page) {
  const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
  expect(result.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(" ")}`)).toEqual([]);
}

async function shot(page: Page, name: string) {
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}.png`, fullPage: true });
}

test("every staff page loads cleanly and passes accessibility checks in both themes", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/login");
  await accessible(page);
  await signIn(page, "admin");
  for (const theme of ["light", "dark"]) {
    await page.getByLabel("Theme").selectOption(theme);
    for (const name of ["Overview", "Cards", "Loans", "Transactions", "Payments", "Debt planner", "Calculators", "Customers", "Administration"]) {
      await page.getByRole("navigation").getByRole("link", { name, exact: true }).click();
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await expect(page.getByRole("status", { name: "Loading" })).toHaveCount(0);
      await expect(page.locator("main [role=alert]")).toHaveCount(0);
      await accessible(page);
      await shot(page, `${theme}-${name.replace(" ", "-")}`);
    }
  }
  expect(errors).toEqual([]);
});

test("finance records an EMI from the loan page", async ({ page }) => {
  await signIn(page, "finance");
  await page.getByRole("navigation").getByRole("link", { name: "Loans" }).click();
  await page.getByRole("link", { name: /^Vehicle/ }).click();
  await page.getByRole("button", { name: "Record payment" }).click();
  await page.getByLabel("Bank reference").fill("E2E-UTR-1");
  await page.getByRole("dialog").getByRole("button", { name: "Record payment" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
  await expect(page.getByRole("cell", { name: "E2E-UTR-1" })).toBeVisible();
  await shot(page, "loan-detail");
});

test("officer applies, analyst approves, finance disburses", async ({ page }) => {
  const signOut = () => page.getByRole("button", { name: "Sign out" }).click();
  await signIn(page, "officer");
  await page.getByRole("navigation").getByRole("link", { name: "Loans" }).click();
  await page.getByRole("button", { name: "New application" }).click();
  await page.getByLabel("Amount (₹)").fill("75000");
  await page.getByLabel("Interest rate (% a year)").fill("13");
  await page.getByLabel("Tenure (months)").fill("12");
  await page.getByRole("button", { name: "Submit application" }).click();
  await page.getByRole("row").filter({ hasText: "₹75,000.00" }).getByRole("link").click();
  await expect(page.getByRole("button", { name: "Decide application" })).toHaveCount(0);
  await page.waitForURL(/\/loans\/.+/);
  const url = page.url();
  await signOut();

  await signIn(page, "analyst");
  await page.goto(url);
  await page.getByRole("button", { name: "Decide application" }).click();
  await page.getByLabel("Reason").fill("Within policy");
  await page.getByRole("button", { name: "Save decision" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
  await signOut();

  await signIn(page, "finance");
  await page.goto(url);
  await page.getByRole("button", { name: "Record disbursement" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Record disbursement" }).click();
  await expect(page.getByRole("cell", { name: "Upcoming" })).toHaveCount(12);
});

test("customer sees only their own screens on a phone and can freeze a card", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await signIn(page, "customer");
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  await shot(page, "mobile-overview");
  await page.getByRole("button", { name: "Menu" }).click();
  await expect(page.getByRole("link", { name: "Administration" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Customers" })).toHaveCount(0);
  await page.getByRole("navigation").getByRole("link", { name: "Cards" }).click();
  await page.getByRole("link", { name: /4242/ }).click();
  await page.getByRole("button", { name: "Freeze" }).click();
  await expect(page.getByRole("button", { name: "Unfreeze" })).toBeVisible();
});

test("regional previews and browser protections", async ({ page }) => {
  const first = await page.goto("/");
  const headers = first!.headers();
  const policy = headers["content-security-policy"];
  expect(policy).toContain("frame-ancestors 'none'");
  expect(policy).toContain("form-action 'self'");
  expect(policy).toContain("object-src 'none'");
  expect(policy).not.toContain("unsafe-eval");
  expect(headers["permissions-policy"]).toContain("geolocation=()");
  const nonce = await page.locator("script").first().evaluate(node => (node as HTMLScriptElement).nonce);
  expect(nonce).toBeTruthy();
  expect(policy).toContain(`'nonce-${nonce}'`);
  const next = await page.reload();
  expect(next!.headers()["content-security-policy"]).not.toContain(nonce);
  for (const [region, code] of Object.entries({ EMEA: "EUR", NAM: "CAD", LATAM: "BRL", APAC: "AUD" })) {
    await page.getByRole("button", { name: region, exact: true }).click();
    await expect(page.locator("#regions")).toContainText(code + " · Due");
  }
  await page.getByRole("link", { name: /Start personal tracking/ }).click();
  await expect(page.getByLabel("Individual", { exact: true })).toBeChecked();
});

test("public preview and workspace entry", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("\u20b968,000")).toBeVisible();
  await page.getByRole("button", { name: "Loan", exact: true }).click();
  await expect(page.getByText("\u20b980,000")).toBeVisible();
  await accessible(page);
  await page.getByRole("link", { name: /Open workspace/ }).click();
  await expect(page).toHaveURL(/\/login/);
});

async function verifyRegistration(page: Page, currency: string) {
  await page.getByLabel("Account currency").selectOption(currency);
  const response = page.waitForResponse(r => r.url().endsWith("/auth/register"));
  await page.getByRole("button", { name: "Create account" }).click();
  const { challenge } = await (await response).json();
  expect(challenge).toMatch(/^[A-Za-z0-9_-]{43}$/);
  await expect(page.getByRole("heading", { name: "Check your email" })).toBeVisible();
  expect((await page.request.get("/api/v1/dashboard")).status()).toBe(401);
  const file = path.resolve(__dirname, "../test-results/mail", challenge);
  const code = await readFile(file, "ascii");
  await unlink(file);
  await page.getByLabel("Verification code").fill(code);
  await page.getByRole("button", { name: "Verify email" }).click();
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
  await expect(page.getByText(new RegExp(currency + " ·"))).toBeVisible();
}

test("register a workspace from the mobile landing page", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  await page.getByRole("link", { name: /Set up a workspace/ }).click();
  await expect(page).toHaveURL(/\/register/);
  await accessible(page);
  await page.getByLabel("Organization name").fill("Sample Advisory");
  await page.getByLabel("Employee ID").fill("OPS-402");
  await page.getByLabel("Your name").fill("Test Admin");
  await page.getByLabel("Email").fill(`sample-${Date.now()}@example.com`);
  await page.getByLabel("Password").fill("SamplePassword42!");
  await verifyRegistration(page, "USD");
  await expect(page.getByText(/Sample Advisory.*OPS-402/)).toBeVisible();
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
});

test("individual registration opens a private account", async ({ page }) => {
  await page.goto("/");
  await page.getByText("Register individually", { exact: false }).click();
  await expect(page.getByLabel("Individual", { exact: true })).toBeChecked();
  await expect(page.getByLabel("Employee ID")).toHaveCount(0);
  await page.getByLabel("Your name").fill("Sample Member");
  await page.getByLabel("Email").fill(`member-${Date.now()}@example.com`);
  await page.getByLabel("Password").fill("SamplePassword42!");
  await verifyRegistration(page, "EUR");
  await expect(page.getByText(/Sample Member.*Individual/)).toBeVisible();
  await expect(page.getByRole("link", { name: "Administration" })).toHaveCount(0);
});
