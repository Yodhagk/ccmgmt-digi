"use client";

import { useState } from "react";

const examples = {
  Card: ["Credit used", "₹32,000", "Credit limit", "₹1,00,000", "Available credit", "₹68,000", 32],
  Loan: ["Principal repaid", "₹1,20,000", "Original loan", "₹2,00,000", "Principal remaining", "₹80,000", 60],
} as const;

export default function Preview() {
  const [view, setView] = useState<keyof typeof examples>("Card");
  const [label, amount, totalLabel, total, remainingLabel, remaining, percent] = examples[view];
  return (
    <section aria-label="Sample account" className="rounded-3xl border border-line bg-surface p-5 shadow-xl shadow-blue-950/10 md:p-8">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-semibold">Sample account</h2>
        <div className="rounded-xl bg-bg p-1">
          {(["Card", "Loan"] as const).map(name => (
            <button key={name} aria-pressed={view === name} onClick={() => setView(name)}
              className="cursor-pointer rounded-lg px-4 py-2 text-sm font-semibold aria-pressed:bg-accent aria-pressed:text-accent-ink">{name}</button>
          ))}
        </div>
      </div>
      <div aria-live="polite" aria-atomic="true">
        <div className="rounded-2xl bg-linear-to-br from-blue-950 to-blue-700 p-6 text-white">
          <p>{label}</p>
          <p className="mt-2 text-4xl font-semibold tracking-tight">{amount}</p>
          <div className="mt-9 h-2 rounded-full bg-white/25"><div className="h-full rounded-full bg-teal-300" style={{width: percent + "%"}} /></div>
          <div className="mt-3 flex flex-wrap justify-between gap-2 text-sm"><span>{totalLabel} &middot; {total}</span><span>{percent}%</span></div>
        </div>
        <dl className="mt-6 flex flex-wrap justify-between gap-2"><dt className="text-muted">{remainingLabel}</dt><dd className="font-bold">{remaining}</dd></dl>
      </div>
    </section>
  );
}
