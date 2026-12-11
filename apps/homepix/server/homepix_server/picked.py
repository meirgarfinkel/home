# SPDX-License-Identifier: AGPL-3.0-or-later
"""Photos picked on a page (Declutter's, the timeline's selection): ids, each with the fingerprint it showed."""

from pydantic import BaseModel

from .db import Index


class Picked(BaseModel):
    ids: list[int]
    # what each showed when picked: an id whose photo is now another (its own gone, the id given to a new photo
    # since the page was opened) is left alone
    fingerprints: list[str] | None = None

    def refs(self, index: Index) -> list:
        fps = self.fingerprints if self.fingerprints is not None else [None] * len(self.ids)
        out = []
        for i, fp in zip(self.ids, fps, strict=False):
            ref = index.item(i)
            if ref is not None and fp in (None, ref.fingerprint):
                out.append(ref)
        return out
