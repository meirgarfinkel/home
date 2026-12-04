# SPDX-License-Identifier: AGPL-3.0-or-later
"""The search API (the search design): `GET /api/search?q=` gives how the search was read and the photos found,
each group in the timeline's shape, so the page shows and walks them as it does a month."""

import asyncio

from fastapi import FastAPI, HTTPException

from ..db import Index
from .engine import Search


def register(api: FastAPI, index: Index, search: Search) -> None:
    @api.get("/api/search")
    async def run(q: str = "") -> dict:
        if not q.strip():
            raise HTTPException(400, "Type something to search for.")
        found = await asyncio.to_thread(search.run, q)
        groups = []
        for g in found.groups:
            items = index.items_in_order(g.ids)
            groups.append({
                "key": g.key, "title": g.title, "ids": items.ids, "kinds": items.kinds,
                "durations": {str(k): v for k, v in items.durations.items()},
                "fingerprints": items.fingerprints, "shapes": items.shapes,
            })  # fmt: skip
        return {
            "parts": found.parts,
            "which": [{"word": w.word, "names": w.names} for w in found.which],
            "groups": groups,
            "total": found.total,
            "reading": {"done": found.reading[0], "total": found.reading[1]},
            "problem": found.problem,
            "nothing": found.nothing,
        }
