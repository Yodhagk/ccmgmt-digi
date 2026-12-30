"use client";

import { Badge, Form, ghost, Load, Modal, Page, Panel, Table } from "@/components/ui";
import { api, useApi, useMe, useWrite } from "@/lib/api";
import { useFormats } from "@/lib/format";

export default function Customers() {
  const { money, day, locale } = useFormats();
  const me = useMe();
  const query = useApi<any[]>("/customers");
  const create = useWrite((v: Record<string, string>) => api("/customers", v));
  const kyc = useWrite((v: { id: string; status: string }) => api(`/customers/${v.id}/kyc`, { status: v.status }));
  return (
    <Page
      title="Customers"
      actions={
        me.can("customers:write") && (
          <Modal label="Add customer" primary>
            {(close) => (
              <Form
                submit="Add customer"
                fields={[
                  { name: "full_name", label: "Full name" },
                  { name: "email", label: "Email", type: "email" },
                  { name: "monthly_income", label: "Monthly income (₹)", type: "number", optional: true },
                  { name: "monthly_expenses", label: "Monthly expenses (₹)", type: "number", optional: true },
                  { name: "portal_password", label: "Portal password, 10+ characters", type: "password", optional: true },
                ]}
                onSubmit={async (v) => {
                  await create.mutateAsync(v);
                  close();
                }}
              />
            )}
          </Modal>
        )
      }
    >
      <p className="text-sm text-muted">KYC status is a manual record of a check done outside this system.</p>
      {kyc.error && <p role="alert" className="text-bad">{kyc.error.message}</p>}
      <Load query={query}>
        {(rows) => (
          <Panel>
            <Table
              caption="Customers"
              rows={rows}
              empty="No customers yet."
              columns={[
                { head: "Name", cell: (c) => c.full_name },
                { head: "Email", cell: (c) => c.email },
                { head: "Income", cell: (c) => money(c.monthly_income), right: true },
                { head: "KYC", cell: (c) => <Badge value={c.kyc_status} /> },
                {
                  head: "Action",
                  cell: (c) =>
                    me.can("kyc:write") && c.kyc_status !== "verified" ? (
                      <button className={ghost} disabled={kyc.isPending} onClick={() => confirm(`Confirm that ${c.full_name}'s KYC documents have been checked?`) && kyc.mutate({ id: c.id, status: "verified" })}>
                        Mark verified
                      </button>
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
