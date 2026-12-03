# SPDX-License-Identifier: AGPL-3.0-or-later
"""Moving, copying and trashing files: never overwriting one, never losing one (even if the server is killed
partway), undo and redo, and the index matching the disk after each. Ported from the old homepix's tests.
Every test has its own Trash (XDG_DATA_HOME), never the owner's."""

import datetime as dt
import errno
import hashlib
import os
import random
import subprocess
import sys
import textwrap
import urllib.parse
from pathlib import Path

import pytest
from synthetic import write_photo

from homepix_server import fileops as fo
from homepix_server import safefs
from homepix_server.db import Index
from homepix_server.indexer import Indexer
from homepix_server.media.fingerprint import quick_hash


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    lib = tmp_path / "lib"
    lib.mkdir()
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    return index, indexer, lib


_n = 0


def make(home, names) -> dict[str, Path]:
    """Photos with unique content at these paths in the library, indexed."""
    global _n
    index, indexer, lib = home
    paths = {}
    for name in names:
        _n += 1
        write_photo(lib / name, dt.datetime(2024, 5, 1, 10, 0, _n % 60), random.Random(_n), size=(64, 48))
        paths[name] = lib / name
    indexer.run_pass()
    return paths


def digest(p) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def contents(lib) -> dict[str, str]:
    """{path relative to lib: digest} for every file, hidden ones included (not HomePix's own folder)."""
    out = {}
    for d, dirs, names in os.walk(lib):
        dirs[:] = [x for x in dirs if x != ".homepix"]
        for n in names:
            p = os.path.join(d, n)
            out[os.path.relpath(p, lib).replace(os.sep, "/")] = digest(p)
    return out


def index_matches_disk(index, lib):
    """Every indexed path exists with its own bytes, and every photo on disk is indexed at its own path."""
    rows = dict(index.db.execute("SELECT rel_path, fingerprint FROM items").fetchall())
    on_disk = {p for p in contents(lib) if not os.path.basename(p).startswith(".") and p.endswith(".jpg")}
    assert set(rows) == on_disk
    for rel, fp in rows.items():
        assert quick_hash(lib / rel, (lib / rel).stat().st_size) == fp, rel


def no_leftovers(lib):
    assert [p for p in contents(lib) if os.path.basename(p).startswith(".homepix-")] == []


def trashed(tmp_path) -> list[Path]:
    return sorted((tmp_path / "share" / "Trash" / "files").glob("*"))


def trash_records(tmp_path) -> list[str]:
    out = []
    for info in sorted((tmp_path / "share" / "Trash" / "info").glob("*.trashinfo")):
        line = next(x for x in info.read_text().splitlines() if x.startswith("Path="))
        out.append(urllib.parse.unquote(line[5:]))
    return out


def state(index) -> str:
    return index.db.execute("SELECT state FROM ops ORDER BY id DESC LIMIT 1").fetchone()[0]


# --- never overwriting: the cases that once lost 511 photos --------------------------------------------


def test_a_name_wanted_by_one_file_and_held_by_another_that_moves_on(home):
    index, _, lib = home
    p = make(home, ["clean-10.jpg", "clean.jpg"])
    a, b = digest(p["clean-10.jpg"]), digest(p["clean.jpg"])
    pairs = [(lib / "clean-10.jpg", lib / "clean.jpg"), (lib / "clean.jpg", lib / "clean_65.jpg")]
    fo.run(index, "rename", "test", fo.plan_moves(pairs))
    assert contents(lib) == {"clean.jpg": a, "clean_65.jpg": b}
    index_matches_disk(index, lib)


def test_two_files_swap_names(home):
    index, _, lib = home
    make(home, ["a.jpg", "b.jpg"])
    before = contents(lib)
    fo.run(index, "rename", "swap", fo.plan_moves([(lib / "a.jpg", lib / "b.jpg"), (lib / "b.jpg", lib / "a.jpg")]))
    assert contents(lib) == {"a.jpg": before["b.jpg"], "b.jpg": before["a.jpg"]}
    index_matches_disk(index, lib)


def test_a_chain_of_five(home):
    index, _, lib = home
    make(home, [f"{i}.jpg" for i in range(5)])
    before = contents(lib)
    fo.run(index, "rename", "shift", fo.plan_moves([(lib / f"{i}.jpg", lib / f"{i + 1}.jpg") for i in range(5)]))
    assert contents(lib) == {f"{i + 1}.jpg": before[f"{i}.jpg"] for i in range(5)}
    index_matches_disk(index, lib)


def test_a_taken_name_gets_a_number_and_nothing_is_replaced(home):
    index, _, lib = home
    make(home, ["a.jpg", "b.jpg", "b_1.jpg"])
    before = contents(lib)
    fo.run(index, "rename", "test", fo.plan_moves([(lib / "a.jpg", lib / "b.jpg")]))
    assert contents(lib) == {"b.jpg": before["b.jpg"], "b_1.jpg": before["b_1.jpg"], "b_2.jpg": before["a.jpg"]}
    index_matches_disk(index, lib)


def test_two_files_wanting_the_same_name(home):
    index, _, lib = home
    make(home, ["x/a.jpg", "y/a.jpg"])
    before = contents(lib)
    fo.run(index, "move", "test", fo.plan_into([lib / "x/a.jpg", lib / "y/a.jpg"], lib / "z", "move"))
    assert contents(lib) == {"z/a.jpg": before["x/a.jpg"], "z/a_1.jpg": before["y/a.jpg"]}
    index_matches_disk(index, lib)


def test_a_name_taken_after_planning(home):
    index, _, lib = home
    make(home, ["a.jpg"])
    steps = fo.plan_moves([(lib / "a.jpg", lib / "b.jpg")])
    (lib / "b.jpg").write_bytes(b"arrived meanwhile")
    fo.run(index, "rename", "test", steps)
    assert (lib / "b.jpg").read_bytes() == b"arrived meanwhile"
    assert (lib / "b_1.jpg").exists()


# --- copy, Trash, undo, redo ---------------------------------------------------------------------------


def test_copy_keeps_the_original_and_indexes_the_copy(home):
    index, _, lib = home
    make(home, ["a.jpg"])
    fo.run(index, "copy", "test", fo.plan_into([lib / "a.jpg"], lib / "copies", "copy"))
    assert digest(lib / "a.jpg") == digest(lib / "copies/a.jpg")
    index_matches_disk(index, lib)


def test_trash_goes_to_the_desktop_trash_and_restores(home, tmp_path):
    index, _, lib = home
    make(home, ["a.jpg", "b.jpg"])
    before = contents(lib)
    fo.run(index, "trash", "test", fo.plan_trash([lib / "a.jpg"]))
    assert [digest(f) for f in trashed(tmp_path)] == [before["a.jpg"]]
    assert trash_records(tmp_path) == [str(lib / "a.jpg")]
    index_matches_disk(index, lib)
    fo.undo(index)
    assert contents(lib) == before
    assert trashed(tmp_path) == [] and trash_records(tmp_path) == []
    index_matches_disk(index, lib)


def test_trash_then_undo_puts_the_item_back_without_reading_it(home, monkeypatch):
    index, _, lib = home
    make(home, ["2024/IMG_1.jpg", "2024/IMG_2.jpg"])  # (not the newest row: its id isn't simply the next one)
    lib_id = index.libraries()[0].id
    item = index.item_at(lib_id, "2024/IMG_1.jpg")
    assert item.id < index.item_at(lib_id, "2024/IMG_2.jpg").id
    fo.run(index, "trash", "Deleted IMG_1.jpg", fo.plan_trash([str(lib / "2024/IMG_1.jpg")]))
    assert index.item_at(lib_id, "2024/IMG_1.jpg") is None and not (lib / "2024/IMG_1.jpg").exists()

    def boom(*a, **k):
        raise AssertionError("undo read the photo again")

    monkeypatch.setattr("homepix_server.indexer.load_photo", boom)
    fo.undo(index)
    back = index.item_at(lib_id, "2024/IMG_1.jpg")
    assert back is not None and back.fingerprint == item.fingerprint and back.taken == item.taken
    assert back.id == item.id  # the same item: links to it (/photo/<id>) still work
    assert (lib / "2024/IMG_1.jpg").is_file()


def test_two_photos_with_the_same_name_in_the_trash(home, tmp_path):
    index, _, lib = home
    make(home, ["x/a.jpg", "y/a.jpg"])
    fo.run(index, "trash", "test", fo.plan_trash([lib / "x/a.jpg", lib / "y/a.jpg"]))
    assert len(trashed(tmp_path)) == 2
    assert sorted(trash_records(tmp_path)) == [str(lib / "x/a.jpg"), str(lib / "y/a.jpg")]
    fo.undo(index)
    assert sorted(contents(lib)) == ["x/a.jpg", "y/a.jpg"]


def test_a_file_left_in_the_trash_doesnt_block_trashing_one_of_its_name(home):
    from homepix_server import trash

    index, _, lib = home
    make(home, ["a.jpg"])
    folder, _ = trash.trash_for(lib / "a.jpg")
    (folder / "files" / "a.jpg").write_bytes(b"left by another program, with no info file")
    res = fo.run(index, "trash", "test", fo.plan_trash([str(lib / "a.jpg")]))
    assert res.finished == 1 and not (lib / "a.jpg").exists()


def test_a_file_gone_since_planning_is_skipped(home):
    index, _, lib = home
    make(home, ["a.jpg", "b.jpg"])
    steps = fo.plan_trash([lib / "a.jpg", lib / "b.jpg"])
    os.remove(lib / "a.jpg")  # outside HomePix
    res = fo.run(index, "trash", "Deleted 2 photos", steps)
    assert res.finished == 1 and res.skipped[0][0] == str(lib / "a.jpg")
    assert state(index) == "done"


def test_undo_remakes_a_folder_that_was_removed(home):
    index, _, lib = home
    make(home, ["Trip/IMG_9.jpg"])
    fo.run(index, "trash", "test", fo.plan_trash([str(lib / "Trip/IMG_9.jpg")]))
    (lib / "Trip").rmdir()
    fo.undo(index)
    assert (lib / "Trip/IMG_9.jpg").is_file()
    index_matches_disk(index, lib)


def test_undo_redo_and_new_work_clears_redo(home):
    index, _, lib = home
    make(home, ["a.jpg", "b.jpg"])
    start = contents(lib)
    fo.run(index, "rename", "rename a", fo.plan_moves([(lib / "a.jpg", lib / "first.jpg")]))
    renamed = contents(lib)
    fo.run(index, "move", "move b", fo.plan_into([lib / "b.jpg"], lib / "sub", "move"))
    moved = contents(lib)

    assert fo.undo(index).finished == 1
    assert contents(lib) == renamed
    assert fo.undo(index).finished == 1
    assert contents(lib) == start
    assert fo.undo(index) is None
    index_matches_disk(index, lib)

    fo.redo(index)
    assert contents(lib) == renamed
    fo.redo(index)
    assert contents(lib) == moved
    assert fo.redo(index) is None
    index_matches_disk(index, lib)

    fo.undo(index)
    fo.run(index, "copy", "new", fo.plan_into([lib / "first.jpg"], lib / "c", "copy"))
    assert fo.can_redo(index) is None  # doing something new drops what could be redone
    fo.undo(index)  # undoing a copy puts the copy in the Trash
    assert contents(lib) == renamed
    index_matches_disk(index, lib)


def test_undo_skips_a_file_moved_away_since(home):
    index, _, lib = home
    make(home, ["a.jpg", "b.jpg"])
    fo.run(index, "move", "test", fo.plan_into([lib / "a.jpg", lib / "b.jpg"], lib / "sub", "move"))
    os.rename(lib / "sub/a.jpg", lib / "elsewhere.jpg")
    result = fo.undo(index)
    assert result.finished == 1 and len(result.skipped) == 1
    assert (lib / "b.jpg").exists() and (lib / "elsewhere.jpg").exists()


def test_stopping_partway_keeps_what_was_done_and_undo_takes_it_back(home):
    index, _, lib = home
    make(home, [f"{i}.jpg" for i in range(6)])
    before = contents(lib)
    calls = []
    result = fo.run(
        index, "copy", "test", fo.plan_into([lib / f"{i}.jpg" for i in range(6)], lib / "c", "copy"),
        should_stop=lambda: len(calls) >= 3, progress=lambda d, t: calls.append(d),
    )  # fmt: skip
    assert result.stopped and result.finished == 3
    assert len(os.listdir(lib / "c")) == 3
    index_matches_disk(index, lib)
    fo.undo(index)
    assert contents(lib) == before


# --- killed partway ------------------------------------------------------------------------------------

KILLER = textwrap.dedent("""
    import os, sys
    from pathlib import Path
    from homepix_server import fileops
    from homepix_server.db import Index
    db, lib, action, after = Path(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4])
    count = 0
    def die_soon(real):
        def wrapped(*a, **k):
            global count
            out = real(*a, **k)
            count += 1
            if count >= after:
                os._exit(9)  # killed, with no clean-up at all
            return out
        return wrapped
    fileops.rename_noreplace = die_soon(fileops.rename_noreplace)
    fileops.move_file = die_soon(fileops.move_file)
    fileops.copy_file = die_soon(fileops.copy_file)
    fileops.trashcan.send = die_soon(fileops.trashcan.send)
    index = Index(db)
    names = sorted(n for n in os.listdir(lib) if n.endswith(".jpg"))
    paths = [os.path.join(lib, n) for n in names]
    if action == "shift":
        steps = fileops.plan_moves([(p, os.path.join(lib, names[(i + 1) % len(names)])) for i, p in enumerate(paths)])
    elif action == "move":
        steps = fileops.plan_into(paths, os.path.join(lib, "sub"), "move")
    elif action == "copy":
        steps = fileops.plan_into(paths, os.path.join(lib, "sub"), "copy")
    else:
        steps = fileops.plan_trash(paths)
    fileops.run(index, action, "test", steps)
    os._exit(0)
""")


@pytest.mark.parametrize(
    "action,after",
    [("shift", n) for n in range(1, 8)]
    + [("move", n) for n in range(1, 8)]
    + [("copy", n) for n in range(1, 4)]
    + [("trash", n) for n in range(1, 4)],
)
def test_killed_partway_loses_nothing(home, tmp_path, action, after):
    index, _, lib = home
    make(home, [f"{i}.jpg" for i in range(4)])
    before = sorted(contents(lib).values())
    script = tmp_path / "killer.py"
    script.write_text(KILLER)
    p = subprocess.run([sys.executable, str(script), str(tmp_path / "data" / "index.db"), str(lib), action, str(after)])
    assert p.returncode == 9

    notes = fo.recover(index)
    assert len(notes) == 1
    no_leftovers(lib)
    index_matches_disk(index, lib)
    now = sorted(list(contents(lib).values()) + [digest(f) for f in trashed(tmp_path)])
    if action == "copy":
        assert set(now) == set(before) and len(now) >= len(before)
    else:
        assert now == before  # every photo exactly once

    fo.undo(index)  # and what was done before the crash can be taken back
    assert sorted(contents(lib).values()) == before
    index_matches_disk(index, lib)


# --- odd cases ------------------------------------------------------------------------------------------


def test_a_move_to_another_drive_copies_checks_and_removes(home, monkeypatch):
    index, _, lib = home
    make(home, ["a.jpg"])
    before = contents(lib)
    real = safefs.rename_noreplace

    def across(src, dst):  # "drive" = top folder under lib
        if os.path.relpath(src, lib).split(os.sep)[0] != os.path.relpath(dst, lib).split(os.sep)[0]:
            raise OSError(errno.EXDEV, "cross-device link")
        real(src, dst)

    monkeypatch.setattr(safefs, "rename_noreplace", across)
    fo.run(index, "move", "test", fo.plan_into([lib / "a.jpg"], lib / "drive", "move"))
    assert contents(lib) == {"drive/a.jpg": before["a.jpg"]}
    index_matches_disk(index, lib)


def test_a_move_onto_a_name_the_index_still_holds(home):
    """x.jpg was deleted in the file manager and indexing hasn't caught up: moving y.jpg to x.jpg works."""
    index, _, lib = home
    make(home, ["x.jpg", "y.jpg"])
    os.remove(lib / "x.jpg")
    res = fo.run(index, "move", "test", [{"action": "move", "src": str(lib / "y.jpg"), "dst": str(lib / "x.jpg")}])
    assert res.finished == 1 and not res.skipped
    assert state(index) == "done"
    index_matches_disk(index, lib)


@pytest.mark.skipif(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0), reason="read-only folders")
def test_a_move_that_cant_finish_is_never_left_hidden(home):
    index, _, lib = home
    make(home, ["a.jpg", "b.jpg"])
    shut = lib / "shut"
    shut.mkdir()
    shut.chmod(0o500)
    try:
        res = fo.run(index, "move", "test", [
            {"action": "move", "src": str(lib / "a.jpg"), "dst": str(lib / "b.jpg")},
            {"action": "move", "src": str(lib / "b.jpg"), "dst": str(shut / "b.jpg")},
        ])  # fmt: skip
    finally:
        shut.chmod(0o700)
    no_leftovers(lib)
    index_matches_disk(index, lib)
    assert sorted(os.listdir(lib)) == [".homepix", "b.jpg", "b_1.jpg", "shut"] or sorted(
        x for x in os.listdir(lib) if x != ".homepix"
    ) == ["b.jpg", "b_1.jpg", "shut"]
    assert len(res.skipped) == 1 and "b_1.jpg" in res.skipped[0][1]
    assert state(index) == "done"


def test_an_unexpected_error_skips_that_file_only(home, monkeypatch):
    index, _, lib = home
    make(home, ["a.jpg", "b.jpg", "c.jpg"])
    real = fo.copy_file

    def copy(src, dst, partial):
        if str(src).endswith("b.jpg"):
            raise RuntimeError("something odd")
        real(src, dst, partial)

    monkeypatch.setattr(fo, "copy_file", copy)
    res = fo.run(
        index, "copy", "test", fo.plan_into([lib / n for n in ("a.jpg", "b.jpg", "c.jpg")], lib / "sub", "copy")
    )
    assert res.finished == 2 and [os.path.basename(p) for p, _ in res.skipped] == ["b.jpg"]
    assert state(index) == "done"
    index_matches_disk(index, lib)


def test_a_copy_that_fails_partway_leaves_nothing_hidden(home, monkeypatch):
    index, _, lib = home
    make(home, ["a.jpg"])

    def full(src, partial):
        with open(partial, "xb") as f:
            f.write(b"half")
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(safefs, "_copy_to_partial", full)
    res = fo.run(index, "copy", "test", fo.plan_into([lib / "a.jpg"], lib / "sub", "copy"))
    assert res.finished == 0 and len(res.skipped) == 1
    no_leftovers(lib)


def test_indexing_afterwards_has_nothing_to_do(home, monkeypatch):
    index, indexer, lib = home
    make(home, ["a.jpg", "b.jpg", "c.jpg"])
    fo.run(index, "move", "m", fo.plan_into([lib / "a.jpg"], lib / "sub", "move"))
    fo.run(index, "copy", "c", fo.plan_into([lib / "b.jpg"], lib / "sub", "copy"))
    fo.run(index, "rename", "r", fo.plan_moves([(lib / "c.jpg", lib / "renamed.jpg")]))
    fo.run(index, "trash", "t", fo.plan_trash([lib / "b.jpg"]))
    read = []
    real = indexer._read
    monkeypatch.setattr(indexer, "_read", lambda *a, **k: read.append(a[1]) or real(*a, **k))
    indexer.run_pass()
    assert read == []  # nothing new to read: the index already has every change
    index_matches_disk(index, lib)


# --- what travels with a photo: sidecars and a Live Photo's movie ----------------------------------------


def files(folder) -> list[str]:
    return sorted(x for x in os.listdir(folder) if x != ".homepix")


def test_trash_takes_the_sidecars_and_undo_brings_them_back(home, tmp_path):
    index, _, lib = home
    make(home, ["IMG_1.jpg", "IMG_2.jpg"])
    (lib / "IMG_1.jpg.xmp").write_text("x")
    (lib / "IMG_1.json").write_text("j")
    (lib / "IMG_2.xmp").write_text("other")
    before = contents(lib)
    fo.run(index, "trash", "test", fo.plan_trash(fo.with_companions(index, [lib / "IMG_1.jpg"])))
    assert files(lib) == ["IMG_2.jpg", "IMG_2.xmp"]
    assert len(trashed(tmp_path)) == 3
    fo.undo(index)
    assert contents(lib) == before


def test_a_sidecar_named_by_the_stem_stays_with_another_file_of_that_name(home):
    index, _, lib = home
    make(home, ["IMG_1.jpg"])
    (lib / "IMG_1.dng").write_bytes(b"raw")  # a RAW and its JPEG: IMG_1.xmp is shared
    (lib / "IMG_1.xmp").write_text("x")
    fo.run(index, "trash", "test", fo.plan_trash(fo.with_companions(index, [lib / "IMG_1.jpg"])))
    assert files(lib) == ["IMG_1.dng", "IMG_1.xmp"]


def test_a_moved_photo_renamed_to_fit_keeps_its_sidecars_matching(home):
    index, _, lib = home
    make(home, ["IMG_1.jpg", "sub/IMG_1.jpg"])
    (lib / "IMG_1.jpg.xmp").write_text("x")
    (lib / "IMG_1.aae").write_text("a")
    fo.run(index, "move", "test", fo.plan_into(fo.with_companions(index, [lib / "IMG_1.jpg"]), lib / "sub", "move"))
    # sub already has an IMG_1.jpg: the photo becomes IMG_1_1.jpg, and its sidecars follow it
    assert files(lib / "sub") == ["IMG_1.jpg", "IMG_1_1.aae", "IMG_1_1.jpg", "IMG_1_1.jpg.xmp"]
    assert files(lib) == ["sub"]


def test_copy_takes_the_sidecars(home):
    index, _, lib = home
    make(home, ["IMG_1.jpg"])
    (lib / "IMG_1.xmp").write_text("x")
    (lib / "out").mkdir()
    fo.run(index, "copy", "test", fo.plan_into(fo.with_companions(index, [lib / "IMG_1.jpg"]), lib / "out", "copy"))
    assert files(lib / "out") == ["IMG_1.jpg", "IMG_1.xmp"]
    assert {"IMG_1.jpg", "IMG_1.xmp"} <= set(os.listdir(lib))  # the originals stay


def test_trash_takes_a_live_photos_movie_and_undo_brings_it_back(home, tmp_path):
    from synthetic import write_video

    index, indexer, lib = home
    rng = random.Random(7)
    write_photo(lib / "IMG_5.HEIC", dt.datetime(2024, 6, 1, 9), rng, size=(64, 48))
    write_video(lib / "IMG_5.MOV", rng, frames=15)
    indexer.run_pass()
    lib_id = index.libraries()[0].id
    live = index.item_at(lib_id, "IMG_5.HEIC")
    assert live.kind == "live" and live.movie_rel_path == "IMG_5.MOV"
    assert fo.with_companions(index, [lib / "IMG_5.HEIC"]) == [str(lib / "IMG_5.HEIC"), str(lib / "IMG_5.MOV")]
    fo.run(index, "trash", "test", fo.plan_trash(fo.with_companions(index, [lib / "IMG_5.HEIC"])))
    assert files(lib) == [] and len(trashed(tmp_path)) == 2
    fo.undo(index)
    assert files(lib) == ["IMG_5.HEIC", "IMG_5.MOV"]
    back = index.item_at(lib_id, "IMG_5.HEIC")
    assert back.kind == "live" and back.movie_rel_path == "IMG_5.MOV"
    assert index.db.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 1  # still one item


def test_undo_into_a_left_out_folder_keeps_the_photo_hidden(home):
    index, _, lib = home
    make(home, ["2015/a.jpg", "2016/b.jpg"])
    lib_id = index.libraries()[0].id
    fo.run(index, "trash", "Deleted a.jpg", fo.plan_trash([str(lib / "2015/a.jpg")]))
    index.leave_out(lib_id, "2015")
    fo.undo(index)
    assert (lib / "2015/a.jpg").is_file()
    assert index.item_at(lib_id, "2015/a.jpg") is None  # hidden, like the rest of its folder
    assert index.hidden_count(lib_id, "2015") == 1
    assert index.months() == [(202405, 1)]


def _moving_drive(tmp_path, monkeypatch):
    """A fake removable drive whose mount point the test can change; its library holds a.jpg, indexed."""
    from homepix_server import drives

    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    mount = {"at": tmp_path / "m1"}

    def identify(path):
        p = Path(os.path.abspath(path))
        rel = p.relative_to(mount["at"]).as_posix() if p != mount["at"] else ""
        return drives.DriveRef("uuid:fake", rel, mount["at"], p.name)

    def locate(drive_id, rel):
        folder = mount["at"] / rel if rel else mount["at"]
        return folder if drive_id == "uuid:fake" and folder.is_dir() else None

    monkeypatch.setattr(drives, "identify", identify)
    monkeypatch.setattr(drives, "locate", locate)
    lib = tmp_path / "m1" / "lib"
    write_photo(lib / "a.jpg", dt.datetime(2024, 5, 1, 10), random.Random(1), size=(64, 48))
    index = Index(tmp_path / "data" / "index.db")
    indexer = Indexer(index, tmp_path / "data" / "thumbs")
    indexer.add_folder(lib)
    indexer.run_pass()
    return index, lib, mount


def _remount(tmp_path, mount):
    (tmp_path / "m1").rename(tmp_path / "m2")
    mount["at"] = tmp_path / "m2"


def test_undo_after_the_drive_comes_back_elsewhere(tmp_path, monkeypatch):
    """A removable drive unplugged and plugged back in at another mount point: Undo still finds its files."""
    index, lib, mount = _moving_drive(tmp_path, monkeypatch)
    fo.run(index, "rename", "Renamed a.jpg", fo.plan_moves([(str(lib / "a.jpg"), str(lib / "b.jpg"))]))
    _remount(tmp_path, mount)
    fo.undo(index)
    assert (tmp_path / "m2" / "lib" / "a.jpg").is_file()
    assert not (tmp_path / "m2" / "lib" / "b.jpg").exists()
    assert fo.can_undo(index) is None


def test_undo_of_a_trash_after_the_drive_comes_back_elsewhere(tmp_path, monkeypatch):
    index, lib, mount = _moving_drive(tmp_path, monkeypatch)
    monkeypatch.setattr(
        fo.trashcan, "trash_for", lambda path: (fo.trashcan._with_subfolders(Path(mount["at"]) / ".Trash-test"), None)
    )
    fo.run(index, "trash", "Deleted a.jpg", fo.plan_trash([str(lib / "a.jpg")]))
    assert not (lib / "a.jpg").exists()
    _remount(tmp_path, mount)
    fo.undo(index)
    assert (tmp_path / "m2" / "lib" / "a.jpg").is_file()
    assert index.count(index.libraries()[0].id) == 1


def _two_cards(tmp_path, monkeypatch):
    """A card reader at one mount point; which card is in it is `inserted["id"]` (cameras of one make share a
    label, so another card mounts at the same place)."""
    from homepix_server import drives

    card = tmp_path / "media" / "EOS_DIGITAL"
    inserted = {"id": "uuid:cardA"}

    def identify(path):
        p = Path(os.path.abspath(path))
        if p == card or card in p.parents:
            return drives.DriveRef(inserted["id"], p.relative_to(card).as_posix() if p != card else "", card, p.name)
        return drives.DriveRef("uuid:home", p.as_posix().lstrip("/"), Path("/"), p.name)

    def locate(drive_id, rel):
        if drive_id == "uuid:home":
            f = Path("/" + rel)
        elif drive_id == inserted["id"]:
            f = card / rel if rel else card
        else:
            return None
        return f if f.is_dir() else None

    monkeypatch.setattr(drives, "identify", identify)
    monkeypatch.setattr(drives, "locate", locate)
    (card / "DCIM").mkdir(parents=True)
    return card, inserted


def test_recover_waits_while_another_card_is_where_the_first_was(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    card, inserted = _two_cards(tmp_path, monkeypatch)
    lib = tmp_path / "lib"
    lib.mkdir()
    for i in range(3):
        write_photo(card / "DCIM" / f"IMG_{i}.JPG", dt.datetime(2024, 5, 1, 10, i), random.Random(i), size=(64, 48))
    index = Index(tmp_path / "data" / "index.db")
    Indexer(index, tmp_path / "data" / "thumbs").add_folder(lib)
    real, calls = fo.move_file, {"n": 0}

    def dying(*a, **k):
        calls["n"] += 1
        if calls["n"] == 2:
            raise KeyboardInterrupt  # power lost during the second phase
        return real(*a, **k)

    monkeypatch.setattr(fo, "move_file", dying)
    steps = [{"action": "move", "src": str(card / "DCIM" / f"IMG_{i}.JPG"), "dst": str(lib / f"IMG_{i}.JPG")}
             for i in range(3)]  # fmt: skip
    with pytest.raises(KeyboardInterrupt):
        fo.run(index, "import", "Imported 3 photos", steps)
    monkeypatch.setattr(fo, "move_file", real)
    card.rename(tmp_path / "cardA")  # card A out, card B in at the same place
    (card / "DCIM").mkdir(parents=True)
    inserted["id"] = "uuid:cardB"
    fo.recover(index)
    assert index.db.execute("SELECT state FROM ops").fetchall() == [("running",)]  # waits for card A
    card.rename(tmp_path / "cardB")
    (tmp_path / "cardA").rename(card)
    inserted["id"] = "uuid:cardA"
    fo.recover(index)
    assert sorted(p.name for p in lib.iterdir()) == ["IMG_0.JPG", "IMG_1.JPG", "IMG_2.JPG"]
    assert list((card / "DCIM").iterdir()) == []


def test_undo_leaves_another_card_alone(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    card, inserted = _two_cards(tmp_path, monkeypatch)
    lib = tmp_path / "lib"
    lib.mkdir()
    write_photo(card / "DCIM" / "IMG_1.JPG", dt.datetime(2024, 5, 1, 10), random.Random(1), size=(64, 48))
    index = Index(tmp_path / "data" / "index.db")
    Indexer(index, tmp_path / "data" / "thumbs").add_folder(lib)
    fo.run(index, "import", "Imported 1 photo",
           [{"action": "move", "src": str(card / "DCIM" / "IMG_1.JPG"), "dst": str(lib / "IMG_1.JPG")}])  # fmt: skip
    inserted["id"] = "uuid:cardB"  # card A out, card B in at the same place
    write_photo(card / "DCIM" / "OTHER.JPG", dt.datetime(2024, 6, 1, 10), random.Random(2), size=(64, 48))
    result = fo.undo(index)
    assert sorted(p.name for p in (card / "DCIM").iterdir()) == ["OTHER.JPG"]
    assert (lib / "IMG_1.JPG").is_file()
    assert [why for _, why in result.skipped] == ["its drive isn't connected"]
