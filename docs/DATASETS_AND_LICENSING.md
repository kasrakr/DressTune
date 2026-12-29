# Datasets and Licensing

No dataset has been downloaded, validated or integrated. "Checked" means the publisher's page or search excerpt was read on 2026-12-29. This is not legal advice.

| Dataset | Role | Terms status |
|---|---|---|
| Fashionpedia | Primary: categories, attributes, parts, masks | **Checked:** annotations, ontology and website CC BY 4.0; images are not owned by the project and follow each source's terms ([terms](https://fashionpedia.github.io/home/data_license.html)); software has a separate licence |
| Polyvore Outfits | Compatibility and completion (extension) | **Unverified.** No data or image licence found. Original image URLs are reported dead ([related repo](https://github.com/xthan/polyvore-dataset)); [split and metadata source](https://github.com/mvasil/fashion-compatibility) |
| DeepFashion2 | Optional robustness | **Unverified.** A form is required for the archive password ([repo](https://github.com/switchablenorms/DeepFashion2)). The DeepFashion (v1) agreement is a different dataset's |
| FashionVC | Optional top/bottom pairs | Not checked |
| FashionIQ | Optional relative-text retrieval, not compatibility | Not checked (CDLA reported in the project brief) |
| PFE | Optional weak explanation supervision (GPT-3.5 assisted) | Not checked |
| A100 | Evaluation only, never training or tuning | Not checked (academic-only reported in the brief) |
| FashionStyle14 | Optional external style evaluation; Japanese-style scope | Not checked |
| Cleaned Maryland | Optional Polyvore derivative | Not checked (academic-only reported in the brief) |

Until resolved, unverified or unchecked data is not redistributed, shown as sample images, or used commercially.

## Dataset card (required before use)
Canonical URL, version and date obtained, location, file inventory and checksums, annotation schema, split definition, licence and terms, image provenance, permitted use, citation, limitations. Mirrors are recorded and reviewed separately.

## Leakage controls
- Fashionpedia: split by image, never by crop; keep the official validation set untouched; check near-duplicates across splits with perceptual hashes.
- Polyvore: prefer the disjoint split; audit shared items and duplicate images.
- Never mix FashionVC, Maryland and Polyvore splits without item-level deduplication.
- Fix seeds, store split files, tune only on validation data.
- User images are never used for training without an explicit, separate action.

## Bias and limits
Online fashion data over-represents some cultures, styles, photo conditions and body presentations. Popularity or curation is not proof that an outfit is good.
