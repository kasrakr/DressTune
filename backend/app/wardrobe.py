"""Wardrobe, outfits, feedback, recommendations and similar items. One JSON file per record."""
import itertools, json, uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import numpy as np
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel, Field

from . import style
from .analysis import find_checkpoint
from .garments import ImageResult
from .history import record
from .storage import write_json
from .style_routes import Context, Preferences, Report

MATERIALS = {"leather", "suede", "fur", "shearling", "plastic", "rubber", "feather", "gem", "bone", "ivory", "wood", "metal", "snakeskin", "crocodile"}


class Fields(BaseModel):
    name: str = Field("", max_length=80)
    category: str = Field(max_length=60)
    colors: list[str] = Field(default_factory=list, max_length=4)
    pattern: str = Field("", max_length=60)
    material: str = Field("", max_length=60)
    attributes: list[str] = []
    seasons: list[str] = []
    occasions: list[str] = []
    tags: list[str] = []
    notes: str = Field("", max_length=1000)


class WardrobeItem(Fields):
    schema_version: int = 1
    id: str
    created: str
    source: str  # "analysis" or "image"
    predicted: list[str] = []  # fields still holding an unconfirmed model or pixel estimate


class Outfit(BaseModel):
    schema_version: int = 1
    id: str = ""
    name: str = Field(min_length=1, max_length=80)
    item_ids: list[str] = Field(min_length=1, max_length=12)
    status: Literal["draft", "complete"] = "draft"
    context: Context = Context()
    override: bool = False


class FromGarment(BaseModel):
    image_id: uuid.UUID
    garment_id: uuid.UUID | None = None  # None adds every garment of the photo as one draft outfit


class FromImage(BaseModel):
    image_id: uuid.UUID
    category: str = Field(max_length=60)


class Vote(BaseModel):
    item_ids: list[str] = Field(min_length=1, max_length=12)
    action: Literal["like", "dislike", "save", "skip"]


class Suggestion(BaseModel):
    item_ids: list[str]
    reasons: list[str]
    exploration: bool = False


class Match(BaseModel):
    id: str
    score: float
    reasons: list[str]


class Comparison(BaseModel):
    before: Report
    after: Report
    added: list[str]
    removed: list[str]


class CompareRequest(BaseModel):
    before: str
    after: str


def conflicts(items: list[WardrobeItem]) -> list[str]:
    roles = [style.role(i.category) for i in items]
    out = [f"More than one {r}" for r, limit in (("bottom", 1), ("one-piece", 1), ("shoes", 2)) if roles.count(r) > limit]
    if "one-piece" in roles and "bottom" in roles:
        out.append("A one-piece together with a bottom")
    return out


def as_style(item: WardrobeItem) -> dict:
    attributes = list(dict.fromkeys(item.attributes + ([item.pattern] if item.pattern else [])))
    return {"category": item.category, "attributes": attributes, "colors": item.colors, "edited": "category" not in item.predicted,
            "role": style.role(item.category), "image_id": item.id, "height": None}


def keys(item: WardrobeItem) -> list[str]:
    return [f"type:{item.category}"] + [f"colour:{style.family(c)}" for c in item.colors[:1]] + [f"tag:{t}" for t in item.tags]


def recommend(items: list[WardrobeItem], prefs: dict, context: dict, votes: list[dict], limit: int = 4) -> list[Suggestion]:
    """Rules, then explicit preferences, then feedback weights. No learned ranking."""
    by_role = {r: [i for i in items if style.role(i.category) == r] for r in ("top", "bottom", "one-piece", "outer", "shoes")}
    bases = [(o,) for o in by_role["one-piece"]] + list(itertools.product(by_role["top"], by_role["bottom"]))
    combos = [[*b, *extra] for b in bases[:200] for extra in itertools.product([None, *by_role["outer"][:4]], [None, *by_role["shoes"][:4]])]
    combos = [[i for i in c if i] for c in combos][:2000]

    by_id = {i.id: i for i in items}
    weights: dict[str, float] = {}
    for v in votes:
        step = {"like": 1, "save": 1, "dislike": -1, "skip": -0.25}[v["action"]]
        for key in {k for i in v["item_ids"] if i in by_id for k in keys(by_id[i])}:
            weights[key] = max(-3, min(3, weights.get(key, 0) + step))
    rejected = {frozenset(v["item_ids"]) for v in votes if v["action"] in ("dislike", "skip")}
    liked = {style.family(c) for c in prefs["colors"]}
    disliked = {style.family(c) for c in prefs["disliked_colors"]}

    scored = []
    for combo in combos:
        if frozenset(i.id for i in combo) in rejected:
            continue
        report = style.assess([as_style(i) for i in combo], context, prefs)
        score = 3 * report["passed"] / max(report["total"], 1)
        reasons = [f"{report['passed']} of {report['total']} outfit checks met"]

        def bonus(points, reason):
            nonlocal score
            score += points
            reasons.append(reason)

        for i in combo:
            colour = style.family(i.colors[0]) if i.colors else None
            if colour in liked:
                bonus(0.5, f"{colour} is a colour you like")
            if colour in disliked:
                bonus(-1.0, f"contains {colour}, which you dislike")
            if i.category in prefs["types"]:
                bonus(0.4, f"{i.category} is a preferred type")
            if set(i.tags) & set(prefs["style_tags"]):
                bonus(0.4, f"matches your style tags: {', '.join(set(i.tags) & set(prefs['style_tags']))}")
            if context["occasion"] in i.occasions:
                bonus(0.5, f"you marked {i.category} for {context['occasion']}")
            if set(i.occasions) & set(prefs["occasions"]):
                bonus(0.2, f"{i.category} suits occasions you dress for")
            if set(i.seasons) & set(prefs["seasons"]):
                bonus(0.2, f"{i.category} suits seasons you care about")
            if i.seasons and context["season"] not in i.seasons:
                bonus(-0.7, f"{i.category} is not marked for {context['season']}")
        learned = sum(weights.get(k, 0) for i in combo for k in keys(i)) / len(combo)
        if learned:
            bonus(0.4 * learned, "your likes favour these pieces" if learned > 0 else "your feedback counts against some pieces")
        scored.append((score, combo, list(dict.fromkeys(reasons))))
    scored.sort(key=lambda s: -s[0])

    picked, used = [], []
    for _, combo, reasons in scored:  # avoid near-identical suggestions
        ids = {i.id for i in combo}
        if len(picked) < limit - 1 and all(len(ids & u) / len(ids | u) < 0.6 for u in used):
            used.append(ids)
            picked.append(Suggestion(item_ids=[i.id for i in combo], reasons=reasons))
    seen = {i for v in votes for i in v["item_ids"]} | {i for u in used for i in u}
    fresh = [s for s in scored if {i.id for i in s[1]} - seen and {i.id for i in s[1]} not in used]
    if fresh:
        picked.append(Suggestion(item_ids=[i.id for i in fresh[0][1]], exploration=True,
                                 reasons=["Includes a piece you have not been shown or rated", *fresh[0][2]]))
    return picked


def similar(target: WardrobeItem, others: list[WardrobeItem], vectors: dict[str, list[float]]) -> list[Match]:
    out = []
    for other in others:
        score, reasons = 0.0, []
        if other.id in vectors and target.id in vectors:
            cosine = float(np.dot(vectors[target.id], vectors[other.id]))
            score += 0.6 * max(cosine, 0)
            reasons.append(f"visual embedding similarity {cosine:.2f}")
        for points, same, reason in (
                (0.2, other.category == target.category, "same category"),
                (0.1, bool(target.colors and other.colors) and style.family(target.colors[0]) == style.family(other.colors[0]), "same colour family"),
                (0.05, bool(target.pattern) and other.pattern == target.pattern, "same pattern"),
                (0.05, bool(set(target.attributes) & set(other.attributes) & style.SILHOUETTE), "shared silhouette")):
            if same:
                score += points
                reasons.append(reason)
        if reasons:
            out.append(Match(id=other.id, score=round(score, 3), reasons=reasons))
    return sorted(out, key=lambda m: -m.score)[:6]


def build_wardrobe_router(data_dir: Path) -> APIRouter:
    router = APIRouter(prefix="/api/v1")
    item_dir, outfit_dir, votes_path = data_dir / "wardrobe", data_dir / "outfits", data_dir / "feedback.json"
    index_path = data_dir / "indexes" / "embeddings.json"
    outfit_index_path = data_dir / "indexes" / "embeddings-imagenet.json"  # for an ImageNet compatibility model

    def read(folder: Path, model, record_id: str):
        try:
            path = folder / f"{uuid.UUID(record_id).hex}.json"
        except ValueError:
            raise HTTPException(404, "Not found")
        if not path.is_file():
            raise HTTPException(404, "Not found. It may have been deleted.")
        return model.model_validate_json(path.read_text("utf-8"))

    def every(folder: Path, model) -> list:
        return [model.model_validate_json(p.read_text("utf-8")) for p in sorted(folder.glob("*.json"))]

    def prefs() -> dict:
        path = data_dir / "style.json"
        return (Preferences.model_validate_json(path.read_text("utf-8")) if path.is_file() else Preferences()).model_dump(mode="json")

    def votes() -> list[dict]:
        return json.loads(votes_path.read_text("utf-8")) if votes_path.is_file() else []

    def photo(image_id: uuid.UUID) -> Image.Image:
        path = data_dir / "images" / f"{image_id.hex}.jpg"
        if not path.is_file():
            raise HTTPException(404, "That photo is not stored here")
        with Image.open(path) as im:
            return im.convert("RGB")

    def add(crop: Image.Image, mask, **fields) -> WardrobeItem:
        item = WardrobeItem(id=uuid.uuid4().hex, created=datetime.now(timezone.utc).isoformat(), colors=[s["hex"] for s in style.palette(crop, mask)], **fields)
        item_dir.mkdir(parents=True, exist_ok=True)
        crop.save(item_dir / f"{item.id}.jpg", quality=92)
        write_json(item_dir / f"{item.id}.json", item.model_dump())
        return item

    @router.get("/wardrobe", response_model=list[WardrobeItem])
    def wardrobe():
        return every(item_dir, WardrobeItem)

    @router.post("/wardrobe/from-garments", response_model=list[WardrobeItem], status_code=201)
    def from_analysis(req: FromGarment):
        path = data_dir / "analyses" / f"{req.image_id.hex}.json"
        if not path.is_file():
            raise HTTPException(404, "This photo has no analysis")
        found = ImageResult.model_validate_json(path.read_text("utf-8"))
        chosen = [g for g in found.garments if req.garment_id is None or g.id == req.garment_id.hex]
        if not chosen:
            raise HTTPException(404, "No such garment")
        image, added = photo(req.image_id), []
        for g in chosen:
            x, y, w, h = g.box or [0, 0, 1, 1]
            area = (int(x * image.width), int(y * image.height), max(int((x + w) * image.width), int(x * image.width) + 1),
                    max(int((y + h) * image.height), int(y * image.height) + 1))
            mask_path = data_dir / "overlays" / req.image_id.hex / f"{g.id}-mask.png"
            mask = np.asarray(Image.open(mask_path).getchannel("A").crop(area)) > 0 if mask_path.is_file() else None
            names = [a.name for a in g.attributes]
            added.append(add(image.crop(area), mask, category=g.category, attributes=names, source="analysis",
                             pattern=next((n for n in names if n in style.PATTERNS | {"plain (pattern)"}), ""),
                             material=next((n for n in names if n in MATERIALS), ""),
                             predicted=["category", "colors", "pattern", "material", "attributes"]))
        if req.garment_id is None:
            save(Outfit(name=f"From photo {datetime.now():%d %b %H:%M}", item_ids=[i.id for i in added], override=True))
        return added

    @router.post("/wardrobe/from-image", response_model=WardrobeItem, status_code=201)
    def from_image(req: FromImage):
        return add(photo(req.image_id), None, category=req.category, source="image", predicted=["colors"])

    @router.put("/wardrobe/{item_id}", response_model=WardrobeItem)
    def update(item_id: str, fields: Fields):
        old = read(item_dir, WardrobeItem, item_id)
        kept = [f for f in old.predicted if getattr(fields, f) == getattr(old, f)]
        item = old.model_copy(update=fields.model_dump() | {"predicted": kept})
        write_json(item_dir / f"{item.id}.json", item.model_dump())
        return item

    @router.post("/wardrobe/{item_id}/confirm", response_model=WardrobeItem)
    def confirm(item_id: str):
        item = read(item_dir, WardrobeItem, item_id)
        item.predicted = []
        write_json(item_dir / f"{item.id}.json", item.model_dump())
        return item

    @router.delete("/wardrobe/{item_id}", status_code=204)
    def delete(item_id: str):
        item = read(item_dir, WardrobeItem, item_id)
        for suffix in ("json", "jpg"):
            (item_dir / f"{item.id}.{suffix}").unlink(missing_ok=True)
        for path in (index_path, outfit_index_path):
            if path.is_file():
                index = json.loads(path.read_text("utf-8"))
                index["vectors"].pop(item.id, None)
                write_json(path, index)
        for outfit in every(outfit_dir, Outfit):
            if item.id in outfit.item_ids:
                outfit.item_ids.remove(item.id)
                path = outfit_dir / f"{outfit.id}.json"
                write_json(path, outfit.model_dump(mode="json")) if outfit.item_ids else path.unlink()

    @router.get("/wardrobe/{item_id}/image")
    def picture(item_id: str):
        return FileResponse(item_dir / f"{read(item_dir, WardrobeItem, item_id).id}.jpg")

    def cached(items: list, path: Path, run: str, load) -> dict[str, list[float]]:
        """Features per wardrobe item, rebuilt when the encoder changes. The encoder is loaded only if needed."""
        index = json.loads(path.read_text("utf-8")) if path.is_file() else {}
        vectors = index.get("vectors", {}) if index.get("run") == run else {}
        missing = [i for i in items if i.id not in vectors]
        if missing:
            model = load()
            for i in missing:
                with Image.open(item_dir / f"{i.id}.jpg") as im:
                    vectors[i.id] = model.embed(im.convert("RGB"))
            write_json(path, {"run": run, "vectors": vectors})
        return vectors

    def embed(items: list, checkpoint: Path | None) -> dict[str, list[float]]:
        """Classifier features."""
        if not checkpoint:
            return {}
        try:
            from dresstune_ml.inference import Predictor
        except ImportError:
            return {}
        run = f"{checkpoint.parent.name}:{checkpoint.stat().st_mtime_ns}"
        return cached(items, index_path, run, lambda: Predictor(checkpoint))

    @router.get("/wardrobe/{item_id}/similar", response_model=list[Match])
    def alike(item_id: str):
        target, items = read(item_dir, WardrobeItem, item_id), every(item_dir, WardrobeItem)
        vectors = embed(items, find_checkpoint(data_dir))
        return similar(target, [i for i in items if i.id != target.id], vectors)

    @router.get("/outfits", response_model=list[Outfit])
    def outfits():
        return every(outfit_dir, Outfit)

    @router.post("/outfits", response_model=Outfit)
    def save(outfit: Outfit):
        items = [read(item_dir, WardrobeItem, i) for i in outfit.item_ids]
        if conflicts(items) and not outfit.override:
            raise HTTPException(409, f"{'; '.join(conflicts(items))}. Tick “allow anyway” to save it.")
        outfit.id = uuid.UUID(outfit.id).hex if outfit.id else uuid.uuid4().hex
        write_json(outfit_dir / f"{outfit.id}.json", outfit.model_dump(mode="json"))
        record(data_dir, "outfit", f"Saved “{outfit.name}” ({outfit.status})", {"item_ids": outfit.item_ids}, ref=outfit.id)
        return outfit

    @router.delete("/outfits/{outfit_id}", status_code=204)
    def drop(outfit_id: uuid.UUID):
        (outfit_dir / f"{outfit_id.hex}.json").unlink(missing_ok=True)

    def learned(items: list) -> dict | None:
        """The trained model's view, or None when it cannot honestly give one."""
        runs = (data_dir / "models" / "polyvore").glob("*/best.pt")
        found = max(runs, key=lambda p: p.stat().st_mtime, default=None)
        if not found or len(items) < 2:
            return None
        try:
            from dresstune_ml.polyvore import Scorer, imagenet, imagenet_weights
        except ImportError:
            return None
        model = Scorer(found)
        if model.classifier == "imagenet":
            if not imagenet_weights().is_file():  # the app never downloads anything
                return None
            vectors = cached(every(item_dir, WardrobeItem), outfit_index_path, "imagenet-convnext-tiny", lambda: imagenet("auto"))
        else:
            checkpoint = find_checkpoint(data_dir)
            if not checkpoint or model.classifier != checkpoint.parent.name:  # its features would not match
                return None
            vectors = embed(every(item_dir, WardrobeItem), checkpoint)
        out = model.assess({i.id: vectors[i.id] for i in items})
        weak = next((i for i in items if i.id == out["weakest"]), None)
        return out | {"run": found.parent.name, "weakest": (weak.name or weak.category) if weak else None}

    def report(outfit: Outfit) -> dict:
        items = [read(item_dir, WardrobeItem, i) for i in outfit.item_ids]
        return style.assess([as_style(i) for i in items], outfit.context.model_dump(), prefs()) | {"learned": learned(items)}

    @router.post("/outfits/assess", response_model=Report)
    def assess(outfit: Outfit):
        return report(outfit)

    @router.post("/outfits/compare", response_model=Comparison)
    def compare(req: CompareRequest):
        a, b = read(outfit_dir, Outfit, req.before), read(outfit_dir, Outfit, req.after)
        b_context = b.model_copy(update={"context": a.context})  # same context, so only the pieces differ
        result = Comparison(before=report(a), after=report(b_context), added=[i for i in b.item_ids if i not in a.item_ids],
                            removed=[i for i in a.item_ids if i not in b.item_ids])
        record(data_dir, "comparison", f"{a.name} compared with {b.name}",
               {"item_ids": list(dict.fromkeys(a.item_ids + b.item_ids)), "result": result.model_dump()})
        return result

    @router.post("/recommendations", response_model=list[Suggestion])
    def suggest(context: Context):
        items = every(item_dir, WardrobeItem)
        picked = recommend(items, prefs(), context.model_dump(), votes())
        by_id, scores = {i.id: i for i in items}, {}
        for n, suggestion in enumerate(picked):
            if result := learned([by_id[i] for i in suggestion.item_ids]):
                scores[n] = result["score"]
                suggestion.reasons.append(f"the trained compatibility model scores it {result['score']:.2f}")
        # the model only reorders what the rules and your preferences already chose
        order = sorted(range(len(picked)), key=lambda n: (picked[n].exploration, -scores.get(n, 0)))
        return [picked[n] for n in order]

    @router.post("/feedback", status_code=204)
    def vote(v: Vote):
        write_json(votes_path, [*votes(), v.model_dump()][-500:])
        record(data_dir, "recommendation", f"You chose “{v.action}” on a suggestion", {"item_ids": v.item_ids})

    @router.delete("/feedback", status_code=204)
    def forget():
        votes_path.unlink(missing_ok=True)

    return router
