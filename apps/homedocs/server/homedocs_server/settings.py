# SPDX-License-Identifier: AGPL-3.0-or-later
"""homedocs' settings, kept in its data folder: the folders searched, what's left out, whether it starts with
this computer, and whether the first run is done. Saved whole, through a temporary file, so a crash never leaves
half a file behind."""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

ADDED_FOLDER = "Added documents"  # inside the data folder; documents added from the phone go here


@dataclass
class Settings:
    path: Path
    folders: list[str] = field(default_factory=list)
    left_out: list[str] = field(default_factory=list)
    start_with_computer: bool = False
    first_run_done: bool = False

    @classmethod
    def load(cls, path: Path) -> "Settings":
        if not path.exists():
            return cls(path)
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            path,
            folders=list(data.get("folders", [])),
            left_out=list(data.get("left_out", [])),
            start_with_computer=bool(data.get("start_with_computer", False)),
            first_run_done=bool(data.get("first_run_done", False)),
        )

    def save(self) -> None:
        body = {
            "folders": self.folders,
            "left_out": self.left_out,
            "start_with_computer": self.start_with_computer,
            "first_run_done": self.first_run_done,
        }
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)
