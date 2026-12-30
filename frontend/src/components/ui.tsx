"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useId, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { useFormats, words } from "@/lib/format";

export const button =
  "inline-flex min-h-10 items-center justify-center rounded-lg bg-accent px-4 text-sm font-semibold text-accent-ink transition hover:brightness-110 disabled:opacity-50";
export const ghost =
  "inline-flex min-h-10 items-center justify-center rounded-lg border border-line px-3 text-sm font-medium transition hover:border-accent disabled:opacity-50";

export function Page({ title, actions, children }: { title: string; actions?: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">{title}</h1>
        <div className="flex flex-wrap gap-2">{actions}</div>
      </div>
      {children}
    </div>
  );
}

export function Panel({ title, children, className = "" }: { title?: string; children: React.ReactNode; className?: string }) {
  return (
    <section className={`rounded-2xl border border-line bg-surface p-5 ${className}`}>
      {title && <h2 className="mb-3 text-base font-semibold">{title}</h2>}
      {children}
    </section>
  );
}

export function Stat({ label, value, tone }: { label: string; value: React.ReactNode; tone?: "good" | "bad" }) {
  return (
    <Panel>
      <p className="text-sm text-muted">{label}</p>
      <p className={`mt-1 text-2xl font-bold tabular-nums ${tone === "bad" ? "text-bad" : tone === "good" ? "text-good" : ""}`}>
        {value}
      </p>
    </Panel>
  );
}

export function Badge({ value }: { value: string }) {
  const tone = ["active", "verified", "closed", "approved", "recorded"].includes(value)
    ? "text-good"
    : ["rejected", "reversed", "frozen"].includes(value)
      ? "text-bad"
      : "text-muted";
  return <span className={`rounded-full border border-line px-2 py-0.5 text-xs font-semibold ${tone}`}>{words(value)}</span>;
}

/** Renders the loading and error states so pages only handle data. */
export function Load<T>({ query, children }: { query: { data?: T; error: Error | null }; children: (data: T) => React.ReactNode }) {
  if (query.error)
    return (
      <p role="alert" className="rounded-xl border border-bad p-4 text-bad">
        {query.error.message}
      </p>
    );
  if (query.data === undefined)
    return (
      <div role="status" aria-label="Loading" className="space-y-3">
        {[0, 1, 2].map((i) => (
          <div key={i} className="h-20 animate-pulse rounded-2xl bg-line" />
        ))}
      </div>
    );
  return <>{children(query.data)}</>;
}

const PAGE_ROWS = 100;

export function Table<T>({ rows, columns, empty, caption }: {
  rows: T[];
  columns: { head: string; cell: (row: T) => React.ReactNode; right?: boolean }[];
  empty: string;
  caption: string;
}) {
  // Only the DOM is paged: every row is already loaded, so filtering still searches all of them.
  const [shown, setShown] = useState(PAGE_ROWS);
  if (!rows.length) return <p className="py-6 text-center text-muted">{empty}</p>;
  return (
    <div className="overflow-x-auto" tabIndex={0} role="region" aria-label={caption}>
      <table className="w-full text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr className="border-b border-line text-muted">
            {columns.map((c) => (
              <th key={c.head} scope="col" className={`whitespace-nowrap px-3 py-2 font-medium ${c.right ? "text-right" : "text-left"}`}>
                {c.head}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.slice(0, shown).map((row, i) => (
            <tr key={(row as { id?: string }).id ?? i} className="border-b border-line last:border-0">
              {columns.map((c) => (
                <td key={c.head} className={`whitespace-nowrap px-3 py-2 ${c.right ? "text-right tabular-nums" : ""}`}>
                  {c.cell(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length > shown && (
        <div className="flex items-center justify-center gap-3 pt-3 text-sm text-muted">
          Showing {shown} of {rows.length}
          <button type="button" className={ghost} onClick={() => setShown(shown + PAGE_ROWS)}>Show more</button>
        </div>
      )}
    </div>
  );
}

export type Field = {
  name: string;
  label: string;
  type?: "text" | "email" | "password" | "date" | "number" | "select";
  options?: { value: string; label: string }[];
  value?: string;
  optional?: boolean;
};

export const options = (...values: string[]) => values.map((value) => ({ value, label: words(value) }));

/** React Hook Form + Zod. Values are sent as strings so money never passes through floats. */
export function Form({ fields, submit, onSubmit, reset = true }: {
  fields: Field[];
  submit: string;
  onSubmit: (values: Record<string, string>) => Promise<unknown>;
  reset?: boolean;
}) {
  const id = useId();
  const [failure, setFailure] = useState("");
  const { symbol } = useFormats();
  fields = fields.map(field => ({ ...field, label: field.label.replace("₹", symbol) }));
  const schema = z.object(
    Object.fromEntries(fields.map((f) => [f.name, f.optional ? z.string() : z.string().trim().min(1, `${f.label} is required`)])),
  );
  const form = useForm<Record<string, string>>({
    resolver: zodResolver(schema) as never,
    defaultValues: Object.fromEntries(fields.map((f) => [f.name, f.value ?? f.options?.[0]?.value ?? ""])),
  });
  const send = form.handleSubmit(async (values) => {
    setFailure("");
    try {
      await onSubmit(Object.fromEntries(Object.entries(values).filter(([, v]) => v !== "")));
      if (reset) form.reset();
    } catch (error) {
      setFailure((error as Error).message);
    }
  });
  const control = "min-h-10 w-full rounded-lg border border-line bg-bg px-3 text-sm";
  return (
    <form onSubmit={send} noValidate className="grid gap-3 sm:grid-cols-2">
      {fields.map((f) => {
        const error = form.formState.errors[f.name]?.message as string | undefined;
        const props = {
          id: `${id}-${f.name}`,
          className: control,
          "aria-invalid": !!error,
          "aria-describedby": error ? `${id}-${f.name}-error` : undefined,
          ...form.register(f.name),
        };
        return (
          <div key={f.name}>
            <label htmlFor={props.id} className="mb-1 block text-sm font-medium">
              {f.label}
              {f.optional && <span className="text-muted"> (optional)</span>}
            </label>
            {f.type === "select" ? (
              <select {...props}>
                {f.options?.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            ) : (
              <input {...props} type={f.type === "number" ? "text" : (f.type ?? "text")} inputMode={f.type === "number" ? "decimal" : undefined} />
            )}
            {error && (
              <p id={`${id}-${f.name}-error`} className="mt-1 text-xs text-bad">
                {error}
              </p>
            )}
          </div>
        );
      })}
      <div className="sm:col-span-2">
        {failure && (
          <p role="alert" className="mb-2 text-sm text-bad">
            {failure}
          </p>
        )}
        <button className={button} disabled={form.formState.isSubmitting}>
          {form.formState.isSubmitting ? "Working…" : submit}
        </button>
      </div>
    </form>
  );
}

export function Modal({ label, title, children, primary }: {
  label: string;
  title?: string;
  primary?: boolean;
  children: (close: () => void) => React.ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  const close = () => ref.current?.close();
  return (
    <>
      <button
        type="button"
        className={primary ? button : ghost}
        onClick={() => {
          setOpen(true);
          ref.current?.showModal();
        }}
      >
        {label}
      </button>
      <dialog ref={ref} onClose={() => setOpen(false)} aria-label={title ?? label} className="m-auto w-[min(36rem,94vw)] rounded-2xl p-5">
        <div className="mb-4 flex items-center justify-between gap-4">
          <h2 className="text-lg font-bold">{title ?? label}</h2>
          <button type="button" className={ghost} onClick={close}>
            Close
          </button>
        </div>
        {open && children(close)}
      </dialog>
    </>
  );
}
