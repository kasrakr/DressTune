"""Local inference. torch is imported only when a model is actually used."""
import os, sys, uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException
from PIL import Image
from pydantic import BaseModel, Field

from .history import record

sys.path.append(str(Path(__file__).parents[2] / "ml"))


class Box(BaseModel):
    """Fractions of the image width and height."""
    x: float = Field(0, ge=0, le=1)
    y: float = Field(0, ge=0, le=1)
    width: float = Field(1, gt=0, le=1)
    height: float = Field(1, gt=0, le=1)


class Guess(BaseModel):
    name: str
    confidence: float


class Analysis(BaseModel):
    categories: list[Guess]
    attributes: list[Guess]
    run: str
    smoke: bool
    device: str


def find_checkpoint(data_dir: Path) -> Path | None:
    if override := os.environ.get("DRESSTUNE_CHECKPOINT"):
        return Path(override) if Path(override).is_file() else None
    runs = (data_dir / "models" / "fashionpedia").glob("*/best.pt")
    # a smoke run never replaces a real one
    return max(runs, key=lambda p: (not p.parent.name.endswith("-smoke"), p.stat().st_mtime), default=None)


def build_analysis_router(data_dir: Path) -> APIRouter:
    router = APIRouter(prefix="/api/v1")
    cache: dict = {}

    @router.post("/images/{image_id}/analyze", response_model=Analysis)
    def analyze(image_id: uuid.UUID, box: Box):
        image = data_dir / "images" / f"{image_id.hex}.jpg"
        if not image.is_file():
            raise HTTPException(404, "Import the photo first")
        checkpoint = find_checkpoint(data_dir)
        if not checkpoint:
            raise HTTPException(409, "No trained model yet. See ml/README.md.")
        try:
            from dresstune_ml.inference import Predictor

            key = (checkpoint, checkpoint.stat().st_mtime)
            if key not in cache:
                cache.clear()
                cache[key] = Predictor(checkpoint)
            model = cache[key]
            with Image.open(image) as im:
                w, h = im.size
                left, top = int(box.x * w), int(box.y * h)
                crop = im.crop((left, top, max(left + 1, int(min(box.x + box.width, 1) * w)), max(top + 1, int(min(box.y + box.height, 1) * h))))
            result = model.predict(crop)
        except ImportError:
            raise HTTPException(503, "PyTorch is not installed. Run: pip install -r ml/requirements.txt")
        except Exception as exc:
            raise HTTPException(500, f"The model could not analyse this photo ({type(exc).__name__})")
        best = result["categories"][0]
        # one record per photo and region, so repeating an analysis does not pile up entries
        record(data_dir, "analysis", f"Single item: {best['name']}", {
            "image_id": image_id.hex, "width": w, "height": h, "classifier_run": checkpoint.parent.name, "detector_run": None,
            "garments": [{"id": "selection", "category": best["name"], "confidence": best["confidence"],
                          "box": [box.x, box.y, min(box.width, 1 - box.x), min(box.height, 1 - box.y)], "attributes": result["attributes"]}],
        }, ref=f"{image_id.hex}:{box.model_dump_json()}")
        return Analysis(**result, run=checkpoint.parent.name, smoke=checkpoint.parent.name.endswith("-smoke"), device=model.device.type)

    return router
