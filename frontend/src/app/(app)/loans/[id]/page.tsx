"use client";

import { useParams } from "next/navigation";
import { PaymentForm } from "@/components/forms";
import { Badge, Form, Load, Modal, Page, Panel, Stat, Table } from "@/components/ui";
import { api, useApi, useMe, useWrite } from "@/lib/api";
import { useFormats, today, words } from "@/lib/format";

function Quote({ id }: { id: string }) {
  const { money, day, locale } = useFormats();
  const query = useApi(`/loans/${id}/foreclosure-quote`);
  return (
    <Load query={query}>
      {(q: any) => (
        <dl className="grid grid-cols-2 gap-2">
          <dt>Principal</dt><dd className="text-right">{money(q.principal)}</dd>
          <dt>Interest to {day(q.as_of)}</dt><dd className="text-right">{money(q.interest)}</dd>
          <dt>Late fees</dt><dd className="text-right">{money(q.penalty)}</dd>
          <dt className="font-bold">Total to close today</dt><dd className="text-right font-bold">{money(q.total)}</dd>
        </dl>
      )}
    </Load>
  );
}

export default function LoanDetail() {
  const { money, day, locale } = useFormats();
  const { id } = useParams<{ id: string }>();
  const me = useMe();
  const query = useApi(`/loans/${id}`);
  const decide = useWrite((v: Record<string, string>) => api(`/loans/${id}/decision`, { approve: v.decision === "approve", note: v.note }));
  const disburse = useWrite((v: Record<string, string>) => api(`/loans/${id}/disburse`, v));

  return (
    <Load query={query}>
      {(loan: any) => (
        <Page
          title={`${words(loan.loan_type)} loan · ${loan.customer_name}`}
          actions={
            <>
              {loan.status === "active" && <Modal label="Foreclosure quote">{() => <Quote id={id} />}</Modal>}
              {loan.status === "active" && me.can("payments:write") && (
                <Modal label="Record payment" primary>
                  {(close) => <PaymentForm loan path={`/loans/${id}/payments`} amount={loan.emi} onDone={close} />}
                </Modal>
              )}
              {loan.status === "applied" && me.can("loans:approve") && (
                <Modal label="Decide application" primary>
                  {(close) => (
                    <Form
                      submit="Save decision"
                      fields={[
                        { name: "decision", label: "Decision", type: "select", options: [{ value: "approve", label: "Approve" }, { value: "reject", label: "Reject" }] },
                        { name: "note", label: "Reason" },
                      ]}
                      onSubmit={async (v) => {
                        await decide.mutateAsync(v);
                        close();
                      }}
                    />
                  )}
                </Modal>
              )}
              {loan.status === "approved" && me.can("loans:disburse") && (
                <Modal label="Record disbursement" primary>
                  {(close) => (
                    <Form
                      submit="Record disbursement"
                      fields={[
                        { name: "disbursed_on", label: "Disbursed on", type: "date", value: today() },
                        { name: "first_due", label: "First EMI date", type: "date", optional: true },
                      ]}
                      onSubmit={async (v) => {
                        await disburse.mutateAsync(v);
                        close();
                      }}
                    />
                  )}
                </Modal>
              )}
            </>
          }
        >
          <p className="text-sm text-muted">
            <Badge value={loan.status} /> · {Number(loan.annual_rate)}% {loan.method} · {loan.tenure_months} months · KYC {loan.kyc_status}
            {loan.decision_note && ` · Decision note: ${loan.decision_note}`}
          </p>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Sanctioned" value={money(loan.principal)} />
            <Stat label="Outstanding principal" value={money(loan.outstanding_principal)} />
            <Stat label="EMI" value={money(loan.emi)} />
            <Stat label="Debt-to-income with this loan" value={loan.dti_pct == null ? "No income on file" : `${Number(loan.dti_pct)}%`} tone={Number(loan.dti_pct) > 50 ? "bad" : undefined} />
          </div>
          <Panel title="Repayment schedule">
            <Table
              caption="Repayment schedule"
              rows={loan.schedule}
              empty="The schedule is created at disbursement."
              columns={[
                { head: "#", cell: (r: any) => r.number },
                { head: "Due", cell: (r: any) => day(r.due_date) },
                { head: "Principal", cell: (r: any) => money(r.principal_due), right: true },
                { head: "Interest", cell: (r: any) => money(r.interest_due), right: true },
                { head: "Late fee", cell: (r: any) => money(r.penalty_due), right: true },
                { head: "Unpaid", cell: (r: any) => money(r.outstanding), right: true },
                { head: "State", cell: (r: any) => Number(r.outstanding) === 0 ? <span className="text-good">Paid</span> : r.due_date < today() ? <span className="text-bad">Overdue</span> : "Upcoming" },
              ]}
            />
          </Panel>
          <Panel title="Payments">
            <Table
              caption="Loan payments"
              rows={loan.payments}
              empty="No payments recorded."
              columns={[
                { head: "Date", cell: (p: any) => day(p.paid_on) },
                { head: "Type", cell: (p: any) => words(p.kind) },
                { head: "Reference", cell: (p: any) => p.reference },
                { head: "Status", cell: (p: any) => <Badge value={p.status} /> },
                { head: "Amount", cell: (p: any) => money(p.amount), right: true },
              ]}
            />
          </Panel>
        </Page>
      )}
    </Load>
  );
}
