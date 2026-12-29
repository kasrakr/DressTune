from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app, base_url="http://127.0.0.1")
ORIGIN = "http://127.0.0.1:5173"


def test_health():
    assert client.get("/api/v1/health").json()["status"] == "ok"


def test_cors_is_exact():
    assert client.get("/api/v1/health", headers={"origin": ORIGIN}).headers["access-control-allow-origin"] == ORIGIN
    assert "access-control-allow-origin" not in client.get("/api/v1/health", headers={"origin": "http://evil.test"}).headers


def test_bad_host_and_origin():
    assert client.get("/api/v1/health", headers={"host": "evil.test"}).status_code == 400
    assert client.post("/api/v1/health", headers={"origin": "http://evil.test"}).status_code == 403


def test_error_envelope():
    assert set(client.get("/nope").json()) == {"code", "message", "details"}


def test_openapi_snapshot_is_current():
    import json
    from pathlib import Path

    saved = Path(__file__).parents[2] / "frontend" / "openapi.json"
    assert json.loads(saved.read_text()) == app.openapi(), "run scripts/export_openapi.py, then npm run types"
