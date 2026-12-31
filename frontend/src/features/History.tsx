import { MercuryProgress } from "@/components/ui/mercury-upload";
import { Check } from "@/components/check";
import GlassFolder from "@/components/ui/glass-folder";
import { useCallback, useEffect, useState } from "react";
import { BASE } from "@/api/client";
import { send, type S } from "./shared";

type Entry = S["Entry"];

export function History() {
  const [entries, setEntries] = useState<Entry[]>();
  const [query, setQuery] = useState("");
  const [kind, setKind] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [only, setOnly] = useState(false);
  const [folder, setFolder] = useState("");
  const [open, setOpen] = useState<string>();
  const [message, setMessage] = useState("");
  const fail = (e: Error) => setMessage(e.message);
  const load = useCallback(() => { send<Entry[]>("/history", "GET").then(setEntries, fail); }, []);
  useEffect(load, [load]);
  if (!entries) return message ? <p role="alert">{message}</p> : <MercuryProgress label="Loading history" />;

  const day = (e: Entry) => (e.created ? new Date(e.created).toLocaleDateString("sv") : "");
  const shown = entries.filter((e) => (!folder || e.folder === folder) && (!kind || e.kind === kind) && (!only || e.favorite) && (!from || day(e) >= from) && (!to || day(e) <= to)
    && `${e.title} ${e.folder} ${(e.payload.garments as { category: string }[] | undefined)?.map((g) => g.category).join(" ") ?? ""}`.toLowerCase().includes(query.toLowerCase()));
  const mark = (e: Entry, patch: { favorite?: boolean; folder?: string }) => send("/favorites", "PUT", { key: e.key, favorite: e.favorite, folder: e.folder, ...patch }).then(load, fail);
  const act = (question: string, path: string) => {
    // the page asks in place, so nothing is removed by a single click
    if (message !== question) return setMessage(question);
    send<S["Removed"] | undefined>(path, "DELETE").then((r) => { setMessage(r?.failed.length ? r.failed.join("; ") : "Deleted."); load(); }, fail);
  };

  return (
    <section>
      <h1>History</h1>
      <div className="folders">{[...new Set(entries.map((e) => e.folder).filter(Boolean))].map((f) => <GlassFolder key={f} label={f!} open={folder === f} onOpenChange={(o) => setFolder(o ? f! : "")} files={entries.filter((e) => e.folder === f).map((e) => ({ name: e.title }))} />)}</div>
      <p><input aria-label="Search" placeholder="Search" value={query} onChange={(e) => setQuery(e.target.value)} />{" "}
        <select aria-label="Type" value={kind} onChange={(e) => setKind(e.target.value)}><option value="">everything</option>{[...new Set(entries.map((e) => e.kind))].map((k) => <option key={k}>{k}</option>)}</select>{" "}
        <label>from <input type="date" value={from} onChange={(e) => setFrom(e.target.value)} /></label>{" "}<label>to <input type="date" value={to} onChange={(e) => setTo(e.target.value)} /></label>{" "}
        <Check checked={only} onChange={(v) => setOnly(v)}>favorites only</Check></p>
      {message && <p role="alert">{message}</p>}
      {!shown.length && <p className="muted">{entries.length ? "Nothing matches these filters." : "No history yet. Analyse a photo or save an outfit."}</p>}
      <ul style={{ listStyle: "none", padding: 0 }}>{shown.map((e) => {
        const p = e.payload as { image_id?: string; item_ids?: string[]; garments?: { id: string; category: string; confidence: number; box?: number[] | null; attributes?: { name: string }[] }[]; result?: S["Comparison"] };
        const [type, id] = e.key.split(":");
        return <li key={e.key} className="panel" style={{ marginBottom: 12 }}>
          <button className="link" aria-pressed={e.favorite} aria-label={e.favorite ? "Remove favorite" : "Add favorite"} onClick={() => void mark(e, { favorite: !e.favorite })}>{e.favorite ? "★" : "☆"}</button>{" "}
          <button className="link" aria-expanded={open === e.key} onClick={() => setOpen(open === e.key ? undefined : e.key)}>{e.title}</button>{" "}
          <span className="muted">{e.kind}, {e.created && new Date(e.created).toLocaleString("en-GB")}</span>{" "}
          <input aria-label="Folder" placeholder="folder" defaultValue={e.folder} maxLength={40} size={10} onBlur={(ev) => ev.target.value !== e.folder && void mark(e, { folder: ev.target.value })} />
          {e.missing.length > 0 && <div className="muted">No longer available: {e.missing.join(", ")}</div>}
          {open === e.key && <div>
            {e.models && <p className="muted">Models used then: {e.models}</p>}
            {p.image_id && !e.missing.includes("photo") && <svg viewBox={`0 0 ${e.payload.width} ${e.payload.height}`} style={{ width: "100%", maxWidth: 360 }} role="img" aria-label="Analysed photo with boxes">
              <image href={`${BASE}/api/v1/images/${p.image_id}/file`} width={e.payload.width as number} height={e.payload.height as number} />
              {p.garments?.map((g) => g.box && <rect key={g.id} x={g.box[0] * (e.payload.width as number)} y={g.box[1] * (e.payload.height as number)} width={g.box[2] * (e.payload.width as number)} height={g.box[3] * (e.payload.height as number)} fill="none" stroke="var(--accent)" strokeWidth={(e.payload.width as number) / 250} />)}
            </svg>}
            <ul>{p.garments?.map((g) => <li key={g.id}>{g.category} {Math.round(g.confidence * 100)}% <span className="muted">{g.attributes?.map((a) => a.name).join(", ")}</span></li>)}</ul>
            <p>{p.item_ids?.map((i) => <img key={i} src={`${BASE}/api/v1/wardrobe/${i}/image`} alt="Wardrobe item" style={{ width: 72, height: 72, objectFit: "contain" }} onError={(ev) => (ev.currentTarget.alt = "deleted item")} />)}</p>
            {p.result && <p>Before {p.result.before.passed} of {p.result.before.total} checks, after {p.result.after.passed} of {p.result.after.total}.</p>}
            {type === "history" && <button className="link" onClick={() => act("Press delete again to remove this history record.", `/history/${id}`)}>Delete record</button>}
            {type === "wardrobe" && <button className="link" onClick={() => act("Press delete again to remove this wardrobe item and its picture.", `/wardrobe/${id}`)}>Delete item</button>}
            {type === "outfit" && <button className="link" onClick={() => act("Press delete again to remove this saved outfit.", `/outfits/${id}`)}>Delete outfit</button>}
            {p.image_id && <>{" · "}<button className="link" onClick={() => act("Press delete again to remove the analysis, its overlays and its history.", `/analyses/${p.image_id}`)}>Delete analysis</button>
              {" · "}<button className="link" onClick={() => act("Press delete again to remove the stored photo, its analysis and its history.", `/images/${p.image_id}`)}>Delete photo</button></>}
          </div>}
        </li>;
      })}</ul>
    </section>
  );
}
