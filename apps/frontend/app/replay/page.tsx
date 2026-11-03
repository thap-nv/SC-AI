"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Shell from "@/components/shell";
import { ErrorText, GhostButton, PrimaryButton, Segmented } from "@/components/ui";
import { api, Camera, Incident } from "@/lib/api";
import { eventLabel, formatDay, formatTime, incidentMoment } from "@/lib/labels";

type Segment = { name: string; start: string; end: string };
type Span = { name: string; start: number; end: number };

const WINDOWS = [
  { value: "300", label: "5 min" },
  { value: "900", label: "15 min" },
  { value: "3600", label: "1 hour" },
];
const SPEEDS = [
  { value: "0.5", label: "0.5×" },
  { value: "1", label: "1×" },
  { value: "2", label: "2×" },
  { value: "4", label: "4×" },
];
// Factory time is UTC+7 all year, so a datetime-local value reads as factory time whatever the browser's zone.
const FACTORY_OFFSET_MS = 7 * 3600 * 1000;
// A video further than this from the shared clock is moved back onto it.
const DRIFT_S = 0.35;
// How often the shared clock advances and each video is checked against it.
const SYNC_MS = 100;
// Segments are cut every minute; a frame this close after one's last still shows it rather than a gap.
const TAIL_MS = 600;
const PAIR_KEY = "replay-pair";

function toInput(ms: number) {
  return new Date(ms + FACTORY_OFFSET_MS).toISOString().slice(0, 19);
}

function fromInput(value: string) {
  const ms = Date.parse(`${value.length === 16 ? `${value}:00` : value}Z`);
  return Number.isNaN(ms) ? null : ms - FACTORY_OFFSET_MS;
}

function factoryDate(ms: number) {
  return new Date(ms + FACTORY_OFFSET_MS).toISOString().slice(0, 10);
}

function spans(segments: Segment[]): Span[] {
  return segments.map((segment) => ({ name: segment.name, start: Date.parse(segment.start), end: Date.parse(segment.end) }));
}

function covering(list: Span[], at: number) {
  return list.find((span) => span.start <= at && at <= span.end + TAIL_MS) || null;
}

// Segment videos fetched as blobs, since the API needs the bearer token. A few minutes' worth are kept for seeking back.
const videoCache = new Map<string, Promise<string>>();
function segmentUrl(cameraId: string, name: string) {
  const key = `${cameraId}/${name}`;
  let url = videoCache.get(key);
  if (!url) {
    url = api<Blob>(`/api/cameras/${cameraId}/recordings/${name}`).then((blob) => URL.createObjectURL(blob));
    url.catch(() => videoCache.delete(key));
    videoCache.set(key, url);
    while (videoCache.size > 12) {
      const oldest = videoCache.keys().next().value as string;
      videoCache.get(oldest)?.then((old) => URL.revokeObjectURL(old)).catch(() => undefined);
      videoCache.delete(oldest);
    }
  }
  return url;
}

type Clock = { at: number; playing: boolean; speed: number };

function Pane({ camera, segments, clock }: { camera: Camera | undefined; segments: Span[]; clock: React.MutableRefObject<Clock> }) {
  const video = useRef<HTMLVideoElement>(null);
  const loaded = useRef<string>("");
  const [showing, setShowing] = useState<"video" | "gap" | "loading">("gap");

  useEffect(() => {
    if (!camera) return;
    let alive = true;
    const tick = () => {
      if (!alive) return;
      const element = video.current;
      if (!element) return;
      const { at, playing, speed } = clock.current;
      const span = covering(segments, at);
      if (!span) {
        if (!element.paused) element.pause();
        setShowing("gap");
        return;
      }
      const next = segments[segments.indexOf(span) + 1];
      if (next && span.end - at < 10000) void segmentUrl(camera.id, next.name);
      if (loaded.current !== span.name) {
        loaded.current = span.name;
        setShowing("loading");
        segmentUrl(camera.id, span.name)
          .then((url) => {
            if (alive && loaded.current === span.name) element.src = url;
          })
          .catch(() => {
            if (loaded.current === span.name) setShowing("gap");
          });
        return;
      }
      if (element.readyState < 1) return;
      setShowing("video");
      const target = Math.min((at - span.start) / 1000, element.duration || Infinity);
      if (Math.abs(element.currentTime - target) > DRIFT_S * Math.max(1, speed)) element.currentTime = target;
      if (element.playbackRate !== speed) element.playbackRate = speed;
      if (playing && element.paused && target < (element.duration || Infinity)) void element.play().catch(() => undefined);
      if (!playing && !element.paused) element.pause();
    };
    // A timer, not animation frames: those stop in a hidden tab while the videos play on and drift apart.
    const timer = window.setInterval(tick, SYNC_MS);
    tick();
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, [camera, segments, clock]);

  return (
    <section className="panel flex min-h-0 flex-col overflow-hidden">
      <div className="flex items-center justify-between gap-3 border-b border-line-soft px-4 py-2.5">
        <span className="truncate text-[13.5px] font-semibold">{camera ? camera.name : "Pick a camera"}</span>
        {camera ? <span className="shrink-0 font-mono text-xs text-bark-400">{camera.code}</span> : null}
      </div>
      <div className="relative aspect-video bg-stripes">
        <video ref={video} muted playsInline className={`absolute inset-0 h-full w-full bg-ink object-contain ${showing === "video" ? "" : "invisible"}`} />
        {showing !== "video" ? (
          <div className="absolute inset-0 grid place-items-center px-4 text-center font-mono text-xs text-husk-500">
            {!camera ? "No camera" : showing === "loading" ? "Loading…" : "No recording at this time"}
          </div>
        ) : null}
      </div>
    </section>
  );
}

type LaneData = { label: string; list: Span[]; incidents: Incident[] };

// Marks under the time bar, as many as fit without crowding.
const TICKS = 6;

/** One time bar for both cameras: the lanes share the seek line, so a mark in either lane sits under the moment the videos show. */
function Timeline({ lanes, from, length, at, onSeek, onPick }: { lanes: LaneData[]; from: number; length: number; at: number; onSeek: (at: number) => void; onPick: (at: number) => void }) {
  const track = useRef<HTMLDivElement>(null);
  const dragging = useRef(false);
  const place = (value: number) => `${Math.min(100, Math.max(0, ((value - from) / length) * 100))}%`;
  const timeAt = (clientX: number) => {
    const box = track.current?.getBoundingClientRect();
    if (!box || !box.width) return from;
    return from + Math.min(1, Math.max(0, (clientX - box.left) / box.width)) * length;
  };
  return (
    <div className="grid grid-cols-[64px_minmax(0,1fr)] gap-x-2">
      <div className="flex flex-col gap-1.5 pt-3">
        {lanes.map((lane, index) => (
          <span key={index} className="flex h-6 items-center truncate text-[11px] font-semibold text-bark-500">{lane.label}</span>
        ))}
      </div>
      <div
        ref={track}
        role="slider"
        tabIndex={0}
        aria-label="Time"
        aria-valuemin={from}
        aria-valuemax={from + length}
        aria-valuenow={at}
        aria-valuetext={formatTime(new Date(at))}
        className="relative cursor-pointer touch-none select-none pt-3 outline-none focus-visible:ring-2 focus-visible:ring-gold-600"
        onPointerDown={(event) => {
          dragging.current = true;
          event.currentTarget.setPointerCapture(event.pointerId);
          onSeek(timeAt(event.clientX));
        }}
        onPointerMove={(event) => dragging.current && onSeek(timeAt(event.clientX))}
        onPointerUp={() => (dragging.current = false)}
        onPointerCancel={() => (dragging.current = false)}
        onKeyDown={(event) => {
          const step = event.shiftKey ? 10_000 : 1000;
          if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
            event.preventDefault();
            onSeek(Math.min(from + length, Math.max(from, at + (event.key === "ArrowLeft" ? -step : step))));
          }
        }}
      >
        <div className="flex flex-col gap-1.5">
          {lanes.map((lane, index) => (
            <div key={index} className="relative h-6 rounded-sm bg-well">
              {lane.list.map((span) => (
                <span key={span.name} className="absolute inset-y-0 bg-leaf-600/40" style={{ left: place(span.start), right: `calc(100% - ${place(span.end + TAIL_MS)})` }} />
              ))}
              {lane.incidents.map((incident) => {
                const moment = incidentMoment(incident);
                return (
                  <span key={incident.id}>
                    {/* A door incident also shades the seconds from the end of the wash to the door. */}
                    {moment !== incident.started_at ? (
                      <span className="absolute inset-y-0 bg-crimson-600/25" style={{ left: place(Date.parse(incident.started_at)), right: `calc(100% - ${place(Date.parse(moment))})` }} />
                    ) : null}
                    <button
                      type="button"
                      title={`${formatTime(moment)} ${eventLabel(incident.event_type)}`}
                      aria-label={`Go to ${eventLabel(incident.event_type)} at ${formatTime(moment)}`}
                      onPointerDown={(event) => event.stopPropagation()}
                      onClick={() => onPick(Date.parse(moment) - 5000)}
                      className="absolute -top-0.5 z-[1] h-7 w-[6px] -translate-x-1/2 rounded-sm bg-crimson-600 p-0 hover:bg-crimson-800"
                      style={{ left: place(Date.parse(moment)) }}
                    />
                  </span>
                );
              })}
            </div>
          ))}
        </div>
        {/* The seek line runs through every lane, from the handle at the top. */}
        <div className="pointer-events-none absolute bottom-0 top-0 z-[2] -translate-x-1/2" style={{ left: place(at) }}>
          <span className="absolute left-1/2 top-0 h-3 w-3 -translate-x-1/2 rounded-full bg-gold-600 shadow" />
          <span className="absolute bottom-0 left-1/2 top-2 w-[2px] -translate-x-1/2 bg-gold-600" />
        </div>
      </div>
      <span />
      <div className="relative mt-1 h-4 font-mono text-[11px] text-bark-400">
        {Array.from({ length: TICKS }, (_, index) => {
          const value = from + (length * index) / (TICKS - 1);
          const edge = index === 0 ? "translate-x-0" : index === TICKS - 1 ? "-translate-x-full" : "-translate-x-1/2";
          return (
            <span key={index} className={`absolute ${edge}`} style={{ left: place(value) }}>
              {formatTime(new Date(value))}
            </span>
          );
        })}
      </div>
    </div>
  );
}

export default function ReplayPage() {
  const [cameras, setCameras] = useState<Camera[]>([]);
  const [pair, setPair] = useState<[string, string]>(["", ""]);
  const [from, setFrom] = useState(() => Date.now() - 300_000);
  const [length, setLength] = useState("300");
  const [speed, setSpeed] = useState("1");
  const [playing, setPlaying] = useState(false);
  const [at, setAt] = useState(from);
  const [segments, setSegments] = useState<[Span[], Span[]]>([[], []]);
  const [incidents, setIncidents] = useState<[Incident[], Incident[]]>([[], []]);
  const [error, setError] = useState("");
  const clock = useRef<Clock>({ at: from, playing: false, speed: 1 });
  const windowMs = Number(length) * 1000;
  const to = from + windowMs;

  // Opened from an incident: ?a=<camera>&at=<time>. Otherwise the last pair this browser compared.
  useEffect(() => {
    api<Camera[]>("/api/cameras")
      .then((list) => {
        setCameras(list);
        const query = new URLSearchParams(window.location.search);
        let saved: string[] = [];
        try {
          saved = JSON.parse(localStorage.getItem(PAIR_KEY) || "[]");
        } catch {
          /* storage unavailable */
        }
        const known = (id: string | null | undefined) => (id && list.some((camera) => camera.id === id) ? id : "");
        const first = known(query.get("a")) || known(saved[0]) || list[0]?.id || "";
        const second = known(query.get("b")) || (saved.includes(first) ? known(saved.find((id) => id !== first)) : "") || list.find((camera) => camera.id !== first)?.id || "";
        setPair([first, second]);
        const start = Date.parse(query.get("at") || "");
        if (!Number.isNaN(start)) {
          const opened = start - 60_000;
          setFrom(opened);
          seek(start - 5000);
        }
      })
      .catch((err) => setError(err.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!pair[0] && !pair[1]) return;
    try {
      localStorage.setItem(PAIR_KEY, JSON.stringify(pair));
    } catch {
      /* storage unavailable */
    }
  }, [pair]);

  // Recordings and incidents of both cameras in the window, refreshed while the window reaches into the last minutes.
  useEffect(() => {
    let alive = true;
    const load = () => {
      const range = new URLSearchParams({ start: new Date(from - 60_000).toISOString(), end: new Date(to).toISOString() });
      const days = Array.from(new Set([factoryDate(from), factoryDate(to)]));
      pair.forEach((id, index) => {
        if (!id) return;
        api<Segment[]>(`/api/cameras/${id}/recordings?${range.toString()}`)
          .then((list) => alive && setSegments((old) => (index === 0 ? [spans(list), old[1]] : [old[0], spans(list)])))
          .catch((err) => alive && setError(err.message));
        Promise.all(days.map((day) => api<{ items: Incident[] }>(`/api/incidents?camera_id=${id}&on_date=${day}&limit=200`)))
          .then((pages) => {
            const found = pages.flatMap((page) => page.items).filter((item) => Date.parse(incidentMoment(item)) >= from && Date.parse(incidentMoment(item)) <= to);
            if (alive) setIncidents((old) => (index === 0 ? [found, old[1]] : [old[0], found]));
          })
          .catch(() => undefined);
      });
    };
    setSegments([[], []]);
    setIncidents([[], []]);
    load();
    const timer = to > Date.now() - 120_000 ? window.setInterval(load, 20_000) : undefined;
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, [pair, from, to]);

  // One clock for both videos: each pane follows it, so the two cameras always show the same moment.
  useEffect(() => {
    clock.current.speed = Number(speed);
  }, [speed]);
  useEffect(() => {
    clock.current.playing = playing;
    if (!playing) return;
    let last = performance.now();
    let shown = 0;
    const timer = window.setInterval(() => {
      const now = performance.now();
      const next = clock.current.at + (now - last) * clock.current.speed;
      last = now;
      if (next >= to || next >= Date.now()) {
        clock.current.at = Math.min(to, Date.now());
        setAt(clock.current.at);
        setPlaying(false);
        return;
      }
      clock.current.at = next;
      if (now - shown > 200) {
        shown = now;
        setAt(next);
      }
    }, SYNC_MS);
    return () => window.clearInterval(timer);
  }, [playing, to]);

  function seek(target: number) {
    clock.current.at = target;
    setAt(target);
  }

  function seekInWindow(target: number) {
    if (target < from || target > to) setFrom(target - windowMs / 5);
    seek(target);
  }

  function shift(direction: number) {
    const next = from + direction * windowMs;
    setFrom(next);
    seek(next);
  }

  const chosen = pair.map((id) => cameras.find((camera) => camera.id === id)) as [Camera | undefined, Camera | undefined];
  const listed = useMemo(
    () => [...incidents[0].map((item) => ({ item, side: 0 })), ...incidents[1].map((item) => ({ item, side: 1 }))].sort((a, b) => Date.parse(incidentMoment(a.item)) - Date.parse(incidentMoment(b.item))),
    [incidents],
  );
  const select = "min-w-0 py-2 text-[13px] md:h-10 md:max-w-[240px] md:py-0";

  return (
    <Shell title="Replay" dense subtitle="Two cameras side by side on one clock, as the AI saw them.">
      {error ? <ErrorText>{error}</ErrorText> : null}
      <div className="flex flex-wrap items-center gap-2.5">
        {[0, 1].map((side) => (
          <select key={side} aria-label={`Camera ${side + 1}`} className={select} value={pair[side]} onChange={(event) => setPair((old) => (side === 0 ? [event.target.value, old[1]] : [old[0], event.target.value]))}>
            <option value="">No camera</option>
            {cameras.map((camera) => (
              <option key={camera.id} value={camera.id}>{camera.name}</option>
            ))}
          </select>
        ))}
        <input
          type="datetime-local"
          step={1}
          aria-label="Window start, factory time"
          className={`${select} md:w-auto`}
          value={toInput(from)}
          onChange={(event) => {
            const value = fromInput(event.target.value);
            if (value !== null) {
              setFrom(value);
              seek(value);
            }
          }}
        />
        <Segmented label="Window" options={WINDOWS} value={length} onChange={setLength} />
      </div>

      <div className="mt-3 grid gap-3 md:grid-cols-2">
        <Pane camera={chosen[0]} segments={segments[0]} clock={clock} />
        <Pane camera={chosen[1]} segments={segments[1]} clock={clock} />
      </div>

      {/* Kept in view under the videos, so play and the time bar are always at hand. */}
      <div className="panel sticky bottom-[calc(64px+env(safe-area-inset-bottom))] z-10 mt-3 flex flex-col gap-2.5 p-3 shadow-lg md:bottom-0">
        <div className="flex flex-wrap items-center gap-2.5">
          <PrimaryButton className="w-[92px] py-2" onClick={() => setPlaying((old) => !old)}>{playing ? "Pause" : "Play"}</PrimaryButton>
          <GhostButton className="px-3 py-2" onClick={() => seek(Math.max(from, clock.current.at - 10_000))} aria-label="Back 10 seconds">−10 s</GhostButton>
          <GhostButton className="px-3 py-2" onClick={() => seek(Math.min(to, clock.current.at + 10_000))} aria-label="Forward 10 seconds">+10 s</GhostButton>
          <Segmented label="Speed" options={SPEEDS} value={speed} onChange={setSpeed} />
          <span className="font-mono text-[15px] font-semibold tabular-nums">{formatTime(new Date(at))}</span>
          <span className="text-xs text-bark-400">{formatDay(new Date(at))}</span>
          <span className="flex-1" />
          <GhostButton className="px-3 py-2" onClick={() => shift(-1)}>← Earlier</GhostButton>
          <GhostButton className="px-3 py-2" onClick={() => shift(1)} disabled={to >= Date.now()}>Later →</GhostButton>
        </div>
        <Timeline
          lanes={[0, 1].map((side) => ({ label: chosen[side]?.code || "—", list: segments[side], incidents: incidents[side] }))}
          from={from}
          length={windowMs}
          at={Math.min(to, Math.max(from, at))}
          onSeek={seek}
          onPick={seekInWindow}
        />
        <p className="text-[11px] text-bark-400">Drag the gold line to seek · Green: recorded · Red: incident, click to jump 5 s before it</p>
        {listed.length ? (
          <ul className="flex max-h-24 flex-wrap gap-1.5 overflow-auto">
            {listed.map(({ item, side }) => (
              <li key={item.id}>
                <button type="button" onClick={() => seekInWindow(Date.parse(incidentMoment(item)) - 5000)} className="rounded-full border border-line-strong bg-surface px-2.5 py-1 text-xs font-medium text-bark-800 hover:bg-paper">
                  {formatTime(incidentMoment(item))} · {chosen[side]?.code} · {eventLabel(item.event_type)}
                </button>
              </li>
            ))}
          </ul>
        ) : null}
      </div>
    </Shell>
  );
}
