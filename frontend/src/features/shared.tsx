import { api, BASE } from "@/api/client";
import type { components } from "@/api/schema";

export type S = components["schemas"];
export type Item = S["WardrobeItem"];
export const OCCASIONS = ["university", "workplace", "casual day", "formal event", "interview", "party"];
export const SEASONS = ["spring", "summer", "autumn", "winter"] as const;
export const CATEGORIES = ["shirt, blouse", "top, t-shirt, sweatshirt", "sweater", "cardigan", "jacket", "vest", "pants", "shorts", "skirt", "coat", "dress", "jumpsuit", "cape", "glasses", "hat", "headband, head covering, hair accessory", "tie", "glove", "watch", "belt", "leg warmer", "tights, stockings", "sock", "shoe", "bag, wallet", "scarf", "umbrella"];
export const send = <T,>(path: string, method: string, body?: unknown) => api<T>(path, { method, body: body === undefined ? undefined : JSON.stringify(body) });
export const list = (text: string) => text.split(";").map((s) => s.trim()).filter(Boolean);
export const label = (i: Item) => i.name || i.category;

export const Thumb = ({ item, size = 72 }: { item: Item; size?: number }) =>
  <img src={`${BASE}/api/v1/wardrobe/${item.id}/image`} alt={label(item)} loading="lazy" title={label(item)} style={{ width: size, height: size, objectFit: "contain", background: "var(--surface)" }} />;

export const ReportView = ({ report }: { report: S["Report"] }) => <div>
  <p><strong>{report.passed} of {report.total} checks met</strong> <span className="muted">({report.method})</span></p>
  {report.learned && <p><strong>Trained model: {report.learned.score.toFixed(2)}</strong>, higher than {Math.round(report.learned.beats * 100)}% of mismatched validation outfits.
    {report.learned.weakest && ` It would score higher without the ${report.learned.weakest}.`}
    <span className="muted"> Learned from Polyvore users’ outfits; it reflects their taste, not a rule.</span></p>}
  <ul>{report.checks.map((c) => <li key={c.key}>{c.ok ? "Met" : "Not met"}: {c.criterion}</li>)}</ul>
  <ul>{report.advice.map((a, i) => <li key={i}>{a.text} <span className="muted">Because: {a.because}</span></li>)}</ul>
</div>;
