# SPDX-License-Identifier: Apache-2.0
"""Whether this computer has a desktop. A Linux computer with no screen (a Raspberry Pi reached over SSH, a
server) has neither `DISPLAY` nor `WAYLAND_DISPLAY`: there an app has no tray and opens no browser, and Auto
start is a systemd user service. Windows and Macs always have a desktop."""

import os
import sys


def headless() -> bool:
    return sys.platform == "linux" and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
