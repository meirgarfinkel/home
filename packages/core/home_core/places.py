# SPDX-License-Identifier: Apache-2.0
"""Where an app keeps its files on this computer."""

import os
from pathlib import Path

from platformdirs import user_data_dir


class Places:
    """An app's folders, created the first time they're needed.

    `HOME_DATA_DIR` moves every app's folders under one directory; tests use it so they never touch the real
    folders.
    """

    def __init__(self, app_name: str):
        self.app_name = app_name

    @staticmethod
    def root_for(app_name: str) -> Path:
        override = os.environ.get("HOME_DATA_DIR")
        if override:
            return Path(override) / app_name
        return Path(user_data_dir(app_name, appauthor=False))

    @property
    def data_dir(self) -> Path:
        return _made(self.root_for(self.app_name))

    @property
    def tailscale_dir(self) -> Path:
        return _made(self.data_dir / "tailscale")

    @property
    def instance_file(self) -> Path:
        return self.data_dir / "instance.json"


def _made(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path
