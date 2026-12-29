# Implementation Roadmap

Each phase starts only when its prompt is given, and is done only when its criteria pass. Every phase ends with a report: files, decisions, commands, test results, limitations, next prompt.

| Phase | Scope | Acceptance criteria |
|---|---|---|
| 1 Foundation | Frontend shell, FastAPI health and config, type generation, design tokens, themes, tests | Both processes start; health shown in UI; bind, CORS, Host checks tested; build, lint, tests pass |
| 2 Data and privacy (14, 11) | Repositories, safe upload, batch queue, export and delete | Atomic-write, corrupt-record, bad-file and path-confinement tests pass; EXIF gone; delete leaves no orphan files |
| 3 Wardrobe and colour (5, 1) | Wardrobe CRUD, crop selection, palette editing | Data survives restart; palette tested on synthetic images; limitations visible |
| 4 First model (4, 10) | Dataset card, validation, baseline and fine-tune, inference | Reproducible from config and seed; real metrics per class in manifest; leakage test passes; app works without checkpoint |
| 5 Outfits (6, 2, 3) | Builder, rule engine | Every assessment lists its rules; rules unit-tested; context is user-selected |
| 6 Personalization (7, 8, 13) | Profile, feedback, history, favourites | Feedback changes ranking predictably; reset works; history deletable |
| 7 Discovery (12, 9) | Embeddings, similar items, comparison | Retrieval tested; deleted items never returned; comparison shows concrete differences |
| 8 Polish and offline | Landing page, supplied components, accessibility | Core flows pass with network off; keyboard and reduced-motion checks; no remote asset requests |

Extensions after the MVP: garment detection/segmentation, Polyvore compatibility, FashionIQ retrieval, external evaluations.

## Open questions
- GPU model, VRAM and free disk space (affects Phase 4 size).
- UI language: English, Persian or both (affects layout direction from Phase 1).

## Phase 1 prompt
```text
Execute Phase 1 (Foundation) for DressTune. Read docs/ first. Build the frontend shell
(React, TypeScript, Vite, Tailwind, shadcn conventions, light/dark, reduced motion) and the
FastAPI backend (127.0.0.1, exact-origin CORS, Host/Origin checks, config, error envelope,
health endpoint), generate TypeScript types from OpenAPI, and add tests. No features, ML or
third-party showcase components yet. UI language: <fill in>.
Meet the Phase 1 acceptance criteria, report, and wait for Phase 2.
```
