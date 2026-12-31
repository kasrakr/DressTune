# Training

Run from the `ml` folder with the backend's virtual environment. For an NVIDIA GPU, install the CUDA build of
torch and torchvision first, using the command from https://pytorch.org/get-started/locally/, then:

```bash
pip install -r requirements.txt
python -c "import torch; print(torch.cuda.is_available())"
python -m dresstune_ml.train --root <Fashionpedia> --smoke
# from-scratch baseline, then the fine-tuned model, on the same subset
python -m dresstune_ml.train --root <Fashionpedia> --arch small --no-pretrained --limit 4000 --run baseline
python -m dresstune_ml.train --root <Fashionpedia> --limit 4000 --run mobilenet
# full run (6 GB VRAM: keep batch size 32, lower it if memory runs out)
python -m dresstune_ml.train --root <Fashionpedia> --run full
# continue an interrupted run (same --root, --limit and settings)
python -m dresstune_ml.train --root <Fashionpedia> --resume <run>/last.pt
```
On Windows, add `--workers 0` if data loading fails or memory runs short.

- **Splits:** official train is divided 90/10 into train and dev by perceptual hash; dev picks the checkpoint,
  thresholds and temperature. Official val is the final test. Test-split images have no public labels.
- **Leakage:** train images whose perceptual hash matches a test image are dropped. Near-duplicates with a
  different hash are not detected.
- **Imbalance:** inverse square-root category weights; attribute positive weights capped at 20.
- **Unknown labels:** garments with no attributes are excluded from the attribute loss and metrics. Within
  annotated garments, an absent attribute is treated as negative, which is an approximation.
- **Outputs** in `~/.dresstune/models/fashionpedia/<run>/`: `best.pt`, `last.pt`, `config.json`, `metrics.json`
  (per-class results, confusion matrix, majority-class baseline). The app loads the newest non-smoke run.
- `--pretrained` downloads torchvision's ImageNet weights once.

## Tuning options
`--arch mobilenet|efficientnet|convnext`, `--image-size 320`, `--attr-loss asl`, `--attr-weight`,
`--warmup-epochs`, `--patience`, `--no-cache-crops`.
Crops are cached in `~/.dresstune/cache/crops` (safe to delete; several GB may be needed for a full run).
Each image size has its own cache. Compare runs by `best_dev_score`, not by the official-val results.

## Detector (instance segmentation)
```bash
python -m dresstune_ml.detect --root <Fashionpedia> --smoke --device cuda
python -m dresstune_ml.detect --root <Fashionpedia> --limit 8000 --run maskrcnn-8k --device cuda
python -m dresstune_ml.detect --root <Fashionpedia> --resume <run>/last.pt --limit 8000 --device cuda
```
Mask R-CNN (ResNet-50 FPN), COCO-pretrained, fine-tuned on the 27 main categories. Defaults: 640 px, batch 2.
`metrics.json` holds box and mask AP on official val. There is no model selection: the last epoch is kept.
`last.pt` is saved every 1000 steps; resuming repeats the unfinished epoch.
The app loads the newest non-smoke run in `~/.dresstune/models/detector/`.

**Task choice.** Fashionpedia has per-garment masks (polygons or RLE), so instance segmentation is valid.
Garment parts are excluded. DeepFashion2 is not used: its files and terms have not been reviewed.
**Limits.** Occlusion, poor light, unusual poses, small items, blur, cropping and low resolution all reduce quality.

## Outfit compatibility (Polyvore)
Download the authors' dataset from https://huggingface.co/datasets/mvasil/polyvore-outfits outside this repo (access request required). Its images are in Parquet files. Then:
```bash
python -m dresstune_ml.polyvore_images --root <polyvore_outfits>
python -m dresstune_ml.polyvore --root <polyvore_outfits> --classifier ~/.dresstune/models/fashionpedia/<run>/best.pt --device cuda
```
Defaults: disjoint split, frozen classifier features (cached), 2-layer set Transformer, one-cycle schedule, early
stopping on validation. `metrics.json` reports test compatibility AUC and fill-in-the-blank against a cosine baseline.
Use the model only if it beats the baseline.
On the disjoint split, training items that also appear in valid or test are removed (`--keep-shared` keeps them).
`--encoder imagenet` trains on ImageNet ConvNeXt-Tiny features instead. The app loads the newest run in
`~/.dresstune/models/polyvore/`, whichever encoder it used, so compare runs by `best_valid` first. An ImageNet run
also needs torchvision's weights on this computer (training downloads them); the app does not download them.
