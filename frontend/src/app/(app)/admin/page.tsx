"use client";

import { Form, Load, Modal, options, Page, Panel, Table } from "@/components/ui";
import { api, useApi, useMe, useWrite } from "@/lib/api";
import { useFormats, words } from "@/lib/format";

export default function Admin() {
  const { money, day, locale } = useFormats();
  const me = useMe();
  const users = useApi<any[]>("/users", me.can("users:write"));
  const ledger = useApi<any[]>("/ledger/trial-balance", me.can("reports:read"));
  const audit = useApi<any[]>("/audit-logs", me.can("audit:read"));
  const addUser = useWrite((v: Record<string, string>) => api("/users", v));
  return (
    <Page
      title="Administration"
      actions={
        me.can("users:write") && (
          <Modal label="Add staff user" primary>
            {(close) => (
              <Form
                submit="Add user"
                fields={[
                  { name: "full_name", label: "Full name" },
                  { name: "employee_id", label: "Employee ID (auto-assigned if blank)", optional: true },
                  { name: "email", label: "Email", type: "email" },
                  { name: "password", label: "Temporary password, 10+ characters", type: "password" },
                  { name: "role", label: "Role", type: "select", options: options("loan_officer", "credit_analyst", "finance_manager", "risk_officer", "collection_officer", "support_executive", "auditor", "read_only", "bank_admin", "org_admin") },
                ]}
                onSubmit={async (v) => {
                  await addUser.mutateAsync(v);
                  close();
                }}
              />
            )}
          </Modal>
        )
      }
    >
      {me.can("users:write") && (
        <Panel title="Users">
          <p className="mb-3 break-all text-sm text-muted">{me.data?.workspace_name} · Workspace ID {me.data?.workspace_id}</p>
          <Load query={users}>
            {(rows) => (
              <Table caption="Users" rows={rows} empty="No users." columns={[
                { head: "Name", cell: (u) => u.full_name },
                { head: "Employee ID", cell: (u) => u.employee_id ?? "—" },
                { head: "Email", cell: (u) => u.email },
                { head: "Role", cell: (u) => words(u.role) },
              ]} />
            )}
          </Load>
        </Panel>
      )}
      {me.can("reports:read") && (
        <Panel title="Ledger trial balance">
          <Load query={ledger}>
            {(rows) => (
              <Table caption="Trial balance" rows={rows} empty="No journal entries yet." columns={[
                { head: "Account", cell: (r) => words(r.account) },
                { head: "Debits", cell: (r) => money(r.debit), right: true },
                { head: "Credits", cell: (r) => money(r.credit), right: true },
                { head: "Balance (debit +)", cell: (r) => money(r.balance), right: true },
              ]} />
            )}
          </Load>
        </Panel>
      )}
      {me.can("audit:read") && (
        <Panel title="Audit log, latest 200">
          <Load query={audit}>
            {(rows) => (
              <Table caption="Audit log" rows={rows} empty="Nothing recorded yet." columns={[
                { head: "When", cell: (r) => new Date(r.created_at + (/[Z+]/.test(r.created_at) ? "" : "Z")).toLocaleString(locale) },
                { head: "Who", cell: (r) => r.actor_email },
                { head: "Action", cell: (r) => words(r.action) },
                { head: "Detail", cell: (r) => Object.entries(r.detail).map(([k, v]) => `${k}: ${v}`).join(", ") },
              ]} />
            )}
          </Load>
        </Panel>
      )}
    </Page>
  );
}
