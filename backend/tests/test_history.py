import io, os

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.history import safe_delete
from app.main import Settings, create_app


def client_for(tmp_path):
    return TestClient(create_app(Settings(data_dir=tmp_path)), base_url="http://127.0.0.1")


def test_delete_stays_inside_the_data_folder(tmp_path):
    root, outside = tmp_path / "data", tmp_path / "dataset"
    root.mkdir()
    outside.mkdir()
    (outside / "keep.jpg").write_text("x")
    failed = []
    assert safe_delete(root, outside / "keep.jpg", failed) == 0 and safe_delete(root, root / ".." / "dataset", failed) == 0
    assert len(failed) == 2 and (outside / "keep.jpg").exists()
    try:
        os.symlink(outside, root / "link", target_is_directory=True)
    except OSError:
        pytest.skip("links not permitted here")
    safe_delete(root, root / "link", [])
    assert (outside / "keep.jpg").exists() and not (root / "link").exists()


def test_history_favorites_missing_files_and_wipe(tmp_path):
    client = client_for(tmp_path)
    buf = io.BytesIO()
    Image.new("RGB", (30, 30), "red").save(buf, "PNG")
    image = client.post("/api/v1/images", files={"file": ("a.png", buf.getvalue(), "image/png")}).json()["id"]
    item = client.post("/api/v1/wardrobe/from-image", json={"image_id": image, "category": "pants"}).json()["id"]
    client.post("/api/v1/outfits", json={"name": "o", "item_ids": [item]})
    entry = next(e for e in client.get("/api/v1/history").json() if e["kind"] == "outfit")
    client.put("/api/v1/favorites", json={"key": entry["key"], "favorite": True, "folder": "work"})
    (tmp_path / "wardrobe" / f"{item}.json").unlink()
    (tmp_path / "history" / ("0" * 32 + ".json")).write_text("broken")
    again = client_for(tmp_path).get("/api/v1/history").json()
    kept = next(e for e in again if e["key"] == entry["key"])
    assert kept["favorite"] and kept["folder"] == "work" and kept["missing"] == ["1 wardrobe item(s)"]
    assert any(e["kind"] == "unreadable" for e in again)

    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "best.pt").write_text("weights")
    assert client.post("/api/v1/privacy/wipe", json={"target": "all", "confirm": "no"}).status_code == 400
    result = client.post("/api/v1/privacy/wipe", json={"target": "all", "confirm": "DELETE"}).json()
    assert result["failed"] == [] and result["deleted"] > 0
    assert (tmp_path / "models" / "best.pt").exists() and not (tmp_path / "images").exists()
    assert client.get("/api/v1/history").json() == []


def test_deleting_a_photo_removes_its_history(tmp_path):
    from app.history import record

    client = client_for(tmp_path)
    image = "a" * 32
    record(tmp_path, "analysis", "x", {"image_id": image, "garments": [], "classifier_run": "r1"})
    assert client.get("/api/v1/history").json()[0]["models"] == "classifier r1, detector none"
    client.delete(f"/api/v1/images/{image}")
    assert client.get("/api/v1/history").json() == []
