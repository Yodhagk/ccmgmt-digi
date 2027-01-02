import { readFile } from "node:fs/promises";
import path from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

const statement = ["Date,Description,Amount", "03/01/2026,NETFLIX.COM,649.00", "03/02/2026,NETFLIX.COM,649.00",
  "20/02/2026,Late payment fee,500.00"].join("\n");

async function accessible(page: Page) {
  const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
  expect(result.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target).join(" ")}`)).toEqual([]);
}

test("a new user verifies their email, adds a card and uploads a statement", async ({ page }) => {
  await page.goto("/register?type=individual");
  await page.getByLabel("Account currency").selectOption("INR");
  await page.getByLabel("Your name").fill("Wallet Tester");
  await page.getByLabel("Email").fill(`wallet-${Date.now()}@example.com`);
  await page.getByLabel("Password").fill("SamplePassword42!");
  const registered = page.waitForResponse("**/api/v1/auth/register");
  await page.getByRole("button", { name: "Create account" }).click();
  const { challenge } = await (await registered).json();
  const code = await readFile(path.resolve(__dirname, "../test-results/mail", challenge), "ascii");
  await page.getByLabel("Verification code").fill(code);
  await page.getByRole("button", { name: "Verify email" }).click();
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();

  await page.getByRole("navigation").getByRole("link", { name: "My wallet" }).click();
  await page.getByRole("button", { name: "Add card" }).click();
  await page.getByLabel(/^Country/).selectOption("IN");
  await page.getByLabel(/^Bank/).selectOption("HDFC Bank");
  await page.getByLabel("Card nickname").fill("Daily");
  await page.getByLabel("Last 4 digits only").fill("4321");
  await accessible(page);
  await page.getByRole("button", { name: "Save card" }).click();
  await page.getByRole("link", { name: /Daily/ }).click();

  await page.getByLabel(/^Statement/).setInputFiles({ name: "jan.csv", mimeType: "text/csv", buffer: Buffer.from(statement) });
  await page.getByRole("button", { name: "Upload statement" }).click();
  await expect(page.getByText("jan.csv was analysed.")).toBeVisible();
  await expect(page.getByRole("table", { name: "Regular payments" })).toContainText("NETFLIX.COM");
  await expect(page.getByRole("table", { name: "Bank charges" })).toContainText("Late fee");
  await accessible(page);
});
