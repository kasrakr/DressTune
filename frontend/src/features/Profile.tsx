import { MercuryProgress } from "@/components/ui/mercury-upload";
import { useEffect, useState } from "react";
import { Plus, X } from "lucide-react";
import { Check } from "@/components/check";
import { list, OCCASIONS, SEASONS, send, type S } from "./shared";

type Prefs = S["Preferences"];
type Multi = "types" | "occasions" | "seasons";

const GARMENTS: [string, string[]][] = [
  ["Tops", ["shirt, blouse", "top, t-shirt, sweatshirt", "sweater", "cardigan", "vest"]],
  ["Outerwear", ["jacket", "coat", "cape"]],
  ["Bottoms, dresses and legwear", ["pants", "shorts", "skirt", "dress", "jumpsuit", "tights, stockings", "leg warmer", "sock"]],
  ["Shoes and accessories", ["shoe", "bag, wallet", "hat", "headband, head covering, hair accessory", "glasses", "scarf", "tie", "belt", "watch", "glove", "umbrella"]],
];

export function Profile() {
  const [prefs, setPrefs] = useState<Prefs>();
  const [error, setError] = useState("");
  const fail = (e: Error) => setError(e.message);
  useEffect(() => { send<Prefs>("/style/preferences", "GET").then(setPrefs, fail); }, []);
  if (!prefs) return error ? <p role="alert">{error}</p> : <MercuryProgress label="Loading profile" />;
  const save = (patch: Partial<Prefs>) => { const next = { ...prefs, ...patch }; setPrefs(next); send("/style/preferences", "PUT", next).catch(fail); };

  const tiles = (field: Multi, options: readonly string[]) => (
    <div className="tiles">
      {options.map((o) => (
        <Check key={o} className="tile" checked={prefs[field]!.includes(o)} onChange={(on) => save({ [field]: on ? [...prefs[field]!, o] : prefs[field]!.filter((x) => x !== o) })}>{o}</Check>
      ))}
    </div>
  );

  const colours = (field: "colors" | "disliked_colors", title: string) => (
    <div>
      <h3>{title}</h3>
      <div className="swatches">
        {prefs[field]!.map((c) => (
          <button key={c} type="button" className="swatch" aria-label={`Remove ${c}`} title={`Remove ${c}`} style={{ background: c }} onClick={() => save({ [field]: prefs[field]!.filter((x) => x !== c) })}><X size={16} /></button>
        ))}
        <label className="swatch swatch-add" title="Add a colour">
          <Plus size={18} aria-hidden />
          {/* native change fires once, when the picker is confirmed */}
          <input type="color" aria-label={`Add to ${title}`} ref={(el) => { if (el) el.onchange = () => save({ [field]: [...new Set([...prefs[field]!, el.value])].slice(-12) }); }} />
        </label>
      </div>
    </div>
  );

  const choice = <K extends "fit" | "warmth">(field: K, title: string, options: readonly Prefs[K][]) => (
    <fieldset>
      <legend>{title}</legend>
      <div className="segment">
        {options.map((o) => (
          <label key={String(o)}>
            <input type="radio" name={field} checked={prefs[field] === o} onChange={() => save({ [field]: o })} />
            <span>{String(o)}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );

  return (
    <div className="profile">
      <header>
        <h1>Style profile</h1>
        <p className="muted">Only what you enter here. Nothing is inferred about you. Changes save as you make them.</p>
      </header>
      {error && <p role="alert">{error}</p>}
      <section className="panel wide">
        <h2>Colours</h2>
        <div className="pair">{colours("colors", "Colours you like")}{colours("disliked_colors", "Colours you avoid")}</div>
      </section>
      <section className="panel wide">
        <h2>Garments you like</h2>
        {GARMENTS.map(([title, options]) => <fieldset key={title}><legend>{title}</legend>{tiles("types", options)}</fieldset>)}
      </section>
      <section className="panel"><h2>Occasions</h2>{tiles("occasions", OCCASIONS)}</section>
      <section className="panel"><h2>Seasons</h2>{tiles("seasons", SEASONS)}</section>
      <section className="panel">
        <h2>Comfort</h2>
        {choice("fit", "Fit", ["no preference", "loose", "regular", "tight"])}
        {choice("warmth", "I usually feel", ["cold", "neutral", "warm"])}
      </section>
      <section className="panel">
        <h2>Style tags</h2>
        <label>Separate tags with ;<input key={prefs.style_tags!.join()} className="field" defaultValue={prefs.style_tags!.join("; ")} onBlur={(e) => save({ style_tags: list(e.target.value) })} /></label>
      </section>
      <p className="wide"><button type="button" className="link" onClick={() => save({ colors: [], disliked_colors: [], types: [], occasions: [], seasons: [], style_tags: [], fit: "no preference", warmth: "neutral", avoid: {}, ignored: [] })}>Clear every preference</button></p>
    </div>
  );
}
