import { MercuryProgress } from "@/components/ui/mercury-upload";
import { useCallback, useEffect, useState } from "react";
import { getHealth, type Health } from "@/api/client";
import { LiquidMetalButton } from "@/components/ui/liquid-metal-button";

export function System() {
  const [health, setHealth] = useState<Health>();
  const [failed, setFailed] = useState(false);
  const check = useCallback(() => {
    setHealth(undefined); setFailed(false);
    getHealth(AbortSignal.timeout(4000)).then(setHealth, () => setFailed(true));
  }, []);
  useEffect(check, [check]);
  return (
    <section className="panel">
      <h1>System</h1>
      {failed && <p role="alert">The local API is not reachable. Start the backend on 127.0.0.1:8000, then check again.</p>}
      {!failed && !health && <MercuryProgress label="Checking the local API" />}
      {health && <dl>
        <dt>API</dt><dd>{health.status}, version {health.version}</dd>
        <dt>Data folder</dt><dd>{health.data_dir}</dd>
        <dt>Model</dt><dd>{health.model_available ? "Available" : "Not trained yet"}</dd>
      </dl>}
      <LiquidMetalButton onClick={check}>Check again</LiquidMetalButton>
    </section>
  );
}
