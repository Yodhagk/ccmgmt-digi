"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { button, Load, Modal, Page, Panel } from "@/components/ui";
import { api, useApi, useWrite } from "@/lib/api";
import { makeFormats, words } from "@/lib/format";

type Country = { code: string; name: string; currency: string; global: string[]; local: string[] };
export type LinkedCard = {
  id: string; country: string; country_name: string; bank_name: string; bank_scope: string; nickname: string;
  network: string; last4: string; currency: string; locale: string; credit_limit: string | null;
};

const OTHER = "__other__";
const control = "mt-1 min-h-10 w-full rounded-lg border border-line bg-bg px-3 text-sm";

function AddCard({ countries, onDone }: { countries: Country[]; onDone: () => void }) {
  const [code, setCode] = useState("");
  const [bank, setBank] = useState("");
  const save = useWrite((values: Record<string, string>) => api("/wallet/cards", values));
  const rules = useApi<{ code: string }[]>("/currencies");
  const country = countries.find((c) => c.code === code);
  const currencies = [...new Set([...(rules.data ?? []).map((r) => r.code), ...(country ? [country.currency] : [])])].sort();

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>;
    if (values.bank_name === OTHER) values.bank_name = values.other_bank;
    delete values.other_bank;
    if (!values.credit_limit) delete values.credit_limit;
    save.mutate(values, { onSuccess: onDone });
  }

  return (
    <form method="post" onSubmit={submit} className="grid gap-3 sm:grid-cols-2">
      <label className="text-sm font-medium">Country
        <select required name="country" className={control} value={code} onChange={(e) => { setCode(e.target.value); setBank(""); }}>
          <option value="" disabled>Select a country</option>
          {countries.map((c) => <option key={c.code} value={c.code}>{c.name}</option>)}
        </select>
      </label>
      <label className="text-sm font-medium">Bank
        <select required name="bank_name" className={control} value={bank} disabled={!country} onChange={(e) => setBank(e.target.value)}>
          <option value="" disabled>{country ? "Select a bank" : "Choose a country first"}</option>
          {country && <>
            <optgroup label="Local banks">{country.local.map((b) => <option key={b}>{b}</option>)}</optgroup>
            <optgroup label="Global banks">{country.global.map((b) => <option key={b}>{b}</option>)}</optgroup>
            <option value={OTHER}>Another bank…</option>
          </>}
        </select>
      </label>
      {bank === OTHER && (
        <label className="text-sm font-medium sm:col-span-2">Bank name
          <input required name="other_bank" minLength={2} maxLength={120} className={control} />
        </label>
      )}
      <label className="text-sm font-medium">Card nickname
        <input required name="nickname" maxLength={60} className={control} placeholder="Travel card" />
      </label>
      <label className="text-sm font-medium">Network
        <select name="network" className={control}>
          {["visa", "mastercard", "amex", "rupay", "discover", "jcb", "unionpay", "other"].map((n) => <option key={n} value={n}>{words(n)}</option>)}
        </select>
      </label>
      <label className="text-sm font-medium">Last 4 digits only
        <input required name="last4" inputMode="numeric" pattern="[0-9]{4}" maxLength={4} autoComplete="off" className={control} />
      </label>
      <label className="text-sm font-medium">Currency
        <select key={code} name="currency" className={control} defaultValue={country?.currency}>
          {currencies.map((c) => <option key={c}>{c}</option>)}
        </select>
      </label>
      <label className="text-sm font-medium sm:col-span-2">Credit limit <span className="text-muted">(optional)</span>
        <input name="credit_limit" inputMode="decimal" pattern="[0-9]+(\.[0-9]{1,2})?" className={control} />
      </label>
      <p className="text-sm text-muted sm:col-span-2">Never enter the full card number, expiry, CVV or PIN.</p>
      {save.error && <p role="alert" className="text-sm text-bad sm:col-span-2">{save.error.message}</p>}
      <button className={`${button} sm:col-span-2`} disabled={save.isPending}>{save.isPending ? "Saving…" : "Save card"}</button>
    </form>
  );
}

export default function Wallet() {
  const banks = useApi<Country[]>("/banks");
  const cards = useApi<LinkedCard[]>("/wallet/cards");
  return (
    <Page
      title="My wallet"
      actions={
        <Modal label="Add card" primary>
          {(close) => (banks.data ? <AddCard countries={banks.data} onDone={close} /> : <p role="status">Loading banks…</p>)}
        </Modal>
      }
    >
      <p className="text-sm text-muted">Your own cards from any bank. Only you can see them, and nothing is connected to your bank.</p>
      <Load query={cards}>
        {(rows) =>
          rows.length ? (
            <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {rows.map((card) => (
                <li key={card.id}>
                  <Panel>
                    <h2 className="text-base font-semibold">
                      <Link className="text-accent underline" href={`/wallet/${card.id}`}>{card.nickname} •••• {card.last4}</Link>
                    </h2>
                    <p className="text-sm">{card.bank_name}</p>
                    <p className="text-sm text-muted">{card.country_name} · {words(card.network)} · {card.currency}</p>
                    {card.credit_limit && <p className="mt-2 text-sm">Limit {makeFormats(card.currency, card.locale).money(card.credit_limit)}</p>}
                  </Panel>
                </li>
              ))}
            </ul>
          ) : (
            <Panel><p className="py-6 text-center text-muted">No cards yet. Choose “Add card” to start.</p></Panel>
          )
        }
      </Load>
    </Page>
  );
}
