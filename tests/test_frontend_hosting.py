"""Production hosting tests without GPU or real database."""
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from backend.frontend_hosting import UI_ROUTES, register_frontend

def test_exact_routes_and_assets(tmp_path):
    (tmp_path / "index.html").write_text("<html>VisionGuard dashboard</html>", encoding="utf-8")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "bundle.js").write_text("console.log(1)", encoding="utf-8")
    (tmp_path / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    (tmp_path / ".env").write_text("private", encoding="utf-8")
    (tmp_path / "openapi.json").write_text("not the API spec", encoding="utf-8")
    app = FastAPI()
    @app.post("/api/v1/live/start")
    def start():
        return {"status": "sample"}
    original_paths = app.openapi()["paths"]
    register_frontend(app, tmp_path)
    with TestClient(app) as client:
        for path in UI_ROUTES:
            result = client.get(path)
            assert result.status_code == 200 and "VisionGuard dashboard" in result.text
            assert client.head(path).status_code == 200
        assert client.get("/assets/bundle.js").status_code == 200
        assert client.get("/favicon.svg").status_code == 200
        for path in ("/api/v1/unknown", "/api/unknown", "/assets/missing.js", "/.env", "/data/visionguard.db"):
            assert client.get(path).status_code == 404
        assert client.get("/api/v1/live/start").status_code == 405
        assert client.post("/api/v1/live/start").json() == {"status": "sample"}
        assert client.get("/openapi.json").json()["paths"] == original_paths

def test_missing_build_is_explicit(tmp_path):
    with pytest.raises(RuntimeError, match="Compiled frontend missing"):
        register_frontend(FastAPI(), tmp_path)
