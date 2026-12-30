# Implementation Roadmap

Each phase starts only when its prompt is given, and is done only when its criteria pass. Every phase ends with a report: files, decisions, commands, test results, limitations, next prompt.

| Phase | Scope | Acceptance criteria |
|---|---|---|
| 1 Foundation | Frontend shell, FastAPI health and config, type generation, design tokens, themes, tests | Both processes start; health shown in UI; bind, CORS, Host checks tested; build, lint, tests pass |
| 2 Datasets and ingestion | Fashionpedia registration, validation, preview, single-image import | Reproducible manifest; missing and corrupt files reported; fixture tests pass |
| 3 Wardrobe and colour (5, 1) | Wardrobe CRUD, crop selection, palette editing | Data survives restart; palette tested on synthetic images; limitations visible |
| 4 First model (4, 10) | Dataset card, validation, baseline and fine-tune, inference | Reproducible from config and seed; real metrics per class in manifest; leakage test passes; app works without checkpoint |
| 5 Outfits (6, 2, 3) | Builder, rule engine | Every assessment lists its rules; rules unit-tested; context is user-selected |
| 6 Personalization (7, 8, 13) | Profile, feedback, history, favourites | Feedback changes ranking predictably; reset works; history deletable |
| 7 Discovery (12, 9) | Embeddings, similar items, comparison | Retrieval tested; deleted items never returned; comparison shows concrete differences |
| 8 Polish and offline | Landing page, supplied components, accessibility | Core flows pass with network off; keyboard and reduced-motion checks; no remote asset requests |

Extensions after the MVP: garment detection/segmentation, Polyvore compatibility, FashionIQ retrieval, external evaluations.

## Decisions
- UI language: English only for now.
- Hardware: RTX 3050 Laptop (6 GB VRAM), 12 GB RAM. Phase 4 starts with small batches and mixed precision.

## Status
Phases 1 to 3 built (Phase 3: clothing recognition; no real-data training results yet). Still open from the earlier plan: export, delete-all and multi-image batch (schedule with Phase 3 or later).
