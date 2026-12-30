import Link from "next/link";
import Preview from "./preview";

export default function Home() {
  return (
    <main className="mx-auto max-w-6xl px-6 md:px-10">
      <nav className="flex items-center justify-between border-b border-line py-6">
        <div className="text-2xl font-bold tracking-tight"><span className="text-accent">Fin</span>Edge</div>
        <Link href="/login" className="font-semibold text-accent">Sign in &rarr;</Link>
      </nav>
      <section className="grid items-center gap-12 py-14 lg:grid-cols-2 lg:py-24">
        <div>
          <p className="text-xs font-bold uppercase tracking-[.2em] text-accent">AINexusOps / Operations demo</p>
          <h1 className="my-6 text-5xl font-bold leading-[1.05] tracking-tight md:text-7xl">Cards and loans, one workspace.</h1>
          <p className="max-w-md text-lg leading-8 text-muted">Review applications, manage credit limits and trace every repayment from the customer record to the ledger.</p>
          <Link href="/overview" className="mt-8 inline-block rounded-xl bg-accent px-6 py-4 font-semibold text-accent-ink">Open workspace &rarr;</Link>
          <p className="mt-4 text-sm text-muted">Use synthetic data only. No money moves in this demo.</p>
        </div>
        <Preview />
      </section>
      <section aria-label="Workflow" className="grid gap-8 border-t border-line py-10 md:grid-cols-3">
        {[
          ["Verify customers", "Check verification status before issuing a card or approving a loan."],
          ["Review credit", "Separate loan submission and approval between two operators."],
          ["Reconcile payments", "Follow payment allocations, reversals and journal entries."],
        ].map(([title, detail]) => (
          <div key={title}><h2 className="text-xl font-semibold">{title}</h2><p className="mt-2 text-muted">{detail}</p></div>
        ))}
      </section>
    </main>
  );
}
