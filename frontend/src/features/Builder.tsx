import { Check } from "@/components/check";
import { useCallback, useEffect, useState } from "react";
import { LiquidMetalButton } from "@/components/ui/liquid-metal-button";
import { label, OCCASIONS, ReportView, SEASONS, send, Thumb, type Item, type S } from "./shared";

type Outfit = S["Outfit"];
const EMPTY = { id: "", name: "New outfit", item_ids: [], status: "draft", override: false, context: { occasion: "casual day", season: "spring", temperature: null } } as unknown as Outfit;

export function Builder() {
  const [items, setItems] = useState<Item[]>([]);
  const [outfits, setOutfits] = useState<Outfit[]>([]);
  const [draft, setDraft] = useState<Outfit>(EMPTY);
  const [report, setReport] = useState<S["Report"]>();
  const [ideas, setIdeas] = useState<S["Suggestion"][]>();
  const [pair, setPair] = useState({ before: "", after: "" });
  const [diff, setDiff] = useState<S["Comparison"]>();
  const [message, setMessage] = useState("");
  const fail = (e: Error) => setMessage(e.message);
  const load = useCallback(() => { send<Outfit[]>("/outfits", "GET").then(setOutfits, fail); }, []);
  useEffect(() => { load(); send<Item[]>("/wardrobe", "GET").then(setItems, fail); }, [load]);

  const byId = (id: string) => items.find((i) => i.id === id);
  const picked = draft.item_ids.map(byId).filter(Boolean) as Item[];
  const change = (patch: Partial<Outfit>) => { setDraft({ ...draft, ...patch }); setReport(undefined); setMessage(""); };
  const context = (patch: object) => change({ context: { ...draft.context!, ...patch } });
  const save = (status: "draft" | "complete") => send<Outfit>("/outfits", "POST", { ...draft, status }).then((o) => { setDraft(o); setMessage(`Saved as ${status}.`); load(); }, fail);
  const suggest = () => send<S["Suggestion"][]>("/recommendations", "POST", draft.context).then(setIdeas, fail);
  const vote = (ids: string[], action: string) => send("/feedback", "POST", { item_ids: ids, action }).then(suggest, fail);
  const strip = (ids: string[]) => <span style={{ display: "inline-flex", gap: 6, flexWrap: "wrap" }}>{ids.map((id) => { const i = byId(id); return i && <Thumb key={id} item={i} />; })}</span>;
  const chooser = (side: "before" | "after") => <label>{side} <select value={pair[side]} onChange={(e) => { setPair({ ...pair, [side]: e.target.value }); setDiff(undefined); }}><option value="">choose</option>{outfits.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}</select></label>;

  return (
    <div style={{ display: "grid", gap: "2rem" }}>
      <section>
        <h1>Outfit builder</h1>
        {!items.length && <p className="muted">Add items on the Wardrobe page first.</p>}
        <p>Saved: {outfits.map((o) => <button key={o.id} className="chip" onClick={() => { setDraft(o); setReport(undefined); }}>{o.name} ({o.status})</button>)}<button className="link" onClick={() => change(EMPTY)}>New</button></p>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>{items.map((i) => <button key={i.id} className="thumb" aria-pressed={draft.item_ids.includes(i.id)} aria-current={draft.item_ids.includes(i.id)} onClick={() => change({ item_ids: draft.item_ids.includes(i.id) ? draft.item_ids.filter((x) => x !== i.id) : [...draft.item_ids, i.id] })}><Thumb item={i} /></button>)}</div>
      </section>

      <section className="panel">
        <label>Name<input className="field" value={draft.name} onChange={(e) => change({ name: e.target.value })} /></label>
        <ul>{picked.map((i) => <li key={i.id}>{label(i)} {i.colors!.map((c) => <span key={c} title={c} style={{ display: "inline-block", width: 16, height: 16, background: c, marginRight: 2 }} />)}</li>)}</ul>
        <p><select aria-label="Occasion" value={draft.context!.occasion} onChange={(e) => context({ occasion: e.target.value })}>{OCCASIONS.map((o) => <option key={o}>{o}</option>)}</select>{" "}
          <select aria-label="Season" value={draft.context!.season} onChange={(e) => context({ season: e.target.value })}>{SEASONS.map((o) => <option key={o}>{o}</option>)}</select>{" "}
          <Check checked={draft.override} onChange={(v) => change({ override: v })}>allow anyway if pieces conflict</Check></p>
        <p><LiquidMetalButton disabled={!picked.length} onClick={() => send<S["Report"]>("/outfits/assess", "POST", draft).then(setReport, fail)}>Assess</LiquidMetalButton>{" "}
          <button className="link" disabled={!picked.length} onClick={() => void save("draft")}>Save draft</button>{" · "}
          <button className="link" disabled={!picked.length} onClick={() => void save("complete")}>Save completed</button>
          {draft.id && <>{" · "}<button className="link" onClick={() => send(`/outfits/${draft.id}`, "DELETE").then(() => { change(EMPTY); load(); }, fail)}>Delete outfit</button></>}</p>
        {message && <p role="status">{message}</p>}
        {report && <ReportView report={report} />}
      </section>

      <section className="panel">
        <h2>Suggestions for {draft.context!.occasion}, {draft.context!.season}</h2>
        <p><button className="link" onClick={() => void suggest()}>Suggest outfits</button>{" · "}<button className="link" onClick={() => send("/feedback", "DELETE").then(() => { setIdeas(undefined); setMessage("Feedback reset."); }, fail)}>Reset my feedback</button></p>
        {ideas && !ideas.length && <p className="muted">Nothing to suggest. Add a dress or jumpsuit, or a top and a bottom.</p>}
        {ideas?.map((s) => <div key={s.item_ids.join()} style={{ marginBottom: 16 }}>
          {s.exploration && <strong>Something different </strong>}{strip(s.item_ids)}
          <div className="muted">{s.reasons.join("; ")}</div>
          {(["like", "dislike", "skip"] as const).map((a) => <button key={a} className="chip" onClick={() => void vote(s.item_ids, a)}>{a}</button>)}
          <button className="chip" onClick={() => send("/outfits", "POST", { ...EMPTY, name: "Suggested outfit", item_ids: s.item_ids, context: draft.context }).then(() => { load(); void vote(s.item_ids, "save"); }, fail)}>save</button>
        </div>)}
      </section>

      <section className="panel">
        <h2>Before and after</h2>
        <p className="muted">Compares two saved outfits under the first one’s occasion and season. No images are generated.</p>
        <p>{chooser("before")} {chooser("after")} <button className="link" disabled={!pair.before || !pair.after} onClick={() => send<S["Comparison"]>("/outfits/compare", "POST", pair).then(setDiff, fail)}>Compare</button></p>
        {diff && <>
          <p>Removed: {strip(diff.removed) }{!diff.removed.length && "nothing"} Added: {strip(diff.added)}{!diff.added.length && "nothing"}</p>
          <div className="split">{(["before", "after"] as const).map((side) => { const o = outfits.find((x) => x.id === pair[side]); return <div key={side}>
            <h2>{side}: {o?.name}</h2>{o && strip(o.item_ids)}
            <ul>{o?.item_ids.map((id) => { const i = byId(id); return i && <li key={id}>{label(i)} {i.colors!.slice(0, 1).map((c) => <span key={c} style={{ display: "inline-block", width: 16, height: 16, background: c }} />)}</li>; })}</ul>
            <ReportView report={diff[side]} /></div>; })}</div>
        </>}
      </section>
    </div>
  );
}
