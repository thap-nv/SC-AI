"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, GateEvent } from "@/lib/api";
import { formatPlate, formatTime, gateView } from "@/lib/labels";

export type GateVisit = {
  zone_id: string;
  plate: string | null;
  plate_read: string;
  confidence: number;
  vehicle_type?: string | null;
  seen_s: number;
  event_id?: string | null;
  result?: string | null;
  reason?: string | null;
  company?: string | null;
};
// ready is false when plate.onnx or plate_ocr.onnx is missing on the worker.
export type GateLive = { ready: boolean; visits: GateVisit[] };

const TONES: Record<string, string> = {
  green: "border-success-600 bg-success-600/15 text-success-200",
  red: "border-danger-500 bg-danger-500/20 text-danger-200",
  slate: "border-fog-500 bg-ink-edge text-fog-300",
};

// The vehicle at the gate in large type, or the last one seen while the lane is empty.
export default function GateCard({ cameraId, gate }: { cameraId: string; gate?: GateLive | null }) {
  const [last, setLast] = useState<GateEvent | null>(null);
  useEffect(() => {
    const load = () => api<{ items: GateEvent[] }>(`/api/gate-events?camera_id=${cameraId}&limit=1`).then((page) => setLast(page.items[0] || null)).catch(() => undefined);
    load();
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [cameraId]);

  const visit = gate?.visits[0];
  // The stored event also knows what the guard has decided since.
  const stored = visit ? (last && last.id === visit.event_id ? last : null) : last;
  const plate = stored?.plate || visit?.plate;
  const view = stored ? gateView(stored) : visit?.result ? gateView({ result: visit.result, reason: visit.reason }) : visit ? { label: "Reading plate", tone: "slate" } : null;

  return (
    <section className="panel-dark flex shrink-0 flex-col gap-3 p-4">
      <div className="relative flex items-baseline gap-2.5">
        <h2 className="flex-1 text-[15px] font-semibold text-fog-50">{visit ? "At the gate now" : "Last vehicle"}</h2>
        {!visit && last ? <span className="font-mono text-[11.5px] text-fog-500">{formatTime(last.seen_at)}</span> : null}
      </div>
      {view ? (
        <div className={`relative flex flex-col gap-1.5 rounded-lg border-2 px-4 py-3 ${TONES[view.tone] || TONES.slate}`}>
          <span className="font-mono text-[28px] font-bold leading-tight text-white">{plate ? formatPlate(plate) : "—"}</span>
          <span className="text-sm font-semibold">{view.label}</span>
          <span className="text-[13px] text-fog-100">{stored?.company || visit?.company || (plate ? "No company on the list" : "Plate not settled")}</span>
        </div>
      ) : (
        <p className="relative text-[13.5px] text-fog-300">No vehicle seen yet.</p>
      )}
      {gate && !gate.ready ? <p className="relative text-[12.5px] text-amber-300">plate.onnx or plate_ocr.onnx not installed. Every vehicle waits for the guard.</p> : null}
      <Link href="/gate" className="relative self-start text-[13px] font-semibold text-brand-300 hover:text-white">Open the gate log →</Link>
    </section>
  );
}
