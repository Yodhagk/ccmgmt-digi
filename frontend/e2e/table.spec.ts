import { expect, test } from "@playwright/test";

test("long tables render a page of rows at a time", async ({ page }) => {
  const rows = Array.from({ length: 250 }, (_, i) => ({
    id: `p${i}`, paid_on: "2026-01-15", amount: "10.00", method: "upi", reference: `REF-${i}`,
    kind: "installment", status: "recorded", loan_id: "l1", card_id: null,
  }));
  await page.route("**/api/v1/payments", (route) => route.fulfill({ json: rows }));
  await page.goto("/login");
  await page.getByLabel("Email").fill("admin@demo.finedge.example");
  await page.getByLabel("Password").fill("Demo@Passw0rd");
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("navigation").getByRole("link", { name: "Payments" }).click();

  const bodyRows = page.locator("tbody tr");
  await expect(bodyRows).toHaveCount(100);
  await page.getByRole("button", { name: "Show more" }).click();
  await page.getByRole("button", { name: "Show more" }).click();
  await expect(bodyRows).toHaveCount(250);
  await expect(page.getByRole("button", { name: "Show more" })).toHaveCount(0);
});
