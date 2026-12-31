import { MercuryProgress } from "@/components/ui/mercury-upload";
import { Check } from "@/components/check";
import { useEffect, useRef, useState } from "react";
import { api, BASE, type Job } from "@/api/client";
import type { components } from "@/api/schema";
import { LiquidMetalButton } from "@/components/ui/liquid-metal-button";

type Result = components["schemas"]["ImageResult"];
type Photo = { id: string; name: string };

export function Photos() {
  const [photos, setPhotos] = useState<Photo[]>([]);
  const [current, setCurrent] = useState<string>();
  const [job, setJob] = useState<Job>();
  const [result, setResult] = useState<Result>();
  const [show, setShow] = useState({ boxes: true, masks: true, cam: false });
  const [picked, setPicked] = useState<string>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [adding, setAdding] = useState({ sent: 0, total: 0 });
  const picker = useRef<HTMLInputElement>(null);
  const [starting, setStarting] = useState(false);
  const [run, setRun] = useState(0);
  const running = busy || starting || job?.state === "running";
  const [done, setDone] = useState<Set<string>>(new Set());
  const fresh = photos.filter((p) => !done.has(p.id));
  const targets = (fresh.length ? fresh.map((p) => p.id) : current ? [current] : []).slice(-20);

  // photos analysed earlier are listed again, so there is no need to re-upload them
  useEffect(() => {
    api<Result[]>("/results").then((all) => {
      setDone(new Set(all.map((r) => r.image_id)));
      setPhotos((p) => [...p, ...all.filter((r) => !p.some((x) => x.id === r.image_id)).map((r) => ({ id: r.image_id, name: "Analysed photo" }))]);
      setCurrent((c) => c ?? all[0]?.image_id);
    }, (e: Error) => setError(e.message));
  }, [job?.state]);

  async function add(files: FileList) {
    setBusy(true); setError("");
    const list = Array.from(files);
    for (const [n, file] of list.entries()) {
      setAdding({ sent: n, total: list.length });
      const body = new FormData();
      body.append("file", file);
      try {
        const res = await fetch(`${BASE}/api/v1/images`, { method: "POST", body });
        if (!res.ok) throw new Error((await res.json()).message);
        const { id } = await res.json();
        setPhotos((p) => (p.some((x) => x.id === id) ? p : [...p, { id, name: file.name }]));
        setCurrent(id);
      } catch (e) { setError(`${file.name}: ${(e as Error).message}`); }
    }
    setBusy(false);
  }

  function analyze() {
    setError(""); setResult(undefined); setJob(undefined); setStarting(true); setRun((n) => n + 1);
    api<Job>("/batches", { method: "POST", body: JSON.stringify({ image_ids: targets }) }).then(setJob, (e: Error) => setError(e.message)).finally(() => setStarting(false));
  }

  useEffect(() => {
    if (job?.state !== "running") return;
    const t = setTimeout(() => api<Job>(`/batches/${job.id}`).then(setJob, (e: Error) => { setError(e.message); setJob(undefined); }), 800);
    return () => clearTimeout(t);
  }, [job]);

  useEffect(() => {
    let stale = false;
    setResult(undefined); setPicked(undefined);
    if (current && job?.state !== "running") api<Result>(`/images/${current}/result`).then((r) => !stale && setResult(r), () => {}); // 404 = not analysed yet
    return () => { stale = true; };
  }, [current, job?.state, job?.id]);

  const layer = (garment: string, kind: string) => `${BASE}/api/v1/images/${current}/overlays/${garment}/${kind}?v=${job?.id}`;
  const visible = result?.garments.filter((g) => !picked || g.id === picked) ?? [];

  return (
    <div className="photos-view">
      <div>
        <h1>Photos</h1>
        <p className="muted">Each photo is analysed on its own. Nothing is combined across photos.</p>
        {current && <>
          <p>{(["boxes", "masks", "cam"] as const).map((k) => <Check key={k} checked={show[k]} onChange={() => setShow({ ...show, [k]: !show[k] })}>{k === "cam" ? "Grad-CAM" : k}</Check>)}</p>
          <div className="photo-frame">
          {result ? <svg viewBox={`0 0 ${result.width} ${result.height}`} style={{ width: "100%", maxHeight: "75vh" }} role="img" aria-label="Photo with overlays">
            <image href={`${BASE}/api/v1/images/${current}/file`} width={result.width} height={result.height} />
            <g className="fade-in">{visible.map((g) => <g key={g.id}>
              {show.masks && g.has_mask && <image href={layer(g.id, "mask")} width={result.width} height={result.height} />}
              {show.cam && <image href={layer(g.id, "cam")} width={result.width} height={result.height} />}
              {show.boxes && g.box && <g>
                <rect x={g.box[0] * result.width} y={g.box[1] * result.height} width={g.box[2] * result.width} height={g.box[3] * result.height} fill="none" stroke="var(--accent)" strokeWidth={result.width / 250} />
                <text x={g.box[0] * result.width + 4} y={g.box[1] * result.height + result.width / 30} fontSize={result.width / 32} fill="#fff" stroke="#000" strokeWidth={result.width / 300} paintOrder="stroke">{result.garments.indexOf(g) + 1}</text>
              </g>}
            </g>)}</g>
          </svg> : <img src={`${BASE}/api/v1/images/${current}/file`} alt="Selected photo" style={{ maxWidth: "100%", maxHeight: "75vh", margin: "auto" }} />}
          </div>
          {show.cam && <p className="muted">Grad-CAM marks areas that raised the category score. It is coarse and does not prove why the model decided.</p>}
        </>}
      </div>
      <div className="photos-side">
        <div className="photos-bar">
          <nav aria-label="Photos">
            {photos.map((p) => <button key={p.id} className="thumb" aria-current={p.id === current} aria-label={p.name} onClick={() => setCurrent(p.id)}>
              <img src={`${BASE}/api/v1/images/${p.id}/thumbnail`} loading="lazy" alt="" />
            </button>)}
          </nav>
          <input ref={picker} type="file" multiple accept="image/jpeg,image/png,image/webp" aria-label="Choose photos" hidden disabled={running}
            onChange={(e) => { if (e.target.files) void add(e.target.files); e.target.value = ""; }} />
          <button type="button" disabled={running} onClick={() => picker.current?.click()}>Add photos</button>
          <div className="photos-run">
            <LiquidMetalButton onClick={analyze} disabled={running || !targets.length}>{fresh.length ? `Analyse ${targets.length} new photo(s)` : "Analyse this photo again"}</LiquidMetalButton>
        {busy && <MercuryProgress label={`Adding photo ${adding.sent + 1} of ${adding.total}`} value={adding.sent ? adding.sent / adding.total : undefined} compact />}
        {job?.state === "failed" ? <p role="alert">{job.message}</p>
          : (starting || job) && <MercuryProgress key={run} label={job?.message ?? "Starting analysis"} value={job?.progress || undefined} compact />}
        {error && <p role="alert">{error}</p>}
          </div>
        </div>
        {result && <section className="panel photos-results fade-in">
          <h2>Model predictions</h2>
          {[result.classifier_run, result.detector_run].some((r) => r?.endsWith("-smoke")) && <p role="alert">A smoke-test model was used. These results are meaningless.</p>}
          {result.notes.map((n) => <p key={n} role="note">{n}</p>)}
          <ol>{result.garments.map((g) => <li key={g.id}>
            <button className="link" aria-pressed={picked === g.id} onClick={() => setPicked(picked === g.id ? undefined : g.id)}>{g.category}</button>{" "}
            <span className="muted">{Math.round(g.confidence * 100)}%</span>
            {g.attributes.length > 0 && <div>{g.attributes.map((a) => a.name).join(", ")}</div>}
            {g.notes.map((n) => <div key={n} className="muted">{n}</div>)}
          </li>)}</ol>
          <p className="muted">Classifier {result.classifier_run}; detector {result.detector_run ?? "none"}.</p>
        </section>}
      </div>
    </div>
  );
}
