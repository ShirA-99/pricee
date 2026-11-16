"""Serve the exported web app (app/dist, from `npx expo export -p web`) at the site root.

That way one address serves both the app and its API: http://127.0.0.1:8000 on this PC, or the tunnel
address from anywhere. The page files are public (they are just the app's code); the /api routes keep
the access-key check. Paths that are not files fall back to index.html, because the app routes itself.
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

INDEX = "index.html"


def mount_web_app(app: FastAPI, dist: Path) -> bool:
    """Add the web app routes if an export exists; returns whether it was mounted."""
    root = dist.resolve()
    if not (root / INDEX).is_file():
        return False

    @app.get("/{path:path}", include_in_schema=False)
    async def web_app(path: str) -> FileResponse:
        if path.startswith("api/") or path == "api":
            raise HTTPException(status_code=404)
        target = (root / path).resolve()
        if path and target.is_file() and target.is_relative_to(root):
            # file names under _expo/static carry a content hash, so they can be cached for long
            cache = "public, max-age=31536000, immutable" if path.startswith("_expo/") else "no-cache"
            return FileResponse(target, headers={"Cache-Control": cache})
        return FileResponse(root / INDEX, headers={"Cache-Control": "no-cache"})

    return True
