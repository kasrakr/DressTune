"""History, favorites and privacy controls. Every deletion is confined to the app's data folder."""
import json, os, uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .storage import write_json

KEY = r"^(history|wardrobe|outfit):[0-9a-f]{32}$"
# category -> (paths inside the data folder, what it holds)
CATEGORIES = {
    "images": (["images"], "Imported photos, saved without camera metadata"),
    "analyses": (["analyses"], "Detected garments for each photo"),
    "overlays": (["overlays"], "Generated masks and heatmaps"),
    "wardrobe": (["wardrobe"], "Wardrobe items and their cropped pictures"),
    "outfits": (["outfits"], "Saved outfits"),
    "history": (["history", "favorites.json"], "History records and favorites"),
    "preferences": (["style.json", "feedback.json"], "Preferences, ticked pieces and likes"),
    "indexes": (["indexes"], "Similarity index"),
    "thumbnails": (["thumbnails"], "Small copies of your photos for lists"),
    "cache": (["cache"], "Training crop cache made from dataset photos"),
    "datasets": (["datasets"], "Dataset registrations (the datasets themselves stay where they are)"),
    "models": (["models"], "Trained model checkpoints (protected)"),
}
DERIVED = ["overlays", "indexes", "thumbnails", "cache"]
USER_DATA = [c for c in CATEGORIES if c not in ("cache", "models")]


def record(data_dir: Path, kind: str, title: str, payload: dict, ref: str | None = None, created: str | None = None):
    """A ref gives one record per thing (saving an outfit twice updates it)."""
    record_id = uuid.uuid5(uuid.NAMESPACE_OID, f"{kind}:{ref}").hex if ref else uuid.uuid4().hex
    write_json(data_dir / "history" / f"{record_id}.json",
               {"schema_version": 1, "id": record_id, "kind": kind, "title": title,
                "created": created or datetime.now(timezone.utc).isoformat(), "payload": payload})


def is_link(path: Path) -> bool:
    return path.is_symlink() or getattr(os.path, "isjunction", lambda _: False)(path)


def safe_delete(root: Path, path: Path, failed: list[str]) -> int:
    """Removes files under root only. Links are removed themselves, never followed."""
    root = root.resolve()
    real_parent = path.parent.resolve()
    if path == root or not (real_parent == root or real_parent.is_relative_to(root)):
        failed.append(f"{path}: outside the data folder, not touched")
        return 0
    if not path.exists() and not is_link(path):
        return 0
    try:
        if is_link(path):
            os.rmdir(path) if os.name == "nt" and path.is_dir() else path.unlink()
            return 1
        if path.is_dir():
            count = sum(safe_delete(root, child, failed) for child in list(path.iterdir()))
            if not any(path.iterdir()):
                path.rmdir()
            return count
        path.unlink()
        return 1
    except OSError as exc:
        failed.append(f"{path}: {exc.strerror or type(exc).__name__}")
        return 0


def measure(path: Path) -> tuple[int, int]:
    if is_link(path) or not path.exists():
        return 0, 0
    if path.is_file():
        return 1, path.stat().st_size
    sizes = [measure(child) for child in path.iterdir()]
    return sum(s[0] for s in sizes), sum(s[1] for s in sizes)


def forget_image(data_dir: Path, image_id: str):
    for file in (data_dir / "history").glob("*.json"):
        try:
            if json.loads(file.read_text("utf-8"))["payload"].get("image_id") == image_id:
                file.unlink()
        except (ValueError, KeyError, OSError):
            continue


class Entry(BaseModel):
    key: str
    kind: str
    title: str
    created: str
    favorite: bool = False
    folder: str = ""
    models: str = ""
    missing: list[str] = []
    payload: dict = {}


class Mark(BaseModel):
    key: str = Field(pattern=KEY)
    favorite: bool
    folder: str = Field("", max_length=40)


class Category(BaseModel):
    id: str
    description: str
    path: str
    files: int
    bytes: int


class Privacy(BaseModel):
    data_dir: str
    categories: list[Category]


class Wipe(BaseModel):
    target: Literal["derived", "all", "history", "preferences"]
    confirm: str
    include_models: bool = False


class Removed(BaseModel):
    deleted: int
    failed: list[str]


def build_history_router(data_dir: Path, busy: Callable[[], bool]) -> APIRouter:
    router = APIRouter(prefix="/api/v1")
    favorites_path = data_dir / "favorites.json"

    def load(path: Path, default):
        try:
            return json.loads(path.read_text("utf-8"))
        except (OSError, ValueError):
            return default

    def backfill():
        """Analyses made before history existed are added once."""
        marker = data_dir / "history" / ".backfilled"
        if marker.exists():
            return
        recorded = {(load(f, None) or {}).get("payload", {}).get("image_id") for f in (data_dir / "history").glob("*.json")}
        for file in (data_dir / "analyses").glob("*.json"):
            if (result := load(file, None)) and result["image_id"] not in recorded:
                when = datetime.fromtimestamp(file.stat().st_mtime, timezone.utc).isoformat()
                record(data_dir, "analysis", f"{len(result['garments'])} garment(s)", result, created=when)
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()

    def missing(payload: dict) -> list[str]:
        out = []
        if (image := payload.get("image_id")) and not (data_dir / "images" / f"{image}.jpg").is_file():
            out.append("photo")
        gone = [i for i in payload.get("item_ids", []) if not (data_dir / "wardrobe" / f"{i}.json").is_file()]
        if gone:
            out.append(f"{len(gone)} wardrobe item(s)")
        return out

    @router.get("/history", response_model=list[Entry])
    def history():
        backfill()
        marks, entries = load(favorites_path, {}), []

        def add(key, kind, title, created, payload, models=""):
            mark = marks.get(key, {})
            entries.append(Entry(key=key, kind=kind, title=title, created=created, payload=payload, models=models,
                                 missing=missing(payload), favorite=mark.get("favorite", False), folder=mark.get("folder", "")))

        for file in (data_dir / "history").glob("*.json"):
            r = load(file, None)
            if not r or not {"id", "kind", "title", "created", "payload"} <= r.keys():
                add(f"history:{file.stem}", "unreadable", f"Unreadable record {file.name}", "", {})
                continue
            p = r["payload"]
            models = f"classifier {p['classifier_run']}, detector {p.get('detector_run') or 'none'}" if "classifier_run" in p else ""
            add(f"history:{r['id']}", r["kind"], r["title"], r["created"], p, models)
        for file in (data_dir / "wardrobe").glob("*.json"):
            if i := load(file, None):
                add(f"wardrobe:{i['id']}", "garment", i.get("name") or i["category"], i["created"], {"item_ids": [i["id"]]})
        for file in (data_dir / "outfits").glob("*.json"):
            if o := load(file, None):
                when = datetime.fromtimestamp(file.stat().st_mtime, timezone.utc).isoformat()
                add(f"outfit:{o['id']}", "saved outfit", o["name"], when, {"item_ids": o["item_ids"]})
        return sorted(entries, key=lambda e: e.created, reverse=True)

    @router.put("/favorites", status_code=204)
    def favorite(mark: Mark):
        marks = load(favorites_path, {})
        marks[mark.key] = {"favorite": mark.favorite, "folder": mark.folder}
        if not mark.favorite and not mark.folder:
            marks.pop(mark.key)
        write_json(favorites_path, marks)

    def remove(paths: list[Path]) -> Removed:
        failed: list[str] = []
        return Removed(deleted=sum(safe_delete(data_dir, p, failed) for p in paths), failed=failed)

    @router.delete("/history/{record_id}", response_model=Removed)
    def delete_record(record_id: uuid.UUID):
        marks = load(favorites_path, {})
        if marks.pop(f"history:{record_id.hex}", None):
            write_json(favorites_path, marks)
        return remove([data_dir / "history" / f"{record_id.hex}.json"])

    @router.delete("/analyses/{image_id}", response_model=Removed)
    def delete_analysis(image_id: uuid.UUID):
        forget_image(data_dir, image_id.hex)
        return remove([data_dir / "analyses" / f"{image_id.hex}.json", data_dir / "overlays" / image_id.hex])

    @router.get("/privacy", response_model=Privacy)
    def privacy():
        categories = []
        for name, (parts, description) in CATEGORIES.items():
            sizes = [measure(data_dir / part) for part in parts]
            categories.append(Category(id=name, description=description, path=", ".join(str(data_dir / p) for p in parts),
                                       files=sum(s[0] for s in sizes), bytes=sum(s[1] for s in sizes)))
        return Privacy(data_dir=str(data_dir), categories=categories)

    @router.post("/privacy/wipe", response_model=Removed)
    def wipe(req: Wipe):
        if req.confirm != "DELETE":
            raise HTTPException(400, "Type DELETE to confirm")
        if busy():
            raise HTTPException(409, "Wait for the running analysis or scan to finish")
        if data_dir.resolve() in (Path.home().resolve(), Path(data_dir.resolve().anchor)):
            raise HTTPException(409, "The data folder is your home folder or a drive root, so bulk deletion is disabled")
        names = {"derived": DERIVED, "all": USER_DATA + ["cache"], "history": ["history"], "preferences": ["preferences"]}[req.target]
        if req.target == "all" and req.include_models:
            names = names + ["models"]
        result = remove([data_dir / part for n in names for part in CATEGORIES[n][0]]
                        + list(data_dir.glob("*.tmp")))
        if req.target in ("history", "all"):  # do not recreate what was just deleted
            (data_dir / "history").mkdir(parents=True, exist_ok=True)
            (data_dir / "history" / ".backfilled").touch()
        return result

    return router
