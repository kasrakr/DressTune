import type { components } from "./schema";

export type Health = components["schemas"]["Health"];
const BASE = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

export async function getHealth(signal?: AbortSignal): Promise<Health> {
  const res = await fetch(`${BASE}/api/v1/health`, { signal });
  if (!res.ok) throw new Error(`The local API answered ${res.status}`);
  return res.json();
}
