import Link from "next/link";
import Brand from "@/components/brand";
import Preview from "./preview";

const cases = [
  ["01", "Card operations", "A client disputes a statement total", "A June statement shows ₹12,600 due. The client remembers spending ₹14,100. Review the transaction history for a ₹1,500 refund before sharing the statement.", "₹14,100 purchases − ₹1,500 refund = ₹12,600 due"],
  ["02", "Loan servicing", "A borrower makes a partial payment", "A borrower pays ₹4,500 toward a ₹7,000 installment. Record the payment against the loan and check the remaining amount before following up.", "₹7,000 installment − ₹4,500 paid = ₹2,500 outstanding"],
  ["03", "Finance control", "A payment needs to be reversed", "A finance operator finds an ₹8,400 receipt posted to the wrong account. Reverse the entry, record the correction and review both entries in the ledger.", "Original receipt → reversal → corrected receipt"],
];

const features = [
  ["Card spending", "Review transactions by client, check available credit and download monthly statements."],
  ["Loan tracking", "Follow each repayment schedule and see how much principal remains."],
  ["Bills and payments", "Check monthly dues, record payments and review allocations against the ledger."],
];

export default function Home() {
  return (
    <main className="bg-[#f4f6f8] text-[#092137]">
      <div className="finance-sky relative isolate overflow-hidden text-white">
      <svg aria-hidden="true" viewBox="0 0 1440 650" className="pointer-events-none absolute inset-x-0 top-24 -z-10 w-full text-cyan-300/15" fill="none" stroke="currentColor">
        {Array.from({ length: 18 }, (_, i) => (
          <path key={i} d={`M-20 ${435+i*11} C310 ${670+i*4} 470 ${335+i*12} 760 380 S1230 ${110+i*16} 1470 ${60+i*7}`} />
        ))}
      </svg>
      <div className="mx-auto max-w-7xl px-5 sm:px-10">
        <nav className="flex items-center justify-between border-b border-white/15 py-5">
          <div className="flex items-center gap-3"><Brand /><span className="border-l border-white/30 pl-3 text-xs text-slate-200">by AINexusOps</span></div>
          <div className="hidden gap-7 text-sm text-slate-200 lg:flex">
            <a href="#platform">Platform</a><a href="#scenarios">Use cases</a><a href="#access">Account options</a>
          </div>
          <div className="flex items-center gap-6 font-semibold">
            <Link href="/login" className="hover:underline">Sign in</Link>
            <Link href="/register" className="hidden rounded-full border border-white/40 px-5 py-2 hover:bg-white/10 sm:block">Create account</Link>
          </div>
        </nav>
        <section className="grid items-center gap-12 py-14 lg:grid-cols-[1.15fr_1fr] lg:py-24">
          <div>
            <p className="mb-6 text-xs font-bold uppercase tracking-[.22em] text-teal-300">Client portfolio management</p>
            <h1 className="text-5xl font-semibold leading-[1.06] tracking-[-.045em] sm:text-6xl xl:text-7xl">Card and loan<br />operations,<br /><span className="font-serif font-normal italic text-teal-300">in one place.</span></h1>
            <p className="my-7 max-w-lg text-lg leading-8 text-slate-200">From the first card purchase to the final loan installment, give your team a shared view of client balances, monthly bills and payment records.</p>
            <div className="flex flex-wrap items-center gap-5 font-semibold">
              <Link href="/register" className="rounded-full bg-teal-300 px-6 py-4 text-slate-950 hover:bg-teal-200">Create account &rarr;</Link>
              <Link href="/overview" className="hover:underline">Open workspace</Link>
            </div>
            <p className="mt-5 text-sm text-slate-300">Demo only. Use synthetic data. No funds are transferred.</p>
          </div>
          <Preview />
        </section>
        <section id="platform" aria-label="Features" className="grid gap-9 border-t border-white/15 py-10 md:grid-cols-3">
          {features.map(([title, detail], i) => (
            <div key={title}>
              <h2 className="flex items-center gap-3 text-xl font-semibold">
                <span className="font-mono text-sm text-teal-300">0{i+1}</span>{title}
              </h2>
              <p className="mt-3 max-w-sm leading-7 text-slate-300">{detail}</p>
            </div>
          ))}
        </section>
      </div>
      </div>
      <section id="scenarios" className="mx-auto grid max-w-7xl gap-10 px-5 py-16 sm:px-10 lg:grid-cols-[2fr_3fr] lg:py-24">
        <div>
          <p className="text-xs font-bold uppercase tracking-[.2em] text-teal-800">Illustrative cases</p>
          <h2 className="mt-5 max-w-sm text-4xl font-semibold tracking-tight sm:text-5xl">A day at the finance desk</h2>
          <p className="mt-5 max-w-sm leading-7 text-slate-600">Explore the checks behind a monthly statement, a partial installment and a corrected payment.</p>
        </div>
        <div className="border-t border-slate-300">
          {cases.map(([id, team, title, body, result], i) => (
            <details key={id} open={i === 0} className="group border-b border-slate-300 py-6">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-4">
                <span><span className="block text-sm text-teal-800">{id} &nbsp; / &nbsp; {team}</span>
                  <span className="mt-2 block text-xl font-semibold">{title}</span></span>
                <span aria-hidden="true" className="text-3xl font-light group-open:rotate-45">+</span>
              </summary>
              <p className="my-4 leading-7 text-slate-600">{body}</p>
              <p className="rounded-lg bg-teal-100 p-4 text-sm font-semibold text-teal-950">{result}</p>
            </details>
          ))}
        </div>
      </section>
      <section id="access" className="border-t border-slate-200 bg-white">
        <div className="mx-auto grid max-w-7xl gap-8 px-5 py-16 sm:px-10 md:grid-cols-3">
          <h2 className="text-3xl font-semibold tracking-tight">Choose your account</h2>
          <div><h3 className="text-xl font-semibold">Individual</h3>
            <p className="my-4 text-slate-600">Use a private profile to view your own records and explore loan calculators.</p>
            <Link className="font-semibold text-teal-800" href="/register?type=individual">Register individually →</Link>
          </div>
          <div><h3 className="text-xl font-semibold">Workspace</h3>
            <p className="my-4 text-slate-600">Manage multiple clients, assign employee IDs and give staff access by role.</p>
            <Link className="font-semibold text-teal-800" href="/register">Set up a workspace →</Link>
          </div>
        </div>
      </section>
      <footer className="bg-[#071729] text-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-8 text-sm sm:px-10">
          <Brand /><span>AINexusOps · Financial software</span><span>Commercial terms are confidential.</span>
        </div>
      </footer>
    </main>
  );
}
