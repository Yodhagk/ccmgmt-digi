"use client";

import Link from "next/link";
import { Badge, Form, Load, Modal, Page, Panel, Table } from "@/components/ui";
import { api, useApi, useMe, useWrite } from "@/lib/api";
import { useFormats, words } from "@/lib/format";

export default function Payments() {
  const { money, day, locale } = useFormats();
  const me = useMe();
  const query = useApi<any[]>("/payments");
  const reverse = useWrite((v: { id: string; reason: string }) => api(`/payments/${v.id}/reverse`, { reason: v.reason }));
  return (
    <Page title="Payments">
      <p className="text-sm text-muted">Payments are recorded manually from a loan or card page. Online collection is not connected.</p>
      <Load query={query}>
        {(rows) => (
          <Panel>
            <Table
              caption="Payments"
              rows={rows}
              empty="No payments recorded."
              columns={[
                { head: "Date", cell: (p) => day(p.paid_on) },
                { head: "For", cell: (p) => <Link className="text-accent underline" href={p.loan_id ? `/loans/${p.loan_id}` : `/cards/${p.card_id}`}>{words(p.kind)}</Link> },
                { head: "Method", cell: (p) => p.method.toUpperCase().replace("_", " ") },
                { head: "Reference", cell: (p) => p.reference },
                { head: "Status", cell: (p) => <Badge value={p.status} /> },
                { head: "Amount", cell: (p) => money(p.amount), right: true },
                {
                  head: "Action",
                  cell: (p) =>
                    me.can("payments:write") && p.status === "recorded" && ["card", "installment"].includes(p.kind) ? (
                      <Modal label="Reverse" title={`Reverse payment ${p.reference}`}>
                        {(close) => (
                          <Form
                            submit="Reverse payment"
                            fields={[{ name: "reason", label: "Reason" }]}
                            onSubmit={async (v) => {
                              await reverse.mutateAsync({ id: p.id, reason: v.reason });
                              close();
                            }}
                          />
                        )}
                      </Modal>
                    ) : "—",
                },
              ]}
            />
          </Panel>
        )}
      </Load>
    </Page>
  );
}
