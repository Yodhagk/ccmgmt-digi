"use client";

import { useState } from "react";
import { Bars } from "@/components/charts";
import { button, Form, ghost, options, Page, Panel, Stat, Table } from "@/components/ui";
import { api } from "@/lib/api";
import { useFormats, words } from "@/lib/format";

const loanFields = [
  { name: "principal", label: "Amount (₹)", type: "number" as const, value: "1000000" },
  { name: "annual_rate", label: "Interest rate (% a year)", type: "number" as const, value: "10.5" },
  { name: "months", label: "Tenure (months)", type: "number" as const, value: "60" },
];

function Emi() {
  const { money, day, locale } = useFormats();
  const [scenarios, setScenarios] = useState<any[]>([]);
  const latest = scenarios.at(-1);
  return (
    <>
      <Panel title="EMI and loan comparison">
        <Form
          reset={false}
          submit="Calculate and add to comparison"
          fields={[...loanFields, { name: "method", label: "Interest method", type: "select", options: options("reducing", "flat") }]}
          onSubmit={async (v) => {
            const result = await api("/calculators/emi", v);
            setScenarios((list) => [...list.slice(-3), { ...v, ...result, id: crypto.randomUUID() }]);
          }}
        />
      </Panel>
      {latest && (
        <>
          <div className="grid gap-3 sm:grid-cols-3">
            <Stat label="Monthly EMI" value={money(latest.emi)} />
            <Stat label="Total interest" value={money(latest.total_interest)} />
            <Stat label="Total repayment" value={money(latest.total_payment)} />
          </div>
          <Panel title="Scenarios (last 4)">
            <Table
              caption="Loan scenarios"
              rows={scenarios}
              empty=""
              columns={[
                { head: "Amount", cell: (s) => money(s.principal), right: true },
                { head: "Rate", cell: (s) => `${s.annual_rate}% ${words(s.method)}` },
                { head: "Months", cell: (s) => s.months, right: true },
                { head: "EMI", cell: (s) => money(s.emi), right: true },
                { head: "Interest", cell: (s) => money(s.total_interest), right: true },
              ]}
            />
          </Panel>
          <Panel title="Interest paid per year, latest scenario">
            <Bars
              label="Interest paid per year"
              x="year"
              y="interest"
              data={Object.values(
                latest.schedule.reduce((years: any, row: any) => {
                  const year = Math.ceil(row.number / 12);
                  years[year] ??= { year: `Year ${year}`, interest: 0 };
                  years[year].interest += Number(row.interest);
                  return years;
                }, {}),
              ) as any[]}
            />
          </Panel>
        </>
      )}
    </>
  );
}

function Prepayment() {
  const { money, day, locale } = useFormats();
  const [result, setResult] = useState<any>(null);
  return (
    <>
      <Panel title="Prepayment savings">
        <Form
          reset={false}
          submit="Calculate savings"
          fields={[...loanFields, { name: "prepayment", label: "Prepayment now (₹)", type: "number", value: "200000" }]}
          onSubmit={async (v) => setResult(await api("/calculators/prepayment", v))}
        />
      </Panel>
      {result && (
        <div className="grid gap-3 sm:grid-cols-2">
          <Stat label={`Keep EMI ${money(result.reduce_tenure.emi)}: finish in ${result.reduce_tenure.months} months, saving`} value={money(result.reduce_tenure.interest_saved)} tone="good" />
          <Stat label={`Keep tenure: EMI falls to ${money(result.reduce_emi.emi)}, saving`} value={money(result.reduce_emi.interest_saved)} tone="good" />
        </div>
      )}
    </>
  );
}

function Eligibility() {
  const { money, day, locale } = useFormats();
  const [result, setResult] = useState<any>(null);
  return (
    <>
      <Panel title="Loan eligibility estimate">
        <Form
          reset={false}
          submit="Estimate"
          fields={[
            { name: "monthly_income", label: "Monthly income (₹)", type: "number", value: "100000" },
            { name: "existing_emi", label: "Existing EMIs (₹)", type: "number", value: "0" },
            { name: "annual_rate", label: "Interest rate (% a year)", type: "number", value: "11" },
            { name: "months", label: "Tenure (months)", type: "number", value: "60" },
            { name: "max_dti_pct", label: "Maximum debt-to-income (%)", type: "number", value: "50" },
          ]}
          onSubmit={async (v) => setResult(await api("/calculators/eligibility", v))}
        />
      </Panel>
      {result && (
        <div className="grid gap-3 sm:grid-cols-2">
          <Stat label="Affordable EMI" value={money(result.max_emi)} />
          <Stat label="Indicative loan amount (not an offer)" value={money(result.max_principal)} />
        </div>
      )}
    </>
  );
}

const TOOLS = { "EMI and comparison": Emi, "Prepayment savings": Prepayment, Eligibility };

export default function Calculators() {
  const { money, day, locale } = useFormats();
  const [tool, setTool] = useState<keyof typeof TOOLS>("EMI and comparison");
  const Tool = TOOLS[tool];
  return (
    <Page title="Calculators">
      <div className="flex flex-wrap gap-2">
        {(Object.keys(TOOLS) as (keyof typeof TOOLS)[]).map((name) => (
          <button key={name} type="button" aria-pressed={name === tool} className={name === tool ? button : ghost} onClick={() => setTool(name)}>
            {name}
          </button>
        ))}
      </div>
      <Tool />
    </Page>
  );
}
