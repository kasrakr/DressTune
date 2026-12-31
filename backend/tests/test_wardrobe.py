import io

from fastapi.testclient import TestClient
from PIL import Image

from app.main import Settings, create_app


def setup(tmp_path):
    client = TestClient(create_app(Settings(data_dir=tmp_path)), base_url="http://127.0.0.1")
    ids = []
    for color, category in (("red", "pants"), ("blue", "shorts"), ("white", "shirt, blouse"), ("navy", "shirt, blouse")):
        buf = io.BytesIO()
        Image.new("RGB", (30, 30), color).save(buf, "PNG")
        image = client.post("/api/v1/images", files={"file": ("a.png", buf.getvalue(), "image/png")}).json()["id"]
        ids.append(client.post("/api/v1/wardrobe/from-image", json={"image_id": image, "category": category}).json()["id"])
    return client, ids


def test_persistence_provenance_conflicts_and_compare(tmp_path, monkeypatch):
    monkeypatch.delenv("DRESSTUNE_CHECKPOINT", raising=False)
    client, (pants, shorts, shirt, _) = setup(tmp_path)
    item = client.get("/api/v1/wardrobe").json()
    item = next(i for i in item if i["id"] == pants)
    assert item["predicted"] == ["colors"]
    assert client.put(f"/api/v1/wardrobe/{pants}", json=item | {"colors": ["#000000"], "tags": ["work"]}).json()["predicted"] == []
    assert client.post("/api/v1/outfits", json={"name": "bad", "item_ids": [pants, shorts]}).status_code == 409
    a = client.post("/api/v1/outfits", json={"name": "a", "item_ids": [shirt, pants]}).json()
    b = client.post("/api/v1/outfits", json={"name": "b", "item_ids": [shirt, shorts]}).json()
    diff = client.post("/api/v1/outfits/compare", json={"before": a["id"], "after": b["id"]}).json()
    assert diff["added"] == [shorts] and diff["removed"] == [pants]
    restarted = TestClient(create_app(Settings(data_dir=tmp_path)), base_url="http://127.0.0.1")
    assert len(restarted.get("/api/v1/wardrobe").json()) == 4 and len(restarted.get("/api/v1/outfits").json()) == 2
    assert restarted.get(f"/api/v1/wardrobe/{pants}/similar").json()[0]["reasons"]
    restarted.delete(f"/api/v1/wardrobe/{pants}")
    assert all(pants not in o["item_ids"] for o in restarted.get("/api/v1/outfits").json())
    assert restarted.get("/api/v1/wardrobe/not-a-uuid/image").status_code in (404, 422)


def test_recommendations_follow_feedback(tmp_path):
    client, _ = setup(tmp_path)
    first = client.post("/api/v1/recommendations", json={}).json()
    assert first and first[0]["reasons"]
    client.post("/api/v1/feedback", json={"item_ids": first[0]["item_ids"], "action": "dislike"})
    after = client.post("/api/v1/recommendations", json={}).json()
    assert all(set(s["item_ids"]) != set(first[0]["item_ids"]) for s in after)
    assert client.delete("/api/v1/feedback").status_code == 204
    assert client.post("/api/v1/recommendations", json={}).json() == first


def test_learned_score_only_with_a_matching_model(tmp_path):
    import pytest

    torch = pytest.importorskip("torch")
    client, ids = setup(tmp_path)
    from dresstune_ml.model import GarmentNet
    from dresstune_ml.polyvore import SetScorer

    body = {"name": "x", "item_ids": [ids[0], ids[2]]}
    assert client.post("/api/v1/outfits/assess", json=body).json()["learned"] is None
    classifier, scorer = tmp_path / "models" / "fashionpedia" / "c1", tmp_path / "models" / "polyvore" / "p1"
    classifier.mkdir(parents=True)
    scorer.mkdir(parents=True)
    torch.save({"model": GarmentNet("small", 2, 1).state_dict(), "config": {"arch": "small", "image_size": 32},
                "labels": {"categories": ["a", "b"], "attributes": ["c"]}, "thresholds": [0.5], "temperature": 1.0}, classifier / "best.pt")
    torch.save({"model": SetScorer(256).state_dict(), "width": 256, "classifier": "c1", "mismatched": [0.1, 0.9]}, scorer / "best.pt")
    assert client.post("/api/v1/outfits/assess", json=body).json()["learned"]["run"] == "p1"


def test_imagenet_scorer_needs_no_classifier(tmp_path, monkeypatch):
    import pytest

    torch = pytest.importorskip("torch")
    client, ids = setup(tmp_path)
    from dresstune_ml import polyvore

    real, weights = polyvore.models.convnext_tiny, tmp_path / "weights.pth"
    monkeypatch.setattr(polyvore.models, "convnext_tiny", lambda weights: real(weights=None))  # no download
    monkeypatch.setattr(polyvore, "imagenet_weights", lambda: weights)
    scorer = tmp_path / "models" / "polyvore" / "p1"
    scorer.mkdir(parents=True)
    torch.save({"model": polyvore.SetScorer(768).state_dict(), "width": 768, "classifier": "imagenet",
                "mismatched": [0.1, 0.9]}, scorer / "best.pt")
    body = {"name": "x", "item_ids": [ids[0], ids[2]]}
    assert client.post("/api/v1/outfits/assess", json=body).json()["learned"] is None  # weights not there yet
    weights.touch()
    assert client.post("/api/v1/outfits/assess", json=body).json()["learned"]["run"] == "p1"
    index = tmp_path / "indexes" / "embeddings-imagenet.json"
    assert ids[0] in index.read_text()
    client.delete(f"/api/v1/wardrobe/{ids[0]}")
    assert ids[0] not in index.read_text()
