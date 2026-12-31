import { MercuryProgress } from "@/components/ui/mercury-upload";
import { Check } from "@/components/check";
import { useCallback, useEffect, useState } from "react";
import { BASE } from "@/api/client";
import { CATEGORIES, label, list, OCCASIONS, SEASONS, send, Thumb, type Item, type S } from "./shared";

export function Wardrobe() {
  const [items, setItems] = useState<Item[]>([]);
  const [photos, setPhotos] = useState<S["ImageResult"][]>([]);
  const [open, setOpen] = useState<Item>();
  const [matches, setMatches] = useState<S["Match"][]>();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [sort, setSort] = useState("newest");
  const [newCategory, setNewCategory] = useState(CATEGORIES[0]);
  const [message, setMessage] = useState("");
  const [adding, setAdding] = useState(false);
  const fail = (e: Error) => setMessage(e.message);
  const load = useCallback(() => { send<Item[]>("/wardrobe", "GET").then(setItems, fail); }, []);
  useEffect(() => { load(); send<S["ImageResult"][]>("/results", "GET").then(setPhotos, fail); }, [load]);

  async function upload(file: File) {
    setAdding(true); setMessage("");
    const body = new FormData();
    body.append("file", file);
    try {
      const res = await fetch(`${BASE}/api/v1/images`, { method: "POST", body });
      if (!res.ok) throw new Error((await res.json()).message);
      await send("/wardrobe/from-image", "POST", { image_id: (await res.json()).id, category: newCategory });
      setMessage("Added."); load();
    } catch (e) { fail(e as Error); }
    setAdding(false);
  }
  const fromPhoto = (image_id: string) => send<Item[]>("/wardrobe/from-garments", "POST", { image_id }).then((a) => { setMessage(`Added ${a.length} item(s) and saved them as a draft outfit.`); load(); }, fail);
  const fromGarment = (image_id: string, garment_id: string) => send("/wardrobe/from-garments", "POST", { image_id, garment_id }).then(() => { setMessage("Added."); load(); }, fail);
  const show = (i?: Item) => { setOpen(i); setMatches(undefined); };

  const shown = items
    .filter((i) => (!category || i.category === category) && [i.name, i.category, i.pattern, i.material, i.notes, ...i.tags!, ...i.occasions!, ...i.seasons!].join(" ").toLowerCase().includes(query.toLowerCase()))
    .sort((a, b) => (sort === "newest" ? b.created.localeCompare(a.created) : label(a).localeCompare(label(b))));
  const edit = (patch: Partial<Item>) => setOpen({ ...open!, ...patch });
  const mark = (field: string) => open!.predicted!.includes(field) && <em className="muted"> (predicted)</em>;
  const text = (field: "name" | "pattern" | "material", title: string) => <label>{title}{mark(field)}<input className="field" value={open![field]} onChange={(e) => edit({ [field]: e.target.value })} /></label>;
  const multi = (field: "seasons" | "occasions", options: readonly string[]) => <p>{field}: {options.map((o) => <Check key={o} checked={open![field]!.includes(o)} onChange={(v) => edit({ [field]: v ? [...open![field]!, o] : open![field]!.filter((x) => x !== o) })}>{o}</Check>)}</p>;

  return (
    <div style={{ display: "grid", gap: "2rem" }}>
      <section>
        <h1>Wardrobe</h1>
        {message && <p role="status">{message}</p>}
        <details><summary>Add from analysed photos</summary>
          {photos.map((p) => <div key={p.image_id} style={{ display: "flex", gap: 12, margin: "8px 0", alignItems: "start" }}>
            <img src={`${BASE}/api/v1/images/${p.image_id}/thumbnail`} loading="lazy" alt="Analysed photo" style={{ width: 72, height: 72, objectFit: "cover" }} />
            <div><button className="link" onClick={() => fromPhoto(p.image_id)}>Use this photo’s whole outfit</button><br />
              {p.garments.map((g) => <button key={g.id} className="chip" onClick={() => fromGarment(p.image_id, g.id)}>+ {g.category}</button>)}</div>
          </div>)}
        </details>
        <p>Add from an image file: <select aria-label="Category of the new item" value={newCategory} onChange={(e) => setNewCategory(e.target.value)}>{CATEGORIES.map((c) => <option key={c}>{c}</option>)}</select>{" "}
          <input type="file" aria-label="Item image" accept="image/jpeg,image/png,image/webp" onChange={(e) => { const f = e.target.files?.[0]; if (f) void upload(f); e.target.value = ""; }} /></p>
        {adding && <MercuryProgress label="Adding item" />}
        <p><input aria-label="Search" placeholder="Search" value={query} onChange={(e) => setQuery(e.target.value)} />{" "}
          <select aria-label="Filter by category" value={category} onChange={(e) => setCategory(e.target.value)}><option value="">all categories</option>{CATEGORIES.map((c) => <option key={c}>{c}</option>)}</select>{" "}
          <select aria-label="Sort" value={sort} onChange={(e) => setSort(e.target.value)}><option>newest</option><option>name</option></select></p>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>{shown.map((i) => <button key={i.id} className="thumb" aria-current={open?.id === i.id} onClick={() => show(i)}><Thumb item={i} size={96} /></button>)}</div>
        {!items.length && <p className="muted">Your wardrobe is empty.</p>}
      </section>

      {open && <section className="panel split">
        <div><Thumb item={open} size={260} />
          <p><button className="link" onClick={() => send<S["Match"][]>(`/wardrobe/${open.id}/similar`, "GET").then(setMatches, fail)}>Find similar items in my wardrobe</button></p>
          {matches && (matches.length ? <ul>{matches.map((m) => { const other = items.find((i) => i.id === m.id); return other && <li key={m.id}><button className="thumb" onClick={() => show(other)}><Thumb item={other} /></button> <span className="muted">score {m.score.toFixed(2)}: {m.reasons.join(", ")}</span></li>; })}</ul> : <p className="muted">No similar items yet.</p>)}
        </div>
        <div>
          {text("name", "Name")}
          <label>Category{mark("category")}<select className="field" value={open.category} onChange={(e) => edit({ category: e.target.value })}>{[...new Set([open.category, ...CATEGORIES])].map((c) => <option key={c}>{c}</option>)}</select></label>
          <p>Colours{mark("colors")}: {open.colors!.map((c, n) => <input key={n} type="color" aria-label={`Colour ${n + 1}`} value={c} onChange={(e) => edit({ colors: open.colors!.map((x, m) => (m === n ? e.target.value : x)) })} />)}</p>
          {text("pattern", "Pattern")}{text("material", "Material")}
          {!!open.attributes!.length && <p>Attributes{mark("attributes")}: {open.attributes!.map((a) => <button key={a} className="chip" aria-label={`Remove ${a}`} onClick={() => edit({ attributes: open.attributes!.filter((x) => x !== a) })}>{a} ×</button>)}</p>}
          {multi("seasons", SEASONS)}{multi("occasions", OCCASIONS)}
          <label>Tags (separate with ;)<input key={open.id} className="field" defaultValue={open.tags!.join("; ")} onBlur={(e) => edit({ tags: list(e.target.value) })} /></label>
          <label>Notes<textarea className="field" value={open.notes} onChange={(e) => edit({ notes: e.target.value })} /></label>
          <p><button className="link" onClick={() => send<Item>(`/wardrobe/${open.id}`, "PUT", open).then((i) => { setOpen(i); setMessage("Saved."); load(); }, fail)}>Save changes</button>{" · "}
            {!!open.predicted!.length && <><button className="link" onClick={() => send<Item>(`/wardrobe/${open.id}/confirm`, "POST").then((i) => { setOpen(i); load(); }, fail)}>Confirm predictions</button>{" · "}</>}
            <button className="link" onClick={() => send(`/wardrobe/${open.id}`, "DELETE").then(() => { show(); load(); }, fail)}>Delete item</button></p>
        </div>
      </section>}
    </div>
  );
}
