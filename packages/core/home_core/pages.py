# SPDX-License-Identifier: Apache-2.0
"""An app's web page, served by its server: each built file as it is, and index.html for every other address,
so a page's own address (/settings) works when it's opened, reloaded or shared. Added after the API's routes."""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse, Response


def serve_page(api: FastAPI, web_dir: Path | None, shown: str, reserved: tuple[str, ...] = ("api/",)) -> None:
    """reserved: address beginnings that are never the page (an unknown /api/... is a 404, not index.html)."""

    @api.get("/{path:path}")
    def page(path: str) -> Response:
        if path.startswith(reserved):
            raise HTTPException(404, "No such address.")
        if web_dir is None or not (web_dir / "index.html").is_file():
            return PlainTextResponse(f"{shown}'s web page isn't built yet.", status_code=503)
        root = web_dir.resolve()
        wanted = (root / path).resolve()
        if path and wanted.is_file() and wanted.is_relative_to(root):
            return FileResponse(wanted)
        return FileResponse(root / "index.html")
