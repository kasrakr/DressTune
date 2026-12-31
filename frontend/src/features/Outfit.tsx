import { MercuryProgress } from "@/components/ui/mercury-upload";
import { Check } from "@/components/check";
import { useEffect, useState } from "react";
import { api, BASE } from "@/api/client";
import type { components } from "@/api/schema";
import { LiquidMetalButton } from "@/components/ui/liquid-metal-button";

type S = components["schemas"];
type Result = S["ImageResult"];
type Prefs = S["Preferences"];
type Chosen = { image_id: string; category: string; attributes: string[]; colors: string[]; height: number | null; edited: boolean };
const OCCASIONS = ["university", "workplace", "casual day", "formal event", "interview", "party"];
const CATEGORIES = ["shirt, blouse", "top, t-shirt, sweatshirt", "sweater", "cardigan", "jacket", "vest", "pants", "shorts", "skirt", "coat", "dress", "jumpsuit", "cape", "glasses", "hat", "headband, head covering, hair accessory", "tie", "glove", "watch", "belt", "leg warmer", "tights, stockings", "sock", "shoe", "bag, wallet", "scarf", "umbrella"];

export function Outfit() {
  const [results, setResults] = useState<Result[]>([]);
  const [prefs, setPrefs] = useState<Prefs>();
  const [report, setReport] = useState<S["Report"]>();
  const [error, setError] = useState("");
  const fail = (e: Error) => setError(e.message);

  useEffect(() => {
    api<Result[]>("/results").then(setResults, fail);
    Promise.all([api<Result[]>("/results"), api<Prefs>("/style/preferences")]).then(([found, p]) => {
      const known = new Set(found.flatMap((r) => r.garments.map((g) => g.id)));
      setPrefs({ ...p, outfit: Object.fromEntries(Object.entries(p.outfit ?? {}).filter(([id]) => known.has(id))) });
    }, fail);
  }, []);

  if (!prefs) return error ? <p role="alert">{error}</p> : <MercuryProgress label="Loading outfit" />;
  const context = prefs.context!;
  const chosen = (prefs.outfit ?? {}) as Record<string, Chosen>;
  // ticks and corrections are saved, so they survive leaving the page or restarting
  const setChosen = (next: (c: Record<string, Chosen>) => Record<string, Chosen>) =>
    setPrefs((p) => {
      const saved = { ...p!, outfit: next((p!.outfit ?? {}) as Record<string, Chosen>) };
      api("/style/preferences", { method: "PUT", body: JSON.stringify(saved) }).catch(fail);
      return saved;
    });
  const save = (next: Prefs) => { setPrefs(next); setReport(undefined); api("/style/preferences", { method: "PUT", body: JSON.stringify(next) }).catch(fail); };
  const change = (id: string, patch: Partial<Chosen>) => { setReport(undefined); setChosen((c) => ({ ...c, [id]: { ...c[id], ...patch } })); };

  async function toggle(r: Result, g: Result["garments"][number]) {
    setReport(undefined);
    if (chosen[g.id]) return setChosen(({ [g.id]: _, ...rest }) => rest);
    setChosen((c) => ({ ...c, [g.id]: { image_id: r.image_id, category: g.category, attributes: (g.attributes ?? []).map((a) => a.name), colors: [], height: g.box ? g.box[3] * r.height : null, edited: false } }));
    const colors = await api<S["Swatch"][]>(`/images/${r.image_id}/garments/${g.id}/colors`).catch((e) => { fail(e); return []; });
    // unticked while loading: leave it unticked
    setChosen((c) => (c[g.id] ? { ...c, [g.id]: { ...c[g.id], colors: colors.map((s) => s.hex) } } : c));
  }
  function remove(r: Result, id: string) {
    api(`/images/${r.image_id}/garments/${id}`, { method: "DELETE" }).then(() => {
      setChosen(({ [id]: _, ...rest }) => rest); setReport(undefined);
      setResults((all) => all.map((x) => ({ ...x, garments: x.garments.filter((g) => g.id !== id) })));
    }, fail);
  }
  function removePhoto(r: Result) {
    api(`/images/${r.image_id}`, { method: "DELETE" }).then(() => {
      setChosen((c) => Object.fromEntries(Object.entries(c).filter(([, i]) => i.image_id !== r.image_id)));
      setReport(undefined); setResults((all) => all.filter((x) => x.image_id !== r.image_id));
    }, fail);
  }
  const assess = () => { setError(""); api<S["Report"]>("/style/assess", { method: "POST", body: JSON.stringify({ items: Object.values(chosen), context }) }).then(setReport, fail); };
  const avoid = prefs.avoid?.[context.occasion!];

  return (
    <div style={{ display: "grid", gap: "2rem" }}>
      <section>
        <h1>Outfit</h1>
        <p className="muted">Tick the pieces that make up one outfit. Correct anything the model got wrong. Analyse photos on the Photos page first.</p>
        <div className="looks">{results.map((r) => <div key={r.image_id} className="card"><div>
          <img src={`${BASE}/api/v1/images/${r.image_id}/thumbnail`} loading="lazy" alt="Analysed photo" />
          <button className="link" onClick={() => removePhoto(r)}>Delete photo</button></div>
          <ul className="pieces">{r.garments.map((g) => {
            const item = chosen[g.id];
            return <li key={g.id}>
              <Check checked={!!item} onChange={() => void toggle(r, g)}>{g.category}</Check>{" "}
              <button className="x" aria-label={`Wrong detection, delete ${g.category}`} title="Wrong detection, delete" onClick={() => remove(r, g.id)}>×</button>
              {item && <div>
                <select aria-label="Category" value={item.category} onChange={(e) => change(g.id, { category: e.target.value, edited: true })}>{[...new Set([item.category, ...CATEGORIES])].map((c) => <option key={c}>{c}</option>)}</select>{" "}
                {item.colors.map((c, i) => <input key={i} type="color" aria-label={`Colour ${i + 1}${i ? "" : " (main)"}`} value={c} onChange={(e) => change(g.id, { colors: item.colors.map((x, j) => (j === i ? e.target.value : x)), edited: true })} />)}
                {item.colors[0] && <button className="link" onClick={() => save({ ...prefs!, colors: [...new Set([...(prefs!.colors ?? []), item.colors[0]])].slice(-12) })}>Save main colour</button>}
                <div>{item.attributes.map((a) => <button key={a} className="chip" aria-label={`Remove ${a}`} onClick={() => change(g.id, { attributes: item.attributes.filter((x) => x !== a), edited: true })}>{a} ×</button>)}</div>
              </div>}
            </li>;
          })}</ul>
        </div>)}</div>
      </section>

      <section className="panel">
        <h2>Your context and preferences</h2>
        <div className="fields">
          <label>Occasion <select value={context.occasion} onChange={(e) => save({ ...prefs, context: { ...context, occasion: e.target.value } })}>{OCCASIONS.map((o) => <option key={o}>{o}</option>)}</select></label>
          <label>Season <select value={context.season} onChange={(e) => save({ ...prefs, context: { ...context, season: e.target.value as "spring" } })}>{["spring", "summer", "autumn", "winter"].map((o) => <option key={o}>{o}</option>)}</select></label>
          <label>Temperature °C (optional) <input type="number" min={-50} max={55} value={context.temperature ?? ""} onChange={(e) => save({ ...prefs, context: { ...context, temperature: e.target.value === "" ? null : Math.max(-50, Math.min(55, Number(e.target.value))) } })} /></label>
        
        
          <label>Preferred fit <select value={prefs.fit} onChange={(e) => save({ ...prefs, fit: e.target.value as "loose" })}>{["no preference", "loose", "regular", "tight"].map((o) => <option key={o}>{o}</option>)}</select></label>
          <label>I usually feel <select value={prefs.warmth} onChange={(e) => save({ ...prefs, warmth: e.target.value as "cold" })}>{["cold", "neutral", "warm"].map((o) => <option key={o}>{o}</option>)}</select></label>
        
        </div>
        <label>Avoid for {context.occasion} (separate with ;)
          <input key={context.occasion + String(avoid)} className="field" defaultValue={avoid?.join("; ") ?? ""} placeholder="Leave empty to use the starting list" onBlur={(e) => { const list = e.target.value.split(";").map((s) => s.trim()).filter(Boolean); const next = { ...prefs.avoid }; if (list.length) next[context.occasion!] = list; else delete next[context.occasion!]; save({ ...prefs, avoid: next }); }} />
        </label>
        <p>Saved colours: {(prefs.colors ?? []).map((c) => <button key={c} className="chip" aria-label={`Remove colour ${c}`} style={{ borderLeft: `18px solid ${c}` }} onClick={() => save({ ...prefs, colors: prefs.colors!.filter((x) => x !== c) })}>{c} ×</button>)}</p>
        {!!prefs.ignored?.length && <button className="link" onClick={() => save({ ...prefs, ignored: [] })}>Restore {prefs.ignored.length} dismissed rule(s)</button>}
        <p><button className="link" disabled={!Object.keys(chosen).length} onClick={() => { setReport(undefined); setChosen(() => ({})); }}>Clear ticks</button></p>
        {new Set(Object.values(chosen).map((i) => i.image_id)).size > 1 && <p role="note">Ticked pieces come from different photos. Check that you mean to combine them.</p>}
        <p><LiquidMetalButton onClick={assess} disabled={!Object.keys(chosen).length}>Assess outfit</LiquidMetalButton></p>
        {error && <p role="alert">{error}</p>}
      </section>

      {report && <section className="panel" aria-live="polite">
        <h2>Visual facts</h2>
        <ul>{report.facts.map((f, i) => <li key={i}>{f}</li>)}</ul>
        {report.silhouette.length > 0 && <><h2>Silhouette</h2><ul>{report.silhouette.map((f, i) => <li key={i}>{f}</li>)}</ul></>}
        <h2>Compatibility: {report.passed} of {report.total} checks met</h2>
        <p className="muted">{report.method}. These are adjustable rules of thumb, not fashion truths.</p>
        <ul>{report.checks.map((c) => <li key={c.key}>{c.ok ? "Met" : "Not met"}: {c.criterion} <span className="muted">({c.evidence})</span>{" "}
          <button className="link" onClick={() => save({ ...prefs, ignored: [...(prefs.ignored ?? []), c.key] })}>I disagree, ignore this rule</button></li>)}</ul>
        <h2>Advice for you</h2>
        {report.advice.length ? <ul>{report.advice.map((a, i) => <li key={i}>{a.text} <span className="muted">Because: {a.because}</span></li>)}</ul> : <p className="muted">No changes suggested for this context.</p>}
      </section>}
    </div>
  );
}
