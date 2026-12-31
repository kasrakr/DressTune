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

## Card: Fashionpedia (selected)
- **Source:** https://fashionpedia.github.io/home/ ; files are linked from https://github.com/cvdfoundation/fashionpedia. Direct download.
- **Obtained:** not yet. The app records folder, version (from the annotation `info`), checksums, fingerprint and validation time in `<data>/datasets/fashionpedia.json`.
- **Licence:** annotations and ontology CC BY 4.0; images are not owned by the project and follow each source platform's terms; API software is licensed separately.
- **Citation:** Jia et al., "Fashionpedia: Ontology, Segmentation, and an Attribute Localization Dataset", ECCV 2020.
- **Splits:** official train and val. The test split has no public annotations and is not read.
- **Limits:** quick scans compare file names and sizes only; deep scans find exact duplicates, not near-duplicates.

### Folder layout (outside this repository)
```
Fashionpedia/
  instances_attributes_train2020.json   (or in annotations/)
  instances_attributes_val2020.json
  train/   (from train2020.zip)
  test/    (from val_test2020.zip; holds the validation images)
```
Adapter status: tested on synthetic files in this layout, not yet on the official download. No other dataset has an adapter.

## Phase 5 decision
Polyvore Outfits, FashionVC and PFE were not downloaded or used: image availability and data terms are still unverified.
Outfit compatibility is therefore rule-based. No listed dataset provides personal colour-season labels, and none are produced.

## Phase 6 decision
FashionIQ was not downloaded or reviewed. Similar items are searched only in the own wardrobe.

## Card: Polyvore Outfits
- **Source:** https://huggingface.co/datasets/mvasil/polyvore-outfits (the authors); format from https://github.com/mvasil/fashion-compatibility. Checked 2026-12-31. This replaces the earlier "unverified" entry.
- **Licence and access:** the card states CC BY 4.0, but also restricts access to academic and non-profit research and says the authors do not own the image or metadata copyrights. Treat as research-only; do not redistribute images or trained weights, or use commercially, without permission. The images are product photos collected from Polyvore, so avoid redistributing them.
- **Citation:** Vasileva et al., "Learning Type-Aware Embeddings for Fashion Compatibility", ECCV 2018.
- **Split:** disjoint by default; the run records how many training items also appear in valid or test. Duplicate photos under different ids are not detected.
- **Bias:** one closed website's users, mostly womenswear product shots; wardrobe crops of worn clothes differ.
- **Status:** not yet run on the real download.
