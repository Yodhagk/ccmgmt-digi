"use client";

import { useState } from "react";

const regions = [
  { code: "APAC", name: "Asia Pacific", place: "Australia", locale: "en-AU", currency: "AUD", amount: 490,
    guidance: "Australian Privacy Principles", href: "https://www.oaic.gov.au/privacy/australian-privacy-principles",
    topic: "Check how a provider describes the collection of personal information and sharing overseas." },
  { code: "EMEA", name: "Europe, Middle East and Africa", place: "Germany", locale: "de-DE", currency: "EUR", amount: 385,
    guidance: "European Commission · EU data protection", href: "https://commission.europa.eu/law/law-topic/data-protection/data-protection-eu_en",
    topic: "Review the purpose for processing your records and how to request access or correction." },
  { code: "NAM", name: "North America", place: "Canada", locale: "en-CA", currency: "CAD", amount: 625,
    guidance: "Privacy Commissioner of Canada · PIPEDA", href: "https://www.priv.gc.ca/en/privacy-topics/privacy-laws-in-canada/the-personal-information-protection-and-electronic-documents-act-pipeda/",
    topic: "Check which federal or provincial privacy rules apply and who handles privacy questions." },
  { code: "LATAM", name: "Latin America", place: "Brazil", locale: "pt-BR", currency: "BRL", amount: 1480,
    guidance: "Brazil · ANPD privacy authority", href: "https://www.gov.br/anpd/pt-br",
    topic: "Look for the provider’s privacy contact and instructions for exercising data rights under the LGPD." },
];

export default function Regions() {
  const [selected, choose] = useState(regions[0]);
  const { name, place, currency, locale, amount, guidance, href, topic } = selected;
  return (
    <section id="regions" className="bg-[#e8f2f3]">
      <div className="mx-auto max-w-7xl px-5 py-16 sm:px-10 lg:py-20">
        <p className="text-xs font-bold uppercase tracking-[.2em] text-teal-800">Regional guide</p>
        <h2 className="mt-4 text-4xl font-semibold tracking-tight">See how a payment looks locally</h2>
        <p className="mt-4 max-w-2xl leading-7 text-slate-700">Explore a sample loan installment and a local privacy resource. Each example uses its own amount. Switching regions leaves your account settings unchanged.</p>
        <div role="group" aria-label="Preview region" className="mt-8 flex flex-wrap gap-2">
          {regions.map(region => (
            <button key={region.code} aria-pressed={region === selected} onClick={() => choose(region)}
              className="cursor-pointer rounded-full border border-slate-400 px-3 py-3 text-sm font-semibold aria-pressed:border-slate-900 aria-pressed:bg-slate-900 aria-pressed:text-white sm:px-7">
              {region.code}
            </button>
          ))}
        </div>
        <div aria-live="polite" aria-atomic="true" className="mt-5 grid gap-6 rounded-3xl border border-slate-200 bg-white p-6 sm:p-9 lg:grid-cols-2">
          <div>
            <h3 className="font-semibold text-teal-800">{name} · {place}</h3>
            <p lang={locale} className="my-4 text-4xl font-semibold tracking-tight">{new Intl.NumberFormat(locale, { style: "currency", currency }).format(amount)}</p>
            <p className="text-slate-600">{currency} · Due <time lang={locale} dateTime="2027-03-18">{new Intl.DateTimeFormat(locale, { dateStyle: "long", timeZone: "UTC" }).format(Date.UTC(2027, 2, 18))}</time></p>
          </div>
          <div className="border-t border-slate-200 pt-6 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-8">
            <h3 className="text-xl font-semibold">Privacy checklist</h3>
            <p className="my-3 leading-7 text-slate-600">{topic}</p>
            <a href={href} className="font-semibold text-teal-800 underline underline-offset-4">{guidance} ↗</a>
          </div>
        </div>
        <p className="mt-5 text-sm leading-6 text-slate-600">Rules vary by jurisdiction. These examples do not establish local compliance or where data is stored. FinEdge uses one currency per account and does not convert balances.</p>
      </div>
    </section>
  );
}
