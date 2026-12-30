"""Batch analysis: detect garments, describe each crop, store one result per photo."""
import json, shutil, threading, uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from PIL import Image, ImageStat
from pydantic import BaseModel, Field

from .analysis import Guess, find_checkpoint
from .history import record
from .routes import Job
from .storage import write_json


class Garment(BaseModel):
    id: str
    category: str
    confidence: float
    box: list[float] | None = None  # x, y, width, height as fractions of the image
    has_mask: bool = False
    detector_category: str | None = None
    detector_score: float | None = None
    attributes: list[Guess] = []
    notes: list[str] = []


class ImageResult(BaseModel):
    image_id: str
    width: int
    height: int
    garments: list[Garment]
    notes: list[str]
    classifier_run: str
    detector_run: str | None


class BatchRequest(BaseModel):
    image_ids: list[uuid.UUID] = Field(min_length=1, max_length=20)


def normalize(box, width, height):
    """Pixel corners to clamped [x, y, w, h] fractions."""
    x0, x1 = (min(max(v / width, 0), 1) for v in (box[0], box[2]))
    y0, y1 = (min(max(v / height, 0), 1) for v in (box[1], box[3]))
    return [x0, y0, x1 - x0, y1 - y0]


def find_detector(data_dir: Path):
    runs = (data_dir / "models" / "detector").glob("*/best.pt")
    return max(runs, key=lambda p: (not p.parent.name.endswith("-smoke"), p.stat().st_mtime), default=None)


def analyze_image(path: Path, image_id: str, classifier, detector, overlays: Path, names: tuple) -> ImageResult:
    with Image.open(path) as im:
        image = im.convert("RGB")
    w, h = image.size
    notes = []
    if min(w, h) < 400:
        notes.append("Low resolution: small details may be missed.")
    if ImageStat.Stat(image.convert("L")).mean[0] < 60:
        notes.append("Dark photo: colours and details are less reliable.")
    if detector:
        found = detector.predict(image)
        if not found:
            notes.append("No garment was found with enough confidence. Occlusion, unusual poses, blur or cropping can cause this.")
    else:
        found = [None]
        notes.append("No detector is trained, so the whole photo was classified as one item. There are no boxes or masks.")
    shutil.rmtree(overlays, ignore_errors=True)
    overlays.mkdir(parents=True)
    garments = []
    for n, d in enumerate(found):
        g = uuid.uuid4().hex
        crop, extra = image, []
        if d:
            x0, y0, x1, y1 = (int(v) for v in d["box"])
            crop = image.crop((x0, y0, max(x1, x0 + 1), max(y1, y0 + 1)))
            color = Image.new("RGBA", image.size, (43, 70, 200, 0))
            color.putalpha(Image.fromarray((d["mask"] * 115).astype("uint8")))
            color.save(overlays / f"{g}-mask.png")
            if d["score"] < 0.7:
                extra.append("Low detection confidence.")
            if (x1 - x0) * (y1 - y0) < 0.02 * w * h:
                extra.append("Small in the photo, so less reliable.")
        result = classifier.predict(crop)
        cam = Image.new("RGBA", crop.size, (230, 60, 30, 0))
        cam.putalpha(classifier.grad_cam(crop).point(lambda v: int(v * 0.6)))
        layer = Image.new("RGBA", image.size)
        layer.paste(cam, (int(d["box"][0]), int(d["box"][1])) if d else (0, 0))
        layer.save(overlays / f"{g}-cam.png")
        top = result["categories"][0]
        if d and top["name"] != d["category"]:
            extra.append(f"Uncertain: the detector says {d['category']}, the classifier says {top['name']}.")
        garments.append(Garment(id=g, category=top["name"], confidence=top["confidence"], attributes=result["attributes"],
                                box=normalize(d["box"], w, h) if d else None, has_mask=bool(d),
                                detector_category=d["category"] if d else None, detector_score=d["score"] if d else None, notes=extra))
    return ImageResult(image_id=image_id, width=w, height=h, garments=garments, notes=notes, classifier_run=names[0], detector_run=names[1])


def build_garment_router(data_dir: Path) -> APIRouter:
    router = APIRouter(prefix="/api/v1")
    jobs: dict[str, Job] = {}
    lock = threading.Lock()

    router.busy = lambda: any(j.state == "running" for j in jobs.values())

    def image_file(image_id: uuid.UUID) -> Path:
        path = data_dir / "images" / f"{image_id.hex}.jpg"
        if not path.is_file():
            raise HTTPException(404, "That photo is not stored here")
        return path

    @router.post("/batches", response_model=Job, status_code=202)
    def start(req: BatchRequest):
        paths = [(i.hex, image_file(i)) for i in req.image_ids]
        checkpoint, found = find_checkpoint(data_dir), find_detector(data_dir)
        if not checkpoint:
            raise HTTPException(409, "No trained classifier yet. See ml/README.md.")
        with lock:
            if any(j.state == "running" for j in jobs.values()):
                raise HTTPException(409, "An analysis is already running")
            job = Job(id=uuid.uuid4().hex, state="running", message="Loading models")
            jobs[job.id] = job

        def run():
            try:
                from dresstune_ml.detect import Detector
                from dresstune_ml.inference import Predictor

                classifier = Predictor(checkpoint)
                detector = Detector(found) if found else None
                failed = 0
                for n, (image_id, path) in enumerate(paths):
                    job.progress, job.message = n / len(paths), f"Analysing photo {n + 1} of {len(paths)}"
                    try:
                        result = analyze_image(path, image_id, classifier, detector, data_dir / "overlays" / image_id,
                                               (checkpoint.parent.name, found.parent.name if found else None))
                        write_json(data_dir / "analyses" / f"{image_id}.json", result.model_dump())
                        record(data_dir, "analysis", f"{len(result.garments)} garment(s)", result.model_dump())
                    except Exception:
                        failed += 1
                        (data_dir / "analyses" / f"{image_id}.json").unlink(missing_ok=True)
                job.progress, job.state = 1, "done"
                job.message = f"Finished. {failed} photo(s) failed." if failed else "Finished"
            except Exception as exc:
                job.state, job.message = "failed", f"Analysis failed ({type(exc).__name__}). Check that ml/requirements.txt is installed."

        threading.Thread(target=run, daemon=True).start()
        return job

    @router.get("/batches/{job_id}", response_model=Job)
    def status(job_id: str):
        if job_id not in jobs:
            raise HTTPException(404, "Unknown job")
        return jobs[job_id]

    @router.get("/images/{image_id}/result", response_model=ImageResult)
    def result(image_id: uuid.UUID):
        path = data_dir / "analyses" / f"{image_id.hex}.json"
        if not path.is_file():
            raise HTTPException(404, "This photo has no analysis")
        return json.loads(path.read_text("utf-8"))

    @router.get("/images/{image_id}/file")
    def original(image_id: uuid.UUID):
        return FileResponse(image_file(image_id))

    @router.get("/images/{image_id}/overlays/{garment_id}/{kind}")
    def overlay(image_id: uuid.UUID, garment_id: uuid.UUID, kind: str):
        path = data_dir / "overlays" / image_id.hex / f"{garment_id.hex}-{kind}.png"
        if kind not in ("mask", "cam") or not path.is_file():
            raise HTTPException(404, "No such overlay")
        return FileResponse(path)

    return router
