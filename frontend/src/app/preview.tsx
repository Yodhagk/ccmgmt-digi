"use client";

import { useState } from "react";

const samples = {
  Card: ["Credit before payments", "₹68,000", "Card spending", "₹32,000", "₹8,400", "₹12,600", "₹11,000"],
  Loan: ["Principal remaining", "₹80,000", "Loan payments", "₹18,000", "₹6,000", "₹7,000", "₹5,000"],
};

export default function Preview() {
  const [view, setView] = useState<keyof typeof samples>("Card");
  const [label, balance, metric, total, ...bills] = samples[view];
  return (
    <section aria-label="Sample monthly report" className="min-w-0 rounded-3xl border border-white/20 bg-[#10263e] p-5 shadow-2xl sm:p-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h2 className="text-lg font-semibold">My monthly overview <span className="block text-sm font-normal text-slate-300">Sample · 18 June 2026 · INR</span></h2>
        <div className="rounded-full bg-slate-950/60 p-1">
          {(["Card", "Loan"] as const).map(name => (
            <button key={name} aria-pressed={view === name} onClick={() => setView(name)}
              className="cursor-pointer rounded-full px-4 py-2 text-sm font-semibold aria-pressed:bg-teal-300 aria-pressed:text-slate-950">{name}</button>
          ))}
        </div>
      </div>
      <div aria-live="polite" aria-atomic="true">
        <dl className="my-7 flex flex-wrap justify-between gap-4">
          <div><dt className="text-sm text-slate-300">{metric}</dt><dd className="text-3xl font-semibold">{total}</dd></div>
          <div><dt className="text-sm text-slate-300">{label}</dt><dd className="text-3xl font-semibold">{balance}</dd></div>
        </dl>
        <div className="mb-7 rounded-xl bg-slate-950/25 p-4">
          <div className="mb-3 flex justify-between gap-2 text-sm">
            <span>Payments recorded</span>
            <span className="font-semibold text-teal-300">{view === "Card" ? "₹19,400 of ₹32,000" : "₹18,000 of ₹18,000"}</span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-slate-600">
            <div className="h-full rounded-full bg-teal-300" style={{width: view === "Card" ? "60.625%" : "100%"}} />
          </div>
        </div>
        <table className="w-full text-left text-sm tabular-nums">
          <thead className="text-slate-300"><tr><th className="pb-3">{view === "Card" ? "Card" : "Loan"}</th><th className="pb-3">Bill</th><th className="pb-3 text-right">Payment</th></tr></thead>
          <tbody>{(view === "Card" ? ["•• 4281","•• 6702","•• 5196"] : ["Auto","Study","Personal"]).map((name,i) => {
            const due = view === "Card" && i === 1;
            return <tr key={name} className="border-t border-white/15">
              <th className="py-3 font-medium">{name}</th><td>{bills[i]}</td>
              <td className={due ? "text-right text-amber-300" : "text-right text-teal-300"}>{due ? "Due 24 Jun" : "Paid"}</td>
            </tr>;
          })}</tbody>
        </table>
      </div>
    </section>
  );
}
