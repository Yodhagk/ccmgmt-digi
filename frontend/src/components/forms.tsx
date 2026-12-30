"use client";

import { useState } from "react";
import { api, useWrite } from "@/lib/api";
import { today, words } from "@/lib/format";
import { Form, options, type Field } from "./ui";

/** Records money already received. The idempotency key stays fixed until a submit succeeds, so retries are safe. */
export function PaymentForm({ path, loan, amount, onDone }: { path: string; loan?: boolean; amount?: string; onDone: () => void }) {
  const [key, setKey] = useState(() => crypto.randomUUID());
  const save = useWrite((values: Record<string, string>) => api(path, values, { "Idempotency-Key": key }));
  const fields: Field[] = [
    { name: "amount", label: "Amount (₹)", type: "number", value: amount },
    { name: "paid_on", label: "Received on", type: "date", value: today() },
    { name: "method", label: "Method", type: "select", options: ["upi", "neft", "rtgs", "imps", "net_banking", "cheque", "cash"].map((v) => ({ value: v, label: v === "net_banking" ? "Net banking" : words(v.toUpperCase()) })) },
    { name: "reference", label: "Bank reference" },
  ];
  if (loan)
    fields.push(
      { name: "kind", label: "Apply as", type: "select", options: options("installment", "prepayment", "foreclosure") },
      { name: "prepay_option", label: "If prepaying", type: "select", options: options("reduce_tenure", "reduce_emi") },
    );
  return (
    <>
      <p className="mb-3 text-sm text-muted">This records a payment already received. It does not move money.</p>
      <Form
        fields={fields}
        submit="Record payment"
        onSubmit={async (values) => {
          await save.mutateAsync(values);
          setKey(crypto.randomUUID());
          onDone();
        }}
      />
    </>
  );
}

export function LoanForm({ customers, onDone }: { customers: { id: string; full_name: string }[]; onDone: () => void }) {
  const save = useWrite((values: Record<string, string>) => api("/loans", values));
  return (
    <Form
      submit="Submit application"
      fields={[
        { name: "customer_id", label: "Customer", type: "select", options: customers.map((c) => ({ value: c.id, label: c.full_name })) },
        { name: "loan_type", label: "Loan type", type: "select", options: options("personal", "home", "vehicle", "education", "business", "gold", "mortgage", "against_property", "consumer_durable", "card_emi") },
        { name: "principal", label: "Amount (₹)", type: "number" },
        { name: "annual_rate", label: "Interest rate (% a year)", type: "number" },
        { name: "tenure_months", label: "Tenure (months)", type: "number" },
        { name: "method", label: "Interest method", type: "select", options: options("reducing", "flat") },
      ]}
      onSubmit={async (values) => {
        await save.mutateAsync(values);
        onDone();
      }}
    />
  );
}
