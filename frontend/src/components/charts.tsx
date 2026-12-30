"use client";

import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useFormats } from "@/lib/format";

type Point = Record<string, string | number>;
const axis = { stroke: "var(--muted)", fontSize: 12, tickLine: false };
const makeTooltip = (money: (n: number) => string) => ({ contentStyle: { background: "var(--surface)", border: "1px solid var(--line)", borderRadius: 8 }, formatter: (v: unknown) => money(Number(v)) });

export function Bars({ data, x, y, label }: { data: Point[]; x: string; y: string; label: string }) {
  const { money, short } = useFormats();
  const tooltip = makeTooltip(money);
  return (
    <div role="img" aria-label={label} className="h-64">
      <ResponsiveContainer>
        <BarChart data={data}>
          <CartesianGrid stroke="var(--line)" vertical={false} />
          <XAxis dataKey={x} {...axis} />
          <YAxis tickFormatter={short} width={52} {...axis} />
          <Tooltip cursor={{ fill: "var(--line)", opacity: 0.4 }} {...tooltip} />
          <Bar dataKey={y} fill="var(--accent)" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Trend({ data, x, y, label }: { data: Point[]; x: string; y: string; label: string }) {
  const { money, short } = useFormats();
  const tooltip = makeTooltip(money);
  return (
    <div role="img" aria-label={label} className="h-64">
      <ResponsiveContainer>
        <LineChart data={data}>
          <CartesianGrid stroke="var(--line)" vertical={false} />
          <XAxis dataKey={x} minTickGap={24} {...axis} />
          <YAxis tickFormatter={short} width={52} {...axis} />
          <Tooltip {...tooltip} />
          <Line dataKey={y} stroke="var(--accent)" strokeWidth={2} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
