import type { components } from "./schema";

export type Health = components["schemas"]["Health"];
export const BASE = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

export async function getHealth(signal?: AbortSignal): Promise<Health> {
  const res = await fetch(`${BASE}/api/v1/health`, { signal });
  if (!res.ok) throw new Error(`The local API answered ${res.status}`);
  return res.json();
}

export type Profile = components["schemas"]["Profile"];
export type Manifest = components["schemas"]["Manifest"];
export type Job = components["schemas"]["Job"];

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}/api/v1${path}`, { ...init, headers: { "content-type": "application/json" } });
  if (!res.ok) throw new Error((await res.json().catch(() => null))?.message ?? `The local API answered ${res.status}`);
  return res.status === 204 ? (undefined as T) : res.json();
}
