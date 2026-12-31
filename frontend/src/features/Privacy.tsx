import { Check } from "@/components/check";
import { useCallback, useEffect, useState } from "react";
import { send, type S } from "./shared";

export function Privacy() {
  const [info, setInfo] = useState<S["Privacy"]>();
  const [confirm, setConfirm] = useState("");
  const [models, setModels] = useState(false);
  const [message, setMessage] = useState("");
  const fail = (e: Error) => setMessage(e.message);
  const load = useCallback(() => { send<S["Privacy"]>("/privacy", "GET").then(setInfo, fail); }, []);
  useEffect(load, [load]);
  const wipe = (target: string) => send<S["Removed"]>("/privacy/wipe", "POST", { target, confirm, include_models: models }).then((r) => {
    setMessage(`Deleted ${r.deleted} file(s).${r.failed.length ? ` Could not delete: ${r.failed.join("; ")}` : ""}`);
    setConfirm(""); setModels(false); load();
  }, fail);
  const button = (target: string, title: string) => <p><button className="link" disabled={confirm !== "DELETE"} onClick={() => void wipe(target)}>{title}</button></p>;

  return (
    <section>
      <h1>Privacy</h1>
      <p>Photos, results and preferences are stored as ordinary files on this computer. The app has no accounts, telemetry or remote processing, and sends nothing to online services. Your browser keeps only the theme choice. Files are not encrypted. Downloading datasets or pretrained weights during setup uses the internet, but sends none of your photos.</p>
      {info && <>
        <p>Data folder: <code>{info.data_dir}</code></p>
        <div style={{ overflowX: "auto" }}><table><thead><tr><th align="left">What</th><th>Files</th><th>MB</th></tr></thead>
          <tbody>{info.categories.map((c) => <tr key={c.id}><td><strong>{c.id}</strong>: {c.description}<div className="muted">{c.path}</div></td><td align="right">{c.files}</td><td align="right">{(c.bytes / 1e6).toFixed(1)}</td></tr>)}</tbody></table></div>
      </>}
      <h2>Delete data</h2>
      <p className="muted">Single items can be deleted on the History, Wardrobe and Builder pages. Deleting cannot be undone. Source datasets are never touched.</p>
      <label>Type DELETE to enable the buttons <input value={confirm} onChange={(e) => setConfirm(e.target.value)} /></label>
      {button("derived", "Clear generated files (overlays, similarity index, crop cache)")}
      {button("history", "Delete history and favorites")}
      {button("preferences", "Delete preferences and likes")}
      <Check checked={models} onChange={(v) => setModels(v)}>also delete my trained models</Check>
      {button("all", "Delete all my data")}
      {message && <p role="status">{message}</p>}
    </section>
  );
}
