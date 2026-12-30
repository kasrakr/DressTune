import io, json, time

from fastapi.testclient import TestClient
from PIL import Image

from app.datasets import scan_fashionpedia
from app.main import Settings, create_app


def fixture(root):
    """Small files laid out like the official Fashionpedia download."""
    for split, folder, color in (("train", "train", "red"), ("val", "test", "blue")):
        (root / folder).mkdir(parents=True)
        Image.new("RGB", (20, 30), color).save(root / folder / f"{split}.jpg")
        (root / f"instances_attributes_{split}2020.json").write_text(json.dumps({
            "info": {"version": "1.0"}, "categories": [{"id": 1, "name": "shirt"}], "attributes": [{"id": 7, "name": "plain"}],
            "images": [{"id": 1, "file_name": f"{split}.jpg", "width": 20, "height": 30}],
            "annotations": [{"id": 1, "image_id": 1, "category_id": 1, "attribute_ids": [7], "bbox": [1, 1, 5, 5], "segmentation": [[1, 1, 6, 1, 6, 6]]}],
        }))
    return root


def scan(root, deep=True):
    return scan_fashionpedia(root, deep, "", lambda *_: None)


def test_valid_reproducible_and_read_only(tmp_path):
    root = fixture(tmp_path)
    before = sorted(p.name for p in root.rglob("*"))
    a, b = scan(root), scan(root)
    assert a.valid and a.fingerprint == b.fingerprint and a.images == {"train": 1, "val": 1}
    assert a.samples[0]["annotations"][0]["attributes"] == ["plain"]
    assert sorted(p.name for p in root.rglob("*")) == before


def test_missing_corrupt_and_leakage(tmp_path):
    root = fixture(tmp_path / "a")
    (root / "train" / "train.jpg").write_bytes(b"not an image")
    assert scan(root).problem_counts == {"corrupt_image": 1}
    (root / "train" / "train.jpg").unlink()
    assert scan(root).problem_counts == {"missing_image": 1}
    root = fixture(tmp_path / "b")
    (root / "test" / "val.jpg").write_bytes((root / "train" / "train.jpg").read_bytes())
    assert scan(root).problem_counts == {"leakage_across_splits": 1}


def test_path_escape_is_refused(tmp_path):
    root = fixture(tmp_path / "data")
    Image.new("RGB", (5, 5)).save(tmp_path / "secret.jpg")
    file = root / "instances_attributes_train2020.json"
    file.write_text(file.read_text().replace("train.jpg", "../../secret.jpg"))
    assert scan(root).problem_counts == {"missing_image": 1}


def test_api_scan_preview_and_upload(tmp_path):
    root = fixture(tmp_path / "set")
    client = TestClient(create_app(Settings(data_dir=tmp_path / "data")), base_url="http://127.0.0.1")
    job = client.post("/api/v1/datasets/fashionpedia/scan", json={"root": str(root)}).json()
    for _ in range(100):
        if client.get(f"/api/v1/jobs/{job['id']}").json()["state"] != "running":
            break
        time.sleep(0.05)
    assert client.get("/api/v1/datasets/fashionpedia").json()["valid"]
    assert client.post("/api/v1/datasets/fashionpedia/scan", json={"root": str(root)}).status_code == 202
    time.sleep(0.5)
    assert client.get("/api/v1/datasets/fashionpedia/samples/0").status_code == 200
    assert client.delete("/api/v1/datasets/fashionpedia").status_code == 204 and (root / "train" / "train.jpg").exists()

    exif = Image.Exif()
    exif[0x010F] = "SecretCamera"
    buf = io.BytesIO()
    Image.new("RGB", (8, 8)).save(buf, "JPEG", exif=exif)
    stored = client.post("/api/v1/images", files={"file": ("a.jpg", buf.getvalue(), "image/jpeg")}).json()
    again = client.post("/api/v1/images", files={"file": ("b.jpg", buf.getvalue(), "image/jpeg")}).json()
    assert again["id"] == stored["id"] and len(list((tmp_path / "data" / "images").iterdir())) == 1
    path = tmp_path / "data" / "images" / f"{stored['id']}.jpg"
    assert b"SecretCamera" not in path.read_bytes()
    assert client.post("/api/v1/images", files={"file": ("a.jpg", b"nope", "image/jpeg")}).status_code == 415
    assert client.delete(f"/api/v1/images/{stored['id']}").status_code == 204 and not path.exists()
