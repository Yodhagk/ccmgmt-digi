"use client";

import { useParams } from "next/navigation";
import { PaymentForm } from "@/components/forms";
import { Badge, Form, ghost, Load, Modal, options, Page, Panel, Stat, Table } from "@/components/ui";
import { api, useApi, useMe, useWrite } from "@/lib/api";
import { useFormats, today, words } from "@/lib/format";

export default function CardDetail() {
  const { money, day, locale } = useFormats();
  const { id } = useParams<{ id: string }>();
  const me = useMe();
  const query = useApi(`/cards/${id}`);
  const setStatus = useWrite((status: string) => api(`/cards/${id}/status`, { status }));
  const bill = useWrite((_: void) => api(`/cards/${id}/statements`, {}));
  const addTxn = useWrite((v: Record<string, string>) => api(`/cards/${id}/transactions`, v));

  return (
    <Load query={query}>
      {(card: any) => {
        const canToggle = (me.can("cards:write") || me.can("cards:freeze:own")) && ["active", "frozen"].includes(card.status);
        return (
          <Page
            title={`${card.product_name} •••• ${card.last4}`}
            actions={
              <>
                {me.can("cards:write") && card.status === "issued" && (
                  <button className={ghost} onClick={() => setStatus.mutate("active")}>Activate</button>
                )}
                {canToggle && (
                  <button className={ghost} disabled={setStatus.isPending} onClick={() => setStatus.mutate(card.status === "frozen" ? "active" : "frozen")}>
                    {card.status === "frozen" ? "Unfreeze" : "Freeze"}
                  </button>
                )}
                {me.can("cards:write") && card.status !== "closed" && (
                  <>
                    <button className={ghost} onClick={() => confirm("Close this card? This cannot be undone.") && setStatus.mutate("closed")}>Close card</button>
                    <Modal label="Add transaction">
                      {(close) => (
                        <Form
                          submit="Add transaction"
                          fields={[
                            { name: "kind", label: "Type", type: "select", options: options("purchase", "refund") },
                            { name: "txn_date", label: "Date", type: "date", value: today() },
                            { name: "amount", label: "Amount (₹)", type: "number" },
                            { name: "category", label: "Category", type: "select", options: options("groceries", "travel", "dining", "shopping", "utilities", "fuel", "health", "other") },
                            { name: "description", label: "Description" },
                          ]}
                          onSubmit={async (v) => {
                            await addTxn.mutateAsync(v);
                            close();
                          }}
                        />
                      )}
                    </Modal>
                    <button className={ghost} disabled={bill.isPending} onClick={() => bill.mutate()}>Generate statement</button>
                  </>
                )}
                {me.can("payments:write") && (
                  <Modal label="Record payment" primary>
                    {(close) => <PaymentForm path={`/cards/${id}/payments`} amount={card.due?.total_due} onDone={close} />}
                  </Modal>
                )}
              </>
            }
          >
            <p className="text-sm text-muted">
              <Badge value={card.status} /> · Card status is recorded here only and is not sent to an issuer network.
            </p>
            {[setStatus.error, bill.error].map((e, i) => e && <p key={i} role="alert" className="text-bad">{e.message}</p>)}
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Stat label="Balance" value={money(card.balance)} />
              <Stat label="Available" value={money(card.available)} />
              <Stat label={card.due ? `Due ${day(card.due.due_date)}` : "Amount due"} value={money(card.due?.total_due)} />
              <Stat label="Minimum due" value={money(card.due?.minimum_due)} />
            </div>
            <p className="text-sm text-muted">
              APR {card.apr}% · Expires {day(card.expiry)} · Current cycle {day(card.current_cycle.start)} to {day(card.current_cycle.end)}
            </p>
            <Panel title="Statements">
              <Table
                caption="Statements"
                rows={card.statements}
                empty="No statement has been generated yet."
                columns={[
                  { head: "Cycle end", cell: (s: any) => day(s.cycle_end) },
                  { head: "Due date", cell: (s: any) => day(s.due_date) },
                  { head: "Interest", cell: (s: any) => money(s.interest), right: true },
                  { head: "Fees + tax", cell: (s: any) => `${money(s.fees)} + ${money(s.tax)}`, right: true },
                  { head: "Closing", cell: (s: any) => money(s.closing_balance), right: true },
                  { head: "Minimum", cell: (s: any) => money(s.minimum_due), right: true },
                  { head: "Download", cell: (s: any) => <a className="text-accent underline" href={`/api/v1/statements/${s.id}/csv`}>CSV</a> },
                ]}
              />
            </Panel>
            <Panel title="Transactions">
              <Table
                caption="Card transactions"
                rows={card.transactions}
                empty="No transactions yet."
                columns={[
                  { head: "Date", cell: (t: any) => day(t.txn_date) },
                  { head: "Type", cell: (t: any) => words(t.kind) },
                  { head: "Description", cell: (t: any) => t.description },
                  { head: "Amount", cell: (t: any) => `${["payment", "refund"].includes(t.kind) ? "−" : ""}${money(t.amount)}`, right: true },
                ]}
              />
            </Panel>
          </Page>
        );
      }}
    </Load>
  );
}
