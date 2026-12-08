"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { useApp } from "@/components/providers";
import Shell from "@/components/shell";
import { Badge, Checkbox, DangerButton, Drawer, ErrorText, GhostButton, PrimaryButton, Segmented, Snapshot } from "@/components/ui";
import { api, Camera, GateEvent, getUser, Vehicle } from "@/lib/api";
import { formatDay, formatPlate, formatTime, gateView } from "@/lib/labels";

type Tab = "visits" | "vehicles";
type Page = { items: GateEvent[]; total: number };

const PAGE = 50;
const RESULTS = [
  { value: "", label: "All" },
  { value: "MATCHED", label: "Registered" },
  { value: "NOT_ALLOWED", label: "Not allowed" },
  { value: "REVIEW", label: "Unclear" },
];

const failed = (err: unknown, fallback: string) => (err instanceof Error ? err.message : fallback);

export default function GatePage() {
  const [tab, setTab] = useState<Tab>("visits");
  return (
    <Shell title="Gate" dense>
      <div className="flex">
        <Segmented<Tab> label="Section" options={[{ value: "visits", label: "Visits" }, { value: "vehicles", label: "Registered vehicles" }]} value={tab} onChange={setTab} />
      </div>
      {tab === "visits" ? <Visits /> : <Vehicles />}
    </Shell>
  );
}

// Lets a vehicle in or turns it away, with the plate put right first when the camera got it wrong.
function Decision({ event, onDone }: { event: GateEvent; onDone: () => void }) {
  const { toast } = useApp();
  const before = event.plate ? formatPlate(event.plate) : event.plate_read;
  const [plate, setPlate] = useState(before);
  const [touched, setTouched] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  // The camera can settle the plate while the guard looks at it. What they have typed is kept.
  useEffect(() => {
    if (!touched) setPlate(before);
  }, [before, touched]);

  async function decide(decision: "APPROVED" | "REJECTED") {
    setBusy(true);
    setError("");
    try {
      const done = await api<GateEvent>(`/api/gate-events/${event.id}/decide`, { method: "POST", body: JSON.stringify({ decision, plate: touched && plate.trim() ? plate : null }) });
      const number = done.plate ? formatPlate(done.plate) : "Vehicle";
      const list = done.result === "MATCHED" ? " · registered" : done.plate ? " · not on the valid list" : "";
      toast(`${number} ${decision === "APPROVED" ? "approved" : "rejected"}${list}`);
      onDone();
    } catch (err) {
      setError(failed(err, "Could not save the decision"));
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col gap-2.5">
      <label className="flex flex-col gap-1.5 text-[12.5px] font-semibold text-graphite-600">
        Plate number
        <input value={plate} onChange={(e) => { setPlate(e.target.value); setTouched(true); }} placeholder="51C-123.45" autoComplete="off" spellCheck={false} className="font-mono text-lg font-semibold uppercase tracking-wide placeholder:font-normal" />
      </label>
      {error ? <ErrorText>{error}</ErrorText> : null}
      <div className="grid grid-cols-2 gap-2.5">
        <PrimaryButton type="button" disabled={busy} onClick={() => decide("APPROVED")}>Approve</PrimaryButton>
        <DangerButton type="button" disabled={busy} onClick={() => decide("REJECTED")}>Reject</DangerButton>
      </div>
    </div>
  );
}

function Pictures({ event, className = "" }: { event: GateEvent; className?: string }) {
  if (!event.has_plate) return <div className={`grid place-items-center bg-stripes font-mono text-[11.5px] text-fog-500 ${className}`}>no picture</div>;
  return <Snapshot path={`/api/gate-events/${event.id}/image?kind=plate`} alt="Plate as the camera saw it" placeholder="loading plate" className={`!object-contain ${className}`} />;
}

function Visits() {
  const [pending, setPending] = useState<Page>({ items: [], total: 0 });
  const [page, setPage] = useState<Page>({ items: [], total: 0 });
  const [cameras, setCameras] = useState<Camera[]>([]);
  const [filters, setFilters] = useState({ result: "", camera_id: "", on_date: "" });
  const [offset, setOffset] = useState(0);
  const [openId, setOpenId] = useState("");
  const [error, setError] = useState("");
  const [canDecide, setCanDecide] = useState(false);

  useEffect(() => {
    setCanDecide(["ADMIN", "SAFETY_MANAGER"].includes(getUser()?.role || ""));
    api<Camera[]>("/api/cameras").then(setCameras).catch(() => undefined);
  }, []);

  const load = useCallback(() => {
    const params = new URLSearchParams({ limit: String(PAGE), offset: String(offset) });
    Object.entries(filters).forEach(([key, value]) => value && params.set(key, value));
    return Promise.all([api<Page>("/api/gate-events?pending=true&limit=12"), api<Page>(`/api/gate-events?${params}`)]);
  }, [filters, offset]);

  const refresh = useCallback(() => {
    load()
      .then(([waiting, visits]) => {
        setPending(waiting);
        setPage(visits);
        setError("");
      })
      .catch((err) => setError(err.message));
  }, [load]);

  useEffect(() => {
    let alive = true;
    // An answer for filters changed since it was asked for is dropped.
    const tick = () =>
      load()
        .then(([waiting, visits]) => {
          if (!alive) return;
          setPending(waiting);
          setPage(visits);
          setError("");
        })
        .catch((err) => alive && setError(err.message));
    tick();
    const timer = setInterval(tick, 3000);
    return () => {
      alive = false;
      clearInterval(timer);
    };
  }, [load]);

  const filter = (key: keyof typeof filters, value: string) => {
    setFilters({ ...filters, [key]: value });
    setOffset(0);
  };
  const open = page.items.find((item) => item.id === openId);
  const control = "w-auto min-w-0 py-2 text-[13px]";

  return (
    <>
      {error ? <ErrorText>{error}</ErrorText> : null}
      <section className="flex flex-col gap-3">
        <h2 className="flex items-center gap-2 text-[15px] font-semibold">
          Waiting for a decision
          {pending.total ? <span className="rounded-full bg-brand-500 px-2 py-0.5 text-[11px] font-bold text-ink">{pending.total}</span> : null}
        </h2>
        {pending.items.length === 0 ? <p className="panel px-4 py-4 text-sm text-graphite-500">No vehicle is waiting. A plate the camera cannot read, or one character off a registered plate, shows up here.</p> : null}
        <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-3">
          {pending.items.map((item) => (
            <article key={item.id} className="panel flex flex-col gap-3 p-4">
              <Pictures event={item} className="h-40 w-full rounded-lg bg-ink" />
              <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1 text-[13px] text-graphite-500">
                <span className="font-mono text-brand-700">{formatTime(item.seen_at)}</span>
                <span>{item.camera_name}</span>
                <span className="basis-full text-graphite-800">
                  {item.reason === "NEAR_MATCH" ? "One character off a registered plate. Check each character." : item.plate_read ? <>The camera only made out <span className="font-mono font-semibold">{item.plate_read}</span>.</> : "The camera could not read the plate."}
                </span>
              </div>
              {canDecide ? <Decision event={item} onDone={refresh} /> : null}
            </article>
          ))}
        </div>
        {pending.total > pending.items.length ? <p className="text-[13px] text-graphite-500">Showing the latest {pending.items.length} of {pending.total}.</p> : null}
      </section>

      <section className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <h2 className="mr-auto text-[15px] font-semibold">Vehicles seen</h2>
          <Segmented label="Result" options={RESULTS} value={filters.result} onChange={(value) => filter("result", value)} />
          {cameras.length ? (
            <select aria-label="Camera" className={control} value={filters.camera_id} onChange={(e) => filter("camera_id", e.target.value)}>
              <option value="">All cameras</option>
              {cameras.map((camera) => <option key={camera.id} value={camera.id}>{camera.name}</option>)}
            </select>
          ) : null}
          <input aria-label="Date" type="date" className={control} value={filters.on_date} onChange={(e) => filter("on_date", e.target.value)} />
        </div>
        <div className="panel overflow-hidden">
          {page.items.length === 0 ? <p className="px-4 py-6 text-sm text-graphite-500">No vehicles match these filters.</p> : null}
          {/* Phone: one row per vehicle. */}
          <div className="divide-y divide-line-soft md:hidden">
            {page.items.map((item) => (
              <button key={item.id} onClick={() => setOpenId(item.id)} className="flex w-full items-center gap-3 rounded-none bg-transparent px-4 py-3 text-left font-normal text-graphite-800 hover:bg-subtle">
                <span className="flex min-w-0 flex-1 flex-col gap-1">
                  <span className="font-mono text-[15px] font-semibold">{item.plate ? formatPlate(item.plate) : "Unclear"}</span>
                  <span className="truncate text-[12.5px] text-graphite-500">{formatTime(item.seen_at)} · {formatDay(item.seen_at)}{item.company ? ` · ${item.company}` : ""}</span>
                </span>
                <Badge value={gateView(item).label} tone={gateView(item).tone} />
              </button>
            ))}
          </div>
          {page.items.length ? (
            <div className="hidden overflow-auto md:block">
              <table className="min-w-[820px] whitespace-nowrap">
                <thead><tr><th>Time</th><th>Plate</th><th>Company</th><th>Camera</th><th>Result</th><th>Decided by</th></tr></thead>
                <tbody>
                  {page.items.map((item) => (
                    <tr key={item.id} onClick={() => setOpenId(item.id)} className="cursor-pointer">
                      <td><span className="font-mono text-[12.5px] text-brand-700">{formatTime(item.seen_at)}</span> <span className="text-[11.5px] text-graphite-400">{formatDay(item.seen_at)}</span></td>
                      <td><button className="rounded-none bg-transparent p-0 font-mono text-sm font-semibold" onClick={(e) => { e.stopPropagation(); setOpenId(item.id); }}>{item.plate ? formatPlate(item.plate) : "Unclear"}</button></td>
                      <td className="text-[13.5px]">{item.company || "—"}</td>
                      <td className="text-[13.5px] text-graphite-600">{item.camera_name}</td>
                      <td><Badge value={gateView(item).label} tone={gateView(item).tone} /></td>
                      <td className="text-[13.5px] text-graphite-600">{item.decided_by || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
          {page.total > PAGE ? (
            <div className="flex items-center gap-3 border-t border-line-soft bg-subtle px-4 py-2 text-[13px] text-graphite-500">
              <span className="flex-1">{Math.min(offset + 1, page.total)}–{Math.min(offset + PAGE, page.total)} of {page.total}</span>
              <GhostButton disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))} className="py-1.5 text-[13px]">Newer</GhostButton>
              <GhostButton disabled={offset + PAGE >= page.total} onClick={() => setOffset(offset + PAGE)} className="py-1.5 text-[13px]">Older</GhostButton>
            </div>
          ) : null}
        </div>
      </section>
      {open ? <VisitDrawer event={open} canDecide={canDecide} onClose={() => setOpenId("")} onDone={refresh} /> : null}
    </>
  );
}

function VisitDrawer({ event, canDecide, onClose, onDone }: { event: GateEvent; canDecide: boolean; onClose: () => void; onDone: () => void }) {
  const { openIncident } = useApp();
  const view = gateView(event);
  const facts = [
    ["Seen", `${formatTime(event.seen_at)} · ${formatDay(event.seen_at)}`],
    ["Camera", event.camera_name || "—"],
    ["Company", event.company || "—"],
    ["Read by the camera", event.plate_read ? `${event.plate_read} · ${Math.round((event.confidence || 0) * 100)}%` : "Nothing"],
    ...(event.decision ? [["Decided by", `${event.decided_by || "—"} · ${formatTime(event.decided_at)}`]] : []),
    ...(event.comment ? [["Comment", event.comment]] : []),
  ];
  return (
    <Drawer title={event.plate ? formatPlate(event.plate) : "Plate not readable"} onClose={onClose}>
      <div><Badge value={view.label} tone={view.tone} /></div>
      <Pictures event={event} className="h-36 w-full shrink-0 rounded-lg bg-ink" />
      {event.has_snapshot ? <Snapshot path={`/api/gate-events/${event.id}/image?kind=snapshot`} alt="Vehicle at the gate" placeholder="loading picture" className="aspect-video w-full shrink-0 rounded-lg" /> : null}
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-2 text-[13.5px]">
        {facts.map(([label, value]) => (
          <div key={label} className="contents">
            <dt className="text-graphite-500">{label}</dt>
            <dd className="break-words font-medium">{value}</dd>
          </div>
        ))}
      </dl>
      {event.incident_id ? <button type="button" onClick={() => { onClose(); openIncident(event.incident_id as string); }} className="link self-start bg-transparent p-0 text-[13.5px]">Open the alert →</button> : null}
      {canDecide && !event.decision && event.result !== "MATCHED" ? <Decision event={event} onDone={() => { onDone(); onClose(); }} /> : null}
    </Drawer>
  );
}

type Draft = { id: string; plate: string; company: string; vehicle_type: string; valid_until: string; blocked: boolean; note: string };
const BLANK: Draft = { id: "", plate: "", company: "", vehicle_type: "truck", valid_until: "", blocked: false, note: "" };
const VEHICLE_TYPES = ["truck", "car", "van", "bus", "motorcycle"];

function listState(vehicle: Vehicle) {
  const today = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Ho_Chi_Minh" }).format(new Date());
  if (vehicle.blocked) return { label: "Blocked", tone: "red" };
  if (vehicle.valid_until && vehicle.valid_until < today) return { label: "Expired", tone: "red" };
  return { label: "Valid", tone: "green" };
}

function Vehicles() {
  const { toast } = useApp();
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [search, setSearch] = useState("");
  const [draft, setDraft] = useState<Draft | null>(null);
  const [error, setError] = useState("");
  const [formError, setFormError] = useState("");
  const [admin, setAdmin] = useState(false);

  const load = useCallback(() => {
    api<Vehicle[]>("/api/vehicles").then(setVehicles).catch((err) => setError(err.message));
  }, []);
  useEffect(() => {
    setAdmin(getUser()?.role === "ADMIN");
    load();
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [load]);

  function edit(vehicle: Vehicle | null) {
    setFormError("");
    setDraft(vehicle ? { ...vehicle, plate: formatPlate(vehicle.plate), valid_until: vehicle.valid_until || "" } : BLANK);
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!draft) return;
    const { id, plate, company, vehicle_type, valid_until, blocked, note } = draft;
    const body = JSON.stringify({ plate, company, vehicle_type, valid_until: valid_until || null, blocked, note });
    try {
      const saved = await api<Vehicle>(id ? `/api/vehicles/${id}` : "/api/vehicles", { method: id ? "PATCH" : "POST", body });
      toast(`Vehicle saved · ${formatPlate(saved.plate)}`);
      setDraft(null);
      load();
    } catch (err) {
      setFormError(failed(err, "Could not save the vehicle"));
    }
  }

  async function remove() {
    if (!draft || !window.confirm(`Remove ${draft.plate} from the list? Its past visits stay.`)) return;
    try {
      await api(`/api/vehicles/${draft.id}`, { method: "DELETE" });
      toast(`Vehicle removed · ${draft.plate}`);
      setDraft(null);
      load();
    } catch (err) {
      setFormError(failed(err, "Could not remove the vehicle"));
    }
  }

  const bare = (text: string) => text.replace(/[\s.\-]/g, "").toLowerCase();
  const shown = vehicles.filter((vehicle) => !search.trim() || bare(vehicle.plate).includes(bare(search)) || vehicle.company.toLowerCase().includes(search.trim().toLowerCase()));
  const label = "flex flex-col gap-1.5 text-[13px] font-semibold";

  return (
    <>
      {error ? <ErrorText>{error}</ErrorText> : null}
      <div className="flex flex-wrap items-center gap-2.5">
        <input aria-label="Search vehicles" placeholder="Search plate or company" value={search} onChange={(e) => setSearch(e.target.value)} className="w-auto min-w-0 flex-1 sm:max-w-[320px]" />
        {admin ? <PrimaryButton onClick={() => edit(null)} className="ml-auto">Add vehicle</PrimaryButton> : null}
      </div>
      <div className="panel overflow-hidden">
        {shown.length === 0 ? <p className="px-4 py-6 text-sm text-graphite-500">{vehicles.length ? "No vehicle matches." : "No vehicles on the list. Every vehicle at the gate will raise an alert."}</p> : null}
        <ul className="divide-y divide-line-soft md:hidden">
          {shown.map((vehicle) => (
            <li key={vehicle.id} className="flex items-center gap-3 px-4 py-3">
              <div className="min-w-0 flex-1">
                <div className="font-mono text-[15px] font-semibold">{formatPlate(vehicle.plate)}</div>
                <div className="truncate text-[12.5px] text-graphite-500">{vehicle.company || "—"} · {vehicle.valid_until ? `until ${vehicle.valid_until}` : "no end date"}</div>
              </div>
              <Badge value={listState(vehicle).label} tone={listState(vehicle).tone} />
              {admin ? <button type="button" onClick={() => edit(vehicle)} aria-label={`Edit ${formatPlate(vehicle.plate)}`} className="link bg-transparent px-1 text-xs">Edit</button> : null}
            </li>
          ))}
        </ul>
        {shown.length ? (
          <div className="hidden overflow-auto md:block">
            <table className="min-w-[760px]">
              <thead><tr><th>Plate</th><th>Company</th><th>Type</th><th>Valid until</th><th>Status</th><th>Note</th><th aria-label="Edit" /></tr></thead>
              <tbody>
                {shown.map((vehicle) => (
                  <tr key={vehicle.id}>
                    <td className="whitespace-nowrap font-mono text-sm font-semibold">{formatPlate(vehicle.plate)}</td>
                    <td className="text-[13.5px]">{vehicle.company || "—"}</td>
                    <td className="text-[13.5px] capitalize text-graphite-600">{vehicle.vehicle_type}</td>
                    <td className="whitespace-nowrap font-mono text-[12.5px] text-graphite-600">{vehicle.valid_until || "No end date"}</td>
                    <td><Badge value={listState(vehicle).label} tone={listState(vehicle).tone} /></td>
                    <td className="text-[13px] text-graphite-500">{vehicle.note}</td>
                    <td className="text-right">{admin ? <button type="button" onClick={() => edit(vehicle)} aria-label={`Edit ${formatPlate(vehicle.plate)}`} className="link bg-transparent px-2 py-1 text-xs">Edit</button> : null}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </div>
      {draft ? (
        <Drawer title={draft.id ? "Edit vehicle" : "Add vehicle"} onClose={() => setDraft(null)}>
          <form onSubmit={save} className="flex flex-col gap-4">
            {formError ? <ErrorText>{formError}</ErrorText> : null}
            <label className={label}>Plate number<input required value={draft.plate} onChange={(e) => setDraft({ ...draft, plate: e.target.value })} placeholder="51C-123.45" autoComplete="off" spellCheck={false} className="font-mono uppercase" /></label>
            <label className={label}>Company<input value={draft.company} maxLength={200} onChange={(e) => setDraft({ ...draft, company: e.target.value })} /></label>
            <label className={label}>Type
              <select value={draft.vehicle_type} onChange={(e) => setDraft({ ...draft, vehicle_type: e.target.value })}>
                {Array.from(new Set([...VEHICLE_TYPES, draft.vehicle_type])).map((type) => <option key={type} value={type}>{type.charAt(0).toUpperCase() + type.slice(1)}</option>)}
              </select>
            </label>
            <label className={label}>
              Valid until
              <input type="date" value={draft.valid_until} onChange={(e) => setDraft({ ...draft, valid_until: e.target.value })} />
              <span className="text-xs font-normal text-graphite-500">The last day it may enter. Leave empty for no end date.</span>
            </label>
            <label className={label}>Note<textarea rows={2} value={draft.note} onChange={(e) => setDraft({ ...draft, note: e.target.value })} /></label>
            <Checkbox checked={draft.blocked} onChange={(blocked) => setDraft({ ...draft, blocked })} label="Blocked" hint="Raises an alert at the gate, whatever the date." />
            <PrimaryButton type="submit">Save vehicle</PrimaryButton>
            {draft.id ? <button type="button" onClick={remove} className="py-1 text-sm font-semibold text-danger-600 hover:text-danger-700">Remove from the list</button> : null}
          </form>
        </Drawer>
      ) : null}
    </>
  );
}
