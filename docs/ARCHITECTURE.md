# Architecture

## Layout
```
frontend/            React, TypeScript, Vite, Tailwind, shadcn conventions
  src/components/ui/ shared primitives
  src/features/      wardrobe, analysis, outfits, profile, history, privacy
  src/api/           generated types and client
backend/app/         api/ (routes), schemas/, services/, repositories/, jobs/
ml/dresstune_ml/     colour/, datasets/, models/, training/, inference/
docs/
```
Dependency direction: `api → services → repositories`, and `services → ml.inference` through an interface. `ml.training` is never imported by the backend. Without a checkpoint the backend still starts and reports the model as unavailable.

## API contract
- REST under `/api/v1`; Pydantic models are the source of truth.
- TypeScript types are generated from FastAPI's OpenAPI schema; a test fails if they drift.
- One error envelope: `{code, message, details}`.
- Long work returns `202` with a job id; the client polls `GET /jobs/{id}`.

## Local data
Paths come from `DRESSTUNE_DATA_DIR` (default `~/.dresstune`) and `DRESSTUNE_DATASETS_DIR`, both outside Git and shown in the UI.
```
<data>/  images/<uuid>.<ext>  records/{wardrobe,outfits,analyses}/<uuid>.json
         profile.json  embeddings/  jobs/  logs/
         models/<name>/<version>/{model.pt, manifest.json}
<datasets>/<name>/<version>/  (read-only to the app)
```
`manifest.json` records dataset fingerprint, split file, seed, config, metrics, label map and checksum.

Persistence rules: one record per file; `schemaVersion` in every record; write to a temporary file, fsync, then `os.replace`; a single backend process with a write lock; unreadable records are quarantined and reported, not deleted. Deleting an item also removes its image and embedding and marks references in outfits and history.

## Local safety
- Backend binds `127.0.0.1`; CORS allows only the exact frontend origin.
- With no authentication, also check the `Host` header and the `Origin` of writes, to limit DNS rebinding and cross-site requests.
- Uploads: allow-list JPEG, PNG and WebP by content, cap bytes and decoded pixels, decode fully, re-encode and strip EXIF (including GPS).
- Dataset paths are resolved and shown before a read-only scan. Deletion is confined to the data directory.
- Logs contain ids and error codes, not image content or preference text.

## Jobs
Inference and embedding run in an in-process worker queue with persisted states; jobs found running at startup are marked interrupted. Training is a separate command-line process.

## ML plan
1. Deterministic: dominant colours (clustering in CIELAB), rule engine for occasion, season and compatibility.
2. Original model: category plus multi-label attributes on Fashionpedia crops. Compare a small network trained from scratch with a fine-tuned MobileNetV3 baseline (weights downloaded once at setup, terms recorded).
3. Embeddings from that model for similar items (brute-force cosine).
4. Extensions: detection/segmentation, Polyvore compatibility.

## Startup (to be implemented in Phase 1)
```
# backend
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
# frontend
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```

## Supplied UI snippets: review
Integrated in Phase 1; 21st.dev lists them as MIT. The table records the pre-integration review.

| Component | Findings | Required changes |
|---|---|---|
| Liquid Metal Button | No `type`, disabled state or visible focus (`outline: none`); no explicit WebGL fallback; animates regardless of reduced motion; fixed 142 px width; keyboard clicks place the ripple wrongly | Fix all; install `@paper-design/shaders`, `lucide-react` |
| Mercury Upload | Invents progress when `progress` is omitted; says "Uploaded"; single file only; no `accept`; needs `framer-motion`, which the master prompt does not list; `enableSound` defaults to true (helpers are stubs) | Always pass real or stage-based progress (needs an indeterminate mode), reword, add multi-file, sound off |
| Glass Logo Button | Children are screen-reader-only; large default size | Visible label, smaller size |
| Pendulum Wipe Hero | Default charm loads from the 21st.dev CDN; fonts embedded as base64 with no stated licence | Local charm; verify or replace fonts; landing page only |
| Strobe Diva Footer | Default figure loads from the 21st.dev CDN; social links are generic | `figure={null}`; remove links; landing page only |

## As built (Phase 8)
- **Frontend:** one lazily loaded page per area in `src/features`; types generated from OpenAPI.
- **Backend:** routers `routes` (datasets, images), `analysis` (single box), `garments` (batch), `style_routes`,
  `wardrobe`, `history` (history, favorites, privacy). Routers read and write JSON through `storage.write_json`;
  there is no separate repository class, so that would be the first step before adding a database.
- **ML:** `train` (classifier), `detect` (Mask R-CNN), `inference`; imported by the backend only when used.
- **Jobs:** batch analysis and dataset scans run in threads; training is a separate process.
- **Uploads:** JPEG, PNG or WebP, up to 15 MB and 40 megapixels, re-encoded without metadata.
