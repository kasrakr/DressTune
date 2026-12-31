# DressTune

A local-first application that analyses clothing in your photos and helps you plan outfits. Model outputs are
estimates; outfit assessments are adjustable rules, not fashion facts.

## Features
| # | Feature | Status | How it works |
|---|---|---|---|
| 1 | Personal Color Analysis | **Partial** | Garment colour swatches, correction, saved colours. No portrait-based personal palette |
| 2 | Occasion-Based Analysis | Working | Rules and your own dress-code list |
| 3 | Seasonal Styling | Working | Rules on your selected season or temperature; no weather service |
| 4 | Silhouette Analysis | Working | Predicted cut, length and fit; photo proportions |
| 5 | Digital Wardrobe | Working | Local files; predictions marked until confirmed |
| 6 | Outfit Builder | Working | Conflict rules with override; rule-based assessment |
| 7 | Personal Style Profile | Working | Only what you enter |
| 8 | Adaptive Recommendations | Working | Rules, profile and feedback weights; no learned ranking |
| 9 | Before/After Comparison | Working | Two saved outfits; no generated images |
| 10 | Visual Explanations | Working | Boxes, masks, Grad-CAM (coarse, not proof of reasoning) |
| 11 | Multi-Image Analysis | Working | Up to 20 photos, kept separate |
| 12 | Similar Item Discovery | Working | Your wardrobe only: model features, category, colour |
| 13 | Style History & Favorites | Working | Reopen, search, filter, folders |
| 14 | Privacy Controls | Working | Storage view and confirmed deletion; no export |

Recognition and detection need models you train yourself; none are in the repository.

**Not part of this version:** Virtual Try-On and AI Stylist Chat. There is **no database, authentication,
authorization, Docker or cloud deployment**.

## Screenshots
_Placeholders, to be added: welcome page, Photos with overlays, Wardrobe, Builder, History, Privacy._

## Setup
Requires Python 3.11+, Node 22+ and Git. An NVIDIA GPU is optional but strongly advised for training.

Windows (PowerShell), terminal 1:
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126   # NVIDIA GPU; skip for CPU
pip install -r backend\requirements.txt -r ml\requirements.txt
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```
macOS or Linux, terminal 1:
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt -r ml/requirements.txt
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```
Terminal 2 (all systems): `npm --prefix frontend install`, then `npm --prefix frontend run dev`.
Open http://127.0.0.1:5173. After installation and model downloads the app needs no network.

## Datasets
Keep datasets outside this repository. Read [licensing cautions](docs/DATASETS_AND_LICENSING.md) first; code,
annotation and image rights differ. Fashionpedia is configured on the Datasets page with the full folder path.

| Dataset | Status here | Downloaded and used | Caution |
|---|---|---|---|
| [Fashionpedia](https://fashionpedia.github.io/home/) | Supported | Yes: classifier and detector | Annotations CC BY 4.0; images keep source terms |
| [Polyvore Outfits](https://huggingface.co/datasets/mvasil/polyvore-outfits) | Loader and model, tested on synthetic files | No | Research-only access; card also states CC BY 4.0 |
| [DeepFashion2](https://github.com/switchablenorms/DeepFashion2) | Not implemented | No | Blocked by access request; rights unverified |
| [FashionVC](https://github.com/wangyu-ustc/PairFashionExplanation) | Not implemented | No | Not reviewed |
| [FashionIQ](https://github.com/XiaoxiaoGuo/fashion-iq) | Postponed (not in this code) | No | CDLA variant unstated; image rights unverified |
| [PFE](https://github.com/wangyu-ustc/PairFashionExplanation) | Not implemented | No | Weak, GPT-assisted labels; not reviewed |
| [A100](https://github.com/AemikaChow/AiDLab-fAshIon-Data) | Not evaluated | No | Academic use; needs a compatibility model |
| [FashionStyle14](https://esslab.jp/~ess/en/data/fashionstyle14/) | Not evaluated | No | Japanese-style domain; no style classifier here |

## Models
From `ml/` (full options in [ml/README.md](ml/README.md)):
```bash
python -m dresstune_ml.train  --root <Fashionpedia> --smoke
python -m dresstune_ml.train  --root <Fashionpedia> --arch convnext --lr 1e-4 --run convnext-full
python -m dresstune_ml.detect --root <Fashionpedia> --limit 8000 --run maskrcnn-8k
```
Each run writes `config.json`, `metrics.json` (the evaluation) and checkpoints under
`~/.dresstune/models/`. `--resume <run>/last.pt` continues a run. The app loads the newest non-smoke run
automatically; set `DRESSTUNE_CHECKPOINT` to pin a classifier. Inference happens in the app, on GPU if available.

Results reported by the project owner (official Fashionpedia validation; not reproduced elsewhere):

| Run | Result |
|---|---|
| `convnext-full` | category accuracy 0.905, macro F1 0.79; attribute macro F1 0.34, mAP 0.40 |
| `maskrcnn-8k` (8k images) | box AP 0.36, mask AP 0.34 |

## Data, backup and deletion
Everything is in `~/.dresstune` (change with `DRESSTUNE_DATA_DIR`): photos, results, wardrobe, outfits,
history, preferences, thumbnails and models. **Backup:** stop the backend and copy that folder.
**Delete:** use the Privacy page; datasets are never touched and models only if you choose.
Files are not encrypted.

## Hardware
- Trained successfully on an RTX 3050 Laptop (6 GB VRAM) with 12 GB RAM: classifier batch 32 (about 16 minutes
  per epoch on the full data), detector batch 2.
- Low memory: `--batch-size 16` (classifier) or `1 --lr 0.0025` (detector), and `--workers 0`.
- CPU inference works but is slower. CPU training of the full models is not practical. Inference memory and
  latency have not been measured.

## Known limitations
- Attributes are weak, especially rare ones; accessories have none. Treat them as suggestions.
- The detector can miss or invent items, and only knows Fashionpedia's categories (no phones, for example).
- Compatibility is rule-based until you train the Polyvore model (Builder only). Grad-CAM is coarse.
- Models are loaded again for each batch analysis, so it has a start-up delay.
- Data export is not implemented. English only.

## Development checks
```bash
cd backend && python -m pytest
cd ml && python -m pytest
npm --prefix frontend test && npm --prefix frontend run build     # build includes the type check
python scripts/export_openapi.py && npm --prefix frontend run types   # after API changes
```
No JavaScript linter is configured. See [architecture](docs/ARCHITECTURE.md) and [third-party notices](THIRD_PARTY_NOTICES.md).
