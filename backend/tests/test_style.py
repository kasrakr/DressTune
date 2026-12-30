import uuid

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from app.main import Settings, create_app
from app.style import family, palette


def test_palette_uses_only_masked_pixels():
    image = Image.new("RGB", (20, 20), (200, 30, 30))
    image.paste((20, 60, 200), (0, 0, 10, 20))
    mask = np.zeros((20, 20), bool)
    mask[:, :10] = True
    assert palette(image, mask) == [{"hex": "#143cc8", "share": 1.0}]
    assert [family(c) for c in ("#143cc8", "#c81e1e", "#808080", "#101830")] == ["blue", "red", "neutral", "neutral"]


def test_assessment_context_and_dismissal_persist(tmp_path):
    client = TestClient(create_app(Settings(data_dir=tmp_path)), base_url="http://127.0.0.1")
    image = str(uuid.uuid4())
    items = [{"image_id": image, "category": "shorts", "colors": ["#c81e1e"]},
             {"image_id": image, "category": "top, t-shirt, sweatshirt", "attributes": ["loose (fit)", "stripe"], "colors": ["#143cc8"]}]
    body = {"items": items, "context": {"occasion": "interview", "season": "winter"}}
    report = client.post("/api/v1/style/assess", json=body).json()
    assert report["method"].startswith("rule-based") and not next(c for c in report["checks"] if c["key"] == "occasion")["ok"]
    assert any("warm layer" in a["text"] for a in report["advice"]) and any("loose" in s for s in report["silhouette"])
    prefs = client.get("/api/v1/style/preferences").json()
    assert prefs["context"]["occasion"] == "interview"
    client.put("/api/v1/style/preferences", json=prefs | {"ignored": ["occasion"]})
    assert all(c["key"] != "occasion" for c in client.post("/api/v1/style/assess", json=body).json()["checks"])
    assert client.post("/api/v1/style/assess", json={"items": [], "context": {}}).status_code == 422


def test_ticked_garments_are_saved(tmp_path):
    client = TestClient(create_app(Settings(data_dir=tmp_path)), base_url="http://127.0.0.1")
    outfit = {"abc": {"image_id": str(uuid.uuid4()), "category": "dress", "colors": ["#112233"]}}
    assert client.put("/api/v1/style/preferences", json={"outfit": outfit}).status_code == 200
    assert client.get("/api/v1/style/preferences").json()["outfit"]["abc"]["category"] == "dress"
