"use client";

import Link from "next/link";
import { Bars } from "@/components/charts";
import { Load, Page, Panel, Stat, Table } from "@/components/ui";
import { useApi } from "@/lib/api";
import { useFormats, words } from "@/lib/format";

export default function Overview() {
  const { money, day, locale } = useFormats();
  const query = useApi("/dashboard");
  return (
    <Page title="Overview">
      <Load query={query}>
        {(d: any) => (
          <>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Stat label="Total outstanding" value={money(d.total_outstanding)} />
              <Stat label="Monthly EMI" value={money(d.monthly_emi)} />
              <Stat label="Overdue" value={money(d.overdue)} tone={Number(d.overdue) > 0 ? "bad" : "good"} />
              <Stat label="Interest paid on active loans" value={money(d.interest_paid)} />
              <Stat label="Card limit" value={money(d.credit_limit)} />
              <Stat label="Available credit" value={money(d.available_credit)} />
              <Stat label="Utilization" value={`${d.utilization_pct}%`} tone={Number(d.utilization_pct) > 30 ? "bad" : "good"} />
              <Stat label="Active cards / loans" value={`${d.active_cards} / ${d.active_loans}`} />
              {d.monthly_income && <Stat label="Monthly income (declared)" value={money(d.monthly_income)} />}
              {d.monthly_expenses && <Stat label="Monthly expenses (declared)" value={money(d.monthly_expenses)} />}
            </div>
            <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
              <Panel title="Card spending by category, last 3 months">
                {d.spending.length ? (
                  <Bars label="Card spending by category" x="category" y="amount" data={d.spending.map((s: any) => ({ category: words(s.category), amount: Number(s.amount) }))} />
                ) : (
                  <p className="text-muted">No card purchases yet.</p>
                )}
              </Panel>
              <Panel title="Next payments">
                <Table
                  caption="Next payments"
                  rows={d.upcoming}
                  empty="Nothing is due."
                  columns={[
                    { head: "For", cell: (u: any) => <Link className="text-accent underline" href={`/${u.type}s/${u.id}`}>{words(u.label)}</Link> },
                    { head: "Due", cell: (u: any) => day(u.due_date) },
                    { head: "Amount", cell: (u: any) => money(u.amount), right: true },
                  ]}
                />
              </Panel>
            </div>
          </>
        )}
      </Load>
    </Page>
  );
}
