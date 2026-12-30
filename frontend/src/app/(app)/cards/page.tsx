"use client";

import Link from "next/link";
import { Form, Load, Modal, options, Page, Panel } from "@/components/ui";
import { api, useApi, useMe, useWrite } from "@/lib/api";
import { useFormats, today, words } from "@/lib/format";

export default function Cards() {
  const { money, day, locale } = useFormats();
  const me = useMe();
  const cards = useApi<any[]>("/cards");
  const products = useApi<any[]>("/card-products", me.can("cards:read"));
  const customers = useApi<any[]>("/customers", me.can("cards:write"));
  const addProduct = useWrite((v: Record<string, string>) => api("/card-products", v));
  const issue = useWrite((v: Record<string, string>) => api("/cards", v));
  const verified = customers.data?.filter((c) => c.kyc_status === "verified") ?? [];

  return (
    <Page
      title="Cards"
      actions={
        <>
          {me.can("products:write") && (
            <Modal label="New card product">
              {(close) => (
                <Form
                  submit="Create product"
                  fields={[
                    { name: "name", label: "Product name" },
                    { name: "issuer_name", label: "Issuer" },
                    { name: "card_type", label: "Type", type: "select", options: options("credit", "secured", "corporate") },
                    { name: "apr", label: "APR (% a year)", type: "number" },
                    { name: "min_due_pct", label: "Minimum due (%)", type: "number", value: "5" },
                    { name: "min_due_floor", label: "Minimum due floor (₹)", type: "number", value: "200" },
                    { name: "late_fee", label: "Late fee (₹)", type: "number", value: "500" },
                    { name: "tax_rate_pct", label: "Tax on charges (%)", type: "number", value: "18" },
                    { name: "due_days", label: "Days to pay after statement", type: "number", value: "20" },
                  ]}
                  onSubmit={async (v) => {
                    await addProduct.mutateAsync(v);
                    close();
                  }}
                />
              )}
            </Modal>
          )}
          {me.can("cards:write") && (
            <Modal label="Issue card" primary>
              {(close) =>
                !verified.length || !products.data?.length ? (
                  <p className="text-muted">You need a KYC-verified customer and a card product first.</p>
                ) : (
                  <Form
                    submit="Issue card"
                    fields={[
                      { name: "customer_id", label: "Customer", type: "select", options: verified.map((c) => ({ value: c.id, label: c.full_name })) },
                      { name: "product_id", label: "Product", type: "select", options: products.data.map((p) => ({ value: p.id, label: p.name })) },
                      { name: "last4", label: "Last 4 digits only", type: "number" },
                      { name: "credit_limit", label: "Credit limit (₹)", type: "number" },
                      { name: "statement_day", label: "Statement day (1–28)", type: "number" },
                      { name: "opened_on", label: "Opened on", type: "date", value: today() },
                      { name: "expiry", label: "Expires on", type: "date" },
                    ]}
                    onSubmit={async (v) => {
                      await issue.mutateAsync(v);
                      close();
                    }}
                  />
                )
              }
            </Modal>
          )}
        </>
      }
    >
      <Load query={cards}>
        {(rows) =>
          rows.length ? (
            <ul className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {rows.map((card) => (
                <li key={card.id}>
                  <Link href={`/cards/${card.id}`} className="block rounded-2xl bg-gradient-to-br from-[#0b1f4d] via-[#173a8a] to-[#1a56db] p-5 text-white shadow-lg transition hover:-translate-y-0.5">
                    <div className="flex justify-between text-sm">
                      <span>{card.issuer_name}</span>
                      <span>{card.product_name}</span>
                    </div>
                    <p className="my-6 font-mono text-xl tracking-widest">•••• •••• •••• {card.last4}</p>
                    <div className="flex items-end justify-between">
                      <span>
                        <span className="block text-xs opacity-80">Available</span>
                        {money(card.available)}
                      </span>
                      <span className="rounded-full bg-white px-2 py-0.5 text-xs font-semibold text-[#0b1f4d]">{words(card.status)}</span>
                    </div>
                  </Link>
                  <p className="mt-2 px-1 text-sm text-muted">
                    Owed {money(card.balance)} of {money(card.credit_limit)} · {card.utilization_pct}% used
                  </p>
                </li>
              ))}
            </ul>
          ) : (
            <Panel>
              <p className="text-muted">No cards yet.</p>
            </Panel>
          )
        }
      </Load>
    </Page>
  );
}
