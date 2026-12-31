import hashlib, io, shutil, threading, uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageOps
from pydantic import BaseModel

from . import datasets as ds
from .history import forget_image
from .storage import write_json

MAX_BYTES, MAX_PIXELS = 15 * 1024 * 1024, 40_000_000


class ScanRequest(BaseModel):
    root: str
    deep: bool = False
    provenance: str = ""


class Job(BaseModel):
    id: str
    state: str  # running | done | failed
    progress: float = 0
    message: str = ""


class StoredImage(BaseModel):
    id: str
    width: int
    height: int


def build_router(data_dir: Path) -> APIRouter:
    router = APIRouter(prefix="/api/v1")
    jobs: dict[str, Job] = {}  # in memory: a restart simply means scanning again
    lock = threading.Lock()
    manifest_path = data_dir / "datasets" / "fashionpedia.json"

    def manifest() -> ds.Manifest:
        if not manifest_path.is_file():
            raise HTTPException(404, "Fashionpedia is not registered yet")
        return ds.Manifest.model_validate_json(manifest_path.read_text("utf-8"))

    @router.get("/datasets", response_model=list[ds.Profile])
    def profiles():
        return ds.PROFILES

    @router.post("/datasets/fashionpedia/scan", response_model=Job, status_code=202)
    def scan(req: ScanRequest):
        root = Path(req.root.strip().strip('"')).expanduser()
        if not root.is_absolute() or not root.is_dir():
            raise HTTPException(400, f"Enter the full path of an existing folder. Not found: {root}")
        with lock:
            if any(j.state == "running" for j in jobs.values()):
                raise HTTPException(409, "A scan is already running")
            job = Job(id=uuid.uuid4().hex, state="running")
            jobs[job.id] = job

        def run():
            def progress(value, message):
                job.progress, job.message = value, message
            try:
                result = ds.scan_fashionpedia(root, req.deep, req.provenance, progress)
                write_json(manifest_path, result.model_dump())
                job.progress, job.state, job.message = 1, "done", "Scan finished"
            except Exception as exc:
                job.state, job.message = "failed", f"Scan failed: {exc}"

        threading.Thread(target=run, daemon=True).start()
        return job

    @router.get("/jobs/{job_id}", response_model=Job)
    def job(job_id: str):
        if job_id not in jobs:
            raise HTTPException(404, "Unknown job")
        return jobs[job_id]

    @router.get("/datasets/fashionpedia", response_model=ds.Manifest)
    def registered():
        return manifest()

    @router.delete("/datasets/fashionpedia", status_code=204)
    def unregister():
        manifest_path.unlink(missing_ok=True)  # the dataset itself is never touched

    @router.get("/datasets/fashionpedia/samples/{index}")
    def sample(index: int):
        m = manifest()
        if not 0 <= index < len(m.samples):
            raise HTTPException(404, "No such sample")
        path = ds.inside(Path(m.root), m.samples[index]["path"])
        if not path or not path.is_file():
            raise HTTPException(404, "The image is no longer there. Scan the folder again.")
        return FileResponse(path)

    @router.post("/images", response_model=StoredImage, status_code=201)
    def upload(file: UploadFile):
        raw = file.file.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise HTTPException(413, "The image is larger than 15 MB")
        try:
            im = Image.open(io.BytesIO(raw), formats=["JPEG", "PNG", "WEBP"])
            if im.width * im.height > MAX_PIXELS:
                raise ValueError("too many pixels")
            im = ImageOps.exif_transpose(im).convert("RGB")
        except Exception:
            raise HTTPException(415, "Use a readable JPEG, PNG or WebP image under 40 megapixels")
        folder = data_dir / "images"
        folder.mkdir(parents=True, exist_ok=True)
        clean = Image.new("RGB", im.size)  # drops EXIF, GPS and other metadata
        clean.paste(im)
        # same pixels, same id: uploading a photo again does not create a second copy
        image_id = uuid.UUID(bytes=hashlib.sha256(f"{clean.size}".encode() + clean.tobytes()).digest()[:16]).hex
        clean.save(folder / f"{image_id}.jpg", quality=92)
        return StoredImage(id=image_id, width=im.width, height=im.height)

    @router.get("/images/{image_id}/thumbnail")
    def thumbnail(image_id: uuid.UUID):
        source, small = data_dir / "images" / f"{image_id.hex}.jpg", data_dir / "thumbnails" / f"{image_id.hex}.jpg"
        if not source.is_file():
            raise HTTPException(404, "That photo is not stored here")
        if not small.is_file():
            small.parent.mkdir(parents=True, exist_ok=True)
            with Image.open(source) as im:
                im.thumbnail((256, 256))
                im.save(small, quality=85)
        return FileResponse(small)

    @router.delete("/images/{image_id}", status_code=204)
    def delete_image(image_id: uuid.UUID):
        (data_dir / "images" / f"{image_id.hex}.jpg").unlink(missing_ok=True)
        (data_dir / "analyses" / f"{image_id.hex}.json").unlink(missing_ok=True)
        forget_image(data_dir, image_id.hex)
        (data_dir / "thumbnails" / f"{image_id.hex}.jpg").unlink(missing_ok=True)
        shutil.rmtree(data_dir / "overlays" / image_id.hex, ignore_errors=True)

    router.busy = lambda: any(j.state == "running" for j in jobs.values())
    return router
