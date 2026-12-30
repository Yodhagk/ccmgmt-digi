"use client";

import { useState } from "react";
import { Trend } from "@/components/charts";
import { Form, Page, Panel, Table } from "@/components/ui";
import { api, useApi, useMe } from "@/lib/api";
import { useFormats, words } from "@/lib/format";

export default function Debt() {
  const { money, day, locale } = useFormats();
  const me = useMe();
  const staff = me.can("loans:read");
  const customers = useApi<any[]>("/customers", staff);
  const [result, setResult] = useState<any>(null);
  if (staff && !customers.data) return <p role="status">Loading…</p>;
  const best = result?.plans.find((p: any) => p.strategy === "avalanche");

  return (
    <Page title="Debt planner">
      <Panel>
        <Form
          reset={false}
          submit="Compare strategies"
          fields={[
            ...(staff
              ? [{ name: "customer_id", label: "Customer", type: "select" as const, options: customers.data!.map((c) => ({ value: c.id, label: c.full_name })) }]
              : []),
            { name: "extra_monthly", label: "Extra payment each month (₹)", type: "number", value: "5000" },
          ]}
          onSubmit={async (v) => setResult(await api("/debt/plan", v))}
        />
      </Panel>
      {result && !result.debts.length && <Panel>No active debts for this customer.</Panel>}
      {best && (
        <>
          <Panel title="Strategies">
            <Table
              caption="Repayment strategy comparison"
              rows={result.plans}
              empty=""
              columns={[
                { head: "Strategy", cell: (p: any) => (p.strategy === "minimum" ? "Minimum payments only" : words(p.strategy)) },
                { head: "Debt-free by", cell: (p: any) => (p.feasible ? day(p.debt_free_date) : "Never at this payment") },
                { head: "Months", cell: (p: any) => p.months ?? "—", right: true },
                { head: "Total interest", cell: (p: any) => money(p.total_interest), right: true },
                { head: "Payoff order", cell: (p: any) => p.payoff_order.join(" → ") },
              ]}
            />
            <p className="mt-3 text-sm text-muted">
              Estimates only. Assumes fixed rates, no new spending, and that money freed by a cleared debt goes to the next one.
            </p>
          </Panel>
          <Panel title="Balance over time, avalanche">
            <Trend label="Projected total debt by month" x="month" y="balance" data={best.timeline.map((t: any) => ({ month: t.month, balance: Number(t.balance) }))} />
          </Panel>
          <Panel title="Current debts">
            <Table
              caption="Current debts"
              rows={result.debts}
              empty=""
              columns={[
                { head: "Debt", cell: (d: any) => words(d.name) },
                { head: "Rate", cell: (d: any) => `${Number(d.annual_rate)}%`, right: true },
                { head: "Monthly payment", cell: (d: any) => money(d.minimum_payment), right: true },
                { head: "Balance", cell: (d: any) => money(d.balance), right: true },
              ]}
            />
          </Panel>
        </>
      )}
    </Page>
  );
}
