"""Serve only the compiled dashboard and its public assets, when enabled."""
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

UI_ROUTES = ('/', '/analytics', '/history', '/image-analysis', '/incidents', '/model', '/monitoring', '/settings')

_PUBLIC_SUFFIXES = {".svg", ".ico", ".png", ".jpg", ".jpeg", ".webp", ".gif",
                    ".webmanifest", ".json", ".txt", ".woff", ".woff2"}

def register_frontend(app: FastAPI, directory: Path) -> None:
    """Register exact page paths, never a catch-all. API routes retain precedence."""
    directory = directory.resolve()
    index = directory / "index.html"
    assets = directory / "assets"
    if not index.is_file() or not assets.is_dir():
        raise RuntimeError("Compiled frontend missing; run npm run build in frontend first.")
    if index.resolve().parent != directory or assets.resolve().parent != directory:
        raise RuntimeError("Unexpected linked frontend build path.")
    def page():
        return FileResponse(index, media_type="text/html", headers={"Cache-Control": "no-cache"})
    for path in UI_ROUTES:
        app.add_api_route(path, page, methods=["GET", "HEAD"], include_in_schema=False)
    app.add_api_route("/index.html", page, methods=["GET", "HEAD"], include_in_schema=False)
    # Serve only Vite's generated assets (not source, data, or repository files).
    app.mount("/assets", StaticFiles(directory=assets, follow_symlink=False), name="frontend-assets")
    def public_file(path):
        def response():
            return FileResponse(path, headers={"Cache-Control": "no-cache"})
        return response
    for path in sorted(directory.iterdir()):
        if (path.name.startswith(".") or not path.is_file() or path.is_symlink()
                or path.suffix.lower() not in _PUBLIC_SUFFIXES):
            continue
        if path.resolve().parent != directory or path.name == "openapi.json":
            continue
        app.add_api_route("/" + path.name, public_file(path),
                          methods=["GET", "HEAD"], include_in_schema=False)
