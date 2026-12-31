import json, uuid
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import APIRouter, HTTPException
from PIL import Image
from pydantic import BaseModel, Field

from . import style
from .garments import ImageResult
from .storage import write_json


class Swatch(BaseModel):
    hex: str
    share: float


class Context(BaseModel):
    occasion: str = Field("casual day", max_length=60)
    season: Literal["spring", "summer", "autumn", "winter"] = "spring"
    temperature: float | None = Field(None, ge=-50, le=55)


class Item(BaseModel):
    image_id: uuid.UUID
    category: str = Field(max_length=60)
    attributes: list[str] = Field(default_factory=list, max_length=20)
    colors: list[str] = Field(default_factory=list, max_length=4)
    height: float | None = None
    edited: bool = False


class Preferences(BaseModel):
    fit: Literal["no preference", "loose", "regular", "tight"] = "no preference"
    warmth: Literal["cold", "neutral", "warm"] = "neutral"
    colors: list[str] = Field(default_factory=list, max_length=12)
    avoid: dict[str, list[str]] = {}
    disliked_colors: list[str] = Field(default_factory=list, max_length=12)
    types: list[str] = []
    occasions: list[str] = []
    seasons: list[str] = []
    style_tags: list[str] = []
    ignored: list[str] = []
    context: Context = Context()
    outfit: dict[str, Item] = {}  # ticked garments, by garment id


class AssessRequest(BaseModel):
    items: list[Item] = Field(min_length=1, max_length=12)
    context: Context


class Check(BaseModel):
    key: str
    ok: bool
    criterion: str
    evidence: str


class Advice(BaseModel):
    text: str
    because: str


class Learned(BaseModel):
    run: str
    score: float
    beats: float
    weakest: str | None = None


class Report(BaseModel):
    method: str
    facts: list[str]
    silhouette: list[str]
    passed: int
    total: int
    checks: list[Check]
    advice: list[Advice]
    learned: Learned | None = None


def build_style_router(data_dir: Path) -> APIRouter:
    router = APIRouter(prefix="/api/v1")
    prefs_path = data_dir / "style.json"
    analysis = lambda image_id: data_dir / "analyses" / f"{image_id.hex}.json"

    def load() -> Preferences:
        return Preferences.model_validate_json(prefs_path.read_text("utf-8")) if prefs_path.is_file() else Preferences()

    def result(image_id: uuid.UUID) -> ImageResult:
        if not analysis(image_id).is_file():
            raise HTTPException(404, "This photo has no analysis")
        return ImageResult.model_validate_json(analysis(image_id).read_text("utf-8"))

    @router.get("/results", response_model=list[ImageResult])
    def results():
        newest = sorted((data_dir / "analyses").glob("*.json"), key=lambda p: -p.stat().st_mtime)
        return [json.loads(p.read_text("utf-8")) for p in newest]

    @router.delete("/images/{image_id}/garments/{garment_id}", status_code=204)
    def remove(image_id: uuid.UUID, garment_id: uuid.UUID):
        found = result(image_id)
        found.garments = [g for g in found.garments if g.id != garment_id.hex]
        write_json(analysis(image_id), found.model_dump())

    @router.get("/images/{image_id}/garments/{garment_id}/colors", response_model=list[Swatch])
    def colors(image_id: uuid.UUID, garment_id: uuid.UUID):
        garment = next((g for g in result(image_id).garments if g.id == garment_id.hex), None)
        if not garment:
            raise HTTPException(404, "No such garment")
        with Image.open(data_dir / "images" / f"{image_id.hex}.jpg") as im:
            image = im.convert("RGB")
        mask_path = data_dir / "overlays" / image_id.hex / f"{garment_id.hex}-mask.png"
        mask = np.asarray(Image.open(mask_path).getchannel("A")) > 0 if mask_path.is_file() else None
        return style.palette(image, mask)

    @router.get("/style/preferences", response_model=Preferences)
    def preferences():
        return load()

    @router.put("/style/preferences", response_model=Preferences)
    def save(prefs: Preferences):
        write_json(prefs_path, prefs.model_dump(mode="json"))
        return prefs

    @router.post("/style/assess", response_model=Report)
    def assess(req: AssessRequest):
        import re

        if any(not re.fullmatch(r"#[0-9a-fA-F]{6}", c) for i in req.items for c in i.colors):
            raise HTTPException(422, "Colours must look like #a1b2c3")
        prefs = load()
        prefs.context = req.context
        write_json(prefs_path, prefs.model_dump(mode="json"))
        items = [i.model_dump(mode="json") | {"role": style.role(i.category)} for i in req.items]
        return style.assess(items, req.context.model_dump(), prefs.model_dump(mode="json"))

    return router
