"""Dataset registry and the Fashionpedia adapter. Dataset roots are only ever read."""
import hashlib, json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from PIL import Image
from pydantic import BaseModel


class Profile(BaseModel):
    id: str
    name: str
    role: str
    status: str  # supported | planned | permission-unverified | blocked-by-access
    source: str
    licence: str


def _p(id, name, role, status, source, licence="Not reviewed yet"):
    return Profile(id=id, name=name, role=role, status=status, source=source, licence=licence)


PROFILES = [
    _p("fashionpedia", "Fashionpedia", "Categories, attributes, masks", "supported", "https://fashionpedia.github.io/home/",
       "Annotations CC BY 4.0. Images keep their source platforms' terms. Direct download."),
    _p("polyvore", "Polyvore Outfits", "Outfit compatibility", "fixture-tested", "https://huggingface.co/datasets/mvasil/polyvore-outfits",
       "Access limited to academic and non-profit research; card also states CC BY 4.0. Image copyrights are not the authors'."),
    _p("deepfashion2", "DeepFashion2", "Robustness", "blocked-by-access", "https://github.com/switchablenorms/DeepFashion2", "Form and archive password required. Image rights unverified."),
    _p("fashionvc", "FashionVC", "Top/bottom pairs", "planned", ""),
    _p("fashioniq", "FashionIQ", "Relative-text retrieval", "planned", ""),
    _p("pfe", "PFE", "Weak explanation supervision (GPT-3.5 assisted)", "planned", ""),
    _p("a100", "A100", "Evaluation only", "planned", ""),
    _p("fashionstyle14", "FashionStyle14", "Style evaluation", "planned", ""),
]

# split -> (annotation file, image folders to try). Official val images unpack into test/.
SPLITS = {
    "train": ("instances_attributes_train2020.json", ["train"]),
    "val": ("instances_attributes_val2020.json", ["test", "val"]),
}
MAX_LISTED = 50
SAMPLES_PER_SPLIT = 12


class Manifest(BaseModel):
    dataset_id: str
    root: str
    version: str
    source: str
    licence: str
    provenance: str
    validated_at: str
    valid: bool
    deep: bool
    fingerprint: str
    checksums: dict[str, str]
    images: dict[str, int]
    annotations: dict[str, int]
    categories: dict[str, int]
    attribute_count: int
    problem_counts: dict[str, int]
    problems: list[str]
    samples: list[dict]


def sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inside(root: Path, *parts: str) -> Path | None:
    path = root.joinpath(*parts).resolve()
    return path if path.is_relative_to(root) else None


def find_annotation(root: Path, name: str) -> Path | None:
    for folder in ("", "annotations"):
        path = inside(root, folder, name)
        if path and path.is_file():
            return path
    return None


def scan_fashionpedia(root: Path, deep: bool, provenance: str, progress: Callable[[float, str], None]) -> Manifest:
    root = root.expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"Folder not found: {root}")
    counts, problems = Counter(), []
    images, annotations, categories, attributes = {}, {}, Counter(), set()
    checksums, samples, versions, seen = {}, [], set(), {}
    digest = hashlib.sha256()

    def problem(kind: str, detail: str):
        counts[kind] += 1
        if len(problems) < MAX_LISTED:
            problems.append(f"{kind}: {detail}")

    for index, (split, (filename, folders)) in enumerate(SPLITS.items()):
        path = find_annotation(root, filename)
        if not path:
            problem("missing_annotation_file", filename)
            continue
        progress(index / len(SPLITS), f"Reading {filename}")
        try:
            data = json.loads(path.read_bytes())
            rows, anns = data["images"], data["annotations"]
            names = {c["id"]: c["name"] for c in data["categories"]}
            attr_names = {a["id"]: a["name"] for a in data["attributes"]}
        except (ValueError, KeyError, TypeError) as exc:
            problem("invalid_annotation_file", f"{filename}: {exc!r}")
            continue
        checksums[filename] = sha256(path)
        versions.add(str(data.get("info", {}).get("version", "unknown")))
        attributes.update(attr_names)
        images[split], annotations[split] = len(rows), len(anns)

        by_image: dict[int, list] = {}
        ids = {r["id"] for r in rows}
        for a in anns:
            if a["image_id"] not in ids:
                problem("orphan_annotation", f"{split} annotation {a.get('id')}")
            if a["category_id"] not in names:
                problem("unknown_category", f"{split} annotation {a.get('id')}")
            else:
                categories[names[a["category_id"]]] += 1
            by_image.setdefault(a["image_id"], []).append(a)

        taken = 0
        for n, row in enumerate(rows):
            if n % 500 == 0:
                progress((index + n / max(len(rows), 1)) / len(SPLITS), f"Checking {split} images")
            name = row["file_name"]
            file = next((p for f in folders if (p := inside(root, f, name)) and p.is_file()), None)
            if not file:
                problem("missing_image", f"{split}/{name}")
                continue
            size = file.stat().st_size
            digest.update(f"{split}/{name}:{size}\n".encode())
            key = f"name:{name}"
            if deep:
                try:
                    with Image.open(file) as im:
                        im.verify()
                    key = sha256(file)
                    digest.update(key.encode())
                except Exception:
                    problem("corrupt_image", f"{split}/{name}")
                    continue
            elif size == 0:
                problem("corrupt_image", f"{split}/{name}")
                continue
            if key in seen:
                problem("leakage_across_splits" if seen[key] != split else "duplicate_image", f"{split}/{name}")
            seen.setdefault(key, split)
            if taken < SAMPLES_PER_SPLIT and row["id"] in by_image:
                taken += 1
                samples.append({
                    "split": split, "path": file.relative_to(root).as_posix(), "width": row["width"], "height": row["height"],
                    "annotations": [{
                        "category": names.get(a["category_id"], "unknown"), "bbox": a["bbox"],
                        "polygons": a.get("segmentation") if isinstance(a.get("segmentation"), list) else [],
                        "attributes": [attr_names.get(i, str(i)) for i in a.get("attribute_ids", [])],
                    } for a in by_image[row["id"]]],
                })

    for name, value in sorted(checksums.items()):
        digest.update(f"{name}:{value}".encode())
    profile = PROFILES[0]
    return Manifest(
        dataset_id=profile.id, root=str(root), version=", ".join(sorted(versions)) or "unknown", source=profile.source,
        licence=profile.licence, provenance=provenance, validated_at=datetime.now(timezone.utc).isoformat(),
        valid=not (counts.keys() - {"duplicate_image"}), deep=deep, fingerprint=digest.hexdigest(), checksums=checksums,
        images=images, annotations=annotations, categories=dict(categories), attribute_count=len(attributes),
        problem_counts=dict(counts), problems=problems, samples=samples,
    )
