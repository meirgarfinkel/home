# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the index knows about a photo by its fingerprint (its faces, that it was read for faces, its search
reading, "not duplicates" pairs, kept on Declutter) follows it when writing details into its file gives it a new
one (ADR 0025).

While another item still has the old fingerprint (a copy with the same bytes), it's copied, not moved: that copy
keeps what it had. What's already at the new fingerprint is kept, and the old one's then let go (Undo, coming
back to where the copies were made)."""

import sqlite3

FACE_COLUMNS = "x, y, w, h, score, emb, person_id, locked, hidden, not_person, px"


def follow(db: sqlite3.Connection, old: str, new: str) -> None:
    """In the caller's transaction, after the item's own row has its new fingerprint."""
    if old == new:
        return
    still = db.execute("SELECT 1 FROM items WHERE fingerprint = ? LIMIT 1", (old,)).fetchone() is not None
    # faces: no key of their own to merge on, so only taken over when the new fingerprint has none
    if db.execute("SELECT 1 FROM faces WHERE fingerprint = ? LIMIT 1", (new,)).fetchone() is None:
        if still:
            db.execute(
                f"INSERT INTO faces (fingerprint, {FACE_COLUMNS}) SELECT ?, {FACE_COLUMNS} FROM faces "
                "WHERE fingerprint = ? ORDER BY id",
                (new, old),
            )
        else:
            db.execute("UPDATE faces SET fingerprint = ? WHERE fingerprint = ?", (new, old))
    for table in ("faces_read", "declutter_kept", "search_vectors"):
        cols = "fingerprint, vec" if table == "search_vectors" else "fingerprint"
        rest = ", vec" if table == "search_vectors" else ""
        db.execute(f"INSERT OR IGNORE INTO {table} ({cols}) SELECT ?{rest} FROM {table} WHERE fingerprint = ?",
                   (new, old))  # fmt: skip
    pairs = db.execute("SELECT a, b FROM dup_apart WHERE a = ?1 OR b = ?1", (old,)).fetchall()
    db.executemany(
        "INSERT OR IGNORE INTO dup_apart (a, b) VALUES (?, ?)",
        [tuple(sorted((new if a == old else a, new if b == old else b))) for a, b in pairs],
    )
    if not still:  # the old fingerprint is no one's now
        db.execute("DELETE FROM faces WHERE fingerprint = ?", (old,))
        db.execute("DELETE FROM faces_read WHERE fingerprint = ?", (old,))
        db.execute("DELETE FROM search_vectors WHERE fingerprint = ?", (old,))
        db.execute("DELETE FROM declutter_kept WHERE fingerprint = ?", (old,))
        db.execute("DELETE FROM dup_apart WHERE a = ?1 OR b = ?1", (old,))
