import { useEffect, useRef, useState } from "react";
import { Analysis } from "./Analysis";
import { BASE } from "@/api/client";
import { MercuryUpload } from "@/components/ui/mercury-upload";

const TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX = 15 * 1024 * 1024;

export function Workspace() {
  const [progress, setProgress] = useState(0);
  const [url, setUrl] = useState<string>();
  const [error, setError] = useState<string>();
  const [imageId, setImageId] = useState<string>();
  const [attempt, setAttempt] = useState(0);
  const request = useRef<XMLHttpRequest>(null);
  useEffect(() => () => request.current?.abort(), []);
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);

  function fail(message: string) { setError(message); setProgress(0); setUrl(undefined); setAttempt((n) => n + 1); }

  function read(file: File) {
    request.current?.abort();
    setUrl(undefined); setProgress(0);
    if (!TYPES.includes(file.type) || file.size > MAX) {
      setError("Choose a JPEG, PNG or WebP image up to 15 MB.");
      return false;
    }
    setError(undefined);
    const xhr = (request.current = new XMLHttpRequest());
    xhr.open("POST", `${BASE}/api/v1/images`);
    // held just short of done until the server has validated and saved the file
    xhr.upload.onprogress = (e) => e.lengthComputable && setProgress(0.99 * (e.loaded / e.total));
    xhr.onload = () => {
      if (xhr.status !== 201) return fail("The image was rejected. Use a readable JPEG, PNG or WebP.");
      setProgress(1); setImageId(JSON.parse(xhr.responseText).id); setUrl(URL.createObjectURL(file));
    };
    xhr.onerror = () => fail("The local API is not reachable. Start the backend and try again.");
    const body = new FormData();
    body.append("file", file);
    xhr.send(body);
    return true;
  }

  return (
    <div className="split">
      <section>
        <h1>Workspace</h1>
        <p className="muted">Import a photo. A copy without location or camera metadata is saved on this computer.</p>
        <MercuryUpload key={attempt} accept={TYPES.join(",")} progress={progress} onUpload={read} />
        {error && <p role="alert">{error}</p>}
      </section>
      <section className="panel">
        <h2>Preview</h2>
        {url && imageId ? <Analysis key={imageId} imageId={imageId} url={url} /> : <p className="muted">Choose a photo to see it here.</p>}
      </section>
    </div>
  );
}
