"use client";

import Link from "next/link";
import { useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import Brand from "./brand";
import { api, useApi } from "@/lib/api";

function CurrencyChoice() {
  const rules = useApi<{ code: string; locale: string }[]>("/currencies");
  if (rules.isError) return <p role="alert">Currencies unavailable. Reload before registering.</p>;
  if (!rules.data) return <p role="status">Loading currencies…</p>;
  const suggested = rules.data.find(rule => rule.locale === navigator.language)?.code;
  const names = new Intl.DisplayNames(["en"], { type: "currency" });
  return <>
    <label>Account currency
      <select required name="currency" defaultValue={suggested ?? ""} className="mt-1 w-full rounded-lg border border-line bg-bg p-3">
        <option value="" disabled>Select a currency</option>
        {rules.data.map(({code}) => <option key={code} value={code}>{code} · {names.of(code)}</option>)}
      </select>
    </label>
    <p className="-mt-2 text-sm text-muted">{suggested && `Suggested from browser language: ${suggested}. `}All records in this account use this currency. It cannot be changed later.</p>
  </>;
}

export default function Account({ register = false, individual = false }: { register?: boolean; individual?: boolean }) {
  const router = useRouter();
  const client = useQueryClient();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [personal, setPersonal] = useState(individual);
  const [challenge, setChallenge] = useState("");
  const [email, setEmail] = useState("");
  const [notice, setNotice] = useState("");
  const action = challenge ? "Verify email" : register ? "Create account" : "Sign in";

  async function resend() {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const next = await api("/auth/resend", { challenge });
      setChallenge(next.challenge);
      setNotice("A new code was sent. Only the latest code works.");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const data = new FormData(event.currentTarget);
    if (!data.get("employee_id")) data.delete("employee_id");
    setError("");
    setBusy(true);
    try {
      if (register && !challenge && !data.get("currency")) throw new Error("Choose a currency before continuing.");
      const result = challenge
        ? await api("/auth/verify", { challenge, code: data.get("code") })
        : await api(register ? "/auth/register" : "/auth/login", Object.fromEntries(data));
      if (result.challenge) {
        setEmail(String(data.get("email")));
        setChallenge(result.challenge);
        client.clear();
        setBusy(false);
        return;
      }
      client.clear();
      router.replace("/overview");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Please try again.");
      setBusy(false);
    }
  }

  return (
    <main className="finance-sky grid min-h-screen place-items-center px-4 py-10">
      <section className="w-full max-w-md rounded-3xl bg-surface p-7 text-ink shadow-xl sm:p-10">
        <Link href="/" aria-label="FinEdge home"><Brand /></Link>
        <p className="mt-1 text-xs font-semibold tracking-widest text-muted">BY AINEXUSOPS</p>
        <h1 className="mt-6 text-3xl font-bold tracking-tight">{challenge ? "Check your email" : register ? "Create your account" : "Welcome back"}</h1>
        <p className="mt-2 text-sm text-muted">{challenge ? `Enter the six-digit code sent to ${email}. It expires in 10 minutes.` : register ? "Use demo details only. Existing team members should ask their administrator for access." : "Sign in to your FinEdge workspace."}</p>
        <form method="post" onSubmit={submit} className="my-6 grid gap-4 [&_input]:mt-1 [&_input]:w-full [&_input]:rounded-lg [&_input]:border [&_input]:border-line [&_input]:bg-bg [&_input]:p-3">
          {challenge ? <>
            <label>Verification code
              <input key={challenge} name="code" required inputMode="numeric" autoComplete="one-time-code"
                pattern="[0-9]{6}" maxLength={6} className="text-center text-2xl tracking-[.4em]" />
            </label>
            <button type="button" disabled={busy} onClick={resend} className="text-accent">Resend code</button>
            <p className="text-sm text-muted" role="status">{notice || "You can request another code after one minute."}</p>
          </> : <>
          {register && <>
            <fieldset className="flex gap-2">
              <legend className="sr-only">Account type</legend>
              {["Workspace", "Individual"].map((type, i) => (
                <label key={type} className="flex flex-1 cursor-pointer items-center justify-center gap-2 rounded-xl border border-line py-3 text-sm has-checked:border-accent has-checked:text-accent [&_input]:!mt-0 [&_input]:!w-auto">
                  <input type="radio" name="account_type" value={type.toLowerCase()} checked={personal === (i === 1)}
                    onChange={() => { setPersonal(i === 1); setError(""); }} />{type}
                </label>
              ))}
            </fieldset>
            <p className="text-sm text-muted">{personal ? "Your private profile gives you access to your own records." : "Create a new organization and manage its staff as administrator."}</p>
            {!personal && <>
            <label>Organization name<input required name="organization_name" autoComplete="organization" minLength={2} maxLength={120} /></label>
            <label>Employee ID <span className="text-sm text-muted">(optional)</span>
              <input name="employee_id" maxLength={40} pattern="[A-Za-z0-9][A-Za-z0-9._\-]*" placeholder="Auto-assigned if blank" />
            </label>
            </>}
            <CurrencyChoice />
            <label>Your name<input required name="full_name" autoComplete="name" minLength={2} maxLength={120} /></label>
          </>}
          <label>Email<input required type="email" name="email" autoComplete="username" /></label>
          <label>Password<input required type="password" name="password" autoComplete={register ? "new-password" : "current-password"}
            minLength={register ? 10 : undefined} maxLength={register ? 72 : undefined} aria-describedby={register ? "hint" : undefined} /></label>
          {register && <p id="hint" className="-mt-2 text-sm text-muted">Use 10 to 72 characters.</p>}
          </>}
          {error && <p role="alert" className="text-sm text-bad">{error}</p>}
          <button disabled={busy} className="cursor-pointer rounded-xl bg-accent py-3 font-semibold text-accent-ink disabled:opacity-70">{busy ? "Please wait…" : action}</button>
        </form>
        {challenge ? <a href="/login" className="text-accent">Return to sign in</a> : <Link href={register ? "/login" : "/register"} className="font-semibold text-accent hover:underline">
          {register ? "Already registered? Sign in" : "Create an account"}
        </Link>}
      </section>
    </main>
  );
}
