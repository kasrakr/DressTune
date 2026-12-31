import { MercuryProgress } from "@/components/ui/mercury-upload";
import { useState, type PointerEvent } from "react";
import { api } from "@/api/client";
import type { components } from "@/api/schema";
import { LiquidMetalButton } from "@/components/ui/liquid-metal-button";

type Result = components["schemas"]["Analysis"];
const FULL = { x: 0, y: 0, width: 1, height: 1 };
const list = (items: Result["attributes"]) => <ul>{items.map((g) => <li key={g.name}>{g.name} <span className="muted">{Math.round(g.confidence * 100)}%</span></li>)}</ul>;

export function Analysis({ imageId, url }: { imageId: string; url: string }) {
  const [box, setBox] = useState(FULL);
  const [start, setStart] = useState<{ x: number; y: number }>();
  const [result, setResult] = useState<Result>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function point(e: PointerEvent<HTMLDivElement>) {
    const r = e.currentTarget.getBoundingClientRect();
    const clamp = (v: number) => Math.min(1, Math.max(0, v));
    return { x: clamp((e.clientX - r.left) / r.width), y: clamp((e.clientY - r.top) / r.height) };
  }
  function drag(e: PointerEvent<HTMLDivElement>) {
    if (!start) return;
    const p = point(e);
    const width = Math.abs(p.x - start.x), height = Math.abs(p.y - start.y);
    if (width > 0.03 && height > 0.03) { setBox({ x: Math.min(p.x, start.x), y: Math.min(p.y, start.y), width, height }); setResult(undefined); }
  }
  function analyze() {
    setBusy(true); setError(""); setResult(undefined);
    api<Result>(`/images/${imageId}/analyze`, { method: "POST", body: JSON.stringify(box) })
      .then(setResult, (e: Error) => setError(e.message)).finally(() => setBusy(false));
  }
  const pct = (v: number) => `${v * 100}%`;

  return (
    <div>
      <p className="muted">Drag around one garment, or analyse the whole photo.</p>
      <div style={{ position: "relative", display: "inline-block", touchAction: "none", cursor: "crosshair" }}
        onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); setStart(point(e)); }}
        onPointerMove={drag} onPointerUp={() => setStart(undefined)} onPointerCancel={() => setStart(undefined)}>
        <img src={url} alt="Your selected photo" draggable={false} style={{ display: "block", maxWidth: "100%", maxHeight: "65vh" }} />
        <span aria-hidden style={{ position: "absolute", left: pct(box.x), top: pct(box.y), width: pct(box.width), height: pct(box.height), border: "2px solid var(--accent)", pointerEvents: "none" }} />
      </div>
      <p><LiquidMetalButton onClick={analyze} disabled={busy}>{busy ? "Analysing…" : "Analyse clothing"}</LiquidMetalButton>{" "}
        <button className="link" onClick={() => { setBox(FULL); setResult(undefined); }}>Select whole photo</button></p>
      {busy && <MercuryProgress label="Analysing clothing" />}
      {error && <p role="alert">{error}</p>}
      {result && <div aria-live="polite">
        {result.smoke && <p role="alert">This is a smoke-test model. Its predictions are meaningless.</p>}
        <h2>Model prediction: category</h2>
        {list(result.categories)}
        <h2>Model prediction: attributes</h2>
        {result.attributes.length ? list(result.attributes) : <p className="muted">No attribute passed its threshold.</p>}
        <p className="muted">These are estimates from run {result.run} on {result.device}, not facts. The model only knows Fashionpedia’s labels, does not find garments by itself, and can be wrong on unusual photos. Attribute percentages are not calibrated.</p>
      </div>}
    </div>
  );
}
