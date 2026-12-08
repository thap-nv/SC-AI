"use client";

import { Rule } from "@/lib/api";

type CaneZone = {
  zone_id: string;
  // How much of the table is covered, 0 to 1.
  material: number;
  // Null on an empty table and in the first two seconds.
  rates: { impurity: number; nonsugar: number } | null;
  shares: Record<string, number> | null;
  // stone and metal, if in view now.
  objects: string[];
};
// ready is false when cane.onnx is missing on the worker.
export type CaneLive = { ready: boolean; zones: CaneZone[] };

export const CANE_CONDITIONS = ["CANE_IMPURITY_RATE", "CANE_NONSUGAR_RATE", "CANE_FOREIGN_OBJECT"];

const RATES = [
  { key: "impurity", condition: "CANE_IMPURITY_RATE", label: "Roots and soil" },
  { key: "nonsugar", condition: "CANE_NONSUGAR_RATE", label: "Leaves and tops" },
] as const;
// The colours painted on the view, CANE_COLORS in the worker's drawing.py. Cane itself is not painted.
const CLASSES = [
  { key: "cane", label: "Cane", color: "" },
  { key: "leaf", label: "Leaves", color: "#CFA300" },
  { key: "top", label: "Tops", color: "#128A50" },
  { key: "root", label: "Roots", color: "#8E4FE0" },
  { key: "soil", label: "Soil", color: "#D9571E" },
];
// Below this the worker calls the table empty: MIN_MATERIAL in cane.py.
const MIN_MATERIAL = 0.2;

const share = (value: number) => `${(value * 100).toFixed(1)}%`;

// A bar from 0 to twice the limit, so the mark stands in the middle and both sides of it can be read.
function Meter({ label, value, limit }: { label: string; value: number | null; limit?: number }) {
  const over = value !== null && limit !== undefined && value > limit;
  const full = limit ? Math.min(1, limit * 2) : 1;
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-baseline gap-2 text-[13px]">
        <span className="flex-1 font-semibold text-fog-50">{label}</span>
        {over ? <span className="rounded-full bg-danger-500/25 px-2 py-[1px] text-[11px] font-semibold text-danger-200">Over the limit</span> : null}
        <span className="font-mono text-[15px] font-semibold text-white">{value === null ? "—" : share(value)}</span>
      </div>
      <div role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={Math.round(full * 1000) / 10} aria-valuenow={value === null ? 0 : Math.round(Math.min(value, full) * 1000) / 10} aria-valuetext={value === null ? "Not measured" : share(value)} className={`relative h-2 rounded ${over ? "bg-danger-500/25" : "bg-brand-500/20"}`}>
        <div className={`h-full rounded transition-[width] duration-500 ${over ? "bg-danger-400" : "bg-brand-500"}`} style={{ width: `${Math.min(1, (value ?? 0) / full) * 100}%` }} />
        {limit !== undefined ? <span className="absolute -inset-y-1 w-0.5 -translate-x-1/2 bg-fog-50" style={{ left: `${Math.min(1, limit / full) * 100}%` }} aria-hidden="true" /> : null}
      </div>
      <span className="text-[11.5px] text-fog-500">{limit === undefined ? "No limit set" : `Limit ${share(limit)}`}</span>
    </div>
  );
}

// What lies on the feeder table: the two shares against their limits, each class, and stones or metal in view.
export default function CaneCard({ cane, rules, zoneNames }: { cane?: CaneLive | null; rules: Rule[]; zoneNames: Record<string, string> }) {
  const zones = cane?.zones || [];
  return (
    <section className="panel-dark flex shrink-0 flex-col gap-3.5 p-4">
      <h2 className="relative text-[15px] font-semibold text-fog-50">Cane quality</h2>
      {cane && !cane.ready ? <p className="relative text-[12.5px] text-amber-300">cane.onnx not installed. Nothing on the table is measured.</p> : null}
      {cane?.ready !== false && zones.length === 0 ? <p className="relative text-[13.5px] text-fog-300">Waiting for the feeder table.</p> : null}
      {zones.map((zone) => {
        // Of several rules on one share, the strictest is the first to alert.
        const limit = (condition: string) => {
          const limits = rules.filter((rule) => rule.enabled && rule.zone_id === zone.zone_id && rule.condition_type === condition).map((rule) => rule.extensions?.max_rate).filter((value): value is number => value !== undefined);
          return limits.length ? Math.min(...limits) : undefined;
        };
        const found = zone.objects.map((name) => name.charAt(0).toUpperCase() + name.slice(1)).join(" and ");
        return (
          <div key={zone.zone_id} className="relative flex flex-col gap-3">
            {zones.length > 1 ? <h3 className="text-[13px] font-semibold text-fog-300">{zoneNames[zone.zone_id] || "Feeder table"}</h3> : null}
            <p role="status" className={`rounded-lg border px-3 py-2 text-[13px] font-semibold ${found ? "border-danger-500 bg-danger-500/20 text-danger-200" : "border-ink-edge bg-ink-raised text-fog-100"}`}>
              {found ? `✗ ${found} on the table` : "✓ No stone or metal in view"}
            </p>
            {RATES.map((rate) => <Meter key={rate.key} label={rate.label} value={zone.rates ? zone.rates[rate.key] : null} limit={limit(rate.condition)} />)}
            {zone.shares ? (
              <dl className="grid grid-cols-2 gap-x-5 gap-y-1 text-[12.5px]">
                {CLASSES.map((item) => (
                  <div key={item.key} className="flex items-center gap-2">
                    <span className={`h-2.5 w-2.5 shrink-0 rounded-sm ${item.color ? "" : "border border-fog-500"}`} style={item.color ? { background: item.color } : undefined} aria-hidden="true" />
                    <dt className="flex-1 text-fog-300">{item.label}</dt>
                    <dd className="font-mono text-fog-100">{share(zone.shares?.[item.key] || 0)}</dd>
                  </div>
                ))}
              </dl>
            ) : (
              <p className="text-[12.5px] text-fog-300">{zone.material < MIN_MATERIAL ? "The table is empty." : "Measuring…"}</p>
            )}
          </div>
        );
      })}
      <p className="relative text-[11.5px] leading-relaxed text-fog-500">Share of the visible surface, not weight. Average of the last 5 seconds.</p>
    </section>
  );
}
