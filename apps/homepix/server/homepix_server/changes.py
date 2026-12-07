# SPDX-License-Identifier: AGPL-3.0-or-later
"""One change to files at a time (PIX-4.6). Changes are queued and done in order on their own thread; one asked
for while another runs waits its turn and isn't lost. While a change runs it holds `held`, which the indexer
takes around scanning and indexing a library, so the two never interleave. Stopping waits for the change under
way. Undo and redo go through the same queue.

A change's plan is made when its turn comes, so it sees the files as they are then.
"""

import json
import logging
import queue
import threading
from collections.abc import Callable

from . import fileops
from .db import Index

log = logging.getLogger("homepix.changes")


class Changes:
    def __init__(self, index: Index):
        self.index = index
        self.held = threading.Lock()
        self._queue: queue.Queue = queue.Queue()
        self._jobs: dict[int, dict] = {}
        self._last: int | None = None
        self._n = 0
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    # --- control ---------------------------------------------------------------------------------------

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="changes", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Waits for the change under way (and any already queued)."""
        if self._thread is None:
            return
        self._queue.put(None)
        self._thread.join()
        self._thread = None

    # --- asking ----------------------------------------------------------------------------------------

    def submit(self, kind: str, summary: str, plan: Callable[[], list[dict]]) -> int:
        """Queue a change; returns its ticket."""
        return self.add(summary, lambda: fileops.run(self.index, kind, summary, plan()))

    def undo(self) -> int:
        op = fileops.can_undo(self.index)
        return self.add(f"Undo: {op['summary']}" if op else "Undo", lambda: fileops.undo(self.index))

    def redo(self) -> int:
        return self.add("Redo", lambda: fileops.redo(self.index))

    def add(self, summary: str, work) -> int:
        """Queue any work that changes files (an import's batch); returns its ticket."""
        with self._lock:
            self._n += 1
            ticket = self._n
            self._jobs[ticket] = {"summary": summary, "state": "waiting", "done": threading.Event(), "work": work}
            self._last = ticket
        self._queue.put(ticket)
        return ticket

    def wait(self, ticket: int, timeout: float | None = None) -> None:
        job = self._jobs.get(ticket)
        if job:
            job["done"].wait(timeout)

    def done(self, ticket: int) -> bool:
        job = self._jobs.get(ticket)
        return bool(job) and job["state"] == "done"

    def failure(self, ticket: int) -> str | None:
        """Why a finished change did nothing at all (every file skipped), or None."""
        result = (self._jobs.get(ticket) or {}).get("result")
        if result is None or result.finished or not result.skipped:
            return None
        return result.skipped[0][1]

    def skipped(self, ticket: int) -> list[tuple[str, str]]:
        """The files a finished change left as they were, and why: [(path, why)]."""
        result = (self._jobs.get(ticket) or {}).get("result")
        return list(result.skipped) if result is not None else []

    def error(self, ticket: int) -> Exception | None:
        """What a change raised instead of being done (a plan that found the files had changed), or None."""
        return (self._jobs.get(ticket) or {}).get("error")

    # --- what's going on -------------------------------------------------------------------------------

    def busy(self) -> bool:
        with self._lock:
            return any(j["state"] in ("waiting", "running") for j in self._jobs.values())

    def last(self) -> dict | None:
        """The last change asked for: what it is, whether it's waiting, running or done, and whether Undo and
        Redo can be offered now, and what each would take back."""
        with self._lock:
            job = self._jobs.get(self._last) if self._last else None
            if job and job["state"] in ("waiting", "running"):
                return {
                    "summary": job["summary"], "state": job["state"], "canUndo": False, "canRedo": False,
                    "undo": None, "redo": None, "problem": None,
                }  # fmt: skip
        with self.index.lock:
            r = self.index.db.execute("SELECT id, summary, state FROM ops ORDER BY id DESC LIMIT 1").fetchone()
            if r is None:
                return None
            did = self.index.db.execute(
                "SELECT COUNT(*) FROM op_steps WHERE op_id = ? AND done = 2", (r[0],)
            ).fetchone()[0]
            why = self.index.db.execute(
                "SELECT after FROM op_steps WHERE op_id = ? AND done = 3 ORDER BY seq LIMIT 1", (r[0],)
            ).fetchone()
            left = self.index.db.execute(
                "SELECT COUNT(*) FROM op_steps WHERE op_id = ? AND done = 3", (r[0],)
            ).fetchone()[0]
        summary, problem = r[1], None
        if why:
            reason = json.loads(why[0] or "{}").get("why", "")
            if not did:  # nothing was done: say so, and why ("Deleted x.jpg" → "Couldn't delete x.jpg: …")
                verb, _, rest = summary.partition(" ")
                summary = problem = f"Couldn't {_present(verb)} {rest}: {reason}"
            else:  # some of it was (Move all, a keeper ExifTool couldn't write)
                problem = f"{left:,} file{' ' if left == 1 else 's '}couldn't be changed: {reason}"
        undo, redo = fileops.can_undo(self.index), fileops.can_redo(self.index)
        return {
            "summary": summary,
            "state": r[2],
            "canUndo": undo is not None,
            "canRedo": redo is not None,
            # what Undo would take back and Redo bring back: not always the last change (after an Undo, the one
            # before it)
            "undo": undo["summary"] if undo else None,
            "redo": redo["summary"].removeprefix("Undo: ") if redo else None,
            # what went wrong in the last change, shown even when an earlier one can be undone
            "problem": problem,
        }

    # --- the worker ------------------------------------------------------------------------------------

    def _loop(self) -> None:
        while True:
            ticket = self._queue.get()
            if ticket is None:
                return
            job = self._jobs[ticket]
            with self.held:
                job["state"] = "running"
                try:
                    job["result"] = job["work"]()
                except Exception as e:  # never stop doing changes for good
                    job["error"] = e
                    log.exception("a change to files failed")
                finally:
                    job["state"] = "done"
                    job["done"].set()


_VERBS = {"imported": "import", "cleared": "clear", "copied": "copy", "kept": "keep"}


def _present(verb: str) -> str:
    """ "Deleted" → "delete", "Imported" → "import" (for "Couldn't …")."""
    v = verb.lower()
    return _VERBS.get(v) or (v[:-1] if v.endswith("d") else v)
