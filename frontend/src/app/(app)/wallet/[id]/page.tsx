"use client";

import { useParams, useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { button, ghost, Load, Page, Panel, Stat, Table } from "@/components/ui";
import { api, apiUpload, useApi, useWrite } from "@/lib/api";
import { makeFormats, words } from "@/lib/format";

function Upload({ cardId }: { cardId: string }) {
  const [done, setDone] = useState("");
  const send = useWrite(({ file, password }: { file: File; password: string }) =>
    apiUpload(`/wallet/cards/${cardId}/documents?filename=${encodeURIComponent(file.name)}`, file,
      password ? { "X-Statement-Password": encodeURIComponent(password) } : {}));

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const file = data.get("file") as File;
    setDone("");
    send.mutate({ file, password: String(data.get("password") ?? "") }, {
      onSuccess: () => { form.reset(); setDone(`${file.name} was analysed.`); },
    });
  }

  return (
    <form method="post" onSubmit={submit} className="flex flex-wrap items-end gap-3">
      <label className="text-sm font-medium">Statement (PDF or CSV, up to 5 MB)
        <input required type="file" name="file" accept=".pdf,.csv,application/pdf,text/csv" className="mt-1 block text-sm" />
      </label>
      <label className="text-sm font-medium">PDF password <span className="text-muted">(if any)</span>
        <input type="password" name="password" autoComplete="off" className="mt-1 block min-h-10 rounded-lg border border-line bg-bg px-3 text-sm" />
      </label>
      <button className={button} disabled={send.isPending}>{send.isPending ? "Reading…" : "Upload statement"}</button>
      <p className="w-full text-sm text-muted">The file is read on our server and then discarded. Long card numbers are masked.</p>
      {send.error && <p role="alert" className="w-full text-sm text-bad">{send.error.message}</p>}
      {done && <p role="status" className="w-full text-sm text-good">{done}</p>}
    </form>
  );
}

export default function LinkedCardDetail() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const query = useApi(`/wallet/cards/${id}`);
  const removeDocument = useWrite((documentId: string) => api(`/wallet/documents/${documentId}/delete`, {}));
  const removeCard = useWrite((_: void) => api(`/wallet/cards/${id}/delete`, {}));

  return (
    <Load query={query}>
      {(card: any) => {
        const { money, day } = makeFormats(card.currency, card.locale);
        const a = card.analysis;
        return (
          <Page
            title={`${card.nickname} •••• ${card.last4}`}
            actions={
              <button className={ghost} onClick={() => confirm("Delete this card and its statements?") &&
                removeCard.mutate(undefined, { onSuccess: () => router.push("/wallet") })}>Delete card</button>
            }
          >
            <p className="text-sm text-muted">{card.bank_name} · {card.country_name} · {words(card.network)} · {card.currency}</p>
            <Panel title="Upload a bank statement"><Upload cardId={id} /></Panel>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Stat label={a.credit_limit_source === "statement" ? "Credit limit (from statement)" : "Credit limit"} value={money(a.credit_limit)} />
              <Stat label="Spending" value={money(a.total_spend)} />
              <Stat label="Bank charges" value={money(a.total_charges)} tone={Number(a.total_charges) > 0 ? "bad" : "good"} />
              <Stat label="Payments and credits" value={money(a.total_paid)} />
            </div>
            {a.transaction_count > 0 && (
              <p className="text-sm text-muted">
                {a.transaction_count} transactions from {day(a.period_start)} to {day(a.period_end)}. Found by automatic rules; check them against your statement.
              </p>
            )}

            <Panel title="Regular payments">
              <Table caption="Regular payments" rows={a.regular_payments} empty="None found. At least two months of statements are needed." columns={[
                { head: "Paid to", cell: (r: any) => r.name },
                { head: "Times", cell: (r: any) => r.times, right: true },
                { head: "Last", cell: (r: any) => day(r.last_date) },
                { head: "Usual amount", cell: (r: any) => money(r.typical_amount), right: true },
              ]} />
            </Panel>
            <Panel title="Bank charges">
              <Table caption="Bank charges" rows={a.charge_lines} empty="No charges found." columns={[
                { head: "Date", cell: (r: any) => day(r.date) },
                { head: "Charge", cell: (r: any) => words(r.type) },
                { head: "Description", cell: (r: any) => r.description },
                { head: "Amount", cell: (r: any) => money(r.amount), right: true },
              ]} />
            </Panel>
            <Panel title="Documents">
              <Table caption="Uploaded statements" rows={card.documents} empty="No statements uploaded yet." columns={[
                { head: "File", cell: (d: any) => d.filename },
                { head: "Period", cell: (d: any) => `${day(d.period_start)} – ${day(d.period_end)}` },
                { head: "Remove", cell: (d: any) => (
                  <button className={ghost} aria-label={`Delete ${d.filename}`} onClick={() => confirm(`Delete ${d.filename} and its transactions?`) && removeDocument.mutate(d.id)}>Delete</button>
                ) },
              ]} />
              {removeDocument.error && <p role="alert" className="text-sm text-bad">{removeDocument.error.message}</p>}
            </Panel>
          </Page>
        );
      }}
    </Load>
  );
}
