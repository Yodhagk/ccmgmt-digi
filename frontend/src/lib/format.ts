const inr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
const compact = new Intl.NumberFormat("en-IN", { notation: "compact", maximumFractionDigits: 1 });

/** Display only: all arithmetic happens server-side in decimals. */
export const money = (value: string | number | null | undefined) => (value == null ? "—" : inr.format(Number(value)));
export const short = (value: number) => compact.format(value);
export const day = (value: string | null | undefined) =>
  value ? new Date(`${value.slice(0, 10)}T00:00:00`).toLocaleDateString("en-IN", { dateStyle: "medium" }) : "—";
export const words = (value: string) => value.replace(/[_.]/g, " ").replace(/^./, (c) => c.toUpperCase());
export const today = () => {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
};
