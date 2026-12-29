# DressTune: Product Scope

DressTune is an independent, local-first application for fashion analysis and outfit recommendation. It analyzes garments and styling choices, never a person's worth, attractiveness, identity or body type.

## Audit result (2026-12-29)
The repository at Phase 0 held one commit with `README.md` (title only) and `LICENSE` (Apache-2.0). There was no code, dependency file, route or asset to preserve. The Apache-2.0 licence covers this project's code only, not datasets, images, model weights or third-party UI snippets.

## Features
Method: **D** = deterministic algorithm or rules, **M** = trained model, **D→M** = rules in the MVP, model later.

| # | Capability | Method | MVP behaviour | Advanced extension |
|---|---|---|---|---|
| **A. Computer vision and visual analysis** |||||
| 1 | Personal Color Analysis | D | Colour-space clustering on a user-selected region, editable swatches, lighting caveat | White-balance reference card |
| 4 | Silhouette Analysis | M + user input | Predicted silhouette/length attributes of a garment, user can correct | Mask-based proportions |
| 10 | Visual Explanations | D + M | Shows the region, attributes, confidence and rules used | Attribution heatmaps |
| 11 | Multi-Image Analysis | D + M | Batch queue, per-image status and summary | Cross-view grouping |
| **B. Outfit and style intelligence** |||||
| 2 | Occasion-Based Analysis | D | User picks the occasion; rules over garment tags | Learned ranking |
| 3 | Seasonal Styling | D | User picks the season; no weather or location | Richer layering rules |
| 6 | Outfit Builder | D→M | Assemble owned items, rule-based assessment | Polyvore-trained compatibility and completion |
| 9 | Before/After Comparison | D | Structured difference between two outfits and their assessments | Model score comparison |
| **C. Personal wardrobe and recommendations** |||||
| 5 | Digital Wardrobe | D + M | CRUD, filters, model-suggested tags the user confirms | Duplicate detection |
| 7 | Personal Style Profile | D | Explicit, editable preferences | Summaries from confirmed history |
| 8 | Adaptive Recommendations | D | Transparent weights from likes and dislikes, resettable | Learned re-ranking |
| 12 | Similar Item Discovery | D + M | Cosine similarity over local embeddings of the user's wardrobe | FashionIQ relative-text retrieval |
| **D. Local experience, history and privacy** |||||
| 13 | Style History & Favorites | D | Local timeline, favourites, delete | Search and export presets |
| 14 | Privacy Controls | D | Show storage paths, export, per-item delete, delete all, EXIF removal | Retention rules |

## MVP
All 14 capabilities in their "MVP behaviour" column, one original PyTorch model (category and attribute classification on garment crops), and no automatic garment detector: the user draws a box around each garment. The MVP must run on CPU with about 8 GB RAM; a GPU is optional and only speeds training. This is a planning assumption until the real hardware is known.

## Claims the product must not make
- Fashionpedia has no outfit-compatibility labels. Rule-based assessments are labelled as rules.
- Fashionpedia has no personal colour-season labels. No seasonal-colour classifier will be built.
- Silhouette analysis describes garment cut, length, proportion and layering. It is not body-type classification.
- Output is separated into Visual Facts, Compatibility Assessment and Personalized Advice.
- Untrained or demo output is labelled as such. No invented metrics or confidence.

## Excluded
- **Deferred:** Virtual Try-On and AI Stylist Chat. No route, screen, model, endpoint or placeholder.
- **Current local-only version:** cloud deployment, hosted storage, remote inference, external AI APIs, runtime network dependencies, authentication, authorization, accounts, any database (including SQLite), Docker, Kubernetes.

## Future ideas (not implemented, no scaffolding)
A server version with a database and accounts.
