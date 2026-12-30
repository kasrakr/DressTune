import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import Settings, create_app


def test_analyze_errors_then_real_output(tmp_path, monkeypatch):
    monkeypatch.delenv("DRESSTUNE_CHECKPOINT", raising=False)
    client = TestClient(create_app(Settings(data_dir=tmp_path)), base_url="http://127.0.0.1")
    buf = io.BytesIO()
    Image.new("RGB", (30, 40)).save(buf, "PNG")
    image = client.post("/api/v1/images", files={"file": ("a.png", buf.getvalue(), "image/png")}).json()["id"]
    url = f"/api/v1/images/{image}/analyze"
    assert client.post(url, json={}).status_code == 409

    torch = pytest.importorskip("torch")
    from dresstune_ml.model import GarmentNet

    run = tmp_path / "models" / "fashionpedia" / "x-smoke"
    run.mkdir(parents=True)
    torch.save({"model": GarmentNet("small", 2, 1).state_dict(), "config": {"arch": "small", "image_size": 32},
                "labels": {"categories": ["a", "b"], "attributes": ["c"]}, "thresholds": [0.0], "temperature": 1.0}, run / "best.pt")
    result = client.post(url, json={"x": 0.1, "y": 0.1, "width": 0.5, "height": 0.5}).json()
    assert result["smoke"] and len(result["categories"]) == 2 and result["attributes"][0]["name"] == "c"
