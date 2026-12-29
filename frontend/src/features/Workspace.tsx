import { useEffect, useRef, useState } from "react";
import { MercuryUpload } from "@/components/ui/mercury-upload";

const TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX = 15 * 1024 * 1024;

export function Workspace() {
  const [progress, setProgress] = useState(0);
  const [url, setUrl] = useState<string>();
  const [error, setError] = useState<string>();
  const reader = useRef<FileReader>(null);
  useEffect(() => () => reader.current?.abort(), []);

  function read(file: File) {
    reader.current?.abort();
    setUrl(undefined); setProgress(0);
    if (!TYPES.includes(file.type) || file.size > MAX) {
      setError("Choose a JPEG, PNG or WebP image up to 15 MB.");
      return false;
    }
    setError(undefined);
    const r = (reader.current = new FileReader());
    r.onprogress = (e) => e.lengthComputable && setProgress(e.loaded / e.total);
    r.onload = () => { setProgress(1); setUrl(r.result as string); };
    r.onerror = () => setError("The file could not be read. Try another one.");
    r.readAsDataURL(file);
    return true;
  }

  return (
    <div className="split">
      <section>
        <h1>Workspace</h1>
        <p className="muted">Preview a photo on this device. It is not sent anywhere or saved yet.</p>
        <MercuryUpload accept={TYPES.join(",")} progress={progress} onUpload={read} />
        {error && <p role="alert">{error}</p>}
      </section>
      <section className="panel">
        <h2>Preview</h2>
        {url ? <img src={url} alt="Your selected photo" onError={() => setError("This file is not a readable image.")} style={{ maxWidth: "100%", maxHeight: "65vh" }} /> : <p className="muted">Choose a photo to see it here.</p>}
      </section>
    </div>
  );
}
