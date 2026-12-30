"use client";

import { useState } from "react";
import { Load, Page, Panel, Table } from "@/components/ui";
import { useApi } from "@/lib/api";
import { useFormats, words } from "@/lib/format";

export default function Transactions() {
  const { money, day, locale } = useFormats();
  const query = useApi<any[]>("/transactions");
  const [search, setSearch] = useState("");
  return (
    <Page title="Card transactions">
      <input aria-label="Search transactions" placeholder="Search description, category or last 4 digits" value={search} onChange={(e) => setSearch(e.target.value)} className="min-h-10 w-full max-w-md rounded-lg border border-line bg-surface px-3 text-sm" />
      <Load query={query}>
        {(rows) => (
          <Panel>
            <Table
              caption="Card transactions"
              rows={rows.filter((t) => `${t.description} ${t.category} ${t.last4}`.toLowerCase().includes(search.toLowerCase()))}
              empty="No matching transactions."
              columns={[
                { head: "Date", cell: (t) => day(t.txn_date) },
                { head: "Card", cell: (t) => `•••• ${t.last4}` },
                { head: "Type", cell: (t) => words(t.kind) },
                { head: "Description", cell: (t) => t.description },
                { head: "Category", cell: (t) => words(t.category) },
                { head: "Amount", cell: (t) => money(t.amount), right: true },
              ]}
            />
          </Panel>
        )}
      </Load>
    </Page>
  );
}
