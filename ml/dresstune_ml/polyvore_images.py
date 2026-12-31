"""Unpacks the Hugging Face Parquet images into images/<item_id>.jpg.

python -m dresstune_ml.polyvore_images --root <download folder> [--split disjoint]
"""
import argparse, io
from pathlib import Path

import pyarrow.parquet as pq
from PIL import Image


def unpack(root: Path, split: str = "disjoint") -> int:
    files = sorted((root / "data" / split).glob("*.parquet"))
    if not files:
        raise SystemExit(f"No Parquet files in {root / 'data' / split}")
    out = root / "images"
    out.mkdir(exist_ok=True)
    written = bad = 0
    for file in files:
        parquet = pq.ParquetFile(file)
        done = 0
        for batch in parquet.iter_batches(batch_size=500, columns=["item_id", "image"]):
            for row in batch.to_pylist():
                name, raw = row["item_id"], (row["image"] or {}).get("bytes")
                target = out / f"{name}.jpg"
                if target.is_file():
                    continue
                if not name.isalnum() or not raw:  # the id becomes a file name
                    bad += 1
                    continue
                temporary = target.with_suffix(".tmp")
                try:
                    if raw[:3] == b"\xff\xd8\xff":
                        temporary.write_bytes(raw)
                    else:
                        Image.open(io.BytesIO(raw)).convert("RGB").save(temporary, "JPEG", quality=95)
                except OSError:
                    bad += 1
                    continue
                temporary.replace(target)  # an interrupted run never leaves half a picture
                written += 1
            done += len(batch)
            print(f"{file.name}: {done}/{parquet.metadata.num_rows}", end="\r", flush=True)
        print()
    print(f"wrote {written} new images to {out}; {bad} unreadable")
    return written


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--split", choices=["disjoint", "nondisjoint"], default="disjoint")
    a = p.parse_args()
    unpack(a.root, a.split)
