"""Browser policy regressions. No external services, models, database or camera."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

from backend.local_security import LocalBrowserGuard

UI = "http://127.0.0.1:5173"
API = "http://127.0.0.1:8000"
PREFIX = "/api/v1"
PATH = PREFIX + "/test-only"


def policy_app():
    app = FastAPI()
    app.state.calls = 0

    @app.post(PATH)
    def action():
        app.state.calls += 1
        return {"ok": True}

    @app.get(PATH)
    def stream():
        return StreamingResponse(iter([b"first", b"second"]), media_type="application/octet-stream")

    app.add_middleware(CORSMiddleware, allow_origins=[UI], allow_methods=["POST"])
    app.add_middleware(LocalBrowserGuard, origins=(UI,), prefix=PREFIX)
    return app


def test_local_clients_and_preflight():
    app = policy_app()
    with TestClient(app, base_url=API) as client:
        assert client.post(PATH).status_code == 200
        for origin in (UI, API):
            assert client.post(PATH, headers={"Origin": origin}).status_code == 200
        assert app.state.calls == 3
        response = client.options(PATH, headers={"Origin": UI, "Access-Control-Request-Method": "POST"})
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == UI


def test_unapproved_browser_request_never_reaches_handler():
    app = policy_app()
    with TestClient(app, base_url=API) as client:
        for origin in ("https://example.invalid", "null"):
            assert client.post(PATH, headers={"Origin": origin}).status_code == 403
        assert client.get(PATH, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
        assert client.options(PATH, headers={"Origin": "https://example.invalid",
                              "Access-Control-Request-Method": "POST"}).status_code == 400
        assert client.post(PATH, headers={"Host": "example.invalid"}).status_code == 400
        assert app.state.calls == 0


def test_stream_and_headers():
    with TestClient(policy_app(), base_url=API) as client:
        response = client.get(PATH, headers={"Sec-Fetch-Site": "same-origin"})
        assert response.status_code == 200
        assert response.content == b"firstsecond"
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["cross-origin-resource-policy"] == "same-origin"
        assert response.headers["x-frame-options"] == "DENY"


def test_app_wiring_when_installed():
    from backend.main import create_app
    app = create_app()
    operations = [(p, k) for p, row in app.openapi()["paths"].items() for k in row
                  if k in {"get", "post", "put", "patch", "delete", "options", "head", "trace"}]
    assert len(operations) == 19
    assert app.debug is False
    with TestClient(app, base_url=API) as client:
        health = client.get(PREFIX + "/health")
        assert health.status_code == 200 and health.headers["cache-control"] == "no-store"
        assert client.get(PREFIX + "/health", headers={"Origin":"https://example.invalid"}).status_code == 403
        assert client.get(PREFIX + "/live/status").status_code == 200
        assert client.get(PREFIX + "/live/status", headers={"Origin": UI}).status_code == 200
        assert client.get(PREFIX + "/unknown-qa-route").status_code == 404
    assert set(operations) == {
        (PREFIX + path, method) for method, paths in {
            "get": ["/health", "/model", "/sessions", "/sessions/{session_id}",
                    "/incidents", "/incidents/{incident_id}", "/analytics/summary",
                    "/analytics/trends", "/analytics/categories", "/live/sources",
                    "/live/status", "/live/{session_id}/frame", "/live/{session_id}/stream"],
            "post": ["/sessions", "/sessions/{session_id}/terminate", "/detection/image",
                     "/live/start", "/live/{session_id}/stop"],
            "patch": ["/incidents/{incident_id}/review"],
        }.items() for path in paths
    }
