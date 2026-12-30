import uuid

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from app.garments import analyze_image, normalize
from app.main import Settings, create_app


class Classifier:
    def predict(self, image):
        return {"categories": [{"name": "shoe", "confidence": 0.9}], "attributes": []}

    def grad_cam(self, image):
        return Image.new("L", image.size, 200)


class Detector:
    def predict(self, image):
        mask = np.zeros((image.height, image.width), bool)
        mask[10:20, 10:20] = True
        return [{"category": "bag", "score": 0.6, "box": [10, 10, 20, 20], "mask": mask},
                {"category": "shoe", "score": 0.9, "box": [50, 50, 90, 90], "mask": mask}]


def test_coordinates_are_clamped_fractions():
    assert normalize([-5, 10, 50, 300], 100, 200) == [0, 0.05, 0.5, 0.95]


def test_multiple_garments_and_missing_detector(tmp_path):
    path = tmp_path / "a.png"
    Image.new("RGB", (100, 100), "white").save(path)
    r = analyze_image(path, "x", Classifier(), Detector(), tmp_path / "o", ("c", "d"))
    assert len({g.id for g in r.garments}) == 2 and any("Uncertain" in n for n in r.garments[0].notes)
    assert Image.open(tmp_path / "o" / f"{r.garments[0].id}-mask.png").size == (100, 100)
    r = analyze_image(path, "x", Classifier(), None, tmp_path / "o", ("c", None))
    assert r.garments[0].box is None and not r.garments[0].has_mask


def test_malformed_requests(tmp_path):
    client = TestClient(create_app(Settings(data_dir=tmp_path)), base_url="http://127.0.0.1")
    assert client.post("/api/v1/batches", json={"image_ids": []}).status_code == 422
    assert client.post("/api/v1/batches", json={"image_ids": ["../x"]}).status_code == 422
    assert client.post("/api/v1/batches", json={"image_ids": [str(uuid.uuid4())]}).status_code == 404
