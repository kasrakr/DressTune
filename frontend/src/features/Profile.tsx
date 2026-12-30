import { useEffect, useState } from "react";
import { CATEGORIES, list, OCCASIONS, SEASONS, send, type S } from "./shared";

type Prefs = S["Preferences"];

export function Profile() {
  const [prefs, setPrefs] = useState<Prefs>();
  const [error, setError] = useState("");
  const fail = (e: Error) => setError(e.message);
  useEffect(() => { send<Prefs>("/style/preferences", "GET").then(setPrefs, fail); }, []);
  if (!prefs) return <p role="status">{error || "Loading…"}</p>;
  const save = (patch: Partial<Prefs>) => { const next = { ...prefs, ...patch }; setPrefs(next); send("/style/preferences", "PUT", next).catch(fail); };
  const boxes = (field: "types" | "occasions" | "seasons", title: string, options: readonly string[]) => <fieldset><legend>{title}</legend>{options.map((o) => <label key={o} style={{ marginRight: 12, display: "inline-block" }}><input type="checkbox" checked={prefs[field]!.includes(o)} onChange={(e) => save({ [field]: e.target.checked ? [...prefs[field]!, o] : prefs[field]!.filter((x) => x !== o) })} /> {o}</label>)}</fieldset>;
  const colours = (field: "colors" | "disliked_colors", title: string) => <p>{title}: {prefs[field]!.map((c) => <button key={c} className="chip" aria-label={`Remove ${c}`} style={{ borderLeft: `18px solid ${c}` }} onClick={() => save({ [field]: prefs[field]!.filter((x) => x !== c) })}>{c} ×</button>)}{" "}
    <input type="color" aria-label={`Add to ${title}`} onBlur={(e) => save({ [field]: [...new Set([...prefs[field]!, e.target.value])].slice(-12) })} /></p>;

  return (
    <section style={{ display: "grid", gap: "1rem" }}>
      <h1>Style profile</h1>
      <p className="muted">Only what you enter here. Nothing is inferred about you.</p>
      {colours("colors", "Preferred colours")}{colours("disliked_colors", "Disliked colours")}
      {boxes("types", "Preferred garment types", CATEGORIES)}{boxes("occasions", "Occasions you dress for", OCCASIONS)}{boxes("seasons", "Seasons you care about", SEASONS)}
      <label>Fit <select value={prefs.fit} onChange={(e) => save({ fit: e.target.value as Prefs["fit"] })}>{["no preference", "loose", "regular", "tight"].map((o) => <option key={o}>{o}</option>)}</select></label>
      <label>I usually feel <select value={prefs.warmth} onChange={(e) => save({ warmth: e.target.value as Prefs["warmth"] })}>{["cold", "neutral", "warm"].map((o) => <option key={o}>{o}</option>)}</select></label>
      <label>Style tags (separate with ;)<input key={prefs.style_tags!.join()} className="field" defaultValue={prefs.style_tags!.join("; ")} onBlur={(e) => save({ style_tags: list(e.target.value) })} /></label>
      <p><button className="link" onClick={() => save({ colors: [], disliked_colors: [], types: [], occasions: [], seasons: [], style_tags: [], fit: "no preference", warmth: "neutral", avoid: {}, ignored: [] })}>Clear every preference</button></p>
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
