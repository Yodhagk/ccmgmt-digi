"use client";

import Link from "next/link";
import { LoanForm } from "@/components/forms";
import { Badge, Load, Modal, Page, Panel, Table } from "@/components/ui";
import { useApi, useMe } from "@/lib/api";
import { useFormats, words } from "@/lib/format";

export default function Loans() {
  const { money, day, locale } = useFormats();
  const me = useMe();
  const loans = useApi<any[]>("/loans");
  const canApply = me.can("loans:write") || me.can("loans:apply:own");
  const customers = useApi<any[]>("/customers", canApply);
  return (
    <Page
      title="Loans"
      actions={
        canApply && (
          <Modal label="New application" primary>
            {(close) =>
              customers.data?.length ? <LoanForm customers={customers.data} onDone={close} /> : <p className="text-muted">Add a customer first.</p>
            }
          </Modal>
        )
      }
    >
      <Load query={loans}>
        {(rows) => (
          <Panel>
            <Table
              caption="Loans and applications"
              rows={rows}
              empty="No loans or applications yet."
              columns={[
                { head: "Loan", cell: (l) => <Link className="text-accent underline" href={`/loans/${l.id}`}>{words(l.loan_type)} · {l.id.slice(0, 6)}</Link> },
                { head: "Customer", cell: (l) => l.customer_name },
                { head: "Status", cell: (l) => <Badge value={l.status} /> },
                { head: "Rate", cell: (l) => `${Number(l.annual_rate)}%`, right: true },
                { head: "Amount", cell: (l) => money(l.principal), right: true },
                { head: "EMI", cell: (l) => money(l.emi), right: true },
                { head: "Outstanding", cell: (l) => money(l.outstanding_principal), right: true },
              ]}
            />
          </Panel>
        )}
      </Load>
    </Page>
  );
}
