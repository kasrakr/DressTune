import { MercuryProgress } from "@/components/ui/mercury-upload";
import { Check } from "@/components/check";
import { useCallback, useEffect, useState } from "react";
import { api, BASE, type Job, type Manifest, type Profile } from "@/api/client";
import { LiquidMetalButton } from "@/components/ui/liquid-metal-button";

type Sample = { split: string; width: number; height: number; annotations: { category: string; bbox: number[]; polygons: number[][]; attributes: string[] }[] };
const total = (r: Record<string, number>) => Object.entries(r).map(([k, v]) => `${k} ${v.toLocaleString("en")}`).join(", ") || "none";

export function Datasets() {
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [manifest, setManifest] = useState<Manifest>();
  const [root, setRoot] = useState("");
  const [deep, setDeep] = useState(false);
  const [job, setJob] = useState<Job>();
  const [error, setError] = useState("");
  const [index, setIndex] = useState(0);
  const fail = (e: Error) => setError(e.message);

  const load = useCallback(() => {
    api<Manifest>("/datasets/fashionpedia").then((m) => { setManifest(m); setRoot(m.root); setIndex(0); }, () => setManifest(undefined));
  }, []);
  useEffect(() => { api<Profile[]>("/datasets").then(setProfiles, fail); load(); }, [load]);

  useEffect(() => {
    if (job?.state !== "running") { if (job?.state === "done") load(); return; }
    const timer = setTimeout(() => api<Job>(`/jobs/${job.id}`).then(setJob, (e) => { fail(e); setJob(undefined); }), 700);
    return () => clearTimeout(timer);
  }, [job, load]);

  const scan = () => { setError(""); api<Job>("/datasets/fashionpedia/scan", { method: "POST", body: JSON.stringify({ root, deep }) }).then(setJob, fail); };
  const sample = manifest?.samples[index] as Sample | undefined;

  return (
    <div style={{ display: "grid", gap: "2rem" }}>
      <section>
        <h1>Datasets</h1>
        <p className="muted">Registering records where a dataset is on this computer. Nothing is uploaded or copied, and the folder is only read.</p>
        <label htmlFor="dataset-root">Full path of the Fashionpedia folder</label>
        <input id="dataset-root" className="field" value={root} onChange={(e) => setRoot(e.target.value)} placeholder="Y:\Datasets\Fashionpedia" />
        <p><Check checked={deep} onChange={(v) => setDeep(v)}>Deep check: decode and hash every image (much slower)</Check></p>
        <LiquidMetalButton onClick={scan} disabled={!root.trim() || job?.state === "running"}>Scan folder</LiquidMetalButton>
        {job && (job.state === "running" || job.state === "done"
          ? <MercuryProgress key={job.id} label={job.message || "Scanning folder"} value={job.progress} />
          : <p role="alert">{job.message}</p>)}
        {error && <p role="alert">{error}</p>}
      </section>

      {manifest && <section className="panel">
        <h2>Fashionpedia: {manifest.valid ? "passed validation" : "problems found"}</h2>
        <dl>
          <dt>Folder</dt><dd>{manifest.root}</dd>
          <dt>Version</dt><dd>{manifest.version}</dd>
          <dt>Images</dt><dd>{total(manifest.images)}</dd>
          <dt>Annotations</dt><dd>{total(manifest.annotations)}</dd>
          <dt>Categories</dt><dd>{Object.keys(manifest.categories).length} in use, {manifest.attribute_count} attributes</dd>
          <dt>Check</dt><dd>{manifest.deep ? "Deep" : "Quick: images were not decoded or compared by content"}</dd>
          <dt>Fingerprint</dt><dd>{manifest.fingerprint}</dd>
          <dt>Problems</dt><dd>{total(manifest.problem_counts)}</dd>
          <dt>Licence</dt><dd>{manifest.licence}</dd>
          <dt>Source</dt><dd>{manifest.source}</dd>
        </dl>
        {manifest.problems.length > 0 && <details><summary>First {manifest.problems.length} problems</summary><ul>{manifest.problems.map((p) => <li key={p}>{p}</li>)}</ul></details>}
        <button className="link" onClick={() => api("/datasets/fashionpedia", { method: "DELETE" }).then(load, fail)}>Remove registration (keeps the files)</button>
      </section>}

      {manifest && sample && <section className="panel">
        <h2>Sample {index + 1} of {manifest.samples.length} ({sample.split})</h2>
        <p><button className="link" disabled={!index} onClick={() => setIndex(index - 1)}>Previous</button>{" "}
          <button className="link" disabled={index >= manifest.samples.length - 1} onClick={() => setIndex(index + 1)}>Next</button></p>
        <div className="split">
          <svg viewBox={`0 0 ${sample.width} ${sample.height}`} style={{ width: "100%", maxHeight: "70vh" }} role="img" aria-label="Sample with annotation outlines">
            <image href={`${BASE}/api/v1/datasets/fashionpedia/samples/${index}?v=${manifest.fingerprint.slice(0, 8)}`} width={sample.width} height={sample.height} />
            {sample.annotations.map((a, i) => <g key={i} fill="none" stroke="var(--accent)" strokeWidth={Math.max(2, sample.width / 300)}>
              <title>{a.category}</title>
              {a.polygons.length ? a.polygons.map((p, j) => <polygon key={j} points={p.join(" ")} />) : <rect x={a.bbox[0]} y={a.bbox[1]} width={a.bbox[2]} height={a.bbox[3]} />}
            </g>)}
          </svg>
          <ul>{sample.annotations.map((a, i) => <li key={i}>{a.category}{a.attributes.length > 0 && <span className="muted">: {a.attributes.join(", ")}</span>}</li>)}</ul>
        </div>
      </section>}

      <section className="panel">
        <h2>Registry</h2>
        <ul>{profiles.map((p) => <li key={p.id}><strong>{p.name}</strong>, {p.status}. {p.role}. <span className="muted">{p.licence}</span></li>)}</ul>
      </section>
    </div>
  );
}
