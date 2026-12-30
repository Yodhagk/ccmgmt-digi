import { createContext, useContext } from "react";

export function makeFormats(currency: string, locale: string) {
  const amount = new Intl.NumberFormat(locale, { style: "currency", currency });
  const compact = new Intl.NumberFormat(locale, { notation: "compact", maximumFractionDigits: 1 });
  const date = new Intl.DateTimeFormat(locale, { dateStyle: "medium" });
  const symbol = amount.formatToParts(0).find(part => part.type === "currency")?.value ?? currency;
  return {
    currency, locale, symbol,
    money: (value: string | number | null | undefined) => value == null ? "—" : amount.format(Number(value)),
    short: (value: number) => compact.format(value),
    // One shared formatter: toLocaleDateString builds a new one on every call.
    day: (value: string | null | undefined) => value ? date.format(new Date(`${value.slice(0, 10)}T00:00:00`)) : "—",
  };
}

export const Formats = createContext<ReturnType<typeof makeFormats> | null>(null);
export function useFormats() {
  const formats = useContext(Formats);
  if (!formats) throw new Error("A verified workspace is required");
  return formats;
}

export const words = (value: string) => value.replace(/[_.]/g, " ").replace(/^./, (c) => c.toUpperCase());
export const today = () => {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
};
