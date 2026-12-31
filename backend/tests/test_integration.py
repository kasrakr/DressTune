import io
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.datasets import scan_fashionpedia
from app.main import Settings, create_app


def client_for(tmp_path):
    return TestClient(create_app(Settings(data_dir=tmp_path)), base_url="http://127.0.0.1")


def upload(client, data, name="a.png"):
    return client.post("/api/v1/images", files={"file": (name, data, "image/png")})


def png(size=(60, 80), kind="PNG"):
    buf = io.BytesIO()
    Image.new("RGB", size, "red").save(buf, kind)
    return buf.getvalue()


def test_bad_uploads(tmp_path):
    client = client_for(tmp_path)
    assert upload(client, png(kind="GIF")).status_code == 415
    assert upload(client, png()[:40]).status_code == 415
    assert upload(client, b"x" * (16 * 1024 * 1024)).status_code == 413
    assert upload(client, png((7000, 6000))).status_code == 415


def test_empty_dataset_reports_missing_annotations(tmp_path):
    result = scan_fashionpedia(tmp_path, False, "", lambda *_: None)
    assert not result.valid and result.problem_counts == {"missing_annotation_file": 2}


def test_journey_import_analyse_reopen(tmp_path, monkeypatch):
    monkeypatch.delenv("DRESSTUNE_CHECKPOINT", raising=False)
    client = client_for(tmp_path)
    image = upload(client, png()).json()["id"]
    assert client.post("/api/v1/batches", json={"image_ids": [image]}).status_code == 409  # no weights yet

    torch = pytest.importorskip("torch")
    from dresstune_ml.model import GarmentNet

    run = tmp_path / "models" / "fashionpedia" / "t-smoke"
    run.mkdir(parents=True)
    torch.save({"model": GarmentNet("small", 2, 1).state_dict(), "config": {"arch": "small", "image_size": 32},
                "labels": {"categories": ["pants", "dress"], "attributes": ["plain"]}, "thresholds": [0.0], "temperature": 1.0}, run / "best.pt")
    job = client.post("/api/v1/batches", json={"image_ids": [image]}).json()
    for _ in range(200):
        if client.get(f"/api/v1/batches/{job['id']}").json()["state"] != "running":
            break
        time.sleep(0.05)
    entry = client_for(tmp_path).get("/api/v1/history").json()[0]
    assert entry["kind"] == "analysis" and "t-smoke" in entry["models"] and not entry["missing"]
    assert client.post(f"/api/v1/images/{image}/analyze", json={}).status_code == 200
    assert len(client.get("/api/v1/history").json()) == 2
    assert client.get(f"/api/v1/images/{image}/thumbnail").status_code == 200
    assert client.delete(f"/api/v1/images/{image}").status_code == 204
    assert not list((tmp_path / "thumbnails").iterdir()) and client.get("/api/v1/history").json() == []
