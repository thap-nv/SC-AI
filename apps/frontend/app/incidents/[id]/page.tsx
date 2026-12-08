"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import Shell from "@/components/shell";
import { DangerButton, ErrorText, GhostButton, PrimaryButton, SeverityTag, Snapshot, StatusPill } from "@/components/ui";
import { api, getUser, Incident } from "@/lib/api";
import { emitIncident, useIncidentEvents } from "@/lib/live";
import { eventLabel, formatWhen, incidentMoment, shortId, STATUS_LABELS } from "@/lib/labels";

type Feedback = { id: string; decision: string; comment: string; user_name: string; created_at: string };

// The worker's clip of the whole violation, everyone but the person at fault blurred.
function ViolationClip({ id, className = "" }: { id: string; className?: string }) {
  const [src, setSrc] = useState("");
  useEffect(() => {
    let alive = true;
    let current = "";
    api<Blob>(`/api/incidents/${id}/clip`)
      .then((blob) => {
        current = URL.createObjectURL(blob);
        if (alive) setSrc(current);
        else URL.revokeObjectURL(current);
      })
      .catch(() => undefined);
    return () => {
      alive = false;
      if (current) URL.revokeObjectURL(current);
    };
  }, [id]);
  if (src) return <video src={src} controls autoPlay muted loop playsInline className={`bg-ink object-contain ${className}`} />;
  return <div className={`grid place-items-center bg-stripes font-mono text-[11.5px] text-husk-500 ${className}`}>violation clip</div>;
}

export default function IncidentDetailPage() {
  const params = useParams<{ id: string }>();
  const [incident, setIncident] = useState<Incident | null>(null);
  const [feedback, setFeedback] = useState<Feedback[]>([]);
  const [comment, setComment] = useState("");
  const [error, setError] = useState("");
  const [canReview, setCanReview] = useState(false);
  const [view, setView] = useState<"clip" | "snapshot">("clip");
  useEffect(() => setCanReview(["ADMIN", "SAFETY_MANAGER"].includes(getUser()?.role || "")), []);

  function load() {
    api<Incident>(`/api/incidents/${params.id}`).then(setIncident).catch((err) => setError(err.message));
    api<Feedback[]>(`/api/incidents/${params.id}/feedback`).then(setFeedback).catch(() => undefined);
  }
  useEffect(load, [params.id]);
  useIncidentEvents((changed) => {
    if (!changed || changed.id === params.id) load();
  }, 500);

  async function review(path: string) {
    setError("");
    try {
      const updated = await api<Incident>(`/api/incidents/${params.id}/${path}`, { method: "POST", body: JSON.stringify({ comment }) });
      setComment("");
      emitIncident(updated);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Review failed");
    }
  }

  const open = incident && ["NEW", "CONFIRMED"].includes(incident.status);
  const showClip = Boolean(incident?.clip_uri) && (view === "clip" || !incident?.snapshot_uri);
  // The clip is cut from the replay, which waits a minute to know who was at fault from the start.
  const clipComing = incident && !incident.clip_uri && Date.now() - new Date(incident.created_at).getTime() < 5 * 60 * 1000;

  return (
    <Shell title={incident ? eventLabel(incident.event_type) : "Incident"} back={{ href: "/incidents", label: "Incidents" }}>
      {error ? <ErrorText>{error}</ErrorText> : null}
      {incident ? (
        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_360px]">
          <section className="panel overflow-hidden">
            <div className="relative aspect-video bg-stripes">
              {showClip ? (
                <ViolationClip id={params.id} className="absolute inset-0 h-full w-full" />
              ) : incident.snapshot_uri ? (
                <Snapshot path={`/api/incidents/${params.id}/snapshot`} alt="Incident snapshot" placeholder="evidence snapshot" className="absolute inset-0 h-full w-full" />
              ) : (
                <div className="grid h-full place-items-center font-mono text-xs text-husk-500">No snapshot was stored for this incident.</div>
              )}
              {incident.clip_uri && incident.snapshot_uri ? (
                <div className="absolute right-3 top-3 flex overflow-hidden rounded-md border border-line-soft bg-white/90 text-xs font-medium">
                  {(["clip", "snapshot"] as const).map((option) => (
                    <button key={option} type="button" onClick={() => setView(option)} className={`px-3 py-1.5 ${view === option ? "bg-bark-800 text-white" : "text-bark-600"}`}>
                      {option === "clip" ? "Violation clip" : "Snapshot"}
                    </button>
                  ))}
                </div>
              ) : null}
            </div>
            {clipComing ? <div className="border-t border-line-soft px-4 py-2 text-xs text-bark-500">The clip of the whole violation, with everyone else blurred, is added about a minute after the alert.</div> : null}
            <div className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 text-xs text-bark-500">
              <span>The recording around it is kept for 24 hours. Replay it next to another camera, such as the sink camera for a door alert.</span>
              <Link href={`/replay?a=${incident.camera_id}&at=${encodeURIComponent(incidentMoment(incident))}`} className="link shrink-0 text-[13px]">Replay →</Link>
            </div>
          </section>
          <section className="panel flex flex-col gap-4 p-5 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs text-bark-400">{shortId(incident.id)}</span>
              <SeverityTag severity={incident.severity} />
              <StatusPill status={incident.status} />
              {incident.ai_mode ? <span className={`text-xs font-medium ${incident.ai_mode === "DEMO" ? "text-amber-800" : "text-leaf-700"}`}>AI Mode: {incident.ai_mode}</span> : null}
            </div>
            <dl className="grid grid-cols-[110px_1fr] gap-y-2.5 text-[13.5px]">
              {[
                ["Camera", incident.camera_name || "—"],
                ["Zone", incident.zone_name || "—"],
                ["Rule", incident.rule_name || "—"],
                ["AI confidence", incident.confidence === null ? "—" : `${Math.round(incident.confidence * 100)}%`],
                ["Model", `${incident.model_name || "—"} ${incident.model_version || ""}`],
                ["Started", formatWhen(incident.started_at)],
                ["Ended", formatWhen(incident.ended_at)],
                ["Track", incident.track_id || "—"],
              ].map(([label, value]) => (
                <div key={label} className="contents">
                  <dt className="text-bark-400">{label}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
            {canReview && open ? (
              <div className="flex flex-col gap-2.5 border-t border-line-soft pt-4">
                <textarea rows={3} placeholder="Note for the record (optional)" value={comment} onChange={(e) => setComment(e.target.value)} />
                {/* Two equal columns, as in the review drawer; an odd last button takes the whole row. */}
                <div className="grid grid-cols-2 gap-2.5 [&>*:last-child:nth-child(odd)]:col-span-2">
                  {incident.status === "NEW" ? <DangerButton className="py-3" onClick={() => review("confirm")}>Confirm violation</DangerButton> : null}
                  <GhostButton className="py-3" onClick={() => review("false-positive")}>False positive</GhostButton>
                  <PrimaryButton className="py-3" onClick={() => review("resolve")}>Mark resolved</PrimaryButton>
                </div>
              </div>
            ) : null}
            <div className="border-t border-line-soft pt-4">
              <h2 className="font-semibold">Review history</h2>
              <ul className="mt-2 space-y-2">
                {feedback.map((item) => (
                  <li key={item.id} className="rounded-lg bg-sand px-3 py-2">
                    <div className="font-medium">{STATUS_LABELS[item.decision] || item.decision} · {item.user_name}</div>
                    <div className="font-mono text-xs text-bark-400">{formatWhen(item.created_at)}</div>
                    {item.comment ? <div className="mt-1">{item.comment}</div> : null}
                  </li>
                ))}
                {feedback.length === 0 ? <li className="text-bark-500">No review yet.</li> : null}
              </ul>
            </div>
          </section>
        </div>
      ) : null}
    </Shell>
  );
}
