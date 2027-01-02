"use client";
import Brand from "@/components/brand";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { ghost } from "@/components/ui";
import { api, useMe } from "@/lib/api";
import { Formats, makeFormats, words } from "@/lib/format";

/** `need`: show the item if the user holds any of these permissions. */
const NAV = [
  { href: "/overview", label: "Overview" },
  { href: "/wallet", label: "My wallet" },
  { href: "/cards", label: "Cards", need: ["cards:read", "self:read"] },
  { href: "/loans", label: "Loans", need: ["loans:read", "self:read"] },
  { href: "/transactions", label: "Transactions", need: ["cards:read", "self:read"] },
  { href: "/payments", label: "Payments", need: ["payments:read", "self:read"] },
  { href: "/debt", label: "Debt planner", need: ["loans:read", "self:read"] },
  { href: "/calculators", label: "Calculators" },
  { href: "/customers", label: "Customers", need: ["customers:read"] },
  { href: "/admin", label: "Administration", need: ["users:write", "audit:read", "reports:read"] },
];

function applyTheme(theme: string) {
  const dark = theme === "dark" || (theme === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.classList.toggle("dark", dark);
}

export default function Shell({ children }: { children: React.ReactNode }) {
  const me = useMe();
  const router = useRouter();
  const path = usePathname();
  const client = useQueryClient();
  const [open, setOpen] = useState(true);
  const [theme, setTheme] = useState("system");
  const [search, setSearch] = useState("");
  const palette = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    setTheme(localStorage.getItem("theme") ?? "system");
    setOpen(window.innerWidth >= 768);
    const onKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        if (!palette.current?.open) palette.current?.showModal();
      }
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (me.error?.status === 401) router.replace("/login");
  }, [me.error, router]);

  // A new object here re-renders every table on the page, so only rebuild when the settings change.
  const { currency, locale } = me.data ?? {};
  const formats = useMemo(() => (currency && locale ? makeFormats(currency, locale) : null), [currency, locale]);

  if (me.error && me.error.status !== 401)
    return (
      <p role="alert" className="p-8 text-bad">
        Cannot reach the server. Check that the API is running, then reload.
      </p>
    );
  if (!me.data) return <p role="status" className="p-8 text-muted">Loading…</p>;

  const items = NAV.filter((n) => !n.need || n.need.some(me.can));
  const matches = items.filter((n) => n.label.toLowerCase().includes(search.toLowerCase()));
  const go = (href: string) => {
    palette.current?.close();
    router.push(href);
  };

  return (
    <Formats.Provider value={formats}>
    <div className="min-h-screen md:flex">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:bg-surface focus:p-3">
        Skip to content
      </a>
      <header className="border-b border-line bg-surface p-3 md:min-h-screen md:border-b-0 md:border-r">
        <div className="flex items-center justify-between gap-3">
          {open && <Brand />}
          <button type="button" className={ghost} aria-expanded={open} onClick={() => setOpen(!open)}>
            {open ? "Hide menu" : "Menu"}
          </button>
        </div>
        {open && (
          <nav aria-label="Main" className="mt-4 flex flex-col gap-1 md:w-52">
            {items.map((item) => {
              const current = path.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={current ? "page" : undefined}
                  className={`rounded-lg px-3 py-2 text-sm font-medium ${current ? "bg-accent text-accent-ink" : "hover:bg-bg"}`}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        )}
      </header>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center justify-end gap-2 border-b border-line bg-surface px-4 py-2">
          <button type="button" className={`${ghost} mr-auto`} onClick={() => palette.current?.showModal()}>
            Jump to… <kbd className="ml-2 text-xs text-muted">Ctrl K</kbd>
          </button>
          <span className="text-sm text-muted">
            {me.data.currency} · {me.data.full_name} · {me.data.account_type === "individual" ? "Individual" : words(me.data.role)}
            {me.data.employee_id && (
              <span className="block max-w-xs break-words text-xs">{me.data.workspace_name} · {me.data.employee_id}</span>
            )}
          </span>
          <label className="text-sm">
            <span className="sr-only">Theme</span>
            <select
              className={ghost}
              value={theme}
              onChange={(e) => {
                setTheme(e.target.value);
                localStorage.setItem("theme", e.target.value);
                applyTheme(e.target.value);
              }}
            >
              <option value="system">System theme</option>
              <option value="light">Light</option>
              <option value="dark">Dark</option>
            </select>
          </label>
          <button
            type="button"
            className={ghost}
            onClick={async () => {
              await api("/auth/logout", {});
              client.clear();
              router.push("/login");
            }}
          >
            Sign out
          </button>
        </div>
        <main id="main" className="mx-auto max-w-6xl p-4 md:p-6">
          {children}
        </main>
      </div>
      <dialog ref={palette} aria-label="Jump to a page" onClose={() => setSearch("")} className="m-auto w-[min(28rem,92vw)] rounded-2xl p-3">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (matches[0]) go(matches[0].href);
          }}
        >
          <input autoFocus aria-label="Page name" placeholder="Type a page name" value={search} onChange={(e) => setSearch(e.target.value)} className="min-h-10 w-full rounded-lg border border-line bg-bg px-3" />
        </form>
        <ul className="mt-2">
          {matches.map((item) => (
            <li key={item.href}>
              <button type="button" className="w-full rounded-lg px-3 py-2 text-left hover:bg-bg" onClick={() => go(item.href)}>
                {item.label}
              </button>
            </li>
          ))}
          {!matches.length && <li className="px-3 py-2 text-muted">No page matches</li>}
        </ul>
      </dialog>
    </div>
    </Formats.Provider>
  );
}
