import io
import os
import sys
from pathlib import Path

os.environ["PANTRYCHEF_VISION"] = "demo"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def _png_bytes():
    return b"\x89PNG\r\n\x1a\n" + b"0" * 32


def test_health_reports_demo_mode():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "vision_mode": "demo"}


def test_scan_in_demo_mode_returns_flagged_sample():
    files = [("files", ("fridge.png", io.BytesIO(_png_bytes()), "image/png"))]
    r = client.post("/api/scan", files=files)
    assert r.status_code == 200
    body = r.json()
    assert body["demo"] is True
    names = [i["name"] for i in body["ingredients"]]
    assert "egg" in names and "chicken" in names


def test_scan_rejects_non_image():
    files = [("files", ("notes.txt", io.BytesIO(b"hello"), "text/plain"))]
    r = client.post("/api/scan", files=files)
    assert r.status_code == 415


def test_recipes_endpoint_zero_waste():
    r = client.post("/api/recipes", json={
        "ingredients": ["egg", "tomato", "spinach", "onion", "butter"],
        "mode": "zero_waste",
    })
    assert r.status_code == 200
    data = r.json()
    assert data["count"] > 0
    assert data["results"][0]["ready"] is True


def test_recipes_rejects_bad_mode():
    r = client.post("/api/recipes", json={"ingredients": ["egg"], "mode": "chaos"})
    assert r.status_code == 422


def test_recipe_detail_and_404():
    assert client.get("/api/recipes/anda-bhurji").status_code == 200
    assert client.get("/api/recipes/nope").status_code == 404


def test_cuisines_list_includes_pakistani():
    r = client.get("/api/cuisines")
    assert "pakistani" in r.json()["cuisines"]


def test_frontend_is_served():
    r = client.get("/")
    assert r.status_code == 200
    assert "PantryChef" in r.text
